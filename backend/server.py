"""Sam backend — FastAPI entry."""
import os
import logging
from pathlib import Path

from fastapi import FastAPI, APIRouter
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

from routers.auth_router import router as auth_router
from routers.chat_router import router as chat_router
from routers.calendar_router import router as calendar_router
from routers.drafts_router import router as drafts_router
from routers.ideas_router import router as ideas_router
from routers.settings_router import router as settings_router
from routers.linkedin_router import router as linkedin_router
from routers.google_router import router as google_router
from db import close as close_db
import autopilot as autopilot_mod

app = FastAPI(title="Sam — Agentic Content OS")

api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"message": "Sam is online.", "model": os.environ.get("LLM_MODEL", "gpt-4o-mini")}


@api.get("/health")
async def health():
    return {"ok": True}


app.include_router(api)
app.include_router(auth_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(calendar_router, prefix="/api")
app.include_router(drafts_router, prefix="/api")
app.include_router(ideas_router, prefix="/api")
app.include_router(settings_router, prefix="/api")
app.include_router(linkedin_router, prefix="/api")
app.include_router(google_router, prefix="/api")

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("sam")


@app.on_event("startup")
async def _startup():
    autopilot_mod.start()


@app.on_event("shutdown")
async def _shutdown():
    autopilot_mod.stop()
    close_db()
