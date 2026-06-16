"""LinkedIn OAuth + post router."""
import os
import secrets
from urllib.parse import urlencode
from datetime import datetime, timezone, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse, HTMLResponse

from auth import current_user, decode_token
from db import db

router = APIRouter(prefix="/integrations/linkedin", tags=["linkedin"])

LINKEDIN_CLIENT_ID = os.environ.get("LINKEDIN_CLIENT_ID", "")
LINKEDIN_CLIENT_SECRET = os.environ.get("LINKEDIN_CLIENT_SECRET", "")
LINKEDIN_REDIRECT_URI = os.environ.get("LINKEDIN_REDIRECT_URI", "")
APP_BASE_URL = os.environ.get("APP_BASE_URL", "")

SCOPES = "openid profile email w_member_social"


@router.get("/connect")
async def connect(user: dict = Depends(current_user)):
    if not LINKEDIN_CLIENT_ID or not LINKEDIN_CLIENT_SECRET:
        raise HTTPException(status_code=400, detail="LinkedIn not configured")
    state = secrets.token_urlsafe(24)
    await db.oauth_states.insert_one({
        "state": state,
        "user_id": user["id"],
        "provider": "linkedin",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    params = {
        "response_type": "code",
        "client_id": LINKEDIN_CLIENT_ID,
        "redirect_uri": LINKEDIN_REDIRECT_URI,
        "state": state,
        "scope": SCOPES,
    }
    auth_url = "https://www.linkedin.com/oauth/v2/authorization?" + urlencode(params)
    return {"auth_url": auth_url}


@router.get("/callback")
async def callback(code: str = Query(...), state: str = Query(...)):
    saved = await db.oauth_states.find_one({"state": state, "provider": "linkedin"})
    if not saved:
        raise HTTPException(status_code=400, detail="Invalid state")
    user_id = saved["user_id"]
    await db.oauth_states.delete_one({"state": state})

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://www.linkedin.com/oauth/v2/accessToken",
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": LINKEDIN_REDIRECT_URI,
                "client_id": LINKEDIN_CLIENT_ID,
                "client_secret": LINKEDIN_CLIENT_SECRET,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if r.status_code != 200:
            return HTMLResponse(f"<h1>LinkedIn auth failed</h1><pre>{r.text}</pre>", status_code=400)
        tok = r.json()
        access_token = tok.get("access_token")
        expires_in = tok.get("expires_in", 3600)

        # Get the user's LinkedIn profile sub (URN)
        prof = await client.get(
            "https://api.linkedin.com/v2/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        sub = None
        if prof.status_code == 200:
            sub = prof.json().get("sub")

    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
    await db.integrations.update_one(
        {"user_id": user_id},
        {
            "$set": {
                "user_id": user_id,
                "linkedin": {
                    "access_token": access_token,
                    "urn": f"urn:li:person:{sub}" if sub else None,
                    "expires_at": expires_at,
                    "connected_at": datetime.now(timezone.utc).isoformat(),
                },
            }
        },
        upsert=True,
    )
    return HTMLResponse(
        """<html><body style="background:#000;color:#00b3ff;font-family:monospace;padding:40px;">
        <h1>LinkedIn connected ✓</h1>
        <p>You can close this tab and return to Sam.</p>
        <script>window.opener && window.opener.postMessage('linkedin_connected','*'); setTimeout(()=>window.close(), 1500);</script>
        </body></html>"""
    )


@router.post("/post")
async def post_to_linkedin(body: dict, user: dict = Depends(current_user)):
    """Post now to LinkedIn. body = {draft_id, calendar_entry_id?}"""
    draft_id = body.get("draft_id")
    if not draft_id:
        raise HTTPException(status_code=400, detail="draft_id required")
    draft = await db.drafts.find_one({"id": draft_id, "user_id": user["id"]}, {"_id": 0})
    if not draft:
        raise HTTPException(status_code=404, detail="Draft not found")
    text = draft.get("linkedin_post_text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Draft has no LinkedIn text")

    integ = await db.integrations.find_one({"user_id": user["id"]}, {"_id": 0}) or {}
    li = integ.get("linkedin") or {}
    if not li.get("access_token") or not li.get("urn"):
        raise HTTPException(status_code=400, detail="LinkedIn not connected")

    payload = {
        "author": li["urn"],
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": text},
                "shareMediaCategory": "NONE",
            }
        },
        "visibility": {"com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"},
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://api.linkedin.com/v2/ugcPosts",
            json=payload,
            headers={
                "Authorization": f"Bearer {li['access_token']}",
                "X-Restli-Protocol-Version": "2.0.0",
                "Content-Type": "application/json",
            },
        )
    if r.status_code not in (200, 201):
        raise HTTPException(status_code=502, detail=f"LinkedIn post failed: {r.text}")
    post_id = r.headers.get("x-restli-id") or r.json().get("id")

    now = datetime.now(timezone.utc).isoformat()
    await db.drafts.update_one(
        {"id": draft_id}, {"$set": {"status": "posted", "updated_at": now}}
    )
    if draft.get("calendar_entry_id"):
        await db.calendar_entries.update_one(
            {"id": draft["calendar_entry_id"]},
            {"$set": {"status": "posted", "linkedin_post_urn": post_id, "updated_at": now}},
        )
    return {"ok": True, "post_id": post_id}


@router.post("/disconnect")
async def disconnect(user: dict = Depends(current_user)):
    await db.integrations.update_one(
        {"user_id": user["id"]}, {"$unset": {"linkedin": ""}}
    )
    return {"ok": True}
