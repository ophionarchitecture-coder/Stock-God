"""Optional AI explanations via a free-tier API (Google Gemini or Groq).

No key is bundled. Add a free key from ai.google.dev (Gemini) or console.groq.com
to .streamlit/secrets.toml as GEMINI_API_KEY or GROQ_API_KEY and the AI features
switch on automatically; without a key the app uses its built-in explanations.
"""

from __future__ import annotations

import os
from pathlib import Path

import requests

SECRETS_PATH = Path(__file__).resolve().parents[1] / ".streamlit" / "secrets.toml"

GEMINI_MODELS = ["gemini-flash-latest", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
POLLINATIONS_URL = "https://text.pollinations.ai/openai"


def _secret(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    try:
        import tomllib
        if SECRETS_PATH.exists():
            value = tomllib.loads(SECRETS_PATH.read_text(encoding="utf-8")).get(name)
            if value:
                return str(value)
    except Exception:
        pass
    return None


def available() -> bool:
    """Always true: a free keyless endpoint is used when no key is configured."""
    return True


def provider() -> str:
    if _secret("GEMINI_API_KEY"):
        return "Google Gemini (free-tier key)"
    if _secret("GROQ_API_KEY"):
        return "Groq (free-tier key)"
    return "free community endpoint (no key needed)"


def explain(prompt: str, system: str = "You are a concise market analyst. "
            "Use only the numbers given; never invent prices.") -> str:
    """Ask a free AI model: your key if configured, otherwise the keyless endpoint."""
    gemini, groq = _secret("GEMINI_API_KEY"), _secret("GROQ_API_KEY")
    try:
        if gemini:
            for model in GEMINI_MODELS:
                try:
                    r = requests.post(GEMINI_URL.format(model=model), params={"key": gemini}, json={
                        "system_instruction": {"parts": [{"text": system}]},
                        "contents": [{"parts": [{"text": prompt}]}],
                    }, timeout=40)
                    if r.ok:
                        return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
                except Exception:
                    continue
        if groq:
            r = requests.post(GROQ_URL, headers={"Authorization": f"Bearer {groq}"}, json={
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": prompt}],
            }, timeout=40)
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        pass  # fall through to the keyless endpoint
    try:
        r = requests.post(POLLINATIONS_URL, json={
            "model": "openai-fast",
            "messages": [{"role": "user", "content": f"{system}\n\n{prompt}"}],
        }, timeout=45)
        if not r.ok:
            return ("The free AI endpoint is busy or rate-limited (about one reply per "
                    "45 seconds). Try again in a minute, or add a free Gemini/Groq key "
                    "for reliable answers.")
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        return f"AI request failed: {exc}"
