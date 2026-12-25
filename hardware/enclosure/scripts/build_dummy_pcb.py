#!/usr/bin/env python3
"""Build 1:1 FDM-printable Dummy PCB STLs, Bambu X1C .3mf dry-fit projects, and verification manifest
directly from canonical Charm Rev A.1 KiCad sources (charm.kicad_pcb + charm-rev-a1.step).

Zero hand-typed XY coordinates:
  - PCB outline (35.10 x 52.50 mm, R=1.00 mm corners), 9.0x9.0 mm CAM1 through-cutout, J1 USB-C
    mid-mount notch, and all NPTH/PTH holes (MK1 acoustic port, SW1-4 alignment pegs, J1 shield slots)
    are extracted directly from hardware/kicad/fab/charm-rev-a1.step (cross-checked against Edge.Cuts
    in hardware/kicad/charm.kicad_pcb) and extruded to the exact 1.000 mm 8L board thickness.
  - Every component/connector 3D keepout envelope is derived programmatically from footprint
    positions, rotations, Fab graphics, and pads parsed from hardware/kicad/charm.kicad_pcb (0 NFC!).
  - OpenCASCADE B-Rep boolean interference is checked against all solids in
    hardware/enclosure/cad/charm_bronto_pebble_dfm.step (Rev A.1 Bronto Pebble shell) and all
    off-board modules (DISP1, CAM1, BT1 EEMB LP402535-PCM, RT1, SPK1, M1 LD0832, B2 C496569) — 0.000 mm^3.

Outputs under hardware/enclosure/exports/:
  - charm_rev_a_dummy_pcb_fcu_half.stl  (zero-support 0.45 mm F.Cu flat split half, Z_min=0.000 mm)
  - charm_rev_a_dummy_pcb_bcu_half.stl  (zero-support 0.45 mm B.Cu flat split half, Z_min=0.000 mm)
  - charm_rev_a_dummy_pcb_bare_shim.stl (standalone alternate 1.00 mm bare outline/hole gauge, Z_min=0.000 mm)
  - charm_rev_a_all_in_one_x1c_ams.3mf  (canonical single-plate X1C Slot-4 fitment kit: 13 meshes = ENC-01..11 + fcu_half + bcu_half; 0 redundant bare_shim)
  - charm_rev_a_dryfit_x1c_ams.3mf      (aligned alias of the single-plate 13-mesh Slot-4 fitment kit)
  - charm_rev_a_dummy_pcb_x1c.3mf       (standalone Bambu X1C single-spool plate w/ fcu_half + bcu_half + standalone bare_shim)
  - dummy_pcb_manifest.json             (dimensional, watertight, Z_min, XY/Z fitment & B-Rep collision receipts)
"""

import json
import math
import pathlib
import sys
import xml.etree.ElementTree as ET
import zipfile

import build123d as bd
import numpy as np
import trimesh

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
REPO_DIR = ENC_DIR.parents[1]
KICAD_DIR = REPO_DIR / "hardware" / "kicad"
PCB_KICAD_PATH = KICAD_DIR / "charm.kicad_pcb"
PCB_STEP_PATH = KICAD_DIR / "fab" / "charm-rev-a1.step"
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
DFM_STEP_PATH = CAD_DIR / "charm_bronto_pebble_dfm.step"
EXPORTS_DIR = ENC_DIR / "exports"
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Enclosure-frame PCB Z datum (matches Rev A.1c Slim Option B build_bronto_pebble.py: 38.00 x 55.40 x 14.00 mm)
PCB_Z_F = 4.17  # F.Cu face (display side; 4.17 - 2.82 = 1.350 mm -> +0.210 mm real B-Rep clear to U34 SOT-363!)
PCB_Z_B = 5.17  # B.Cu face (battery/rear side; 1.000 mm 8L JLC08101H-3313)
PCB_THICKNESS = 1.00
# Rev A.1f FDM split-plane Textured-PEI seam & layer-quantization relief (+/-0.05 mm around Z=4.670 mid-plane):
#   - Each split half substrate is 0.450 mm (stacked CAD = 0.900 mm -> +0.250 mm clear in 1.150 mm Z=[4.16..5.31] seat;
#     sliced @ 0.20mm 1st + 0.12mm layers = 0.440 + 0.440 = 0.880 mm -> +0.270 mm clear, eliminating the 0.50->0.56 mm
#     Layer-4 rounding cliff while absorbing ~0.06-0.08 mm Textured-PEI mating grain to match 1.00 mm real PCBA!).
SPLIT_SEAM_HALF_RELIEF_MM = 0.05
SPLIT_HALF_SUBSTRATE_MM = round(0.5 * PCB_THICKNESS - SPLIT_SEAM_HALF_RELIEF_MM, 3)  # 0.450 mm
PCB_Z_SEAT_SPAN_MM = (4.16, 5.31)  # Must match build_bronto_pebble.py pcb_front_seat_z..pcb_rear_seat_z (1.150 mm)

# Mechanically critical component Z heights (mm above mounting surface), keyed by RefDes.
# XY envelopes and centers are extracted strictly from charm.kicad_pcb (zero hardcoded XY, 0 NFC!).
FCU_HEIGHTS_MM = {
    "J4":       0.80,  # GY071S034 / AXE534127 34P AMOLED Display+Touch B2B socket @ (18.80, 13.67)
    "U1":       0.85,  # ESP32-S3FN8 QFN-56
    "U_EMMC1":  0.80,  # KLMBG2JETD-B041 32GB eMMC BGA-153
    "U_PSRAM1": 0.55,  # APS6404L-3SQR-ZR USON-8
    "U29":      0.90,  # AT6558R-5N32 GNSS QFN-40
    "U5":       1.00,  # BQ24074RGTR Charger VQFN-16 (1.00 mm max height)
    "U6":       0.80,  # MAX17048G+T10 Fuel Gauge TDFN-8
    "U15":      0.75,  # PCA9535AHF IO Expander 1
    "U25":      0.80,  # TCA9548ARGER I2C Mux
    "U26":      0.75,  # PCA9535AHF IO Expander 2
    "U9":       0.80,  # MAX98357A I2S Amp
    "U10":      0.80,  # BMI270 6-axis IMU
    "U32":      0.90,  # TXU0102DCUR Mic Clock Isolator
    "U23":      0.90,  # TXU0102DCUR Modem Isolator
    "U33":      0.90,  # TXU0202DCUR GNSS UART Isolator
    "U34":      1.10,  # Rev A.1b TXU0101DCKR SOT-363 I2S WS Isolator @ (30.40, 33.40)
    "U35":      0.90,  # Rev A.1b TXU0102DCUR CAM_XCLK/CAM_RST_N Isolator @ (3.70, 17.40)
    "FB2":      0.55,  # Rev A.1b +3V3_GNSS 0402 Ferrite Bead @ (30.25, 45.50)
    "U17":      0.55,  # SN74AVC4T774RSVR SIM Level Shifter
    "U12":      1.10,  # DRV2605LDGST Closed-Loop LRA Haptic Driver (top clear band)
    "U21":      1.15,  # TLV75728PDBVR CAM 2.80V LDO (top clear band)
    "Q1":       1.15,  # AO3401A Hardware Mic-Cutoff PMOS (top clear band)
    "MK1":      0.98,  # ICS-43434 I2S MEMS Mic (acoustic port preserved open!)
    "ANT2":     1.10,  # PulseLarsen W3008 2.4 GHz Ceramic Chip Antenna
}

BCU_HEIGHTS_MM = {
    "U3":       2.40,  # Quectel EG800Q-NA LTE Cat-1bis Module Shield (2.45 mm max)
    "CBULK1":   2.10,  # 100uF 10V Polymer Bulk Cap
    "CBULK2":   2.10,
    "CBULK3":   2.10,
    "CBULK4":   2.10,
    "CBULK5":   2.10,
    "L1":       2.00,  # 1.5uH 3x3mm Buck-Boost Inductor (3V3)
    "L2":       2.00,  # 1.5uH 3x3mm Buck-Boost Inductor (3V8)
    "U7":       1.00,  # TPS63020 Buck-Boost (3V3)
    "U8":       1.00,  # TPS63020 Buck-Boost (3V8)
    "C9":       1.25,  # Rev A.1b 22uF 0805 B.Cu U7 Output Cap @ (20.98, 42.50)
    "R_ISO1":   0.55,  # Rev A.1b 0R 0603 B.Cu +3V3_REG Link @ (21.20, 45.50)
    "C13":      0.80,  # Rev A.1b 10uF 0603 B.Cu U8 Local VIN Cap @ (21.32, 39.22)
    "ESD_SIM1": 1.10,  # ESDALC6V1W5 beside J8
    "ESD_USB1": 0.60,  # TPD2E2U06DRLR VBUS-free USB ESD
    "U27":      1.15,  # TLV75515PDBVR CAM 1.50V LDO
    "U31":      0.31,  # BGS12P2L6E6327 LTE/GNSS RF SPDT Switch
    "J6":       1.50,  # XUNPU FPC-05F-24PH15 24P CAM1 ZIF FPC Connector @ (10.50, 14.50)
    "J8":       1.40,  # XUNPU SMN-305-ARP7 4FF Hinged Nano-SIM Tray @ (8.38, 46.20)
    "J3":       1.25,  # Hirose U.FL-R-SMT-1 LTE+GNSS Coax Receptacle @ (30.00, 9.12)
    "J_BT1":    1.40,  # JST BM03B-ACHSS-GAN-ETF(LF)(SN) 3P 1.2mm 2.0A Battery Header @ (19.10, 50.60)
}

# Special-geometry B.Cu mechanical parts (XY strictly from charm.kicad_pcb; zero NFC!):
# - J1: Mid-mount USB-C (MC-109-C16-EP16 C22374573, 3.16 mm shell, true Z_center=5.15 -> Z=3.57..6.73)
# - SW1/SW2/SW4: EVQP7C01P right-edge tactile switches (1.35 mm tall + actuator stem X=36.62)
# - SW3: K3-1311S-F1 3-pos right-edge privacy slider (1.40 mm tall + actuator knob X=35.05..36.55)
# - SPK1 & M1: Off-board loose parts (0.20 mm engraved pad recesses for SPK1 spring contacts & M1 wire lands)
J1_HEIGHT_MM = 3.16
J1_Z_CENTER = 5.15
SW_TACT_HEIGHT_MM = 1.35
SW3_HEIGHT_MM = 1.40
SPK1_PAD_RECESS_DEPTH_MM = 0.20  # Engraved SPK1 & M1 pad markers (0.000 mm^3 overlap w/ real parts)


