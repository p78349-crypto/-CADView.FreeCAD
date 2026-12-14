"""Bridge that invokes FreeCADCmd to build a model from parameters.

CADView never imports the FreeCAD Python module directly (it may not
be on this interpreter's path). Instead it shells out to
FreeCADCmd.exe, which runs freecad_macro/build_from_json.py inside
FreeCAD's own Python environment.
"""
from __future__ import annotations

import json
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from core.config import (
    FREECAD_MACRO,
    OUTPUT_DIR,
    TEMP_DIR,
    ensure_dirs,
    find_freecad_cmd,
)
from core.freecad_edit import build_edit_model_params


class FreeCADBridgeError(RuntimeError):
    """Raised when FreeCAD model generation fails."""


def build_model(params: dict) -> Path:
    """Run FreeCADCmd with params, return the saved .FCStd path."""
    ensure_dirs()

    freecad_cmd = find_freecad_cmd()
    if not freecad_cmd:
        raise FreeCADBridgeError(
            "FreeCADCmd.exe not found. Install FreeCAD or add its "
            "path to FREECAD_CMD_EXE_CANDIDATES in core/config.py."
        )

    job_id = uuid.uuid4().hex[:8]
    params_path = TEMP_DIR / f"params_{job_id}.json"
    output_path = OUTPUT_DIR / f"model_{job_id}.FCStd"

    payload = dict(params)
    payload["output_path"] = str(output_path)
    params_path.write_text(
        json.dumps(payload), encoding="utf-8"
    )

    # FreeCADCmd does not execute a Python file when it is passed as a
    # positional script argument; that path is treated as an input file to
    # open, which causes the FEM mesh import error seen earlier.
    # Run the macro through FreeCAD's Python environment instead.
    python_code = (
        "import runpy, sys; "
        f"sys.argv = ['{FREECAD_MACRO.name}', {str(params_path)!r}]; "
        f"runpy.run_path({str(FREECAD_MACRO)!r}, run_name='__main__')"
    )
    cmd = [
        freecad_cmd,
        "-c",
        python_code,
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, timeout=120
    )

    if result.returncode != 0 or not output_path.exists():
        raise FreeCADBridgeError(
            "FreeCAD build failed.\n"
            f"stdout: {result.stdout}\nstderr: {result.stderr}"
        )

    return output_path


