# AGENTS.md — Guidance for AI Coding Agents

This file helps AI coding agents (Cursor, Copilot, Claude Code, Gemini, etc.) understand the project structure and conventions.

## Project Overview

Sam is a **chat-first AI agent + web app** that acts as a content OS for creators and founders. It lets users dump raw ideas into a chat, then generates LinkedIn posts and newsletter episodes, manages a content calendar, and auto-posts to LinkedIn.

## Architecture

```
sam/
├── backend/          # FastAPI API server
│   ├── routers/      # One file per domain (auth, chat, calendar, drafts, etc.)
│   ├── tests/        # End-to-end integration tests (requires live server)
│   ├── server.py     # FastAPI app entry point
│   ├── models.py     # All Pydantic models
│   ├── persona.py    # AI persona system prompt builder + DEFAULT_PERSONA
│   ├── chat_actions.py  # Sam action execution (add_entry, save_idea, update_setting)
│   ├── autopilot.py  # APScheduler background job for auto-posting
│   ├── llm.py        # OpenAI SDK wrapper (one_shot + chat)
│   ├── auth.py       # JWT helpers + current_user dependency
│   └── db.py         # Motor (async MongoDB) connection
└── frontend/         # React 19 SPA
    └── src/
        ├── pages/    # One file per route (Chat, Calendar, Drafts, Ideas, Settings, Login)
        ├── components/  # AppShell (nav + layout) + shadcn/ui primitives
        ├── hooks/    # Custom React hooks (use-toast)
        └── lib/      # api.js (axios instance with auth header)
```

## Key Conventions

### Backend
- All routers live in `backend/routers/` — one file per resource domain.
- Pydantic models (In/Out/Patch variants) are all in `backend/models.py`.
- The DB connection is a single Motor client in `backend/db.py`. Never import `pymongo` directly.
- All responses exclude `_id` (MongoDB internal field) — verified in tests.
- The `channel` field uses `"linkedin"` or `"newsletter"` (not "substack" or "beyond_llms").
- The draft text field for long-form is `newsletter_episode_text` (not `substack_episode_text`).

### Frontend
- All API calls go through `src/lib/api.js` (axios with `Authorization: Bearer <token>`).
- Pages are flat files in `src/pages/` — no nested routing folders.
- UI uses Tailwind + shadcn/ui components from `src/components/ui/`.
- The color palette is pure black (`#000`), electric blue (`#00b3ff`), and sharp orange (`#ff9900`).

### Tests
- Tests in `backend/tests/` are **integration tests** that require a running server + MongoDB.
- `test_sam_chat_actions.py` skips gracefully if `REACT_APP_BACKEND_URL` is not set.
- Test email: `test@example.com`, Test name: `Creator`.

## Environment Variables

All secrets live in `backend/.env`. See `backend/.env.example` for the full list.
Required: `MONGO_URL`, `DB_NAME`, `JWT_SECRET`, `LLM_API_KEY`, `CORS_ORIGINS`.
Optional (for OAuth): `LINKEDIN_CLIENT_ID/SECRET`, `GOOGLE_CLIENT_ID/SECRET`.
