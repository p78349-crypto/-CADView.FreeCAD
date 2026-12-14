"""Turn a ranked CAD modification recommendation into a FreeCAD-ready payload."""
from __future__ import annotations

from typing import Any

from core.change_request import build_change_request


def build_freecad_edit_plan(
    summary: dict[str, Any],
    user_text: str,
    *,
    target_part_name: str | None = None,
    source_path: str | None = None,
) -> dict[str, Any]:
    """Convert a design-change request into a machine-ready edit payload.

    This is the final bridge between a natural-language design change and a
    CAD-operation schema that can later be mapped into a FreeCAD macro or a
    more advanced editing workflow.
    """
    request = build_change_request(user_text)
    parts = summary.get("parts") or []

    target = target_part_name or "unknown"
    if target == "unknown":
        for part in parts:
            if isinstance(part, dict):
                name = str(part.get("name") or "").lower()
                if "bracket" in name or "hole" in name:
                    target = str(part.get("name") or "unknown")
                    break

    translation = {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}
    if request.get("reference_frame") == "x":
        translation["x_mm"] = float(request.get("delta", {}).get("x_mm", 0.0) or 0.0)
    elif request.get("reference_frame") == "y":
        translation["y_mm"] = float(request.get("delta", {}).get("y_mm", 0.0) or 0.0)
    elif request.get("reference_frame") == "z":
        translation["z_mm"] = float(request.get("delta", {}).get("z_mm", 0.0) or 0.0)

    selected_part = {
        "name": target,
        "type": "unknown",
        "score": float(request.get("confidence") or 0.75),
    }
    for part in parts:
        if isinstance(part, dict) and str(part.get("name") or "").lower() == str(target).lower():
            selected_part["type"] = str(part.get("type") or "unknown")
            break

    return {
        "freecad": True,
        "target_part": target,
        "operation": request.get("operation") or "modify",
        "reference_frame": request.get("reference_frame") or "unknown",
        "translation": translation,
        "tolerance_mm": float(request.get("tolerance_mm") or 0.5),
        "target_region": request.get("target_region") or "unknown",
        "confidence": float(request.get("confidence") or 0.75),
        "selected_part": selected_part,
        "raw_request": user_text,
        "source_path": source_path,
    }
