"""Runs inside FreeCADCmd.exe (its own Python + FreeCAD module).

Usage: FreeCADCmd.exe build_from_json.py <params_json_path>

Reads shape parameters from the given JSON file and writes a
.FCStd document to payload["output_path"].
"""
import json
import sys

import FreeCAD
import Part


def load_params(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def build_box(params):
    length = float(params.get("length_mm") or 10)
    width = float(params.get("width_mm") or 10)
    height = float(params.get("height_mm") or 10)
    return Part.makeBox(length, width, height)


def build_cylinder(params):
    radius = float(params.get("radius_mm") or 5)
    height = float(params.get("height_mm") or 10)
    return Part.makeCylinder(radius, height)


def main():
    if len(sys.argv) < 2:
        print("ERROR: missing params json path")
        sys.exit(1)

    params = load_params(sys.argv[-1])
    shape_kind = (params.get("shape") or "box").lower()

    if shape_kind == "cylinder":
        shape = build_cylinder(params)
    else:
        shape = build_box(params)

    doc = FreeCAD.newDocument("CADView_Model")
    obj = doc.addObject("Part::Feature", "CADView_Shape")
    obj.Shape = shape
    doc.recompute()

    output_path = params["output_path"]
    doc.saveAs(output_path)
    print(f"OK: saved {output_path}")


if __name__ == "__main__":
    main()
