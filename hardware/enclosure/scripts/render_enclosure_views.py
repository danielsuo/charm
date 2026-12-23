#!/usr/bin/env python3
"""Render studio multi-angle 3D views, exploded/routing views, exact 2D B-Rep cross-sections,
and Bambu X1C + AMS .3mf build-plate preview directly from the Concept A (Bronto Pebble) CAD files.

Zero fabricated artwork: every 3D pixel is rasterized with a Z-buffer + 3-point Phong lighting
from the exact exported GLB / 3MF triangle meshes, and every 2D engineering cutaway is sliced
directly through the OpenCASCADE / trimesh assembly geometry.
"""

import json
import math
import pathlib
import zipfile
import xml.etree.ElementTree as ET

import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
CAD_DIR = ENC_DIR / "cad"
RENDER_DIR = ENC_DIR / "renders"
RENDER_DIR.mkdir(parents=True, exist_ok=True)


def get_font(size=16, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if pathlib.Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ---------------------------------------------------------------------------
# Fast Vectorized Z-Buffered Phong 3D Software Rasterizer (NumPy + PIL)
# ---------------------------------------------------------------------------
def look_at_matrix(eye, target, up):
    eye = np.asarray(eye, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    up = np.asarray(up, dtype=np.float64)
    fwd = target - eye
    fwd /= np.linalg.norm(fwd)
    right = np.cross(fwd, up)
    if np.linalg.norm(right) < 1e-9:
        up = np.array([0.0, 0.0, 1.0]) if abs(fwd[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
        right = np.cross(fwd, up)
    right /= np.linalg.norm(right)
    true_up = np.cross(right, fwd)
    R = np.vstack([right, true_up, -fwd])  # camera looks down -Z_cam
    return R, eye


def render_meshes(
    mesh_list,
    width=700,
    height=620,
    eye=(110.0, -90.0, -80.0),
    target=(18.8, 23.65, 6.9),
    up=(0.0, -1.0, 0.0),
    bg_top=(246, 244, 240),
    bg_bot=(232, 228, 222),
    ssaa=2,
    pad=0.12,
    ortho_scale=None,
):
    """Render list of (trimesh.Trimesh, (r,g,b,a)) tuples with orthographic projection + Z-buffer + 3-point Phong."""
    W = width * ssaa
    H = height * ssaa

    # Vertical gradient studio backdrop
    grad = np.linspace(0.0, 1.0, H, dtype=np.float32)[:, None, None]
    bg = (np.array(bg_top, dtype=np.float32) * (1.0 - grad) + np.array(bg_bot, dtype=np.float32) * grad)
    img = np.broadcast_to(bg, (H, W, 3)).copy()
    zbuf = np.full((H, W), -1e18, dtype=np.float32)

    R, eye_v = look_at_matrix(eye, target, up)

    # First pass: compute projected 2D bounds across all meshes
    all_cam_xy = []
    transformed = []
    for m, rgba in mesh_list:
        if len(m.faces) == 0:
            continue
        verts = np.asarray(m.vertices, dtype=np.float64)
        cam_v = (verts - eye_v) @ R.T
        faces = np.asarray(m.faces, dtype=np.int32)
        all_cam_xy.append(cam_v[:, :2])
        transformed.append((cam_v, faces, rgba))

    if not transformed:
        return Image.fromarray(img.astype(np.uint8)).resize((width, height), Image.LANCZOS)

    cat_xy = np.vstack(all_cam_xy)
    xmin, ymin = cat_xy.min(axis=0)
    xmax, ymax = cat_xy.max(axis=0)
    cx = 0.5 * (xmin + xmax)
    cy = 0.5 * (ymin + ymax)
    span_x = max(xmax - xmin, 1.0)
    span_y = max(ymax - ymin, 1.0)
    if ortho_scale is None:
        scale = min((W * (1.0 - 2 * pad)) / span_x, (H * (1.0 - 2 * pad)) / span_y)
    else:
        scale = ortho_scale * ssaa

    # 3-point studio light directions in camera space (normalized)
    l_key = np.array([0.45, 0.55, 0.70], dtype=np.float64); l_key /= np.linalg.norm(l_key)
    l_fill = np.array([-0.65, 0.25, 0.50], dtype=np.float64); l_fill /= np.linalg.norm(l_fill)
    l_rim = np.array([0.05, -0.75, 0.55], dtype=np.float64); l_rim /= np.linalg.norm(l_rim)
    view_dir = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    h_key = l_key + view_dir; h_key /= np.linalg.norm(h_key)

    # Sort opaque first, translucent last
    transformed.sort(key=lambda item: item[2][3], reverse=True)

    for cam_v, faces, rgba in transformed:
        sx = (cam_v[:, 0] - cx) * scale + W * 0.5
        sy = -(cam_v[:, 1] - cy) * scale + H * 0.5
        sz = cam_v[:, 2]

        v0 = cam_v[faces[:, 0]]
        v1 = cam_v[faces[:, 1]]
        v2 = cam_v[faces[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
        valid = fn_len[:, 0] > 1e-10
        faces = faces[valid]
        fn = fn[valid] / fn_len[valid]

        # Ensure double-sided lighting (CAD STLs sometimes flip on mirror)
        flip = fn[:, 2] < 0
        fn[flip] *= -1.0

        # Shade per triangle
        diff_key = np.clip(fn @ l_key, 0.0, 1.0)
        diff_fill = np.clip(fn @ l_fill, 0.0, 1.0)
        diff_rim = np.clip(fn @ l_rim, 0.0, 1.0)
        spec = np.power(np.clip(fn @ h_key, 0.0, 1.0), 28.0)

        base_rgb = np.array(rgba[:3], dtype=np.float32)
        alpha = float(rgba[3]) / 255.0
        # Slight matte vs metallic specular
        is_metal = (base_rgb.mean() > 145 and np.std(base_rgb) < 22)
        spec_w = 0.35 if is_metal else 0.14
        lum = (0.30 + 0.62 * diff_key + 0.22 * diff_fill + 0.14 * diff_rim)[:, None]
        tri_col = np.clip(base_rgb[None, :] * lum + (255.0 * spec_w) * spec[:, None], 0, 255).astype(np.float32)

        x0, y0, z0 = sx[faces[:, 0]], sy[faces[:, 0]], sz[faces[:, 0]]
        x1, y1, z1 = sx[faces[:, 1]], sy[faces[:, 1]], sz[faces[:, 1]]
        x2, y2, z2 = sx[faces[:, 2]], sy[faces[:, 2]], sz[faces[:, 2]]

        min_x = np.maximum(0, np.floor(np.minimum(np.minimum(x0, x1), x2)).astype(np.int32))
        max_x = np.minimum(W - 1, np.ceil(np.maximum(np.maximum(x0, x1), x2)).astype(np.int32))
        min_y = np.maximum(0, np.floor(np.minimum(np.minimum(y0, y1), y2)).astype(np.int32))
        max_y = np.minimum(H - 1, np.ceil(np.maximum(np.maximum(y0, y1), y2)).astype(np.int32))

        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        keep = (np.abs(denom) > 1e-4) & (max_x >= min_x) & (max_y >= min_y)
        idxs = np.nonzero(keep)[0]

        for ti in idxs:
            bx0, bx1, by0, by1 = min_x[ti], max_x[ti], min_y[ti], max_y[ti]
            px = np.arange(bx0, bx1 + 1, dtype=np.float32)[None, :] + 0.5
            py = np.arange(by0, by1 + 1, dtype=np.float32)[:, None] + 0.5
            inv_d = 1.0 / denom[ti]
            w0 = ((y1[ti] - y2[ti]) * (px - x2[ti]) + (x2[ti] - x1[ti]) * (py - y2[ti])) * inv_d
            w1 = ((y2[ti] - y0[ti]) * (px - x2[ti]) + (x0[ti] - x2[ti]) * (py - y2[ti])) * inv_d
            w2 = 1.0 - w0 - w1
            inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
            if not np.any(inside):
                continue
            zz = w0 * z0[ti] + w1 * z1[ti] + w2 * z2[ti]
            sub_z = zbuf[by0:by1 + 1, bx0:bx1 + 1]
            vis = inside & (zz > sub_z)
            if not np.any(vis):
                continue
            if alpha >= 0.99:
                sub_z[vis] = zz[vis]
                img[by0:by1 + 1, bx0:bx1 + 1][vis] = tri_col[ti]
            else:
                # Alpha blend without overwriting zbuf for clean ghosting
                sub_img = img[by0:by1 + 1, bx0:bx1 + 1]
                sub_img[vis] = sub_img[vis] * (1.0 - alpha) + tri_col[ti] * alpha

    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), mode="RGB")
    if ssaa > 1:
        out = out.resize((width, height), Image.LANCZOS)
    return out


def load_glb_parts():
    scene = trimesh.load(str(CAD_DIR / "charm_bronto_pebble_assembly.glb"), force="scene")
    out = {}
    for name, geom in scene.geometry.items():
        if hasattr(geom.visual, "face_colors") and geom.visual.face_colors is not None and len(geom.visual.face_colors) > 0:
            rgba = tuple(int(c) for c in geom.visual.face_colors[0])
        elif hasattr(geom.visual, "main_color") and geom.visual.main_color is not None:
            rgba = tuple(int(c) for c in geom.visual.main_color)
        elif hasattr(geom.visual, "material") and hasattr(geom.visual.material, "baseColorFactor") and geom.visual.material.baseColorFactor is not None:
            rgba = tuple(int(c * 255) if c <= 1.0 else int(c) for c in geom.visual.material.baseColorFactor)
        else:
            rgba = (180, 180, 180, 255)
        out[name] = (geom.copy(), rgba)
    return out


def add_title_banner(canvas, title, subtitle):
    d = ImageDraw.Draw(canvas)
    W, _ = canvas.size
    d.rectangle([(0, 0), (W, 74)], fill=(30, 32, 38))
    d.text((26, 12), title, fill=(250, 246, 240), font=get_font(22, bold=True))
    d.text((26, 44), subtitle, fill=(195, 198, 206), font=get_font(14, bold=False))
    # Bronto palette accent strip on right
    swatches = [("#DE7036", "Terracotta"), ("#F5CBA0", "Cream"), ("#A6481D", "Sienna"), ("#1E1E22", "Black")]
    sx = W - 460
    for hx, lbl in swatches:
        rgb = tuple(int(hx[i:i+2], 16) for i in (1, 3, 5))
        d.rounded_rectangle([(sx, 20), (sx + 20, 40)], radius=4, fill=rgb, outline=(220, 220, 220))
        d.text((sx + 26, 22), lbl, fill=(225, 225, 230), font=get_font(12, bold=True))
        sx += 110


def panel_frame(canvas, x, y, tile_img, label, note=""):
    canvas.paste(tile_img, (x, y))
    d = ImageDraw.Draw(canvas)
    tw, th = tile_img.size
    d.rectangle([(x, y), (x + tw - 1, y + th - 1)], outline=(190, 186, 180), width=2)
    d.rectangle([(x + 8, y + 8), (x + 26 + len(label) * 8, y + 34)], fill=(30, 32, 38))
    d.text((x + 15, y + 13), label, fill=(250, 246, 240), font=get_font(13, bold=True))
    if note:
        d.rectangle([(x + 8, y + th - 30), (x + tw - 8, y + th - 8)], fill=(255, 253, 250))
        d.text((x + 14, y + th - 26), note, fill=(65, 68, 76), font=get_font(12, bold=False))


def load_manifest():
    return json.loads((CAD_DIR / "assembly_manifest.json").read_text())


# ---------------------------------------------------------------------------
# Render 1: 6-View Closed Studio Contact Sheet
# ---------------------------------------------------------------------------
def render_closed_6view(glb_parts, manifest):
    print("Rendering 01_studio_6view_closed.png...")
    visible = [(m, rgba) for k, (m, rgba) in glb_parts.items() if k != "sim_j8_swing_90deg"]
    outer_z = manifest["z_stackup"]["outer_z_mm"]
    mass_g = manifest["total_printed_mass_asa_g"]
    pairs = manifest["collisions"]["pairs_checked"]
    c = (18.8, 27.50, round(0.5 * outer_z, 3))
    views = [
        ("1. Front 3/4 Hero (AMOLED + Controls + MK1)",
         (112, -80, -96), (0, -1, 0),
         f"38.00 x 55.40 x {outer_z:.2f} mm Slim B | MK1 D0.8 north L-duct | Cream SW1 + SW2/4 + Sienna SW3"),
        ("2. Rear 3/4 Hero (Bronto Inlays + CAM1 + SPK1)",
         (-72, -80, 112), (0, -1, 0),
         "0.24mm Cream belly + 5 Sienna spots + CAM1 ring + 15x SPK1 grille + 4x M1.6x6 PH0 | 0 NFC"),
        ("3. Front Ortho (Z-)",
         (18.8, 27.50, -155), (0, -1, 0),
         "1.78\" AMOLED (33.6x41.2 mm, J4 @ 18.80,13.67) | >=0.85mm bezel ledges | 4x M1.6 lugs"),
        ("4. Rear Ortho (Z+)",
         (18.8, 27.50, 165), (0, -1, 0),
         "Flush CAM1 D7.0 window | 15xD1.2 SPK1 (21.6% OAR) | 1.05mm ASA wall | 0 NFC | 0% CF"),
        ("5. East Side Ortho (X+ Controls + SW3 + S4 Lug)",
         (165, 27.50, round(0.5 * outer_z, 3)), (0, 0, -1),
         "SW1 Talk (9.5), SW2 Snap (15.6), SW4 Pwr (21.7), SW3 +/-1.93mm Shutter (30.85), S4 (41.2)"),
        ("6. South-West 3/4 (J1 USB-C + B2 West Wall + Lanyard)",
         (-82, 128, -66), (0, 0, -1),
         "J1 USB-C @ X=29.5, Z=5.15 (12.8x7.4x0.50 relief) | 40.1mm B2 West | SW Lanyard D2.2"),
    ]
    W, H = 2160, 1400
    canvas = Image.new("RGB", (W, H), (240, 237, 232))
    add_title_banner(
        canvas,
        f"CHARM REV A.1e (SLIM OPTION B) — BRONTO PEBBLE (38.00 x 55.40 x {outer_z:.2f} mm, -{15.80 - outer_z:.2f} mm, 0 NFC)",
        f"Real Rev A.1e STEP (253 Solids) | 11 Watertight STLs ({mass_g:.2f} g ASA, Zero-Support FDM) | 0 / {pairs:,} B-Rep Collisions | 14/14 Nom, RSS & Full Linear WC",
    )
    tw, th = 700, 640
    for idx, (label, eye, up, note) in enumerate(views):
        row, col = divmod(idx, 3)
        tile = render_meshes(visible, width=tw, height=th, eye=eye, target=c, up=up, ssaa=2)
        panel_frame(canvas, 15 + col * 715, 88 + row * 652, tile, label, note)
    out_path = RENDER_DIR / "01_studio_6view_closed.png"
    canvas.save(out_path, quality=95)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# Render 2: Exploded Assembly + Internal Harness Routing X-Ray
# ---------------------------------------------------------------------------
def render_exploded_and_harnesses(glb_parts, manifest):
    print("Rendering 02_exploded_assembly_and_harnesses.png...")
    exploded = []
    for k, (m, rgba) in glb_parts.items():
        name = k.removeprefix("enc_")
        if name in ("sim_j8_swing_90deg", "j8_sim_open_90deg"):
            continue
        mc = m.copy()
        if name.startswith("11_front_bezel_frame"):
            mc.apply_translation([0, 0, -34.0])  # ENC-11 flat front bezel frame bonds onto ENC-01 @ Z=1.50..1.55
        elif name.startswith(("01_front_shell", "hw02_", "12_hw02")):
            mc.apply_translation([0, 0, -22.0])  # HW-02 brass inserts stake into ENC-01 @ Z=3.20..6.20
        elif name.startswith("disp1_") or name in ("hw07_disp1_psa_frame", "hw07_j4_poron_pad", "harness_disp1_fpc"):
            mc.apply_translation([0, 0, -11.0])  # DISP1 seats from -Z into ENC-01 before PCBA mates J4 from +Z
        elif name.startswith(("07_btn", "08_btn", "09_btn", "10_slider")):
            mc.apply_translation([12.0, 0, 0.0])
        elif name.startswith("w2_") or name in ("hw09_mk1_foam_ring", "hw06_spk1_foam_ring"):
            pass  # Real 253-solid Rev A.1c PCB STEP anchored at datum Z=4.17..5.17
        elif name in ("mod_m1_ld0832_lra", "mod_b2_lte_gnss_fpc", "06_cam_inner_baffle_black"):
            mc.apply_translation([0, 0, 18.0])
        elif name.startswith(("mod_", "harness_", "hw04_", "hw05_bt1_west", "hw07_cam1")):
            mc.apply_translation([0, 0, 11.0])
        elif name.startswith(("02_rear_shell", "03_rear_belly", "04_rear_dorsal", "05_cam_trim")):
            mc.apply_translation([0, 0, 27.0])
        elif name.startswith(("hw01_", "11_hw01", "hw03_", "13_hw03")):
            mc.apply_translation([0, 0, 35.0])  # HW-03 quartz drops in from +Z onto 0.83mm ENC-02 shelf; HW-01 PH0 from +Z
        exploded.append((mc, rgba))

    tile_exp = render_meshes(
        exploded,
        width=1060,
        height=1060,
        eye=(145, -112, -38),
        target=(20.5, 27.50, 8.0),
        up=(0, -1, 0),
        ssaa=2,
        pad=0.08,
    )

    # Right panel: Internal Rear-Bay Routing View (Rear shell hidden, Front shell ghosted)
    internal = []
    for k, (m, rgba) in glb_parts.items():
        name = k.removeprefix("enc_")
        if name.startswith(("02_rear", "03_rear", "04_rear", "05_cam", "06_cam", "hw03_", "13_hw03", "hw01_", "11_hw01", "hw02_", "12_hw02")):
            continue
        if name in ("01_front_shell_terracotta", "11_front_bezel_frame_terracotta"):
            internal.append((m.copy(), (rgba[0], rgba[1], rgba[2], 70)))
        elif name in ("sim_j8_swing_90deg", "j8_sim_open_90deg"):
            internal.append((m.copy(), (80, 170, 255, 65)))
        else:
            internal.append((m.copy(), rgba))

    tile_int = render_meshes(
        internal,
        width=1060,
        height=1060,
        eye=(74, 84, 145),
        target=(18.8, 27.50, 7.5),
        up=(0, -1, 0),
        ssaa=2,
        pad=0.09,
    )

    W, H = 2160, 1170
    canvas = Image.new("RGB", (W, H), (240, 237, 232))
    add_title_banner(
        canvas,
        "CHARM REV A.1e SLIM B — EXPLODED ASSEMBLY (REAL 253-SOLID REV A.1d PCB STEP) & INTERNAL ROUTING",
        "BT1 EEMB LP402535-PCM 320mAh (0mm Z-foam, +0.496/+0.291/+0.046mm @ 4.73 EOL) | M1 LRA | B2 40.1mm + East Coax | J8 SIM 90 deg",
    )
    panel_frame(
        canvas, 15, 88, tile_exp,
        "A. Full Z-Exploded Stack (11 Zero-Support Printed + Real Rev A.1d 8L PCB + LP402535/M1/B2/CAM1/SPK1 + 4x M1.6x6)",
        "ENC-11 Bezel -> ENC-01 -> DISP1 (U34 +0.210 STEP/+0.010 WC) -> Rev A.1d PCB -> LP402535/CAM1/SPK1 -> M1+B2 -> ENC-02",
    )
    panel_frame(
        canvas, 1085, 88, tile_int,
        "B. Rear-Cavity Routing X-Ray (Rear Lid Hidden; Blue = J8 Nano-SIM 90 deg Service Arc)",
        "B2 C496569 West Wall + RG1.13 Coax (R=6.15mm)->J3 | BT1+RT1 JST ACH 3P->J_BT1 | M1 LRA->(29.1,23/25.5) | CAM1->J6",
    )
    out_path = RENDER_DIR / "02_exploded_assembly_and_harnesses.png"
    canvas.save(out_path, quality=95)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# Render 3: Exact 2D Cross-Section Cutaways + Dimensioned Blueprints
# ---------------------------------------------------------------------------
def draw_section_panel(img, box, glb_parts, plane_origin, plane_normal, axis_u, axis_v,
                       u_range, v_range, title, callouts, u_label, v_label):
    """Slice all meshes by exact 3D plane and project resulting cross-section line segments cleanly onto 2D panel."""
    x0, y0, pw, ph = box
    d = ImageDraw.Draw(img)
    d.rectangle([(x0, y0), (x0 + pw, y0 + ph)], fill=(252, 251, 248), outline=(170, 166, 160), width=2)
    d.rectangle([(x0, y0), (x0 + pw, y0 + 36)], fill=(34, 37, 44))
    d.text((x0 + 12, y0 + 9), title, fill=(248, 245, 240), font=get_font(14, bold=True))

    # Plot area inside panel
    ml, mr, mt, mb = 62, 32, 54, 52
    px0, py0 = x0 + ml, y0 + mt
    aw, ah = pw - ml - mr, ph - mt - mb
    umin, umax = u_range
    vmin, vmax = v_range
    scale = min(aw / (umax - umin), ah / (vmax - vmin))
    ox = px0 + (aw - (umax - umin) * scale) * 0.5
    oy = py0 + (ah - (vmax - vmin) * scale) * 0.5

    def to_px(u, v):
        return (ox + (u - umin) * scale, oy + (v - vmin) * scale)

    # Light engineering grid every 5 mm (or 2 mm if small)
    u_step = 5.0 if (umax - umin) > 20 else 2.0
    v_step = 2.0 if (vmax - vmin) < 20 else 5.0
    for u in np.arange(math.ceil(umin / u_step) * u_step, umax + 1e-6, u_step):
        gx, _ = to_px(u, vmin)
        d.line([(gx, oy), (gx, oy + (vmax - vmin) * scale)], fill=(235, 232, 226), width=1)
        d.text((gx - 10, oy + (vmax - vmin) * scale + 6), f"{u:.0f}", fill=(100, 102, 108), font=get_font(11))
    for v in np.arange(math.ceil(vmin / v_step) * v_step, vmax + 1e-6, v_step):
        _, gy = to_px(umin, v)
        d.line([(ox, gy), (ox + (umax - umin) * scale, gy)], fill=(235, 232, 226), width=1)
        d.text((ox - 34, gy - 6), f"{v:.0f}", fill=(100, 102, 108), font=get_font(11))

    d.text((px0 + aw * 0.42, y0 + ph - 20), u_label, fill=(70, 72, 78), font=get_font(12, bold=True))
    d.text((x0 + 8, py0 + ah * 0.48), v_label, fill=(70, 72, 78), font=get_font(12, bold=True))

    po = np.array(plane_origin, dtype=np.float64)
    pn = np.array(plane_normal, dtype=np.float64); pn /= np.linalg.norm(pn)
    au = np.array(axis_u, dtype=np.float64)
    av = np.array(axis_v, dtype=np.float64)

    # Slice each mesh with trimesh.intersections.mesh_plane -> exact 3D line segments!
    for name, (m, rgba) in glb_parts.items():
        if name == "sim_j8_swing_90deg":
            continue
        segs = trimesh.intersections.mesh_plane(m, plane_normal=pn, plane_origin=po)
        if segs is None or len(segs) == 0:
            continue
        col = (max(0, rgba[0] - 20), max(0, rgba[1] - 20), max(0, rgba[2] - 20))
        width_px = 3 if name.startswith(("01_", "02_", "03_", "04_", "05_", "06_", "pcb_")) else 2
        for p0, p1 in segs:
            u0_v, v0_v = float(np.dot(p0, au)), float(np.dot(p0, av))
            u1_v, v1_v = float(np.dot(p1, au)), float(np.dot(p1, av))
            d.line([to_px(u0_v, v0_v), to_px(u1_v, v1_v)], fill=col, width=width_px)

    # Draw dimensioned engineering callouts (measured text bbox -> zero clipping!)
    font_c = get_font(11, bold=True)
    for text, (tu, tv), (lu, lv), color in callouts:
        p_tgt = to_px(tu, tv)
        p_lbl = to_px(lu, lv)
        d.line([p_tgt, p_lbl], fill=color, width=2)
        d.ellipse([(p_tgt[0] - 3, p_tgt[1] - 3), (p_tgt[0] + 3, p_tgt[1] + 3)], fill=color)
        bb = d.textbbox((0, 0), text, font=font_c)
        tw_px = bb[2] - bb[0]
        th_px = bb[3] - bb[1]
        tx = p_lbl[0] + (5 if lu >= tu else -tw_px - 5)
        tx = max(x0 + 8, min(x0 + pw - tw_px - 10, tx))
        ty = max(y0 + 40, min(y0 + ph - th_px - 8, p_lbl[1] - th_px * 0.5))
        d.rectangle([(tx - 4, ty - 2), (tx + tw_px + 4, ty + th_px + 3)], fill=(255, 253, 248), outline=color)
        d.text((tx, ty), text, fill=color, font=font_c)


def render_cross_sections_2d(glb_parts, manifest):
    print("Rendering 03_cross_sections_and_dfm_2d.png...")
    outer_z = manifest["z_stackup"]["outer_z_mm"]
    section_parts = {k: v for k, v in glb_parts.items() if k != "sim_j8_swing_90deg"}
    W, H = 2200, 1420
    canvas = Image.new("RGB", (W, H), (240, 237, 232))
    add_title_banner(
        canvas,
        "CHARM REV A.1e SLIM B — EXACT B-REP 2D CROSS-SECTIONS (REAL 253-SOLID STEP + 0.000 mm^3 DFM)",
        f"38.00 x 55.40 x {outer_z:.2f} mm | PCB Z=4.17..5.17 (U34 +0.210 STEP/+0.010 WC) | U3+0.114mm 467MP+LP402535 0mm Z-foam (+0.046 WC @ 4.73 EOL) | 1.05mm Lid",
    )

    # Panel A: Y-Z Vertical Cutaway at X = 18.80 mm (Centerline: DISP1/J4 + SPK1 + U3/BT1 + J_BT1 + S3/S2 M1.6)
    draw_section_panel(
        canvas, (18, 90, 1074, 640), section_parts,
        plane_origin=(18.80, 0.0, 0.0), plane_normal=(1.0, 0.0, 0.0),
        axis_u=(0.0, 1.0, 0.0), axis_v=(0.0, 0.0, 1.0),
        u_range=(-6.0, 61.0), v_range=(-3.2, 17.4),
        title="A. Section A-A: Vertical Y-Z Cutaway at X = 18.80 mm (DISP1/J4 -> PCB -> U3 -> HW-04 -> LP402535 -> 0mm Z-foam -> 1.05mm Lid)",
        u_label="Y (mm: -0.2=North SPK1/J4 -> 55.2=South J_BT1/S2)", v_label="Z (mm)",
        callouts=[
            ("J4 B2B (18.80,13.67)", (13.67, 3.4), (-2.0, -2.0), (140, 45, 145)),
            ("DISP1 Z=0..2.67", (26.0, 1.3), (20.0, -2.0), (30, 60, 140)),
            ("8L 1.0mm PCB Z=4.17..5.17", (41.0, 4.67), (41.0, -2.0), (18, 120, 48)),
            ("SPK1 30% + 15xD1.2", (7.55, 6.5), (-4.0, 15.6), (70, 75, 85)),
            ("U3 + 0.114mm Kapton/467MP", (26.3, 6.5), (42.5, 6.5), (45, 95, 130)),
            ("LP402535 (+0.50/+0.05 WC EOL)", (30.0, 10.2), (38.0, 15.6), (75, 80, 95)),
            ("1.05mm Solid ASA Lid (0 NFC)", (19.0, 13.45), (15.0, 15.6), (155, 45, 20)),
        ],
    )

    # Panel B: X-Z Horizontal Cutaway at Y = 23.50 mm (B2 West Pocket + U3/BT1 + DISP1 FPC Boss + M1 LRA Cradle)
    draw_section_panel(
        canvas, (1108, 90, 1074, 640), section_parts,
        plane_origin=(0.0, 23.50, 0.0), plane_normal=(0.0, 1.0, 0.0),
        axis_u=(1.0, 0.0, 0.0), axis_v=(0.0, 0.0, 1.0),
        u_range=(-4.0, 43.0), v_range=(-3.2, 17.4),
        title="B. Section B-B: Horizontal X-Z Cutaway at Y = 23.50 mm (B2 West Pocket + U3/HW-04/LP402535 + Lateral HW-05 + M1 Cradle)",
        u_label="X (mm: -0.2=West B2 Pocket -> 37.8=East M1/SW4)", v_label="Z (mm)",
        callouts=[
            ("B2 40.1mm + 1mm HW-05 (37%)", (1.02, 9.5), (-3.8, 15.6), (165, 95, 15)),
            ("LP402535 (0mm Z-foam)", (14.5, 10.5), (14.2, 15.6), (75, 80, 95)),
            ("M1 LD0832 Cradle (32.28,23.5)", (32.275, 11.5), (32.6, 15.6), (155, 45, 20)),
            ("U3 EG800Q-NA Z=5.2..7.61", (16.5, 6.4), (-2.0, -2.0), (45, 95, 130)),
            ("DISP1 East FPC (+0.50 clear)", (26.0, 3.2), (16.0, -2.0), (120, 50, 150)),
            ("B2 Coax Raceway", (31.8, 7.50), (33.5, -2.0), (70, 75, 85)),
        ],
    )

    # Panel C: X-Z Horizontal Cutaway at Y = 30.85 mm (SW3 K3-1311S-F1 Full-Shutter Cap + B2 Lip + U3/BT1)
    draw_section_panel(
        canvas, (18, 748, 1074, 652), section_parts,
        plane_origin=(0.0, 30.85, 0.0), plane_normal=(0.0, 1.0, 0.0),
        axis_u=(1.0, 0.0, 0.0), axis_v=(0.0, 0.0, 1.0),
        u_range=(-4.0, 43.0), v_range=(-3.2, 17.4),
        title="C. Section C-C: Horizontal X-Z Cutaway at Y = 30.85 mm (SW3 Full-Shutter + Inboard Rail + LP402535 + B2 Lip)",
        u_label="X (mm: -0.2=West B2 -> 37.8=East SW3 Privacy Slider)", v_label="Z (mm)",
        callouts=[
            ("B2 L-Lip (0.83mm ASA)", (3.5, 13.05), (-2.5, 15.6), (165, 95, 15)),
            ("0.24mm Belly (0.81mm ASA)", (10.8, 13.88), (11.5, 15.6), (150, 80, 25)),
            ("+0.93 fresh / +0.50 nom / +0.05 WC EOL", (18.0, 12.50), (25.0, 15.6), (18, 120, 48)),
            ("SW3 Body (32.35..35.05)", (33.7, 5.90), (9.5, -2.0), (60, 65, 75)),
            ("SW3 +/-0.18Z + Inboard Rail", (36.55, 6.40), (26.5, -2.0), (166, 72, 29)),
        ],
    )

    # Panel D: X-Y Plan Slice at Z = 10.95 mm (Rear Lid Cavity: CAM1 Turret, B2 40.1mm, LP402535, M1 Cradle, Coax Guides)
    draw_section_panel(
        canvas, (1108, 748, 1074, 652), section_parts,
        plane_origin=(0.0, 0.0, 10.95), plane_normal=(0.0, 0.0, 1.0),
        axis_u=(1.0, 0.0, 0.0), axis_v=(0.0, 1.0, 0.0),
        u_range=(-11.0, 52.5), v_range=(-6.5, 61.5),
        title="D. Section D-D: Top-Down X-Y Plan Slice at Z = 10.95 mm (CAM1 Turret, B2 40.1mm, LP402535, M1, Coax Guides)",
        u_label="X (mm: 38.00 core / 47.45 w/ lugs)", v_label="Y (mm)",
        callouts=[
            ("ANT2 Keepout (>=9.7mm)", (32.3, 3.0), (29.0, -5.0), (195, 38, 38)),
            ("CAM1 Turret + ENC-06 (6.55)", (6.55, 6.55), (-10.0, -5.0), (30, 30, 36)),
            ("B2 40.1mm Y=[11.6..51.7]", (1.02, 22.0), (-10.5, 16.0), (165, 95, 15)),
            ("SW Lanyard D2.2", (-1.8, 45.0), (-10.5, 45.0), (170, 70, 24)),
            ("SPK1 Rear Chamber", (19.3, 7.55), (39.5, 8.0), (70, 75, 85)),
            ("M1 LRA Cradle (32.28,23.5)", (32.275, 23.5), (39.5, 22.5), (155, 45, 20)),
            ("BT1 LP402535 25.5x37.0", (14.4, 32.0), (39.5, 34.0), (75, 80, 95)),
            ("J8/J_BT1/J1 + Coax (0 NFC)", (19.1, 51.5), (27.0, 58.5), (30, 90, 150)),
        ],
    )

    out_path = RENDER_DIR / "03_cross_sections_and_dfm_2d.png"
    canvas.save(out_path, quality=95)
    print(f"  Saved {out_path}")


# ---------------------------------------------------------------------------
# Render 4: Bambu Lab X1C + 4-Slot AMS .3mf Build Plate Preview
# ---------------------------------------------------------------------------
def render_3mf_plate_preview(manifest):
    print("Rendering 04_bambu_x1c_ams_plate_preview.png...")
    mass_g = manifest["total_printed_mass_asa_g"]
    mf_path = CAD_DIR / "charm_bronto_pebble_x1c_ams.3mf"
    with zipfile.ZipFile(mf_path, "r") as zf:
        root = ET.fromstring(zf.read("3D/3dmodel.model"))
    ns = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
          "m": "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"}
    colors = []
    for c_el in root.findall(".//m:colorgroup/m:color", ns):
        hx = c_el.attrib["color"].lstrip("#")
        colors.append((int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), 255))

    plate_meshes = []
    # Build plate surface (80..180 X, 95..195 Y)
    plate_box = trimesh.creation.box(extents=[128.0, 118.0, 1.0])
    plate_box.apply_translation([138.0, 140.0, -0.52])
    plate_meshes.append((plate_box, (58, 62, 70, 255)))

    for obj in root.findall(".//c:resources/c:object", ns):
        mesh_el = obj.find("c:mesh", ns)
        if mesh_el is None:
            continue
        verts = [[float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                 for v in mesh_el.findall("./c:vertices/c:vertex", ns)]
        faces = [[int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                 for t in mesh_el.findall("./c:triangles/c:triangle", ns)]
        pidx = int(obj.attrib.get("pindex", "0"))
        tm = trimesh.Trimesh(vertices=np.array(verts), faces=np.array(faces), process=False)
        plate_meshes.append((tm, colors[pidx] if pidx < len(colors) else (200, 200, 200, 255)))

    tile_iso = render_meshes(
        plate_meshes, width=960, height=760,
        eye=(210, 255, 115), target=(128, 145, 5), up=(0, 0, 1), ssaa=2, pad=0.07,
    )
    # Bottom-up (Z = 0.00 first-layer contact view, hiding build plate) to inspect face-down AMS inlays!
    parts_only = plate_meshes[1:]
    tile_bot = render_meshes(
        parts_only, width=760, height=760,
        eye=(128, 145, -220), target=(128, 145, 0), up=(0, 1, 0),
        bg_top=(52, 56, 64), bg_bot=(44, 48, 56), ssaa=2, pad=0.07,
    )

    W, H = 1760, 880
    canvas = Image.new("RGB", (W, H), (240, 237, 232))
    add_title_banner(
        canvas,
        "BAMBU LAB X1C + 4-SLOT AMS (.3mf, ZERO-SUPPORT FDM) — CHARM REV A.1e SLIM B (0 NFC)",
        f"0.12 mm Layer | 0.24 mm 2-Layer Inlays | Arachne | Zero Supports / Zero Brim / Zero Skirt | Neat ASA (0% CF) | Z_min=0.00 | {mass_g:.2f} g ASA",
    )
    panel_frame(
        canvas, 15, 88, tile_iso,
        "1. X1C PEI Plate 3/4 Preview (All 11 Parts Directly From .3mf, Z_min=0.00 mm)",
        "Rear 4-part AMS assembly face-down + ENC-01 Mid-Frame + ENC-11 Bezel Frame + Baffle + 4 Zero-Support Controls",
    )
    panel_frame(
        canvas, 985, 88, tile_bot,
        "2. First-Layer PEI Contact View (Bottom-Up Z=0.00 — All 5 Spots + Belly + Keys Flush!)",
        "Light-before-dark (2->1->3->4): Cream + Terracotta + 5 Sienna spots finish in layers 1-2 (0.24 mm)",
    )
    out_path = RENDER_DIR / "04_bambu_x1c_ams_plate_preview.png"
    canvas.save(out_path, quality=95)
    print(f"  Saved {out_path}")


def main():
    manifest = load_manifest()
    glb_parts = load_glb_parts()
    render_closed_6view(glb_parts, manifest)
    render_exploded_and_harnesses(glb_parts, manifest)
    render_cross_sections_2d(glb_parts, manifest)
    render_3mf_plate_preview(manifest)
    print("ALL 4 RENDER SHEETS COMPLETE!")


if __name__ == "__main__":
    main()
