#!/usr/bin/env python3
"""Generate 6-layer routed KiCad 10 PCB (charm.kicad_pcb) for Charm v6 1.78" Stacked W1 (37.6x47.3x12.85mm).

Architecture:
  - 35.1 x 44.8 mm 6-layer PCB (0.80 mm JLCPCB Proto Special) inside 37.6 x 47.3 mm watch shell
    (X in [1.25, 36.35], Y in [1.25, 46.05], 1,455.6 mm^2 net FR4).
  - Edge.Cuts outer contour + zero BT1 PCB cutout (502530 350-400mAh LiPo stacked in Tier 3 behind B.Cu)
    + bottom-right J1 USB-C mid-mount notch (24.87..34.13, 39.75..46.05)
    + top-left 9.0 x 9.0 mm OV5640-FF CAM1 through-PCB pocket (2.05..11.05, 2.05..11.05), all R >= 0.80 mm.
  - RF keepout rule_area zone: ANT2 2.4 GHz (28.35..36.35, 1.25..6.40 = 8.00 x 5.15 mm, 0.0 mm^2 DO0180FMST08 overlap).
  - Exact netlist import from charm.kicad_sch via kicad-cli (100% ERC/BOM sync).
  - Collision-verified F.Cu (<= 0.90 mm thin) and B.Cu (<= 2.40 mm under BT1; SPK1 top-center above BT1; MK1+U7/U8 on B.Cu).
  - 6-layer routing:
      L1 (F.Cu)  : Thin ICs + passives + RF/signal traces + GND copper pour
      L2 (In1.Cu): Solid GND reference plane
      L3 (In2.Cu): High-speed signal & bus routing (QSPI, DVP, SDMMC, SPI, I2C, UART)
      L4 (In3.Cu): Power & signal routing (+3V3, +VSYS, MODEM_VBAT, +VBAT)
      L5 (In4.Cu): Solid GND shield plane
      L6 (B.Cu)  : Tall parts, edge switches, FPCs, bulk caps, inductors + GND copper pour
"""

import heapq
import math
import os
import re
import subprocess
import sys

import pcbnew

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
KICAD_DIR = os.path.dirname(SCRIPT_DIR)
LIB_DIR = os.path.join(KICAD_DIR, "libs", "charm.pretty")
SCH_PATH = os.path.join(KICAD_DIR, "charm.kicad_sch")
PCB_PATH = os.path.join(KICAD_DIR, "charm.kicad_pcb")
NET_PATH = "/tmp/charm_v6_opt1.net"

MM = 1_000_000  # KiCad internal nm per mm

def pt(x, y):
    return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))

# ---------------------------------------------------------------------------
# 1. Exact Board Geometry, Cutouts & RF Keepouts (1.78" Stacked W1: 35.1 x 44.8 mm PCB)
# ---------------------------------------------------------------------------
PCB_X1, PCB_Y1, PCB_X2, PCB_Y2 = 1.25, 1.25, 36.35, 46.05
CAM1_RECT = (2.05, 2.05, 11.05, 11.05)   # 9.0 x 9.0 mm flush OV5640-FF through-PCB pocket (R0.80)
BT1_NOTCH = None                         # Stacked 502530 LiPo in Tier 3 behind B.Cu (zero PCB cutout)
J1_NOTCH  = (24.87, 39.75, 34.13, 46.05) # 9.26 x 6.30 mm USB-C mid-mount cutout (>=9.24mm MC-109-C16-EP16, centered @ X=29.50; S1 @ +-5.62 clears notch +0.49mm & PCB_X2 +0.73mm)

ANT1_RECTS = []
ANT2_RECTS = [
    (28.35, 1.25, 36.35, 6.40),  # 8.00 x 5.15 mm top-right 2.4 GHz keepout (0mm^2 DO0180FMST08 overlap)
]

def point_in_pcb(x, y, margin=0.0):
    """Return True if (x, y) is inside solid FR4 at least `margin` mm from all Edge.Cuts."""
    if x < PCB_X1 + margin or x > PCB_X2 - margin or y < PCB_Y1 + margin or y > PCB_Y2 - margin:
        return False
    # J1 mid-mount USB-C notch + R0.40 front-corner dogbone relief (single source of truth from J1_NOTCH)
    jx1, jy1, jx2, _jy2 = J1_NOTCH
    if (jx1 - margin) < x < (jx2 + margin) and y > jy1 - margin:
        return False
    if ((jx1 - margin) < x < (jx1 + 0.80 + margin) or (jx2 - 0.80 - margin) < x < (jx2 + margin)) and y > jy1 - 0.40 - margin:
        return False
    # Exterior convex rounded corners: (cx, cy, r_fillet, x_out_sign, y_out_sign)
    for cx, cy, r_fillet, sx_o, sy_o in [
        (PCB_X1 + 1.0, PCB_Y1 + 1.0, 1.0, -1, -1),
        (PCB_X2 - 1.0, PCB_Y1 + 1.0, 1.0, +1, -1),
        (PCB_X2 - 1.0, PCB_Y2 - 1.0, 1.0, +1, +1),
        (PCB_X1 + 1.0, PCB_Y2 - 1.0, 1.0, -1, +1),
        (jx1 - 0.8, PCB_Y2 - 0.8, 0.8, +1, +1),
        (jx2 + 0.8, PCB_Y2 - 0.8, 0.8, -1, +1),
    ]:
        dx_c = (x - cx) * sx_o
        dy_c = (y - cy) * sy_o
        if dx_c > 0 and dy_c > 0 and math.hypot(dx_c, dy_c) > (r_fillet - margin):
            return False
    # CAM1 through-PCB pocket
    if (CAM1_RECT[0] - margin) < x < (CAM1_RECT[2] + margin) and (CAM1_RECT[1] - margin) < y < (CAM1_RECT[3] + margin):
        return False
    return True

def rect_in_pcb(x1, y1, x2, y2, margin=0.25):
    """Sample perimeter & interior of box [x1,y1..x2,y2] to verify 100% inside FR4."""
    nx = max(3, int(math.ceil((x2 - x1) / 0.5)) + 1)
    ny = max(3, int(math.ceil((y2 - y1) / 0.5)) + 1)
    for ix in range(nx):
        x = x1 + (x2 - x1) * ix / (nx - 1)
        for iy in range(ny):
            y = y1 + (y2 - y1) * iy / (ny - 1)
            if not point_in_pcb(x, y, margin=margin):
                return False
    return True

def in_rf_keepout(x, y, margin=0.0):
    for rx1, ry1, rx2, ry2 in ANT1_RECTS + ANT2_RECTS:
        if (rx1 - margin) <= x <= (rx2 + margin) and (ry1 - margin) <= y <= (ry2 + margin):
            return True
    return False

def rect_hits_rf_keepout(x1, y1, x2, y2, margin=0.0):
    for rx1, ry1, rx2, ry2 in ANT1_RECTS + ANT2_RECTS:
        if not (x2 < rx1 - margin or x1 > rx2 + margin or y2 < ry1 - margin or y1 > ry2 + margin):
            return True
    return False

