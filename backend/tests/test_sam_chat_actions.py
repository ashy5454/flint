"""Focused tests for iteration 2: chat-actions execution, Google connect fix,
and a quick regression smoke on the core flows (auth, calendar, drafts).

Keeps LLM prompts as short as possible. Each chat action test uses a clear
imperative so Sam emits a ```sam-action block.
"""
import os
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
load_dotenv(Path(__file__).resolve().parents[2] / "frontend" / ".env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "").rstrip("/")
if not BASE_URL:
    pytest.skip("REACT_APP_BACKEND_URL not set — skipping live server tests", allow_module_level=True)
API = f"{BASE_URL}/api"

TEST_EMAIL = "test@example.com"
TEST_PASSWORD = "testpass123"
TEST_NAME = "Creator"


class Bag:
    token = None
    user = None
    session_id = None
    entry_id = None
    draft_id = None
    added_entry_title = None


bag = Bag()


def _has_mongo_id(obj):
    if isinstance(obj, dict):
        if "_id" in obj:
            return True
        return any(_has_mongo_id(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_has_mongo_id(x) for x in obj)
    return False


@pytest.fixture(scope="module")
def s():
    sess = requests.Session()
    sess.headers.update({"Content-Type": "application/json"})
    return sess


@pytest.fixture(scope="module")
def auth(s):
    r = s.post(f"{API}/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}, timeout=30)
    if r.status_code != 200:
        r = s.post(f"{API}/auth/signup",
                   json={"email": TEST_EMAIL, "password": TEST_PASSWORD, "name": TEST_NAME}, timeout=30)
        assert r.status_code == 200, f"signup failed: {r.status_code} {r.text}"
    data = r.json()
    bag.token = data["token"]
    bag.user = data["user"]
    s.headers.update({"Authorization": f"Bearer {bag.token}"})
    return data


def _send(s, text, retries=1):
    """Send a chat message; retry once with a more imperative prompt if no action was executed."""
    r = s.post(
        f"{API}/chat/sessions/{bag.session_id}/messages",
        json={"content": text},
        timeout=120,
    )
    assert r.status_code == 200, r.text
    return r.json()


# ---------- Regression smoke: login + me ----------
def test_login_regression(auth):
    assert bag.token and bag.user["email"] == TEST_EMAIL


def test_login_invalid_regression(s):
    r = s.post(f"{API}/auth/login", json={"email": TEST_EMAIL, "password": "wrongpass"}, timeout=15)
    assert r.status_code == 401


# ---------- Chat session bootstrap ----------
def test_create_chat_session(s, auth):
    r = s.post(f"{API}/chat/sessions", timeout=20)
    assert r.status_code == 200, r.text
    bag.session_id = r.json()["id"]
    assert not _has_mongo_id(r.json())


# ---------- New Feature 1: add_entry via chat action ----------
def test_chat_action_add_calendar_entry(s, auth):
    title = f"TEST_ Brain-native AI vs Scaling {int(time.time())}"
    bag.added_entry_title = title
    prompt = (
        f"Add a LinkedIn post to my calendar titled '{title}' about brain-native AI "
        f"at the next free slot, technicality 7. Reply in one short sentence."
    )
    data = _send(s, prompt)
    reply = data["assistant_message"]["content"]
    print(f"ADD_ENTRY reply: {reply!r}")

    # Fallback retry with a very direct imperative if no confirmation line
    if "📅" not in reply and "Added" not in reply:
        fallback = (
            f"Please add this post to my calendar now: title='{title}', "
            f"channel=linkedin, topic_tag='Brain-native AI', technicality=7, "
            f"scheduled_at=next_free_slot. One-sentence confirm."
        )
        data = _send(s, fallback)
        reply = data["assistant_message"]["content"]
        print(f"ADD_ENTRY retry reply: {reply!r}")

    # Assert calendar has the new entry regardless of confirmation phrasing
    r = s.get(f"{API}/calendar/entries", timeout=15)
    assert r.status_code == 200
    entries = r.json()
    match = next((e for e in entries if e.get("title") == title), None)
    assert match is not None, (
        f"New calendar entry '{title}' not found after chat action. "
        f"Reply was: {reply[:400]}"
    )
    bag.entry_id = match["id"]
    assert match["channel"] == "linkedin"
    assert match.get("technicality") == 7
    assert not _has_mongo_id(entries)
    # Soft assertion on confirmation line
    assert ("📅" in reply) or ("Added" in reply) or ("added" in reply), \
        f"No visible confirmation line in reply: {reply[:300]}"


# ---------- New Feature 2: update_setting max_posts_per_week ----------
def test_chat_action_update_max_posts(s, auth):
    data = _send(s, "Change my max posts per week to 6. One-sentence reply.")
    reply = data["assistant_message"]["content"]
    print(f"MAX_POSTS reply: {reply!r}")

    r = s.get(f"{API}/settings", timeout=15)
    assert r.status_code == 200
    persona = r.json()
    if persona.get("max_posts_per_week") != 6:
        # Retry imperative
        data = _send(s, "Set my max_posts_per_week setting to 6. Confirm briefly.")
        print(f"MAX_POSTS retry reply: {data['assistant_message']['content']!r}")
        r = s.get(f"{API}/settings", timeout=15)
        persona = r.json()
    assert persona.get("max_posts_per_week") == 6, f"persona={persona}"


# ---------- New Feature 3: update_setting autopilot=true ----------
def test_chat_action_turn_autopilot_on(s, auth):
    data = _send(s, "Turn autopilot on. One sentence.")
    reply = data["assistant_message"]["content"]
    print(f"AUTOPILOT reply: {reply!r}")

    r = s.get(f"{API}/settings", timeout=15)
    persona = r.json()
    if persona.get("autopilot") is not True:
        data = _send(s, "Enable autopilot (set autopilot=true). Short confirm.")
        print(f"AUTOPILOT retry reply: {data['assistant_message']['content']!r}")
        r = s.get(f"{API}/settings", timeout=15)
        persona = r.json()
    assert persona.get("autopilot") is True, f"persona={persona}"


# ---------- New Feature 4: save_idea ----------
def test_chat_action_save_idea(s, auth):
    idea_text = "sparse representations could reduce interference during learning"
    data = _send(
        s,
        f"Save this idea: {idea_text}. One-sentence confirmation.",
    )
    reply = data["assistant_message"]["content"]
    print(f"SAVE_IDEA reply: {reply!r}")

    r = s.get(f"{API}/ideas", timeout=15)
    assert r.status_code == 200
    ideas = r.json()
    match = next(
        (i for i in ideas if idea_text.lower() in (i.get("content") or "").lower()),
        None,
    )
    if match is None:
        data = _send(s, f"Please save this as an idea in my library: '{idea_text}'. Confirm briefly.")
        print(f"SAVE_IDEA retry reply: {data['assistant_message']['content']!r}")
        r = s.get(f"{API}/ideas", timeout=15)
        ideas = r.json()
        match = next(
            (i for i in ideas if idea_text.lower() in (i.get("content") or "").lower()),
            None,
        )
    assert match is not None, f"Idea not saved. Ideas={ideas}"
    assert match.get("source") == "chat", f"Expected source='chat', got {match.get('source')!r}"
    # Cleanup this idea
    s.delete(f"{API}/ideas/{match['id']}", timeout=10)


# ---------- New Feature 5: Google connect now returns auth_url ----------
def test_google_connect_returns_auth_url(s, auth):
    r = s.get(f"{API}/integrations/google/connect", timeout=15)
    assert r.status_code == 200, f"Expected 200 now that GOOGLE_CLIENT_SECRET is set. Got {r.status_code}: {r.text}"
    data = r.json()
    assert "auth_url" in data, f"response missing auth_url: {data}"
    assert "accounts.google.com" in data["auth_url"], f"bad auth_url: {data['auth_url']}"
    # sanity: includes required oauth params
    url = data["auth_url"]
    assert "client_id=" in url
    assert "redirect_uri=" in url
    assert "scope=" in url
    assert "state=" in url


# ---------- Regression smoke: calendar create + draft generate + approve + delete ----------
def test_regression_calendar_create_draft_approve_delete(s, auth):
    # Create
    sched = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    r = s.post(
        f"{API}/calendar/entries",
        json={
            "channel": "linkedin",
            "topic_tag": "Brain-native AI",
            "scheduled_at": sched,
            "technicality": 6,
            "title": "TEST_ regression entry",
            "description": "regression",
            "target_audience": "mixed",
        },
        timeout=20,
    )
    assert r.status_code == 200, r.text
    entry = r.json()
    assert not _has_mongo_id(entry)
    eid = entry["id"]

    # Generate draft (real LLM)
    r2 = s.post(
        f"{API}/drafts/generate",
        json={"calendar_entry_id": eid, "extra_instructions": "Keep it tight."},
        timeout=120,
    )
    assert r2.status_code == 200, r2.text
    d = r2.json()
    assert isinstance(d.get("linkedin_post_text"), str) and len(d["linkedin_post_text"]) > 100
    assert not _has_mongo_id(d)
    did = d["id"]

    # Approve
    r3 = s.patch(f"{API}/drafts/{did}", json={"status": "approved"}, timeout=15)
    assert r3.status_code == 200
    assert r3.json()["status"] == "approved"

    # Delete entry (should cascade)
    r4 = s.delete(f"{API}/calendar/entries/{eid}", timeout=15)
    assert r4.status_code == 200

    # Verify gone
    r5 = s.get(f"{API}/calendar/entries", timeout=15)
    assert all(e["id"] != eid for e in r5.json())


# ---------- Cleanup: delete the chat-action-added entry + session ----------
def test_cleanup(s, auth):
    if bag.entry_id:
        s.delete(f"{API}/calendar/entries/{bag.entry_id}", timeout=15)
    if bag.session_id:
        s.delete(f"{API}/chat/sessions/{bag.session_id}", timeout=15)
    # Revert autopilot to false to avoid leaving test user in posting state
    s.patch(f"{API}/settings", json={"autopilot": False}, timeout=15)
