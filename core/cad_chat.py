"""Chat-oriented CAD summary helpers.

This file prepares a CAD summary and user question into a compact prompt that a
local LLM can answer in a structured way.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from core.cad_loader import summarize_cad_file
from core.cad_summary import build_summary_prompt
from core.change_plan import build_change_plan, build_change_plan_prompt


def build_cad_chat_payload(file_path: str | Path, question: str) -> dict[str, Any]:
    """Create a prompt-ready payload for a CAD question."""
    summary = summarize_cad_file(file_path)
    prompt = build_summary_prompt(summary, question)
    return {
        "file_name": summary.get("file_name") or Path(file_path).name,
        "summary": summary,
        "question": question,
        "prompt": prompt,
    }


def build_change_chat_payload(file_path: str | Path, question: str) -> dict[str, Any]:
    """Combine summary, request parsing, and change-planning for real revisions."""
    summary = summarize_cad_file(file_path)
    plan = build_change_plan(summary, question)
    prompt = build_change_plan_prompt(summary, plan)
    return {
        "file_name": summary.get("file_name") or Path(file_path).name,
        "summary": summary,
        "question": question,
        "change_request": plan["request"],
        "change_plan": plan,
        "prompt": prompt,
    }
