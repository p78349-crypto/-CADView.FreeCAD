"""Rank likely CAD modification targets from a summary and user request."""
from __future__ import annotations

from typing import Any

from core.change_request import build_change_request


def _target_match_score(
    name: str,
    part_type: str,
    target_part: str,
) -> tuple[float, bool]:
    """Reward explicit part matches before generic region clues."""
    if not target_part:
        return 0.0, False

    name_lower = name.lower()
    part_type_lower = part_type.lower()
    target_lower = target_part.lower()

    score = 0.0
    matched = False

    if part_type_lower == target_lower:
        score += 0.65
        matched = True
    if target_lower in name_lower:
        score += 0.5
        matched = True

    if target_lower == "support" and "support" in name_lower:
        score += 0.35
    if target_lower == "bracket" and "bracket" in name_lower:
        score += 0.35
    if target_lower == "hole" and "hole" in name_lower:
        score += 0.35
    if target_lower == "plate" and "plate" in name_lower:
        score += 0.35

    return score, matched


def _region_bias(target_region: str, x: float, y: float) -> float:
    """Bias toward the user-requested region while preserving coordinates."""
    if target_region == "right_top":
        bias = 0.0
        if x > 0 and y > 0:
            bias += 0.25
        bias += min(0.25, max(0.0, (x + y) / 1000.0))
        return bias
    if target_region == "right":
        return 0.2 if x > 0 else 0.0
    if target_region == "top":
        return 0.2 if y > 0 else 0.0
    return 0.0


def build_change_plan(
    summary: dict[str, Any],
    user_text: str,
) -> dict[str, Any]:
    """Return ranked candidate parts for a likely design modification.

    This is intentionally lightweight but realistic: the goal is to rank the
    most plausible CAD entities based on their names, types, and spatial
    metadata.
    """
    request = build_change_request(user_text)
    parts = summary.get("parts") or []

    candidates = []
    target_part = str(request.get("target_part") or "").lower()

    for part in parts:
        if not isinstance(part, dict):
            continue

        name = str(part.get("name") or "unknown")
        part_type = str(part.get("type") or "unknown")
        location = part.get("location") or {}
        x = float(location.get("x_mm", 0.0) or 0.0)
        y = float(location.get("y_mm", 0.0) or 0.0)
        z = float(location.get("z_mm", 0.0) or 0.0)

        score = 0.2
        if part_type.lower() in {
            "bracket",
            "hole",
            "plate",
            "feature",
            "support",
        }:
            score += 0.25
        if (
            "bracket" in name.lower()
            or "hole" in name.lower()
            or "support" in name.lower()
        ):
            score += 0.3

        target_score, explicit_target_match = _target_match_score(
            name,
            part_type,
            target_part,
        )
        score += target_score
        score += _region_bias(request["target_region"], x, y)

        if request["reference_frame"] == "x" and x != 0:
            score += 0.15
        if request["operation"] == "move":
            score += 0.1

        if (
            "support" in name.lower()
            and request["target_region"] == "right_top"
            and x > 0
            and y > 0
        ):
            score += 0.15

        reason = (
            f"{part_type} in likely modification region "
            f"({request['target_region']}) with position x={x} y={y}"
        )
        candidates.append(
            {
                "part_name": name,
                "part_type": part_type,
                "location": {"x_mm": x, "y_mm": y, "z_mm": z},
                "score": round(min(score, 1.0), 3),
                "is_target_match": explicit_target_match,
                "reason": reason,
            }
        )

    candidates.sort(
        key=lambda item: (
            item["is_target_match"],
            item["score"],
            item["part_name"].lower(),
        ),
        reverse=True,
    )
    best = candidates[0] if candidates else {
        "part_name": "unknown",
        "score": 0.0,
    }

    result = {
        "request": request,
        "candidates": candidates,
        "best_candidate": best,
        "confidence": round(best.get("score", 0.0), 3),
        "summary": (
            "Targeting "
            f"{best.get('part_name', 'unknown')} as the most likely CAD "
            "change region."
        ),
    }
    return result


def build_change_plan_prompt(
    summary: dict[str, Any],
    plan: dict[str, Any],
) -> str:
    """Create a prompt that tells the LLM which CAD part is likely target."""
    request = plan.get("request") or {}
    best = plan.get("best_candidate") or {"part_name": "unknown", "score": 0.0}
    candidates = plan.get("candidates") or []
    file_name = summary.get("file_name") or "unknown"

    prompt = [
        "당신은 CAD 설계 변경 분석 전문가입니다.",
        "아래는 업로드된 CAD 요약과 사용자 변경 요청입니다.",
        "",
        f"파일: {file_name}",
        f"사용자 요청: {request.get('raw_text') or 'unknown'}",
        f"추천 대상: {best.get('part_name', 'unknown')}",
        f"추천 점수: {best.get('score', 0.0)}",
        "",
        "다음 항목을 포함해 주세요:",
        "1. 추천 대상과 이유",
        "2. 변경 대상 위치와 기준 축",
        "3. 허용오차와 위험 요소",
        "4. 실제 CAD 수정 명령으로 변환할 수 있는지 여부",
        "5. 수정 전/후 기대 결과",
        "",
        f"기준 축: {request.get('reference_frame', 'unknown')}",
        f"허용오차: {request.get('tolerance_mm', 0.5)}mm",
        "",
        "후보 목록:",
    ]

    for index, candidate in enumerate(candidates[:5], start=1):
        prompt.append(
            f"{index}. {candidate.get('part_name', 'unknown')} | "
            f"{candidate.get('part_type', 'unknown')} | "
            f"score={candidate.get('score', 0)}"
        )

    return "\n".join(prompt)
