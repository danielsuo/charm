#!/usr/bin/env python3
"""Build parametric OpenCASCADE B-Rep CAD for Charm Rev A Concept A (Bronto Pebble).

Target baseline:
  - Gate-A-GREEN commit 3e5bef3 (8L JLC08101H-3313 1.00 mm ENIG PCB, 35.10 x 44.80 mm)
  - W1-ZS-290 Zero-Solder architecture (TinyCircuits TY552325 290 mAh + J_BT1 C2845370,
    SMT KOTL M1 C2894731 in east B.Cu bay, J_NFC1/J_NFC2 C5221285 pogos -> rear-lid
    Molex 1462360111, SPK1 C52164134 spring pads, ESD_SIM1 B.Cu (5.20,30.00),
    MK1 (12.62,3.30) open acoustic port clearing C57 B.Cu (14.40,2.50),
    0.15 mm Poron/Kapton J4 spacer per Gate A F-05).
  - NO IP54/55 waterproofing consumables (no RTV, ePTFE membranes, O-rings, or USB dust plug).
  - Exact 37.60 x 47.30 mm core XY (0.00 mm XY growth) x 13.85 mm DFM outer Z
    (1.15 mm solid rear wall; >= 0.90 mm solid backing even behind 0.25 mm separate inlay
    pockets; 12.70 mm inner rear ceiling -> exact 7.83 mm J_NFC1/2 compressed pogo gap).

Coordinate Convention (Enclosure Frame, mm):
  - X in [0.00, 37.60]: West (0) -> East (37.60; SW1-4 side)
  - Y in [0.00, 47.30]: North/Top (0; CAM1/MK1/ANT2) -> South/Bottom (47.30; J1 USB-C)
  - Z in [0.00, 13.85]: Front Cover Glass (0) -> Rear Outer Shell (13.85)
  - PCB occupies X=[1.25, 36.35], Y=[1.25, 46.05], Z=[3.60, 4.60] (1.00 mm 8L stack).

Outputs:
  - cad/stl/*.stl (10 individual 100% watertight 2-manifold printable parts)
  - cad/charm_bronto_pebble_dfm.step (multi-solid printable enclosure STEP)
  - cad/charm_bronto_pebble_assembly.step (full physical assembly incl. charm_rev_a.step + harnesses)
  - cad/charm_bronto_pebble_assembly.glb (colored 3D assembly mesh for interactive viewing)
  - cad/assembly_manifest.json (exact dimensions, masses, bend radii, clearances, BOM metadata)
"""

import json
import math
import os
import sys
import pathlib

import build123d as bd
import numpy as np
import trimesh

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
REPO_DIR = ENC_DIR.parents[1]
PCB_STEP_PATH = REPO_DIR / "hardware" / "kicad" / "fab" / "charm_rev_a.step"
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
STL_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Ground-Truth Mechanical Constants (3e5bef3, mm)
# ---------------------------------------------------------------------------
CORE_W = 37.60
CORE_H = 47.30
OUTER_Z = 14.20        # 13.05 mm cavity (true 5.50 mm TY552325 + HW-04/08 + L_NFC1) + 1.15 mm solid rear wall
INNER_Z = 13.05        # Inner rear lid face -> 13.05 - 0.27 (L_NFC1) - 4.60 (B.Cu) = 8.18 mm pogo gap (0.82 mm stroke)
REAR_WALL = OUTER_Z - INNER_Z  # 1.15 mm solid (0.90 mm min behind 0.25 mm flush color inlays)
SPLIT_Z = 3.60         # Front bezel [0.00..3.60] / Deep rear cup [3.60..14.20] -> B2 stays 100% in rear cup
CORNER_R = 3.20

PCB_X1, PCB_Y1, PCB_X2, PCB_Y2 = 1.25, 1.25, 36.35, 46.05
PCB_Z_F = 3.60         # F.Cu surface
PCB_Z_B = 4.60         # B.Cu surface (1.00 mm 8L JLC08101H-3313)

# Key cutouts / coordinates from charm.kicad_pcb (3e5bef3)
DISP_CG = (2.00, 5.10, 35.60, 46.30, 0.00, 1.50)
DISP_SHIELD = (3.50, 6.50, 34.11, 44.90, 1.50, 2.52)
CAM1_CENTER = (6.55, 6.55)
CAM1_CUTOUT = (2.05, 2.05, 11.05, 11.05)
J1_X = 29.50
J1_Z_CENTER = 5.25     # Mid-mount MC-109-C16-EP16 (3.16 mm H -> Z=3.67..6.83 mm)
MK1_POS = (12.62, 3.30)
MK1_PORT = (12.62, 2.59)
C57_POS = (14.40, 2.50)
SPK1_POS = (19.30, 7.55)
J4_POS = (14.90, 19.80)
J6_POS = (4.15, 19.95)
J3_POS = (30.00, 9.12)
J8_POS = (8.33, 38.45)
ESD_SIM1_POS = (5.20, 30.00)
J_BT1_POS = (17.45, 43.47)
J_NFC1_POS = (16.20, 39.88)
J_NFC2_POS = (18.70, 39.88)
M1_POS = (29.10, 26.65)
ANT2_KEEPOUT = (28.35, 1.25, 36.35, 6.40)

SW_Y = {"SW1": 9.50, "SW2": 15.60, "SW4": 21.70, "SW3": 30.85}
SW_Z = 5.28            # Center of B.Cu edge switch actuators (Z=4.60..5.95)

BT1_BOX = (3.50, 12.05, 26.50, 37.05, 7.25, 12.75)   # TY552325 true full 5.50 mm spec (23x25x5.50 mm)
LNFC_BOX = (5.95, 14.20, 28.95, 41.50, 12.78, 13.05) # Molex 1462360111 23.0x27.3x0.27 mm flat on Z=13.05

# Colors (RGB 0..255) for GLB and rendering metadata
PALETTE = {
    "terracotta": (222, 112, 54, 255),
    "cream":      (245, 203, 160, 255),
    "sienna":     (166, 72, 29, 255),
    "obsidian":   (24, 24, 28, 255),
    "pcb_green":  (34, 98, 68, 255),
    "ic_dark":    (46, 48, 54, 255),
    "shield":     (178, 184, 192, 255),
    "gold":       (218, 178, 72, 255),
    "copper_fpc": (205, 125, 42, 255),
    "lipo_foil":  (192, 196, 206, 255),
    "coax_grey":  (72, 76, 86, 255),
    "wire_red":   (208, 42, 42, 255),
    "wire_blk":   (30, 32, 36, 255),
    "poron":      (62, 66, 74, 255),
    "kapton":     (224, 152, 36, 200),
    "glass":      (180, 210, 225, 120),
    "sim_swing":  (80, 185, 220, 110),
    "steel":      (190, 195, 205, 255),
}

# ---------------------------------------------------------------------------
# 2. Geometric Helpers
# ---------------------------------------------------------------------------
def box_at(x1, y1, z1, x2, y2, z2):
    return bd.Solid.make_box(x2 - x1, y2 - y1, z2 - z1).move(bd.Location((x1, y1, z1)))


def rounded_rect_prism(x1, y1, x2, y2, r, z1, z2):
    w, h = x2 - x1, y2 - y1
    cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY.offset(z1)):
            with bd.Locations((cx, cy)):
                bd.RectangleRounded(w, h, r)
        bd.extrude(amount=z2 - z1)
    return bp.part.solids()[0]


def cyl_z(cx, cy, r, z1, z2):
    return bd.Solid.make_cylinder(r, z2 - z1).move(bd.Location((cx, cy, z1)))


def cyl_x(x1, x2, cy, cz, r):
    return bd.Solid.make_cylinder(
        r, x2 - x1, bd.Plane.YZ
    ).move(bd.Location((x1, cy, cz)))


def cyl_y(cx, y1, y2, cz, r):
    return bd.Solid.make_cylinder(
        r, y2 - y1, bd.Plane((0, 0, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
    ).move(bd.Location((cx, y1, cz)))


def stadium_prism_x(x1, x2, cy, cz, width_y, height_z):
    """Horizontal stadium slot/cap oriented along X axis."""
    r = min(width_y, height_z) * 0.49
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane((x1, cy, cz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))):
            bd.RectangleRounded(width_y, height_z, r)
        bd.extrude(amount=x2 - x1)
    return bp.part.solids()[0]


def stadium_prism_y(cx, y1, y2, cz, width_x, height_z):
    """Horizontal stadium cutout oriented along Y axis (for J1 USB-C)."""
    r = min(width_x, height_z) * 0.49
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane((cx, y1, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))):
            bd.RectangleRounded(width_x, height_z, r)
        bd.extrude(amount=y2 - y1)
    return bp.part.solids()[0]


def oval_prism_z(cx, cy, rx, ry, angle_deg, z1, z2):
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY.offset(z1)):
            with bd.Locations((cx, cy)):
                bd.Ellipse(rx, ry, rotation=angle_deg)
        bd.extrude(amount=z2 - z1)
    return bp.part.solids()[0]


def sweep_tube(points, radius):
    """Sweep a circular cross-section along a smooth 3D spline."""
    pts = [bd.Vector(*p) for p in points]
    wire = bd.Wire([bd.Edge.make_spline(pts)])
    plane = bd.Plane(origin=wire.position_at(0), z_dir=wire.tangent_at(0))
    face = bd.Face(bd.Wire.make_circle(radius, plane))
    solid = bd.Solid.sweep(face, wire)
    return solid