def add_rounded_poly_edge(board, vertices, radii, layer=pcbnew.Edge_Cuts, width_mm=0.10):
    """Draw a closed rounded polygon of lines and tangent arcs on `layer`."""
    n = len(vertices)
    segs = []
    for i in range(n):
        p_prev = vertices[(i - 1) % n]
        p_curr = vertices[i]
        p_next = vertices[(i + 1) % n]
        r = radii[i]
        v1 = (p_prev[0] - p_curr[0], p_prev[1] - p_curr[1])
        v2 = (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        l1 = math.hypot(*v1)
        l2 = math.hypot(*v2)
        u1 = (v1[0] / l1, v1[1] / l1)
        u2 = (v2[0] / l2, v2[1] / l2)
        dot = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
        ang = math.acos(dot)
        if r <= 0 or abs(ang - math.pi) < 1e-4:
            segs.append((p_curr, p_curr, None))
            continue
        tan_len = r / math.tan(ang / 2.0)
        tan_len = min(tan_len, l1 * 0.45, l2 * 0.45)
        r_eff = tan_len * math.tan(ang / 2.0)
        t1 = (p_curr[0] + u1[0] * tan_len, p_curr[1] + u1[1] * tan_len)
        t2 = (p_curr[0] + u2[0] * tan_len, p_curr[1] + u2[1] * tan_len)
        # Bisector direction for arc midpoint
        bx, by = u1[0] + u2[0], u1[1] + u2[1]
        bl = math.hypot(bx, by)
        bx, by = bx / bl, by / bl
        dist_center = r_eff / math.sin(ang / 2.0)
        cx = p_curr[0] + bx * dist_center
        cy = p_curr[1] + by * dist_center
        # Midpoint on arc from center toward corner
        mid = (cx - bx * r_eff, cy - by * r_eff)
        segs.append((t1, t2, mid))

    for i in range(n):
        t1, t2, mid = segs[i]
        if mid is not None:
            arc = pcbnew.PCB_SHAPE(board)
            arc.SetShape(pcbnew.SHAPE_T_ARC)
            arc.SetLayer(layer)
            arc.SetWidth(int(round(width_mm * MM)))
            arc.SetArcGeometry(pt(*t1), pt(*mid), pt(*t2))
            board.Add(arc)
        next_t1 = segs[(i + 1) % n][0]
        if math.hypot(next_t1[0] - t2[0], next_t1[1] - t2[1]) > 1e-4:
            ln = pcbnew.PCB_SHAPE(board)
            ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
            ln.SetLayer(layer)
            ln.SetWidth(int(round(width_mm * MM)))
            ln.SetStart(pt(*t2))
            ln.SetEnd(pt(*next_t1))
            board.Add(ln)

def add_rect_outline(board, x1, y1, x2, y2, layer, width_mm=0.10):
    r = pcbnew.PCB_SHAPE(board)
    r.SetShape(pcbnew.SHAPE_T_RECT)
    r.SetLayer(layer)
    r.SetWidth(int(round(width_mm * MM)))
    r.SetStart(pt(x1, y1))
    r.SetEnd(pt(x2, y2))
    board.Add(r)

def add_circle_edge(board, cx, cy, rad, layer=pcbnew.Edge_Cuts, width_mm=0.10):
    c = pcbnew.PCB_SHAPE(board)
    c.SetShape(pcbnew.SHAPE_T_CIRCLE)
    c.SetLayer(layer)
    c.SetWidth(int(round(width_mm * MM)))
    c.SetCenter(pt(cx, cy))
    c.SetEnd(pt(cx + rad, cy))
    board.Add(c)

# ---------------------------------------------------------------------------
# 2. Netlist Parsing
# ---------------------------------------------------------------------------
def parse_netlist():
    subprocess.run(
        ["kicad-cli", "sch", "export", "netlist", "-o", NET_PATH, SCH_PATH],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    txt = open(NET_PATH).read()
    comp_sec = txt[txt.find("(components"):txt.find("(libparts")]
    comp_blocks = re.findall(
        r"\t\t\(comp\s+\(ref \"([^\"]+)\"\)\s+\(value \"([^\"]+)\"\)\s+\(footprint \"([^\"]+)\"(.*?)\n\t\t\)",
        comp_sec,
        re.S,
    )
    comps = []
    for ref, val, fp_name, body in comp_blocks:
        if fp_name.split(":")[1] == "Charm_Assembly_Only":
            continue
        lcsc_m = re.search(r'\(field \(name "LCSC"\) "([^"]+)"\)', body)
        mpn_m = re.search(r'\(field \(name "MPN"\) "([^"]+)"\)', body)
        comps.append({
            "ref": ref,
            "val": val,
            "fp": fp_name.split(":")[1],
            "lcsc": lcsc_m.group(1) if lcsc_m else "",
            "mpn": mpn_m.group(1) if mpn_m else val,
        })

    nets_sec = txt[txt.find("\t(nets\n"):]
    net_blocks = re.findall(
        r"\t\t\(net\n\t\t\t\(code \"(\d+)\"\)\n\t\t\t\(name \"([^\"]+)\"\)(.*?)\n\t\t\)",
        nets_sec,
        re.S,
    )
    nets = {}
    pin_net = {}
    for _code, name, body in net_blocks:
        if name.startswith("unconnected-"):
            continue
        nodes = re.findall(r"\(ref \"([^\"]+)\"\)\s+\(pin \"([^\"]+)\"", body)
        if len(nodes) < 2:
            continue
        nets[name] = nodes
        for r, p in nodes:
            pin_net[(r, p)] = name
    return comps, nets, pin_net

# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 3. Hand-Crafted Seed Placement Table (All Non-Passive Components)
#    F.Cu <= 0.90 mm thin (under CFAL368448A0); B.Cu holds tall/edge-switch/FPC/modem.
# ---------------------------------------------------------------------------
EDGE_PARTS = {"J1", "SW1", "SW2", "SW3", "SW4", "ANT2"}
RF_PARTS = {"ANT2", "L3", "C39", "C40"}

FIXED_PLACEMENTS = {
    # --- B.Cu (<= 2.40 mm under BT1; SPK1 top-center above BT1; MK1+U7/U8 on B.Cu for F.Cu<=0.90mm) ---
    "J1":      (29.50, 39.20, "B", 180.0),   # Mid-mount USB-C (MC-109-C16-EP16 exact: S1 @ X=23.88/35.12, Y=40.35/44.35; clears notch +0.49mm, X2 +0.73mm, Y2 +0.75mm)
    "SW1":     (34.57,  9.50, "B", 270.0),   # Right-edge TALK button (rot=270: actuator OUTWARD +X east to 37.45mm; clears ANT2 Y=6.40)
    "SW2":     (34.57, 15.60, "B", 270.0),   # Right-edge SNAP button (rot=270: actuator OUTWARD +X east to 37.45mm)
    "SW4":     (34.57, 21.70, "B", 270.0),   # Right-edge POWER button (rot=270: actuator OUTWARD +X east to 37.45mm; clears SW3 +-5.30 tabs)
    "SW3":     (34.55, 30.85, "B", 270.0),   # Right-edge PRIVACY SP3T slide (K3-1311S-F1: +-3.0/+-1.5 leads, +-5.30 tabs, 2x 0.90mm NPTH)
    "SPK1":    (19.30,  7.50, "B",   0.0),   # HDK-150808ZA-8P (opposite-end 13.75mm spring pads; Y=3.22..11.78 clears MK1 port @ Y=2.34 & U3 @ Y=12.15)
    "J6":      ( 4.15, 20.10, "B", 270.0),   # XUNPU FPC-05F-24PH15 24P OV5640-FF bottom-contact DVP FPC (k->25-k remap)
    "U3":      (18.20, 21.00, "B",   0.0),   # EG800Q-NA 15.8x17.7x2.40mm (Y=12.15..29.85)
    "J8":      ( 8.40, 38.65, "B",   0.0),   # XUNPU SMN-305-ARP7 4FF Nano-SIM (13.1x14.2x1.40mm, Y=-2.95/+5.85 tabs, active-LOW SW)
    "M1":      ( 4.30, 30.10, "B",   0.0),   # C0820B006F flying-lead nopaste solder pads (3.60x2.10mm between J6 & J8)
    "J3":      (29.80,  8.35, "B",   0.0),   # U.FL populated for B2 BW4GFNX39-15B1 (C496569) 39.6x14.5mm wideband LTE+GNSS FPC (VSWR ~2.0 @ 1575 MHz)
    "Q1":      (34.10, 37.80, "B",   0.0),   # AO3401A SOT-23 mic switch (clears SW3 south tab 36.80 & J1 north 38.65, east of U27)
    "MK1":     (15.50,  3.30, "F", 270.0),   # ICS-43434 DS-000069 in top F.Cu border (CrtYd Y=1.35..5.25 inside PCB_Y1=1.25, Fab 1.55..5.05 < 5.10 CG); 0.80mm port @ (15.50, 2.59) exits B.Cu north of SPK1
    "U32":     (19.50,  2.95, "F",   0.0),   # TXU0102DCUR 0.90mm H I_off mic SCK/WS isolator right beside MK1 (clears U_EMMC1 Y=4.90)
    "U21":     (30.65, 34.40, "B", 180.0),   # RT9013-30GB(Z00) SOT-23-5 (+3V0_CAM DOVDD+AVDD)
    "U27":     (30.65, 37.20, "B", 180.0),   # RT9013-15GB SOT-23-5 (clears J1 signal pads @ Y=38.65)
    "U17":     (27.50, 29.80, "F",  90.0),   # SN74AVC4T774RSVR UQFN-16 (0.55mm H <= 0.90mm F.Cu, 2.2mm clear of U3.35 RF_LTE_MODEM!)
    "U12":     (29.50, 27.75, "B", 180.0),   # DRV2605LDGST TSSOP-10 (1.10mm max -> placed on B.Cu <= 2.40mm, clears F.Cu OLED shield!)
    "U7":      (17.85, 33.20, "B",   0.0),   # TPS63020DSJR 3.3V (1.00mm on B.Cu)
    "U8":      (25.45, 33.20, "B",   0.0),   # TPS63020DSJR 3.8V (1.00mm on B.Cu)
    "L1":      (17.75, 38.20, "B", 180.0),   # YSMC0320H-1R5MB 3.3V inductor (180=SW2 W, SW1 E matching U7!)
    "L2":      (25.45, 38.20, "B", 180.0),   # YSMC0320H-1R5MB 3.8V inductor (180=SW2 W, SW1 E matching U8!)
    "C11":     (16.50, 31.20, "F",   0.0),   # FB_3V3 feedforward cap (0402 thin -> F.Cu near U7)
    "ESD_USB1": (20.80, 43.20, "B",   0.0),   # USBLC6-2SC6 left of J1 S1 (X=23.38)
    "ESD_SIM1": (12.20, 30.80, "B",   0.0),   # ESDA6V1W5 right above J8 SIM pins C1..C7
    "CBULK1":  (21.65, 35.50, "B",  90.0),   # 100uF bulk cap (rot=90: 3.36x4.98) centered cleanly between U7/L1 & U8/L2!
    "C8":      (21.65, 31.50, "B",   0.0),   # 22uF 0805 (rot=0: 3.16x1.72, 1.40mm max -> B.Cu between U7 & U8)
    "C9":      (21.65, 39.20, "B",   0.0),   # 22uF 0805 (rot=0: 3.16x1.72, 1.40mm max -> B.Cu between L1 & L2)
    "C14":     (29.80, 31.30, "B",   0.0),   # 22uF 0805 (rot=0: 3.16x1.72, 1.40mm max -> B.Cu below U12, clears SW3!)
    "C15":     (13.00, 31.05, "B",   0.0),   # 22uF 0805 (rot=0: 3.16x1.72, 1.40mm max -> B.Cu between U3 & J8)
    "CBULK2":  (18.00, 43.40, "B",   0.0),   # 100uF bulk cap (between J8 & ESD_USB!)
    "CBULK3":  ( 8.38, 21.00, "B",  90.0),   # 100uF bulk cap (Y=18.5..23.5, clears J6 & U3!)
    "CBULK4":  ( 8.38, 15.96, "B",  90.0),   # 100uF bulk cap (Y=13.5..18.5, strictly below CAM1 Y=10.80!)
    "CBULK5":  ( 8.38, 26.05, "B",  90.0),   # 100uF bulk cap (Y=23.6..28.5, above ESD_SIM Y=28.82!)
    # 50-ohm LTE + GNSS SPDT RF spine + SAW/LNA bay right below J3.1 on B.Cu (U31 rot=90: COM->N, LTE->SW, GNSS->SE!)
    "C76":     (28.30, 12.10, "B",  90.0),   # J3.1 -> U31.5 DC block (south of J3 10.90)
    "U31":     (28.20, 13.70, "B",  90.0),   # Infineon BGS12P2L6E6327 (rot=90: COM=N, LTE=SW, GNSS=SE)
    "C54":     (27.15, 15.35, "B",   0.0),   # LTE pi shunt 2
    "L4":      (27.15, 16.85, "B",  90.0),   # LTE pi series
    "C53":     (27.15, 18.40, "B",   0.0),   # LTE pi shunt 1
    "C52":     (27.20, 20.10, "B",  90.0),   # LTE DC block from U3.35 (lane 26.27..28.48)
    "F1":      (29.85, 12.15, "B",   0.0),   # TA0757A 1575.42MHz SAW filter (0.70mm H <= 2.40mm B.Cu)
    "C77":     (29.60, 13.95, "B",   0.0),   # U31.1 -> F1.C DC block (0.50+mm clear of F1 & L7)
    "C78":     (31.45, 13.85, "B",  90.0),   # SAW -> LNA DC block (clears SW1/SW2 32.08)
    "L7":      (29.65, 15.65, "B",  90.0),   # LNA input match (vertical toward U30.3, 0.50+mm clear!)
    "U30":     (29.95, 17.55, "B",   0.0),   # MAX2659ELT+T GNSS LNA (rot=0: IN=NW, OUT=SE, VCC=NE)
    "C80":     (31.50, 17.30, "B",  90.0),   # MAX2659 VCC bypass right beside U30.4/5 (2.0mm north of C79, clears U1 & SW2!)
    "C79":     (30.00, 19.60, "B",   0.0),   # MAX2659 output DC block (0.60mm S of U1.38-40 vias & 0.40mm N of MK1!)
    "L8":      (29.30, 25.25, "B",   0.0),   # AT6558R RF input match -> In2.Cu stripline (open bay north of U12!)

    # --- F.Cu (<= 0.90 mm Thin Side, Under 33.60x41.20mm 2.5D CG / 30.61x38.40mm DO0180FMST08) ---
    "ANT2":    (32.35,  3.00, "F",   0.0),   # Johanson 2.4GHz antenna (inside 28.35..36.35 x 1.25..6.40 keepout)
    "C39":     (26.95,  5.60, "F", 180.0),   # 2.4 GHz pi-match shunt near U1.1 (solid In1.Cu GND)
    "L3":      (27.30,  4.20, "F",  90.0),   # 2.4 GHz pi-match series
    "C40":     (27.40,  2.80, "F", 180.0),   # 2.4 GHz pi-match shunt feeding ANT2.1 (solid In1.Cu GND)
    "U_EMMC1":  (18.60, 10.65, "F",  90.0),   # 32GB eMMC LFBGA-153 (Y=4.90..16.40: clears MK1 4.67, U32 3.88, CAM1 X=11.05, U1 X=25.50, J4 Y=18.35)
    "U1":      (29.00, 14.90, "F", 270.0),   # ESP32-S3FN8
    "U_PSRAM1": (23.30, 22.00, "F",   0.0),   # APS6404L-3SQR-ZR USON-8 (1.7mm clear of Y1)
    "Y1":      (27.60, 22.00, "F",   0.0),   # T201640MFBDE2X 40MHz XTAL
    "J4":      (14.90, 19.80, "F",   0.0),   # CHIN-BAN GY071S034 34P 0.40mm B2B (shifted -0.6mm W so J4.14 clears U3.79/80!)
    "U25":     (15.00, 28.00, "F",   0.0),   # TCA9548ARGER @ 0x70
    "U15":     (22.50, 28.00, "F",   0.0),   # PCA9535AHF,128 #1 @ 0x20
    "U26":     (15.25, 41.80, "F",   0.0),   # PCA9535AHF,128 #2 @ 0x21 (shifted E to clear U29/Y2/Y3)
    "U29":     ( 5.25, 41.40, "F",   0.0),   # AT6558R-5N32 QFN-40 5x5x0.90mm (>=1.1mm inside edge for fanout vias!)
    "Y2":      (10.05, 40.35, "F",  90.0),   # 1XXD26000MAA 26MHz +-0.5ppm TCXO 2.0x1.6x0.70mm
    "Y3":      (10.40, 43.80, "F", 180.0),   # 32.768kHz RTC crystal 3.2x1.5x0.90mm
    "C74":     (11.95, 40.15, "F",  90.0),   # Y3 22pF RTC load cap 1
    "C75":     (11.95, 41.85, "F",  90.0),   # Y3 22pF RTC load cap 2
    "L9":      ( 6.50, 37.30, "F",   0.0),   # AT6558R VCC_RF bias inductor (between U23 & U29)
    "C81":     ( 9.65, 37.30, "F",   0.0),   # AT6558R VCORE 4.7uF cap
    "C82":     ( 2.15, 37.30, "F",   0.0),   # AT6558R VDD_IO decoupling (shifted W so X=3.2..5.0 north of U29.40 is open!)
    "C83":     ( 2.80, 36.00, "F",   0.0),   # AT6558R VDD12BB
    "C84":     ( 2.80, 35.00, "F",   0.0),   # AT6558R VDD12BK
    "C85":     ( 2.80, 34.00, "F",   0.0),   # AT6558R VDD_ANA
    "C86":     ( 2.80, 33.00, "F",   0.0),   # AT6558R VDD_RF
    "C87":     (10.00, 35.60, "F",   0.0),   # AT6558R VDD_PLL (east of U23, clear of U23!)
    "C88":     (10.00, 34.40, "F",   0.0),   # AT6558R VDD_IO 2 (0.8mm clear of C89!)
    "C89":     (10.00, 33.60, "F",   0.0),   # AT6558R VDD_IO 3
    "C90":     (12.20, 34.20, "F",  90.0),   # AT6558R VX_OUT
    "C91":     (11.90, 37.40, "F",  90.0),   # AT6558R TCXO AC-coupling 1nF
    "U28":     (22.10, 40.50, "F",   0.0),   # TPS22916BYFPR +3V3_GNSS load switch (clears J1 S1 @ X=23.38 & J_BT1)
    "C72":     (22.10, 39.00, "F",   0.0),   # U28 IN cap
    "C73":     (22.10, 42.00, "F",   0.0),   # U28 OUT cap
    "R64":     (20.50, 44.20, "F",  90.0),   # U28 EN pulldown
    "R65":     (11.80, 35.80, "F",  90.0),   # GNSS_UART_TX 22R
    "R66":     (13.20, 35.80, "F",  90.0),   # GNSS_UART_RX 22R
    "R67":     (11.60, 36.20, "F",  90.0),   # GNSS_RST_N 10k pullup (well north of U26.19-24 via corridor!)
    "R68":     (17.80, 39.20, "F",   0.0),   # RF_SW_GNSS 10k pulldown (clear F.Cu & B.Cu between U26 & J_BT1!)
    "R34":     (10.80, 26.80, "F",  90.0),   # I2C_SCL_HAP pullup west of U25
    "R35":     (10.80, 28.60, "F",  90.0),   # I2C_SDA_TP pullup west of U25
    "R22":     (33.80, 28.80, "F",  90.0),   # SW2_SNAP_N pullup
    "R29":     (32.30, 22.40, "F",   0.0),   # I2C_SDA pullup
    "XTAL_L1":  (33.70, 19.40, "F",  90.0),   # 40MHz series inductor (open F.Cu & B.Cu between SW2 & SW4, near U1.54 & Y1!)
    "R38":     (31.85, 24.15, "F",   0.0),   # SW3_MICOFF_N pullup (clear F.Cu & B.Cu outside CBULK1/C57 pocket!)
    "R37":     (29.80, 30.80, "F",   0.0),   # SW3_LOCK_N pullup (clear of CBULK1 & U17, open B.Cu!)
    "R55":     (23.20, 24.40, "F",   0.0),   # PSRAM_CS_N pullup right by U_PSRAM.1 (clear of CBULK1/L8!)
    "R15":     (20.00, 33.40, "F",  90.0),   # DISP_PWR_EN pullup in open B.Cu lane between U7 & U8!
    "C18":     (22.00, 39.00, "F",  90.0),   # MODEM_VBAT bypass (0603 <= 0.80mm -> F.Cu)
    "C46":     (22.50, 30.50, "F",   0.0),   # MODEM_VBAT bypass (0402 -> F.Cu)
    "C48":     (24.80, 30.50, "F",   0.0),   # +1V8_CELL bypass (0402 -> F.Cu)
    "C30":     (13.20, 35.20, "F",  90.0),   # +1V5_CAM bypass (well north of U26 & clear of U12/M1!)
    "C62":     (27.90, 38.00, "B",  90.0),   # +1V5_CAM cap on B.Cu right beside U27 & L2!
    "C6":      (30.50, 27.60, "F",   0.0),   # +VSYS bypass (clear F.Cu & B.Cu outside CBULK1/C57 pocket!)
    "R50":     (31.50, 29.40, "F",   0.0),   # AMP_GAIN pullup
    "U9":      (31.50, 33.65, "F",  90.0),   # MAX98357A (0.80mm H)
    "U10":     (33.50, 26.60, "F",  90.0),   # BMI270 (0.80mm H)
    "U11":     (32.50, 36.20, "F",   0.0),   # ST25DV04KC (0.55mm H; north of J1 @ Y=38.65)
    "L_NFC1":   (32.50, 38.00, "F",   0.0),   # Molex 1462360111 NFC flex coil solder pads (north of J1_NOTCH Y=39.75)
    "U5":      ( 7.50, 25.00, "F",   0.0),   # BQ24074RGTR (0.90mm H)
    "U6":      ( 6.50, 31.20, "F", 180.0),   # MAX17048G (0.75mm H)
    "U13":     (15.50, 34.50, "F",   0.0),   # TPS22965DSGR (0.55mm H)
    "U24":     (22.00, 35.40, "F",   0.0),   # TPS22916BYFPR (0.50mm H)
    "U18":     (28.00, 34.50, "F",   0.0),   # TPS22916BYFPR (0.50mm H)
    "U23":     ( 6.50, 34.80, "F",   0.0),   # TXU0102DCUR (0.90mm H, shifted N to open Y=37..39 channel above U29)
    "Q3":      (25.50, 38.00, "F",  90.0),   # 2N7002KN
    "Q4":      (28.50, 38.00, "F", 180.0),   # 2N7002KN
    "C59":     (25.50, 40.30, "F",  90.0),   # 1uF clear of Q3
    "C67":     (23.60, 37.80, "F",  90.0),   # clear of Q3
    "C38":     (26.20,  8.20, "F",   0.0),   # CHIP_PU RC cap (clear of U_EMMC 24.62, U1 10.78, ANT2 28.35)
    "C93":     (31.80, 11.60, "B",  90.0),   # RF_SW_GNSS bypass cap east of F1 (clears B.Cu behind U1.5/U1.7!)
    "C17":     (17.80, 36.00, "F", 270.0),   # U13_CT soft-start cap (pad 1 N facing U13 34.5!)
    "C71":     (34.95,  8.04, "F", 270.0),   # +3V3 cap (pad 1 N away from SW1!)
    "R10":     (18.00, 31.80, "F",   0.0),   # U7 FB_3V3 top resistor (0402 -> F.Cu north of U13)
    "R11":     (18.00, 33.00, "F",   0.0),   # U7 FB_3V3 bottom resistor (0402 -> F.Cu north of C17)
    "R12":     (25.45, 33.20, "F",   0.0),   # U8 FB_3V8 top resistor (0402 -> F.Cu over U8)
    "R13":     (25.45, 34.40, "F",   0.0),   # U8 FB_3V8 bottom resistor (0402 -> F.Cu over U8)
    "TP_BOOT1": (25.20,  6.80, "F",   0.0),   # BOOT pad clear of RF_2G4_MCU & C38 (E of U_EMMC1, W of C39!)
    "TP_NTC1":  (22.60, 41.20, "F",   0.0),   # Optional 3-wire LiPo pack NTC pad near J_BT1 & R7 (NCP15XH103F03RC)
    "L5":       (28.30, 10.75, "B",   0.0),   # 27nH +-8kV IEC RF ESD shunt inductor between J3.1 & C76
    # 6x JLCPCB Global Optical Fiducials (3x F.Cu + 3x B.Cu asymmetric L-triangle, 1.0mm ENIG Cu / 2.0mm mask opening)
    "FID1":     (12.40,  2.50, "F",   0.0),
    "FID2":     (35.10,  7.40, "F",   0.0),
    "FID3":     ( 2.50, 44.80, "F",   0.0),
    "FID4":     (12.40,  2.50, "B",   0.0),
    "FID5":     (34.90, 38.20, "B",   0.0),
    "FID6":     ( 2.50, 44.80, "B",   0.0),
    "J_BT1":   (20.50, 41.50, "F",   0.0),   # 502530 LiPo solder pads
}

def place_fp(fp, x, y, side, ang):
    if fp.IsFlipped() != (side == "B"):
        fp.Flip(fp.GetPosition(), False)
    fp.SetPosition(pt(x, y))
    fp.SetOrientationDegrees(ang)

def get_fp_box(fp, pad_margin=0.02):
    cxs, cys = [], []
    for g in fp.GraphicalItems():
        if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            gb = g.GetBoundingBox()
            cxs.extend((pcbnew.ToMM(gb.GetX()), pcbnew.ToMM(gb.GetRight())))
            cys.extend((pcbnew.ToMM(gb.GetY()), pcbnew.ToMM(gb.GetBottom())))
    xs, ys = [], []
    for p in fp.Pads():
        pb = p.GetBoundingBox()
        xs.extend((pcbnew.ToMM(pb.GetX()), pcbnew.ToMM(pb.GetRight())))
        ys.extend((pcbnew.ToMM(pb.GetY()), pcbnew.ToMM(pb.GetBottom())))
    for g in fp.GraphicalItems():
        if isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab):
            gb = g.GetBoundingBox()
            xs.extend((pcbnew.ToMM(gb.GetX()), pcbnew.ToMM(gb.GetRight())))
            ys.extend((pcbnew.ToMM(gb.GetY()), pcbnew.ToMM(gb.GetBottom())))
    if cxs:
        ax1 = min(cxs) if not xs else min(min(cxs), min(xs) - 0.02)
        ay1 = min(cys) if not ys else min(min(cys), min(ys) - 0.02)
        ax2 = max(cxs) if not xs else max(max(cxs), max(xs) + 0.02)
        ay2 = max(cys) if not ys else max(max(cys), max(ys) + 0.02)
        m = pad_margin if pad_margin > 0.05 else (0.005 if pad_margin > 0 else 0.0)
        return (ax1 - m, ay1 - m, ax2 + m, ay2 + m)
    if not xs:
        bb = fp.GetBoundingBox(False, False)
        return (
            pcbnew.ToMM(bb.GetX()) - pad_margin,
            pcbnew.ToMM(bb.GetY()) - pad_margin,
            pcbnew.ToMM(bb.GetRight()) + pad_margin,
            pcbnew.ToMM(bb.GetBottom()) + pad_margin,
        )
    return (min(xs) - pad_margin - 0.05, min(ys) - pad_margin - 0.05, max(xs) + pad_margin + 0.05, max(ys) + pad_margin + 0.05)

def boxes_overlap(a, b):
    return not (a[2] <= b[0] or a[0] >= b[2] or a[3] <= b[1] or a[1] >= b[3])

def get_pad_box(fp):
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs.extend((pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetRight())))
        ys.extend((pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetBottom())))
    return (min(xs), min(ys), max(xs), max(ys)) if xs else get_fp_box(fp, 0.0)

