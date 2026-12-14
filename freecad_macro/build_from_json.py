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


def translate_shape(shape, params):
    x_mm = float(params.get("x_mm") or 0)
    y_mm = float(params.get("y_mm") or 0)
    z_mm = float(params.get("z_mm") or 0)
    if x_mm or y_mm or z_mm:
        shape.translate(FreeCAD.Base.Vector(x_mm, y_mm, z_mm))
    return shape


def build_shape(params):
    shape_kind = (params.get("shape") or "box").lower()
    if shape_kind == "cylinder":
        shape = build_cylinder(params)
    else:
        shape = build_box(params)
    return translate_shape(shape, params)


def build_edit_shape(params):
    """Create a freeform shape that reflects the selected CAD modification plan."""
    plan = params.get("edit_plan") or {}
    translation = plan.get("translation") or {}
    shape = build_shape(params)
    x_mm = float(translation.get("x_mm", 0.0) or 0.0)
    y_mm = float(translation.get("y_mm", 0.0) or 0.0)
    z_mm = float(translation.get("z_mm", 0.0) or 0.0)
    if x_mm or y_mm or z_mm:
        shape.translate(FreeCAD.Base.Vector(x_mm, y_mm, z_mm))
    return shape


def find_target_object(doc, target_name):
    for obj in doc.Objects:
        if obj.Name == target_name or obj.Label == target_name:
            return obj
    raise ValueError(f"Target object not found: {target_name}")


def apply_edit_to_document(doc, params):
    plan = params.get("edit_plan") or {}
    operation = str(plan.get("operation") or "modify").lower()
    target = find_target_object(doc, str(params.get("target_part") or ""))

    if operation != "move":
        raise ValueError(f"Unsupported source-document edit operation: {operation}")

    translation = plan.get("translation") or {}
    vector = FreeCAD.Base.Vector(
        float(translation.get("x_mm", 0.0) or 0.0),
        float(translation.get("y_mm", 0.0) or 0.0),
        float(translation.get("z_mm", 0.0) or 0.0),
    )
    target.Placement.Base = target.Placement.Base.add(vector)


def apply_operation(result, shape, operation):
    op = (operation or "none").lower()
    if op == "union":
        return result.fuse(shape)
    if op == "cut":
        return result.cut(shape)
    if op == "intersect":
        return result.common(shape)
    if op == "none":
        return result.fuse(shape)
    return result


def build_composite(parts):
    result = None
    for part in parts:
        shape = build_shape(part)
        if result is None:
            result = shape
            continue
        operation = str(part.get("operation") or "union").lower()
        result = apply_operation(result, shape, operation)
    return result


def build_separate(parts):
    return [build_shape(part) for part in parts]


def main():
    if len(sys.argv) < 2:
        print("ERROR: missing params json path")
        sys.exit(1)

    params = load_params(sys.argv[-1])
    mode = str(params.get("mode") or "assembly").lower()
    if "parts" in params:
        if mode == "separate":
            result = build_separate(params["parts"])
        else:
            result = build_composite(params["parts"])
    elif params.get("edit_plan") and params.get("source_path"):
        doc = FreeCAD.open(params["source_path"])
        doc.saveAs(params["output_path"])
        FreeCAD.closeDocument(doc.Name)
        doc = FreeCAD.open(params["output_path"])
        apply_edit_to_document(doc, params)
        doc.recompute()
        doc.saveAs(params["output_path"])
        print(f"OK: saved {params['output_path']} target={params.get('target_part', 'unknown')}")
        return
    elif params.get("edit_plan"):
        result = build_edit_shape(params)
    else:
        result = build_shape(params)

    doc = FreeCAD.newDocument("CADView_Model")
    if isinstance(result, list):
        for index, shape in enumerate(result):
            obj = doc.addObject("Part::Feature", f"CADView_Part_{index}")
            obj.Shape = shape
    else:
        target_name = str(params.get("target_part") or "CADView_Shape")
        obj = doc.addObject("Part::Feature", target_name)
        obj.Shape = result
    doc.recompute()

    output_path = params["output_path"]
    doc.saveAs(output_path)
    print(f"OK: saved {output_path} target={params.get('target_part', 'unknown')}")


if __name__ == "__main__":
    main()
