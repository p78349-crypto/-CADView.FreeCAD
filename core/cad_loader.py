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
    ".dxf",
    ".dwg",
    ".sldprt",
    ".sldasm",
    ".slddrw",
}


def _parse_dxf_summary(path: Path) -> dict[str, Any]:
    """Parse ASCII DXF LINE/CIRCLE/LWPOLYLINE entities for preview and summary."""
    import math

    text = path.read_text(encoding="utf-8", errors="ignore")
    lines = [ln.strip() for ln in text.splitlines()]
    segments: list[tuple[tuple[float, float, float], tuple[float, float, float]]] = []
    layers: set[str] = set()
    i = 0
    n = len(lines)
    while i + 1 < n:
        code, val = lines[i], lines[i + 1]
        if code == "0" and val in ("LINE", "CIRCLE", "LWPOLYLINE"):
            etype = val
            props: dict[str, list[str]] = {}
            i += 2
            while i + 1 < n and lines[i] != "0":
                c, v = lines[i], lines[i + 1]
                props.setdefault(c, []).append(v)
                i += 2
            layer = (props.get("8") or ["0"])[0]
            layers.add(layer)
            try:
                if etype == "LINE":
                    p0 = (float(props["10"][0]), float(props["20"][0]), float((props.get("30") or ["0"])[0]))
                    p1 = (float(props["11"][0]), float(props["21"][0]), float((props.get("31") or ["0"])[0]))
                    segments.append((p0, p1))
                elif etype == "CIRCLE":
                    cx = float(props["10"][0])
                    cy = float(props["20"][0])
                    cz = float((props.get("30") or ["0"])[0])
                    rad = float(props["40"][0])
                    steps = 24
                    for s in range(steps):
                        a0 = 2 * math.pi * s / steps
                        a1 = 2 * math.pi * (s + 1) / steps
                        segments.append((
                            (cx + rad * math.cos(a0), cy + rad * math.sin(a0), cz),
                            (cx + rad * math.cos(a1), cy + rad * math.sin(a1), cz),
                        ))
                elif etype == "LWPOLYLINE":
                    xs = [float(x) for x in props.get("10", [])]
                    ys = [float(y) for y in props.get("20", [])]
                    pts = [(x, y, 0.0) for x, y in zip(xs, ys)]
                    for a, b in zip(pts, pts[1:]):
                        segments.append((a, b))
                    if (props.get("70") or ["0"])[0] == "1" and len(pts) > 2:
                        segments.append((pts[-1], pts[0]))
            except (KeyError, ValueError, IndexError):
                pass
            continue
        i += 2

    parts = [
        {"name": f"Layer_{ly}", "type": "dxf_layer", "volume_mm3": 0.0, "material": "unknown",
         "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}, "parent": None}
        for ly in sorted(layers)[:20]
    ] or [{"name": path.stem, "type": "dxf_drawing", "volume_mm3": 0.0, "material": "unknown",
           "location": {"x_mm": 0.0, "y_mm": 0.0, "z_mm": 0.0}, "parent": None}]
    return {
        "file_name": path.name,
        "object_count": len(parts),
        "parts": parts,
        "preview_segments": segments[:2000],
        "summary": f"{path.name} (DXF): {len(segments)} wireframe segments across {len(layers) or 1} layer(s).",
        "format": "dxf",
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

    if suffix == ".dxf":
        return _parse_dxf_summary(path)

    if suffix in {
        ".step", ".stp", ".iges", ".igs", ".stl", ".obj",
        ".catpart", ".catproduct", ".dwg", ".sldprt", ".sldasm", ".slddrw",
    }:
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