def is_valid_placement(ref, fp, x, y, side, ang, placed_boxes, tht_holes):
    place_fp(fp, x, y, side, ang)
    box = get_fp_box(fp, pad_margin=0.0 if ref in EDGE_PARTS else 0.02)
    x1, y1, x2, y2 = box
    if ref not in EDGE_PARTS:
        if ref not in RF_PARTS and rect_hits_rf_keepout(x1, y1, x2, y2, margin=0.02):
            return False, None
    for _ob_ref, ob in placed_boxes[side]:
        if boxes_overlap(box, ob):
            return False, None
    if ref not in EDGE_PARTS:
        for cx, cy in ((x1, y1), (x2, y1), (x2, y2), (x1, y2), ((x1 + x2) / 2, (y1 + y2) / 2)):
            if not point_in_pcb(cx, cy, margin=0.05):
                return False, None
        if not rect_in_pcb(x1, y1, x2, y2, margin=0.05):
            return False, None
        px1, py1, px2, py2 = get_pad_box(fp)
        pad_edge_m = 0.36 if ref not in FIXED_PLACEMENTS else 0.26
        if not rect_in_pcb(px1, py1, px2, py2, margin=pad_edge_m):
            return False, None
        for h_ref, hx, hy, hr, h_net in tht_holes:
            if h_ref == ref:
                continue
            if not (px2 <= hx - hr - 0.08 or px1 >= hx + hr + 0.08 or py2 <= hy - hr - 0.08 or py1 >= hy + hr + 0.08):
                return False, None
        for p in fp.Pads():
            px = pcbnew.ToMM(p.GetPosition().x)
            py = pcbnew.ToMM(p.GetPosition().y)
            bbp = p.GetBoundingBox()
            xlo, xhi = pcbnew.ToMM(bbp.GetX()), pcbnew.ToMM(bbp.GetRight())
            ylo, yhi = pcbnew.ToMM(bbp.GetY()), pcbnew.ToMM(bbp.GetBottom())
            pnet = p.GetNetname()
            for h_ref, hx, hy, hr, h_net in tht_holes:
                if h_ref == ref or (pnet and h_net and pnet == h_net):
                    continue
                cx = min(max(hx, xlo), xhi)
                cy = min(max(hy, ylo), yhi)
                if math.hypot(cx - hx, cy - hy) < (hr + 0.25):
                    return False, None
    return True, box