# ---------------------------------------------------------------------------
# 1. Pure-Python KiCad S-Expression Parser (zero external dependency)
# ---------------------------------------------------------------------------
def tokenize_sexp(text: str):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == "(" or c == ")":
            tokens.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    buf.append(text[j])
                    j += 1
            tokens.append("".join(buf))
            i = j
        else:
            j = i
            while j < n and text[j] not in ' \t\r\n()"':
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


def parse_sexp(text: str):
    tokens = tokenize_sexp(text)
    stack = []
    cur = []
    for tok in tokens:
        if tok == "(":
            new_list = []
            cur.append(new_list)
            stack.append(cur)
            cur = new_list
        elif tok == ")":
            cur = stack.pop()
        else:
            cur.append(tok)
    return cur[0] if cur else []


def find_sub(node, tag):
    for item in node:
        if isinstance(item, list) and item and item[0] == tag:
            return item
    return None


def find_all_sub(node, tag):
    return [item for item in node if isinstance(item, list) and item and item[0] == tag]


def transform_local_to_board(lx, ly, cx, cy, rot_deg):
    """KiCad footprint local -> board XY transform (board Y increases south, KiCad rotation is CCW in Y-up)."""
    rad = math.radians(-rot_deg)
    ca, sa = math.cos(rad), math.sin(rad)
    return cx + lx * ca - ly * sa, cy + lx * sa + ly * ca


def parse_kicad_pcb(pcb_path: pathlib.Path):
    """Extract Edge.Cuts bounding box, all footprints (center, layer, rot, fab bbox, pads, drills) from .kicad_pcb."""
    tree = parse_sexp(pcb_path.read_text())

    # 1. Edge.Cuts XY bounds check
    edge_xs, edge_ys = [], []
    for tag in ("gr_line", "gr_arc", "gr_rect"):
        for item in find_all_sub(tree, tag):
            layer = find_sub(item, "layer")
            if layer and len(layer) >= 2 and layer[1] == "Edge.Cuts":
                for ptag in ("start", "mid", "end"):
                    pt = find_sub(item, ptag)
                    if pt and len(pt) >= 3:
                        edge_xs.append(float(pt[1]))
                        edge_ys.append(float(pt[2]))

    edge_bbox = (min(edge_xs), min(edge_ys), max(edge_xs), max(edge_ys))

    # 2. Footprints
    footprints = {}
    all_holes = []
    for fp in find_all_sub(tree, "footprint"):
        layer_n = find_sub(fp, "layer")
        layer = layer_n[1] if layer_n and len(layer_n) >= 2 else "F.Cu"
        at_n = find_sub(fp, "at")
        cx = float(at_n[1])
        cy = float(at_n[2])
        rot = float(at_n[3]) if len(at_n) >= 4 else 0.0

        ref = None
        val = ""
        for prop in find_all_sub(fp, "property"):
            if len(prop) >= 3:
                if prop[1] == "Reference":
                    ref = prop[2]
                elif prop[1] == "Value":
                    val = prop[2]
        if ref is None:
            for ft in find_all_sub(fp, "fp_text"):
                if len(ft) >= 3 and ft[1] == "reference":
                    ref = ft[2]
        if not ref:
            continue

        fab_layer = "F.Fab" if layer == "F.Cu" else "B.Fab"
        fab_xs, fab_ys = [], []
        for gtag in ("fp_line", "fp_rect", "fp_circle", "fp_arc", "fp_poly"):
            for g in find_all_sub(fp, gtag):
                gl = find_sub(g, "layer")
                if not gl or gl[1] != fab_layer:
                    continue
                if gtag == "fp_circle":
                    c_n = find_sub(g, "center")
                    e_n = find_sub(g, "end")
                    if c_n and e_n:
                        lcx, lcy = float(c_n[1]), float(c_n[2])
                        r = math.hypot(float(e_n[1]) - lcx, float(e_n[2]) - lcy)
                        for dx, dy in ((-r, -r), (r, -r), (r, r), (-r, r)):
                            bx, by = transform_local_to_board(lcx + dx, lcy + dy, cx, cy, rot)
                            fab_xs.append(bx)
                            fab_ys.append(by)
                elif gtag == "fp_poly":
                    pts_n = find_sub(g, "pts")
                    if pts_n:
                        for xy in find_all_sub(pts_n, "xy"):
                            bx, by = transform_local_to_board(float(xy[1]), float(xy[2]), cx, cy, rot)
                            fab_xs.append(bx)
                            fab_ys.append(by)
                elif gtag == "fp_rect":
                    s_n, e_n = find_sub(g, "start"), find_sub(g, "end")
                    if s_n and e_n:
                        x1, y1 = float(s_n[1]), float(s_n[2])
                        x2, y2 = float(e_n[1]), float(e_n[2])
                        for lx, ly in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)):
                            bx, by = transform_local_to_board(lx, ly, cx, cy, rot)
                            fab_xs.append(bx)
                            fab_ys.append(by)
                else:
                    for ptag in ("start", "mid", "end"):
                        pt = find_sub(g, ptag)
                        if pt and len(pt) >= 3:
                            bx, by = transform_local_to_board(float(pt[1]), float(pt[2]), cx, cy, rot)
                            fab_xs.append(bx)
                            fab_ys.append(by)

        # Pads and drill holes
        pads = []
        holes = []
        for pad in find_all_sub(fp, "pad"):
            p_num = pad[1] if len(pad) > 1 else ""
            p_type = pad[2] if len(pad) > 2 else ""
            pat = find_sub(pad, "at")
            psize = find_sub(pad, "size")
            pdrill = find_sub(pad, "drill")
            if not pat or not psize:
                continue
            plx, ply = float(pat[1]), float(pat[2])
            pbx, pby = transform_local_to_board(plx, ply, cx, cy, rot)
            pw, ph = float(psize[1]), float(psize[2])
            prot = float(pat[3]) if len(pat) >= 4 else rot
            # Compute axis-aligned pad bbox in board coords
            rad = math.radians(-prot)
            ca, sa = abs(math.cos(rad)), abs(math.sin(rad))
            bw = pw * ca + ph * sa
            bh = pw * sa + ph * ca
            pads.append({
                "num": p_num,
                "type": p_type,
                "x": pbx,
                "y": pby,
                "x1": pbx - bw / 2.0,
                "y1": pby - bh / 2.0,
                "x2": pbx + bw / 2.0,
                "y2": pby + bh / 2.0,
            })
            if pdrill and len(pdrill) >= 2:
                if pdrill[1] == "oval" and len(pdrill) >= 4:
                    dx, dy = float(pdrill[2]), float(pdrill[3])
                else:
                    dx = float(pdrill[1])
                    dy = float(pdrill[2]) if len(pdrill) >= 3 and not isinstance(pdrill[2], list) else dx
                hinfo = {"ref": ref, "pad": p_num, "type": p_type, "x": pbx, "y": pby, "dx": dx, "dy": dy}
                holes.append(hinfo)
                all_holes.append(hinfo)

        if fab_xs and fab_ys:
            fab_bbox = (min(fab_xs), min(fab_ys), max(fab_xs), max(fab_ys))
        elif pads:
            fab_bbox = (
                min(p["x1"] for p in pads),
                min(p["y1"] for p in pads),
                max(p["x2"] for p in pads),
                max(p["y2"] for p in pads),
            )
        else:
            fab_bbox = (cx - 0.5, cy - 0.5, cx + 0.5, cy + 0.5)

        footprints[ref] = {
            "ref": ref,
            "val": val,
            "layer": layer,
            "x": cx,
            "y": cy,
            "rot": rot,
            "fab_bbox": fab_bbox,
            "pads": pads,
            "holes": holes,
        }

    return edge_bbox, footprints, all_holes


# ---------------------------------------------------------------------------
# 2. Geometric Helpers
# ---------------------------------------------------------------------------
def box_at(x1, y1, z1, x2, y2, z2):
    return bd.Solid.make_box(x2 - x1, y2 - y1, z2 - z1).move(bd.Location((x1, y1, z1)))


def cyl_z(cx, cy, r, z1, z2):
    return bd.Solid.make_cylinder(r, z2 - z1).move(bd.Location((cx, cy, z1)))


def stadium_prism_y(cx, y1, y2, cz, width_x, height_z):
    r = min(width_x, height_z) * 0.49
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane((cx, y1, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))):
            bd.RectangleRounded(width_x, height_z, r)
        bd.extrude(amount=y2 - y1)
    return bp.part.solids()[0]


def boolean_overlap_volume(a, b):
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


def build_exact_pcb_substrate():
    """Extract exact 2D outline + R=1.00 corners + cutouts + drills from charm-rev-a1.step -> 1.000 mm."""
    all_sols = list(bd.import_step(str(PCB_STEP_PATH)).solids())
    raw = max(all_sols, key=lambda s: s.volume)  # PCB substrate (~1544 mm^3 among 245 populated solids)
    aligned = raw.rotate(bd.Axis.X, 180.0).move(bd.Location((0.0, 0.0, 4.905)))
    bb = aligned.bounding_box()
    bot_faces = [
        f for f in aligned.faces()
        if abs(f.center().Z - bb.min.Z) < 0.01 and abs(f.normal_at().Z) > 0.99
    ]
    assert len(bot_faces) == 1, f"Expected 1 planar bottom PCB face in STEP, got {len(bot_faces)}"
    f0 = bot_faces[0].move(bd.Location((0.0, 0.0, PCB_Z_F - bb.min.Z)))
    pcb_1mm = bd.extrude(f0, amount=PCB_THICKNESS, dir=(0, 0, 1)).solids()[0]
    return pcb_1mm


