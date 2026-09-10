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
from pathlib import Path

from core.config import (
    FREECAD_MACRO,
    OUTPUT_DIR,
    TEMP_DIR,
    ensure_dirs,
    find_freecad_cmd,
)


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

    cmd = [
        freecad_cmd,
        str(FREECAD_MACRO),
        str(params_path),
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