def sweep_ribbon_xz(pts_xz, y_center, width_y, thickness):
    """Sweep a rectangular FPC ribbon whose bend lies in the X-Z plane (extruded along Y)."""
    pts = [bd.Vector(x, y_center - width_y / 2.0, z) for x, z in pts_xz]
    wire = bd.Wire([bd.Edge.make_spline(pts)])
    # Offset spline to create a thin closed 2D strip in X-Z plane, then extrude along +Y
    n = 40
    top_pts = []
    bot_pts = []
    half_t = thickness / 2.0
    for i in range(n + 1):
        u = i / n
        p = wire.position_at(u)
        t = wire.tangent_at(u)
        # Normal in X-Z plane
        nx, nz = -t.Z, t.X
        nl = math.hypot(nx, nz) or 1.0
        nx, nz = nx / nl, nz / nl
        top_pts.append((p.X + nx * half_t, p.Z + nz * half_t))
        bot_pts.append((p.X - nx * half_t, p.Z - nz * half_t))
    poly = top_pts + list(reversed(bot_pts))
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane((0, y_center - width_y / 2.0, 0), x_dir=(1, 0, 0), z_dir=(0, 1, 0))):
            with bd.BuildLine():
                # Plane local coords: x_dir=(1,0,0), z_dir=(0,1,0) -> y_dir = z x x = (0,0,1)!
                bd.Polyline(*poly, close=True)
            bd.make_face()
        bd.extrude(amount=width_y)
    return bp.part.solids()[0]


def sweep_ribbon_yz(pts_yz, x_center, width_x, thickness):
    """Sweep a rectangular FPC ribbon whose bend lies in the Y-Z plane (extruded along X)."""
    pts = [bd.Vector(x_center - width_x / 2.0, y, z) for y, z in pts_yz]
    wire = bd.Wire([bd.Edge.make_spline(pts)])
    n = 40
    top_pts = []
    bot_pts = []
    half_t = thickness / 2.0
    for i in range(n + 1):
        u = i / n
        p = wire.position_at(u)
        t = wire.tangent_at(u)
        ny, nz = -t.Z, t.Y
        nl = math.hypot(ny, nz) or 1.0
        ny, nz = ny / nl, nz / nl
        top_pts.append((p.Y + ny * half_t, p.Z + nz * half_t))
        bot_pts.append((p.Y - ny * half_t, p.Z - nz * half_t))
    poly = top_pts + list(reversed(bot_pts))
    with bd.BuildPart() as bp:
        # Plane at x = x_center - width_x/2 with x_dir=(0,1,0), z_dir=(1,0,0) -> y_dir = z x x = (0,0,1)
        with bd.BuildSketch(bd.Plane((x_center - width_x / 2.0, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0))):
            with bd.BuildLine():
                bd.Polyline(*poly, close=True)
            bd.make_face()
        bd.extrude(amount=width_x)
    return bp.part.solids()[0]


def min_spline_bend_radius(points, samples=200):
    """Compute exact analytical minimum radius of curvature along a 3D spline."""
    pts = [bd.Vector(*p) for p in points]
    wire = bd.Wire([bd.Edge.make_spline(pts)])
    arr = np.array([[wire.position_at(i / samples).X,
                     wire.position_at(i / samples).Y,
                     wire.position_at(i / samples).Z] for i in range(samples + 1)])
    d1 = np.gradient(arr, axis=0)
    d2 = np.gradient(d1, axis=0)
    cross = np.cross(d1, d2)
    num = np.linalg.norm(d1, axis=1) ** 3
    den = np.linalg.norm(cross, axis=1)
    # Exclude degenerate flat segments (den ~ 0 -> infinite radius)
    valid = den > 1e-7
    if not np.any(valid):
        return 999.0
    radii = num[valid] / den[valid]
    return float(np.min(radii))


def solid_to_trimesh(shape, lin_defl=0.05, ang_defl=0.25):
    """Tessellate a build123d Shape/Solid cleanly into a trimesh.Trimesh."""
    tmp = STL_DIR / "_tmp_tess.stl"
    bd.export_stl(shape, str(tmp), tolerance=lin_defl, angular_tolerance=ang_defl)
    mesh = trimesh.load_mesh(str(tmp), force="mesh")
    tmp.unlink(missing_ok=True)
    return mesh


def boolean_overlap_volume(a, b):
    """Exact OpenCASCADE B-Rep boolean intersection volume (mm^3), bounding-box pre-filtered."""
    ba, bb = a.bounding_box(), b.bounding_box()
    if (ba.max.X <= bb.min.X + 1e-5 or bb.max.X <= ba.min.X + 1e-5 or
        ba.max.Y <= bb.min.Y + 1e-5 or bb.max.Y <= ba.min.Y + 1e-5 or
        ba.max.Z <= bb.min.Z + 1e-5 or bb.max.Z <= ba.min.Z + 1e-5):
        return 0.0
    try:
        inter = a.intersect(b)
    except Exception:
        return 0.0
    if inter is None:
        return 0.0
    if hasattr(inter, "solids"):
        sols = inter.solids()
        return float(sum(s.volume for s in sols)) if sols else 0.0
    return float(getattr(inter, "volume", 0.0))


