"""End-to-end backend tests for Sam.

Covers: auth, chat (real LLM), calendar CRUD + slot, drafts (LLM),
ideas, settings, LinkedIn connect URL, Google connect 400, auth enforcement,
and MongoDB _id leakage checks.
"""
import os
import time
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
from dotenv import load_dotenv
from pathlib import Path

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "http://localhost:8000").rstrip("/")
API = f"{BASE_URL}/api"

TEST_EMAIL = "test@example.com"
TEST_PASSWORD = "testpass123"
TEST_NAME = "Creator"


# Session-scoped bag for sharing IDs across tests
class Bag:
    token = None
    user = None
    session_id = None
    entry_id = None
    draft_id = None
    idea_id = None


bag = Bag()


def _has_mongo_id(obj):
    """Recursively check dict/list for '_id' key presence."""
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
    # Try login first; if missing, sign up.
    r = s.post(f"{API}/auth/login", json={"email": TEST_EMAIL, "password": TEST_PASSWORD}, timeout=30)
    if r.status_code != 200:
        r = s.post(f"{API}/auth/signup", json={"email": TEST_EMAIL, "password": TEST_PASSWORD, "name": TEST_NAME}, timeout=30)
        assert r.status_code == 200, f"signup failed: {r.status_code} {r.text}"
    data = r.json()
    bag.token = data["token"]
    bag.user = data["user"]
    s.headers.update({"Authorization": f"Bearer {bag.token}"})
    return data


# ---------- Health ----------
def test_health(s):
    r = s.get(f"{API}/health", timeout=15)
    assert r.status_code == 200
    assert r.json().get("ok") is True


# ---------- Auth ----------
def test_signup_or_login_success(auth):
    assert bag.token and isinstance(bag.token, str) and len(bag.token) > 20
    assert bag.user["email"] == TEST_EMAIL
    assert "id" in bag.user


def test_login_invalid(s):
    r = s.post(f"{API}/auth/login", json={"email": TEST_EMAIL, "password": "wrongpassword"}, timeout=15)
    assert r.status_code == 401


