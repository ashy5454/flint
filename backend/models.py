"""Pydantic models for API I/O. Internal storage uses plain dicts."""
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, EmailStr, ConfigDict
import uuid


def _uid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------- Auth ----------
class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6)
    name: Optional[str] = None


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class AuthOut(BaseModel):
    token: str
    user: Dict[str, Any]


# ---------- Chat ----------
class ChatMessageIn(BaseModel):
    content: str
    session_id: Optional[str] = None


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=_uid)
    session_id: str
    role: str  # "user" | "assistant"
    content: str
    created_at: datetime = Field(default_factory=_now)


class ChatSession(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=_uid)
    user_id: str
    title: str = "New chat"
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


# ---------- Calendar ----------
class CalendarEntryIn(BaseModel):
    channel: str  # "linkedin" | "newsletter"
    topic_tag: str
    scheduled_at: datetime
    target_audience: Optional[str] = "mixed"
    technicality: int = 6
    title: str
    description: Optional[str] = ""


class CalendarEntry(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=_uid)
    user_id: str
    channel: str
    topic_tag: str
    scheduled_at: datetime
    target_audience: str = "mixed"
    technicality: int = 6
    title: str
    description: str = ""
    status: str = "planned"  # planned | drafted | approved | scheduled | posted | skipped
    draft_id: Optional[str] = None
    linkedin_post_urn: Optional[str] = None
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class CalendarEntryPatch(BaseModel):
    channel: Optional[str] = None
    topic_tag: Optional[str] = None
    scheduled_at: Optional[datetime] = None
    target_audience: Optional[str] = None
    technicality: Optional[int] = None
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[str] = None


# ---------- Drafts ----------
class DraftGenerateIn(BaseModel):
    calendar_entry_id: str
    extra_instructions: Optional[str] = ""


class DraftAlternativeIn(BaseModel):
    draft_id: str
    which: str = "linkedin"  # linkedin | newsletter
    instruction: Optional[str] = "Try a different angle"


class Draft(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=_uid)
    user_id: str
    calendar_entry_id: str
    linkedin_post_text: str = ""
    newsletter_episode_text: str = ""
    alternatives: List[Dict[str, Any]] = Field(default_factory=list)
    status: str = "draft"  # draft | approved | rejected
    feedback: str = ""
    created_at: datetime = Field(default_factory=_now)
    updated_at: datetime = Field(default_factory=_now)


class DraftPatch(BaseModel):
    linkedin_post_text: Optional[str] = None
    newsletter_episode_text: Optional[str] = None
    status: Optional[str] = None
    feedback: Optional[str] = None


# ---------- Ideas ----------
class IdeaIn(BaseModel):
    content: str
    source: str = "manual"  # manual | chat | email
    tags: List[str] = Field(default_factory=list)


class Idea(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=_uid)
    user_id: str
    source: str
    content: str
    tags: List[str] = Field(default_factory=list)
    used_in: Optional[str] = None
    created_at: datetime = Field(default_factory=_now)


# ---------- Persona / Settings ----------
class PersonaPatch(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    default_technicality: Optional[int] = None
    max_posts_per_week: Optional[int] = None
    posting_windows: Optional[List[Dict[str, Any]]] = None
    autopilot: Optional[bool] = None
    tone_mix: Optional[Dict[str, int]] = None
    timezone: Optional[str] = None
    topics: Optional[List[str]] = None
    channels: Optional[List[str]] = None
