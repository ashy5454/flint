<div align="center">

![Flint Banner](docs/images/flint_banner.svg)

**Agentic Content OS**

*Dump your raw thoughts into a chat. Flint turns them into polished LinkedIn posts, schedules them, and publishes automatically — while you do something else.*

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](backend/)
[![React](https://img.shields.io/badge/React-18-61dafb)](frontend/)
[![LLM](https://img.shields.io/badge/LLM-OpenAI%20%7C%20Gemini%20%7C%20OpenRouter-orange)](backend/llm.py)
[![by Yudi Labs](https://img.shields.io/badge/by-Yudi%20Labs-0c0a08)](https://yudi.co.in)

</div>

---

## What is Flint?

Most content tools start with a blank page. Flint starts with a conversation.

```
You: "had a thought about why most AI products fail at retention"
Flint: here are three LinkedIn angles — pick one or I'll blend them
You: "blend 1 and 3, make it punchy"
Flint: done. scheduled for Tuesday 9am. autopilot will post it.
```

No editor. No scheduler tab. No copy-paste between tools. One chat, from thought to published post.

- **Chat-first** — refine content through conversation, not forms
- **Autopilot** — approve drafts once, Flint posts at the right time automatically
- **Any LLM** — OpenAI, Gemini, OpenRouter, DeepSeek, local Ollama
- **Self-hostable** — Docker Compose, your own MongoDB, your own keys

---

## Quickstart

```bash
git clone https://github.com/ashy5454/flint
cd flint
cp backend/.env.example backend/.env   # fill in your keys
docker-compose up
```

Open `http://localhost:3000`.

**Without Docker:**

```bash
# Backend
cd backend
pip install -r requirements.txt
uvicorn server:app --reload

# Frontend (separate terminal)
cd frontend
npm install && npm start
```

---

## How it works

```
┌─────────────────────────────────────────────┐
│              CHAT INTERFACE                 │
│   "I want to post about X"                  │
└───────────────────┬─────────────────────────┘
                    │
                    ▼
          ┌──────────────────┐
          │   IDEA CAPTURE   │  extracts topic, angle, tone from conversation
          └────────┬─────────┘
                   │
                   ▼
          ┌──────────────────┐
          │  DRAFT WRITER    │  LLM generates post variants
          │                  │  chat loop for refinement
          └────────┬─────────┘
                   │
                   ▼
          ┌──────────────────┐
          │    CALENDAR      │  pick a slot or let Flint suggest one
          └────────┬─────────┘
                   │  approve
                   ▼
          ┌──────────────────┐
          │    AUTOPILOT     │  ticks every 60s
          │                  │  posts approved drafts via LinkedIn UGC API
          └──────────────────┘
```

---

## Stack

| Layer | Tech |
|---|---|
| Backend | FastAPI, Python 3.11, APScheduler |
| Frontend | React 18, Tailwind, Radix UI |
| Database | MongoDB (Motor async driver) |
| Auth | JWT + bcrypt |
| LLM | OpenAI-compatible — any provider |
| Posting | LinkedIn UGC API, Google OAuth |
| Deploy | Docker Compose / Railway |

---

## Configuration

Copy `backend/.env.example` to `backend/.env`:

```env
MONGO_URL=mongodb://localhost:27017
DB_NAME=flint
JWT_SECRET=generate_a_long_random_string_here

# LLM — any OpenAI-compatible provider
LLM_API_KEY=your_key_here
LLM_MODEL=gpt-4o-mini
LLM_BASE_URL=

# LinkedIn OAuth
LINKEDIN_CLIENT_ID=
LINKEDIN_CLIENT_SECRET=
LINKEDIN_REDIRECT_URI=http://localhost:8000/api/linkedin/callback
```

**Using Gemini:**
```env
LLM_MODEL=gemini-2.5-flash
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
```

**Using OpenRouter:**
```env
LLM_MODEL=openai/gpt-4o
LLM_BASE_URL=https://openrouter.ai/api/v1
```

---

## File layout

```
backend/
  server.py             FastAPI entry point
  autopilot.py          APScheduler — posts approved drafts every 60s
  llm.py                OpenAI-compatible LLM wrapper
  auth.py               JWT auth
  db.py                 MongoDB connection
  models.py             Pydantic models
  persona.py            User persona + tone settings
  routers/
    chat_router.py      Chat → draft generation
    drafts_router.py    Draft CRUD
    calendar_router.py  Scheduling
    linkedin_router.py  LinkedIn OAuth + posting
    ideas_router.py     Idea capture

frontend/
  src/
    components/         Radix UI component library
    pages/              Chat, Calendar, Drafts, Settings

docker-compose.yml      One-command local stack
```

---

## Roadmap

- [ ] Twitter / X posting
- [ ] Instagram caption generation
- [ ] Multi-account support
- [ ] Analytics (reach, engagement per post)
- [ ] Team workspaces

PRs welcome. If you add a new platform, open a PR and it ships.

---

## Inspired by

- [ARIA by Yudi Labs](https://github.com/ashy5454/aria) — agentic loop pattern
- [EchoRegent by Yudi Labs](https://github.com/ashy5454/echoregent) — conversation memory layer

---

## License

MIT — see [LICENSE](LICENSE).

<div align="center">
<sub>Built at Yudi Labs, Hyderabad · <a href="https://yudi.co.in">yudi.co.in</a></sub>
</div>
