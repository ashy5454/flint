"""Drafts router — generate LinkedIn post + Newsletter episode via LLM."""
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
import uuid

from auth import current_user
from db import db
from models import DraftGenerateIn, DraftAlternativeIn, DraftPatch
from llm import one_shot
from persona import build_persona_system_prompt

router = APIRouter(prefix="/drafts", tags=["drafts"])


def _linkedin_prompt(entry: dict, persona: dict, extra: str = "") -> str:
    return f"""Write a LinkedIn post by {persona.get('name', 'the user')}.

CALENDAR ENTRY:
- Title: {entry['title']}
- Description / angle: {entry.get('description', '')}
- Topic tag: {entry['topic_tag']}
- Target audience: {entry.get('target_audience', 'mixed')}
- Technicality level: {entry.get('technicality', 6)}/10

HARD RULES:
- 150–280 words.
- First line is a scroll-stopping hook.
- Opinionated, honest, rebellious-but-specific.
- If it's a brain-native AI / neuro topic, reference concrete concepts (Kuramoto, synchrony, sparse, predictive coding, neuromodulation) where relevant.
- End with a question or an invitation to DM.
- No hashtags unless genuinely needed. No emojis.
- Output ONLY the post text, no preamble, no "Here is the post" line.

EXTRA INSTRUCTIONS FROM USER:
{extra or 'none'}
"""


def _substack_prompt(entry: dict, persona: dict, extra: str = "") -> str:
    return f"""Write a Newsletter episode by {persona.get('name', 'the user')}.

CALENDAR ENTRY:
- Title: {entry['title']}
- Description / angle: {entry.get('description', '')}
- Topic tag: {entry['topic_tag']}
- Target audience: {entry.get('target_audience', 'mixed')}
- Technicality level: {entry.get('technicality', 6)}/10

HARD RULES:
- 800–1500 words.
- Conversational but technically honest.
- Use concrete concepts (Kuramoto / oscillatory dynamics, sparse representations, predictive coding, neuromodulation, neural synchrony) where relevant.
- Admit uncertainty. Include at least one "I might be wrong, but…" or "I don't know yet" moment where natural.
- Push against LLM-only narratives or pedigree worship where relevant — with specific technical reasons, not cheap hot takes.
- Structure: punchy title, 3–5 clear sections with short subheadings, a closing paragraph that invites the reader to think/DM.
- Output the full episode in plain Markdown. Start with a `# Title` line (can match or refine the calendar title).

EXTRA INSTRUCTIONS FROM USER:
{extra or 'none'}
"""


@router.get("")
async def list_drafts(user: dict = Depends(current_user)):
    docs = await db.drafts.find(
        {"user_id": user["id"]}, {"_id": 0}
    ).sort("updated_at", -1).to_list(500)
    return docs


@router.get("/{draft_id}")
async def get_draft(draft_id: str, user: dict = Depends(current_user)):
    d = await db.drafts.find_one({"id": draft_id, "user_id": user["id"]}, {"_id": 0})
    if not d:
        raise HTTPException(status_code=404, detail="Not found")
    return d


