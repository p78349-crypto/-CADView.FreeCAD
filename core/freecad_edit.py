"""Utilities for converting a design-change payload into a FreeCAD edit plan.

This module keeps the edit contract explicit so later FreeCAD macro code can
consume a stable schema instead of ad hoc natural-language strings.
"""
from __future__ import annotations

from typing import Any


def ensure_edit_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate and normalize a FreeCAD edit payload."""
    if not isinstance(payload, dict):
        raise ValueError("Edit payload must be a dict")

    normalized = dict(payload)
    normalized["freecad"] = bool(normalized.get("freecad", True))
    normalized["target_part"] = str(normalized.get("target_part") or "unknown")
    normalized["operation"] = str(normalized.get("operation") or "modify")
    normalized["reference_frame"] = str(normalized.get("reference_frame") or "unknown")
    normalized["target_region"] = str(normalized.get("target_region") or "unknown")
    normalized["tolerance_mm"] = float(normalized.get("tolerance_mm") or 0.5)
    normalized["confidence"] = float(normalized.get("confidence") or 0.75)
    normalized["selected_part"] = normalized.get("selected_part") or {
        "name": normalized["target_part"],
        "type": "unknown",
        "score": normalized["confidence"],
    }
    source_path = normalized.get("source_path")
    normalized["source_path"] = str(source_path) if source_path else None

    translation = normalized.get("translation") or {}
    if not isinstance(translation, dict):
        raise ValueError("translation must be a dict")

    normalized["translation"] = {
        "x_mm": float(translation.get("x_mm", 0.0) or 0.0),
        "y_mm": float(translation.get("y_mm", 0.0) or 0.0),
        "z_mm": float(translation.get("z_mm", 0.0) or 0.0),
    }
    return normalized


def build_edit_model_params(edit_plan: dict[str, Any]) -> dict[str, Any]:
    """Convert a structured design-change plan into a FreeCAD model payload.

    This is intentionally a lightweight executable representation: the change
    request is mapped to a box primitive whose translation reflects the intended
    design change. It keeps the downstream FreeCAD pipeline executable without
    requiring a full CAD import/modify parser for this phase.
    """
    plan = ensure_edit_payload(edit_plan)
    translation = plan["translation"]

    params = {
        "shape": "box",
        "length_mm": 120.0,
        "width_mm": 80.0,
        "height_mm": 20.0,
        "mode": "assembly",
        "source_path": plan["source_path"],
        "target_part": plan["target_part"],
        "operation": plan["operation"],
        "reference_frame": plan["reference_frame"],
        "target_region": plan["target_region"],
        "edit_plan": {
            "target_part": plan["target_part"],
            "operation": plan["operation"],
            "reference_frame": plan["reference_frame"],
            "target_region": plan["target_region"],
            "translation": {
                "x_mm": float(translation.get("x_mm", 0.0) or 0.0),
                "y_mm": float(translation.get("y_mm", 0.0) or 0.0),
                "z_mm": float(translation.get("z_mm", 0.0) or 0.0),
            },
            "selected_part": {
                "name": str(plan.get("selected_part", {}).get("name") or plan["target_part"]),
                "type": str(plan.get("selected_part", {}).get("type") or "unknown"),
                "score": float(plan.get("selected_part", {}).get("score") or plan["confidence"]),
            },
        },
    }
    return params
