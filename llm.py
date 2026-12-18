"""Small LLM wrapper. Works with Google Gemini (free tier) or Anthropic Claude.

Set ONE of these as an environment variable or in .streamlit/secrets.toml:
    GEMINI_API_KEY      (optional: GEMINI_MODEL)
    ANTHROPIC_API_KEY   (optional: ANTHROPIC_MODEL)
"""
import json
import os
import re

import requests


def _secret(name, default=None):
    value = os.environ.get(name)
    if value:
        return value
    try:
        import streamlit as st

        return st.secrets.get(name, default)
    except Exception:
        return default


def provider():
    if _secret("GEMINI_API_KEY"):
        return "gemini"
    if _secret("ANTHROPIC_API_KEY"):
        return "anthropic"
    return None


def _parse_json(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        if match:
            return json.loads(match.group(0))
        raise


def _gemini(system, user, timeout):
    model = _secret("GEMINI_MODEL", "gemini-2.0-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }
    r = requests.post(url, headers={"x-goog-api-key": _secret("GEMINI_API_KEY")}, json=body, timeout=timeout)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


def _anthropic(system, user, timeout):
    model = _secret("ANTHROPIC_MODEL", "claude-haiku-5-5")
    headers = {
        "x-api-key": _secret("ANTHROPIC_API_KEY"),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": model,
        "max_tokens": 3000,
        "system": system + "\nReturn ONLY valid JSON.",
        "messages": [{"role": "user", "content": user}],
    }
    r = requests.post("https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=timeout)
    r.raise_for_status()
    return r.json()["content"][0]["text"]


def ask_json(system, user, timeout=90):
    """Send a prompt and return parsed JSON. Retries once if the JSON is broken."""
    p = provider()
    if p is None:
        raise RuntimeError("No API key found. Set GEMINI_API_KEY or ANTHROPIC_API_KEY.")
    call = _gemini if p == "gemini" else _anthropic
    last_error = None
    for _ in range(2):
        try:
            return _parse_json(call(system, user, timeout))
        except (json.JSONDecodeError, KeyError) as e:
            last_error = e
    raise RuntimeError(f"The model did not return valid JSON: {last_error}")
