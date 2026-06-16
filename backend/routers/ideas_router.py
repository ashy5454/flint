"""Ideas inbox router."""
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
import uuid

from auth import current_user
from db import db
from models import IdeaIn

router = APIRouter(prefix="/ideas", tags=["ideas"])


@router.get("")
async def list_ideas(user: dict = Depends(current_user)):
    docs = await db.ideas.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return docs


@router.post("")
async def create_idea(body: IdeaIn, user: dict = Depends(current_user)):
    idea = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "source": body.source,
        "content": body.content,
        "tags": body.tags,
        "used_in": None,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.ideas.insert_one({**idea})
    return idea


@router.delete("/{idea_id}")
async def delete_idea(idea_id: str, user: dict = Depends(current_user)):
    res = await db.ideas.delete_one({"id": idea_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    return {"ok": True}