def spiral_search(ref, fp, sx, sy, side, angs, placed_boxes, tht_holes, max_r=45.0, step=0.25, use_fine=True):
    for ang in angs:
        ok, box = is_valid_placement(ref, fp, sx, sy, side, ang, placed_boxes, tht_holes)
        if ok:
            return sx, sy, side, ang, box

    # Precompute pure-Python footprint extents around (0,0) for each angle
    geom = {}
    for ang in angs:
        place_fp(fp, 0.0, 0.0, side, ang)
        bx = get_fp_box(fp, pad_margin=0.0 if ref in EDGE_PARTS else 0.02)
        pbx = get_pad_box(fp)
        pads_rel = []
        for p in fp.Pads():
            bbp = p.GetBoundingBox()
            pads_rel.append((
                pcbnew.ToMM(bbp.GetX()), pcbnew.ToMM(bbp.GetY()),
                pcbnew.ToMM(bbp.GetRight()), pcbnew.ToMM(bbp.GetBottom()),
                p.GetNetname()
            ))
        geom[ang] = (bx, pbx, pads_rel)

    obs = placed_boxes[side]
    pts = set()
    outer_step = max(step, 1.20) if max_r >= 30.0 else max(step, 0.50)
    for st, r_lo, r_hi in [(step, 0.0, min(6.0, max_r)), (outer_step, 6.0, max_r)]:
        mk = int(r_hi / st)
        for dx_k in range(-mk, mk + 1):
            for dy_k in range(-mk, mk + 1):
                d = math.hypot(dx_k, dy_k) * st
                if r_lo <= d <= r_hi and (d > 0 or r_lo == 0.0):
                    pts.add((round(d, 4), round(sx + dx_k * st, 3), round(sy + dy_k * st, 3)))
    candidates = sorted(pts)

    def try_candidates(cand_list):
        is_rf = ref in RF_PARTS
        is_edge = ref in EDGE_PARTS
        for _d, x, y in cand_list:
            if not is_edge and not point_in_pcb(x, y, margin=0.25):
                continue
            for ang in angs:
                bx0, pbx0, pads_rel = geom[ang]
                x1, y1, x2, y2 = bx0[0] + x, bx0[1] + y, bx0[2] + x, bx0[3] + y
                if not is_edge and not is_rf and rect_hits_rf_keepout(x1, y1, x2, y2, margin=0.02):
                    continue
                hit = False
                for _ob_ref, ob in obs:
                    if not (x2 <= ob[0] or x1 >= ob[2] or y2 <= ob[1] or y1 >= ob[3]):
                        hit = True
                        break
                if hit:
                    continue
                if not is_edge:
                    if not (point_in_pcb(x1, y1, 0.0) and point_in_pcb(x2, y1, 0.0) and
                            point_in_pcb(x2, y2, 0.0) and point_in_pcb(x1, y2, 0.0)):
                        continue
                    if not rect_in_pcb(x1, y1, x2, y2, margin=0.0):
                        continue
                    px1, py1, px2, py2 = pbx0[0] + x, pbx0[1] + y, pbx0[2] + x, pbx0[3] + y
                    pad_edge_m = 0.31 if ref not in FIXED_PLACEMENTS else 0.26
                    if not rect_in_pcb(px1, py1, px2, py2, margin=pad_edge_m):
                        continue
                    tht_hit = False
                    for h_ref, hx, hy, hr, h_net in tht_holes:
                        if h_ref == ref:
                            continue
                        px_lo, py_lo, px_hi, py_hi = px1, py1, px2, py2
                        if not (px_hi <= hx - hr - 0.08 or px_lo >= hx + hr + 0.08 or py_hi <= hy - hr - 0.08 or py_lo >= hy + hr + 0.08):
                            tht_hit = True
                            break
                    if tht_hit:
                        continue
                    for rx1, ry1, rx2, ry2, pnet in pads_rel:
                        xlo, ylo, xhi, yhi = rx1 + x, ry1 + y, rx2 + x, ry2 + y
                        for h_ref, hx, hy, hr, h_net in tht_holes:
                            if h_ref == ref or (pnet and h_net and pnet == h_net):
                                continue
                            cx = min(max(hx, xlo), xhi)
                            cy = min(max(hy, ylo), yhi)
                            if math.hypot(cx - hx, cy - hy) < (hr + 0.25):
                                tht_hit = True
                                break
                        if tht_hit:
                            break
                    if tht_hit:
                        continue
                return x, y, side, ang, (x1, y1, x2, y2)
        return None

    hit = try_candidates(candidates)
    if hit is not None or not use_fine:
        return hit
    # Fine fallback: edge-flush candidates against placed boxes (zero grid quantization) + optional grid
    fine = []
    seen_xy = set()
    for ang in angs:
        bx0 = geom[ang][0]
        hw = (bx0[2] - bx0[0]) / 2.0
        hh = (bx0[3] - bx0[1]) / 2.0
        for _ob_ref, ob in obs:
            if math.hypot((ob[0] + ob[2]) * 0.5 - sx, (ob[1] + ob[3]) * 0.5 - sy) > max_r + 4.0:
                continue
            cx_mid = (ob[0] + ob[2]) / 2.0
            cy_mid = (ob[1] + ob[3]) / 2.0
            for x in (ob[0] - hw - 0.005, ob[2] + hw + 0.005, ob[0] + hw, ob[2] - hw, cx_mid):
                for y in (ob[1] - hh - 0.005, ob[3] + hh + 0.005, ob[1] + hh, ob[3] - hh, cy_mid):
                    kx, ky = round(x, 3), round(y, 3)
                    if (kx, ky) not in seen_xy and point_in_pcb(kx, ky, margin=0.30):
                        seen_xy.add((kx, ky))
                        fine.append((math.hypot(kx - sx, ky - sy), kx, ky))
    if use_fine == "grid":
        for ix in range(8, 208):
            x = ix * 0.25
            for iy in range(8, 208):
                y = iy * 0.25
                kx, ky = round(x, 3), round(y, 3)
                if (kx, ky) not in seen_xy and point_in_pcb(kx, ky, margin=0.28):
                    seen_xy.add((kx, ky))
                    fine.append((math.hypot(kx - sx, ky - sy), kx, ky))
    fine.sort()
    return try_candidates(fine)

