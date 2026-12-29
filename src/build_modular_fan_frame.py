import bpy
import math
from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parent.parent
CAD_DIR = OUTPUT_DIR / "cad"
STL_DIR = OUTPUT_DIR / "stl"
BLEND_PATH = CAD_DIR / "gpu_fan_modular.blend"
FRAME_STL = STL_DIR / "fan_frame_single.stl"
CONNECTOR_STL = STL_DIR / "fan_connector.stl"
GASKET_STL = STL_DIR / "tpu_gasket_fan.stl"
SEAM_STL = STL_DIR / "tpu_gasket_seam.stl"
COVER_HEATSINK_STL = STL_DIR / "tpu_gasket_cover_heatsink.stl"
SIDE_SLEEVE_STL = STL_DIR / "tpu_sleeve_fan_side.stl"
TAB_PAD_STL = STL_DIR / "tpu_pad_heatsink_tab.stl"

PARAMS = {
    "fanSize": 92.0,
    # Official NF-A9x14 STEP: 92 x 92 x 15.25 mm overall envelope.
    "fanThickness": 15.25,
    # Highest outer rim/screw pad is 15.10 mm above the fan bottom;
    # the central logo reaches 15.25 mm and stays inside the upper opening.
    "fanRimHeight": 15.10,
    "fanHousingBottom": 0.50,
    "fanHousingHeight": 14.40,
    # Pocket clears a 1.0 mm TPU sleeve with 0.10 mm wall clearance.
    "sideClearance": 1.25,
    "wallThickness": 1.80,
    "rimWallThickness": 5.00,
    "topLip": 2.00,
    "topClearance": 0.20,
    "frameThickness": 3.00,
    # M3 heat-set insert: typical OD ~4.0-4.2 mm, grip depth ~5-6 mm.
    "insertPocketDia": 4.20,
    "insertPocketDepth": 5.50,
    "insertXOffset": 40.00,
    "connectorThickness": 3.00,
    "connectorWidth": 8.00,
    "connectorHoleDia": 3.40,
    "connectorCSKDia": 6.00,
    "connectorCSKDepth": 1.60,
    # Only the two Y (long) sides get locating tabs that drop to the heatsink;
    # the tab row is deliberately short and open so the heatsink can exhaust air
    # sideways and the thin tabs can flex to grip the heatsink.
    "heatsinkTabDepth": 8.00,
    "heatsinkTabThickness": 2.00,
    "heatsinkTabWidth": 22.00,
    "heatsinkTabX": 30.00,
    "zipTieWidth": 5.20,
    "zipTieHeight": 2.20,
    "zipTieTabZOffset": -4.00,
    "zipTieEndY": 25.00,
    # TPU vibration spacers (flat, support-free prints).
    "tpuThickness": 1.50,
    # Ring gasket matches the fan rim without covering its 88.76 mm bore.
    "tpuGasketOuter": 92.00,
    "tpuGasketInner": 88.00,
    "sideSleeveClearance": 0.15,
    "sideSleeveThickness": 1.00,
    "sideSleeveHeight": 8.00,
    "tabPadThickness": 1.00,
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


def frameGeometry(params):
    sideOpening = params["fanSize"] + 2 * params["sideClearance"]
    outerX = sideOpening + 2 * params["wallThickness"]
    outerY = sideOpening + 2 * params["rimWallThickness"]
    lipBottom = params["fanRimHeight"] + params["tpuThickness"] + params["topClearance"]
    height = lipBottom + params["frameThickness"]
    return sideOpening, outerX, outerY, lipBottom, height


def cylZ(cx, cy, radius, zmin, zmax, segments=32):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=segments,
        radius=radius,
        depth=zmax - zmin,
        location=(cx, cy, (zmin + zmax) / 2),
    )
    return bpy.context.object


def applyBoolean(target, cutter, operation):
    modifier = target.modifiers.new("Boolean", "BOOLEAN")
    modifier.operation = operation
    modifier.solver = "EXACT"
    modifier.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def addRib(frame, cx, cy, side, params, inner, zCenter, overlap=0.5):
    ribDepth = 0.35
    ribWidth = 12.0
    ribHeight = 8.0
    if side in ("left", "right"):
        sign = -1 if side == "left" else 1
        xInner = cx + sign * (inner - ribDepth)
        xOuter = cx + sign * (inner + overlap)
        rib = boxBounds(
            min(xInner, xOuter), max(xInner, xOuter),
            cy - ribWidth / 2, cy + ribWidth / 2,
            zCenter - ribHeight / 2, zCenter + ribHeight / 2,
        )
    else:
        sign = -1 if side == "bottom" else 1
        yInner = cy + sign * (inner - ribDepth)
        yOuter = cy + sign * (inner + overlap)
        rib = boxBounds(
            cx - ribWidth / 2, cx + ribWidth / 2,
            min(yInner, yOuter), max(yInner, yOuter),
            zCenter - ribHeight / 2, zCenter + ribHeight / 2,
        )
    applyBoolean(frame, rib, "UNION")


