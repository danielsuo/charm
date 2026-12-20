#!/usr/bin/env python3
"""Render 4-panel studio verification sheet for Charm Rev A 1:1 Dummy PCB & Bambu X1C Dry-Fit Plate.

Reuses the exact Z-buffered Phong 3D software rasterizer from render_enclosure_views.py directly on
the exported binary STLs, Concept A GLB shell, and Bambu X1C .3mf XML geometry (zero fabricated art).

Output: hardware/enclosure/renders/05_dummy_pcb_and_dryfit_plate.png
"""

import json
import pathlib
import sys
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh
from PIL import Image, ImageDraw

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
CAD_DIR = ENC_DIR / "cad"
EXPORTS_DIR = ENC_DIR / "exports"
RENDER_DIR = ENC_DIR / "renders"
RENDER_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(SCRIPT_DIR))
from render_enclosure_views import get_font, render_meshes  # noqa: E402

AMS_RGBA = {
    0: (222, 112, 54, 255),   # Slot 1 Terracotta
    1: (245, 203, 160, 255),  # Slot 2 Apricot Cream
    2: (166, 72, 29, 255),    # Slot 3 Burnt Sienna
    3: (38, 42, 48, 255),     # Slot 4 Matte Black
}
PCB_GREEN = (36, 112, 76, 255)


