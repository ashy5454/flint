"""Content calendar router — CRUD + smart slot suggestions."""
from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone, timedelta
from typing import List, Optional
import uuid

from auth import current_user
from db import db
from models import CalendarEntryIn, CalendarEntryPatch

router = APIRouter(prefix="/calendar", tags=["calendar"])

_DAY_MAP = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


async def _load_persona(user_id: str) -> dict:
    return await db.personas.find_one({"user_id": user_id}, {"_id": 0}) or {}


@router.get("/entries")
async def list_entries(
    user: dict = Depends(current_user),
    days: int = 14,
):
    # Return all entries (past + upcoming), sorted
    all_docs = await db.calendar_entries.find(
        {"user_id": user["id"]}, {"_id": 0}
    ).sort("scheduled_at", 1).to_list(500)
    return all_docs


@router.post("/entries")
async def create_entry(body: CalendarEntryIn, user: dict = Depends(current_user)):
    now = datetime.now(timezone.utc).isoformat()
    entry = {
        "id": str(uuid.uuid4()),
        "user_id": user["id"],
        "channel": body.channel,
        "topic_tag": body.topic_tag,
        "scheduled_at": body.scheduled_at.astimezone(timezone.utc).isoformat(),
        "target_audience": body.target_audience or "mixed",
        "technicality": body.technicality,
        "title": body.title,
        "description": body.description or "",
        "status": "planned",
        "draft_id": None,
        "linkedin_post_urn": None,
        "created_at": now,
        "updated_at": now,
    }
    await db.calendar_entries.insert_one({**entry})
    return entry


@router.patch("/entries/{entry_id}")
async def patch_entry(
    entry_id: str, body: CalendarEntryPatch, user: dict = Depends(current_user)
):
    entry = await db.calendar_entries.find_one({"id": entry_id, "user_id": user["id"]})
    if not entry:
        raise HTTPException(status_code=404, detail="Not found")
    patch = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    if "scheduled_at" in patch and isinstance(patch["scheduled_at"], datetime):
        patch["scheduled_at"] = patch["scheduled_at"].astimezone(timezone.utc).isoformat()
    patch["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.calendar_entries.update_one({"id": entry_id}, {"$set": patch})
    updated = await db.calendar_entries.find_one({"id": entry_id}, {"_id": 0})
    return updated


@router.delete("/entries/{entry_id}")
async def delete_entry(entry_id: str, user: dict = Depends(current_user)):
    res = await db.calendar_entries.delete_one({"id": entry_id, "user_id": user["id"]})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Not found")
    # Delete associated drafts
    await db.drafts.delete_many({"calendar_entry_id": entry_id, "user_id": user["id"]})
    return {"ok": True}


@router.post("/suggest-slot")
async def suggest_slot(user: dict = Depends(current_user)):
    """Suggest the next free posting slot based on user's posting_windows."""
    persona = await _load_persona(user["id"])
    windows = persona.get("posting_windows") or []
    if not windows:
        # default fallback
        windows = [{"day": "tue", "times": ["09:15"]}]

    # Collect taken slots
    existing = await db.calendar_entries.find(
        {"user_id": user["id"]}, {"_id": 0, "scheduled_at": 1}
    ).to_list(500)
    taken = set()
    for e in existing:
        try:
            taken.add(e["scheduled_at"][:16])
        except Exception:
            pass

    now = datetime.now(timezone.utc)
    for day_offset in range(0, 21):
        d = now + timedelta(days=day_offset)
        weekday = d.weekday()
        for w in windows:
            if _DAY_MAP.get(w["day"].lower(), -1) != weekday:
                continue
            for t in w.get("times", []):
                hh, mm = t.split(":")
                slot = d.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
                if slot <= now:
                    continue
                key = slot.isoformat()[:16]
                if key in taken:
                    continue
                return {"scheduled_at": slot.isoformat(), "day": w["day"], "time": t}
    return {"scheduled_at": (now + timedelta(days=1)).isoformat(), "day": "fallback", "time": "09:15"}
