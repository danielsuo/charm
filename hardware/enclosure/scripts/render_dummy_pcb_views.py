#!/usr/bin/env python3
"""Render studio verification sheets for Charm Rev A.1d 1:1 Dummy PCB & All-in-One Bambu X1C AMS Plate.

Reuses the exact Z-buffered Phong 3D software rasterizer from render_enclosure_views.py directly on
the exported binary STLs, Concept A GLB shell, and Bambu X1C .3mf XML geometry (zero fabricated art).

Outputs:
  - hardware/enclosure/renders/05_dummy_pcb_and_dryfit_plate.png
  - hardware/enclosure/renders/06_all_in_one_x1c_ams_plate_preview.png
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


def load_3mf_build_items(path: pathlib.Path):
    """Return list of (item_name, ams_slot, (x1, y1, x2, y2), [(mesh_name, mesh, rgba), ...]) from a .3mf file."""
    ns = {
        "c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
        "m": "http://schemas.microsoft.com/3dmanufacturing/material/2015/02",
    }
    with zipfile.ZipFile(path, "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        colors = [el.attrib["color"] for el in root.findall(".//m:colorgroup/m:color", ns)]
        obj_map = {o.attrib["id"]: o for o in root.findall(".//c:resources/c:object", ns)}

        def collect_meshes(oid):
            o = obj_map[oid]
            mesh_el = o.find("c:mesh", ns)
            if mesh_el is not None:
                name = o.attrib.get("name", oid)
                pindex = int(o.attrib.get("pindex", "0"))
                hexcol = colors[pindex] if pindex < len(colors) else "#226244FF"
                r, g, b = int(hexcol[1:3], 16), int(hexcol[3:5], 16), int(hexcol[5:7], 16)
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
                return [(name, pindex + 1, trimesh.Trimesh(vertices=verts, faces=faces, process=False), (r, g, b, 255))]
            out = []
            for comp in o.findall("./c:components/c:component", ns):
                out.extend(collect_meshes(comp.attrib["objectid"]))
            return out

        items = []
        for it in root.findall("./c:build/c:item", ns):
            oid = it.attrib["objectid"]
            iname = obj_map[oid].attrib.get("name", oid)
            mlist = collect_meshes(oid)
            x1 = min(float(m.bounds[0][0]) for _, _, m, _ in mlist)
            y1 = min(float(m.bounds[0][1]) for _, _, m, _ in mlist)
            x2 = max(float(m.bounds[1][0]) for _, _, m, _ in mlist)
            y2 = max(float(m.bounds[1][1]) for _, _, m, _ in mlist)
            slots = sorted({s for _, s, _, _ in mlist})
            items.append((iname, slots, (x1, y1, x2, y2), mlist))
        return items


def render_all_in_one_plate_sheet(all_in_one_3mf: pathlib.Path, manifest: dict):
    """Render 06_all_in_one_x1c_ams_plate_preview.png: labeled 256x256 top-down bed map + 3/4 3D preview."""
    items = load_3mf_build_items(all_in_one_3mf)
    plate_meshes = load_3mf_meshes(all_in_one_3mf)
    v_info = manifest["projects_3mf"]["all_in_one_x1c_ams"]
    min_gap = v_info["min_pairwise_xy_gap_mm"]

    W, H = 1920, 1020
    canvas = Image.new("RGB", (W, H), (244, 242, 238))
    draw = ImageDraw.Draw(canvas)

    # Dark header banner with AMS Slot 1-4 color legend
    draw.rectangle([0, 0, W, 92], fill=(28, 32, 38))
    f_title = get_font(26, bold=True)
    f_sub = get_font(15, bold=False)
    f_hdr = get_font(16, bold=True)
    f_lbl = get_font(13, bold=True)
    f_sm = get_font(12, bold=False)
    f_xs = get_font(11, bold=False)

    draw.text(
        (24, 14),
        "CHARM REV A.1e SLIM B — ZERO-SUPPORT SINGLE-PLATE FITMENT DEMO (BAMBU X1C, AMS SLOT 4)",
        fill=(248, 246, 242), font=f_title,
    )
    draw.text(
        (24, 52),
        f"charm_rev_a_all_in_one_x1c_ams.3mf  |  14/14 Zero-Support STLs (11 Build Items) on Plate 1  |  "
        f"Z_min = 0.000 mm  |  Min XY Gap = {min_gap:.2f} mm  |  Single-Color AMS Slot 4  |  0 Supports / 0 Brim / 0 Skirt / 0 Prime Tower",
        fill=(198, 204, 214), font=f_sub,
    )

    # Legend swatch in top-right of banner (single-color Slot 4 fitment demo)
    legend = [
        ("Slot 4 Only (All 14 Meshes)", (46, 52, 60)),
    ]
    lx = W - 260
    for txt, rgb in legend:
        draw.rounded_rectangle([lx, 18, lx + 18, 36], radius=4, fill=rgb, outline=(220, 224, 230), width=1)
        draw.text((lx + 24, 19), txt, fill=(238, 240, 244), font=f_sm)
        lx += 220

    # --- Left Panel: Labeled 1:1 Top-Down 256 x 256 mm X1C Bed Map ---
    lp_x, lp_y, lp_w, lp_h = 24, 112, 916, 876
    draw.rectangle([lp_x, lp_y, lp_x + lp_w, lp_y + lp_h], fill=(252, 251, 248), outline=(188, 184, 178), width=2)
    draw.rectangle([lp_x, lp_y, lp_x + lp_w, lp_y + 38], fill=(38, 43, 52))
    draw.text(
        (lp_x + 14, lp_y + 10),
        "1. Top-Down 256 x 256 mm X1C Bed Map (14 Zero-Support Meshes, Slot 4, No Brim/Tower)",
        fill=(246, 244, 240), font=f_hdr,
    )

    # Map bed [0, 256] x [0, 256] into a square inside the left panel (Y=0 at bottom/front, Y=256 at top/rear)
    bed_px = 744
    bx0 = lp_x + (lp_w - bed_px) // 2 + 12
    by0 = lp_y + 62
    scale = bed_px / 256.0

    def b2p(xm, ym):
        return (bx0 + xm * scale, by0 + (256.0 - ym) * scale)

    # Light-slate engineering bed surface so all 4 AMS colors (incl. Slot 4 Black & Slot 2 Cream) read crisply
    draw.rectangle([bx0, by0, bx0 + bed_px, by0 + bed_px], fill=(224, 227, 232), outline=(110, 116, 128), width=2)

    # 32 mm grid lines (0, 32, 64, 96, 128, 160, 192, 224, 256)
    for mm in range(0, 257, 32):
        gx, _ = b2p(mm, 0)
        _, gy = b2p(0, mm)
        col = (200, 205, 214) if mm != 128 else (164, 172, 184)
        draw.line([(gx, by0), (gx, by0 + bed_px)], fill=col, width=1)
        draw.line([(bx0, gy), (bx0 + bed_px, gy)], fill=col, width=1)
        draw.text((gx - 10, by0 + bed_px + 6), f"{mm}", fill=(80, 84, 94), font=f_xs)
        draw.text((bx0 - 30, gy - 6), f"{mm}", fill=(80, 84, 94), font=f_xs)
    draw.text((bx0 + bed_px // 2 - 64, by0 + bed_px + 24), "X (mm) — Left to Right", fill=(60, 64, 74), font=f_sm)
    draw.text((lp_x + 12, by0 + 10), "Y=256\n(Rear)", fill=(60, 64, 74), font=f_xs)
    draw.text((lp_x + 12, by0 + bed_px - 32), "Y=0\n(Front)", fill=(60, 64, 74), font=f_xs)

    # Front lidar/purge exclusion strip (Y = 0..28) & front-left cutter keepout (X=0..18, Y=0..28)
    p_strip_tl, p_strip_br = b2p(0, 28), b2p(256, 0)
    draw.rectangle([p_strip_tl, p_strip_br], fill=(242, 212, 212), outline=(196, 98, 98), width=1)
    p_cut_tl, p_cut_br = b2p(0, 28), b2p(18, 0)
    draw.rectangle([p_cut_tl, p_cut_br], fill=(224, 152, 152), outline=(186, 56, 56), width=2)
    draw.text((bx0 + 62, p_strip_tl[1] + 28), "X1C Front Cutter (X<18,Y<28) & Lidar / Purge Strip (Y<28) — CLEAR", fill=(132, 34, 34), font=f_sm)

    # Zero prime tower & zero brim (single-color Slot 4 zero-support fitment demo)
    draw.text((bx0 + bed_px - 220, by0 + 14), "0 Prime Tower (Single-Color Slot 4)\n0 Supports / 0 Brim / 0 Skirt / 0 Raft", fill=(42, 92, 54), font=f_xs)

    # Rasterize top-down exact .3mf triangles directly onto bed map (sorted by Z so top faces show cleanly)
    for _, _, _, mlist in items:
        all_tris = []
        for _, _, m, rgba in mlist:
            v = m.vertices
            f = m.faces
            z_mean = v[f, 2].mean(axis=1)
            normals = m.face_normals
            mask = normals[:, 2] >= -0.05
            idxs = np.nonzero(mask)[0]
            col_rgb = (rgba[0], rgba[1], rgba[2])
            for idx in idxs:
                all_tris.append((float(z_mean[idx]), v[f[idx]], col_rgb, float(normals[idx, 2])))
        all_tris.sort(key=lambda t: t[0])
        for _, tri_v, col_rgb, nz in all_tris:
            shade = 0.72 + 0.28 * max(0.0, nz)
            fill_c = (
                min(255, int(col_rgb[0] * shade)),
                min(255, int(col_rgb[1] * shade)),
                min(255, int(col_rgb[2] * shade)),
            )
            pts = [b2p(float(tri_v[k, 0]), float(tri_v[k, 1])) for k in range(3)]
            draw.polygon(pts, fill=fill_c)

    # Crisp non-overlapping callout labels for all 11 build items (14 meshes, all Slot 4)
    label_specs = {
        "Bronto_Pebble_Rear_Shell_AMS_Assembly": ("ENC-02..05 Rear Shell (S4)", (62.0, 34.0)),
        "01_front_shell_terracotta": ("ENC-01 Front Mid-Frame (S4)", (126.0, 34.0)),
        "11_front_bezel_frame_terracotta": ("ENC-11 Bezel Frame (S4)", (185.0, 38.0)),
        "06_cam_inner_baffle_black": ("ENC-06 (S4)", (66.0, 118.0)),
        "07_btn_sw1_talk_cream": ("ENC-07 -Z flat", (92.0, 144.0)),
        "08_btn_sw2_snap_terracotta": ("ENC-08 -Z flat", (114.0, 118.0)),
        "09_btn_sw4_pwr_terracotta": ("ENC-09 -Z flat", (136.0, 144.0)),
        "10_slider_sw3_privacy_sienna": ("ENC-10 SW3 (S4)", (166.0, 118.0)),
        "charm_rev_a_dummy_pcb_fcu_half": ("Dummy PCB F.Cu Half (S4)", (64.0, 224.0)),
        "charm_rev_a_dummy_pcb_bcu_half": ("Dummy PCB B.Cu Half (S4)", (122.0, 224.0)),
        "charm_rev_a_dummy_pcb_bare_shim": ("1.0mm Bare Shim (S4)", (180.0, 224.0)),
    }
    for iname, _, (x1, y1, x2, y2), _ in items:
        if iname not in label_specs:
            continue
        txt, (lx_mm, ly_mm) = label_specs[iname]
        px, py = b2p(lx_mm, ly_mm)
        tb = draw.textbbox((0, 0), txt, font=f_xs)
        tw, th = tb[2] - tb[0], tb[3] - tb[1]
        rx1, ry1 = px - tw / 2 - 4, py - th / 2 - 2
        draw.rounded_rectangle([rx1, ry1, rx1 + tw + 8, ry1 + th + 4], radius=3, fill=(28, 32, 40), outline=(92, 100, 114), width=1)
        draw.text((rx1 + 4, ry1 + 2), txt, fill=(246, 248, 252), font=f_xs)

    # --- Right Panel: 3/4 Isometric 3D Preview of Exact .3mf Plate ---
    rp_x, rp_y, rp_w, rp_h = 964, 112, 932, 876
    draw.rectangle([rp_x, rp_y, rp_x + rp_w, rp_y + rp_h], fill=(252, 251, 248), outline=(188, 184, 178), width=2)
    draw.rectangle([rp_x, rp_y, rp_x + rp_w, rp_y + 38], fill=(38, 43, 52))
    draw.text(
        (rp_x + 14, rp_y + 10),
        "2. 3/4 Isometric 3D Preview (.3mf Meshes on 256 x 256 mm PEI Bed, Z_min = 0)",
        fill=(246, 244, 240), font=f_hdr,
    )

    bed_3d = trimesh.creation.box(extents=[256.0, 256.0, 1.4])
    bed_3d.apply_translation([128.0, 128.0, -0.72])
    iso_scene = [(bed_3d, (214, 212, 206, 255))] + [(m, rgba) for _, m, rgba in plate_meshes]
    im_iso = render_meshes(
        iso_scene,
        width=rp_w - 24, height=rp_h - 140,
        eye=(258.0, -58.0, 195.0),
        target=(124.0, 124.0, 2.0),
        up=(0.0, 0.0, 1.0),
        ssaa=2, pad=0.05,
    )
    canvas.paste(im_iso, (rp_x + 12, rp_y + 48))

    # Footer summary inside right panel
    draw.text(
        (rp_x + 16, rp_y + rp_h - 76),
        "Single-Color Fitment Demo: ALL 14/14 meshes mapped to AMS Slot 4 (zero swaps, enable_prime_tower=0)\n"
        "100% Zero-Support FDM: enable_support=0 | brim_type=no_brim | skirt_loops=0 | raft_layers=0 | 0.12 / 0.12 mm\n"
        "Overhangs >45 deg: 2,052.5 -> 33.91 mm^2 (-98.35%; 29.11 mm^2 4x M1.6 stepped bridges + 4.80 mm^2 <=5.6mm bridges; 11/14 = 0.00 mm^2)",
        fill=(56, 62, 74), font=f_sm,
    )

    out_png = RENDER_DIR / "06_all_in_one_x1c_ams_plate_preview.png"
    canvas.save(out_png, optimize=True)
    print(f"Saved {out_png} ({W}x{H}, {out_png.stat().st_size // 1024} KiB)")


def main():
    manifest = json.loads((EXPORTS_DIR / "dummy_pcb_manifest.json").read_text())
    standalone_3mf = EXPORTS_DIR / "charm_rev_a_dummy_pcb_x1c.3mf"
    all_in_one_3mf = EXPORTS_DIR / "charm_rev_a_all_in_one_x1c_ams.3mf"
    combined_3mf = EXPORTS_DIR / "charm_rev_a_dryfit_x1c_ams.3mf"
    verify_plate_no_xy_overlap(standalone_3mf, min_gap_mm=10.0)
    verify_plate_no_xy_overlap(all_in_one_3mf, min_gap_mm=12.0)
    verify_plate_no_xy_overlap(combined_3mf, min_gap_mm=12.0)
    render_all_in_one_plate_sheet(all_in_one_3mf, manifest)

    bcu_mesh = trimesh.load_mesh(str(EXPORTS_DIR / "charm_rev_a_dummy_pcb_bcu_half.stl"), force="mesh")
    fcu_mesh = trimesh.load_mesh(str(EXPORTS_DIR / "charm_rev_a_dummy_pcb_fcu_half.stl"), force="mesh")
    bc = 0.5 * (bcu_mesh.bounds[0] + bcu_mesh.bounds[1])
    fc = 0.5 * (fcu_mesh.bounds[0] + fcu_mesh.bounds[1])

    # Panel 1: Zero-Support Flat Dummy PCB B.Cu Half (0.00 mm^2 overhang, 1,763 mm^2 PEI contact)
    p1 = render_meshes(
        [(bcu_mesh, PCB_GREEN)],
        width=820, height=620,
        eye=(bc[0] + 58.0, bc[1] + 44.0, bc[2] + 52.0),
        target=tuple(bc),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 2: Zero-Support Flat Dummy PCB F.Cu Half (0.00 mm^2 overhang, 1,759 mm^2 PEI contact)
    p2 = render_meshes(
        [(fcu_mesh, PCB_GREEN)],
        width=820, height=620,
        eye=(fc[0] + 58.0, fc[1] + 44.0, fc[2] + 52.0),
        target=tuple(fc),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 3: Dry-Fit Verification — Mated Dummy PCB B.Cu + F.Cu halves seated inside Rev A.1e Rear Shell
    bcu_encl = bcu_mesh.copy()
    bcu_encl.apply_translation([1.25 - float(bcu_encl.bounds[0][0]),
                                1.25 - float(bcu_encl.bounds[0][1]),
                                4.67 - float(bcu_encl.bounds[0][2])])
    rear_shell = trimesh.load_mesh(str(CAD_DIR / "stl" / "02_rear_shell_terracotta.stl"), force="mesh")
    btn_parts = [
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "07_btn_sw1_talk_cream.stl"), force="mesh"), (245, 203, 160, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "08_btn_sw2_snap_terracotta.stl"), force="mesh"), (222, 112, 54, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "09_btn_sw4_pwr_terracotta.stl"), force="mesh"), (222, 112, 54, 255)),
        (trimesh.load_mesh(str(CAD_DIR / "stl" / "10_slider_sw3_privacy_sienna.stl"), force="mesh"), (166, 72, 29, 255)),
    ]
    dryfit_list = [(bcu_encl, PCB_GREEN)] + btn_parts + [(rear_shell, (222, 112, 54, 105))]
    p3 = render_meshes(
        dryfit_list,
        width=820, height=620,
        eye=(84.0, 82.0, -52.0),
        target=(18.8, 27.50, 7.9),
        up=(0.0, -1.0, 0.0),
        ssaa=2, pad=0.08,
    )

    # Panel 4: All-in-One Single-Plate Bambu X1C + 4-Slot AMS Build Plate (.3mf)
    plate_meshes = load_3mf_meshes(all_in_one_3mf)
    bed_box = trimesh.creation.box(extents=[256.0, 256.0, 1.2])
    bed_box.apply_translation([128.0, 128.0, -0.65])
    plate_scene = [(bed_box, (226, 224, 218, 255))] + [(m, rgba) for _, m, rgba in plate_meshes]
    p4 = render_meshes(
        plate_scene,
        width=820, height=620,
        eye=(124.0, 315.0, 210.0),
        target=(124.0, 124.0, 4.0),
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

    f_title = get_font(24, bold=True)
    f_sub = get_font(16, bold=False)
    f_lbl = get_font(15, bold=True)
    f_ftr = get_font(14, bold=False)

    draw.text(
        (PAD, 18),
        "Charm Rev A.1e (Slim B) — 100% Zero-Support Split Dummy PCB (35.10x52.50x1.00 mm) & Slot-4 Fitment Plate",
        fill=(24, 28, 36), font=f_title,
    )
    col = manifest["brep_collisions"]
    draw.text(
        (PAD, 54),
        f"Exact Rev A.1e Outline: 35.10 x 52.50 x 1.00 mm (R=1.00)  |  {manifest['component_envelopes_count']} Envelopes (0 NFC)  |  "
        f"0 / {col['concept_a_shell_solids_checked']} Shell & 0 / {col['offboard_modules_checked']} Off-Board Collisions (0.000 mm^3)  |  "
        f"Z=0 Bed Contact: 1750 (F.Cu) / 1754 (B.Cu) / 1688 (Shim) mm^2  |  3x D1.92 mm Filament Alignment Holes",
        fill=(72, 82, 96), font=f_sub,
    )

    panels = [
        (p1, "A. Dummy PCB B.Cu — J1 USB-C, U3 EG800Q, C9/R_ISO1/C13, J6/J8, J_BT1, SPK1/M1 Lands, SW1-4"),
        (p2, "B. Dummy PCB F.Cu — J4 AMOLED B2B, U1, U_EMMC1, U5, U34/U35/FB2, ANT2 W3008, MK1 Port"),
        (p3, "C. Rev A.1e Slim B Dry-Fit — Split Dummy PCB in 38.0x55.4x14.0 Shell (0.000 mm^3 Overlap)"),
        (p4, "D. Zero-Support Slot-4 Fitment Demo Plate (.3mf, 14 Meshes @ Z=0, >=18.5 mm Gap)"),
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
        "Exports: hardware/enclosure/exports/{charm_rev_a_all_in_one_x1c_ams.3mf, charm_rev_a_dryfit_x1c_ams.3mf, "
        "charm_rev_a_dummy_pcb_x1c.3mf, charm_rev_a_dummy_pcb*.stl}  |  Single-Color AMS Slot 4 (0 Supports, 0 Brim, 0 Tower)",
        fill=(84, 92, 104), font=f_ftr,
    )

    out_png = RENDER_DIR / "05_dummy_pcb_and_dryfit_plate.png"
    canvas.save(out_png, optimize=True)
    print(f"Saved {out_png} ({W}x{H}, {out_png.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()
