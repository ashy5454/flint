"""Autopilot scheduler — posts approved drafts to LinkedIn at their scheduled time.

Ticks every 60 seconds. For every user with persona.autopilot=true, finds calendar
entries whose status is 'approved' and whose scheduled_at <= now, then posts their
associated LinkedIn draft via the LinkedIn UGC API.
"""
import logging
from datetime import datetime, timezone

import httpx
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from db import db

logger = logging.getLogger("sam.autopilot")
_scheduler: AsyncIOScheduler | None = None


async def _post_one_entry(user_id: str, entry: dict) -> bool:
    draft_id = entry.get("draft_id")
    if not draft_id:
        return False
    draft = await db.drafts.find_one({"id": draft_id, "user_id": user_id}, {"_id": 0})
    if not draft or not draft.get("linkedin_post_text"):
        return False
    integ = await db.integrations.find_one({"user_id": user_id}, {"_id": 0}) or {}
    li = (integ.get("linkedin") or {})
    if not li.get("access_token") or not li.get("urn"):
        return False
    payload = {
        "author": li["urn"],
        "lifecycleState": "PUBLISHED",
        "specificContent": {
            "com.linkedin.ugc.ShareContent": {
                "shareCommentary": {"text": draft["linkedin_post_text"]},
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
        logger.warning("Autopilot post failed for entry %s: %s", entry["id"], r.text)
        return False
    post_id = r.headers.get("x-restli-id") or r.json().get("id")
    now = datetime.now(timezone.utc).isoformat()
    await db.drafts.update_one({"id": draft_id}, {"$set": {"status": "posted", "updated_at": now}})
    await db.calendar_entries.update_one(
        {"id": entry["id"]},
        {"$set": {"status": "posted", "linkedin_post_urn": post_id, "updated_at": now, "autopilot_posted": True}},
    )
    logger.info("Autopilot posted entry %s as %s", entry["id"], post_id)
    return True


async def _tick():
    try:
        now_iso = datetime.now(timezone.utc).isoformat()
        # Find users with autopilot ON
        users_on = await db.personas.find({"autopilot": True}, {"_id": 0, "user_id": 1}).to_list(1000)
        for u in users_on:
            uid = u["user_id"]
            entries = await db.calendar_entries.find(
                {
                    "user_id": uid,
                    "status": "approved",
                    "channel": {"$in": ["linkedin", "both"]},
                    "scheduled_at": {"$lte": now_iso},
                },
                {"_id": 0},
            ).to_list(50)
            for e in entries:
                try:
                    await _post_one_entry(uid, e)
                except Exception as ex:
                    logger.exception("autopilot error for entry %s: %s", e.get("id"), ex)
    except Exception as ex:
        logger.exception("autopilot tick error: %s", ex)


def start():
    global _scheduler
    if _scheduler is not None:
        return
    _scheduler = AsyncIOScheduler(timezone="UTC")
    _scheduler.add_job(_tick, "interval", seconds=60, id="sam_autopilot", max_instances=1, coalesce=True)
    _scheduler.start()
    logger.info("Autopilot scheduler started (60s tick).")


def stop():
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