def buildFrame(params):
    fanSize = params["fanSize"]
    fanThickness = params["fanThickness"]
    sideOpening, outerX, outerY, lipBottom, height = frameGeometry(params)
    topOpening = fanSize - 2 * params["topLip"]
    halfX = outerX / 2
    halfY = outerY / 2

    frame = boxBounds(-halfX, halfX, -halfY, halfY, 0, height)
    frame.name = "Fan_Frame_Single"

    # Lower cavity clears the fan frame; smaller upper opening retains it.
    lower = boxBounds(
        -sideOpening / 2, sideOpening / 2,
        -sideOpening / 2, sideOpening / 2,
        -1, lipBottom,
    )
    applyBoolean(frame, lower, "DIFFERENCE")
    upper = boxBounds(
        -topOpening / 2, topOpening / 2,
        -topOpening / 2, topOpening / 2,
        lipBottom - 0.20, height + 1,
    )
    applyBoolean(frame, upper, "DIFFERENCE")

    zCenter = params["fanHousingBottom"] + params["fanHousingHeight"] / 2
    inner = sideOpening / 2
    for side in ("left", "right", "bottom", "top"):
        addRib(frame, 0, 0, side, params, inner, zCenter)

    # Two long (Y) sides get short, thin, flexible locating tabs that drop
    # beside the heatsink. The rest of each side stays open so airflow can
    # escape sideways. Two short (X) ends stop at the fan (fan overhangs GPU).
    tabDepth = params["heatsinkTabDepth"]
    tabThick = params["heatsinkTabThickness"]
    tabWidth = params["heatsinkTabWidth"]
    tabX = params["heatsinkTabX"]
    for sign in (-1, 1):
        yOuterFace = sign * halfY
        yInnerFace = sign * (halfY - tabThick)
        for sx in (-tabX, tabX):
            tab = boxBounds(
                sx - tabWidth / 2, sx + tabWidth / 2,
                min(yOuterFace, yInnerFace), max(yOuterFace, yInnerFace),
                -tabDepth, 0,
            )
            applyBoolean(frame, tab, "UNION")

    # Zip-tie slots through the flexible tabs.
    slotW = params["zipTieWidth"]
    slotH = params["zipTieHeight"]
    tabSlotZ = params["zipTieTabZOffset"]
    for sign in (-1, 1):
        yOuterFace = sign * halfY
        yInnerFace = sign * (halfY - tabThick)
        for sx in (-tabX, tabX):
            slot = boxBounds(
                sx - slotW / 2, sx + slotW / 2,
                min(yOuterFace, yInnerFace) - 1, max(yOuterFace, yInnerFace) + 1,
                tabSlotZ - slotH / 2, tabSlotZ + slotH / 2,
            )
            applyBoolean(frame, slot, "DIFFERENCE")

    # Zip-tie slots through both fan-only end walls.
    endSlotZ = 6.0
    for sign in (-1, 1):
        xInner = sign * sideOpening / 2
        xOuter = sign * halfX
        for sy in (-params["zipTieEndY"], params["zipTieEndY"]):
            slot = boxBounds(
                min(xInner, xOuter) - 1, max(xInner, xOuter) + 1,
                sy - slotW / 2, sy + slotW / 2,
                endSlotZ - slotH / 2, endSlotZ + slotH / 2,
            )
            applyBoolean(frame, slot, "DIFFERENCE")

    # Insert pockets sit in the widened front/back rims, outside the fan cavity.
    insertX = params["insertXOffset"]
    insertY = sideOpening / 2 + params["rimWallThickness"] / 2
    corners = [
        (-insertX, -insertY), (insertX, -insertY),
        (-insertX, insertY), (insertX, insertY),
    ]
    pocketR = params["insertPocketDia"] / 2
    pocketBottom = height - params["insertPocketDepth"]
    for px, py in corners:
        hole = cylZ(px, py, pocketR, pocketBottom, height + 1)
        applyBoolean(frame, hole, "DIFFERENCE")

    frame["fanSizeMm"] = fanSize
    frame["fanThicknessMm"] = fanThickness
    frame["fanRimHeightMm"] = params["fanRimHeight"]
    frame["lipBottomMm"] = lipBottom
    frame["frameHeightMm"] = height
    frame["insertPocketDiaMm"] = params["insertPocketDia"]
    frame["insertPocketDepthMm"] = params["insertPocketDepth"]
    frame["insertXOffsetMm"] = insertX
    frame["insertYOffsetMm"] = insertY
    frame["heatsinkTabDepthMm"] = tabDepth
    frame["heatsinkTabThicknessMm"] = tabThick
    frame["heatsinkTabWidthMm"] = tabWidth
    frame["zipTieSlotMm"] = f"{slotW} x {slotH}"
    frame["printCount"] = 3
    frame["fitStatus"] = "Fits official NF-A9x14 STEP envelope; verify overhang and heatsink clearance before final print"
    return frame


