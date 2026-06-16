"""LLM wrapper using the official OpenAI SDK.

This standardizes the backend to support any OpenAI-compatible API
(OpenAI, DeepSeek, OpenRouter, Anthropic via proxy, local Ollama, etc.).

Set LLM_API_KEY in your environment (or backend/.env).
Optionally override the model via LLM_MODEL (default: gemini-2.5-pro).
Optionally override the base URL via LLM_BASE_URL.
"""
import os
from typing import List, Optional

from openai import AsyncOpenAI


def _client() -> AsyncOpenAI:
    api_key = os.environ.get("LLM_API_KEY", "")
    if not api_key:
        raise RuntimeError(
            "LLM_API_KEY is not set. "
            "Add it to your backend/.env file."
        )
    
    base_url = os.environ.get("LLM_BASE_URL")
    # If base_url is set, we pass it. If it's empty/None, OpenAI uses default (api.openai.com)
    # But wait, if they are using Gemini via OpenAI SDK, they need the google base URL, or OpenRouter URL.
    # We will pass base_url only if it is truthy.
    kwargs = {"api_key": api_key}
    if base_url:
        kwargs["base_url"] = base_url

    return AsyncOpenAI(**kwargs)


def _model() -> str:
    # Default to a generic fast model if not specified
    return os.environ.get("LLM_MODEL", "gpt-4o-mini")


async def send_with_history(
    session_id: str,
    system_prompt: str,
    history: List[dict],
    user_text: str,
) -> str:
    """Send a user message to the LLM, replaying the last 20 turns as context."""
    client = _client()
    
    # Construct OpenAI format messages
    messages = [{"role": "system", "content": system_prompt}]
    
    # Our DB format is already `role: "user" | "assistant"` with `content: str`
    # which maps exactly 1:1 with the OpenAI SDK format.
    for msg in history[-20:]:
        # Fallback to map "model" to "assistant" just in case old DB entries exist
        role = "assistant" if msg["role"] == "model" else msg["role"]
        messages.append({"role": role, "content": msg["content"]})
        
    # Append the new user message
    messages.append({"role": "user", "content": user_text})

    response = await client.chat.completions.create(
        model=_model(),
        messages=messages,
    )
    return response.choices[0].message.content or ""


async def one_shot(
    system_prompt: str,
    user_text: str,
    session_id: Optional[str] = None,
) -> str:
    """One-shot generation with no history."""
    client = _client()
    
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_text}
    ]
    
    response = await client.chat.completions.create(
        model=_model(),
        messages=messages,
    )
    return response.choices[0].message.content or ""