@router.post("/generate")
async def generate_draft(body: DraftGenerateIn, user: dict = Depends(current_user)):
    entry = await db.calendar_entries.find_one(
        {"id": body.calendar_entry_id, "user_id": user["id"]}, {"_id": 0}
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Calendar entry not found")

    persona = await db.personas.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    system_prompt = build_persona_system_prompt(persona)

    channel = entry.get("channel", "linkedin")
    linkedin_text = ""
    newsletter_text = ""

    try:
        if channel == "linkedin":
            linkedin_text = await one_shot(
                system_prompt, _linkedin_prompt(entry, persona, body.extra_instructions or ""),
                session_id=f"draft-li-{body.calendar_entry_id}",
            )
        elif channel == "newsletter":
            newsletter_text = await one_shot(
                system_prompt, _substack_prompt(entry, persona, body.extra_instructions or ""),
                session_id=f"draft-bl-{body.calendar_entry_id}",
            )
        else:
            # both
            linkedin_text = await one_shot(
                system_prompt, _linkedin_prompt(entry, persona, body.extra_instructions or ""),
                session_id=f"draft-li-{body.calendar_entry_id}",
            )
            newsletter_text = await one_shot(
                system_prompt, _substack_prompt(entry, persona, body.extra_instructions or ""),
                session_id=f"draft-bl-{body.calendar_entry_id}",
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM error: {e}")

    now = datetime.now(timezone.utc).isoformat()
    # If a draft already exists for this entry, update it; else create
    existing = await db.drafts.find_one(
        {"calendar_entry_id": body.calendar_entry_id, "user_id": user["id"]}
    )
    if existing:
        patch = {"updated_at": now}
        if linkedin_text:
            patch["linkedin_post_text"] = linkedin_text
        if newsletter_text:
            patch["newsletter_episode_text"] = newsletter_text
        await db.drafts.update_one({"id": existing["id"]}, {"$set": patch})
        draft = await db.drafts.find_one({"id": existing["id"]}, {"_id": 0})
    else:
        draft = {
            "id": str(uuid.uuid4()),
            "user_id": user["id"],
            "calendar_entry_id": body.calendar_entry_id,
            "linkedin_post_text": linkedin_text,
            "newsletter_episode_text": newsletter_text,
            "alternatives": [],
            "status": "draft",
            "feedback": "",
            "created_at": now,
            "updated_at": now,
        }
        await db.drafts.insert_one({**draft})

    await db.calendar_entries.update_one(
        {"id": body.calendar_entry_id},
        {"$set": {"status": "drafted", "draft_id": draft["id"], "updated_at": now}},
    )
    return draft


@router.post("/alternative")
async def generate_alternative(body: DraftAlternativeIn, user: dict = Depends(current_user)):
    draft = await db.drafts.find_one({"id": body.draft_id, "user_id": user["id"]})
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    entry = await db.calendar_entries.find_one(
        {"id": draft["calendar_entry_id"], "user_id": user["id"]}, {"_id": 0}
    )
    if not entry:
        raise HTTPException(status_code=404, detail="Calendar entry missing")
    persona = await db.personas.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    system_prompt = build_persona_system_prompt(persona)
    prompt = (
        _linkedin_prompt(entry, persona, body.instruction or "")
        if body.which == "linkedin"
        else _substack_prompt(entry, persona, body.instruction or "")
    )
    try:
        text = await one_shot(system_prompt, prompt, session_id=f"alt-{draft['id']}-{datetime.now().timestamp()}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"LLM error: {e}")
    alt = {
        "id": str(uuid.uuid4()),
        "which": body.which,
        "text": text,
        "instruction": body.instruction,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.drafts.update_one(
        {"id": draft["id"]},
        {
            "$push": {"alternatives": alt},
            "$set": {"updated_at": datetime.now(timezone.utc).isoformat()},
        },
    )
    return alt


@router.patch("/{draft_id}")
async def patch_draft(draft_id: str, body: DraftPatch, user: dict = Depends(current_user)):
    d = await db.drafts.find_one({"id": draft_id, "user_id": user["id"]})
    if not d:
        raise HTTPException(status_code=404, detail="Not found")
    patch = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    patch["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.drafts.update_one({"id": draft_id}, {"$set": patch})
    # If approving, sync calendar entry status too
    if body.status == "approved":
        await db.calendar_entries.update_one(
            {"id": d["calendar_entry_id"]},
            {"$set": {"status": "approved", "updated_at": patch["updated_at"]}},
        )
        # Track style note for future tuning based on edits
        if body.linkedin_post_text and body.linkedin_post_text != d.get("linkedin_post_text", ""):
            await db.personas.update_one(
                {"user_id": user["id"]},
                {"$push": {"style_notes": {"$each": ["User edited a LinkedIn draft — keep tightening voice toward their edits."], "$slice": -20}}},
            )
    return await db.drafts.find_one({"id": draft_id}, {"_id": 0})
