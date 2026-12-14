"""Load CAD files and return a normalized summary payload.

This is intentionally a lightweight bridge layer. It does not parse every CAD
format deeply yet, but it gives the chat layer a stable structure to use when a
file is uploaded.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from core.cad_summary import build_summary_from_objects

SUPPORTED_EXTENSIONS = {
    ".json",
    ".step",
    ".stp",
    ".iges",
    ".igs",
    ".stl",
    ".obj",
    ".fcstd",
    ".catpart",
    ".catproduct",
}


def summarize_cad_file(file_path: str | Path) -> dict[str, Any]:
    """Return a summary payload for a CAD file path.

    Supports JSON metadata files directly and creates a generic structured record
    for text-based CAD files that can be inspected later by a more advanced CAD
    parser plugin.
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"CAD file not found: {path}")

    suffix = path.suffix.lower()
    if suffix == ".json":
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            payload = json.load(handle)
        if isinstance(payload, dict) and "objects" in payload:
            return build_summary_from_objects(payload)
        return build_summary_from_objects({"file_name": path.name, "objects": []})

    if suffix in {".step", ".stp", ".iges", ".igs", ".stl", ".obj", ".catpart", ".catproduct"}:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            text = ""

        import re

        def _extract_cartesian_points() -> dict[str, tuple[float, float, float]]:
            points: dict[str, tuple[float, float, float]] = {}
            pattern = r"#(\d+)\s*=\s*CARTESIAN_POINT\s*\([^\)]*\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)\s*\);"
            for match in re.finditer(pattern, text, flags=re.IGNORECASE):
                point_id = int(match.group(1))
                x = float(match.group(2))
                y = float(match.group(3))
                z = float(match.group(4))
                points[str(point_id)] = (x, y, z)
            return points

        def _extract_product_names() -> list[tuple[str, str | None]]:
            items: list[tuple[str, str | None]] = []
            pattern = r"PRODUCT\s*\(\s*(['\"])(.*?)\1\s*(?:,\s*(['\"])(.*?)\3\s*)?(?:,\s*\$\s*,\s*\$\s*)?\)"
            for match in re.finditer(pattern, text, flags=re.IGNORECASE | re.DOTALL):
                name = (match.group(2) or "").strip()
                if name and "#" not in name:
                    items.append((name, match.group(4)))
            return items

        product_names = _extract_product_names()
        cartesian_points = _extract_cartesian_points()

        # Pair each product with the nearest cartesian point when available. STEP files
        # often define a point before the product, so we match by order of appearance.
        ordered_parts = []
        for index, (name, _desc) in enumerate(product_names[:12]):
            location_key = str(index + 1) if index + 1 not in cartesian_points else str(index + 1)
            point = None
            if index + 1 in cartesian_points:
                point = cartesian_points[str(index + 1)]
            elif str(index + 10) in cartesian_points:
                point = cartesian_points[str(index + 10)]
            elif str(index + 11) in cartesian_points:
                point = cartesian_points[str(index + 11)]

            if point is None:
                point = (0.0, 0.0, 0.0)

            ordered_parts.append((name, point))

        candidate_names = [name for name, _ in product_names[:12]]
        if not candidate_names:
            candidate_names = [f"ImportedFeature{i+1}" for i in range(max(1, len(matches) if 'matches' in locals() else 1))]

        keywords = [
            "box",
            "cylinder",
            "sphere",
            "extrude",
            "revolve",
            "cut",
            "union",
            "face",
            "edge",
            "feature",
        ]
        matches = [kw for kw in keywords if kw.lower() in text.lower()]
        if not candidate_names:
            candidate_names = [f"ImportedFeature{i+1}" for i in range(max(1, len(matches) or 1))]

        parts = []
        for index, name in enumerate(candidate_names[:12], start=1):
            safe_name = name or f"ImportedFeature{index}"
            part_type = "generic_cad_feature"
            lowered = safe_name.lower()
            if "bracket" in lowered:
                part_type = "bracket"
            elif "plate" in lowered:
                part_type = "plate"
            elif "hole" in lowered:
                part_type = "hole"
            elif "support" in lowered:
                part_type = "support"

            location = (0.0, 0.0, 0.0)
            for candidate_name, candidate_location in ordered_parts:
                if candidate_name == safe_name:
                    location = candidate_location
                    break

            parts.append(
                {
                    "name": safe_name,
                    "type": part_type,
                    "volume_mm3": 0.0,
                    "material": "unknown",
                    "location": {"x_mm": float(location[0]), "y_mm": float(location[1]), "z_mm": float(location[2])},
                    "parent": None,
                }
            )

        summary_text = (
            f"{path.name} is a CAD file that is being transferred into a structured summary. "
            f"Detected product names: {', '.join(candidate_names[:5]) if candidate_names else 'generic geometry'}"
        )
        if matches:
            summary_text += f" | geometry hints: {', '.join(matches)}"

        return {
            "file_name": path.name,
            "object_count": max(1, len(parts)),
            "parts": parts,
            "summary": summary_text,
            "format": suffix.lstrip("."),
        }

    if suffix == ".fcstd":
        return {
            "file_name": path.name,
            "object_count": 0,
            "parts": [],
            "summary": (
                f"{path.name} is a FreeCAD document. Use FreeCAD or a dedicated parser to inspect nested objects."
            ),
            "format": "fcstd",
        }

    raise ValueError(f"Unsupported CAD file extension: {suffix}")