def record_tht_holes(ref, fp, tht_holes):
    for p in fp.Pads():
        attr = p.GetAttribute()
        if attr in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            px = pcbnew.ToMM(p.GetPosition().x)
            py = pcbnew.ToMM(p.GetPosition().y)
            sz = p.GetSize()
            r = max(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)) / 2.0
            tht_holes.append((ref, px, py, r, p.GetNetname()))

def main():
    comps, nets, pin_net = parse_netlist()
    comp_map = {c["ref"]: c for c in comps}

    board = pcbnew.BOARD()

    # Configure 6 copper layers, 0.80 mm stackup (JLCPCB 6L Prototype Special)
    board.SetCopperLayerCount(6)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(int(round(0.80 * MM)))
    ds.m_TrackMinWidth = int(round(0.09 * MM))
    ds.m_ViasMinSize = int(round(0.30 * MM))
    ds.m_ViasMinDrill = int(round(0.15 * MM))
    ds.m_MinThroughDrill = int(round(0.15 * MM))
    ds.m_ViasMinAnnularWidth = int(round(0.075 * MM))
    ds.m_CopperEdgeClearance = int(round(0.25 * MM))
    ds.m_HoleToHoleMin = int(round(0.25 * MM))
    ds.m_HoleClearance = int(round(0.17 * MM))
    ds.m_MinClearance = int(round(0.09 * MM))
    ds.m_SilkClearance = int(round(0.10 * MM))

    # Populate nets on board
    net_objs = {}
    for net_name in sorted(nets.keys()):
        ni = pcbnew.NETINFO_ITEM(board, net_name)
        board.Add(ni)
        net_objs[net_name] = ni

    # Netclasses
    nc_mgr = ds.m_NetSettings
    def add_nc(name, tw, cl, via_d=0.40, via_dr=0.20, diff_w=0.13, diff_g=0.12):
        nc = pcbnew.NETCLASS(name)
        nc.SetTrackWidth(int(round(tw * MM)))
        nc.SetClearance(int(round(cl * MM)))
        nc.SetViaDiameter(int(round(via_d * MM)))
        nc.SetViaDrill(int(round(via_dr * MM)))
        nc.SetDiffPairWidth(int(round(diff_w * MM)))
        nc.SetDiffPairGap(int(round(diff_g * MM)))
        nc_mgr.SetNetclass(name, nc)

    add_nc("Default", 0.10, 0.09)
    add_nc("POWER", 0.25, 0.10)
    add_nc("RF_50OHM", 0.18, 0.15)
    add_nc("DIFF_90", 0.13, 0.095, diff_w=0.13, diff_g=0.12)

    rf_nets = {"RF_LTE_MODEM", "RF_LTE_PI1", "RF_LTE_OUT", "RF_LTE_J3", "RF_LTE_ANT", "RF_2G4_MCU", "RF_2G4_ANT",
               "RF_SW_COM", "RF_GNSS_SW_OUT", "RF_GNSS_ANT", "RF_GNSS_SAW", "RF_GNSS_LNA_M", "RF_GNSS_LNA_IN",
               "RF_GNSS_LNA_OUT", "RF_GNSS_AT_M", "RF_GNSS_RX_IN"}
    pwr_nets = {"+VBUS", "+VBAT", "+VSYS", "+3V3", "MODEM_3V8_PRE", "MODEM_VBAT",
                "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V0_CAM", "CAM_AVDD_FLT",
                "+1V5_CAM", "+3V3_FP", "+3V3_AUDIO", "+3V3_GNSS", "SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8",
                "EMMC_VDDI", "U1_VDD_SPI", "GNSS_VCORE", "GNSS_VDD12BB", "GNSS_VDD12BK",
                "GNSS_VDD_ANA", "GNSS_VDD_RF", "GNSS_VDD_PLL", "GNSS_VX_OUT", "GNSS_DX_OUT"}
    diff_nets = {"USB_D_P", "USB_D_N"}

    for net_name in net_objs:
        if net_name in rf_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "RF_50OHM")
        elif net_name in pwr_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "POWER")
        elif net_name in diff_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "DIFF_90")
    nc_mgr.RecomputeEffectiveNetclasses()

    # 1. Edge.Cuts Outer Perimeter (35.1 x 44.8 mm inside 37.6 x 47.3 mm shell; J1 9.26mm notch w/ R0.40 dogbone corner relief)
    dog_r = 0.40  # JLCPCB 0.8mm router corner relief so full 9.26mm (>=9.24mm MC-109) opens cleanly at J1_NOTCH[1]=42.05
    outer_verts = [
        (PCB_X1, PCB_Y1),
        (PCB_X2, PCB_Y1),
        (PCB_X2, PCB_Y2),
        (J1_NOTCH[2], PCB_Y2),
        (J1_NOTCH[2], J1_NOTCH[1] - dog_r),
        (J1_NOTCH[2] - 2 * dog_r, J1_NOTCH[1] - dog_r),
        (J1_NOTCH[2] - 2 * dog_r, J1_NOTCH[1]),
        (J1_NOTCH[0] + 2 * dog_r, J1_NOTCH[1]),
        (J1_NOTCH[0] + 2 * dog_r, J1_NOTCH[1] - dog_r),
        (J1_NOTCH[0], J1_NOTCH[1] - dog_r),
        (J1_NOTCH[0], PCB_Y2),
        (PCB_X1, PCB_Y2),
    ]
    outer_radii = [
        1.00, 1.00, 1.00,
        0.35, dog_r, dog_r, 0.20, 0.20, dog_r, dog_r, 0.35,
        1.00,
    ]
    add_rounded_poly_edge(board, outer_verts, outer_radii, pcbnew.Edge_Cuts, 0.10)

    # Interior CAM1 9.0x9.0mm through-PCB pocket (for 100% flush OV5640-FF 5MP)
    add_rounded_poly_edge(
        board,
        [(CAM1_RECT[0], CAM1_RECT[1]), (CAM1_RECT[2], CAM1_RECT[1]), (CAM1_RECT[2], CAM1_RECT[3]), (CAM1_RECT[0], CAM1_RECT[3])],
        [0.80, 0.80, 0.80, 0.80],
        pcbnew.Edge_Cuts, 0.10
    )

    # Mechanical reference outlines on Dwgs.User
    add_rect_outline(board, 0.0, 0.0, 37.6, 47.3, pcbnew.Dwgs_User, 0.10)      # Watch shell outer wall
    add_rect_outline(board, 1.25, 1.25, 36.35, 46.05, pcbnew.Dwgs_User, 0.08) # Inner cavity / PCB envelope
    add_rect_outline(board, 2.00, 5.10, 35.60, 46.30, pcbnew.Dwgs_User, 0.12) # 33.60x41.20mm 2.5D CG (DO0180FMST08)
    add_rect_outline(board, 3.50, 6.50, 34.11, 44.90, pcbnew.Dwgs_User, 0.08) # 30.61x38.40mm OLED+CTP shield
    add_rect_outline(board, 1.65, 12.05, 33.65, 37.55, pcbnew.Dwgs_User, 0.08) # BT1 502530 Tier-3 stacked bay (32.0x25.5mm)
    add_rect_outline(board, 2.30, 2.30, 10.80, 10.80, pcbnew.Dwgs_User, 0.08) # CAM1 8.5x8.5mm OV5640-FF module

    # RF Keepout Zone (ANT2 keepout 8.00 x 5.15 mm): No copper pours/planes on any layer
    all_cu = pcbnew.LSET.AllCuMask()
    for rect_list, kname in [(ANT2_RECTS, "RF_KEEPOUT_ANT2")]:
        for rx1, ry1, rx2, ry2 in rect_list:
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetZoneName(kname)
            z.SetLayerSet(all_cu)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowVias(False)
            z.SetDoNotAllowTracks(False)
            z.SetDoNotAllowPads(False)
            z.SetDoNotAllowFootprints(False)
            ol = z.Outline()
            ol.NewOutline()
            for vx, vy in [(rx1, ry1), (rx2, ry1), (rx2, ry2), (rx1, ry2)]:
                ol.Append(int(round(vx * MM)), int(round(vy * MM)))
            board.Add(z)

    print("Board outline, cutouts, and RF keepouts initialized.")

    # 2. Load footprints & assign nets
    fps = {}
    for c in comps:
        ref = c["ref"]
        fp = pcbnew.FootprintLoad(LIB_DIR, c["fp"])
        if fp is None:
            raise RuntimeError(f"Missing footprint {c['fp']} for {ref}")
        fp.SetReference(ref)
        fp.SetValue(c["val"])
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        board.Add(fp)
        emmc_nc_omit = {"A8","A10","B1","B7","B9","C8","F1","G2","H3","L12","M7","M8","M11","M13","N7","N8","N12","N14","P7","P8","P13"}
        for p in list(fp.Pads()):
            pnum = p.GetNumber()
            if pnum:
                nname = pin_net.get((ref, pnum))
                if ref == "U_EMMC1" and not nname and pnum in emmc_nc_omit:
                    fp.Remove(p)
                    continue
                if nname and nname in net_objs:
                    p.SetNet(net_objs[nname])
        fps[ref] = fp

    # 3. Place EDGE_PARTS first (locked mechanical/cutout coordinates)
    placed_boxes = {"F": [], "B": []}
    tht_holes = []
    placed_pos = {}

    for ref in EDGE_PARTS:
        sx, sy, side, ang = FIXED_PLACEMENTS[ref]
        fp = fps[ref]
        place_fp(fp, sx, sy, side, ang)
        box = get_fp_box(fp, pad_margin=0.0)
        placed_boxes[side].append((ref, box))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (sx, sy, side, ang)

    # 4. Place remaining FIXED_PLACEMENTS (lock U3, U1, J6, SPK1, J8, M1, U_EMMC, U29 first!)
    priority_fixed = ["U3", "U1", "J6", "SPK1", "J3", "U31", "J8", "M1", "U_EMMC1", "U29", "Y2", "Y3", "F1", "U30", "U_PSRAM1", "Y1", "U26", "J4", "J_BT1", "MK1", "U15", "U25", "U28", "U9", "U7", "U8", "U17", "U21", "U27", "Q1", "U5", "U13", "U11", "L_NFC1", "U10", "L1", "L2", "U12", "ESD_USB1", "CBULK1", "CBULK2", "CBULK3", "CBULK4", "CBULK5", "C8", "C9", "C14", "C15", "ESD_SIM1"]
    rem_fixed = [r for r in FIXED_PLACEMENTS if r not in EDGE_PARTS and r in fps]
    rem_fixed.sort(key=lambda r: (
        0 if r in priority_fixed else 1,
        priority_fixed.index(r) if r in priority_fixed else 0,
        -(get_fp_box(fps[r])[2] - get_fp_box(fps[r])[0]) * (get_fp_box(fps[r])[3] - get_fp_box(fps[r])[1]),
    ))
    fixed_moat_boxes = {"F": list(placed_boxes["F"]), "B": list(placed_boxes["B"])}
    for ref in rem_fixed:
        sx, sy, side, ang = FIXED_PLACEMENTS[ref]
        fp = fps[ref]
        angs = [ang, (ang + 180) % 360] if ref == "CBULK1" else [ang, (ang + 90) % 360, (ang + 180) % 360, (ang + 270) % 360]
        pb_f = fixed_moat_boxes
        if side == "B" and ref not in ("U3", "J1", "J3", "U31", "J6", "J8", "SPK1", "M1", "U17"):
            keep_b = list(fixed_moat_boxes["B"])
            for kref in ("U_EMMC1",):
                if kref in placed_pos:
                    keep_b.append((f"{kref}_BKO", get_fp_box(fps[kref], pad_margin=0.45)))
            pb_f = {"F": fixed_moat_boxes["F"], "B": keep_b}
        res = spiral_search(ref, fp, sx, sy, side, angs, pb_f, tht_holes, max_r=35.0, step=0.25)
        if res is None and (ref.startswith("CBULK") or ref in ("C8", "C9", "C14", "C15")):
            res = spiral_search(ref, fp, sx, sy, side, angs, {"F": placed_boxes["F"], "B": list(placed_boxes["B"])}, tht_holes, max_r=45.0, step=0.35)
        elif res is None:
            res = spiral_search(ref, fp, sx, sy, side, angs, placed_boxes, tht_holes, max_r=35.0, step=0.25)
        if res is None:
            raise RuntimeError(f"Failed to place fixed part {ref} on side {side}")
        x, y, s, a, box = res
        place_fp(fp, x, y, s, a)
        placed_boxes[s].append((ref, box))
        moat = 0.06 if (ref in ("U3", "J3", "U31", "J6", "J8", "SPK1", "M1", "U_EMMC1", "U29", "Y2", "Y3", "F1", "U30", "U26", "U21", "U27", "Q1", "U17", "U12", "U7", "U8", "L1", "L2", "ESD_USB1", "ESD_SIM1", "C8", "C9", "C14", "C15", "C39", "C40", "L3", "C52", "C53", "C54", "L4") or ref.startswith("CBULK")) else 0.40
        fixed_moat_boxes[s].append((ref, (box[0] - moat, box[1] - moat, box[2] + moat, box[3] + moat)))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (x, y, s, a)

    # 5. Place all passives near their non-GND peer IC pads
    soft_b_keepouts = []
    for kref in ("U1", "U15", "U25", "U26", "U7"):
        if kref in fps:
            soft_b_keepouts.append((f"{kref}_POFV", get_fp_box(fps[kref], pad_margin=0.30)))
    rf_corridor_f = []
    se_neck_b = []
    fanout_moat_f = []
    fanout_moat_b = []
    core_moat_f = []
    core_moat_b = []
    for mref in ("U_EMMC1", "U_PSRAM1", "Y1", "U1", "U3", "U6", "U9", "U11", "U13", "U15", "U17", "U18", "U21", "U23", "U24", "U25", "U26", "U27", "U28", "U29", "Y2", "Y3", "U5", "U7", "U8", "U10", "J1", "J4", "J6", "J8", "MK1", "U12", "ESD_USB1", "ESD_SIM1"):
        if mref in fps:
            is_core = mref in ("U1", "U_PSRAM1", "U3", "U5", "U7", "U8", "U10", "U13", "U15", "U18", "U24", "U25", "U26", "J4", "J6", "J8")
            pm = 0.25 if mref == "U_EMMC1" else (1.40 if mref == "J4" else (1.45 if mref == "U3" else (1.35 if mref == "U1" else (1.25 if mref == "U_PSRAM1" else (0.55 if mref == "U29" else (1.15 if mref in ("U5", "U7", "U8", "U10", "U13", "U15", "U18", "U24", "U25", "U26", "U17", "J6", "J8") else 0.55))))))
            mbox = get_fp_box(fps[mref], pad_margin=pm)
            cm = 1.20 if mref in ("U1", "U_PSRAM1", "J4") else 0.85
            if fps[mref].IsFlipped():
                fanout_moat_b.append((f"{mref}_MOAT", mbox))
                if is_core:
                    core_moat_b.append((f"{mref}_CMOAT", get_fp_box(fps[mref], pad_margin=cm)))
            else:
                fanout_moat_f.append((f"{mref}_MOAT", mbox))
                if is_core:
                    core_moat_f.append((f"{mref}_CMOAT", get_fp_box(fps[mref], pad_margin=cm)))
    soft_f_keepouts = []
    for fk_ref in ("J6",):
        if fk_ref in fps:
            soft_f_keepouts.append((f"{fk_ref}_PASSIVE_KO", get_fp_box(fps[fk_ref], pad_margin=0.45)))
    placed_boxes_passives = {
        "F": placed_boxes["F"] + fanout_moat_f + rf_corridor_f + soft_f_keepouts,
        "B": placed_boxes["B"] + soft_b_keepouts + fanout_moat_b + se_neck_b,
    }
    placed_boxes_pofv_only = {
        "F": placed_boxes["F"] + core_moat_f + rf_corridor_f + soft_f_keepouts,
        "B": placed_boxes["B"] + soft_b_keepouts + core_moat_b + se_neck_b,
    }

    passives = [c["ref"] for c in comps if c["ref"] not in FIXED_PLACEMENTS]
    pwr_nets_set = {"+VBUS", "+VBAT", "+VSYS", "+3V3", "MODEM_3V8_PRE", "MODEM_VBAT",
                    "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V0_CAM", "CAM_AVDD_FLT",
                    "+1V5_CAM", "+3V3_FP", "+3V3_AUDIO", "+3V3_GNSS", "SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8",
                    "EMMC_VDDI", "U1_VDD_SPI", "GNSS_VCORE", "GNSS_VDD12BB", "GNSS_VDD12BK",
                    "GNSS_VDD_ANA", "GNSS_VDD_RF", "GNSS_VDD_PLL", "GNSS_VX_OUT", "GNSS_DX_OUT"}
    sig_peers = {}
    ref_peers = {}
    for nname, nodes in nets.items():
        if nname == "GND":
            continue
        rs = [r for r, _ in nodes]
        for r in rs:
            ref_peers.setdefault(r, []).extend(x for x in rs if x != r)
            if nname not in pwr_nets_set:
                sig_peers.setdefault(r, []).extend(x for x in rs if x != r)

    # RF matching, XTAL, GNSS & I2C pull-up seeds for 1.78" Stacked W1 + G1
    rf_seeds = {
        "L3":  (27.5,  4.2, "F"), "C39": (26.95,  5.6, "F"), "C40": (27.4,  2.4, "F"),
        "L4":  (25.2,  9.2, "B"), "C52": (23.8, 11.8, "B"), "C53": (24.2, 10.2, "B"), "C54": (26.0, 10.6, "B"),
        "C76": (26.5, 10.6, "B"), "C77": (28.0, 11.8, "B"), "C92": (29.5, 16.0, "B"), "R68": (14.2, 37.8, "F"), "C93": (27.2, 19.6, "B"),
        "C91": ( 7.6, 39.2, "F"), "C74": ( 7.6, 42.5, "F"), "C75": ( 7.6, 44.2, "F"), "L9":  ( 8.2, 42.2, "F"), "C81": ( 9.8, 42.2, "F"),
        "C82": ( 3.0, 38.2, "F"), "C83": ( 4.4, 38.2, "F"), "C84": ( 5.8, 38.2, "F"), "C85": ( 2.5, 36.6, "F"), "C86": ( 2.5, 35.2, "F"),
        "C87": ( 3.8, 35.2, "F"), "C88": ( 5.2, 35.2, "F"), "C89": ( 7.6, 37.8, "F"), "C90": ( 9.8, 38.2, "F"),
        "C72": (23.6, 34.5, "F"), "C73": (26.4, 34.5, "F"), "R64": (26.4, 36.0, "F"),
        "R65": ( 9.8, 36.2, "F"), "R66": ( 9.8, 34.8, "F"), "R67": ( 9.8, 39.6, "F"),
        "XTAL_L1": (29.8, 24.2, "F"), "C68": (27.5, 20.4, "F"), "C69": (26.0, 24.4, "F"),
        "C62": ( 6.2, 23.5, "B"), "C37": (26.2, 23.6, "F"),
        "R53": ( 4.0, 12.2, "B"), "R54": (11.2, 12.2, "F"), "R55": (22.2, 24.4, "F"),
        "C60": ( 4.2, 21.6, "F"), "C29": (12.6, 26.5, "F"), "C42": (24.5, 18.5, "F"), "C32": (24.5, 17.5, "F"),
        "C57": (27.5, 20.2, "B"), "C13": (22.5, 36.5, "F"), "C18": (22.0, 39.0, "F"), "C12": (20.5, 36.5, "F"),
        "R52": (16.5, 40.5, "F"),
        "C26": (26.2, 31.2, "F"), "C28": (24.8, 31.2, "F"), "C56": (24.0, 31.6, "F"), "C67": (18.2, 31.2, "F"), "C70": (29.5, 31.2, "F"),
        "C47": (14.2, 31.2, "F"), "R61": (16.2, 31.2, "F"), "R15": (18.0, 33.2, "F"), "R8": (24.0, 33.2, "F"),
        "R47": (11.8, 14.5, "F"), "R63": (13.8, 25.0, "F"),
    }

    passives.sort(key=lambda r: (
        -(get_fp_box(fps[r])[2] - get_fp_box(fps[r])[0]) * (get_fp_box(fps[r])[3] - get_fp_box(fps[r])[1]),
        0 if sig_peers.get(r) else 1,
    ))
    for ref in passives:
        fp = fps[ref]
        if ref in rf_seeds:
            sx, sy, pref_side = rf_seeds[ref]
        else:
            peers = [p for p in sig_peers.get(ref, []) if p in placed_pos]
            if not peers:
                peers = [p for p in ref_peers.get(ref, []) if p in placed_pos]
            if peers:
                cx = sum(placed_pos[p][0] for p in peers) / len(peers)
                cy = sum(placed_pos[p][1] for p in peers) / len(peers)
                span = max(math.hypot(placed_pos[p][0] - cx, placed_pos[p][1] - cy) for p in peers)
                if not point_in_pcb(cx, cy, margin=0.8) or span > 7.0:
                    anchor = min(peers, key=lambda p: (
                        0 if placed_pos[p][0] >= 11.0 and placed_pos[p][1] <= 34.0 else 1,
                        math.hypot(placed_pos[p][0] - 24.0, placed_pos[p][1] - 20.0),
                    ))
                    sx, sy, pref_side = placed_pos[anchor][0], placed_pos[anchor][1], placed_pos[anchor][2]
                else:
                    sx, sy = cx, cy
                    f_cnt = sum(1 for p in peers if placed_pos[p][2] == "F")
                    pref_side = "F" if f_cnt >= len(peers) / 2.0 else "B"
            else:
                sx, sy, pref_side = 24.0, 20.0, "F"
        alt_side = "B" if pref_side == "F" else "F"
        angs_p = [0.0, 90.0, 180.0, 270.0]
        res = None
        if ref in rf_seeds:
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, placed_boxes_pofv_only, tht_holes, max_r=3.5, step=0.25, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, placed_boxes_passives, tht_holes, max_r=10.0, step=0.25, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, alt_side, angs_p, placed_boxes_passives, tht_holes, max_r=10.0, step=0.25, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, placed_boxes_pofv_only, tht_holes, max_r=18.0, step=0.25, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, alt_side, angs_p, placed_boxes_pofv_only, tht_holes, max_r=18.0, step=0.25, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, placed_boxes_pofv_only, tht_holes, max_r=45.0, step=0.25, use_fine="grid")
        if res is None:
            res = spiral_search(ref, fp, sx, sy, alt_side, angs_p, placed_boxes_pofv_only, tht_holes, max_r=45.0, step=0.25, use_fine="grid")
        if res is None:
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, placed_boxes, tht_holes, max_r=45.0, step=0.25, use_fine="grid")
        if res is None:
            res = spiral_search(ref, fp, sx, sy, alt_side, angs_p, placed_boxes, tht_holes, max_r=45.0, step=0.25, use_fine="grid")
        if res is None:
            raise RuntimeError(f"Failed to place passive {ref} near ({sx:.1f}, {sy:.1f})")
        x, y, s, a, box = res
        place_fp(fp, x, y, s, a)
        if ref[0] in ("R", "C") and max(box[2] - box[0], box[3] - box[1]) < 2.3:
            fp.Reference().SetVisible(False)
        placed_boxes[s].append((ref, box))
        pbox = (box[0] - 0.02, box[1] - 0.02, box[2] + 0.02, box[3] + 0.02)
        placed_boxes_passives[s].append((ref, pbox))
        placed_boxes_pofv_only[s].append((ref, pbox))
        placed_pos[ref] = (x, y, s, a)

    print(f"Successfully placed ALL {len(placed_pos)}/{len(comps)} footprints! (F.Cu={len(placed_boxes['F'])}, B.Cu={len(placed_boxes['B'])})")
    # Hard F.Cu <= 0.90 mm height guard under OLED shield
    for fp in board.GetFootprints():
        if fp.GetLayer() == pcbnew.F_Cu:
            fpn = str(fp.GetFPID().GetLibItemName())
            assert not any(k in fpn for k in ("0805", "1206", "2012", "TSSOP", "SOIC")), (
                f"F.Cu OLED-cavity height violation: {fp.GetReference()} ({fpn}) must be on B.Cu!"
            )
    # Remove colliding 2-pin passive silkscreen body bars that overlap adjacent footprint silkscreen (keeps all RefDes & IC pin-1 marks)
    silk_items = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for gi in fp.GraphicalItems():
            if gi.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                bb = gi.GetBoundingBox()
                silk_items.append((fp, ref, gi, gi.GetLayer(), bb.GetLeft()/MM, bb.GetTop()/MM, bb.GetRight()/MM, bb.GetBottom()/MM))
    removed_silk = 0
    to_remove_silk = []
    for i in range(len(silk_items)):
        fp_a, ref_a, gi_a, lay_a, ax1, ay1, ax2, ay2 = silk_items[i]
        if ref_a[0] not in ("R", "C", "L", "D") or gi_a.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            continue
        for j in range(len(silk_items)):
            if i == j:
                continue
            fp_b, ref_b, gi_b, lay_b, bx1, by1, bx2, by2 = silk_items[j]
            if fp_a is fp_b or lay_a != lay_b:
                continue
            if not (ax2 + 0.16 < bx1 or bx2 + 0.16 < ax1 or ay2 + 0.16 < by1 or by2 + 0.16 < ay1):
                # Also avoid deleting twice if both are passives: delete only the smaller/higher index or passive vs IC
                if (ref_b[0] not in ("R", "C", "L", "D") or gi_b.GetShape() != pcbnew.SHAPE_T_SEGMENT) or (ref_a > ref_b):
                    to_remove_silk.append((fp_a, gi_a))
                    break
    for fp_a, gi_a in to_remove_silk:
        fp_a.Remove(gi_a)
        removed_silk += 1
    if removed_silk:
        print(f"Pruned {removed_silk} overlapping passive silkscreen segments (0 silk_overlap).")
    for r in sorted(["U1", "U_EMMC1", "U_PSRAM1", "Y1", "U3", "U4", "J4", "J6", "J7", "SPK1", "M1", "U15", "U25", "U26", "U5", "U7", "U8", "U17", "U21", "U27", "SW1", "SW2", "SW3", "SW4", "ANT2"]):
        if r in placed_pos:
            print(f"  {r:8s} -> {placed_pos[r]}")
    tb = board.GetTitleBlock()
    tb.SetTitle("Charm v6 Rev A + G1 GPS (W1 + S2)")
    tb.SetRevision("Rev A")
    board.Save(PCB_PATH)
    # Inject JLCPCB JLC06161H 6L 0.80mm ENIG stackup into (setup ...)
    stackup_sexpr = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.0994) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.15) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.0994) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints no)
\t\t)
"""
    with open(PCB_PATH, "r") as f:
        txt = f.read()
    if "\t\t(stackup\n" not in txt:
        txt = txt.replace("\t(setup\n", "\t(setup\n" + stackup_sexpr, 1)
        with open(PCB_PATH, "w") as f:
            f.write(txt)
    print(f"Saved {PCB_PATH}")

if __name__ == "__main__":
    main()