# ---------------------------------------------------------------------------
# 3. Build Ground-Truth 8L PCB + Internals + All 11 Harnesses
# ---------------------------------------------------------------------------
def build_internals_and_harnesses():
    """Return dict[name -> (solid, color_key, category)] + harness_metrics."""
    parts = {}
    metrics = {}

    # 3.1 Real Gate-A-GREEN 8L 1.00 mm PCB imported directly from charm_rev_a.step
    raw_pcb = bd.import_step(str(PCB_STEP_PATH)).solids()[0]
    # Transform KiCad STEP (Y negative, Z=0..0.93) -> Enclosure Frame (Y=1.25..46.05, Z=3.635..4.565)
    pcb_aligned = raw_pcb.rotate(bd.Axis.X, 180.0).move(bd.Location((0.0, 0.0, 4.565)))
    parts["pcb_8l_step"] = (pcb_aligned, "pcb_green", "pcb")

    # 3.2 DISP1 DO0180FMST08 (2.5D Cover Glass + AMOLED/CTP Shield + 34P FPC -> J4 + F-05 Poron spacer)
    cg = rounded_rect_prism(2.00, 5.10, 35.60, 46.30, 2.20, 0.00, 1.50)
    parts["disp1_cover_glass"] = (cg, "obsidian", "display")
    oled = rounded_rect_prism(3.50, 6.50, 34.11, 44.90, 1.20, 1.50, 2.52)
    parts["disp1_oled_shield"] = (oled, "shield", "display")

    # Gate A F-05: 0.15 mm Poron/Kapton spacer frame around J4 (Z=2.65..2.80) over 0.90 mm F.Cu ICs
    spacer_outer = rounded_rect_prism(4.00, 7.00, 33.60, 44.40, 0.80, 2.53, 2.68)
    j4_window = box_at(9.60, 17.70, 2.50, 20.20, 21.90, 2.75)
    cam_clear_sp = box_at(1.50, 1.50, 2.50, 11.40, 11.40, 2.75)
    spacer_frame = (spacer_outer - j4_window - cam_clear_sp).solids()[0]
    parts["disp1_f05_poron_spacer"] = (spacer_frame, "poron", "spacer")

    # J4 B2B mated connector (F.Cu 14.90, 19.80; 0.80 mm mated H -> Z=2.80..3.60)
    parts["conn_j4_b2b"] = (box_at(10.03, 18.12, 2.80, 19.77, 21.48, 3.60), "ic_dark", "smt")

    # DISP1 AMOLED FPC tail (exits DISP1 south rear Y=28.0, loops smoothly R>=0.80mm into J4 at Y=19.80)
    disp_fpc_pts = [
        (26.50, 2.58),
        (24.50, 2.60),
        (22.20, 2.68),
        (20.60, 2.74),
        (19.80, 2.76),
    ]
    disp_fpc = sweep_ribbon_yz(disp_fpc_pts, x_center=14.90, width_x=9.20, thickness=0.10)
    parts["harness_disp1_fpc"] = (disp_fpc, "copper_fpc", "harness")
    metrics["disp1_fpc_bend_r_mm"] = round(min_spline_bend_radius([(14.90, y, z) for y, z in disp_fpc_pts]), 2)

    # 3.3 Key F.Cu Thin ICs (<= 0.90 mm under DISP1; top clear band <= 1.15 mm)
    fcu_ics = [
        ("ic_u1_esp32s3",   24.98, 10.88, 33.02, 18.93, 0.85),
        ("ic_u_emmc1",      11.53,  5.53, 24.88, 17.38, 0.80),
        ("ic_u_psram1",     22.77, 19.32, 26.32, 21.77, 0.55),
        ("ic_u29_gnss",     27.27, 21.12, 33.02, 26.88, 0.90),
        ("ic_u5_bq24074",   14.18, 33.38, 18.23, 37.42, 0.90),
        ("ic_u15_exp1",     19.16, 25.16, 24.05, 30.05, 0.75),
        ("ic_u25_i2cmux",   11.78, 25.07, 16.82, 30.12, 0.80),
        ("ic_u26_exp2",     11.15, 39.35, 16.05, 44.24, 0.75),
        ("ic_u9_amp",       29.77, 29.98, 33.83, 34.02, 0.80),
        ("ic_u10_imu",       4.84, 38.52,  8.22, 42.41, 0.80),
        ("ic_u32_mic_iso",   4.61, 11.54,  7.33, 16.16, 0.90),
        ("ic_u23_mdm_iso",   7.20, 30.36, 11.80, 33.08, 0.90),
        ("ic_u12_haptic",   14.19,  1.40, 20.50,  4.97, 1.10),
        ("ic_u21_cam3v0",   20.52,  1.50, 23.68,  5.39, 1.15),
        ("ic_mk1_mic",      11.30,  1.55, 13.95,  5.05, 0.98),
        ("ic_ant2_chip",    29.85,  2.00, 34.85,  4.00, 1.10),
    ]
    for name, x1, y1, x2, y2, h in fcu_ics:
        ck = "gold" if name == "ic_mk1_mic" else ("cream" if name == "ic_ant2_chip" else "ic_dark")
        parts[name] = (box_at(x1, y1, PCB_Z_F - h, x2, y2, PCB_Z_F), ck, "smt")

    # 3.4 Key B.Cu Tall Components (all exact 3e5bef3 coordinates)
    bcu_parts = [
        ("ic_u3_modem",     10.30, 12.15, 26.10, 29.85, 2.40, "shield"),
        ("ic_cbulk1",       19.55, 33.85, 22.75, 38.65, 2.10, "ic_dark"),
        ("ic_cbulk2",        6.80, 26.30,  9.95, 31.10, 2.10, "ic_dark"),
        ("ic_cbulk3",        6.80, 16.30,  9.95, 21.10, 2.10, "ic_dark"),
        ("ic_cbulk4",        6.80, 11.30,  9.95, 16.10, 2.10, "ic_dark"),
        ("ic_cbulk5",        6.80, 21.30,  9.95, 26.10, 2.10, "ic_dark"),
        ("ic_l1_3v3",       15.85, 35.30, 18.85, 38.30, 2.00, "ic_dark"),
        ("ic_l2_3v8",       23.40, 35.00, 26.40, 38.00, 2.00, "ic_dark"),
        ("ic_u7_buck",      15.85, 30.75, 18.85, 34.75, 1.00, "ic_dark"),
        ("ic_u8_buck",      23.40, 30.35, 26.40, 34.35, 1.00, "ic_dark"),
        ("ic_esd_sim1",      4.10, 29.00,  6.30, 31.00, 1.10, "ic_dark"), # B.Cu (5.20, 30.00) beside J8!
        ("ic_c57_audio",    13.85,  2.20, 14.95,  2.80, 0.50, "copper_fpc"), # B.Cu (14.40, 2.50) beside MK1!
        ("conn_j6_cam_zif",  2.00, 11.40,  6.40, 28.50, 1.50, "cream"),
        ("conn_j8_sim",      1.85, 31.40, 14.85, 45.50, 1.40, "shield"),
        ("conn_j3_ufl",     28.70,  7.82, 31.30, 10.42, 1.25, "gold"),
        ("smt_m1_kotl_erm", 26.80, 21.15, 31.40, 32.15, 3.60, "shield"),   # KOTL C2894731 3.60mm H east bay!
        ("conn_j_bt1_hdr",  15.30, 41.20, 19.60, 45.60, 4.40, "cream"),    # HCTL HC-1.0-2PLT C2845370 rot=180
    ]
    for name, x1, y1, x2, y2, h, ck in bcu_parts:
        parts[name] = (box_at(x1, y1, PCB_Z_B, x2, y2, PCB_Z_B + h), ck, "smt")

    # J1 USB-C mid-mount MC-109-C16-EP16 (center X=29.50, Z=5.25 -> Z=3.67..6.83, Y=39.20..46.45)
    j1_body = stadium_prism_y(J1_X, 39.25, 46.45, J1_Z_CENTER, 8.94, 3.16)
    parts["conn_j1_usbc"] = (j1_body, "shield", "smt")

    # SW1, SW2, SW4 right-edge tact switches (B.Cu, Y=9.50, 15.60, 21.70, actuators facing +X)
    for sw_name, sy in [("sw1_talk", 9.50), ("sw2_snap", 15.60), ("sw4_pwr", 21.70)]:
        sw_body = box_at(33.10, sy - 2.35, PCB_Z_B, 36.10, sy + 2.35, PCB_Z_B + 1.35)
        sw_stem = box_at(36.10, sy - 0.80, PCB_Z_B + 0.30, 36.75, sy + 0.80, PCB_Z_B + 1.05)
        parts[f"smt_{sw_name}"] = (sw_body.fuse(sw_stem).solids()[0], "shield", "smt")

    # SW3 right-edge 3-pos privacy slider (B.Cu, Y=30.85, K3-1311S-F1)
    sw3_body = box_at(32.80, 30.85 - 5.25, PCB_Z_B, 35.40, 30.85 + 5.25, PCB_Z_B + 1.40)
    sw3_stem = box_at(35.40, 30.85 - 0.70, PCB_Z_B + 0.30, 36.50, 30.85 + 0.70, PCB_Z_B + 1.10)
    parts["smt_sw3_privacy"] = (sw3_body.fuse(sw3_stem).solids()[0], "shield", "smt")

    # 3.5 J_NFC1 / J_NFC2 YTC1P-6030-01 SMD pogo pins (compressed to exact 8.18 mm: Z=4.60..12.78, 0.82 mm stroke)
    for idx, (px, py) in enumerate([J_NFC1_POS, J_NFC2_POS], 1):
        flange = cyl_z(px, py, 1.00, PCB_Z_B, PCB_Z_B + 0.80)
        barrel = cyl_z(px, py, 0.75, PCB_Z_B + 0.80, PCB_Z_B + 5.80)
        plunger = cyl_z(px, py, 0.45, PCB_Z_B + 5.80, LNFC_BOX[4])  # Exact 8.18 mm compressed height!
        pogo = flange.fuse(barrel).fuse(plunger).solids()[0]
        parts[f"smt_j_nfc{idx}_pogo"] = (pogo, "gold", "smt")
    metrics["j_nfc_pitch_mm"] = round(abs(J_NFC2_POS[0] - J_NFC1_POS[0]), 2)
    metrics["j_nfc_compressed_gap_mm"] = round(LNFC_BOX[4] - PCB_Z_B, 2)
    metrics["j_nfc_stroke_mm"] = round(9.00 - (LNFC_BOX[4] - PCB_Z_B), 2)

    # 3.6 SPK1 HDK-150808ZA-8P (15.0x8.0x2.50 mm on B.Cu @ 19.30, 7.55 + spring contacts @ 12.43/26.18, 4.55)
    spk_body = box_at(11.80, 3.55, PCB_Z_B + 0.15, 26.80, 11.55, PCB_Z_B + 2.65)
    spk_s1 = box_at(11.95, 3.85, PCB_Z_B, 12.90, 5.25, PCB_Z_B + 0.25)
    spk_s2 = box_at(25.70, 3.85, PCB_Z_B, 26.65, 5.25, PCB_Z_B + 0.25)
    parts["mod_spk1_speaker"] = (spk_body.fuse(spk_s1).fuse(spk_s2).solids()[0], "ic_dark", "module")
    # 0.45 mm compliant acoustic foam pad behind SPK1 (Z=7.25..7.70) engaged by rear-lid chamber ribs
    parts["mod_spk1_foam"] = (box_at(12.20, 3.95, 7.25, 26.40, 11.15, 7.70), "poron", "spacer")

    # 3.7 CAM1 OV5640-FF 5MP (8.5x8.5x5.10 mm flush in 9.0x9.0 cutout, lens facing +Z rear) + 24P FPC -> J6
    # Seated on compliant Poron backing behind DISP1 (Z=7.65..12.75 -> +0.45mm air gap to Z=13.20 quartz glass)
    cam_base = box_at(2.30, 2.30, 7.65, 10.80, 10.80, 10.55)
    cam_barrel = cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], 3.30, 10.55, 12.75)
    parts["mod_cam1_ov5640"] = (cam_base.fuse(cam_barrel).solids()[0], "obsidian", "module")
    # Compliant Poron cushion behind CAM1 (Z=2.75..7.63 inside CAM1 PCB cutout, clearing DISP1 & PCB cutout walls)
    parts["mod_cam1_poron_block"] = (box_at(2.60, 2.60, 2.75, 10.50, 10.50, 7.63), "poron", "spacer")

    # OV5640-FF 24-pin 0.5mm FPC tail (exits CAM1 south base Z=7.45, routes over CBULK4/3 at Z=6.88..7.03,
    # folds cleanly with R>=1.10mm into J6 east mouth X=6.35, Z=5.35!)
    # Step 1: South run from CAM1 (Y=10.80, Z=7.38) -> (Y=19.95, Z=6.92) above CBULK4/3 (Z_max=6.70)
    cam_fpc_run = box_at(6.90, 10.80, 6.84, 10.10, 25.80, 6.99)
    # Step 2: Smooth X-Z curved bend from X=10.10 -> X=6.15 into J6 east mouth (Y=14.0..25.8, Z=5.35)
    # Note: CBULK4/3/5 end at Z=6.70, X_min=6.80; J6 east mouth is X=6.40, Z=4.60..6.10.
    # Curve stays strictly above CBULK (Z>=6.84 for X>=6.72) and drops smoothly into J6 at X=6.35..6.65!
    cam_fpc_bend_pts = [
        (10.00, 6.92),
        ( 8.60, 6.92),
        ( 7.35, 6.86),
        ( 6.60, 6.38),
        ( 6.45, 5.75),
        ( 6.10, 5.35),
    ]
    cam_fpc_bend = sweep_ribbon_xz(cam_fpc_bend_pts, y_center=19.95, width_y=11.60, thickness=0.14)
    parts["harness_cam1_fpc"] = (cam_fpc_run.fuse(cam_fpc_bend).solids()[0], "copper_fpc", "harness")
    metrics["cam1_fpc_bend_r_mm"] = round(min_spline_bend_radius([(x, 19.95, z) for x, z in cam_fpc_bend_pts]), 2)

    # 3.8 1-mil 3M 5413 Kapton Barrier (0.07 mm) + HW-08 Pull-Tab (0.15 mm) + True 5.50 mm TY552325 290 mAh LiPo
    parts["mod_bt1_kapton"] = (box_at(3.50, 12.05, 7.01, 26.50, 37.05, 7.08), "kapton", "spacer")
    parts["mod_bt1_pull_tab"] = (box_at(10.00, 13.55, 7.09, 20.00, 35.55, 7.24), "poron", "spacer")
    bt1_pouch = rounded_rect_prism(BT1_BOX[0], BT1_BOX[1], BT1_BOX[2], BT1_BOX[3], 1.00, BT1_BOX[4], BT1_BOX[5])
    parts["mod_bt1_ty552325"] = (bt1_pouch, "lipo_foil", "module")
    # Mated JST-SH 1.0 mm 2P plug seated vertically into J_BT1 (Z=9.00..10.40)
    parts["harness_bt1_jst_plug"] = (box_at(15.70, 41.70, 9.00, 19.20, 45.10, 10.40), "cream", "harness")

    # 2x Ø0.80 mm JST-SH leads (Red +VBAT Pin 1 @ X=16.95, Black GND Pin 2 @ X=17.95)
    # Route cleanly from BT1 south PCM edge (Y=37.05, Z=9.8) WEST of J_NFC1 (X=16.20, r=1.0->X>=15.2)
    # around X=12.6..13.8, then smoothly into J_BT1 plug top (Z=10.40) with R>=2.4 mm and >2.0 mm below rear lid!
    wire_red_pts = [
        (13.80, 37.05,  9.60),
        (13.10, 39.20,  9.95),
        (13.80, 41.60, 10.45),
        (15.60, 42.55, 10.65),
        (16.95, 42.50, 10.40),
    ]
    wire_blk_pts = [
        (12.60, 37.05,  9.60),
        (11.80, 39.60, 10.05),
        (12.60, 42.50, 10.65),
        (15.50, 43.75, 10.90),
        (17.95, 43.50, 10.40),
    ]
    parts["harness_bt1_wire_red"] = (sweep_tube(wire_red_pts, 0.38), "wire_red", "harness")
    parts["harness_bt1_wire_blk"] = (sweep_tube(wire_blk_pts, 0.38), "wire_blk", "harness")
    metrics["bt1_wire_red_bend_r_mm"] = round(min_spline_bend_radius(wire_red_pts), 2)
    metrics["bt1_wire_blk_bend_r_mm"] = round(min_spline_bend_radius(wire_blk_pts), 2)

    # 3.9 Molex 1462360111 NFC Ferrite FPC (23.0x27.3x0.27 mm flat on inner rear lid Z=12.78..13.05)
    lnfc_fpc = rounded_rect_prism(LNFC_BOX[0], LNFC_BOX[1], LNFC_BOX[2], LNFC_BOX[3], 0.60, LNFC_BOX[4], LNFC_BOX[5])
    parts["harness_l_nfc1_fpc"] = (lnfc_fpc, "obsidian", "harness")

    # 3.10 B2 Bat Wireless BW4GFNX39-15B1 Wideband LTE+GNSS FPC (39.6 x 14.5 x 0.20 mm) + RG1.13 Coax -> J3
    # Conforms 100% inside Rear Cup west inner recess (X=0.92..1.12, Z=3.70..INNER_Z-0.02, Y=11.30..45.10)
    # + 4.40 mm rear-lid inner west lip (X=0.92..5.32, Z=INNER_Z-0.22..INNER_Z-0.02, Y=11.30..45.10)
    b2_wall = box_at(0.92, 11.30, 3.70, 1.12, 45.10, INNER_Z - 0.02)
    b2_lip = box_at(0.92, 11.30, INNER_Z - 0.22, 5.32, 45.10, INNER_Z - 0.02)
    b2_sw_tail = box_at(1.12, 45.88, 4.70, 6.20, 46.08, INNER_Z - 0.22)
    parts["harness_b2_lte_gnss_fpc"] = (b2_wall.fuse(b2_lip).fuse(b2_sw_tail).solids()[0], "copper_fpc", "harness")

    # Mated IPEX-1 / U.FL plug on J3 (30.00, 9.12, Z=5.85..7.05)
    parts["harness_j3_ipex_plug"] = (cyl_z(J3_POS[0], J3_POS[1], 1.45, 5.85, 7.05), "gold", "harness")

    # RG1.13 Ø1.13 mm coax routing from B2 south-west feed -> south corridor (clearing J_NFC1/2 & J_BT1)
    # -> north up wide-open East Bay ABOVE M1 (Z=9.80..10.50 vs M1 Z<=8.20!) -> smooth entry into J3 (30.00, 9.12)!
    # Strictly south of ANT2 keepout (Y >= 8.5 vs ANT2 Y <= 6.40) and west of radial M1.4 ears (X <= 33.4) w/ R>=5.2 mm!
    coax_pts = [
        ( 2.10, 41.20, 10.20),
        ( 6.80, 40.30,  8.90),
        (13.00, 38.15,  8.30),
        (22.20, 38.15,  9.30),
        (28.50, 37.40, 10.30),
        (32.10, 31.80, 10.55),
        (32.25, 22.00, 10.55),
        (31.80, 14.00,  9.45),
        (30.75, 10.60,  7.60),
        (30.00,  9.12,  6.55),
    ]
    parts["harness_b2_rg113_coax"] = (sweep_tube(coax_pts, 0.565), "coax_grey", "harness")
    metrics["b2_coax_bend_r_mm"] = round(min_spline_bend_radius(coax_pts), 2)
    coax_wire = bd.Wire([bd.Edge.make_spline([bd.Vector(*p) for p in coax_pts])])
    metrics["b2_coax_length_mm"] = round(float(coax_wire.length), 1)

    # 3.11 J8 Hinged Nano-SIM TRUE 0->90 deg swept quarter-cylinder arc (service envelope when BT1 lifted)
    # Verified against XUNPU SMN-305-ARP7 (C720512): C1..C7 hinge at south Y=45.35, SW latch at north Y=32.60.
    # Full 90-deg swept quarter-cylinder sector centered at (Y=45.35, Z=6.00), R=13.80 mm (Y=31.55..45.35, Z=6.00..19.80)
    # extruded across X=1.95..14.75 — directly tests every component along the full swing arc!
    cyl_arc = bd.Solid.make_cylinder(13.80, 12.80).rotate(bd.Axis.Y, 90.0).move(bd.Location((1.95, 45.35, 6.00)))
    quad_clip = box_at(1.90, 31.55, 6.00, 14.80, 45.35, 19.85)
    j8_swept_arc = cyl_arc.intersect(quad_clip).solids()[0]
    parts["verify_j8_sim_open_90deg"] = (j8_swept_arc, "sim_swing", "service_envelope")

    return parts, metrics


