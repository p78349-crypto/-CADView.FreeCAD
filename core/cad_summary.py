"""Utilities for summarizing imported CAD objects into a compact JSON structure.

This is the first step in the next feature phase: turning a CAD file into
structured metadata that can be sent to the local LLM for explanation and chat
queries.
"""
from __future__ import annotations

from typing import Any


def build_summary_from_objects(cad_data: dict[str, Any]) -> dict[str, Any]:
    """Normalize a CAD export into a summary payload for LLM prompting.

    The structure is intentionally simple and stable so later chat features can
    query a single dictionary instead of raw CAD internals.
    """
    objects = cad_data.get("objects") or []
    if not isinstance(objects, list):
        raise ValueError("CAD summary objects must be a list")

    normalized_parts = []
    for index, obj in enumerate(objects, start=1):
        if not isinstance(obj, dict):
            continue
        normalized_parts.append(
            {
                "index": index,
                "name": str(obj.get("name") or f"Part{index}"),
                "type": str(obj.get("type") or "unknown"),
                "volume_mm3": float(obj.get("volume_mm3") or 0.0),
                "material": str(obj.get("material") or "unknown"),
                "location": obj.get("location") or {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0},
                "parent": obj.get("parent") or None,
            }
        )

    return {
        "file_name": str(cad_data.get("file_name") or "unknown"),
        "object_count": len(normalized_parts),
        "parts": normalized_parts,
        "summary": (
            f"This CAD file contains {len(normalized_parts)} objects. "
            f"The main parts are summarized for chat-based explanation."
        ),
    }


def build_summary_prompt(summary: dict[str, Any], user_question: str) -> str:
    """Create a compact prompt to explain a CAD summary to the LLM."""
    file_name = summary.get("file_name") or "unknown"
    object_count = summary.get("object_count") or 0
    part_count = len((summary.get("parts") or []))

    prompt = [
        "당신은 CAD 도면 설명 도우미입니다.",
        "다음은 구조화된 CAD 요약입니다.",
        f"파일: {file_name}",
        f"객체 수: {object_count}",
        f"요약된 부품 수: {part_count}",
        "",
        "다음 형식으로 핵심 정보를 정리해 주세요:",
        "1. 전체 도면 요약",
        "2. 주요 부품 설명",
        "3. 조립 구조 및 의미",
        "4. 핵심 특징",
        "5. 사용자 질문에 대한 답변",
        "",
        f"사용자 질문: {user_question}",
        "",
        "정확하게 실무용 설명을 해주세요.",
    ]
    return "\n".join(prompt)
