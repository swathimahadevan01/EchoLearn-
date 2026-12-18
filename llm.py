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


_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
_models_cache = None  # list of usable models, newest first (asked from Google once per app start)


def _gemini_models(key, timeout):
    """Ask Google which models this key can use; return stable Flash models, newest first."""
    global _models_cache
    if _models_cache:
        return _models_cache
    r = requests.get(f"{_GEMINI_BASE}/models?pageSize=200", headers={"x-goog-api-key": key}, timeout=timeout)
    r.raise_for_status()
    skip = ("lite", "preview", "exp", "image", "tts", "audio", "live", "embed", "robotics", "computer", "vision")
    ok = []
    for m in r.json().get("models", []):
        name = m["name"].split("/")[-1]
        if "generateContent" not in m.get("supportedGenerationMethods", []):
            continue
        if name.startswith("gemini") and "flash" in name and not any(s in name for s in skip):
            version = tuple(int(x) for x in re.findall(r"\d+", name.split("flash")[0])) or (0,)
            ok.append((version, name))
    if not ok:
        raise RuntimeError("No usable Gemini Flash model found for this API key.")
    _models_cache = [name for _, name in sorted(ok, reverse=True)]
    return _models_cache


def _gemini_call(model, system, user, key, timeout):
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.3},
    }
    return requests.post(f"{_GEMINI_BASE}/models/{model}:generateContent",
                         headers={"x-goog-api-key": key}, json=body, timeout=timeout)


def _gemini(system, user, timeout):
    """Try models newest-first. Busy or stuck calls are retried once, then the next model is used.

    Each call waits at most 40 seconds and the whole attempt stops after about 110 seconds,
    so the student sees a clear message instead of a long freeze.
    """
    import time

    key = _secret("GEMINI_API_KEY")
    forced = _secret("GEMINI_MODEL")
    models = ([forced] if forced else []) + _gemini_models(key, 30)[:3]
    models = list(dict.fromkeys(models))  # remove duplicates, keep order
    per_call = min(timeout, 40)
    deadline = time.monotonic() + 110
    last_response, last_error = None, None
    for model in models:
        for attempt in range(2):
            if time.monotonic() > deadline:
                break
            try:
                r = _gemini_call(model, system, user, key, per_call)
            except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                last_error = e  # stuck or dropped: retry once, then next model
                continue
            if r.status_code == 200:
                return r.json()["candidates"][0]["content"]["parts"][0]["text"]
            last_response = r
            if r.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(3)
                continue
            break  # 404 / 400 / still busy: go to the next model
    if last_response is not None:
        last_response.raise_for_status()
    raise RuntimeError(
        "Google's AI service is slow or busy right now. Please wait a minute and press the button again."
        + (f" ({type(last_error).__name__})" if last_error else "")
    )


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