def test_auth_me(s, auth):
    r = s.get(f"{API}/auth/me", timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "user" in data and "persona" in data and "integrations" in data
    assert data["user"]["email"] == TEST_EMAIL
    # integrations should have booleans for linkedin + google
    assert isinstance(data["integrations"].get("linkedin"), bool)
    assert isinstance(data["integrations"].get("google"), bool)
    assert not _has_mongo_id(data), "MongoDB _id leaked in /auth/me"


def test_auth_enforcement_missing_token():
    r = requests.get(f"{API}/auth/me", timeout=10)
    assert r.status_code in (401, 403)


def test_auth_enforcement_calendar():
    r = requests.get(f"{API}/calendar/entries", timeout=10)
    assert r.status_code in (401, 403)


# ---------- Chat (real LLM — keep prompts tiny) ----------
def test_chat_create_session(s, auth):
    r = s.post(f"{API}/chat/sessions", timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "id" in data and data["user_id"] == bag.user["id"]
    bag.session_id = data["id"]
    assert not _has_mongo_id(data)


def test_chat_send_message_llm(s, auth):
    assert bag.session_id
    # Tiny prompt to reduce cost; expecting Sam-voice response.
    r = s.post(
        f"{API}/chat/sessions/{bag.session_id}/messages",
        json={"content": "One sentence: why are LLMs not enough for brain-native AI?"},
        timeout=90,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "assistant_message" in data and "user_message" in data
    reply = data["assistant_message"]["content"]
    assert isinstance(reply, str) and len(reply) > 20, f"LLM reply too short: {reply!r}"
    assert not _has_mongo_id(data)


def test_chat_get_messages(s, auth):
    r = s.get(f"{API}/chat/sessions/{bag.session_id}/messages", timeout=15)
    assert r.status_code == 200
    msgs = r.json()
    assert isinstance(msgs, list) and len(msgs) >= 2
    roles = {m["role"] for m in msgs}
    assert "user" in roles and "assistant" in roles
    assert not _has_mongo_id(msgs)


# ---------- Calendar ----------
def test_calendar_create(s, auth):
    sched = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    payload = {
        "channel": "linkedin",
        "topic_tag": "Brain-native AI",
        "scheduled_at": sched,
        "technicality": 7,
        "title": "TEST_ Brain-native AI vs LLM scaling",
        "description": "Short test entry for automated pytest run.",
        "target_audience": "mixed",
    }
    r = s.post(f"{API}/calendar/entries", json=payload, timeout=20)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["channel"] == "linkedin"
    assert data["topic_tag"] == "Brain-native AI"
    assert data["technicality"] == 7
    assert data["status"] == "planned"
    bag.entry_id = data["id"]
    assert not _has_mongo_id(data)


def test_calendar_list(s, auth):
    r = s.get(f"{API}/calendar/entries", timeout=15)
    assert r.status_code == 200
    entries = r.json()
    assert isinstance(entries, list)
    assert any(e["id"] == bag.entry_id for e in entries)
    assert not _has_mongo_id(entries)


def test_calendar_patch(s, auth):
    r = s.patch(
        f"{API}/calendar/entries/{bag.entry_id}",
        json={"status": "drafted", "title": "TEST_ updated title"},
        timeout=15,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "drafted"
    assert data["title"] == "TEST_ updated title"
    # GET verify persistence
    r2 = s.get(f"{API}/calendar/entries", timeout=15)
    updated = next(e for e in r2.json() if e["id"] == bag.entry_id)
    assert updated["title"] == "TEST_ updated title"


def test_calendar_suggest_slot(s, auth):
    r = s.post(f"{API}/calendar/suggest-slot", timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "scheduled_at" in data
    # must be a parseable future iso-ish string
    slot = datetime.fromisoformat(data["scheduled_at"].replace("Z", "+00:00"))
    assert slot > datetime.now(timezone.utc) - timedelta(minutes=5)


# ---------- Drafts (real LLM) ----------
def test_draft_generate_linkedin(s, auth):
    r = s.post(
        f"{API}/drafts/generate",
        json={"calendar_entry_id": bag.entry_id, "extra_instructions": "Keep it tight."},
        timeout=120,
    )
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["calendar_entry_id"] == bag.entry_id
    assert isinstance(d.get("linkedin_post_text"), str)
    assert len(d["linkedin_post_text"]) > 100, f"LLM linkedin draft too short: {len(d['linkedin_post_text'])}"
    bag.draft_id = d["id"]
    assert not _has_mongo_id(d)


def test_draft_generate_newsletter(s, auth):
    # Create a newsletter entry and generate newsletter episode
    sched = (datetime.now(timezone.utc) + timedelta(days=5)).isoformat()
    r = s.post(
        f"{API}/calendar/entries",
        json={
            "channel": "newsletter",
            "topic_tag": "Brain-native AI",
            "scheduled_at": sched,
            "technicality": 7,
            "title": "TEST_ Newsletter short episode",
            "description": "One short test episode.",
        },
        timeout=20,
    )
    assert r.status_code == 200
    entry_id = r.json()["id"]

    r2 = s.post(
        f"{API}/drafts/generate",
        json={"calendar_entry_id": entry_id, "extra_instructions": "Keep it near the lower word bound for testing."},
        timeout=180,
    )
    assert r2.status_code == 200, r2.text
    d = r2.json()
    assert isinstance(d.get("newsletter_episode_text"), str)
    assert len(d["newsletter_episode_text"]) > 200, "newsletter episode too short"

    # Cleanup: delete this entry (also deletes draft per API)
    s.delete(f"{API}/calendar/entries/{entry_id}", timeout=15)


def test_draft_alternative(s, auth):
    r = s.post(
        f"{API}/drafts/alternative",
        json={"draft_id": bag.draft_id, "which": "linkedin", "instruction": "Try shorter, punchier hook."},
        timeout=120,
    )
    assert r.status_code == 200, r.text
    alt = r.json()
    assert alt["which"] == "linkedin"
    assert isinstance(alt.get("text"), str) and len(alt["text"]) > 50


def test_draft_approve(s, auth):
    r = s.patch(f"{API}/drafts/{bag.draft_id}", json={"status": "approved"}, timeout=15)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved"
    # Verify via GET
    r2 = s.get(f"{API}/drafts/{bag.draft_id}", timeout=15)
    assert r2.status_code == 200
    assert r2.json()["status"] == "approved"


def test_drafts_list_and_get(s, auth):
    r = s.get(f"{API}/drafts", timeout=15)
    assert r.status_code == 200
    drafts = r.json()
    assert any(d["id"] == bag.draft_id for d in drafts)
    assert not _has_mongo_id(drafts)


# ---------- Ideas ----------
def test_ideas_crud(s, auth):
    r = s.post(f"{API}/ideas", json={"content": "TEST_ idea: sparse coding analogy for attention.", "tags": ["brain", "test"]}, timeout=15)
    assert r.status_code == 200, r.text
    idea = r.json()
    bag.idea_id = idea["id"]
    assert idea["content"].startswith("TEST_")

    r2 = s.get(f"{API}/ideas", timeout=15)
    assert r2.status_code == 200
    assert any(i["id"] == bag.idea_id for i in r2.json())
    assert not _has_mongo_id(r2.json())

    r3 = s.delete(f"{API}/ideas/{bag.idea_id}", timeout=15)
    assert r3.status_code == 200


# ---------- Settings ----------
def test_settings_get_and_patch(s, auth):
    r = s.get(f"{API}/settings", timeout=15)
    assert r.status_code == 200
    persona = r.json()
    assert isinstance(persona, dict)
    assert not _has_mongo_id(persona)

    new_windows = [{"day": "tue", "times": ["09:15"]}, {"day": "thu", "times": ["18:30"]}]
    r2 = s.patch(
        f"{API}/settings",
        json={
            "default_technicality": 8,
            "max_posts_per_week": 5,
            "autopilot": True,
            "posting_windows": new_windows,
        },
        timeout=15,
    )
    assert r2.status_code == 200, r2.text
    updated = r2.json()
    assert updated.get("default_technicality") == 8
    assert updated.get("max_posts_per_week") == 5
    assert updated.get("autopilot") is True
    assert updated.get("posting_windows") == new_windows
    assert not _has_mongo_id(updated)


# ---------- Integrations ----------
def test_linkedin_connect_returns_auth_url(s, auth):
    r = s.get(f"{API}/integrations/linkedin/connect", timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "auth_url" in data
    assert "linkedin.com" in data["auth_url"]


def test_google_connect_expected_400(s, auth):
    r = s.get(f"{API}/integrations/google/connect", timeout=15)
    # EXPECTED to fail because GOOGLE_CLIENT_SECRET is empty.
    assert r.status_code == 400, f"Expected 400 (GOOGLE_CLIENT_SECRET empty), got {r.status_code}: {r.text}"
    detail = r.json().get("detail", "")
    assert "Google" in detail or "GOOGLE_CLIENT_SECRET" in detail


# ---------- Cleanup (calendar delete + chat session delete) ----------
def test_calendar_delete(s, auth):
    r = s.delete(f"{API}/calendar/entries/{bag.entry_id}", timeout=15)
    assert r.status_code == 200
    # Verify gone
    r2 = s.get(f"{API}/calendar/entries", timeout=15)
    assert all(e["id"] != bag.entry_id for e in r2.json())


def test_chat_delete_session(s, auth):
    r = s.delete(f"{API}/chat/sessions/{bag.session_id}", timeout=15)
    assert r.status_code == 200
    r2 = s.get(f"{API}/chat/sessions/{bag.session_id}/messages", timeout=15)
    assert r2.status_code == 404