def _write_change_history(output_path: Path, params: dict) -> Path:
    """Persist the source and requested edit beside the generated CAD copy."""
    plan = params.get("edit_plan") or {}
    translation = (plan.get("translation") or {})
    reverse_translation = {
        "x_mm": -float(translation.get("x_mm", 0.0) or 0.0),
        "y_mm": -float(translation.get("y_mm", 0.0) or 0.0),
        "z_mm": -float(translation.get("z_mm", 0.0) or 0.0),
    }
    history = {
        "source_path": params.get("source_path"),
        "output_path": str(output_path),
        "target_part": params.get("target_part"),
        "operation": params.get("operation"),
        "reference_frame": params.get("reference_frame"),
        "target_region": params.get("target_region"),
        "translation": translation,
        "reverse": {
            "operation": params.get("operation"),
            "reference_frame": params.get("reference_frame"),
            "translation": reverse_translation,
            "target_part": params.get("target_part"),
            "target_region": params.get("target_region"),
        },
        "tolerance_mm": params.get("tolerance_mm"),
        "selected_part": plan.get("selected_part") or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    history_path = output_path.with_suffix(".change.json")
    history_path.write_text(
        json.dumps(history, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return history_path


def build_edit_model(plan: dict) -> Path:
    """Execute a design-change plan by turning it into a FreeCAD model payload."""
    params = build_edit_model_params(plan)
    output_path = build_model(params)
    _write_change_history(output_path, params)
    return output_path


def summarize_history_item(item: dict) -> str:
    """Return a human-readable summary for a saved change history entry."""
    target_part = item.get("target_part") or "unknown"
    operation = item.get("operation") or "edit"
    translation = item.get("translation") or {}
    parts: list[str] = []
    for axis in ("x_mm", "y_mm", "z_mm"):
        value = translation.get(axis, 0.0)
        if value not in (None, 0):
            parts.append(f"{axis[0]}={float(value):.2f}mm")

    summary = f"{target_part} / {operation}"
    if parts:
        summary += f" / {' '.join(parts)}"

    timestamp = item.get("timestamp")
    if timestamp:
        try:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            summary += f" / {parsed.strftime('%Y-%m-%d %H:%M:%S')}"
        except ValueError:
            summary += f" / {timestamp}"

    return summary


def describe_history_detail(item: dict) -> str:
    """Describe the selected saved version in a readable detail string."""
    target_part = item.get("target_part") or "unknown"
    operation = item.get("operation") or "edit"
    reference_frame = item.get("reference_frame") or "unknown"
    translation = item.get("translation") or {}
    axis_parts: list[str] = []
    for axis in ("x_mm", "y_mm", "z_mm"):
        value = translation.get(axis, 0.0)
        if value not in (None, 0):
            axis_parts.append(f"{axis[0]}={float(value):.2f}mm")

    detail = [
        f"대상 부품: {target_part}",
        f"작업: {operation}",
        f"기준 축: {reference_frame}",
    ]
    if axis_parts:
        detail.append(f"이동값: {' '.join(axis_parts)}")
    else:
        detail.append("이동값: 없음")

    timestamp = item.get("timestamp")
    if timestamp:
        try:
            parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            detail.append(f"시점: {parsed.strftime('%Y-%m-%d %H:%M:%S')}")
        except ValueError:
            detail.append(f"시점: {timestamp}")

    return "\n".join(detail)


def compare_history_entries(current: dict, previous: dict) -> str:
    """Return a human-readable comparison between two saved revisions."""
    current_translation = current.get("translation") or {}
    previous_translation = previous.get("translation") or {}
    lines: list[str] = []
    for axis in ("x_mm", "y_mm", "z_mm"):
        curr = float(current_translation.get(axis, 0.0) or 0.0)
        prev = float(previous_translation.get(axis, 0.0) or 0.0)
        if curr == prev:
            continue
        axis_name = axis[0].lower()
        lines.append(f"{axis_name}={prev:.2f}mm -> {axis_name}={curr:.2f}mm")

    if not lines:
        return "변경 사항 없음"

    return "\n".join(lines)


def get_history_compare_pair(history_items: list[dict], selected_path: str | None = None) -> tuple[dict, dict]:
    """Return the selected item and its previous revision for comparison."""
    if not history_items:
        raise ValueError("비교할 이력이 없습니다.")

    if selected_path is None:
        return history_items[0], history_items[1] if len(history_items) > 1 else history_items[0]

    for index, item in enumerate(history_items):
        if item.get("history_path") == selected_path:
            selected = item
            reference = history_items[index + 1] if index + 1 < len(history_items) else history_items[0]
            return selected, reference

    return history_items[0], history_items[1] if len(history_items) > 1 else history_items[0]


def delete_history_file(history_path: str | Path) -> bool:
    """Delete a saved change history file and return whether it was removed."""
    path = Path(history_path)
    if not path.exists():
        return False
    path.unlink()
    return not path.exists()


def list_change_history(root_dir: str | Path | None = None) -> list[dict]:
    """Return saved change versions sorted newest first."""
    base_dir = Path(root_dir) if root_dir is not None else Path.cwd()
    items: list[dict] = []

    for history_path in base_dir.glob("**/*.change.json"):
        try:
            with history_path.open("r", encoding="utf-8") as handle:
                history = json.load(handle)
        except (OSError, json.JSONDecodeError):
            continue

        item = {
            "history_path": str(history_path),
            "output_path": history.get("output_path"),
            "target_part": history.get("target_part"),
            "operation": history.get("operation"),
            "reference_frame": history.get("reference_frame"),
            "translation": history.get("translation") or {},
            "timestamp": history.get("timestamp") or history_path.stem,
            "_mtime": history_path.stat().st_mtime,
        }
        items.append(item)

    items.sort(key=lambda item: item["_mtime"], reverse=True)
    for item in items:
        item.pop("_mtime", None)
    return items


def build_rollback_model(history_path: str | Path) -> Path:
    """Create a rollback result by replaying the stored reverse operation."""
    history_path = Path(history_path)
    with history_path.open("r", encoding="utf-8") as handle:
        history = json.load(handle)

    reverse = history.get("reverse") or {}
    rollback_plan = {
        "source_path": history.get("output_path"),
        "target_part": reverse.get("target_part") or history.get("target_part"),
        "operation": reverse.get("operation") or history.get("operation"),
        "reference_frame": reverse.get("reference_frame") or history.get("reference_frame"),
        "translation": reverse.get("translation") or history.get("translation") or {},
        "tolerance_mm": history.get("tolerance_mm") or 0.5,
        "target_region": reverse.get("target_region") or history.get("target_region"),
        "confidence": 0.75,
        "selected_part": {
            "name": reverse.get("target_part") or history.get("target_part"),
            "type": "unknown",
            "score": 0.75,
        },
    }
    result = build_edit_model(rollback_plan)
    return result
