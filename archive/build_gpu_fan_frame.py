import bpy
import math
from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parent
BLEND_PATH = OUTPUT_DIR / "gpu_fan_frame.blend"
STL_PATH = OUTPUT_DIR / "gpu_fan_frame.stl"

# Dimensions are millimetres; the STL exporter writes these values as STL units.
PARAMS = {
    "fanSize": 92.0,
    "fanThickness": 14.0,
    "fanGap": 0.40,
    "sideClearance": 0.20,
    "wallThickness": 1.80,
    "topLip": 2.00,
    "topClearance": 0.20,
    "frameThickness": 3.00,
    "ribDepth": 0.35,
    "ribWidth": 12.0,
    "ribHeight": 8.0,
    "zipTieWidth": 5.20,
    "zipTieHeight": 2.00,
    "zipTieOffset": 24.0,
}


def boxBounds(xmin, xmax, ymin, ymax, zmin, zmax):
    bpy.ops.mesh.primitive_cube_add(
        size=1,
        location=((xmin + xmax) / 2, (ymin + ymax) / 2, (zmin + zmax) / 2),
    )
    obj = bpy.context.object
    obj.dimensions = (xmax - xmin, ymax - ymin, zmax - zmin)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def applyBoolean(target, cutter, operation):
    modifier = target.modifiers.new("Boolean", "BOOLEAN")
    modifier.operation = operation
    modifier.solver = "EXACT"
    modifier.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def addRib(frame, cx, side, params):
    sideOpening = params["fanSize"] + 2 * params["sideClearance"]
    inner = sideOpening / 2
    outer = inner + params["wallThickness"]
    ribDepth = params["ribDepth"]
    ribWidth = params["ribWidth"]
    ribHeight = params["ribHeight"]
    zCenter = params["fanThickness"] * 0.45
    overlap = 0.50

    if side in ("left", "right"):
        sign = -1 if side == "left" else 1
        xInner = cx + sign * (inner - ribDepth)
        xOuter = cx + sign * (inner + overlap)
        rib = boxBounds(
            min(xInner, xOuter), max(xInner, xOuter),
            -ribWidth / 2, ribWidth / 2,
            zCenter - ribHeight / 2, zCenter + ribHeight / 2,
        )
    else:
        sign = -1 if side == "bottom" else 1
        yInner = sign * (inner - ribDepth)
        yOuter = sign * (inner + overlap)
        rib = boxBounds(
            cx - ribWidth / 2, cx + ribWidth / 2,
            min(yInner, yOuter), max(yInner, yOuter),
            zCenter - ribHeight / 2, zCenter + ribHeight / 2,
        )
    applyBoolean(frame, rib, "UNION")


def addZipTieSlots(frame, centers, params):
    pitch = params["fanSize"] + params["fanGap"]
    sideOpening = params["fanSize"] + 2 * params["sideClearance"]
    outer = sideOpening + 2 * params["wallThickness"]
    totalWidth = 2 * pitch + outer
    wall = params["wallThickness"]
    slotWidth = params["zipTieWidth"]
    slotHeight = params["zipTieHeight"]
    slotOffset = params["zipTieOffset"]
    zCenter = 4.0

    # Pair each slot on both long edges so a tie can clamp across the heatsink.
    for cx in centers:
        for slotX in (cx - slotOffset, cx + slotOffset):
            for sign in (-1, 1):
                yCenter = sign * outer / 2
                cutter = boxBounds(
                    slotX - slotWidth / 2, slotX + slotWidth / 2,
                    yCenter - wall / 2 - 1, yCenter + wall / 2 + 1,
                    zCenter - slotHeight / 2, zCenter + slotHeight / 2,
                )
                applyBoolean(frame, cutter, "DIFFERENCE")

    for sign in (-1, 1):
        xCenter = sign * totalWidth / 2
        cutter = boxBounds(
            xCenter - wall / 2 - 1, xCenter + wall / 2 + 1,
            -slotWidth / 2, slotWidth / 2,
            zCenter - slotHeight / 2, zCenter + slotHeight / 2,
        )
        applyBoolean(frame, cutter, "DIFFERENCE")