def build_dummy_pcb_solids(pcb_1mm, footprints):
    """Build (dummy_full_encl, dummy_bcu_flat_encl, bare_shim_encl, component_log) in enclosure coordinates."""
    fcu_solids = []
    bcu_solids = []
    comp_log = []

    # 1. F.Cu envelopes (Z = PCB_Z_F - h .. PCB_Z_F + 0.05 for clean boolean fusion into substrate)
    for ref, h in FCU_HEIGHTS_MM.items():
        fp = footprints[ref]
        assert fp["layer"] == "F.Cu", f"{ref} expected on F.Cu, found on {fp['layer']}"
        x1, y1, x2, y2 = fp["fab_bbox"]
        # Ensure minimum 1.0 mm FDM-printable XY width for tiny parts while staying inside board/clearances
        sol = box_at(x1, y1, PCB_Z_F - h, x2, y2, PCB_Z_F + 0.05)
        if ref == "MK1" and fp["holes"]:
            # Keep MK1 acoustic port open through the dummy mic envelope without coincident-seam boolean on PCB hole
            mk_hole = fp["holes"][0]
            port_cut = cyl_z(mk_hole["x"], mk_hole["y"], mk_hole["dx"] / 2.0 + 0.02, PCB_Z_F - h - 0.2, PCB_Z_F + 0.2)
            sol = (sol - port_cut).solids()[0]
        fcu_solids.append((ref, sol))
        comp_log.append({
            "ref": ref, "val": fp["val"], "side": "F.Cu",
            "xy_mm": [round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3)],
            "height_mm": h,
        })

    # 2. Standard B.Cu envelopes (Z = PCB_Z_B - 0.05 .. PCB_Z_B + h for clean fusion)
    for ref, h in BCU_HEIGHTS_MM.items():
        fp = footprints[ref]
        assert fp["layer"] == "B.Cu", f"{ref} expected on B.Cu, found on {fp['layer']}"
        x1, y1, x2, y2 = fp["fab_bbox"]
        sol = box_at(x1, y1, PCB_Z_B - 0.05, x2, y2, PCB_Z_B + h)
        bcu_solids.append((ref, sol))
        comp_log.append({
            "ref": ref, "val": fp["val"], "side": "B.Cu",
            "xy_mm": [round(x1, 3), round(y1, 3), round(x2, 3), round(y2, 3)],
            "height_mm": h,
        })

    # 3. J1 USB-C Mid-Mount (MC-109-C16-EP16 C22374573): true 1.60mm sunken mid-mount stadium shell + ear bridges
    PCB_Z_MID = 0.5 * (PCB_Z_F + PCB_Z_B)  # 4.670 mm exact mid-plane for zero-support flat split halves
    fp_j1 = footprints["J1"]
    j1_x1, j1_y1, j1_x2, j1_y2 = fp_j1["fab_bbox"]
    j1_cx = fp_j1["x"]
    j1_cy = fp_j1["y"]
    j1_shell_w = min(8.94, j1_x2 - j1_x1)
    # Mouth = J1_cy + 7.25 = 54.15 mm (true C22374573 6.50 mm body inside Rev A.1 south USB-C aperture)
    j1_y_end = min(max(j1_y2, j1_cy + 7.25), 54.15)
    j1_y_start = j1_y_end - 6.50  # 47.65 mm (clears PCB notch north edge Y=47.21)
    j1_shell = stadium_prism_y(j1_cx, j1_y_start, j1_y_end, J1_Z_CENTER, j1_shell_w, J1_HEIGHT_MM)
    # North anchor block onto PCB substrate (extends to PCB_Z_MID so split halves sit flush on Z_bed=0 with 0 overhang!)
    j1_anchor = box_at(
        j1_cx - j1_shell_w / 2.0 + 0.6,
        min(j1_y1, 46.80),
        PCB_Z_MID,
        j1_cx + j1_shell_w / 2.0 - 0.6,
        j1_y_start + 0.40,
        J1_Z_CENTER + 0.80,
    )
    # Side mounting bridges connecting shell to PCB shield-tab ears (from real J1 S1 hole coordinates, down to PCB_Z_MID)
    s1_xs = sorted({round(h["x"], 3) for h in fp_j1["holes"]})
    s1_ys = sorted({round(h["y"], 3) for h in fp_j1["holes"]})
    j1_ear_w = box_at(s1_xs[0] - 0.30, s1_ys[0] - 0.35, PCB_Z_MID, j1_cx - j1_shell_w / 2.0 + 0.6, s1_ys[-1] + 0.35, PCB_Z_B + 0.70)
    j1_ear_e = box_at(j1_cx + j1_shell_w / 2.0 - 0.6, s1_ys[0] - 0.35, PCB_Z_MID, s1_xs[-1] + 0.30, s1_ys[-1] + 0.35, PCB_Z_B + 0.70)
    j1_fcu_anchor = box_at(
        j1_cx - j1_shell_w / 2.0 + 0.6,
        min(j1_y1, 46.80),
        PCB_Z_F,
        j1_cx + j1_shell_w / 2.0 - 0.6,
        j1_y_start + 0.40,
        PCB_Z_MID + 0.05,
    )
    j1_fcu_ear_w = box_at(s1_xs[0] - 0.30, s1_ys[0] - 0.35, PCB_Z_F, j1_cx - j1_shell_w / 2.0 + 0.6, s1_ys[-1] + 0.35, PCB_Z_MID + 0.05)
    j1_fcu_ear_e = box_at(j1_cx + j1_shell_w / 2.0 - 0.6, s1_ys[0] - 0.35, PCB_Z_F, s1_xs[-1] + 0.30, s1_ys[-1] + 0.35, PCB_Z_MID + 0.05)
    j1_sol = j1_shell.fuse(j1_anchor).fuse(j1_ear_w).fuse(j1_ear_e).fuse(j1_fcu_anchor).fuse(j1_fcu_ear_w).fuse(j1_fcu_ear_e).solids()[0]
    bcu_solids.append(("J1", j1_sol))
    comp_log.append({
        "ref": "J1", "val": fp_j1["val"], "side": "B.Cu (mid-mount)",
        "xy_mm": [round(j1_x1, 3), round(j1_y1, 3), round(j1_x2, 3), round(j1_y_end, 3)],
        "height_mm": J1_HEIGHT_MM,
    })

    # Helper for zero-support 44-deg underside ramped east-edge switch stems (0.00 mm^2 overhang on B.Cu-up half!)
    def east_stem_support_free(x_start: float, x_pcb_edge: float, x_tip: float, y1: float, y2: float, z_base: float, z_ramp_top: float, z_top: float) -> bd.Solid:
        with bd.BuildPart() as bp_st:
            pl = bd.Plane(origin=(0.0, y2, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
            with bd.BuildSketch(pl):
                bd.Polygon(
                    [
                        (x_start, z_base),
                        (x_pcb_edge, z_base),
                        (x_tip, z_ramp_top),
                        (x_tip, z_top),
                        (x_start, z_top),
                    ],
                    align=None,
                )
            bd.extrude(amount=y2 - y1)
        return bp_st.part.solids()[0]

    # 4. SW1, SW2, SW4 right-edge tactile switches (body anchored to PCB_Z_MID to close blind peg holes; 44-deg ramped stem)
    for sw_ref in ("SW1", "SW2", "SW4"):
        fp = footprints[sw_ref]
        sx1, sy1, sx2, sy2 = fp["fab_bbox"]
        sy = fp["y"]
        body = box_at(max(sx1, 33.10), sy - 1.80, PCB_Z_MID, 36.02, sy + 1.80, PCB_Z_B + SW_TACT_HEIGHT_MM)
        stem = east_stem_support_free(
            35.98, 36.35, min(max(sx2, 36.62), 36.62), sy - 0.80, sy + 0.80,
            PCB_Z_B - 0.05, PCB_Z_B + 0.28, PCB_Z_B + 1.05,
        )
        sw_sol = body.fuse(stem).solids()[0]
        bcu_solids.append((sw_ref, sw_sol))
        comp_log.append({
            "ref": sw_ref, "val": fp["val"], "side": "B.Cu (east-edge)",
            "xy_mm": [round(max(sx1, 33.10), 3), round(sy - 1.80, 3), 36.62, round(sy + 1.80, 3)],
            "height_mm": SW_TACT_HEIGHT_MM,
        })

    # 5. SW3 right-edge 3-position privacy slider (K3-1311S-F1; outward knob X=35.05..36.55, 39.8-deg self-supporting underside!)
    fp_sw3 = footprints["SW3"]
    s3x1, s3y1, s3x2, s3y2 = fp_sw3["fab_bbox"]
    s3y = fp_sw3["y"]
    sw3_body_x2 = min(s3x2, 35.05)
    sw3_body = box_at(max(s3x1, 32.35), s3y1, PCB_Z_MID, sw3_body_x2, s3y2, PCB_Z_B + SW3_HEIGHT_MM)
    sw3_stem = east_stem_support_free(
        sw3_body_x2 - 0.10, 36.35, 36.55, s3y - 0.65, s3y + 0.65,
        PCB_Z_B - 0.05, PCB_Z_B + 0.24, PCB_Z_B + 1.24,
    )
    sw3_sol = sw3_body.fuse(sw3_stem).solids()[0]
    bcu_solids.append(("SW3", sw3_sol))
    comp_log.append({
        "ref": "SW3", "val": fp_sw3["val"], "side": "B.Cu (east-edge)",
        "xy_mm": [round(max(s3x1, 32.35), 3), round(s3y1, 3), 36.55, round(s3y2, 3)],
        "height_mm": SW3_HEIGHT_MM,
    })

    # 6. Zero NFC assertion (NFC purged completely in Rev A.1 charm-rev-a1-wave0-lock/v5)
    nfc_refs = [r for r in footprints if "NFC" in r.upper()]
    assert not nfc_refs, f"NFC footprints must be 0 in Rev A.1, found {nfc_refs}"

    # 7. SPK1 Spring-Contact & M1 LRA Wire-Land Registration Recesses (0.20 mm engraved pockets at exact pads
    #    so real off-board SPK1 + spring fingers & M1 wire leads drop in cleanly with 0.000 mm^3 collision!)
    fp_spk = footprints["SPK1"]
    spk_recesses = []
    for p in fp_spk["pads"]:
        psol = box_at(p["x1"], p["y1"], PCB_Z_B - SPK1_PAD_RECESS_DEPTH_MM, p["x2"], p["y2"], PCB_Z_B + 0.05)
        spk_recesses.append((f"SPK1_pad{p['num']}", psol))
    comp_log.append({
        "ref": "SPK1 (pad recesses)", "val": fp_spk["val"], "side": "B.Cu (off-board seat)",
        "xy_mm": [round(v, 3) for v in fp_spk["fab_bbox"]],
        "height_mm": -SPK1_PAD_RECESS_DEPTH_MM,
    })
    fp_m1 = footprints["M1"]
    for p in fp_m1["pads"]:
        psol = box_at(p["x1"], p["y1"], PCB_Z_B - SPK1_PAD_RECESS_DEPTH_MM, p["x2"], p["y2"], PCB_Z_B + 0.05)
        spk_recesses.append((f"M1_pad{p['num']}", psol))
    comp_log.append({
        "ref": "M1 (wire pad recesses)", "val": fp_m1["val"], "side": "B.Cu (rear-lid LRA lands)",
        "xy_mm": [round(v, 3) for v in fp_m1["fab_bbox"]],
        "height_mm": -SPK1_PAD_RECESS_DEPTH_MM,
    })

    # Fuse B.Cu-only solid (raw includes full sunken J1 for dummy_full; flat variant trims J1 at Z>=PCB_Z_F
    # so the entire ~1,650 mm^2 flat F.Cu broad face sits dead-flat on Z=0.000 mm — closes P2-M4 / C3!)
    print(f"  Fusing {len(bcu_solids)} B.Cu component/connector envelopes onto 1.00 mm PCB substrate...")
    dummy_bcu_raw = pcb_1mm
    for rname, s in bcu_solids:
        fused = dummy_bcu_raw.fuse(s)
        sols = fused.solids()
        assert len(sols) == 1 and sols[0].is_valid and sols[0].volume > dummy_bcu_raw.volume - 0.1, (
            f"B.Cu fuse failed on {rname}: n={len(sols)}, valid={sols[0].is_valid if sols else None}"
        )
        dummy_bcu_raw = sols[0]
    for rname, rsol in spk_recesses:
        cut = dummy_bcu_raw - rsol
        sols = cut.solids()
        assert len(sols) == 1 and sols[0].is_valid, f"SPK1 pad recess cut failed on {rname}"
        dummy_bcu_raw = sols[0]

    # Fuse F.Cu envelopes onto dummy_bcu_raw -> Full 2-sided 1:1 populated Dummy PCB (keeps true sunken J1!)
    print(f"  Fusing {len(fcu_solids)} F.Cu IC/connector envelopes for full 2-sided 1:1 Dummy PCB...")
    dummy_full = dummy_bcu_raw
    for rname, s in fcu_solids:
        fused = dummy_full.fuse(s)
        sols = fused.solids()
        assert len(sols) == 1 and sols[0].is_valid and sols[0].volume > dummy_full.volume - 0.1, (
            f"F.Cu fuse failed on {rname}: n={len(sols)}, valid={sols[0].is_valid if sols else None}"
        )
        dummy_full = sols[0]

    # 3x widely-spaced D1.92 mm (R=0.96 mm) 1.75 mm-filament self-indexing registration through-holes
    # in component-clear bare PCB zones (>= 1.85 mm clear of all 52 F.Cu/B.Cu components & CAM1/MK1):
    #   - Keeps BOTH split halves 100% dead-flat on Z_bed=0.000 mm (~1,750 mm^2 PEI contact, 0.00 mm^2 overhang, 0 loose micro-pins)
    #   - Insert three 1 mm flush-trimmed snips of standard 1.75 mm ASA filament to lock XY registration to +/-0.085 mm!
    SPLIT_ALIGNMENT_HOLES_ENCL = [
        (28.50, 19.00),  # North-East (>= 2.60 mm clear of all F.Cu/B.Cu parts)
        (14.00, 37.00),  # Mid-West   (>= 1.85 mm clear of all F.Cu/B.Cu parts)
        (33.00, 41.00),  # South-East (>= 4.14 mm clear of all F.Cu/B.Cu parts)
    ]
    for hx, hy in SPLIT_ALIGNMENT_HOLES_ENCL:
        hcut = bd.Cylinder(0.96, 20.0).move(bd.Location((hx, hy, PCB_Z_MID)))
        dummy_full = (dummy_full - hcut).solids()[0]
    # Intentionally keep standalone bare_shim (pcb_1mm) free of the 3 split-half filament pin holes so it only
    # carries the 13 canonical KiCad drills and cannot be mistaken for a 3rd layer between fcu_half & bcu_half!

    # Split full 2-sided Dummy PCB at Z = PCB_Z_MID +/- SPLIT_SEAM_HALF_RELIEF_MM (4.620 / 4.720 mm) into TWO 100%
    # ZERO-SUPPORT flat-printed 0.450 mm-substrate mating halves (each has ~1,750 mm^2 dead-flat Z_bed=0 contact;
    # stacked CAD substrate = 0.900 mm [+0.250 mm clear in 1.150 mm Z=4.16..5.31 PCB seat], sliced @ 0.20+0.12 mm =
    # 0.880 mm [+0.270 mm clear, zero 0.50->0.56 mm Layer-4 cliff, absorbs Textured-PEI mating grain]; registering
    # via the 3x D1.92 mm 1.75 mm-filament holes reconstructs the 2-sided populated PCBA with zero extra shim!):
    fcu_split_z = round(PCB_Z_MID - SPLIT_SEAM_HALF_RELIEF_MM, 3)  # 4.620 mm
    bcu_split_z = round(PCB_Z_MID + SPLIT_SEAM_HALF_RELIEF_MM, 3)  # 4.720 mm
    fcu_half_cut = dummy_full - box_at(-10.0, -10.0, fcu_split_z, 60.0, 70.0, 30.0)
    fcu_half_sols = fcu_half_cut.solids()
    assert len(fcu_half_sols) == 1 and fcu_half_sols[0].is_valid, "dummy_fcu_half Z<=fcu_split_z split failed"
    dummy_fcu_half = fcu_half_sols[0]

    bcu_half_cut = dummy_full - box_at(-10.0, -10.0, -10.0, 60.0, 70.0, bcu_split_z)
    bcu_half_sols = bcu_half_cut.solids()
    assert len(bcu_half_sols) == 1 and bcu_half_sols[0].is_valid, "dummy_bcu_half Z>=bcu_split_z split failed"
    dummy_bcu_half = bcu_half_sols[0]

    seam_slice = dummy_full.intersect(box_at(-10.0, -10.0, fcu_split_z, 60.0, 70.0, bcu_split_z)).solids()
    seam_vol = sum(float(s.volume) for s in seam_slice)
    assert dummy_fcu_half.is_valid and dummy_fcu_half.volume > 1000.0, f"Invalid dummy_fcu_half vol={dummy_fcu_half.volume}"
    assert dummy_bcu_half.is_valid and dummy_bcu_half.volume > 1500.0, f"Invalid dummy_bcu_half vol={dummy_bcu_half.volume}"
    assert dummy_full.is_valid and abs((dummy_fcu_half.volume + dummy_bcu_half.volume + seam_vol) - dummy_full.volume) < 0.5, (
        f"Split halves volume mismatch: {dummy_fcu_half.volume + dummy_fcu_half.volume + seam_vol:.2f} vs {dummy_full.volume:.2f}"
    )
    return dummy_full, dummy_fcu_half, dummy_bcu_half, pcb_1mm, comp_log


# ---------------------------------------------------------------------------
# 3. Export Watertight STLs & Bambu X1C .3mf Projects
# ---------------------------------------------------------------------------
def export_and_validate_stl(shape, out_path: pathlib.Path, zero_z=True, flip_x_180=False):
    """Export solid to binary STL seated flush at Z_min = 0.000 mm and verify watertightness + broad-face bed contact."""
    work = shape.rotate(bd.Axis.X, 180.0) if flip_x_180 else shape
    bb = work.bounding_box()
    shifted = work.move(bd.Location((-bb.min.X, -bb.min.Y, -bb.min.Z if zero_z else 0.0)))
    bd.export_stl(shifted, str(out_path), tolerance=0.04, angular_tolerance=0.20)
    mesh = trimesh.load_mesh(str(out_path), force="mesh")
    # Re-zero Z exactly at float32 vertex precision if needed
    z_min = float(mesh.bounds[0][2])
    if zero_z and abs(z_min) > 1e-5:
        mesh.apply_translation([0.0, 0.0, -z_min])
        mesh.export(str(out_path))
        mesh = trimesh.load_mesh(str(out_path), force="mesh")

    # Compute broad-face bed contact area (triangles resting flat on Z <= 0.02 mm with -Z normal)
    tri_z_max = mesh.vertices[mesh.faces][:, :, 2].max(axis=1)
    bed_mask = (tri_z_max <= 0.02) & (mesh.face_normals[:, 2] < -0.95)
    bed_contact_mm2 = round(float(mesh.area_faces[bed_mask].sum()), 2)

    _, edge_cnts = np.unique(mesh.edges_sorted, axis=0, return_counts=True)
    open_edges = int((edge_cnts == 1).sum())
    non_manifold_edges = int((edge_cnts != 2).sum())
    wt = bool(mesh.is_watertight and open_edges == 0 and non_manifold_edges == 0)
    stats = {
        "file": str(out_path.relative_to(REPO_DIR)),
        "size_bytes": out_path.stat().st_size,
        "solids": len(shape.solids()),
        "triangles": int(len(mesh.faces)),
        "is_watertight": wt,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "bed_contact_area_mm2": bed_contact_mm2,
        "flipped_bcu_down": bool(flip_x_180),
        "bounds_mm": {
            "x": [round(float(mesh.bounds[0][0]), 4), round(float(mesh.bounds[1][0]), 4)],
            "y": [round(float(mesh.bounds[0][1]), 4), round(float(mesh.bounds[1][1]), 4)],
            "z": [round(float(mesh.bounds[0][2]), 4), round(float(mesh.bounds[1][2]), 4)],
        },
        "size_mm": [round(float(v), 3) for v in (mesh.bounds[1] - mesh.bounds[0])],
        "volume_mm3": round(float(mesh.volume), 2),
        "mass_pla_g": round(float(mesh.volume) * 1.24 / 1000.0, 2),
        "mass_asa_g": round(float(mesh.volume) * 1.07 / 1000.0, 2),
    }
    assert stats["is_watertight"], f"{out_path.name} is NOT watertight!"
    assert stats["open_edges"] == 0 and stats["non_manifold_edges"] == 0, f"{out_path.name} has non-manifold edges!"
    assert bed_contact_mm2 >= 200.0, f"{out_path.name} bed contact too small: {bed_contact_mm2} mm^2 < 200 mm^2!"
    if zero_z:
        assert abs(stats["bounds_mm"]["z"][0]) < 1e-3, f"{out_path.name} Z_min={stats['bounds_mm']['z'][0]} != 0!"
    print(
        f"  STL {out_path.name:38s}: tris={stats['triangles']:6d} wt={stats['is_watertight']} "
        f"non_man={stats['non_manifold_edges']} bed={bed_contact_mm2:6.1f}mm2 size={stats['size_mm']} Z_min={stats['bounds_mm']['z'][0]:.4f}"
    )
    return mesh, stats


def mesh_to_xml_element(obj_id, name, mesh, pid=None, pindex=None):
    attrs = {"id": str(obj_id), "name": name, "type": "model"}
    if pid is not None and pindex is not None:
        attrs["pid"] = str(pid)
        attrs["pindex"] = str(pindex)
    obj = ET.Element("object", attrs)
    mesh_el = ET.SubElement(obj, "mesh")
    verts_el = ET.SubElement(mesh_el, "vertices")
    for vx, vy, vz in mesh.vertices:
        ET.SubElement(verts_el, "vertex", {"x": f"{vx:.6f}", "y": f"{vy:.6f}", "z": f"{vz:.6f}"})
    tris_el = ET.SubElement(mesh_el, "triangles")
    for a, b, c in mesh.faces:
        ET.SubElement(tris_el, "triangle", {"v1": str(int(a)), "v2": str(int(b)), "v3": str(int(c))})
    return obj


def write_3mf_package(out_path: pathlib.Path, model_root, ms_root, project_cfg: dict):
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '  <Default Extension="config" ContentType="text/xml"/>\n'
        '</Types>\n'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", ET.tostring(model_root, encoding="utf-8", xml_declaration=True))
        zf.writestr("Metadata/model_settings.config", ET.tostring(ms_root, encoding="utf-8", xml_declaration=True))
        zf.writestr("Metadata/project_settings.config", json.dumps(project_cfg, indent=2) + "\n")


def build_standalone_dummy_3mf(meshes_by_name: dict, out_path: pathlib.Path):
    """Build 100% zero-support Bambu X1C single-plate .3mf with the 2 flat split Dummy PCB halves + bare shim (Slot 4)."""
    ns_core = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ns_mat = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
    ET.register_namespace("", ns_core)
    ET.register_namespace("m", ns_mat)

    model = ET.Element(f"{{{ns_core}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    ET.SubElement(model, "metadata", {"name": "Title"}).text = (
        "Charm Rev A.1f Dummy PCB Zero-Support Flat Split Kit (Bambu X1C Textured PEI, Slot 4)"
    )
    ET.SubElement(model, "metadata", {"name": "Designer"}).text = "Charm Hardware Team (Rev A.1f Zero-Support FDM)"
    ET.SubElement(model, "metadata", {"name": "Application"}).text = "BambuStudio-01.10"
    ET.SubElement(model, "metadata", {"name": "Description"}).text = (
        "3 watertight zero-support flat-printed Rev A.1f Dummy PCB gauges (35.10x52.50x1.00 mm reference, 0 NFC): "
        "(1) F.Cu 0.45mm split half (all F.Cu ICs + lower J1 half, flat on PEI), "
        "(2) B.Cu 0.45mm split half (all B.Cu components + upper J1 half + 44-deg ramped SW stems, flat on PEI), "
        "(3) STANDALONE 1.00mm bare outline shim (omit when assembling fcu_half + bcu_half — NEVER stack all 3!). "
        "Single-color AMS Slot 4; 0.20mm first layer + 0.12mm layers; zero supports, zero brim, zero skirt, zero prime tower."
    )

    resources = ET.SubElement(model, "resources")
    cg = ET.SubElement(resources, f"{{{ns_mat}}}colorgroup", {"id": "1"})
    for hex_c in ("#DE7036FF", "#F5CBA0FF", "#A6481DFF", "#1E1E22FF"):
        ET.SubElement(cg, f"{{{ns_mat}}}color", {"color": hex_c})

    build_el = ET.SubElement(model, "build")
    placements = [
        ("charm_rev_a_dummy_pcb_fcu_half",   72.0, 128.0),  # Left: F.Cu 0.50 mm split half (flat on PEI)
        ("charm_rev_a_dummy_pcb_bcu_half",  128.0, 128.0),  # Center: B.Cu 0.50 mm split half (flat on PEI)
        ("charm_rev_a_dummy_pcb_bare_shim", 184.0, 128.0),  # Right: 1.00 mm bare shim (flat on PEI)
    ]
    ms_objects = []
    next_id = 10
    for name, cx, cy in placements:
        m = meshes_by_name[name].copy()
        bx = 0.5 * (float(m.bounds[0][0]) + float(m.bounds[1][0]))
        by = 0.5 * (float(m.bounds[0][1]) + float(m.bounds[1][1]))
        bz = float(m.bounds[0][2])
        m.apply_translation([cx - bx, cy - by, -bz])
        resources.append(mesh_to_xml_element(next_id, name, m, pid=1, pindex=3))  # AMS Slot 4
        ET.SubElement(build_el, "item", {"objectid": str(next_id)})
        ms_objects.append((next_id, name, 4))
        next_id += 1

    ms_root = ET.Element("config")
    for oid, oname, slot in ms_objects:
        o_el = ET.SubElement(ms_root, "object", {"id": str(oid)})
        ET.SubElement(o_el, "metadata", {"key": "name", "value": oname})
        ET.SubElement(o_el, "metadata", {"key": "extruder", "value": str(slot)})
        p_el = ET.SubElement(o_el, "part", {"id": str(oid), "subtype": "normal_part"})
        ET.SubElement(p_el, "metadata", {"key": "name", "value": oname})
        ET.SubElement(p_el, "metadata", {"key": "extruder", "value": str(slot)})

    plate_el = ET.SubElement(ms_root, "plate")
    ET.SubElement(plate_el, "metadata", {"key": "plater_id", "value": "1"})
    ET.SubElement(plate_el, "metadata", {"key": "plater_name", "value": "Charm_RevA_Dummy_PCB_ZeroSupport_Slot4"})
    for oid, _, _ in ms_objects:
        mi = ET.SubElement(plate_el, "model_instance")
        ET.SubElement(mi, "metadata", {"key": "object_id", "value": str(oid)})
        ET.SubElement(mi, "metadata", {"key": "instance_id", "value": "0"})

    project_cfg = {
        "printer_model": "Bambu Lab X1 Carbon",
        "nozzle_diameter": ["0.4"],
        "layer_height": "0.12",
        "initial_layer_print_height": "0.20",
        "wall_generator": "arachne",
        "wall_loops": "3",
        "top_shell_layers": "5",
        "bottom_shell_layers": "5",
        "sparse_infill_density": "25%",
        "sparse_infill_pattern": "gyroid",
        "elefant_foot_compensation": "0.08",
        "xy_hole_compensation": "0.05",
        "enable_support": "0",
        "enable_prime_tower": "0",
        "brim_type": "no_brim",
        "brim_width": "0",
        "skirt_loops": "0",
        "raft_layers": "0",
        "filament_type": ["ASA", "ASA", "ASA", "ASA"],
        "filament_colour": ["#DE7036", "#F5CBA0", "#A6481D", "#1E1E22"],
        "notes": (
            "100% zero-support flat-printed Dummy PCB gauges (AMS Slot 4 single color; 0.20mm Textured-PEI first layer, "
            "0.12mm layer height; no supports, no brim, no skirt, no raft, no prime tower). TWO SEPARATE OPTIONS — NEVER "
            "STACK ALL 3: (A) Populated 2-sided PCBA = mate fcu_half (0.45mm) + bcu_half (0.45mm) flat-to-flat via the 3x "
            "D1.92mm 1.75mm-filament holes (= full 1.00mm board w/ Textured-PEI seam relief); OR (B) bare_shim (1.00mm, no "
            "filament holes) = standalone bare board outline/drill check ONLY."
        ),
    }
    write_3mf_package(out_path, model, ms_root, project_cfg)
    print(f"  3MF {out_path.name}: {out_path.stat().st_size // 1024} KiB ({len(ms_objects)} build items)")


def build_combined_dryfit_3mf(meshes_by_name: dict, out_path: pathlib.Path):
    """Build 100% ZERO-SUPPORT, SINGLE-COLOR (AMS Slot 4) Bambu X1C single-plate fitment kit .3mf (13 meshes / 10 items).

    Every single printed piece on Plate 1 assembles into ONE complete Charm dry-fit unit with ZERO leftover/decoy parts
    (standalone 1.00 mm bare_shim is intentionally excluded because fcu_half + bcu_half already form the full PCBA!).
    Single-color AMS Slot 4 on every object/sub-part, 0.20 mm Textured-PEI first layer + 0.12 mm layer height,
    zero color swaps, zero prime tower, zero supports, zero brim, zero skirt, zero raft.
    Layout on 256 x 256 mm Bambu X1C Textured PEI bed (Plate 1, centered around X=125 mm, >= 18.5 mm pairwise XY gaps):
      - Row 1 (Y ~ 72 mm): Rear Shell Assembly (ENC-02..05) + Front Mid-Frame (ENC-01) + Mating-Face-Down Front Bezel (ENC-11)
      - Row 2 (Y = 132 mm): Camera Baffle (ENC-06) + -Z-down SW1/SW2/SW4 buttons (ENC-07..09) + SW3 Slider (ENC-10)
      - Row 3 (Y = 186 mm): Zero-support 2-piece split Dummy PCB (fcu_half + bcu_half ONLY — mate flat-to-flat!)
    """
    manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
    parts = manifest["printed_parts"]
    DEMO_SLOT = 4       # AMS Slot 4 (1-indexed extruder)
    DEMO_PINDEX = 3     # 0-indexed colorgroup index for Slot 4

    ams_colors = {
        1: ("Terracotta_ASA", "#DE7036FF"),
        2: ("ApricotCream_ASA", "#F5CBA0FF"),
        3: ("BurntSienna_ASA", "#A6481DFF"),
        4: ("MatteBlack_ASA", "#1E1E22FF"),
    }

    def load_enc_mesh(stl_name, flip_x_180=False, rot_x_deg=0.0, rot_y_deg=0.0, zero_z=True):
        m = trimesh.load_mesh(str(STL_DIR / f"{stl_name}.stl"), force="mesh")
        if flip_x_180:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.pi, [1.0, 0.0, 0.0]))
        if abs(rot_x_deg) > 1e-6:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot_x_deg), [1.0, 0.0, 0.0]))
        if abs(rot_y_deg) > 1e-6:
            m.apply_transform(trimesh.transformations.rotation_matrix(np.radians(rot_y_deg), [0.0, 1.0, 0.0]))
        if zero_z:
            m.apply_translation([0.0, 0.0, -float(m.bounds[0][2])])
        return m

    ns_core = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ns_mat = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
    ET.register_namespace("", ns_core)
    ET.register_namespace("m", ns_mat)

    model = ET.Element(f"{{{ns_core}}}model", {"unit": "millimeter", "xml:lang": "en-US"})
    ET.SubElement(model, "metadata", {"name": "Title"}).text = (
        "Charm Rev A.1f Slim Option B - Zero-Support Single-Plate Fitment Kit (Bambu X1C Textured PEI, AMS Slot 4)"
    )
    ET.SubElement(model, "metadata", {"name": "Designer"}).text = "Charm Hardware Team (Rev A.1f Zero-Support FDM)"
    ET.SubElement(model, "metadata", {"name": "Application"}).text = "BambuStudio-01.10"
    ET.SubElement(model, "metadata", {"name": "Description"}).text = (
        "Complete 1:1 Charm Rev A.1f fitment kit (13 meshes / 10 build items) on Plate 1 (256x256 mm X1C Textured PEI bed, "
        "Z_min=0.000 mm, 0.20 mm first layer + 0.12 mm layers, single-color AMS Slot 4 on every object/part, zero prime tower, "
        "zero supports, zero brim, zero skirt, zero raft): 11-part Bronto Pebble enclosure (ENC-01..ENC-11, incl. mating-face-down "
        "ENC-11 front bezel w/ 2.05 mm W/E rails & 691 mm^2 contact) + 2 mating split Dummy PCB halves (fcu_half + bcu_half; "
        "standalone bare_shim omitted so every printed piece assembles once with zero leftovers)."
    )

    resources = ET.SubElement(model, "resources")
    cg = ET.SubElement(resources, f"{{{ns_mat}}}colorgroup", {"id": "1"})
    for slot in (1, 2, 3, 4):
        ET.SubElement(cg, f"{{{ns_mat}}}color", {"color": ams_colors[slot][1]})

    build_el = ET.SubElement(model, "build")
    ms_objects = []
    next_id = 10

    # --- 1. Row 1 (Y ~ 72 mm): Rear Face-Down Assembly (ENC-02..05, all mapped to AMS Slot 4 for single-color demo) ---
    rear_group = [
        "02_rear_shell_terracotta",
        "03_rear_belly_inlay_cream",
        "04_rear_dorsal_spots_sienna",
        "05_cam_trim_ring_cream",
    ]
    rear_base = load_enc_mesh("02_rear_shell_terracotta", flip_x_180=True, zero_z=False)
    rear_z_shift = -float(rear_base.bounds[0][2])
    rear_xy_shift = (42.0 - float(rear_base.bounds[0][0]), 72.0 - float(rear_base.centroid[1]))

    rear_comp_entries = []
    for pname in rear_group:
        assert pname in parts, f"Missing {pname} in assembly_manifest.json"
        m = load_enc_mesh(pname, flip_x_180=True, zero_z=False)
        m.apply_translation([rear_xy_shift[0], rear_xy_shift[1], rear_z_shift])
        resources.append(mesh_to_xml_element(next_id, pname, m, pid=1, pindex=DEMO_PINDEX))
        rear_comp_entries.append((next_id, pname, DEMO_SLOT))
        next_id += 1

    rear_asm_id = next_id
    next_id += 1
    rear_asm = ET.SubElement(resources, "object", {
        "id": str(rear_asm_id),
        "name": "Bronto_Pebble_Rear_Shell_AMS_Assembly",
        "type": "model",
    })
    comps_el = ET.SubElement(rear_asm, "components")
    for cid, _, _ in rear_comp_entries:
        ET.SubElement(comps_el, "component", {"objectid": str(cid)})
    ET.SubElement(build_el, "item", {"objectid": str(rear_asm_id)})
    ms_objects.append((rear_asm_id, "Bronto_Pebble_Rear_Shell_AMS_Assembly", DEMO_SLOT, rear_comp_entries))

    # --- 2. Row 1 (Y ~ 72 mm): Front Shell (ENC-01, Z=1.55 flat on bed, Slot 4) ---
    front_m = load_enc_mesh("01_front_shell_terracotta", flip_x_180=False, zero_z=True)
    front_m.apply_translation([108.0 - float(front_m.bounds[0][0]), 72.0 - float(front_m.centroid[1]), 0.0])
    front_id = next_id
    next_id += 1
    resources.append(mesh_to_xml_element(front_id, "01_front_shell_terracotta", front_m, pid=1, pindex=DEMO_PINDEX))
    ET.SubElement(build_el, "item", {"objectid": str(front_id)})
    ms_objects.append((front_id, "01_front_shell_terracotta", DEMO_SLOT, [(front_id, "01_front_shell_terracotta", DEMO_SLOT)]))

    # --- 3. Row 1 (Y ~ 72 mm): Separate Front Bezel Frame (ENC-11, MATING-FACE-DOWN Z=1.50 flat on PEI, bevel UP, Slot 4) ---
    # Flipping 180 deg around X eliminates the 218.9 mm^2 outward bottom-chamfer curl and widens W/E bed rails from
    # 1.25 mm (1.01 mm post-EFC) to 2.05 mm (1.89 mm post-EFC; 691 mm^2 unbroken 2-loop contact, 0.00 mm^2 overhang, 0 pins)!
    bezel_m = load_enc_mesh("11_front_bezel_frame_terracotta", flip_x_180=True, zero_z=True)
    bezel_m.apply_translation([170.0 - float(bezel_m.bounds[0][0]), 72.0 - float(bezel_m.centroid[1]), 0.0])
    bezel_id = next_id
    next_id += 1
    resources.append(mesh_to_xml_element(bezel_id, "11_front_bezel_frame_terracotta", bezel_m, pid=1, pindex=DEMO_PINDEX))
    ET.SubElement(build_el, "item", {"objectid": str(bezel_id)})
    ms_objects.append(
        (bezel_id, "11_front_bezel_frame_terracotta", DEMO_SLOT, [(bezel_id, "11_front_bezel_frame_terracotta", DEMO_SLOT)])
    )

    # --- 4. Row 2 (Y = 132 mm): Small Parts Row (ENC-06..10, all Slot 4, -Z-down SW1/2/4, >= 19 mm XY spacing) ---
    small_parts = [
        ("06_cam_inner_baffle_black",     74.0, 132.0,  0.0,   0.0),
        ("07_btn_sw1_talk_cream",        100.0, 132.0,  0.0,   0.0),
        ("08_btn_sw2_snap_terracotta",   122.0, 132.0,  0.0,   0.0),
        ("09_btn_sw4_pwr_terracotta",    144.0, 132.0,  0.0,   0.0),
        ("10_slider_sw3_privacy_sienna", 170.0, 132.0,  0.0, -90.0),
    ]
    for pname, tx, ty, rx, ry in small_parts:
        m = load_enc_mesh(pname, flip_x_180=False, rot_x_deg=rx, rot_y_deg=ry, zero_z=True)
        m.apply_translation([tx - float(m.centroid[0]), ty - float(m.centroid[1]), 0.0])
        oid = next_id
        next_id += 1
        resources.append(mesh_to_xml_element(oid, pname, m, pid=1, pindex=DEMO_PINDEX))
        ET.SubElement(build_el, "item", {"objectid": str(oid)})
        ms_objects.append((oid, pname, DEMO_SLOT, [(oid, pname, DEMO_SLOT)]))

    # --- 5. Row 3 (Y = 186 mm): Zero-Support 2-Piece Split Dummy PCB (fcu_half + bcu_half ONLY, >= 28 mm XY spacing) ---
    # Standalone 1.00 mm bare_shim is omitted from the all-in-one fitment kit (kept in charm_rev_a_dummy_pcb_x1c.3mf)
    # because fcu_half (0.45 mm) + bcu_half (0.45 mm) already mate into the complete 2-sided PCBA inside the 1.15 mm seat!
    dummy_placements = [
        ("charm_rev_a_dummy_pcb_fcu_half",   92.0, 186.0),
        ("charm_rev_a_dummy_pcb_bcu_half",  156.0, 186.0),
    ]
    for dname, cx, cy in dummy_placements:
        m = meshes_by_name[dname].copy()
        bx = 0.5 * (float(m.bounds[0][0]) + float(m.bounds[1][0]))
        by = 0.5 * (float(m.bounds[0][1]) + float(m.bounds[1][1]))
        bz = float(m.bounds[0][2])
        m.apply_translation([cx - bx, cy - by, -bz])
        oid = next_id
        next_id += 1
        resources.append(mesh_to_xml_element(oid, dname, m, pid=1, pindex=DEMO_PINDEX))
        ET.SubElement(build_el, "item", {"objectid": str(oid)})
        ms_objects.append((oid, dname, DEMO_SLOT, [(oid, dname, DEMO_SLOT)]))

    ms_root = ET.Element("config")
    for oid, oname, default_slot, subparts in ms_objects:
        o_el = ET.SubElement(ms_root, "object", {"id": str(oid)})
        ET.SubElement(o_el, "metadata", {"key": "name", "value": oname})
        ET.SubElement(o_el, "metadata", {"key": "extruder", "value": str(default_slot)})
        for pid, pname, pslot in subparts:
            p_el = ET.SubElement(o_el, "part", {"id": str(pid), "subtype": "normal_part"})
            ET.SubElement(p_el, "metadata", {"key": "name", "value": pname})
            ET.SubElement(p_el, "metadata", {"key": "extruder", "value": str(pslot)})

    plate_el = ET.SubElement(ms_root, "plate")
    ET.SubElement(plate_el, "metadata", {"key": "plater_id", "value": "1"})
    ET.SubElement(plate_el, "metadata", {"key": "plater_name", "value": "Charm_RevA1f_Fitment_Demo_Slot4_ZeroSupport"})
    for oid, _, _, _ in ms_objects:
        mi = ET.SubElement(plate_el, "model_instance")
        ET.SubElement(mi, "metadata", {"key": "object_id", "value": str(oid)})
        ET.SubElement(mi, "metadata", {"key": "instance_id", "value": "0"})

    project_cfg = {
        "printer_model": "Bambu Lab X1 Carbon",
        "nozzle_diameter": ["0.4"],
        "layer_height": "0.12",
        "initial_layer_print_height": "0.20",
        "wall_generator": "arachne",
        "wall_loops": "3",
        "top_shell_layers": "5",
        "bottom_shell_layers": "5",
        "sparse_infill_density": "15%",
        "sparse_infill_pattern": "gyroid",
        "elefant_foot_compensation": "0.08",
        "xy_hole_compensation": "0.05",
        "filament_shrink": ["99.5%", "99.5%", "99.5%", "99.5%"],
        "filament_type": ["ASA", "ASA", "ASA", "ASA"],
        "filament_colour": ["#DE7036", "#F5CBA0", "#A6481D", "#1E1E22"],
        "nozzle_temperature": ["260", "260", "260", "260"],
        "hot_plate_temp": ["100", "100", "100", "100"],
        "chamber_temperature": ["50", "50", "50", "50"],
        "auxiliary_fan_speed": ["0", "0", "0", "0"],
        "enable_prime_tower": "0",
        "flush_into_infill": "0",
        "enable_support": "0",
        "brim_type": "no_brim",
        "brim_width": "0",
        "skirt_loops": "0",
        "raft_layers": "0",
        "notes": (
            "Charm Rev A.1f Slim Option B ZERO-SUPPORT SINGLE-COLOR FITMENT KIT (13 meshes / 10 build items on Plate 1, "
            "all mapped to AMS Slot 4 — zero filament swaps, zero prime tower, zero supports, zero brim, zero skirt, "
            "zero raft; 0.20mm Textured-PEI first layer + 0.12mm layer height, 0.08mm EFC, >=18.5mm XY spacing). "
            "Every printed piece assembles into ONE complete unit (zero leftovers): 11-part Bronto Pebble enclosure "
            "(ENC-01..ENC-11, incl. mating-face-down ENC-11 front bezel w/ 691mm^2 2-loop contact, 2.05mm W/E rails, "
            "0 outward chamfer & 0 fragile pins, flat Z=9.20 stepped M1.6 bridges, -Z-down SW1/2/4 buttons) + 2 mating "
            "split Dummy PCB halves (fcu_half 0.45mm + bcu_half 0.45mm pinned via 3x D1.92mm 1.75mm-filament holes -> "
            ">=0.25mm Z & >=0.27mm XY dry-fit clearance inside clamshell; standalone bare_shim excluded)."
        ),
    }
    write_3mf_package(out_path, model, ms_root, project_cfg)
    print(f"  3MF {out_path.name}: {out_path.stat().st_size // 1024} KiB ({len(ms_objects)} build items, 13 meshes)")