def buildConnector(params, padSpacing):
    length = padSpacing + 12.0
    width = params["connectorWidth"]
    height = params["connectorThickness"]
    holeR = params["connectorHoleDia"] / 2

    conn = boxBounds(-length / 2, length / 2, -width / 2, width / 2, 0, height)
    conn.name = "Fan_Connector"

    # Slotted holes tolerate the added thickness of a TPU seam gasket.
    holeX = padSpacing / 2
    slotLen = params["connectorHoleDia"] + 3.0
    for sx in (-holeX, holeX):
        through = boxBounds(
            sx - slotLen / 2, sx + slotLen / 2,
            -holeR, holeR,
            -1, height + 1,
        )
        applyBoolean(conn, through, "DIFFERENCE")
        counterbore = boxBounds(
            sx - (slotLen + 2.0) / 2, sx + (slotLen + 2.0) / 2,
            -params["connectorCSKDia"] / 2, params["connectorCSKDia"] / 2,
            height - params["connectorCSKDepth"], height + 1,
        )
        applyBoolean(conn, counterbore, "DIFFERENCE")

    conn["holeSpacingMm"] = padSpacing
    conn["holeDiaMm"] = params["connectorHoleDia"]
    conn["slotLengthMm"] = slotLen
    conn["screwType"] = "M3 machine screw into frame heat-set insert"
    conn["printCount"] = 6
    conn["fitStatus"] = "Connector with slotted holes for use with/without seam gasket"
    return conn


def buildFanGasket(params):
    t = params["tpuThickness"]
    outer = params["tpuGasketOuter"] / 2
    inner = params["tpuGasketInner"] / 2
    pad = boxBounds(-outer, outer, -outer, outer, 0, t)
    pad.name = "TPU_Gasket_Fan"
    hole = boxBounds(-inner, inner, -inner, inner, -1, t + 1)
    applyBoolean(pad, hole, "DIFFERENCE")
    pad["thicknessMm"] = t
    pad["outerSizeMm"] = params["tpuGasketOuter"]
    pad["innerSizeMm"] = params["tpuGasketInner"]
    pad["printCount"] = 6
    pad["use"] = "Between fan and heatsink, and between fan and cover"
    return pad


def buildSeamGasket(params):
    t = params["tpuThickness"]
    sideOpening, outerX, outerY, lipBottom, height = frameGeometry(params)
    pad = boxBounds(-outerY / 2, outerY / 2, -height / 2, height / 2, 0, t)
    pad.name = "TPU_Gasket_Seam"
    pad["thicknessMm"] = t
    pad["faceSizeMm"] = f"{outerY} x {height}"
    pad["printCount"] = 2
    pad["use"] = "Between adjacent fan frames"
    return pad


def buildCoverHeatsinkGasket(params):
    t = params["tpuThickness"]
    sideOpening, outerX, outerY, lipBottom, height = frameGeometry(params)
    ring = boxBounds(-outerX / 2, outerX / 2, -outerY / 2, outerY / 2, 0, t)
    ring.name = "TPU_Gasket_Cover_Heatsink"
    hole = boxBounds(
        -sideOpening / 2, sideOpening / 2,
        -sideOpening / 2, sideOpening / 2,
        -1, t + 1,
    )
    applyBoolean(ring, hole, "DIFFERENCE")
    ring["thicknessMm"] = t
    ring["footprintMm"] = f"{outerX:.1f} x {outerY:.1f}"
    ring["printCount"] = 3
    ring["use"] = "Between fan frame bottom and heatsink"
    return ring