def buildFrame():
    params = PARAMS
    fanSize = params["fanSize"]
    fanThickness = params["fanThickness"]
    pitch = fanSize + params["fanGap"]
    sideOpening = fanSize + 2 * params["sideClearance"]
    outer = sideOpening + 2 * params["wallThickness"]
    topOpening = fanSize - 2 * params["topLip"]
    lipBottom = fanThickness + params["topClearance"]
    height = lipBottom + params["frameThickness"]
    totalWidth = 2 * pitch + outer
    centers = [(index - 1) * pitch for index in range(3)]

    if pitch < sideOpening:
        raise ValueError("fans overlap; increase fanGap")
    if topOpening <= 0 or sideOpening <= 0:
        raise ValueError("Fan openings must remain positive")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablock in list(bpy.data.meshes):
        if datablock.users == 0:
            bpy.data.meshes.remove(datablock)

    frame = boxBounds(
        -totalWidth / 2, totalWidth / 2,
        -outer / 2, outer / 2,
        0, height,
    )
    frame.name = "GPU_Fan_Retaining_Frame"

    # Fans sit side by side, so one merged lower cavity removes the internal walls.
    pocketHalfLength = pitch + fanSize / 2 + params["sideClearance"]
    lowerCutter = boxBounds(
        -pocketHalfLength, pocketHalfLength,
        -sideOpening / 2, sideOpening / 2,
        -1, lipBottom,
    )
    applyBoolean(frame, lowerCutter, "DIFFERENCE")

    # The smaller upper openings retain each fan with a 2 mm top lip.
    for cx in centers:
        upperCutter = boxBounds(
            cx - topOpening / 2, cx + topOpening / 2,
            -topOpening / 2, topOpening / 2,
            lipBottom - 0.20, height + 1,
        )
        applyBoolean(frame, upperCutter, "DIFFERENCE")

    for index, cx in enumerate(centers):
        addRib(frame, cx, "bottom", params)
        addRib(frame, cx, "top", params)
        if index == 0:
            addRib(frame, cx, "left", params)
        if index == len(centers) - 1:
            addRib(frame, cx, "right", params)

    addZipTieSlots(frame, centers, params)

    frame["fanSizeMm"] = fanSize
    frame["fanThicknessMm"] = fanThickness
    frame["fanGapMm"] = params["fanGap"]
    frame["fanPitchMm"] = pitch
    frame["sideClearanceMm"] = params["sideClearance"]
    frame["topLipMm"] = params["topLip"]
    frame["zipTieSlotWidthMm"] = params["zipTieWidth"]
    frame["zipTieSlotHeightMm"] = params["zipTieHeight"]
    frame["fitStatus"] = "Prototype: fans side by side; verify overhang and heatsink clearance before final use"

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.length_unit = "MILLIMETERS"
    bpy.context.scene.unit_settings.scale_length = 0.001

    bpy.ops.object.select_all(action="DESELECT")
    frame.select_set(True)
    bpy.context.view_layer.objects.active = frame

    source = Path(__file__).read_text()
    text = bpy.data.texts.get("build_gpu_fan_frame.py") or bpy.data.texts.new("build_gpu_fan_frame.py")
    text.clear()
    text.write(source)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    bpy.ops.wm.stl_export(
        filepath=str(STL_PATH),
        export_selected_objects=True,
        apply_modifiers=True,
        ascii_format=False,
        global_scale=1.0,
        use_scene_unit=False,
    )
    print(f"Saved {BLEND_PATH}")
    print(f"Saved {STL_PATH}")
    print(f"Frame bounds: {tuple(round(value, 3) for value in frame.dimensions)} mm")


if __name__ == "__main__":
    buildFrame()
