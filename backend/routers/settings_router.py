"""Settings / persona router — everything editable via toggles and chat."""
from fastapi import APIRouter, Depends
from datetime import datetime, timezone

from auth import current_user
from db import db
from models import PersonaPatch
from persona import DEFAULT_PERSONA

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
async def get_settings(user: dict = Depends(current_user)):
    persona = await db.personas.find_one({"user_id": user["id"]}, {"_id": 0})
    if not persona:
        persona = {**DEFAULT_PERSONA, "user_id": user["id"]}
        await db.personas.insert_one({**persona})
    persona.pop("_id", None)
    return persona


@router.patch("")
async def patch_settings(body: PersonaPatch, user: dict = Depends(current_user)):
    patch = {k: v for k, v in body.model_dump(exclude_none=True).items()}
    patch["updated_at"] = datetime.now(timezone.utc).isoformat()
    await db.personas.update_one(
        {"user_id": user["id"]}, {"$set": patch}, upsert=True
    )
    persona = await db.personas.find_one({"user_id": user["id"]}, {"_id": 0})
    return persona