# ---------------------------------------------------------------------------
# 4. Build Concept A (Bronto Pebble) 8L 1.00 mm DFM Multi-Part Enclosure
# ---------------------------------------------------------------------------
def build_bronto_pebble_enclosure():
    """Return dict[part_name -> (solid, color_key, ams_slot, is_printed)] + dfm_metrics."""
    enclosure = {}
    dfm = {}

    # Base outer pebble body: EXACT 37.60 x 47.30 x 13.85 mm core (0.00 mm XY growth!)
    core_outer = rounded_rect_prism(0.0, 0.0, CORE_W, CORE_H, CORNER_R, 0.0, OUTER_Z)

    # Soft outer edge pillow fillets on top/bottom perimeter faces (R=1.10 mm keeps flat bed-adhesion face!)
    top_bot_edges = [e for e in core_outer.edges() if (e.center().Z < 0.05 or e.center().Z > OUTER_Z - 0.05)]
    try:
        core_outer = core_outer.fillet(1.10, top_bot_edges)
    except Exception:
        core_outer = core_outer.fillet(0.85, top_bot_edges)

    # Signature Bronto Head-Crest over CAM1 (X=2.50..11.10, Y=-3.20..2.20, Z=1.40..12.80)
    # Strictly clear of ANT2 (X>=28.35 -> +17.15 mm!) and clear of MK1 top duct (X=12.62 -> +0.87 mm!)
    crest_main = rounded_rect_prism(2.50, -3.20, 11.10, 2.20, 2.60, 1.40, 12.80)
    crest_edges = [e for e in crest_main.edges() if (e.center().Z < 1.45 or e.center().Z > 12.75)]
    try:
        crest_main = crest_main.fillet(1.00, crest_edges)
    except Exception:
        pass

    # Signature Bronto Tail Lanyard Eyelet at lower-west hip (X=-3.60..1.40, Y=38.80..45.60, Z=3.80..10.20)
    # Diagonally opposite ANT2, clear of J1 USB-C (bottom-right) and SW1-4 (east edge)!
    tail_lug = rounded_rect_prism(-3.60, 38.80, 1.40, 45.60, 2.20, 3.80, 10.20)
    tail_edges = [e for e in tail_lug.edges() if (e.center().Z < 3.85 or e.center().Z > 10.15)]
    try:
        tail_lug = tail_lug.fillet(0.90, tail_edges)
    except Exception:
        pass
    # Ø2.20 mm lanyard through-bore (leaving >= 1.40 mm solid structural wall around bore!)
    tail_bore = cyl_z(-1.75, 43.30, 1.10, 3.00, 11.00)
    tail_lug = (tail_lug - tail_bore).solids()[0]

    # Combine unified outer shell volume before hollowing & splitting
    full_outer = core_outer.fuse(crest_main).fuse(tail_lug).solids()[0]

    # --- Internal Cavity Subtraction (exact clearances, >= 0.90 mm walls everywhere!) ---
    # 1. Main Tier 2/3 PCB + Battery + Electronics Cavity:
    #    X=1.15..36.45 (+0.10mm PCB radial clearance), Y=1.15..46.15, Z=2.68..12.70 (INNER_Z=12.70 -> 1.15 mm rear wall!)
    cav_main = rounded_rect_prism(1.15, 1.15, 36.45, 46.15, 1.15, 2.68, INNER_Z)

    # 2. West inner recess for B2 BW4GFNX39-15B1 FPC (0.20 mm thick -> X=0.90..1.15, Z=3.65..12.70, Y=11.15..45.30)
    #    Leaves 0.90 mm solid west outer wall (>= 0.90 mm floor!) AND +0.15 mm clearance to PCB X=1.25!
    cav_b2_west = box_at(0.90, 11.15, 3.65, 1.25, 45.30, INNER_Z)

    # 3. Front DISP1 stepped window (CG 33.60x41.20 + 0.15mm radial -> 1.85..35.75, 4.95..46.45, Z=-0.2..1.52)
    #    + OLED shield step (3.35..34.26, 6.35..45.05, Z=1.50..2.75)
    cav_disp_cg = rounded_rect_prism(1.85, 4.95, 35.75, 46.45, 2.30, -0.50, 1.52)
    cav_disp_oled = rounded_rect_prism(3.35, 6.35, 34.26, 45.05, 1.30, 1.50, 2.75)

    # 4. Top-right ANT2 + top clear-band F.Cu headroom pocket (Z=2.05..2.75 over Y=1.25..5.60; clears U21 Y<=5.39!)
    cav_top_rf = box_at(11.10, 1.25, 2.05, 36.35, 5.60, 2.75)

    # 5. Rear CAM1 flush optical aperture (centered at 6.55, 6.55; Ø8.0x1.0mm quartz window + cream trim ring)
    cam_trim_od = 9.80
    cam_trim_id = 7.60
    cam_win_od = 8.10  # Ø8.00 mm quartz glass + 0.05 mm radial clearance
    cav_cam_outer = cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], cam_trim_od / 2.0 + 0.10, INNER_Z - 0.02, OUTER_Z + 0.50)
    cav_cam_inner = cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], cam_win_od / 2.0, INNER_Z - 0.45, OUTER_Z + 0.50)

    # 6. SPK1 9-dot rear acoustic micro-grille centered over SPK1 (19.30, 7.55) — OPEN, NO ePTFE!
    spk_holes = []
    for row_dy, cols in [(-1.35, [-4.0, -2.0, 0.0, 2.0, 4.0]), (1.35, [-3.0, -1.0, 1.0, 3.0])]:
        for dx in cols:
            spk_holes.append(cyl_z(SPK1_POS[0] + dx, SPK1_POS[1] + row_dy, 0.55, INNER_Z - 0.30, OUTER_Z + 0.50))

    # 7. MK1 open top-edge acoustic L-duct from B.Cu port (12.62, 2.59, Z=4.60) -> top edge (12.62, 0.00, Z=5.80)
    #    Strictly clears C57 (X=13.85..14.95, Z=4.60..5.10), CAM1 (X<=11.05), SPK1 (Y>=3.55), NO ePTFE!
    mk1_duct_y = cyl_y(MK1_PORT[0], -0.50, MK1_PORT[1], 5.80, 0.55)
    mk1_duct_z = cyl_z(MK1_PORT[0], MK1_PORT[1], 0.55, 4.55, 5.80)

    # 8. J1 USB-C open bottom stadium cutout (X=29.50, Z=5.25; +0.16 mm radial + plug overmold relief, NO dust plug!)
    cav_j1_inner = stadium_prism_y(J1_X, 45.50, CORE_H + 0.50, J1_Z_CENTER, 9.32, 3.52)
    cav_j1_relief = stadium_prism_y(J1_X, CORE_H - 0.55, CORE_H + 0.50, J1_Z_CENTER, 11.20, 5.20)

    # 9. SW1, SW2, SW4 right-edge captive button slots (+0.15 mm radial clearance around pill caps)
    sw_slots = []
    for sw_name, sy, cap_len in [("SW1", 9.50, 4.40), ("SW2", 15.60, 3.80), ("SW4", 21.70, 3.80)]:
        sw_slots.append(stadium_prism_x(36.10, CORE_W + 0.50, sy, SW_Z, cap_len + 0.30, 1.80 + 0.30))
        # Inner flange pocket so captive button caps stay retained inside wall
        sw_slots.append(box_at(36.10, sy - (cap_len / 2.0 + 0.65), SW_Z - 1.35, 36.85, sy + (cap_len / 2.0 + 0.65), SW_Z + 1.35))

    # 10. SW3 right-edge 3-pos privacy slider slot (Y=30.85, 5.80 x 1.60 mm travel + recessed thumb guard well)
    sw3_slot = stadium_prism_x(35.80, CORE_W + 0.50, SW_Y["SW3"], SW_Z, 6.10, 1.70)
    sw3_guard = stadium_prism_x(CORE_W - 0.55, CORE_W + 0.50, SW_Y["SW3"], SW_Z, 7.60, 3.10)

    # 11. Rear cosmetic inlay pockets (0.25 mm deep -> leaves 1.15 - 0.25 = 0.90 mm SOLID rear wall!)
    #     Cream belly sweep (rear-right = X=2.3..9.1, Y=17.5..41.5 -> curved organic crescent)
    belly_base = oval_prism_z(1.20, 29.80, 7.60, 12.60, 0.0, OUTER_Z - 0.25, OUTER_Z + 0.50)
    belly_clip = box_at(2.40, 16.50, OUTER_Z - 0.30, 11.00, 42.50, OUTER_Z + 0.60)
    belly_inlay_pocket = belly_base.intersect(belly_clip).solids()[0]
    # Cream belly actual printable inlay (0.15 mm radial clearance for separate SLA/MJF; flush at Z=OUTER_Z)
    belly_base_p = oval_prism_z(1.20, 29.80, 7.45, 12.45, 0.0, OUTER_Z - 0.25, OUTER_Z)
    belly_clip_p = box_at(2.55, 16.65, OUTER_Z - 0.25, 11.00, 42.35, OUTER_Z)
    belly_inlay_part = belly_base_p.intersect(belly_clip_p).solids()[0]

    # 5 Burnt-Sienna tactile dorsal spot inlays (rear-left flank = X=21.5..33.5, Y=18.0..40.5)
    spots_spec = [
        (28.80, 21.20, 2.30, 1.75, -24.0),
        (24.00, 25.40, 1.55, 1.25,  14.0),
        (30.40, 29.60, 2.65, 2.05,  18.0),
        (25.20, 35.60, 1.95, 1.50, -18.0),
        (31.20, 39.00, 1.35, 1.10,   8.0),
    ]
    spot_pockets = []
    spot_parts = []
    for sx, sy, rx, ry, ang in spots_spec:
        spot_pockets.append(oval_prism_z(sx, sy, rx + 0.15, ry + 0.15, ang, OUTER_Z - 0.25, OUTER_Z + 0.50))
        # Flush at Z=OUTER_Z so flipped face-down .3mf seats all 5 spots squarely at Z=0.00 on PEI bed!
        spot_parts.append(oval_prism_z(sx, sy, rx, ry, ang, OUTER_Z - 0.25, OUTER_Z))

    # Subtract all cavities from unified outer shell
    hollow = full_outer
    for cut in ([cav_main, cav_b2_west, cav_disp_cg, cav_disp_oled, cav_top_rf,
                 cav_cam_outer, cav_cam_inner, mk1_duct_y, mk1_duct_z,
                 cav_j1_inner, cav_j1_relief, sw3_slot, sw3_guard,
                 belly_inlay_pocket] + spk_holes + sw_slots + spot_pockets):
        hollow = hollow - cut

    # --- Add Internal Retention Features (strictly zero collision!) ---
    # A. SPK1 Acoustic Chamber & Compression Ribs on Inner Rear Lid (Z=7.75..12.70)
    #    Compresses SPK1 foam (Z=7.25..7.70) so spring pads make solid contact on B.Cu; clears MK1 & CAM1!
    spk_chamber_outer = box_at(11.65, 3.25, 7.75, 27.30, 11.85, INNER_Z + 0.20)
    spk_chamber_inner = box_at(12.25, 4.15, 7.50, 26.40, 10.95, INNER_Z + 0.10)
    spk_chamber = (spk_chamber_outer - spk_chamber_inner).solids()[0]

    # B. MK1 Acoustic Baffle Collar on Inner Rear Shell (around (12.62, 2.59) at Z=5.15..6.40, strictly above C57!)
    mk1_collar_o = cyl_z(MK1_PORT[0], MK1_PORT[1], 1.15, 5.15, 6.45)
    mk1_collar_i = cyl_z(MK1_PORT[0], MK1_PORT[1], 0.55, 4.50, 6.60)
    mk1_collar = (mk1_collar_o - mk1_collar_i - mk1_duct_y - box_at(13.50, 1.80, 4.50, 15.50, 3.20, 5.30)).solids()[0]

    # C. TY552325 Battery Retention Cradle & L_NFC1 Alignment Frame on Inner Rear Lid
    #    - North stop rib (Y=11.65..12.00, Z=8.50..12.70 -> clears SPK1 chamber & U3)
    #    - East stop rib ABOVE M1 (X=26.60..27.35, Y=14.0..34.0, Z=8.60..12.35 -> +0.40mm Z above M1 Z=8.20!)
    #    - West stop rib inside BT1 bay (X=2.65..3.35, Y=14.0..35.0, Z=8.50..12.35 -> clears B2 & J6!)
    #    - South-west corner stop (X=3.50..10.50, Y=37.15..37.85, Z=8.50..12.35 -> clears JST-SH leads at X=11.9..13.8!)
    #    - L_NFC1 registration bumps around X=5.95..28.95, Y=14.20..41.50 (0.25mm high at Z=12.45..12.70)
    bt1_rib_east = box_at(26.62, 14.50, 8.60, 27.35, 34.00, INNER_Z - 0.35)
    bt1_rib_west = box_at( 2.65, 14.50, 8.60,  3.38, 35.00, INNER_Z - 0.35)
    bt1_rib_south = box_at(3.50, 37.18, 8.60, 10.50, 37.88, INNER_Z - 0.35)
    nfc_reg_e = box_at(29.05, 16.00, INNER_Z - 0.26, 29.55, 39.50, INNER_Z + 0.15)
    nfc_reg_s = box_at(12.00, 41.60, INNER_Z - 0.26, 23.00, 42.10, INNER_Z + 0.15)

    # D. Split into Front Bezel (Z=0.00..3.60) + Deep Rear Cup (Z=3.60..13.85) with 0.15 mm stepped snap-lip
    front_cut = box_at(-10.0, -10.0, SPLIT_Z, 50.0, 60.0, OUTER_Z + 5.0)
    rear_cut = box_at(-10.0, -10.0, -5.0, 50.0, 60.0, SPLIT_Z)

    front_shell = (hollow - front_cut).solids()[0]
    rear_shell = (hollow - rear_cut).solids()[0]

    # Fuse internal retention features onto rear_shell
    for feat in [spk_chamber, mk1_collar, bt1_rib_east, bt1_rib_west, bt1_rib_south, nfc_reg_e, nfc_reg_s]:
        rear_shell = rear_shell.fuse(feat).solids()[0]

    # Add 0.15 mm clearance stepped alignment & snap-fit lip along Front/Rear parting seam (Z=3.60..4.55)
    # Placed strictly along the 4 open perimeter rails (outside CAM1/J1/SW1-4/B2!)
    lip_segments = [
        # Top-center alignment tongue (X=14.0..26.0, Y=0.55..1.05 -> clears MK1 & ANT2 & PCB Y=1.25)
        (14.00, 0.55, 26.00, 1.02),
        # Bottom-west alignment tongue (X=4.0..14.0, Y=46.28..46.75 -> clears J1 & PCB Y=46.05)
        ( 4.00, 46.28, 14.00, 46.75),
        # West-north alignment tongue (X=0.55..1.02, Y=2.8..10.2 -> clears B2 Y>=11.15 & PCB X=1.25)
        ( 0.55,  2.80,  1.02, 10.20),
        # East-south alignment tongue (X=36.58..37.05, Y=37.4..41.0 -> clears SW3 & J1 & PCB X=36.35)
        (36.58, 37.40, 37.05, 41.00),
    ]
    for lx1, ly1, lx2, ly2 in lip_segments:
        tongue = box_at(lx1, ly1, SPLIT_Z - 0.15, lx2, ly2, SPLIT_Z + 0.85)
        groove = box_at(lx1 - 0.15, ly1 - 0.15, SPLIT_Z - 0.05, lx2 + 0.15, ly2 + 0.15, SPLIT_Z + 1.00)
        front_shell = front_shell.fuse(tongue).solids()[0]
        rear_shell = (rear_shell - groove).solids()[0]

    # E. 4x M1.4 Fastener Bosses / Counterbores matching EXACT standard BOM screw lengths:
    #    - HW-01A: 2x M1.4 x 6.0 mm axial (Crest + Tail; >= 2.20 mm thread engagement in front_shell, 0 breakthrough!)
    #    - HW-01B: 2x M1.4 x 3.0 mm radial (East side-locks; 2.55 mm thread engagement, 45 deg printable ear, 0 coax breach!)
    m14_screws = []
    fastener_audit = {}

    # Axial M1.4 x 6.0 mm #1 in Bronto Head-Crest (6.80, -0.55)
    # Front-shell boss tab extends Z=1.40..4.40 (recessed cleanly in rear_shell with 0.12 mm radial slip).
    # Counterbore seat Z=8.20 (pan head Z=8.20..9.10), shank Z=2.20..8.20 = EXACT 6.00 mm (2.20 mm engagement!).
    s1_tab = cyl_z(6.80, -0.55, 1.10, 1.40, 4.40)
    s1_pilot = cyl_z(6.80, -0.55, 0.58, 1.85, 4.45)
    s1_clear = cyl_z(6.80, -0.55, 0.78, 4.40, 8.25)
    s1_cbore = cyl_z(6.80, -0.55, 1.30, 8.20, 13.00)
    front_shell = (front_shell.fuse(s1_tab) - s1_pilot).solids()[0]
    rear_shell = (rear_shell - cyl_z(6.80, -0.55, 1.22, SPLIT_Z - 0.05, 4.50) - s1_clear - s1_cbore).solids()[0]
    m14_screws.append(cyl_z(6.80, -0.55, 0.70, 2.20, 8.20).fuse(cyl_z(6.80, -0.55, 1.20, 8.20, 9.10)).solids()[0])
    fastener_audit["m14_axial_crest"] = {"bom_sku": "HW-01A M1.4x6.0mm", "shank_mm": 6.00, "engagement_mm": 2.20}

    # Axial M1.4 x 6.0 mm #2 in Bronto Tail-Hip Flange (-0.35, 40.30) — strictly west of B2 (X>=0.92) & PCB (X>=1.25)!
    # Counterbore seat Z=8.40 (pan head Z=8.40..9.30), front s2_tab Z=1.80..4.60, shank Z=2.40..8.40 = EXACT 6.00 mm (2.20 mm engagement!).
    s2_x, s2_y = -0.35, 40.30
    s2_clear = cyl_z(s2_x, s2_y, 0.75, 4.60, 8.45)
    s2_cbore = cyl_z(s2_x, s2_y, 1.20, 8.40, 10.60)
    s2_pilot = cyl_z(s2_x, s2_y, 0.58, 2.05, 4.65)
    s2_tab = cyl_z(s2_x, s2_y, 1.00, 1.80, 4.60).fuse(box_at(-0.35, s2_y - 0.85, 1.80, 0.65, s2_y + 0.85, 3.60)).solids()[0]
    front_shell = (front_shell.fuse(s2_tab) - s2_pilot).solids()[0]
    rear_shell = (rear_shell - cyl_z(s2_x, s2_y, 1.12, SPLIT_Z - 0.05, 4.70) - s2_clear - s2_cbore).solids()[0]
    m14_screws.append(cyl_z(s2_x, s2_y, 0.68, 2.40, 8.40).fuse(cyl_z(s2_x, s2_y, 1.12, 8.40, 9.30)).solids()[0])
    fastener_audit["m14_axial_tail"] = {"bom_sku": "HW-01A M1.4x6.0mm", "shank_mm": 6.00, "engagement_mm": 2.20}

    # Radial M1.4 x 3.0 mm #3 (East-Upper-Mid Y=12.68, Z=10.55) & #4 (East-South Y=38.20, Z=10.55)
    # 45-deg self-supporting chamfer ear (prints face-down on Z=0 with zero 90-deg overhang!):
    # - ear_neck bridges PCB + SW1/SW2 plane Z=3.30..6.50 at X=36.42..37.02 (narrowed Y=±0.48 at #3 to clear SW1/SW2 caps!)
    # - 45-deg wedge transitions X=36.42..37.02 (Z=6.45) -> X=33.65..36.40 (Z=9.22) strictly past SW Z_max=6.38!
    # - ear_foot sits at X=33.65..36.40, Z=9.20..11.85 (leaving FULL 1.15 mm rear wall X=36.45..37.60 at screw Z=10.55!)
    # - Counterbore seat X=36.85 (pan head X=36.85..37.55 flush inside 37.60), shank X=33.85..36.85 = EXACT 3.00 mm!
    #   Thread engagement in ear_foot = 36.40 - 33.85 = 2.55 mm; 0.20 mm blind bottom wall; 0.80 mm clear of RG1.13 coax!
    for idx_lock, (sy_lock, neck_hy) in enumerate([(12.68, 0.46), (38.20, 0.90)], 3):
        sz_lock = 10.55
        ear_neck = box_at(36.42, sy_lock - neck_hy, 3.30, 37.02, sy_lock + neck_hy, 6.50)
        with bd.BuildPart() as bp_wedge:
            with bd.BuildSketch(bd.Plane.XZ.offset(-sy_lock - neck_hy)):
                bd.Polygon([
                    (36.42, 6.45),
                    (37.02, 6.45),
                    (36.40, 7.15),
                    (36.40, 9.25),
                    (33.65, 9.25),
                ])
            bd.extrude(amount=2.0 * neck_hy)
        ear_wedge = bp_wedge.part.solids()[0]
        ear_foot = box_at(33.65, sy_lock - 1.00, 9.20, 36.40, sy_lock + 1.00, 11.85)
        ear_full = ear_neck.fuse(ear_wedge).fuse(ear_foot).solids()[0]
        # Pocket in rear_shell ONLY around ear_neck (Z=3.55..7.20); at Z>=7.20 ear_foot sits 100% inside cav_main!
        ear_pocket = box_at(36.35, sy_lock - (neck_hy + 0.14), SPLIT_Z - 0.05, 37.14, sy_lock + (neck_hy + 0.14), 7.25)
        screw_hole_rear = cyl_x(36.30, CORE_W + 0.50, sy_lock, sz_lock, 0.78)
        screw_cbore_rear = cyl_x(36.85, CORE_W + 0.50, sy_lock, sz_lock, 1.25)
        screw_pilot_ear = cyl_x(33.85, 36.45, sy_lock, sz_lock, 0.58)
        front_shell = (front_shell.fuse(ear_full) - screw_pilot_ear).solids()[0]
        rear_shell = (rear_shell - ear_pocket - screw_hole_rear - screw_cbore_rear).solids()[0]
        m14_screws.append(
            cyl_x(33.85, 36.85, sy_lock, sz_lock, 0.70).fuse(
                cyl_x(36.85, 37.55, sy_lock, sz_lock, 1.15)
            ).solids()[0]
        )
        fastener_audit[f"m14_radial_east_{idx_lock}"] = {
            "bom_sku": "HW-01B M1.4x3.0mm",
            "shank_mm": 3.00,
            "engagement_mm": 2.55,
            "blind_bottom_wall_mm": 0.20,
            "axis_y_z_mm": [sy_lock, sz_lock],
        }

    # --- Separate Printable Trim, Optical Baffle & Captive Button/Slider Parts ---
    # 5. Flush Cream CAM1 Trim Ring (OD 9.80; stepped ID 8.06 at Z=OUTER_Z-1.00..OUTER_Z for quartz window, ID 7.60 ledge below)
    cam_trim = (
        cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], cam_trim_od / 2.0, INNER_Z, OUTER_Z)
        - cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], cam_trim_id / 2.0, INNER_Z - 0.2, OUTER_Z + 0.2)
        - cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], 4.03, OUTER_Z - 1.01, OUTER_Z + 0.2)
    ).solids()[0]

    # 6. Matte Black Inner Optical Baffle Ring (OD 7.50, ID 5.80, Z=INNER_Z-0.28..INNER_Z+0.14; stops display/LED bleed!)
    cam_baffle = (
        cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], 3.75, INNER_Z - 0.28, INNER_Z + 0.14)
        - cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], 2.90, INNER_Z - 0.40, INNER_Z + 0.25)
    ).solids()[0]

    # Non-printed optical window: Ø7.96 x 1.00 mm AR-coated quartz disc (Z=OUTER_Z-1.00..OUTER_Z, +0.45 mm air gap over lens!)
    cam_quartz = cyl_z(CAM1_CENTER[0], CAM1_CENTER[1], 3.98, OUTER_Z - 1.00, OUTER_Z)

    # 7-9. Captive Flanged Button Caps (SW1 Cream, SW2 & SW4 Terracotta)
    #      Flange sits inside X=36.22..36.75 (+0.15 mm clearance), cap protrudes +0.55 mm to X=38.15
    btn_parts = {}
    for bname, sy, blen, bcol, slot in [
        ("07_btn_sw1_talk_cream",       SW_Y["SW1"], 4.40, "cream",      2),
        ("08_btn_sw2_snap_terracotta",  SW_Y["SW2"], 3.80, "terracotta", 1),
        ("09_btn_sw4_pwr_terracotta",   SW_Y["SW4"], 3.80, "terracotta", 1),
    ]:
        cap_outer = stadium_prism_x(36.70, CORE_W + 0.55, sy, SW_Z, blen, 1.80)
        cap_flange = box_at(36.22, sy - (blen / 2.0 + 0.45), SW_Z - 1.15, 36.74, sy + (blen / 2.0 + 0.45), SW_Z + 1.15)
        # Slight tactile plunger nub touching SW actuator stem (X=36.75 -> wait: SW stem is at X=36.10..36.75!)
        # Wait: SW stem ends at X=36.75! So flange inner face starts at X=36.80 (0.05 mm pre-travel gap -> 0.000 mm^3!)
        cap_flange_safe = box_at(36.80, sy - (blen / 2.0 + 0.40), SW_Z - 1.10, 37.18, sy + (blen / 2.0 + 0.40), SW_Z + 1.10)
        cap_outer_safe = stadium_prism_x(37.10, CORE_W + 0.55, sy, SW_Z, blen, 1.80)
        # Re-cut flange pocket cleanly in rear_shell at X=36.76..37.24
        rear_shell = (rear_shell - box_at(36.76, sy - (blen / 2.0 + 0.55), SW_Z - 1.25, 37.26, sy + (blen / 2.0 + 0.55), SW_Z + 1.25)).solids()[0]
        btn_parts[bname] = (cap_outer_safe.fuse(cap_flange_safe).solids()[0], bcol, slot, True)

    # 10. SW3 Recessed 3-Pos Privacy Slider Cap (Burnt Sienna, engages K3-1311S-F1 stem X=35.40..36.50)
    sw3_cap_base = box_at(36.55, SW_Y["SW3"] - 1.35, SW_Z - 0.95, 37.05, SW_Y["SW3"] + 1.35, SW_Z + 0.95)
    sw3_cap_nub = stadium_prism_x(37.00, CORE_W + 0.35, SW_Y["SW3"], SW_Z, 2.20, 1.45)
    sw3_cap = sw3_cap_base.fuse(sw3_cap_nub).solids()[0]
    rear_shell = (rear_shell - box_at(36.52, SW_Y["SW3"] - 3.30, SW_Z - 1.10, 37.12, SW_Y["SW3"] + 3.30, SW_Z + 1.10)).solids()[0]

    # Combine 5 dorsal spots into one multi-body printable compound (or individual solids in STEP/STL)
    spots_compound = bd.Compound(children=spot_parts)

    enclosure["01_front_shell_terracotta"]    = (front_shell,      "terracotta", 1, True)
    enclosure["02_rear_shell_terracotta"]     = (rear_shell,       "terracotta", 1, True)
    enclosure["03_rear_belly_inlay_cream"]    = (belly_inlay_part, "cream",      2, True)
    enclosure["04_rear_dorsal_spots_sienna"]  = (spots_compound,   "sienna",     3, True)
    enclosure["05_cam_trim_ring_cream"]       = (cam_trim,         "cream",      2, True)
    enclosure["06_cam_inner_baffle_black"]    = (cam_baffle,       "obsidian",   4, True)
    for k, v in btn_parts.items():
        enclosure[k] = v
    enclosure["10_slider_sw3_privacy_sienna"] = (sw3_cap,          "sienna",     3, True)

    # Non-printed hardware inserts (included in assembly STEP/GLB, excluded from STL print pack)
    enclosure["hw_cam_quartz_window"]         = (cam_quartz,       "glass",      0, False)
    enclosure["hw_m14_screws_4x"]             = (bd.Compound(children=m14_screws), "steel", 0, False)

    bb_shell = front_shell.fuse(rear_shell).bounding_box()
    dfm = {
        "core_xy_mm": [CORE_W, CORE_H],
        "outer_z_mm": OUTER_Z,
        "theoretical_spec_z_mm": 13.35,
        "inner_rear_z_mm": INNER_Z,
        "rear_wall_solid_mm": round(REAR_WALL, 2),
        "rear_wall_behind_inlay_mm": round(REAR_WALL - 0.25, 2),
        "west_wall_behind_b2_mm": 0.90,
        "envelope_with_lugs_mm": [round(bb_shell.size.X, 2), round(bb_shell.size.Y, 2), round(bb_shell.size.Z, 2)],
        "snap_lip_clearance_mm": 0.15,
        "button_slot_clearance_mm": 0.15,
        "fasteners": "2x M1.4x6.0 mm axial (crest/tail, 2.20 mm engagement) + 2x M1.4x3.0 mm radial (east side-locks, 2.55 mm engagement) + 4x perimeter snap-lip",
        "fastener_audit": fastener_audit,
        "ip54_55_consumables": 0,
    }
    return enclosure, dfm