def buildTabPad(params):
    t = params["tabPadThickness"]
    w = params["heatsinkTabWidth"]
    h = params["heatsinkTabDepth"]
    # Laid flat for support-free printing: thickness is the Z dimension.
    pad = boxBounds(-w / 2, w / 2, -h / 2, h / 2, 0, t)
    pad.name = "TPU_Pad_Heatsink_Tab"
    pad["padThicknessMm"] = t
    pad["padSizeMm"] = f"{w} x {h}"
    pad["printCount"] = 12
    pad["use"] = "Stick/place on the inside face of each flex heatsink tab, against the heatsink"
    return pad


def buildFanSideSleeve(params):
    t = params["sideSleeveThickness"]
    h = params["sideSleeveHeight"]
    inner = params["fanSize"] + 2 * params["sideSleeveClearance"]
    outer = inner + 2 * t
    sleeve = boxBounds(-outer / 2, outer / 2, -outer / 2, outer / 2, 0, h)
    sleeve.name = "TPU_Sleeve_Fan_Side"
    hole = boxBounds(-inner / 2, inner / 2, -inner / 2, inner / 2, -1, h + 1)
    applyBoolean(sleeve, hole, "DIFFERENCE")
    sleeve["wallThicknessMm"] = t
    sleeve["heightMm"] = h
    sleeve["fitMm"] = f"{inner} x {inner} fan, {outer:.1f} x {outer:.1f} outer"
    sleeve["printCount"] = 3
    sleeve["use"] = "Between fan sides and frame pocket (prints flat as tall square loop, no supports)"
    return sleeve


def exportStl(obj, path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.wm.stl_export(
        filepath=str(path),
        export_selected_objects=True,
        apply_modifiers=True,
        ascii_format=False,
        global_scale=1.0,
        use_scene_unit=False,
    )


def main():
    params = PARAMS
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    frame = buildFrame(params)
    sideOpening, outerX, outerY, lipBottom, height = frameGeometry(params)
    # When frames abut, A's right insert and B's left insert are outerX - 2*xOffset apart.
    bridgeSpacing = outerX - 2 * params["insertXOffset"]
    conn = buildConnector(params, bridgeSpacing)

    # Lay out both parts side by side for the combined Blender scene.
    frame.location.x = -outerX / 2 - 10
    conn.location.x = outerX / 2 + 60
    conn.location.z = 0

    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.length_unit = "MILLIMETERS"
    bpy.context.scene.unit_settings.scale_length = 0.001

    CAD_DIR.mkdir(parents=True, exist_ok=True)
    STL_DIR.mkdir(parents=True, exist_ok=True)
    source = Path(__file__).read_text()
    text = bpy.data.texts.get("build_modular_fan_frame.py") or bpy.data.texts.new("build_modular_fan_frame.py")
    text.clear()
    text.write(source)

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    gasket = buildFanGasket(params)
    seam = buildSeamGasket(params)
    coverHeatsink = buildCoverHeatsinkGasket(params)
    sideSleeve = buildFanSideSleeve(params)
    tabPad = buildTabPad(params)
    gasket.location.x = -outerX / 2 - 10
    gasket.location.y = 160
    seam.location.x = -outerX / 2 - 10
    seam.location.y = 240
    coverHeatsink.location.x = -outerX / 2 - 10
    coverHeatsink.location.y = 320
    sideSleeve.location.x = -outerX / 2 - 10
    sideSleeve.location.y = 420
    tabPad.location.x = -outerX / 2 - 10
    tabPad.location.y = 500

    exportStl(frame, FRAME_STL)
    exportStl(conn, CONNECTOR_STL)
    exportStl(gasket, GASKET_STL)
    exportStl(seam, SEAM_STL)
    exportStl(coverHeatsink, COVER_HEATSINK_STL)
    exportStl(sideSleeve, SIDE_SLEEVE_STL)
    exportStl(tabPad, TAB_PAD_STL)

    print(f"Saved {BLEND_PATH}")
    print(f"Saved {FRAME_STL}")
    print(f"Saved {CONNECTOR_STL}")
    print(f"Saved {GASKET_STL}")
    print(f"Saved {SEAM_STL}")
    print(f"Saved {COVER_HEATSINK_STL}")
    print(f"Saved {SIDE_SLEEVE_STL}")
    print(f"Saved {TAB_PAD_STL}")
    print(f"Frame dims: {tuple(round(v, 2) for v in frame.dimensions)} mm")
    print(f"Connector dims: {tuple(round(v, 2) for v in conn.dimensions)} mm")
    print(f"Connector hole spacing: {bridgeSpacing} mm")


if __name__ == "__main__":
    main()