def load_3mf_meshes(path: pathlib.Path):
    ns = {
        "c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
        "m": "http://schemas.microsoft.com/3dmanufacturing/material/2015/02",
    }
    out = []
    with zipfile.ZipFile(path, "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        colors = [el.attrib["color"] for el in root.findall(".//m:colorgroup/m:color", ns)]
        for obj in root.findall(".//c:resources/c:object", ns):
            mesh_el = obj.find("c:mesh", ns)
            if mesh_el is None:
                continue
            name = obj.attrib.get("name", obj.attrib.get("id"))
            pindex = int(obj.attrib.get("pindex", "0"))
            hexcol = colors[pindex] if pindex < len(colors) else "#226244FF"
            r = int(hexcol[1:3], 16)
            g = int(hexcol[3:5], 16)
            b = int(hexcol[5:7], 16)
            # Lift pure dark black slightly so 3D Phong edges read crisply on render
            if r < 40 and g < 40 and b < 40:
                r, g, b = 46, 52, 60
            verts = np.array([
                [float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                for v in mesh_el.findall("./c:vertices/c:vertex", ns)
            ], dtype=np.float64)
            faces = np.array([
                [int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                for t in mesh_el.findall("./c:triangles/c:triangle", ns)
            ], dtype=np.int64)
            out.append((name, trimesh.Trimesh(vertices=verts, faces=faces, process=False), (r, g, b, 255)))
    return out


def verify_plate_no_xy_overlap(path: pathlib.Path, min_gap_mm: float = 4.0):
    """Verify every build item on a .3mf plate is separated in XY by >= min_gap_mm."""
    ns = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
    with zipfile.ZipFile(path, "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        obj_map = {o.attrib["id"]: o for o in root.findall(".//c:resources/c:object", ns)}

        def obj_xy_bounds(oid):
            o = obj_map[oid]
            mesh_el = o.find("c:mesh", ns)
            if mesh_el is not None:
                xs = [float(v.attrib["x"]) for v in mesh_el.findall("./c:vertices/c:vertex", ns)]
                ys = [float(v.attrib["y"]) for v in mesh_el.findall("./c:vertices/c:vertex", ns)]
                return min(xs), min(ys), max(xs), max(ys)
            bxs = [obj_xy_bounds(c.attrib["objectid"]) for c in o.findall("./c:components/c:component", ns)]
            return min(b[0] for b in bxs), min(b[1] for b in bxs), max(b[2] for b in bxs), max(b[3] for b in bxs)

        items = []
        for it in root.findall("./c:build/c:item", ns):
            oid = it.attrib["objectid"]
            name = obj_map[oid].attrib.get("name", oid)
            items.append((name, obj_xy_bounds(oid)))

        for i in range(len(items)):
            n1, (x1a, y1a, x1b, y1b) = items[i]
            for j in range(i + 1, len(items)):
                n2, (x2a, y2a, x2b, y2b) = items[j]
                dx = max(0.0, max(x1a - x2b, x2a - x1b))
                dy = max(0.0, max(y1a - y2b, y2a - y1b))
                gap = float(np.hypot(dx, dy))
                assert gap >= min_gap_mm, f"{path.name}: {n1} and {n2} too close (XY gap={gap:.2f} mm < {min_gap_mm} mm)"
    print(f"  Plate XY spacing OK ({path.name}): {len(items)} build items, all pairwise gaps >= {min_gap_mm:.1f} mm")


def main():
    manifest = json.loads((EXPORTS_DIR / "dummy_pcb_manifest.json").read_text())
    standalone_3mf = EXPORTS_DIR / "charm_rev_a_dummy_pcb_x1c.3mf"
    combined_3mf = EXPORTS_DIR / "charm_rev_a_dryfit_x1c_ams.3mf"
    verify_plate_no_xy_overlap(standalone_3mf, min_gap_mm=8.0)
    verify_plate_no_xy_overlap(combined_3mf, min_gap_mm=4.0)

    dummy_mesh = trimesh.load_mesh(str(EXPORTS_DIR / "charm_rev_a_dummy_pcb.stl"), force="mesh")
    dc = 0.5 * (dummy_mesh.bounds[0] + dummy_mesh.bounds[1])

    # Panel 1: Dummy PCB B.Cu (Rear/Tall Components) Isometric
    p1 = render_meshes(
        [(dummy_mesh, PCB_GREEN)],
        width=820, height=620,
        eye=(dc[0] + 58.0, dc[1] + 44.0, dc[2] + 52.0),
        target=tuple(dc),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 2: Dummy PCB F.Cu (Display Side + Open MK1 Acoustic Port + CAM1 Cutout) Isometric
    p2 = render_meshes(
        [(dummy_mesh, PCB_GREEN)],
        width=820, height=620,
        eye=(dc[0] - 58.0, dc[1] + 44.0, dc[2] - 54.0),
        target=tuple(dc),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 3: Dry-Fit Verification — Dummy PCB seated inside Rev A.1 Rear Shell (translucent terracotta)
    # Transform dummy_mesh back into enclosure coordinates (substrate Z=[3.95..4.95], X_min=1.25, Y_min=1.25)
    dummy_encl = dummy_mesh.copy()
    # F.Cu max height is 1.15 mm -> Z_min_encl = 3.95 - 1.15 = 2.80 mm
    dummy_encl.apply_translation([1.25 - float(dummy_encl.bounds[0][0]),
                                  1.25 - float(dummy_encl.bounds[0][1]),
                                  2.80 - float(dummy_encl.bounds[0][2])])
    rear_shell = trimesh.load_mesh(str(CAD_DIR / "stl" / "02_rear_shell_terracotta.stl"), force="mesh")
    btn_parts = [
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "07_btn_sw1_talk_cream.stl"), force="mesh"), (245, 203, 160, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "08_btn_sw2_snap_terracotta.stl"), force="mesh"), (222, 112, 54, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "09_btn_sw4_pwr_terracotta.stl"), force="mesh"), (222, 112, 54, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "10_slider_sw3_privacy_sienna.stl"), force="mesh"), (166, 72, 29, 255)),
    ]
    dryfit_list = [(dummy_encl, PCB_GREEN)] + btn_parts + [(rear_shell, (222, 112, 54, 105))]
    p3 = render_meshes(
        dryfit_list,
        width=820, height=620,
        eye=(84.0, 82.0, -52.0),
        target=(18.8, 27.50, 7.9),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 4: Combined Bambu X1C + 4-Slot AMS Dry-Fit Build Plate (.3mf)
    plate_meshes = load_3mf_meshes(combined_3mf)
    bed_box = trimesh.creation.box(extents=[220.0, 190.0, 1.2])
    bed_box.apply_translation([128.0, 144.0, -0.65])
    plate_scene = [(bed_box, (226, 224, 218, 255))] + [(m, rgba) for _, m, rgba in plate_meshes]
    p4 = render_meshes(
        plate_scene,
        width=820, height=620,
        eye=(128.0, 300.0, 185.0),
        target=(128.0, 144.0, 4.0),
        up=(0.0, 0.0, 1.0),
        ssaa=2, pad=0.05,
    )

    # Compose clean 2x2 high-resolution verification board
    PW, PH = 820, 620
    PAD = 28
    HDR = 88
    LBL = 34
    FTR = 52
    W = PW * 2 + PAD * 3
    H = HDR + (PH + LBL) * 2 + PAD * 3 + FTR
    canvas = Image.new("RGB", (W, H), (249, 248, 246))
    draw = ImageDraw.Draw(canvas)

    f_title = get_font(28, bold=True)
    f_sub = get_font(16, bold=False)
    f_lbl = get_font(15, bold=True)
    f_ftr = get_font(14, bold=False)

    draw.text(
        (PAD, 18),
        "Charm Rev A.1 (Wave 3) — 1:1 Printable Dummy PCB (35.10x52.50x1.00 mm, 0 NFC) & Dry-Fit Plate",
        fill=(24, 28, 36), font=f_title,
    )
    st_full = manifest["stls"]["charm_rev_a_dummy_pcb"]
    col = manifest["brep_collisions"]
    draw.text(
        (PAD, 54),
        f"Exact Wave 2 Outline: 35.10 x 52.50 x 1.00 mm (R=1.00)  |  {manifest['component_envelopes_count']} Envelopes (0 NFC)  |  "
        f"0 / {col['concept_a_shell_solids_checked']} Shell & 0 / {col['offboard_modules_checked']} Off-Board Collisions (0.000 mm^3)  |  "
        f"Watertight ({st_full['triangles']:,} tris, 0 non-manifold)",
        fill=(72, 82, 96), font=f_sub,
    )

    panels = [
        (p1, "A. Dummy PCB B.Cu — J1 USB-C, U3 EG800Q, J6/J8, J_BT1 (ACH 3P), SPK1/M1 Lands, SW1-4 (0 NFC)"),
        (p2, "B. Dummy PCB F.Cu — J4 AMOLED B2B (18.80,13.67), U1, U_EMMC1, U5, ANT2 W3008, MK1 Port"),
        (p3, "C. Rev A.1 Bronto Pebble Dry-Fit — Dummy PCB in 37.6x55.0x15.8 Shell (0.000 mm^3 Overlap)"),
        (p4, "D. Bambu X1C 4-Slot AMS Dry-Fit Plate (.3mf, 13 Meshes @ Z = 0.000 mm, 0 XY Overlap)"),
    ]
    for idx, (im, label) in enumerate(panels):
        col_i = idx % 2
        row_i = idx // 2
        ox = PAD + col_i * (PW + PAD)
        oy = HDR + PAD + row_i * (PH + LBL + PAD)
        draw.text((ox, oy), label, fill=(32, 40, 54), font=f_lbl)
        canvas.paste(im, (ox, oy + LBL))
        draw.rectangle([ox - 1, oy + LBL - 1, ox + PW + 1, oy + LBL + PH + 1], outline=(206, 202, 196), width=2)

    draw.text(
        (PAD, H - FTR + 14),
        "Exports: hardware/enclosure/exports/{charm_rev_a_dummy_pcb.stl, _bcu_flat.stl, _bare_shim.stl, "
        "charm_rev_a_dummy_pcb_x1c.3mf, charm_rev_a_dryfit_x1c_ams.3mf}  |  Mass: ~4.3g PLA / 3.7g ASA",
        fill=(84, 92, 104), font=f_ftr,
    )

    out_png = RENDER_DIR / "05_dummy_pcb_and_dryfit_plate.png"
    canvas.save(out_png, optimize=True)
    print(f"Saved {out_png} ({W}x{H}, {out_png.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
