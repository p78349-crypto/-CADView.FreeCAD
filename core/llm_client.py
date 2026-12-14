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
    "Return exactly one JSON object and nothing else. "
    "Use this schema: {\"mode\":\"assembly\"|\"separate\",\"shape\":\"box\"|\"cylinder\",\"length_mm\":number,\"width_mm\":number,\"height_mm\":number,\"radius_mm\":number,\"x_mm\":number,\"y_mm\":number,\"z_mm\":number,\"operation\":\"none\"|\"union\"|\"cut\"|\"intersect\"}. "
    "Only output a single primitive object. "
    "For a plate with a cylinder on top, return the cylinder as the same object with x/y/z positioned on the plate; do not emit a parts list. "
    "Use millimeters. Keep numbers simple and valid JSON."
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


def _normalize_single_shape(data: dict) -> dict:
    """Normalize a single primitive shape to a consistent dict."""
    if not isinstance(data, dict):
        raise LLMError(f"Expected dict for shape, got {type(data).__name__}: {data!r}")

    normalized = data.copy()
    normalized["mode"] = str(normalized.get("mode") or "assembly").lower()
    normalized["shape"] = str(normalized.get("shape") or "box").lower()
    if normalized["shape"] not in {"box", "cylinder"}:
        raise LLMError(f"Unsupported shape: {normalized['shape']!r}")

    if "operation" not in normalized:
        normalized["operation"] = "none"
    else:
        normalized["operation"] = str(normalized["operation"]).lower()

    for key in ("length_mm", "width_mm", "height_mm", "radius_mm", "x_mm", "y_mm", "z_mm"):
        if key not in normalized:
            normalized[key] = 0.0

    if normalized["shape"] == "box":
        normalized["length_mm"] = float(normalized.get("length_mm") or 10)
        normalized["width_mm"] = float(normalized.get("width_mm") or 10)
        normalized["height_mm"] = float(normalized.get("height_mm") or 10)
        normalized["radius_mm"] = 0.0
    else:
        normalized["radius_mm"] = float(normalized.get("radius_mm") or 5)
        normalized["height_mm"] = float(normalized.get("height_mm") or 10)
        normalized["length_mm"] = 0.0
        normalized["width_mm"] = 0.0

    normalized["x_mm"] = float(normalized.get("x_mm") or 0)
    normalized["y_mm"] = float(normalized.get("y_mm") or 0)
    normalized["z_mm"] = float(normalized.get("z_mm") or 0)
    return normalized


def _normalize_shape_data(data: dict) -> dict:
    """Support both legacy single-shape responses and newer part arrays."""
    if "parts" in data:
        if not isinstance(data["parts"], list):
            raise LLMError(f"Expected 'parts' to be a list, got {type(data['parts']).__name__}")
        normalized = {
            "mode": str(data.get("mode") or "assembly").lower(),
            "parts": [_normalize_single_shape(part) for part in data["parts"]],
        }
        return normalized

    normalized_single = _normalize_single_shape(data)
    return {
        "mode": str(data.get("mode") or "assembly").lower(),
        **normalized_single,
    }


def parse_shape_request(user_text: str) -> dict:
    """Ask the local model to turn user_text into shape params."""
    payload = {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_text},
        ],
        "temperature": 0.1,
        "max_tokens": 80,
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

    parsed = _extract_json(content)
    return _normalize_shape_data(parsed)
