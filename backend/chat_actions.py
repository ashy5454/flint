"""Parse & execute Sam chat actions.

Sam is instructed to append structured JSON blocks to the end of replies
whenever the user asks for calendar/settings/idea changes. We parse those blocks,
execute them server-side, and return a human-readable confirmation list to
append to the assistant message.

Action schema (in fenced block ```sam-action):

{
  "actions": [
    {"type": "add_entry", "title": "...", "channel": "linkedin", "topic_tag": "Brain-native AI",
     "scheduled_at": "2026-02-27T18:30:00+05:30" | "next_free_slot",
     "technicality": 7, "target_audience": "founders", "description": "..."},
    {"type": "update_setting", "key": "max_posts_per_week"|"default_technicality"|"autopilot"|"name"|"bio", "value": ...},
    {"type": "save_idea", "content": "..."},
    {"type": "delete_entry", "entry_id": "..."}
  ]
}
"""
import json
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Tuple

from db import db

_BLOCK_RE = re.compile(r"```sam-action\s*\n?([\s\S]*?)```", re.IGNORECASE)
_ALLOWED_SETTINGS = {"max_posts_per_week", "default_technicality", "autopilot", "name", "bio", "timezone"}
_DAY_MAP = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def strip_action_blocks(text: str) -> Tuple[str, List[dict]]:
    """Return (clean_text, list_of_action_dicts) after removing ```sam-action blocks."""
    actions: List[dict] = []
    def _collect(m):
        raw = m.group(1).strip()
        try:
            data = json.loads(raw)
            for a in data.get("actions", []):
                if isinstance(a, dict):
                    actions.append(a)
        except Exception:
            pass
        return ""
    clean = _BLOCK_RE.sub(_collect, text).strip()
    return clean, actions


async def _next_free_slot(user_id: str) -> str:
    persona = await db.personas.find_one({"user_id": user_id}, {"_id": 0}) or {}
    windows = persona.get("posting_windows") or [{"day": "tue", "times": ["09:15"]}]
    existing = await db.calendar_entries.find({"user_id": user_id}, {"_id": 0, "scheduled_at": 1}).to_list(500)
    taken = set(e["scheduled_at"][:16] for e in existing if e.get("scheduled_at"))
    now = datetime.now(timezone.utc)
    for day_offset in range(0, 21):
        d = now + timedelta(days=day_offset)
        for w in windows:
            if _DAY_MAP.get(w["day"].lower(), -1) != d.weekday():
                continue
            for t in w.get("times", []):
                hh, mm = t.split(":")
                slot = d.replace(hour=int(hh), minute=int(mm), second=0, microsecond=0)
                if slot <= now:
                    continue
                if slot.isoformat()[:16] in taken:
                    continue
                return slot.isoformat()
    return (now + timedelta(days=1)).isoformat()


async def execute_actions(user_id: str, actions: List[dict]) -> List[str]:
    """Execute an action list. Return a list of human-readable confirmation lines."""
    notes: List[str] = []
    for a in actions:
        t = (a.get("type") or "").lower()
        try:
            if t == "add_entry":
                sched = a.get("scheduled_at") or "next_free_slot"
                if sched in ("next_free_slot", "next"):
                    sched_iso = await _next_free_slot(user_id)
                else:
                    try:
                        sched_iso = datetime.fromisoformat(sched.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat()
                    except Exception:
                        sched_iso = await _next_free_slot(user_id)
                now = datetime.now(timezone.utc).isoformat()
                entry = {
                    "id": str(uuid.uuid4()),
                    "user_id": user_id,
                    "channel": a.get("channel", "linkedin"),
                    "topic_tag": a.get("topic_tag", "Brain-native AI"),
                    "scheduled_at": sched_iso,
                    "target_audience": a.get("target_audience", "mixed"),
                    "technicality": int(a.get("technicality", 6)),
                    "title": a.get("title", "Untitled"),
                    "description": a.get("description", ""),
                    "status": "planned",
                    "draft_id": None,
                    "linkedin_post_urn": None,
                    "created_at": now,
                    "updated_at": now,
                }
                await db.calendar_entries.insert_one({**entry})
                notes.append(f"📅 Added '{entry['title']}' → {entry['channel']} on {sched_iso[:16].replace('T', ' ')}")
            elif t == "update_setting":
                key = a.get("key")
                val = a.get("value")
                if key not in _ALLOWED_SETTINGS:
                    notes.append(f"⚠ Can't change setting '{key}'")
                    continue
                if key == "autopilot":
                    val = bool(val)
                if key in ("max_posts_per_week", "default_technicality"):
                    val = int(val)
                await db.personas.update_one({"user_id": user_id}, {"$set": {key: val}}, upsert=True)
                notes.append(f"⚙ Updated {key} → {val}")
            elif t == "save_idea":
                idea = {
                    "id": str(uuid.uuid4()),
                    "user_id": user_id,
                    "source": "chat",
                    "content": a.get("content", "").strip(),
                    "tags": a.get("tags") or [],
                    "used_in": None,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
                if idea["content"]:
                    await db.ideas.insert_one({**idea})
                    notes.append("💡 Saved idea")
            elif t == "delete_entry":
                eid = a.get("entry_id")
                if eid:
                    res = await db.calendar_entries.delete_one({"id": eid, "user_id": user_id})
                    if res.deleted_count:
                        await db.drafts.delete_many({"calendar_entry_id": eid, "user_id": user_id})
                        notes.append(f"🗑 Deleted entry {eid[:8]}")
            else:
                notes.append(f"⚠ Unknown action '{t}'")
        except Exception as ex:
            notes.append(f"⚠ Action '{t}' failed: {ex}")
    return notes


ACTIONS_PROMPT_ADDENDUM = """

CHAT ACTIONS (IMPORTANT):
When the user clearly asks you to MODIFY STATE — add a post to the calendar, change a setting, save an idea, or delete an entry — append a fenced block at the very end of your reply (after your natural-language response). Block format:

```sam-action
{"actions":[ { ... }, { ... } ]}
```

Available action types:
- {"type":"add_entry","title":"…","channel":"linkedin"|"newsletter"|"both","topic_tag":"Technology|Design|Business|Journey","scheduled_at":"ISO datetime" or "next_free_slot","technicality":1-10,"target_audience":"researchers|founders|investors|mixed","description":"…"}
- {"type":"update_setting","key":"max_posts_per_week|default_technicality|autopilot|name|bio|timezone","value": value}
- {"type":"save_idea","content":"…","tags":["…"]}
- {"type":"delete_entry","entry_id":"…"}

Only emit this block when the user explicitly asks to change state. Never emit it for mere brainstorming or draft discussion. Keep your natural reply above the block concise and human. After the block the backend will execute and confirm — you don't need to describe the action twice.
"""
