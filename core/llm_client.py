"""Client for the local llama-server OpenAI-compatible endpoint.

Converts a natural-language shape description into a strict JSON
parameter dict. No external/paid API is used - this only talks to
a localhost server (see scripts/start_llm_server.bat).
"""
from __future__ import annotations

import json
import re

import requests

from core.config import LLM_BASE_URL, REQUEST_TIMEOUT_SEC


class LLMError(RuntimeError):
    """Raised when the local LLM call fails or returns bad output."""


SYSTEM_PROMPT = (
    "You convert a short shape request into JSON only. "
    "Output strictly one JSON object, no prose, no markdown fences. "
    "Schema: {\"shape\": \"box|cylinder\", "
    "\"length_mm\": number, \"width_mm\": number, "
    "\"height_mm\": number, \"radius_mm\": number}. "
    "For box, fill length_mm/width_mm/height_mm (radius_mm=0). "
    "For cylinder, fill radius_mm/height_mm "
    "(length_mm=0, width_mm=0). "
    "Use millimeters. If a value is missing, use a sensible "
    "default (10)."
)


def _extract_json(text: str) -> dict:
    """Pull the first {...} JSON object out of raw LLM text."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise LLMError(f"No JSON object found in LLM output: {text!r}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise LLMError(f"Invalid JSON from LLM: {exc}") from exc


def parse_shape_request(user_text: str) -> dict:
    """Ask the local model to turn user_text into shape params."""
    payload = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
        "temperature": 0.1,
        "max_tokens": 200,
    }
    url = f"{LLM_BASE_URL}/chat/completions"
    try:
        resp = requests.post(
            url, json=payload, timeout=REQUEST_TIMEOUT_SEC
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise LLMError(
            f"Could not reach local LLM server at {url}: {exc}"
        ) from exc

    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError) as exc:
        raise LLMError(f"Unexpected LLM response shape: {data}") from exc

    return _extract_json(content)