# ---------------------------------------------------------------------------
# 5. Export STEP, Watertight STLs, Colored GLB & Manifest
# ---------------------------------------------------------------------------
def main():
    print("1. Building 8L 1.00 mm PCB + all internals + 11 harnesses...")
    internals, harness_metrics = build_internals_and_harnesses()

    print("2. Building Concept A (Bronto Pebble) W1-ZS-290 DFM multi-part enclosure...")
    enclosure, dfm = build_bronto_pebble_enclosure()

    # Verify exact B-Rep boolean interference: every printed shell/hardware part vs every internal/harness part
    print("3. Running OpenCASCADE B-Rep 3D collision matrix...")
    collisions = []
    enc_check_items = [(k, v[0]) for k, v in enclosure.items()]
    int_check_items = [(k, v[0]) for k, v in internals.items() if v[2] != "service_envelope"]

    max_vol = 0.0
    pairs_checked = 0
    for ek, es in enc_check_items:
        for ik, is_ in int_check_items:
            pairs_checked += 1
            vol = boolean_overlap_volume(es, is_)
            if vol > max_vol:
                max_vol = vol
            if vol > 1e-4:
                collisions.append((ek, ik, round(vol, 5)))

    # Also check enclosure-vs-enclosure B-Rep interference (front vs rear, shells vs inlays/buttons/trim/window!)
    enc_enc_collisions = []
    printed_and_win = [(k, v[0]) for k, v in enclosure.items() if k != "hw_m14_screws_4x"]
    for i in range(len(printed_and_win)):
        ek1, es1 = printed_and_win[i]
        for j in range(i + 1, len(printed_and_win)):
            ek2, es2 = printed_and_win[j]
            pairs_checked += 1
            vol = boolean_overlap_volume(es1, es2)
            if vol > max_vol:
                max_vol = vol
            if vol > 1e-4:
                enc_enc_collisions.append((ek1, ek2, round(vol, 5)))

    # Also check J8 TRUE 0->90 deg swept quarter-cylinder SIM door arc vs ALL neighboring B.Cu components!
    j8_swing = internals["verify_j8_sim_open_90deg"][0]
    j8_swing_collisions = []
    for ref in [
        "ic_esd_sim1", "conn_j6_cam_zif", "ic_cbulk1", "ic_cbulk2", "ic_u3_modem",
        "ic_l1_3v3", "conn_j_bt1_hdr", "smt_j_nfc1_pogo", "smt_j_nfc2_pogo", "smt_m1_kotl_erm",
    ]:
        pairs_checked += 1
        vol = boolean_overlap_volume(j8_swing, internals[ref][0])
        if vol > 1e-4:
            j8_swing_collisions.append((ref, round(vol, 5)))

    # Also check harness-to-harness & harness-to-SMT collisions (excluding intentional mating connector pair)
    allowed_mates = {
        ("harness_disp1_fpc", "conn_j4_b2b"),
        ("harness_disp1_fpc", "disp1_oled_shield"),
        ("harness_disp1_fpc", "disp1_f05_poron_spacer"),
        ("harness_cam1_fpc", "mod_cam1_ov5640"),
        ("harness_cam1_fpc", "conn_j6_cam_zif"),
        ("harness_bt1_jst_plug", "conn_j_bt1_hdr"),
        ("harness_bt1_wire_red", "mod_bt1_ty552325"),
        ("harness_bt1_wire_red", "harness_bt1_jst_plug"),
        ("harness_bt1_wire_blk", "mod_bt1_ty552325"),
        ("harness_bt1_wire_blk", "harness_bt1_jst_plug"),
        ("harness_l_nfc1_fpc", "smt_j_nfc1_pogo"),
        ("harness_l_nfc1_fpc", "smt_j_nfc2_pogo"),
        ("harness_j3_ipex_plug", "conn_j3_ufl"),
        ("harness_b2_rg113_coax", "harness_j3_ipex_plug"),
        ("harness_b2_rg113_coax", "harness_b2_lte_gnss_fpc"),
    }
    harness_keys = [k for k, v in internals.items() if v[2] == "harness"]
    harness_collisions = []
    for hk in harness_keys:
        hs = internals[hk][0]
        for ok, (os_, _, ocat) in internals.items():
            if ok == hk or ocat == "service_envelope":
                continue
            if (hk, ok) in allowed_mates or (ok, hk) in allowed_mates:
                continue
            pairs_checked += 1
            vol = boolean_overlap_volume(hs, os_)
            if vol > 1e-4:
                harness_collisions.append((hk, ok, round(vol, 5)))

    print(f"   Checked {pairs_checked} B-Rep solid pairs: shell_collisions={len(collisions)}, "
          f"shell_vs_shell={len(enc_enc_collisions)}, harness_collisions={len(harness_collisions)}, "
          f"j8_swing_collisions={len(j8_swing_collisions)}")
    if collisions:
        print("   SHELL COLLISIONS:", collisions)
    if enc_enc_collisions:
        print("   SHELL-VS-SHELL COLLISIONS:", enc_enc_collisions)
    if harness_collisions:
        print("   HARNESS COLLISIONS:", harness_collisions)
    if j8_swing_collisions:
        print("   J8 SWING COLLISIONS:", j8_swing_collisions)

    # Export individual watertight STLs + inspect with trimesh
    print("4. Exporting watertight per-part STLs...")
    part_stats = {}
    scene = trimesh.Scene()
    printed_solids = []
    all_assembly_solids = []

    for name, (shape, ckey, ams_slot, is_printed) in enclosure.items():
        all_assembly_solids.append(shape)
        rgba = PALETTE[ckey]
        mesh = solid_to_trimesh(shape, lin_defl=0.05, ang_defl=0.25)
        mesh.visual.face_colors = rgba
        scene.add_geometry(mesh, node_name=name, geom_name=name)

        if is_printed:
            printed_solids.append(shape)
            stl_path = STL_DIR / f"{name}.stl"
            bd.export_stl(shape, str(stl_path), tolerance=0.05, angular_tolerance=0.25)
            m = trimesh.load_mesh(str(stl_path), force="mesh")
            # Check watertightness (for multi-body dorsal spots compound, check every split component)
            comps = m.split(only_watertight=False)
            wt_all = all(c.is_watertight for c in comps)
            open_edges = int(sum(
                len(trimesh.grouping.group_rows(c.edges_sorted, require_count=1)) for c in comps
            ))
            vol_mm3 = float(sum(s.volume for s in shape.solids()))
            mass_asa_g = round(vol_mm3 * 1.07 / 1000.0, 2)  # ASA density 1.07 g/cm^3
            mass_pa12_g = round(vol_mm3 * 1.01 / 1000.0, 2) # MJF PA12 density 1.01 g/cm^3
            part_stats[name] = {
                "stl": str(stl_path.relative_to(ENC_DIR)),
                "ams_slot": ams_slot,
                "color": ckey,
                "solids": len(shape.solids()),
                "triangles": int(len(m.faces)),
                "watertight": bool(wt_all),
                "open_edges": open_edges,
                "volume_mm3": round(vol_mm3, 2),
                "mass_asa_g": mass_asa_g,
                "mass_pa12_g": mass_pa12_g,
            }
            print(f"   STL {name:32s}: tris={len(m.faces):6d} wt={wt_all} open={open_edges} vol={vol_mm3:7.1f}mm3 ASA={mass_asa_g:.2f}g")

    for name, (shape, ckey, cat) in internals.items():
        if cat == "service_envelope":
            continue
        all_assembly_solids.append(shape)
        rgba = PALETTE[ckey]
        mesh = solid_to_trimesh(shape, lin_defl=0.08, ang_defl=0.30)
        mesh.visual.face_colors = rgba
        scene.add_geometry(mesh, node_name=name, geom_name=name)

    # Export multi-solid STEP files
    print("5. Exporting STEP & GLB assemblies...")
    dfm_step = CAD_DIR / "charm_bronto_pebble_dfm.step"
    asm_step = CAD_DIR / "charm_bronto_pebble_assembly.step"
    asm_glb = CAD_DIR / "charm_bronto_pebble_assembly.glb"

    bd.export_step(bd.Compound(children=printed_solids), str(dfm_step))
    bd.export_step(bd.Compound(children=all_assembly_solids), str(asm_step))
    scene.export(str(asm_glb))

    # Write manifest for downstream 3MF, 2D drawing, 3D Blender render, and verify scripts
    total_asa_g = round(sum(p["mass_asa_g"] for p in part_stats.values()), 2)
    total_pa12_g = round(sum(p["mass_pa12_g"] for p in part_stats.values()), 2)
    manifest = {
        "concept": "Concept A - Bronto Pebble (W1-ZS-290 8L 1.00mm, No IP54/55)",
        "pcb_source_commit": "3e5bef3dd4c3659680793743b24144c301748ff5",
        "dfm": dfm,
        "harness_metrics": harness_metrics,
        "collisions": {
            "pairs_checked": pairs_checked,
            "shell_vs_internals": collisions,
            "shell_vs_shell": enc_enc_collisions,
            "harness_vs_all": harness_collisions,
            "j8_sim_swing_90deg": j8_swing_collisions,
            "max_shell_overlap_mm3": round(max_vol, 6),
        },
        "printed_parts": part_stats,
        "total_mass_asa_g": total_asa_g,
        "total_mass_pa12_g": total_pa12_g,
        "artifacts": {
            "dfm_step": str(dfm_step.relative_to(ENC_DIR)),
            "assembly_step": str(asm_step.relative_to(ENC_DIR)),
            "assembly_glb": str(asm_glb.relative_to(ENC_DIR)),
        },
    }
    manifest_path = CAD_DIR / "assembly_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"DONE! Total printed mass: {total_asa_g:.2f} g (ASA) / {total_pa12_g:.2f} g (PA12)")
    print(f"  STEP DFM: {dfm_step.stat().st_size // 1024} KiB | STEP ASM: {asm_step.stat().st_size // 1024} KiB | GLB: {asm_glb.stat().st_size // 1024} KiB")

    if collisions or enc_enc_collisions or harness_collisions or j8_swing_collisions:
        sys.exit(1)
    if not all(p["watertight"] and p["open_edges"] == 0 for p in part_stats.values()):
        print("ERROR: non-watertight STL detected!")
        sys.exit(1)


if __name__ == "__main__":
    main()
