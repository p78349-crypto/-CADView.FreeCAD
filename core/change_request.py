"""Helpers for converting a design change request into a structured CAD action.

This layer is the heart of the next feature phase: it takes a natural-language
change request and turns it into a compact, machine-friendly specification that
can later be mapped to an actual FreeCAD edit operation.
"""
from __future__ import annotations

import re
from typing import Any


def build_change_request(user_text: str) -> dict[str, Any]:
    """Parse a natural-language change request into a structured CAD action."""
    text = (user_text or "").strip()
    lowered = text.lower()

    operation = "modify"
    if any(keyword in lowered for keyword in ["이동", "move", "옮겨", "shift"]):
        operation = "move"
    elif any(
        keyword in lowered
        for keyword in ["확대", "늘려", "increase", "scale"]
    ):
        operation = "scale"
    elif any(
        keyword in lowered
        for keyword in ["줄여", "reduce", "감소", "shrink"]
    ):
        operation = "reduce"
    elif any(
        keyword in lowered
        for keyword in ["삭제", "remove", "제거", "cut"]
    ):
        operation = "remove"

    target_region = "unknown"
    if any(keyword in lowered for keyword in ["오른쪽", "right"]):
        target_region = "right"
    if any(keyword in lowered for keyword in ["상단", "top", "위쪽"]):
        target_region = "right_top" if target_region == "right" else "top"

    reference_frame = "unknown"
    if any(
        keyword in lowered
        for keyword in ["x축", "x-axis", "x 방향", "x direction", "x"]
    ):
        reference_frame = "x"
    elif any(
        keyword in lowered
        for keyword in ["y축", "y-axis", "y 방향", "y direction", "y"]
    ):
        reference_frame = "y"
    elif any(
        keyword in lowered
        for keyword in ["z축", "z-axis", "z 방향", "z direction", "z"]
    ):
        reference_frame = "z"

    tolerance = 0.5
    tolerance_pattern = (
        r"허용오차\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm|"
        r"tolerance\s*[:=]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm"
    )
    tolerance_match = re.search(tolerance_pattern, text, flags=re.IGNORECASE)
    if tolerance_match:
        value = tolerance_match.group(1) or tolerance_match.group(2)
        tolerance = float(value)

    def _extract_axis_delta(axis: str) -> float:
        axis_korean = {"x": "X", "y": "Y", "z": "Z"}.get(
            axis.lower(),
            axis.upper(),
        )
        patterns = [
            rf"{axis}\s*축(?:\s*방향)?(?:으로)?\s*[-+]?\s*"
            rf"([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis_korean}\s*축(?:\s*방향)?(?:으로)?\s*[-+]?\s*"
            rf"([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis}\s*방향(?:으로)?\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis_korean}\s*방향(?:으로)?\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis}\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis_korean}\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis}\s*축\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
            rf"{axis_korean}\s*축\s*[-+]?\s*([0-9]+(?:\.[0-9]+)?)\s*mm",
        ]
        for pattern in patterns:
            match = re.search(pattern, text, flags=re.IGNORECASE)
            if match:
                return float(match.group(1))
        return 0.0

    delta = {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}
    if reference_frame == "x":
        delta["x_mm"] = _extract_axis_delta("x")
    elif reference_frame == "y":
        delta["y_mm"] = _extract_axis_delta("y")
    elif reference_frame == "z":
        delta["z_mm"] = _extract_axis_delta("z")

    if operation == "move" and reference_frame == "unknown":
        for axis in ["x", "y", "z"]:
            axis_words = (
                f"{axis}축" in lowered
                or f"{axis} direction" in lowered
                or f"{axis}방향" in lowered
            )
            if axis_words:
                reference_frame = axis
                break

    result = {
        "operation": operation,
        "target_region": target_region,
        "reference_frame": reference_frame,
        "delta": delta,
        "tolerance_mm": tolerance,
        "target_part": "unknown",
        "confidence": 0.75,
        "raw_text": text,
    }

    if "지지대" in lowered or "support" in lowered:
        result["target_part"] = "support"
    elif "브라켓" in lowered or "bracket" in lowered:
        result["target_part"] = "bracket"
    elif "구멍" in lowered or "hole" in lowered:
        result["target_part"] = "hole"
    elif "판" in lowered or "plate" in lowered:
        result["target_part"] = "plate"

    if (
        result["target_region"] == "unknown"
        and result["target_part"] != "unknown"
    ):
        result["confidence"] = 0.68

    return result


def build_change_prompt(change_request: dict[str, Any]) -> str:
    """Create a prompt describing a CAD change request in a structured way."""
    target_part = change_request.get("target_part") or "unknown"
    target_region = change_request.get("target_region") or "unknown"
    operation = change_request.get("operation") or "modify"
    reference_frame = change_request.get("reference_frame") or "unknown"
    delta = change_request.get("delta") or {
        "x_mm": 0.0,
        "y_mm": 0.0,
        "z_mm": 0.0,
    }
    tolerance = change_request.get("tolerance_mm") or 0.5

    axis_label = {
        "x": "X축",
        "y": "Y축",
        "z": "Z축",
    }.get(reference_frame, "알 수 없는 축")

    prompt = [
        "당신은 CAD 수정 계획 전문가입니다.",
        "아래는 사용자의 설계 변경 의도입니다.",
        "실제 설계 수정이 가능한 수준으로 구조화해서 판단해 주세요.",
        "",
        "target_part: " + str(target_part),
        "target_region: " + str(target_region),
        "operation: " + str(operation),
        "reference_frame: " + str(reference_frame),
        "delta: "
        f"x={delta.get('x_mm', 0.0)}mm, "
        f"y={delta.get('y_mm', 0.0)}mm, "
        f"z={delta.get('z_mm', 0.0)}mm",
        f"허용오차: {tolerance}mm",
        "",
        "다음 항목을 포함해 주세요:",
        "1. 어떤 부품/영역이 수정 대상인지",
        "2. 어떤 축 기준으로 변경되는지",
        "3. 수정 방향과 거리",
        "4. 위험 요소와 허용오차",
        "5. 실제 CAD 수정 명령으로 변환할 수 있는지 여부",
        "",
        f"축 기준: {axis_label}",
    ]
    return "\n".join(prompt)
