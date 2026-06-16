"""Google OAuth + Calendar + Gmail router."""
import os
import secrets
import base64
from email.message import EmailMessage
from urllib.parse import urlencode
from datetime import datetime, timezone, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse

from auth import current_user
from db import db

router = APIRouter(prefix="/integrations/google", tags=["google"])

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "")

SCOPES = [
    "https://www.googleapis.com/auth/calendar",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "openid",
    "email",
    "profile",
]


@router.get("/connect")
async def connect(user: dict = Depends(current_user)):
    if not GOOGLE_CLIENT_ID or not GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=400,
            detail="Google not configured. Add GOOGLE_CLIENT_SECRET in backend/.env",
        )
    state = secrets.token_urlsafe(24)
    await db.oauth_states.insert_one({
        "state": state,
        "user_id": user["id"],
        "provider": "google",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": " ".join(SCOPES),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "prompt": "consent",
        "state": state,
    }
    auth_url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
    return {"auth_url": auth_url}


async def _refresh_if_needed(user_id: str) -> dict:
    integ = await db.integrations.find_one({"user_id": user_id}) or {}
    g = integ.get("google") or {}
    if not g.get("access_token"):
        raise HTTPException(status_code=400, detail="Google not connected")
    exp = g.get("expires_at")
    if exp:
        try:
            if datetime.fromisoformat(exp) > datetime.now(timezone.utc) + timedelta(minutes=1):
                return g
        except Exception:
            pass
    rt = g.get("refresh_token")
    if not rt:
        return g
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "refresh_token": rt,
                "grant_type": "refresh_token",
            },
        )
        if r.status_code == 200:
            tok = r.json()
            new_exp = (datetime.now(timezone.utc) + timedelta(seconds=tok.get("expires_in", 3600))).isoformat()
            g["access_token"] = tok["access_token"]
            g["expires_at"] = new_exp
            await db.integrations.update_one(
                {"user_id": user_id}, {"$set": {"google": g}}
            )
    return g


@router.get("/callback")
async def callback(code: str = Query(...), state: str = Query(...)):
    saved = await db.oauth_states.find_one({"state": state, "provider": "google"})
    if not saved:
        raise HTTPException(status_code=400, detail="Invalid state")
    user_id = saved["user_id"]
    await db.oauth_states.delete_one({"state": state})

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": GOOGLE_CLIENT_ID,
                "client_secret": GOOGLE_CLIENT_SECRET,
                "redirect_uri": GOOGLE_REDIRECT_URI,
                "grant_type": "authorization_code",
            },
        )
        if r.status_code != 200:
            return HTMLResponse(f"<pre>{r.text}</pre>", status_code=400)
        tok = r.json()
        access = tok["access_token"]
        refresh = tok.get("refresh_token")
        expires_in = tok.get("expires_in", 3600)

        prof = await client.get(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access}"},
        )
        email = prof.json().get("email") if prof.status_code == 200 else None

    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()
    payload = {
        "access_token": access,
        "expires_at": expires_at,
        "email": email,
        "connected_at": datetime.now(timezone.utc).isoformat(),
    }
    if refresh:
        payload["refresh_token"] = refresh
    # Merge with existing google entry (keep refresh_token if missing)
    existing = await db.integrations.find_one({"user_id": user_id}) or {}
    merged = {**(existing.get("google") or {}), **payload}
    await db.integrations.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "google": merged}},
        upsert=True,
    )
    return HTMLResponse(
        f"""<html><body style="background:#000;color:#00b3ff;font-family:monospace;padding:40px;">
        <h1>Google connected ✓</h1>
        <p>Connected as {email}. You can close this tab.</p>
        <script>window.opener && window.opener.postMessage('google_connected','*'); setTimeout(()=>window.close(), 1500);</script>
        </body></html>"""
    )


@router.post("/disconnect")
async def disconnect(user: dict = Depends(current_user)):
    await db.integrations.update_one(
        {"user_id": user["id"]}, {"$unset": {"google": ""}}
    )
    return {"ok": True}


# ---------- Calendar ----------
@router.get("/calendar/events")
async def list_events(user: dict = Depends(current_user), days: int = 14):
    g = await _refresh_if_needed(user["id"])
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(
            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers={"Authorization": f"Bearer {g['access_token']}"},
            params={
                "timeMin": now.isoformat().replace("+00:00", "Z"),
                "timeMax": end.isoformat().replace("+00:00", "Z"),
                "maxResults": 100,
                "singleEvents": "true",
                "orderBy": "startTime",
            },
        )
    if r.status_code != 200:
        raise HTTPException(status_code=502, detail=f"Google Calendar: {r.text}")
    items = r.json().get("items", [])
    events = [
        {
            "id": e.get("id"),
            "summary": e.get("summary", ""),
            "start": e.get("start", {}).get("dateTime") or e.get("start", {}).get("date"),
            "end": e.get("end", {}).get("dateTime") or e.get("end", {}).get("date"),
            "is_sam_block": (e.get("summary", "").startswith("Sam –")),
        }
        for e in items
    ]
    return events


