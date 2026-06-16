"""Auth router — signup, login, me."""
from fastapi import APIRouter, HTTPException, Depends

from auth import hash_password, verify_password, create_token, current_user
from db import db
from models import SignupIn, LoginIn, AuthOut
from persona import DEFAULT_PERSONA
import uuid
from datetime import datetime, timezone

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=AuthOut)
async def signup(body: SignupIn):
    email = body.email.lower()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id = str(uuid.uuid4())
    user_doc = {
        "id": user_id,
        "email": email,
        "name": body.name or email.split("@")[0],
        "password_hash": hash_password(body.password),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    await db.users.insert_one(user_doc)
    persona = {**DEFAULT_PERSONA, "user_id": user_id, "name": user_doc["name"]}
    await db.personas.insert_one(persona)
    token = create_token(user_id)
    return AuthOut(
        token=token,
        user={"id": user_id, "email": email, "name": user_doc["name"]},
    )


@router.post("/login", response_model=AuthOut)
async def login(body: LoginIn):
    email = body.email.lower()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user.get("password_hash", "")):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    token = create_token(user["id"])
    return AuthOut(
        token=token,
        user={"id": user["id"], "email": user["email"], "name": user.get("name", "")},
    )


@router.get("/me")
async def me(user: dict = Depends(current_user)):
    persona = await db.personas.find_one({"user_id": user["id"]}, {"_id": 0})
    if not persona:
        persona = {**DEFAULT_PERSONA, "user_id": user["id"]}
        await db.personas.insert_one({**persona})
    # Check integrations status
    integ = await db.integrations.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    integrations = {
        "linkedin": bool(integ.get("linkedin", {}).get("access_token")),
        "google": bool(integ.get("google", {}).get("access_token")),
    }
    return {"user": user, "persona": persona, "integrations": integrations}
