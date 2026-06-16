"""Chat router — converse with Sam."""
from fastapi import APIRouter, Depends, HTTPException
from typing import List
from datetime import datetime, timezone
import uuid

from auth import current_user
from db import db
from models import ChatMessageIn
from llm import send_with_history
from persona import build_persona_system_prompt
from chat_actions import strip_action_blocks, execute_actions, ACTIONS_PROMPT_ADDENDUM

router = APIRouter(prefix="/chat", tags=["chat"])


async def _get_persona(user_id: str) -> dict:
    persona = await db.personas.find_one({"user_id": user_id}, {"_id": 0})
    return persona or {}


@router.get("/sessions")
async def list_sessions(user: dict = Depends(current_user)):
    sessions = await db.chat_sessions.find(
        {"user_id": user["id"]}, {"_id": 0}
    ).sort("updated_at", -1).to_list(100)
    return sessions


@router.post("/sessions")
async def create_session(user: dict = Depends(current_user)):
    now = datetime.now(timezone.utc).isoformat()
    session = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "title": "New chat",
        "created_at": now,
        "updated_at": now,
    }
    await db.chat_sessions.insert_one({**session})
    return session


@router.get("/sessions/{session_id}/messages")
async def get_messages(session_id: str, user: dict = Depends(current_user)):
    sess = await db.chat_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")
    msgs = await db.chat_messages.find(
        {"session_id": session_id}, {"_id": 0}
    ).sort("created_at", 1).to_list(1000)
    return msgs


@router.post("/sessions/{session_id}/messages")
async def send_message(
    session_id: str, body: ChatMessageIn, user: dict = Depends(current_user)
):
    sess = await db.chat_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not sess:
        raise HTTPException(status_code=404, detail="Session not found")

    now = datetime.now(timezone.utc)
    user_msg = {
        "id": str(uuid.uuid4()),
        "session_id": session_id,
        "role": "user",
        "content": body.content,
        "created_at": now.isoformat(),
    }
    await db.chat_messages.insert_one({**user_msg})

    # Build context
    persona = await _get_persona(user["id"])
    system_prompt = build_persona_system_prompt(persona) + ACTIONS_PROMPT_ADDENDUM

    history_docs = await db.chat_messages.find(
        {"session_id": session_id}, {"_id": 0, "role": 1, "content": 1, "created_at": 1}
    ).sort("created_at", 1).to_list(1000)
    # Exclude the just-inserted user message from history; it will be sent as new
    history = [{"role": m["role"], "content": m["content"]} for m in history_docs[:-1]]

    try:
        raw_reply = await send_with_history(session_id, system_prompt, history, body.content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM error: {e}")

    clean_reply, actions = strip_action_blocks(raw_reply)
    action_notes = []
    if actions:
        action_notes = await execute_actions(user["id"], actions)
    final_reply = clean_reply
    if action_notes:
        final_reply = clean_reply + "\n\n---\n" + "\n".join(action_notes)

    assistant_msg = {
        "id": str(uuid.uuid4()),
        "session_id": session_id,
        "role": "assistant",
        "content": final_reply,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.chat_messages.insert_one({**assistant_msg})

    # Update session title if first user message
    if sess.get("title") == "New chat":
        new_title = body.content[:48].strip()
        await db.chat_sessions.update_one(
            {"id": session_id},
            {"$set": {"title": new_title, "updated_at": datetime.now(timezone.utc).isoformat()}},
        )
    else:
        await db.chat_sessions.update_one(
            {"id": session_id},
            {"$set": {"updated_at": datetime.now(timezone.utc).isoformat()}},
        )

    return {"user_message": user_msg, "assistant_message": assistant_msg}


@router.delete("/sessions/{session_id}")
async def delete_session(session_id: str, user: dict = Depends(current_user)):
    sess = await db.chat_sessions.find_one({"id": session_id, "user_id": user["id"]})
    if not sess:
        raise HTTPException(status_code=404, detail="Not found")
    await db.chat_messages.delete_many({"session_id": session_id})
    await db.chat_sessions.delete_one({"id": session_id})
    return {"ok": True}