@router.post("/calendar/block")
async def create_block(body: dict, user: dict = Depends(current_user)):
    """Create a Sam research/writing block.
    body = {calendar_entry_id, kind: 'research'|'writing', start_iso, minutes}
    """
    entry_id = body.get("calendar_entry_id")
    kind = body.get("kind", "research")
    start_iso = body.get("start_iso")
    minutes = int(body.get("minutes", 45))
    if not entry_id or not start_iso:
        raise HTTPException(status_code=400, detail="calendar_entry_id and start_iso required")

    entry = await db.calendar_entries.find_one({"id": entry_id, "user_id": user["id"]}, {"_id": 0})
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")

    g = await _refresh_if_needed(user["id"])

    start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    end = start + timedelta(minutes=minutes)
    summary = f"Sam – {kind.capitalize()} for {entry['title']}"
    event = {
        "summary": summary,
        "description": f"Auto-created by Sam. Topic: {entry.get('topic_tag')}. "
                       f"Technicality {entry.get('technicality')}/10.",
        "start": {"dateTime": start.isoformat()},
        "end": {"dateTime": end.isoformat()},
        "colorId": "9" if kind == "research" else "6",
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://www.googleapis.com/calendar/v3/calendars/primary/events",
            headers={"Authorization": f"Bearer {g['access_token']}"},
            json=event,
        )
    if r.status_code not in (200, 201):
        raise HTTPException(status_code=502, detail=f"Google Calendar: {r.text}")
    return {"ok": True, "event": r.json()}


@router.delete("/calendar/block/{event_id}")
async def delete_block(event_id: str, user: dict = Depends(current_user)):
    g = await _refresh_if_needed(user["id"])
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.delete(
            f"https://www.googleapis.com/calendar/v3/calendars/primary/events/{event_id}",
            headers={"Authorization": f"Bearer {g['access_token']}"},
        )
    if r.status_code not in (200, 204):
        raise HTTPException(status_code=502, detail=f"Google Calendar: {r.text}")
    return {"ok": True}


# ---------- Gmail ----------
@router.get("/gmail/ideas")
async def list_ideas_from_gmail(user: dict = Depends(current_user), max_results: int = 25):
    """Read messages under the 'Sam/Ideas' label."""
    g = await _refresh_if_needed(user["id"])
    async with httpx.AsyncClient(timeout=30) as client:
        # Find the label id
        lr = await client.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/labels",
            headers={"Authorization": f"Bearer {g['access_token']}"},
        )
        if lr.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Gmail labels: {lr.text}")
        label_id = None
        for lab in lr.json().get("labels", []):
            if lab.get("name", "").lower() in ("sam/ideas", "sam-ideas"):
                label_id = lab["id"]
                break
        if not label_id:
            return {"messages": [], "note": "Create a Gmail label called 'Sam/Ideas' and forward ideas there."}

        ml = await client.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages",
            headers={"Authorization": f"Bearer {g['access_token']}"},
            params={"labelIds": label_id, "maxResults": max_results},
        )
        if ml.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Gmail list: {ml.text}")
        msgs = ml.json().get("messages", [])
        out = []
        for m in msgs:
            mr = await client.get(
                f"https://gmail.googleapis.com/gmail/v1/users/me/messages/{m['id']}",
                headers={"Authorization": f"Bearer {g['access_token']}"},
                params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]},
            )
            if mr.status_code == 200:
                data = mr.json()
                hdrs = {h["name"]: h["value"] for h in data.get("payload", {}).get("headers", [])}
                out.append({
                    "id": data["id"],
                    "subject": hdrs.get("Subject", "(no subject)"),
                    "from": hdrs.get("From", ""),
                    "date": hdrs.get("Date", ""),
                    "snippet": data.get("snippet", ""),
                })
    return {"messages": out}


@router.post("/gmail/send-summary")
async def send_summary(body: dict, user: dict = Depends(current_user)):
    """Send a summary email to the user.
    body = {subject, html_body, to?}
    """
    g = await _refresh_if_needed(user["id"])
    to_addr = body.get("to") or g.get("email")
    if not to_addr:
        raise HTTPException(status_code=400, detail="No recipient")
    subject = body.get("subject", "Sam — daily brief")
    html_body = body.get("html_body", "<p>(empty)</p>")

    msg = EmailMessage()
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content("Your Sam brief is in HTML. Please view in an HTML client.")
    msg.add_alternative(html_body, subtype="html")
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.post(
            "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": f"Bearer {g['access_token']}"},
            json={"raw": raw},
        )
    if r.status_code not in (200, 202):
        raise HTTPException(status_code=502, detail=f"Gmail send: {r.text}")
    return {"ok": True, "id": r.json().get("id")}