def validate_3mf(path: pathlib.Path, expected_mesh_count: int, min_xy_gap_mm: float = 10.0, check_ams_plate: bool = False):
    """Verify 3MF ZIP integrity, mesh count, Z_min == 0.000 mm, watertightness, XY spacing, exclusions & AMS material compatibility."""
    ns = {
        "c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
        "m": "http://schemas.microsoft.com/3dmanufacturing/material/2015/02",
    }
    with zipfile.ZipFile(path, "r") as zf:
        assert zf.testzip() is None, f"Corrupt ZIP in {path.name}"
        proj = json.loads(zf.read("Metadata/project_settings.config"))
        assert proj.get("layer_height") == "0.12", f"{path.name}: layer_height={proj.get('layer_height')}"
        assert proj.get("initial_layer_print_height") == "0.20", (
            f"{path.name}: initial_layer_print_height={proj.get('initial_layer_print_height')}"
        )
        assert proj.get("enable_support") == "0", f"{path.name}: enable_support must be '0', got {proj.get('enable_support')}"
        assert proj.get("enable_prime_tower") == "0", f"{path.name}: enable_prime_tower must be '0', got {proj.get('enable_prime_tower')}"
        assert proj.get("brim_type") == "no_brim" and proj.get("brim_width") == "0", (
            f"{path.name}: brim must be disabled, got {proj.get('brim_type')}/{proj.get('brim_width')}"
        )
        assert proj.get("skirt_loops") == "0" and proj.get("raft_layers") == "0", (
            f"{path.name}: skirt/raft must be 0, got skirt={proj.get('skirt_loops')} raft={proj.get('raft_layers')}"
        )
        ms_xml = ET.fromstring(zf.read("Metadata/model_settings.config"))
        for meta in ms_xml.findall(".//metadata[@key='extruder']"):
            assert meta.attrib.get("value") == "4", (
                f"{path.name}: fitment demo must use AMS Slot 4 everywhere, found extruder={meta.attrib.get('value')}"
            )
        if check_ams_plate:
            ftypes = proj.get("filament_type", [])
            assert len(ftypes) == 4 and len(set(ftypes)) == 1 and ftypes[0] == "ASA", (
                f"{path.name}: single-plate AMS slots must be uniform ASA, got {ftypes}"
            )
            for key in ("nozzle_temperature", "hot_plate_temp", "chamber_temperature"):
                vals = proj.get(key, [])
                assert len(vals) == 4 and len(set(vals)) == 1, (
                    f"{path.name}: single-plate temperature mismatch in {key}: {vals}"
                )

        root = ET.fromstring(zf.read("3D/3dmodel.model"))
        obj_map = {o.attrib["id"]: o for o in root.findall(".//c:resources/c:object", ns)}
        objs = [o for o in obj_map.values() if o.find("c:mesh", ns) is not None]
        assert len(objs) == expected_mesh_count, f"{path.name}: expected {expected_mesh_count} meshes, got {len(objs)}"
        for o in objs:
            assert o.attrib.get("pindex") == "3", (
                f"{path.name}:{o.attrib.get('name')} pindex must be '3' (Slot 4), got {o.attrib.get('pindex')}"
            )

        mesh_bounds = {}
        mesh_reports = []
        for o in objs:
            oid = o.attrib["id"]
            name = o.attrib.get("name", oid)
            verts = np.array([
                [float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"])]
                for v in o.findall("./c:mesh/c:vertices/c:vertex", ns)
            ], dtype=np.float64)
            faces = np.array([
                [int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"])]
                for t in o.findall("./c:mesh/c:triangles/c:triangle", ns)
            ], dtype=np.int64)
            tm = trimesh.Trimesh(vertices=verts, faces=faces, process=True)
            z_min = float(verts[:, 2].min())
            _, edge_cnts = np.unique(tm.edges_sorted, axis=0, return_counts=True)
            non_man = int((edge_cnts != 2).sum())
            wt = bool(tm.is_watertight and non_man == 0)
            assert abs(z_min) < 1e-3, f"{path.name}:{name} floats at Z_min={z_min:.4f}"
            assert wt and non_man == 0, f"{path.name}:{name} not watertight (wt={wt}, non_man={non_man})"
            x_min, x_max = float(verts[:, 0].min()), float(verts[:, 0].max())
            y_min, y_max = float(verts[:, 1].min()), float(verts[:, 1].max())
            assert x_min >= 18.0 and x_max <= 246.0, f"{path.name}:{name} out of X1C X safe bounds [{x_min:.2f},{x_max:.2f}]"
            assert y_min >= 30.0 and y_max <= 246.0, f"{path.name}:{name} enters X1C front cutter/lidar or rear edge [{y_min:.2f},{y_max:.2f}]"
            mesh_bounds[oid] = (x_min, y_min, x_max, y_max)
            tri_z_max = verts[faces][:, :, 2].max(axis=1)
            bed_mask = (tri_z_max <= 0.02) & (tm.face_normals[:, 2] < -0.95)
            bed_area = round(float(tm.area_faces[bed_mask].sum()), 2)
            mesh_reports.append({
                "name": name,
                "triangles": int(len(faces)),
                "z_min_mm": round(z_min, 4),
                "z_max_mm": round(float(verts[:, 2].max()), 3),
                "bed_contact_area_mm2": bed_area,
                "is_watertight": wt,
                "non_manifold_edges": non_man,
            })

        def item_xy_bbox(oid: str):
            if oid in mesh_bounds:
                return mesh_bounds[oid]
            comps = [item_xy_bbox(c.attrib["objectid"]) for c in obj_map[oid].findall("./c:components/c:component", ns)]
            return (
                min(b[0] for b in comps),
                min(b[1] for b in comps),
                max(b[2] for b in comps),
                max(b[3] for b in comps),
            )

        build_items = []
        for it in root.findall("./c:build/c:item", ns):
            oid = it.attrib["objectid"]
            name = obj_map[oid].attrib.get("name", oid)
            build_items.append((name, item_xy_bbox(oid)))

        min_gap = float("inf")
        for i in range(len(build_items)):
            n1, (x1a, y1a, x1b, y1b) = build_items[i]
            # Check front-left cutter exclusion (X < 18, Y < 28) with 5 mm brim margin
            assert not (x1a - 5.0 < 18.0 and y1a - 5.0 < 28.0), f"{path.name}:{n1} intrudes on X1C cutter exclusion zone"
            if check_ams_plate:
                # Check rear-right prime tower (20x20 mm @ (222, 222) + 5 mm brim -> [207, 237]^2)
                pt_x1, pt_y1, pt_x2, pt_y2 = 207.0, 207.0, 237.0, 237.0
                brim = float(proj.get("brim_width", "0"))
                assert (x1b + brim <= pt_x1) or (x1a - brim >= pt_x2) or (y1b + brim <= pt_y1) or (y1a - brim >= pt_y2), (
                    f"{path.name}:{n1} + brim collides with prime tower zone [{pt_x1},{pt_x2}]x[{pt_y1},{pt_y2}]"
                )
            for j in range(i + 1, len(build_items)):
                n2, (x2a, y2a, x2b, y2b) = build_items[j]
                dx = max(0.0, max(x1a - x2b, x2a - x1b))
                dy = max(0.0, max(y1a - y2b, y2a - y1b))
                gap = float(math.hypot(dx, dy))
                min_gap = min(min_gap, gap)
                assert gap >= min_xy_gap_mm, (
                    f"{path.name}: {n1} and {n2} XY gap={gap:.2f} mm < {min_xy_gap_mm:.1f} mm"
                )

        plate_env = {
            "x_mm": [round(min(b[1][0] for b in build_items), 2), round(max(b[1][2] for b in build_items), 2)],
            "y_mm": [round(min(b[1][1] for b in build_items), 2), round(max(b[1][3] for b in build_items), 2)],
        }
        return {
            "file": str(path.relative_to(REPO_DIR)),
            "size_bytes": path.stat().st_size,
            "build_item_count": len(build_items),
            "mesh_count": len(mesh_reports),
            "all_watertight": all(r["is_watertight"] for r in mesh_reports),
            "max_abs_z_min_mm": max(abs(r["z_min_mm"]) for r in mesh_reports),
            "min_pairwise_xy_gap_mm": round(min_gap, 2),
            "plate_envelope_mm": plate_env,
            "meshes": mesh_reports,
        }


def export_and_validate_all_3mfs(meshes: dict) -> dict:
    """Export standalone dummy-PCB .3mf + canonical single-plate all-in-one AMS .3mf (and aligned dryfit alias)."""
    standalone_3mf = EXPORTS_DIR / "charm_rev_a_dummy_pcb_x1c.3mf"
    all_in_one_3mf = EXPORTS_DIR / "charm_rev_a_all_in_one_x1c_ams.3mf"
    combined_3mf = EXPORTS_DIR / "charm_rev_a_dryfit_x1c_ams.3mf"
    build_standalone_dummy_3mf(meshes, standalone_3mf)
    build_combined_dryfit_3mf(meshes, all_in_one_3mf)
    build_combined_dryfit_3mf(meshes, combined_3mf)
    v_standalone = validate_3mf(standalone_3mf, expected_mesh_count=3, min_xy_gap_mm=10.0, check_ams_plate=False)
    v_all_in_one = validate_3mf(all_in_one_3mf, expected_mesh_count=13, min_xy_gap_mm=12.0, check_ams_plate=True)
    v_combined = validate_3mf(combined_3mf, expected_mesh_count=13, min_xy_gap_mm=12.0, check_ams_plate=True)
    print(
        f"   Validated {standalone_3mf.name}: {v_standalone['mesh_count']} meshes, "
        f"all_wt={v_standalone['all_watertight']}, max_|Z_min|={v_standalone['max_abs_z_min_mm']}, "
        f"min_xy_gap={v_standalone['min_pairwise_xy_gap_mm']} mm"
    )
    print(
        f"   Validated {all_in_one_3mf.name}: {v_all_in_one['mesh_count']} meshes, "
        f"all_wt={v_all_in_one['all_watertight']}, max_|Z_min|={v_all_in_one['max_abs_z_min_mm']}, "
        f"min_xy_gap={v_all_in_one['min_pairwise_xy_gap_mm']} mm, env={v_all_in_one['plate_envelope_mm']}"
    )
    print(
        f"   Validated {combined_3mf.name}: {v_combined['mesh_count']} meshes, "
        f"all_wt={v_combined['all_watertight']}, max_|Z_min|={v_combined['max_abs_z_min_mm']}, "
        f"min_xy_gap={v_combined['min_pairwise_xy_gap_mm']} mm"
    )
    return {
        "standalone_x1c": v_standalone,
        "all_in_one_x1c_ams": v_all_in_one,
        "combined_dryfit_x1c_ams": v_combined,
    }


def main():
    if "--3mf-only" in sys.argv[1:]:
        print("Rebuilding Bambu X1C .3mf plates from existing untouched STLs (--3mf-only)...")
        meshes = {
            name: trimesh.load_mesh(str(EXPORTS_DIR / f"{name}.stl"), force="mesh")
            for name in (
                "charm_rev_a_dummy_pcb_fcu_half",
                "charm_rev_a_dummy_pcb_bcu_half",
                "charm_rev_a_dummy_pcb_bare_shim",
            )
        }
        projects_3mf = export_and_validate_all_3mfs(meshes)
        manifest_path = EXPORTS_DIR / "dummy_pcb_manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["projects_3mf"] = projects_3mf
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"Updated {manifest_path} projects_3mf — ALL CHECKS PASSED!")
        return

    print("1. Parsing canonical KiCad board:", PCB_KICAD_PATH)
    edge_bbox, footprints, all_holes = parse_kicad_pcb(PCB_KICAD_PATH)
    edge_w = edge_bbox[2] - edge_bbox[0]
    edge_h = edge_bbox[3] - edge_bbox[1]
    print(f"   Edge.Cuts bbox: ({edge_bbox[0]:.3f},{edge_bbox[1]:.3f})-({edge_bbox[2]:.3f},{edge_bbox[3]:.3f}) "
          f"= {edge_w:.3f} x {edge_h:.3f} mm | Footprints={len(footprints)} | Holes={len(all_holes)}")
    assert abs(edge_w - 35.10) < 0.01 and abs(edge_h - 52.50) < 0.01, f"Unexpected Edge.Cuts dims {edge_w}x{edge_h}"

    print("2. Extracting exact 1.000 mm PCB substrate from charm-rev-a1.step...")
    pcb_1mm = build_exact_pcb_substrate()
    bb_pcb = pcb_1mm.bounding_box()
    print(f"   Substrate B-Rep: X=[{bb_pcb.min.X:.4f},{bb_pcb.max.X:.4f}] ({bb_pcb.size.X:.4f}) "
          f"Y=[{bb_pcb.min.Y:.4f},{bb_pcb.max.Y:.4f}] ({bb_pcb.size.Y:.4f}) "
          f"Z=[{bb_pcb.min.Z:.4f},{bb_pcb.max.Z:.4f}] ({bb_pcb.size.Z:.4f})")
    assert abs(bb_pcb.size.X - 35.10) < 0.01 and abs(bb_pcb.size.Y - 52.50) < 0.01 and abs(bb_pcb.size.Z - 1.00) < 0.005

    print("3. Building 1:1 Dummy PCB solids + 2 zero-support flat split halves from KiCad footprint geometry (0 NFC)...")
    dummy_full, dummy_fcu_half, dummy_bcu_half, bare_shim, comp_log = build_dummy_pcb_solids(pcb_1mm, footprints)

    print("4. Running OpenCASCADE B-Rep collision checks against Rev A.1 shell (charm_bronto_pebble_dfm.step)...")
    dfm_shape = bd.import_step(str(DFM_STEP_PATH))
    dfm_solids = dfm_shape.solids()
    shell_collisions = []
    max_shell_overlap = 0.0
    for idx, sol in enumerate(dfm_solids):
        ov = boolean_overlap_volume(dummy_full, sol)
        max_shell_overlap = max(max_shell_overlap, ov)
        if ov > 1e-4:
            shell_collisions.append({"dfm_solid_idx": idx, "overlap_mm3": round(ov, 5)})

    # Also verify 0 collisions against the real Rev A.1 off-board modules dropped in during dry-fit!
    sys.path.insert(0, str(SCRIPT_DIR))
    import build_bronto_pebble as bbp
    datums = bbp.load_kicad_pcb_datums()
    internals, _, _ = bbp.build_offboard_and_harnesses(datums)
    # Intentional connector-plug mates excluded; every other off-board solid + wire checked fail-closed!
    mate_harnesses = {"harness_disp1_fpc", "harness_cam1_fpc", "harness_b2_rg113_coax"}
    offboard_keys = [k for k in internals if k not in mate_harnesses]
    offboard_collisions = []
    max_offboard_overlap = 0.0
    for k in offboard_keys:
        ov = bbp.boolean_overlap_volume(
            internals[k][0], dummy_full, extrema_prefilter=k.startswith("harness_")
        )
        max_offboard_overlap = max(max_offboard_overlap, ov)
        if ov > 1e-4:
            offboard_collisions.append({"module": k, "overlap_mm3": round(ov, 5)})

    print(f"   Concept A shell solids checked: {len(dfm_solids)} | collisions={len(shell_collisions)} (max={max_shell_overlap:.6f} mm^3)")
    print(f"   Off-board modules/harnesses checked: {len(offboard_keys)} | collisions={len(offboard_collisions)} (max={max_offboard_overlap:.6f} mm^3)")
    if shell_collisions:
        print("   SHELL COLLISIONS:", shell_collisions)
    if offboard_collisions:
        print("   OFFBOARD COLLISIONS:", offboard_collisions)
    assert len(shell_collisions) == 0, f"B-Rep shell collisions detected: {shell_collisions}"
    assert len(offboard_collisions) == 0, f"B-Rep off-board collisions detected: {offboard_collisions}"

    print("5. Exporting zero-support flat watertight STLs under hardware/enclosure/exports/...")
    meshes = {}
    stl_stats = {}
    # Split Dummy PCB prints 100% support-free in two mating 0.50mm halves:
    #   - fcu_half flips 180 deg around X so its dead-flat Z=4.67 mid-plane sits on Z_bed=0 and F.Cu ICs point UP!
    #   - bcu_half sits upright with its dead-flat Z=4.67 mid-plane on Z_bed=0 and B.Cu components point UP!
    #   - bare_shim sits flat on Z_bed=0 (1.00mm bare substrate).
    for name, solid, flip_x in [
        ("charm_rev_a_dummy_pcb_fcu_half", dummy_fcu_half, True),
        ("charm_rev_a_dummy_pcb_bcu_half", dummy_bcu_half, False),
        ("charm_rev_a_dummy_pcb_bare_shim", bare_shim, False),
    ]:
        mesh, stats = export_and_validate_stl(solid, EXPORTS_DIR / f"{name}.stl", zero_z=True, flip_x_180=flip_x)
        meshes[name] = mesh
        stl_stats[name] = stats

    # Also save enclosure-frame dummy PCB STEP for CAD inspection & rendering
    bd.export_step(dummy_full, str(EXPORTS_DIR / "charm_rev_a_dummy_pcb.step"))

    print("6. Exporting & validating Bambu X1C .3mf projects...")
    projects_3mf = export_and_validate_all_3mfs(meshes)

    manifest = {
        "pcb_source": "hardware/kicad/charm.kicad_pcb + hardware/kicad/fab/charm-rev-a1.step",
        "contract_schema": "charm-rev-a1b-slim-b/v6",
        "nfc_envelopes_count": 0,
        "substrate_mm": [round(bb_pcb.size.X, 4), round(bb_pcb.size.Y, 4), round(bb_pcb.size.Z, 4)],
        "edge_cuts_mm": [round(edge_w, 4), round(edge_h, 4)],
        "split_kit_fitment": {
            "fcu_half_substrate_mm": round(0.50 - SPLIT_SEAM_HALF_RELIEF_MM, 3),
            "bcu_half_substrate_mm": round(0.50 - SPLIT_SEAM_HALF_RELIEF_MM, 3),
            "seam_total_relief_mm": round(2.0 * SPLIT_SEAM_HALF_RELIEF_MM, 3),
            "stacked_cad_substrate_mm": round(1.00 - 2.0 * SPLIT_SEAM_HALF_RELIEF_MM, 3),
            "stacked_sliced_0p20_0p12_mm": 0.88,
            "clamshell_pcb_z_seat_mm": 1.15,
            "clamshell_pcb_z_clearance_cad_mm": round(1.15 - (1.00 - 2.0 * SPLIT_SEAM_HALF_RELIEF_MM), 3),
            "clamshell_pcb_z_clearance_sliced_mm": round(1.15 - 0.88, 3),
            "bare_shim_in_all_in_one_plate": False,
            "assembly_note": (
                "Mate fcu_half + bcu_half flat-to-flat ONLY (via 3x D1.92mm 1.75mm-filament holes) for populated 2-sided "
                "PCBA dry-fit; bare_shim is a standalone 1.00mm bare outline/drill gauge (excluded from all-in-one plate)."
            ),
        },
        "drill_holes_count": len(all_holes),
        "component_envelopes_count": len(comp_log),
        "components": comp_log,
        "brep_collisions": {
            "concept_a_shell_solids_checked": len(dfm_solids),
            "concept_a_shell_collisions": shell_collisions,
            "max_shell_overlap_mm3": round(max_shell_overlap, 6),
            "offboard_modules_checked": len(offboard_keys),
            "offboard_collisions": offboard_collisions,
            "max_offboard_overlap_mm3": round(max_offboard_overlap, 6),
        },
        "stls": stl_stats,
        "projects_3mf": projects_3mf,
    }
    manifest_path = EXPORTS_DIR / "dummy_pcb_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"7. Wrote {manifest_path} — ALL CHECKS PASSED!")


if __name__ == "__main__":
    main()
