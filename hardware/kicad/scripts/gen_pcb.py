#!/usr/bin/env python3
"""Generate 8-layer routed KiCad 10 PCB (charm.kicad_pcb) for Charm v6 1.78" Stacked W1-ZS-290 (37.6x47.3x13.35mm).

Architecture (v25 Option 2E 8L JLC08101H-3313 1.00mm ENIG):
  - 35.1 x 44.8 mm 8-layer PCB (1.00 mm JLCPCB JLC08101H-3313 ENIG) inside 37.6 x 47.3 mm watch shell
    (X in [1.25, 36.35], Y in [1.25, 46.05], 1,455.6 mm^2 net FR4).
  - Edge.Cuts outer contour + zero BT1 PCB cutout (TinyCircuits TY552325 290mAh LiPo stacked in Tier 3 behind B.Cu, mating J_BT1 C2845370 zero-solder)
    + bottom-right J1 USB-C mid-mount notch (24.87..34.13, 39.75..46.05)
    + top-left 9.0 x 9.0 mm OV5640-FF CAM1 through-PCB pocket (2.05..11.05, 2.05..11.05), all R >= 0.80 mm.
  - RF keepout rule_area zone: ANT2 2.4 GHz (28.35..36.35, 1.25..6.40 = 8.00 x 5.15 mm, 0.0 mm^2 DO0180FMST08 overlap).
  - Exact netlist import from charm.kicad_sch via kicad-cli (100% ERC/BOM sync).
  - Collision-verified F.Cu (<= 0.90 mm thin under DISP1; ESD_SIM1 on B.Cu beside J8) and B.Cu (<= 2.40 mm under BT1; SPK1 top-center above BT1; J_BT1/M1/J_NFC1..2 zero-solder).
  - 8-layer routing (JLC08101H-3313 1.00mm ENIG):
      L1 (F.Cu)  : Thin ICs + passives + 50-ohm CPWG RF (0.115mm) + local fanout + GND pour
      L2 (In1.Cu): 100% Pure monolithic GND reference plane (0.000mm non-GND)
      L3 (In2.Cu): High-speed signal & bus routing (QSPI, DVP, SDMMC, SPI, I2C, UART)
      L4 (In3.Cu): Orthogonal signal + local PDN routing
      L5 (In4.Cu): Signal + PDN5 copper routing
      L6 (In5.Cu): Low-impedance PDN5 islands (+VBAT, MODEM_3V8_PRE) + sparse signal routing
      L7 (In6.Cu): 100% Pure monolithic GND reference plane (0.000mm non-GND)
      L8 (B.Cu)  : Tall parts (U3, J8, ESD_SIM1, J_BT1, M1, J_NFC1/2, J1, J6, SW1-4) + GND pour
"""

import heapq
import json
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
J1_NOTCH  = (24.87, 39.85, 34.13, 46.05) # 9.26 x 6.20 mm USB-C mid-mount cutout (>=9.24mm MC-109-C16-EP16, +0.10mm behind Y=39.95 housing, +0.30mm past Y=39.55 pads, S1 clears +0.49mm)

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
        if 0 < dx_c <= r_fillet and 0 < dy_c <= r_fillet and math.hypot(dx_c, dy_c) > (r_fillet - margin):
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
        def _prop(k):
            m = re.search(rf'\(property\s+\(name "{k}"\)\s+\(value "([^"]*)"\)\)', body)
            if m:
                return m.group(1)
            m = re.search(rf'\(field\s+\(name "{k}"\)\s+"([^"]*)"\)', body)
            return m.group(1) if m else ""
        comps.append({
            "ref": ref,
            "val": val,
            "fp": fp_name.split(":")[1],
            "lcsc": _prop("LCSC"),
            "mpn": _prop("MPN") or val,
            "mfr": _prop("Manufacturer"),
            "bom_type": _prop("BOM_Type"),
        })

    nets_sec = txt[txt.find("\t(nets\n"):]
    net_blocks = re.findall(
        r"\t\t\(net\n\t\t\t\(code \"(\d+)\"\)\n\t\t\t\(name \"([^\"]+)\"\)(.*?)\n\t\t\)",
        nets_sec,
        re.S,
    )
    nets = {}
    pin_net = {}
    unconn_nets = {}
    for _code, name, body in net_blocks:
        nodes = re.findall(r"\(ref \"([^\"]+)\"\)\s+\(pin \"([^\"]+)\"", body)
        if name.startswith("unconnected-"):
            if nodes:
                unconn_nets[name] = nodes
                for r, p in nodes:
                    pin_net[(r, p)] = name
            continue
        if len(nodes) < 2:
            continue
        nets[name] = nodes
        for r, p in nodes:
            pin_net[(r, p)] = name
    return comps, nets, pin_net, unconn_nets

# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# 3. Hand-Crafted Seed Placement Table (All Non-Passive Components)
#    F.Cu <= 0.90 mm thin (under CFAL368448A0); B.Cu holds tall/edge-switch/FPC/modem.
# ---------------------------------------------------------------------------
EDGE_PARTS = {"J1", "SW1", "SW2", "SW3", "SW4", "ANT2"}
RF_PARTS = {"ANT2", "L3", "C39", "C40"}

FIXED_PLACEMENTS = {
    # --- B.Cu (<= 2.40 mm under BT1; SPK1 top-center above BT1; U7/U8/L1/L2 co-located for 0-via SW bars) ---
    "J1":       (29.50, 39.20, "B", 180.0),   # Mid-mount USB-C (MC-109-C16-EP16 exact: S1 @ X=23.88/35.12, Y=40.35/44.35; clears notch +0.49mm, X2 +0.73mm, Y2 +0.75mm)
    "SW1":      (34.57,  9.50, "B", 270.0),   # Right-edge TALK button (rot=270: actuator OUTWARD +X east to 37.45mm; clears ANT2 Y=6.40)
    "SW2":      (34.57, 15.60, "B", 270.0),   # Right-edge SNAP button (rot=270: actuator OUTWARD +X east to 37.45mm)
    "SW4":      (34.57, 21.70, "B", 270.0),   # Right-edge POWER button (rot=270: actuator OUTWARD +X east to 37.45mm; clears SW3 +-5.30 tabs)
    "SW3":      (34.55, 30.85, "B", 270.0),   # Right-edge PRIVACY SP3T slide (K3-1311S-F1: +-3.0/+-1.5 leads, +-5.30 tabs, 2x 0.90mm NPTH)
    "SPK1":     (19.30,  7.55, "B",   0.0),   # HDK-150808ZA-8P (+-6.875mm opposite-end spring pads; 100% frozen at 1a7a96b)
    "J6":       ( 4.15, 19.95, "B", 270.0),   # XUNPU FPC-05F-24PH15 24P OV5640-FF bottom-contact DVP FPC (k->25-k remap)
    "U3":       (18.20, 21.00, "B",   0.0),   # EG800Q-NA 15.8x17.7x2.40mm (Y=12.15..29.85)
    "J8":       ( 8.33, 38.70, "B",   0.0),   # XUNPU SMN-305-ARP7 (C720512) 4FF Nano-SIM (13.1x14.5x1.40mm; F-07 +0.25mm S so 8.80mm shield/SW pitch clears CBULK2/ESD_SIM1/FID4 & 0.30mm C1..C7 pad-to-Edge.Cuts)
    "M1":       (29.10, 26.65, "B", 270.0),   # KOTL Z3OC1T8219731 JLCPCB-SMT ERM (C2894731, 3.60mm H, +1.65mm E of BT1; clears C52 RF_LTE 100% frozen!)
    "J3":       (30.00,  9.12, "B",   0.0),   # U.FL populated for B2 BW4GFNX39-15B1 (C496569) (strictly south of ANT2 Y=6.40 keepout!)
    "U27":      (30.05, 36.01, "B", 270.0),   # RT9013-15GB SOT-23-5 (+1V5_CAM, rot=270, exact 1a7a96b Y=36.01 clears USB_D_P via @ 28.62,38.05!)
    "C62":      (27.63, 33.53, "B",  90.0),   # +1V5_CAM output cap (B.Cu right beside U27, clears U8/C14/C15!)
    "J_BT1":    (17.45, 43.47, "B", 180.0),   # HCTL HC-1.0-2PLT JST-SH 1.0mm 2P vertical SMD battery header (C2845370, 4.40mm H; F-01 rot=180 on B.Cu: JST Pin1=GND Black '-' @16.95,42.02 west, Pin2=+VBAT Red '+' @17.95,42.02 east matching TinyCircuits ASR00007!)
    "J_NFC1":   (16.20, 39.88, "B",   0.0),   # YIYUAN YTC1P-6030-01 SMD pogo pin #1 (C5221285, 7.50-7.83mm working H, 2.50mm exact Molex pitch w/ J_NFC2 -> rear-lid L_NFC1!)
    "J_NFC2":   (18.70, 39.88, "B",   0.0),   # YIYUAN YTC1P-6030-01 SMD pogo pin #2 (C5221285, 7.50-7.83mm working H, 2.50mm exact Molex pitch w/ J_NFC1 -> rear-lid L_NFC1!)
    "U7":       (17.35, 32.75, "B", 180.0),   # TPS63020DSJR 3.3V (rot=180: SW1=SW, SW2=SE facing L1 for 1.2mm 0-via 0.85mm SW bars!)
    "L1":       (17.35, 36.80, "B",   0.0),   # YSMC0320H-1R5MB 3.3V inductor (pad 1=SW1 W, pad 2=SW2 E facing U7!)
    "U8":       (24.90, 32.35, "B", 180.0),   # TPS63020DSJR 3.8V (rot=180: SW1=SW, SW2=SE facing L2 for 1.2mm 0-via 0.90mm SW bars!)
    "L2":       (24.90, 36.50, "B",   0.0),   # YSMC0320H-1R5MB 3.8V inductor (pad 1=SW1 W, pad 2=SW2 E; clears J1 pads +0.80mm & notch +1.50mm!)
    "C8":       (21.15, 31.10, "B",   0.0),   # 22uF 0805 +3V3 out cap 1 (<1.5mm from U7.4/5 on B.Cu!)
    "C9":       (21.15, 32.90, "B",   0.0),   # 22uF 0805 +3V3 out cap 2 (<1.4mm from U7.4/5 on B.Cu!)
    "C14":      (29.85, 33.15, "B",   0.0),   # 22uF 0805 MODEM_3V8_PRE out cap 1 (inside MODEM_3V8_PRE PDN5 pour, clears M1 & U27!)
    "C15":      (27.59, 36.25, "B", 270.0),   # 22uF 0805 MODEM_3V8_PRE out cap 2 (frozen at 1a7a96b!)
    "ESD_USB1": (21.55, 40.82, "B",  90.0),   # USBLC6-2SC6 flow-through beside J1 (clears J1 S1 slot +0.58mm & J_BT1 & FID6!)
    "ESD_SIM1": ( 5.20, 30.00, "B",   0.0),   # ESDALC6V1W5 (C703691, SOT-353-5 1.10mm H; B.Cu beside J8 -> eliminates DISP1 0.90mm F.Cu Z hazard!)
    "ESD_SIM2": ( 4.50, 26.80, "F",  90.0),   # USIM_DET ESD diode (0402 <=0.55mm H) right beside J8!
    "CBULK1":   (21.15, 36.25, "B",  90.0),   # 100uF 10V T520B polymer bulk cap (between L1 & L2; clears C9 & J_NFC2 & ESD_USB1!)
    "CBULK4":   ( 8.38, 13.70, "B",  90.0),   # 100uF 10V T520B polymer bulk cap (west of U3 MODEM_VBAT, clears CAM1!)
    "CBULK3":   ( 8.38, 18.70, "B",  90.0),   # 100uF 10V T520B polymer bulk cap (west of U3 MODEM_VBAT)
    "CBULK5":   ( 8.38, 23.70, "B",  90.0),   # 100uF 10V T520B polymer bulk cap (west of U3 MODEM_VBAT)
    "CBULK2":   ( 8.38, 28.70, "B",  90.0),   # 100uF 10V T520B polymer bulk cap (4th cap right on U3 MODEM_VBAT west edge, clears J8!)
    # 50-ohm LTE + GNSS SPDT RF spine + SAW/LNA bay right below J3.1 on B.Cu (100% 0-via on B.Cu over unbroken In4.Cu GND!)
    "L5":       (28.30, 12.15, "B",   0.0),   # 27nH +-8kV IEC RF ESD shunt inductor between J3.1 & C76 (pad 1 W on RF line, pad 2 E GND)
    "C76":      (28.20, 13.45, "B",  90.0),   # J3.1 -> U31.5 DC block (pad 2 N = RF_LTE_J3, pad 1 S = RF_SW_COM)
    "U31":      (28.20, 14.85, "B",  90.0),   # Infineon BGS12P2L6E6327 (COM=5 N, LTE=3 SW, GNSS=1 SE)
    "C54":      (27.15, 15.85, "B", 180.0),   # LTE pi shunt 2 (DNP, nopaste)
    "L4":       (27.15, 17.25, "B",  90.0),   # LTE pi series (0R)
    "C53":      (27.15, 18.65, "B", 180.0),   # LTE pi shunt 1 (DNP, nopaste)
    "C52":      (27.15, 20.20, "B",  90.0),   # LTE DC block from U3.35 (100% frozen at 1a7a96b, 0-via 50-ohm CPWG!)
    "C77":      (29.85, 14.80, "B", 180.0),   # U31.1 -> F1.C DC block (0-via B.Cu)
    "F1":       (30.55, 13.10, "B",   0.0),   # TA0757A 1575.42MHz SAW filter (top-view fixed: C=IN W, A=OUT SE, B/D/E=GND)
    "C78":      (32.02, 14.60, "B", 270.0),   # F1.A -> L7 DC block (0-via B.Cu, clears F1 & SW2 32.84)
    "L7":       (30.40, 16.20, "B", 270.0),   # 6.8nH LNA input match -> U30.3 (0-via B.Cu)
    "U30":      (30.20, 18.00, "B",   0.0),   # MAX2659ELT+T GNSS LNA (IN=3 NW, OUT=6 SE, VCC=4/5 NE, GND=1/2 W)
    "C80":      (31.85, 17.75, "B",  90.0),   # MAX2659 33nF VCC bypass (<1.4mm from U30.4/5 on B.Cu!)
    "C79":      (30.45, 19.65, "B",   0.0),   # MAX2659 output DC block (0-via from U30.6; 1 twin-GND-stitched via straight to L8/U29.40!)
    "C93":      (27.36, 13.45, "B", 270.0),   # RF_SW_GNSS bypass cap (pin 1 @ 27.36,12.97 wide-open north, 0 nudge, 0 placement DRC!)

    # --- F.Cu (<= 0.90 mm Thin Side Under DISP1 Shield Y>=6.50; Top Clear Band Y=1.25..5.45 holds MK1 0.98 + U12 1.10 + U21/U27 1.15mm!) ---
    "MK1":      (12.62,  3.30, "F", 270.0),   # ICS-43434 DS-000069 in top F.Cu clear band (Fab 1.55..5.05 < 5.10 CG); 0.80mm port @ (12.62, 2.59) exits B.Cu north of SPK1
    "U12":      (17.34,  3.20, "F",   0.0),   # DRV2605LDGST TSSOP-10 (1.10mm H in top F.Cu clear band Y=1.42..4.98 < 5.10 CG, 0.00mm^2 DISP1 overlap!)
    "U21":      (22.10,  3.45, "F", 270.0),   # RT9013-30GB(Z00) SOT-23-5 (+3V0_CAM, 1.15mm H in top clear band, rot=270 pin5 S into board!)
    "Q1":       (25.27,  3.45, "F", 270.0),   # AO3401A SOT-23 mic power switch (1.00mm H in top clear band right beside MK1, frees U27 back to 1a7a96b B.Cu!)
    "U32":      ( 6.05, 13.85, "F",  90.0),   # TXU0102DCUR 0.90mm H I_off mic SCK/WS isolator (F.Cu west bay <=0.90mm under DISP1)
    "ANT2":     (32.35,  3.00, "F",   0.0),   # Johanson 2450AT42A100E 2.4GHz antenna (inside 28.35..36.35 x 1.25..6.40 6L keepout)
    "C40":      (27.30,  3.00, "F",  90.0),   # 2.4 GHz pi-match shunt feeding ANT2.1 (100% frozen at 1a7a96b, 0-via 0.160mm 50-ohm F.Cu CPWG)
    "L3":       (27.55,  4.85, "F",  90.0),   # 2.4 GHz pi-match series (100% frozen at 1a7a96b, 0-via F.Cu CPWG)
    "C39":      (29.85,  9.30, "F",   0.0),   # 2.4 GHz pi-match shunt near U1.1 (0-via F.Cu CPWG)
    "U_EMMC1":  (18.20, 11.45, "F",  90.0),   # 32GB eMMC LFBGA-153 (clears MK1 5.39, U32 4.22, CAM1 11.05, U1 24.98, J4 18.12!)
    "TP_BOOT1": (29.95,  8.85, "F",   0.0),   # BOOT pad 1.8mm straight N of U1.5 GPIO0 (0-via direct F.Cu strap!)
    "C38":      (25.85,  7.35, "F",   0.0),   # CHIP_PU RC cap near U1.56
    "U1":       (29.00, 14.90, "F", 270.0),   # ESP32-S3FN8 QFN-56
    "Y1":       (34.65, 12.35, "F",  90.0),   # S201640M9PF10PPM 40MHz +-10ppm XTAL (<2.0mm from U1.53/54, 0 vias on F.Cu; +0.60mm N relief for U1.51!)
    "XTAL_L1":  (34.25, 11.15, "F",   0.0),   # 40MHz 24nH series filter (<1.6mm from U1.54 & Y1.3, 0 vias on F.Cu!)
    "C68":      (34.80, 14.80, "F", 180.0),   # Y1 XTAL_N 12pF load cap (right S of Y1.1, 0.8mm 0-via planar!)
    "C82":      (26.15, 25.95, "F", -90.0),   # U29.7 +3V3_GNSS 100nF bypass (pin 1 N facing U29.7, 1.2mm clear corridor for U29.6/7!)
    "C69":      (35.35, 10.50, "F",   0.0),   # Y1 XTAL_P_FLT 12pF load cap (clears SW1 NPTH & FID2 @ 7.75, 0 vias on F.Cu!)
    "U_PSRAM1": (24.55, 20.55, "F",   0.0),   # APS6404L-3SQR-ZR USON-8 (<3.2mm from U1.28..35!)
    "R55":      (21.65, 20.55, "F",  90.0),   # PSRAM_CS_N pullup right by U_PSRAM1.1
    # Co-located G1 AT6558R-5N32 GNSS cluster directly under U30 LNA (<3.8mm post-LNA, 1 twin-GND-stitched via, 0-via L8->U29.40!)
    "L8":       (28.05, 19.95, "F", 270.0),   # 6.2nH AT6558R RF input match (<1.4mm north of U29.40, 0-via 50-ohm F.Cu; clears U29.39!)
    "U29":      (30.15, 24.00, "F",   0.0),   # AT6558R-5N32 QFN-40 (clears SW4/SW3 NPTH +0.65mm; U29.40 @ (28.35, 21.60), U29.3 @ (27.75, 23.00))
    "Y2":       (24.30, 23.30, "F", 270.0),   # 1T026000VX 26MHz +-0.5ppm TCXO (aligned w/ U29.2/3, 0-via GNSS_XREF & GNSS_VX_OUT!)
    "C91":      (25.85, 23.76, "F",  90.0),   # 1nF TCXO AC-coupling inline Y2.3->U29.3 (+1.25mm open escape corridor for U29.5/6 +3V3!)
    "Y3":       (28.55, 28.55, "F", 180.0),   # 32.768kHz RTC crystal (pin1=27.30=RTC_O, pin2=29.80=RTC_I aligned w/ U29.11/12 @ 28.35/28.75, 0-via!)
    "C74":      (26.05, 28.55, "F",  90.0),   # Y3 22pF RTC load cap 1 (1.2mm from Y3.1, 0-via)
    "C75":      (31.20, 28.55, "F",  90.0),   # Y3 22pF RTC load cap 2 (1.4mm from Y3.2, 0 nudge on U9/U11/L_NFC1, 0-via!)
    "L9":       (35.05, 25.25, "F",  90.0),   # MPL1608S2R2MHT 2.2uH AT6558R core buck inductor right at U29.23
    "C81":      (33.78, 25.25, "F",  90.0),   # AT6558R VCORE 4.7uF cap right beside L9 (clears SW3 NPTH +0.60mm!)
    "U28":      (26.95, 32.10, "F",   0.0),   # TPS22916BYFPR +3V3_GNSS load switch (centered in open plaza w/ 2mm E-W routing corridor north & south!)
    "C72":      (25.55, 32.10, "F",  90.0),   # U28 IN decap
    "C73":      (28.35, 32.10, "F",  90.0),   # U28 OUT decap
    "J4":       (14.90, 19.80, "F",   0.0),   # CHIN-BAN GY071S034 34P 0.40mm B2B
    "U24":      (19.65, 23.40, "F",   0.0),   # TPS22916BYFPR +3V3_DISP load switch (<2.5mm from J4!)
    "U25":      (14.30, 27.60, "F",   0.0),   # TCA9548ARGER I2C mux @ 0x70
    "U15":      (21.60, 27.60, "F",   0.0),   # PCA9535AHF,128 #1 @ 0x20
    "U17":      (26.25,  9.55, "F",   0.0),   # SN74AVC4T774RSVR UQFN-16 1.8V<->3.3V UART translator (right between U1.22/23 & U3.17/18, -62mm wire & frees U8 south bay!)
    "U23":      ( 9.50, 31.80, "F",   0.0),   # TXU0102DCUR 1.8V->3.3V RI/STATUS translator
    "U5":       (16.20, 35.40, "F",   0.0),   # BQ24074RGTR LiPo charger (co-located in south PDN hub right over U7, <5mm from J_BT1/U8/U13!)
    "U6":       (10.80, 36.20, "F", 180.0),   # MAX17048G+T10 fuel gauge right beside U5 & J_BT1
    "U13":      (22.10, 34.00, "F",   0.0),   # TPS22965DSGR MODEM_VBAT load switch (right between U8.4/5 & U3.42/43!)
    "C17":      (21.10, 36.15, "F", 270.0),   # U13_CT 10nF soft-start cap (<1.5mm from U13)
    "U18":      (27.55, 36.00, "F",   0.0),   # TPS22916BYFPR +3V3_CAM load switch (0.50mm H <= DISP1 limit; 1a7a96b exact spot, keeps U1 north/TP_BOOT1 unclogged!)
    "U9":       (31.80, 32.00, "F",  90.0),   # MAX98357AETE+T Class-D amp (0.80mm H)
    "R33":      (28.35, 33.84, "F",   0.0),   # 1a7a96b exact — keeps U9 west escape channel x=29.21..29.77 100% open!
    "R16":      (22.50, 40.05, "F",  90.0),   # 1a7a96b exact — prevents spiral-placement into U9 west channel!
    "R20":      (31.50,  8.30, "F",   0.0),   # BOOT_PAD pullup right beside TP_BOOT1 (29.99,8.14) & U1.5 (-16mm HPWL!)
    "R23":      (34.00, 17.00, "F",  90.0),   # SW4_PWR_N pullup beside SW4/ESD_SW4 (-20mm HPWL!)
    "R56":      (34.45, 16.05, "F",   0.0),   # STRAP_GPIO45 10k pulldown 1.9mm E of U1.51 on F.Cu (clears C68 @ 14.80!)
    "R65":      (31.20, 19.95, "F",   0.0),   # GNSS_UART_TX/MCU_RXD 22R inline between U1 & U29 (-14mm HPWL!)
    "C16":      (23.80, 33.00, "F",   0.0),   # U8 FB_3V8 feedforward cap right S of R12/R13 (clears +VSYS via @ 23.00,30.30!)
    "R1":       (31.20, 38.98, "F",   0.0),   # USB_CC1 5.1k pulldown on F.Cu beside ESD_CC2 & over J1.A5 (clears J1.S1 slot!)
    "R64":      (25.55, 33.40, "F",   0.0),   # GNSS_PWR_EN pulldown right beside U28.B2!
    "R32":      (20.50, 18.50, "F",  90.0),   # EMMC_RSTN pullup beside U_EMMC1 (-14mm HPWL!)
    "C48":      ( 6.00, 28.50, "F",   0.0),   # +1V8_CELL decap beside U23 (-28mm HPWL!)
    # 16x 1a7a96b exact non-colliding passives locked back (saves -260mm bogus HPWL & ~900mm extra copper!)
    "C26":      (23.90, 38.05, "F",  90.0),
    "C30":      (27.46, 37.74, "F",   0.0),
    "C42":      (18.84,  2.38, "B",   0.0),   # 4.7uF +3V3 bulk cap in north B.Cu bay (shifted E for C57 MK1.5 decoupling)
    "C51":      ( 5.16, 44.55, "F",   0.0),
    "C57":      (14.40,  2.50, "B", 180.0),   # 100nF +3V3_AUDIO local bypass 3.44mm from MK1.5 (north acoustic band, clears NPTH_KO_MK1/SPK1/DISP1)
    "C59":      (16.52,  2.00, "B",   0.0),   # DRV_REG 1uF cap directly under U12.1
    "C35":      (23.43,  1.91, "B", 180.0),   # 100nF +3V3 bypass in north B.Cu bay
    "C49":      (23.495, 2.79, "B",   0.0),   # 100nF +1V8_CELL bypass in north B.Cu bay
    "C71":      (10.70, 29.60, "F",  90.0),   # 100nF +3V3 bypass swapped into former C57 slot beside U23/U25
    "C28":      (33.20, 37.35, "B",   0.0),   # +3V3_CAM decap beside U27 (-26.5mm +3V3_CAM HPWL!)
    "C60":      ( 7.90, 14.71, "F",  90.0),
    "R39":      (34.80, 30.30, "F",  90.0),
    "R44":      ( 7.65, 28.20, "F",  90.0),
    "R45":      ( 9.20, 29.20, "F",   0.0),
    "R46":      ( 9.35, 26.70, "F",  90.0),
    "R47":      ( 5.15, 32.20, "F",  90.0),
    "R51":      (27.84,  5.71, "B",  90.0),
    "R52":      ( 2.48, 32.25, "F",   0.0),
    "R53":      ( 9.85, 25.15, "F",   0.0),
    "R54":      ( 8.35, 26.35, "F",  90.0),
    # Keep R77/R78/R79 local beside U32 (6.05, 13.85) instead of Y=30 (-50mm MIC_WS/MIC_BCLK HPWL!)
    "R77":      ( 3.40, 15.00, "F",   0.0),
    "R78":      ( 3.40, 16.00, "F",   0.0),
    "R79":      ( 3.40, 17.00, "F",   0.0),
    "U11":      (19.15, 41.35, "F",   0.0),   # ST25DV04KC-JF6L3 WLCSP-10 beside J_NFC2 (clears J_BT1 pads at x<=17.95, -37mm NFC_AC0/1!)
    "C97":      (20.85, 41.35, "F", 270.0),   # 15pF C0G 13.57MHz NFC resonance cap right E of U11.B4/D4
    "U26":      (13.20, 41.80, "F",   0.0),   # PCA9535AHF,128 #2 @ 0x21 (clears J_BT1 +VBAT vias @ 16.20,42.00 by +0.75mm!)
    "U10":      ( 6.60, 40.40, "F",  90.0),   # BMI270 6-axis IMU (clean quiet SW F.Cu bay)
    "Q3":       (22.50, 37.80, "F",  90.0),   # 2N7002KN MODEM_PWRKEY driver
    "Q4":       (25.20, 37.80, "F", 180.0),   # 2N7002KN MODEM_RESET driver
    "TP_NTC1":  (21.10, 44.06, "F",   0.0),   # Optional 3-wire LiPo pack NTC nopaste pad near R7
    "ESD_CC1":  (35.20, 42.25, "F", 270.0),   # USB_CC1 ESD diode east of J1 (1a7a96b exact, 0 PDN5/USB locked collision!)
    "ESD_CC2":  (27.80, 38.98, "F",   0.0),   # USB_CC2 ESD diode over J1 (clears J1_NOTCH silk +0.30mm & frees J1 north via escape field!)
    "R42":      (25.25, 39.00, "F",   0.0),   # MODEM_RST_CTL pulldown (<1.0mm from Q4.1, eliminates cross-bay span!)
    "R34":      (10.30, 26.80, "F", 270.0),   # I2C_SCL_HAP pullup (pin 1 +3V3 north in open air, pin 2 south toward U25!)
    "R10":      (18.90, 31.30, "F",   0.0),   # U7 FB_3V3 top resistor (<1.5mm from U7.3)
    "R11":      (18.90, 32.30, "F",   0.0),   # U7 FB_3V3 bottom resistor (<1.5mm from U7.3)
    "C11":      (17.10, 31.30, "F",   0.0),   # U7 FB_3V3 feedforward cap (<1.5mm from U7.3)
    "R12":      (23.80, 31.10, "F",   0.0),   # U8 FB_3V8 top resistor (<1.5mm from U8.3)
    "R13":      (23.80, 32.05, "F",   0.0),   # U8 FB_3V8 bottom resistor (<1.5mm from U8.3)
    "FB1":      ( 8.20, 20.10, "F",   0.0),   # BLM15AG121SN1D 120R@100MHz CAM_AVDD_FLT ferrite bead near J6.14/21
    # 6x JLCPCB Global Optical Fiducials (3x F.Cu + 3x B.Cu wide asymmetric triangles, 1.0mm ENIG Cu / 2.0mm mask opening, 0 paste)
    "FID1":     ( 3.55, 12.60, "F",   0.0),   # NW F.Cu fiducial (frees top clear band!)
    "FID2":     (34.90,  7.75, "F",   0.0),
    "FID3":     ( 3.00, 43.90, "F",   0.0),
    "FID4":     ( 2.50, 29.98, "B",   0.0),   # West-outer B.Cu fiducial (diagonal 23.5mm baseline with FID6; clears Edge.Cuts, J6, J8, ESD_SIM1!)
    "FID6":     (21.40, 44.02, "B",   0.0),   # South-center B.Cu fiducial (1a7a96b exact, clears J_BT1, ESD_USB1, J1!)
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
        for h_ref, hx, hy, hr, h_net, is_npth in tht_holes:
            if h_ref == ref:
                continue
            clr = 0.32 if is_npth else 0.08
            if not (px2 <= hx - hr - clr or px1 >= hx + hr + clr or py2 <= hy - hr - clr or py1 >= hy + hr + clr):
                return False, None
        for p in fp.Pads():
            bbp = p.GetBoundingBox()
            xlo, xhi = pcbnew.ToMM(bbp.GetX()), pcbnew.ToMM(bbp.GetRight())
            ylo, yhi = pcbnew.ToMM(bbp.GetY()), pcbnew.ToMM(bbp.GetBottom())
            pnet = p.GetNetname()
            for h_ref, hx, hy, hr, h_net, is_npth in tht_holes:
                if h_ref == ref or (not is_npth and pnet and h_net and pnet == h_net):
                    continue
                cx = min(max(hx, xlo), xhi)
                cy = min(max(hy, ylo), yhi)
                if math.hypot(cx - hx, cy - hy) < (hr + (0.32 if is_npth else 0.26)):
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
                    for h_ref, hx, hy, hr, h_net, is_npth in tht_holes:
                        if h_ref == ref:
                            continue
                        px_lo, py_lo, px_hi, py_hi = px1, py1, px2, py2
                        clr = 0.32 if is_npth else 0.08
                        if not (px_hi <= hx - hr - clr or px_lo >= hx + hr + clr or py_hi <= hy - hr - clr or py_lo >= hy + hr + clr):
                            tht_hit = True
                            break
                    if tht_hit:
                        continue
                    for rx1, ry1, rx2, ry2, pnet in pads_rel:
                        xlo, ylo, xhi, yhi = rx1 + x, ry1 + y, rx2 + x, ry2 + y
                        for h_ref, hx, hy, hr, h_net, is_npth in tht_holes:
                            if h_ref == ref or (not is_npth and pnet and h_net and pnet == h_net):
                                continue
                            cx = min(max(hx, xlo), xhi)
                            cy = min(max(hy, ylo), yhi)
                            if math.hypot(cx - hx, cy - hy) < (hr + (0.32 if is_npth else 0.26)):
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
            is_npth = (attr == pcbnew.PAD_ATTRIB_NPTH)
            sz = p.GetDrillSize() if is_npth else p.GetSize()
            r = max(pcbnew.ToMM(sz.x), pcbnew.ToMM(sz.y)) / 2.0
            tht_holes.append((ref, px, py, r, p.GetNetname(), is_npth))

def main():
    comps, nets, pin_net, unconn_nets = parse_netlist()
    comp_map = {c["ref"]: c for c in comps}

    board = pcbnew.BOARD()

    # Configure 8 copper layers, 1.00 mm stackup (JLCPCB JLC08101H-3313 8L ENIG)
    board.SetCopperLayerCount(8)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(int(round(1.00 * MM)))
    ds.m_TrackMinWidth = int(round(0.09 * MM))      # JLCPCB 8L standard free-tier >=0.09mm (3.5 mil)
    ds.m_ViasMinSize = int(round(0.35 * MM))        # JLCPCB 8L JLC08101H-3313 $0 free-tier IPC-4761 Type VII POFV+tented 0.35/0.20mm (0.075mm annular!)
    ds.m_ViasMinDrill = int(round(0.20 * MM))
    ds.m_MinThroughDrill = int(round(0.20 * MM))
    ds.m_ViasMinAnnularWidth = int(round(0.075 * MM))
    ds.m_CopperEdgeClearance = int(round(0.25 * MM))
    ds.m_HoleToHoleMin = int(round(0.25 * MM))      # JLCPCB >=0.25mm via-to-via / hole-to-hole drill edge
    ds.m_HoleClearance = int(round(0.25 * MM))      # JLCPCB >=0.25mm drill-to-diff-net-copper clearance
    ds.m_MinClearance = int(round(0.09 * MM))
    ds.m_SilkClearance = int(round(0.15 * MM))

    # Populate nets on board (include schematic unconnected-* single-pin nets for 0-error --schematic-parity!)
    net_objs = {}
    for net_name in sorted(set(nets.keys()) | set(unconn_nets.keys())):
        ni = pcbnew.NETINFO_ITEM(board, net_name)
        board.Add(ni)
        net_objs[net_name] = ni

    # Netclasses (2D Laplace field-solved on JLC06081H-3313 h=99.4um er=4.05 t=35um + In2/In3 asymmetric stripline)
    nc_mgr = ds.m_NetSettings
    def add_nc(name, tw, cl, via_d=0.30, via_dr=0.15, diff_w=0.13, diff_g=0.15):
        nc = pcbnew.NETCLASS(name)
        nc.SetTrackWidth(int(round(tw * MM)))
        nc.SetClearance(int(round(cl * MM)))
        nc.SetViaDiameter(int(round(via_d * MM)))
        nc.SetViaDrill(int(round(via_dr * MM)))
        nc.SetDiffPairWidth(int(round(diff_w * MM)))
        nc.SetDiffPairGap(int(round(diff_g * MM)))
        nc_mgr.SetNetclass(name, nc)

    add_nc("Default", 0.10, 0.09)
    add_nc("POWER", 0.25, 0.10, via_d=0.40, via_dr=0.20)
    add_nc("RF_50OHM", 0.15, 0.15)                          # w=0.150mm + 0.200mm CPWG GND gap => Z0 = 49.4 ohm (-1.2%); 0.15mm fits U31 TSNP-6 pads
    add_nc("DIFF_90", 0.13, 0.11, diff_w=0.13, diff_g=0.15) # Zdiff = 90.6 ohm (+0.7%) In2/In3 & 89.8 ohm outer (w=0.14/s=0.15)

    rf_nets = {"RF_LTE_MODEM", "RF_LTE_PI1", "RF_LTE_OUT", "RF_LTE_J3", "RF_LTE_ANT", "RF_2G4_MCU", "RF_2G4_ANT",
               "RF_SW_COM", "RF_GNSS_SW_OUT", "RF_GNSS_ANT", "RF_GNSS_SAW", "RF_GNSS_LNA_M", "RF_GNSS_LNA_IN",
               "RF_GNSS_LNA_OUT", "RF_GNSS_AT_M", "RF_GNSS_RX_IN", "RF_GNSS_IN"}
    pwr_nets = {"+VBUS", "+VBAT", "+VSYS", "+3V3", "MODEM_3V8_PRE", "MODEM_VBAT",
                "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V0_CAM", "CAM_AVDD_FLT",
                "+1V5_CAM", "+3V3_FP", "+3V3_AUDIO", "+3V3_GNSS", "SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8",
                "EMMC_VDDI", "U1_VDD_SPI", "GNSS_VCORE", "GNSS_VDD12BB", "GNSS_VDD12BK",
                "GNSS_VDD_ANA", "GNSS_VDD_RF", "GNSS_VDD_PLL", "GNSS_VX_OUT", "GNSS_DX_OUT"}
    diff_nets = {"USB_D_P", "USB_D_N", "USB_D_P_CONN", "USB_D_N_CONN", "USB_CELL_D_P", "USB_CELL_D_N"}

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

    # RF Keepout Zone (ANT2 keepout 8.00 x 5.15 mm): Explicit all 8 copper layers (F.Cu, In1..In6.Cu, B.Cu)
    # Note: Do NOT rely on LSET.AllCuMask() (KiCad 10 SWIG bug omits In5.Cu/In6.Cu on 8L boards).
    all_cu = pcbnew.LSET()
    for _cl in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
                pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu):
        all_cu.AddLayer(_cl)
    for rect_list, kname in [(ANT2_RECTS, "RF_KEEPOUT_ANT2")]:
        for rx1, ry1, rx2, ry2 in rect_list:
            z = pcbnew.ZONE(board)
            z.SetIsRuleArea(True)
            z.SetZoneName(kname)
            z.SetLayerSet(all_cu)
            z.SetDoNotAllowZoneFills(True)
            z.SetDoNotAllowVias(True)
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
        fp.SetFPID(pcbnew.LIB_ID("charm", c["fp"]))
        fp.SetReference(ref)
        fp.SetValue(c["val"])
        if ref in ("C53", "C54") or "DNP" in c["val"]:
            fp.SetDNP(True)
        if ref in ("TP_NTC1", "TP_BOOT1") or ref.startswith("FID"):
            fp.SetExcludedFromBOM(True)
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for _fk, _fv in (("LCSC", c["lcsc"]), ("MPN", c["mpn"]), ("Manufacturer", c["mfr"]), ("BOM_Type", c["bom_type"])):
            if _fv:
                fp.SetField(_fk, _fv)
                _fld = fp.GetField(_fk)
                if _fld is not None:
                    _fld.SetVisible(False)
        board.Add(fp)
        emmc_nc_omit = {"A8","A10","B1","B7","B9","C8","F1","G2","H3","L12","M7","M8","M11","M13","N7","N8","N12","N14","P7","P8","P13"}
        for p in list(fp.Pads()):
            pnum = p.GetNumber()
            if pnum:
                nname = pin_net.get((ref, pnum))
                if ref == "U_EMMC1" and (not nname or nname.startswith("unconnected-")) and pnum in emmc_nc_omit:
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
    priority_fixed = ["U3", "U1", "J6", "SPK1", "J3", "L5", "C76", "U31", "C54", "L4", "C53", "C52", "C77", "F1", "C78", "L7", "U30", "C80", "C79", "C93", "C40", "L3", "C39", "J8", "M1", "U_EMMC1", "L8", "U29", "Y2", "C91", "C82", "Y3", "C74", "C75", "U_PSRAM1", "Y1", "XTAL_L1", "FID2", "C68", "C69", "U26", "J4", "J_BT1", "J_NFC1", "J_NFC2", "MK1", "U12", "U21", "U27", "U32", "U15", "U25", "U28", "U9", "U7", "U8", "U17", "Q1", "U5", "U6", "U13", "U11", "C97", "R20", "R56", "R65", "C16", "R1", "R64", "U10", "L1", "L2", "ESD_USB1", "CBULK1", "CBULK4", "CBULK3", "CBULK5", "CBULK2", "C8", "C9", "C14", "C15", "R42", "R34", "ESD_CC1", "ESD_CC2", "ESD_SIM1", "FID1", "FID3", "FID4", "FID6"]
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
        angs = [ang, (ang + 180) % 360] if ref.startswith("CBULK") else [ang, (ang + 90) % 360, (ang + 180) % 360, (ang + 270) % 360]
        # First try exact hand-verified coordinate & orientation against placed courtyards (0 displacement!)
        res = spiral_search(ref, fp, sx, sy, side, [ang], placed_boxes, tht_holes, max_r=0.01, step=0.25)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, side, [ang], placed_boxes, tht_holes, max_r=1.5, step=0.20, use_fine=True)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, side, angs, fixed_moat_boxes, tht_holes, max_r=35.0, step=0.25)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, side, angs, placed_boxes, tht_holes, max_r=35.0, step=0.25)
        if res is None:
            raise RuntimeError(f"Failed to place fixed part {ref} on side {side}")
        x, y, s, a, box = res
        if math.hypot(x - sx, y - sy) > 0.02 or a != ang:
            print(f"  [nudge] {ref:8s}: ({sx:.2f},{sy:.2f},{side},{ang:.0f}) -> ({x:.2f},{y:.2f},{s},{a:.0f})")
        place_fp(fp, x, y, s, a)
        if ref == "M1" and s == "B" and (abs(a - 270.0) < 1.0 or abs(a - 90.0) < 1.0):
            # Contoured T-shaped courtyard: 4.90x7.00mm body + 3.70x3.90mm spinning eccentric weight
            if abs(a - 270.0) < 1.0:
                m1_sub = [
                    (x - 2.46, y - 5.31, x + 2.46, y + 1.71),
                    (x - 1.86, y + 1.71, x + 1.86, y + 5.61),
                ]
            else:
                m1_sub = [
                    (x - 1.86, y - 5.61, x + 1.86, y - 1.71),
                    (x - 2.46, y - 1.71, x + 2.46, y + 5.31),
                ]
            for sb in m1_sub:
                placed_boxes[s].append((ref, sb))
                moat = 0.06
                fixed_moat_boxes[s].append((ref, (sb[0] - moat, sb[1] - moat, sb[2] + moat, sb[3] + moat)))
        else:
            placed_boxes[s].append((ref, box))
            moat = 0.06
            fixed_moat_boxes[s].append((ref, (box[0] - moat, box[1] - moat, box[2] + moat, box[3] + moat)))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (x, y, s, a)

    # 5. Place all passives near their non-GND peer IC pads, keeping RF CPWG, XTAL, and buck-boost SW corridors open
    soft_b_keepouts = []
    for kref in ("U1", "U15", "U25", "U26", "U_EMMC1"):
        if kref in fps:
            soft_b_keepouts.append((f"{kref}_POFV", get_fp_box(fps[kref], pad_margin=0.25)))
    # Keep 50-ohm CPWG RF corridors, 40MHz/26MHz/32kHz crystal loops, and TPS63020 SW copper bars completely clear!
    rf_corridor_f = [
        ("RF_2G4_CPWG", (26.60,  2.10, 31.40, 11.10)),
        ("RF_GNSS_F",   (28.30, 19.00, 30.80, 21.80)),
        ("XTAL_40M",    (32.80, 10.20, 36.10, 17.20)),
        ("TCXO_26M",    (25.10, 21.90, 28.60, 25.90)),
        ("RTC_32K",     (27.20, 26.40, 33.60, 29.60)),
    ]
    se_neck_b = [
        ("RF_LTE_GNSS_B", (26.20, 10.60, 32.70, 21.20)),
        ("SW_3V3_BAR",    (15.30, 33.80, 19.40, 35.80)),
        ("SW_3V8_BAR",    (22.90, 33.40, 27.00, 35.50)),
    ]
    fanout_moat_f = []
    fanout_moat_b = []
    core_moat_f = []
    core_moat_b = []
    for mref in ("U_EMMC1", "U_PSRAM1", "Y1", "U1", "U3", "U6", "U9", "U11", "U13", "U15", "U17", "U18", "U21", "U23", "U24", "U25", "U26", "U27", "U28", "U29", "Y2", "Y3", "U5", "U7", "U8", "U10", "J1", "J4", "J6", "J8", "MK1", "U12", "ESD_USB1", "ESD_SIM1", "Q1", "Q3", "Q4"):
        if mref in fps:
            is_core = mref in ("U1", "U_PSRAM1", "U3", "U5", "U7", "U8", "U10", "U11", "U13", "U15", "U17", "U18", "U24", "U25", "U26", "U29", "J4", "J6", "J8")
            pm = 0.25 if mref == "U_EMMC1" else (1.15 if mref in ("J4", "U3", "U1") else (0.95 if mref in ("U_PSRAM1", "U11", "U25", "U15", "U26") else 0.55))
            mbox = get_fp_box(fps[mref], pad_margin=pm)
            cm = 0.85 if mref in ("U1", "U11", "U17", "J4") else 0.55
            if fps[mref].IsFlipped():
                fanout_moat_b.append((f"{mref}_MOAT", mbox))
                if is_core:
                    core_moat_b.append((f"{mref}_CMOAT", get_fp_box(fps[mref], pad_margin=cm)))
            else:
                fanout_moat_f.append((f"{mref}_MOAT", mbox))
                if is_core:
                    core_moat_f.append((f"{mref}_CMOAT", get_fp_box(fps[mref], pad_margin=cm)))
    # Keep J1 1.00mm reversible USB-C A6/B6+A7/B7 crossover & narrow east-of-J1 peninsula clear of passives on F+B!
    _j1_ko = [("J1_USB_KO", (28.35, 37.05, 30.60, 38.60)), ("J1_E_PEN", (34.10, 39.60, 36.40, 46.20))]
    core_moat_f.extend(_j1_ko)
    core_moat_b.extend(_j1_ko)
    fanout_moat_f.extend(_j1_ko)
    fanout_moat_b.extend(_j1_ko)
    soft_f_keepouts = []
    for fk_ref in ("J6",):
        if fk_ref in fps:
            soft_f_keepouts.append((f"{fk_ref}_PASSIVE_KO", get_fp_box(fps[fk_ref], pad_margin=0.45)))
    # Keep greedily-placed passives clear of pre-routed PDN5 & USB 90-ohm locked vias/segments (zero act=1 trapped pins!)
    locked_ko_f = []
    locked_ko_b = []
    _lk_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdn_usb_locked.json")
    if os.path.exists(_lk_path):
        _lk = json.loads(open(_lk_path).read())
        for _vi, _v in enumerate(_lk.get("pdn_vias", []) + _lk.get("usb_vias", [])):
            _vx, _vy = float(_v[1]), float(_v[2])
            _vb = (_vx - 0.36, _vy - 0.36, _vx + 0.36, _vy + 0.36)
            locked_ko_f.append((f"LK_V{_vi}", _vb))
            locked_ko_b.append((f"LK_V{_vi}", _vb))
        for _si, _s in enumerate(_lk.get("pdn_segs", []) + _lk.get("usb_segs", [])):
            _sl, _x1, _y1, _x2, _y2, _w = _s[1], float(_s[2]), float(_s[3]), float(_s[4]), float(_s[5]), float(_s[6])
            if _sl not in ("F.Cu", "B.Cu"):
                continue
            _pad = _w * 0.5 + 0.16
            _sb = (min(_x1, _x2) - _pad, min(_y1, _y2) - _pad, max(_x1, _x2) + _pad, max(_y1, _y2) + _pad)
            if _sl == "F.Cu":
                locked_ko_f.append((f"LK_S{_si}", _sb))
            else:
                locked_ko_b.append((f"LK_S{_si}", _sb))
    placed_boxes_passives = {
        "F": placed_boxes["F"] + fanout_moat_f + rf_corridor_f + soft_f_keepouts + locked_ko_f,
        "B": placed_boxes["B"] + soft_b_keepouts + fanout_moat_b + se_neck_b + locked_ko_b,
    }
    placed_boxes_pofv_only = {
        "F": placed_boxes["F"] + core_moat_f + rf_corridor_f + soft_f_keepouts + locked_ko_f,
        "B": placed_boxes["B"] + soft_b_keepouts + core_moat_b + se_neck_b + locked_ko_b,
    }

    passives = [c["ref"] for c in comps if c["ref"] not in FIXED_PLACEMENTS]
    # Only global multi-IC rails are treated as broad power rails; IC-private LDO/reg/ref rails
    # (U1_VDD_SPI, EMMC_VDDI, GNSS_V*, DRV_REG, CAM_AVDD_FLT, +1V5_CAM, +3V0_CAM) anchor directly to their IC pin!
    broad_pwr_nets = {"+VBUS", "+VBAT", "+VSYS", "+3V3", "MODEM_3V8_PRE", "MODEM_VBAT",
                      "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V3_AUDIO", "+3V3_GNSS",
                      "SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8"}
    local_pin_nets = {}
    all_pin_nets = {}
    for nname, nodes in nets.items():
        if nname == "GND":
            continue
        for r, _ in nodes:
            all_pin_nets.setdefault(r, []).append((nname, [(pr, pp) for pr, pp in nodes if pr != r]))
            if nname not in broad_pwr_nets:
                local_pin_nets.setdefault(r, []).append((nname, [(pr, pp) for pr, pp in nodes if pr != r]))

    def placed_pad_xy(pref, ppin):
        if pref not in placed_pos:
            return None
        pfp = fps[pref]
        for pad in pfp.Pads():
            if pad.GetNumber() == ppin:
                ppos = pad.GetPosition()
                return (pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y), placed_pos[pref][2], len(nodes))
        return (placed_pos[pref][0], placed_pos[pref][1], placed_pos[pref][2], 99)

    def exact_pin_seed(ref):
        # Prefer low-fanout IC/connector pins on signal / IC-local decoupling nets first
        groups = local_pin_nets.get(ref) or all_pin_nets.get(ref) or []
        best_pts = []
        for _nn, peers in sorted(groups, key=lambda g: len(g[1])):
            pts = []
            for pr, pp in peers:
                if pr not in placed_pos:
                    continue
                pfp = fps[pr]
                found = None
                for pad in pfp.Pads():
                    if pad.GetNumber() == pp:
                        ppos = pad.GetPosition()
                        found = (pcbnew.ToMM(ppos.x), pcbnew.ToMM(ppos.y), placed_pos[pr][2], pr)
                        break
                if found is None:
                    found = (placed_pos[pr][0], placed_pos[pr][1], placed_pos[pr][2], pr)
                pts.append(found)
            if pts:
                # Prefer anchoring series/ESD/pull-up/decap directly to its closest IC/connector pin
                ic_pts = [pt for pt in pts if pt[3][0] in ("U", "J", "Y", "M", "Q", "S", "F")] or pts
                best_pts.append((len(peers), ic_pts))
        if not best_pts:
            return (24.0, 20.0, "F")
        best_pts.sort(key=lambda item: item[0])
        # Pick the primary (lowest-fanout) net's IC pins; if multi-endpoint, anchor at the pin closest to secondary net
        prim = best_pts[0][1]
        if len(prim) == 1:
            return (prim[0][0], prim[0][1], prim[0][2])
        if len(best_pts) >= 2:
            sec = best_pts[1][1][0]
            best = min(prim, key=lambda pt: math.hypot(pt[0] - sec[0], pt[1] - sec[1]))
            return (0.7 * best[0] + 0.3 * sec[0], 0.7 * best[1] + 0.3 * sec[1], best[2])
        cx = sum(pt[0] for pt in prim) / len(prim)
        cy = sum(pt[1] for pt in prim) / len(prim)
        span = max(math.hypot(pt[0] - cx, pt[1] - cy) for pt in prim)
        if span <= 5.5 and point_in_pcb(cx, cy, margin=0.6):
            fcnt = sum(1 for pt in prim if pt[2] == "F")
            return (cx, cy, "F" if fcnt >= len(prim) / 2.0 else "B")
        # For pull-ups / decaps on multi-pin nets, pick the IC/connector pin (preferring U*/J* with open space)
        anchor = min(prim, key=lambda pt: (0 if pt[3].startswith(("U", "J", "ESD")) else 1, math.hypot(pt[0] - cx, pt[1] - cy)))
        return (anchor[0], anchor[1], anchor[2])

    # Explicit rail-decap seeds ONLY for broad multi-IC power rails (keeps each cap next to its target IC's VDD pin!)
    rail_decap_seeds = {
        # BQ24074 (U5) + MAX17048 (U6) + TPS63020 (U7/U8) + TPS22965 (U13) + J1 VBUS
        "C1":  (20.2, 39.2, "F"), "C2":  (18.8, 38.2, "F"), "C3":  (14.0, 37.8, "F"),
        "C4":  (12.6, 36.2, "F"), "C5":  (16.2, 32.8, "F"), "C6":  (15.2, 32.8, "B"),
        "C7":  (15.2, 31.6, "B"), "C10": (19.6, 34.4, "F"), "C12": (23.8, 34.2, "F"),
        "C13": (22.6, 31.6, "B"), "C16": (21.6, 32.2, "F"), "C18": (20.4, 34.0, "F"),
        "C19": (18.6, 29.8, "F"),
        # ESP32-S3 (U1) + PSRAM + eMMC + MK1/U32 +3V3/+1V8 decaps
        "C32": (25.6, 10.6, "F"), "C33": (32.2, 10.6, "F"), "C34": (24.4, 17.8, "F"),
        "C35": (25.8, 19.2, "F"), "C36": (33.8, 18.4, "F"),
        "C41": (13.6, 14.2, "F"), "C42": (13.6, 12.6, "F"), "C64": (14.2,  5.0, "F"),
        "C65": (17.2,  5.0, "F"), "C66": (22.4,  5.0, "F"), "C71": (18.0,  4.8, "F"),
        "C94": ( 6.5, 11.5, "F"), "C92": (31.8, 16.2, "B"),
        # Camera LDOs (U21, U27, U18) co-located in north bay + J6 (frees SE corner completely!)
        "C30": (25.5,  6.2, "F"), "C26": (23.2,  6.2, "F"), "C57": (33.5, 32.0, "F"), "C28": (24.5,  7.6, "F"), "R64": (23.2,  7.6, "F"), "C56": (21.5,  5.8, "F"),
        "R6": (16.4, 32.8, "F"), "C84": (26.4, 24.2, "F"), "R53": (11.1, 27.9, "F"), "R54": (11.1, 27.1, "F"), "R56": (34.4, 15.8, "F"),
        # Display (+3V3_DISP near U24 & J4) + Modem (U3) + Audio (U9/U32) + IMU/NFC/Haptics
        "C21": ( 7.5, 22.0, "F"), "C22": ( 9.5, 22.0, "F"), "C23": (11.0, 22.0, "F"),
        "C24": (12.0, 26.0, "F"), "C95": ( 7.5, 24.5, "F"),
        "C29": (19.6, 22.0, "F"), "C67": (21.2, 23.4, "F"), "C25": (21.6, 24.4, "F"),
        "C20": (34.2, 32.0, "F"), "C46": (13.8, 25.0, "F"), "C47": (14.2, 30.8, "F"),
        "C48": (27.8,  9.2, "F"), "C49": (27.8, 10.2, "F"), "C85": (26.8, 21.6, "F"), "C96": ( 9.5, 29.8, "F"),
        # USIM ESD + damping co-located with ESD_SIM1 (19.60, 41.60, F) & J8/U3
        "ESD_SIM2": (17.8, 41.6, "F"),
        "R44": (17.8, 40.2, "F"), "R45": (19.6, 40.0, "F"), "R46": (21.4, 40.8, "F"), "R47": (18.4, 43.2, "F"),
        # Co-locate U15/U25 pull-ups/pull-downs within <1.2mm of their pins (eliminates 6 south-bay spans!)
        "R37": (24.9, 28.5, "F"), "R38": (24.9, 27.6, "F"), "R69": (22.6, 30.9, "F"),
        "R34": (10.8, 26.8, "F"), "R35": (10.8, 27.7, "F"),
    }

    def passive_priority(r):
        area = (get_fp_box(fps[r])[2] - get_fp_box(fps[r])[0]) * (get_fp_box(fps[r])[3] - get_fp_box(fps[r])[1])
        loc = local_pin_nets.get(r)
        if r.startswith("ESD"):
            tier = 0
        elif loc:
            min_deg = min(len(peers) for _, peers in loc)
            tier = 1 if min_deg <= 2 else 2
        elif r in rail_decap_seeds:
            tier = 3
        else:
            tier = 4
        return (tier, -round(area, 2), r)

    # Preserve battle-tested 1a7a96b coordinates for unchanged passives (keeps J1/U1/U29 escape corridors open)
    preserved_1a7a96b = {
        'C1': (23.215, 42.955, 'F', 0.0), 'C10': (19.567, 44.205, 'F', 90.0), 'C12': (27.355, 30.595, 'F', 0.0), 'C13': (11.295, 33.962, 'F', 0.0),
        'C16': (19.75, 38.5, 'F', 0.0), 'C18': (23.215, 41.8, 'F', 0.0), 'C19': (21.2, 37.995, 'F', 90.0), 'C2': (8.47, 36.2, 'F', 90.0),
        'C20': (35.355, 37.07, 'F', 90.0), 'C21': (9.07, 13.69, 'F', 90.0), 'C22': (3.785, 29.9, 'F', 0.0), 'C23': (8.75, 21.5, 'F', 90.0),
        'C24': (4.205, 32.1, 'F', 90.0), 'C25': (29.26, 30.735, 'F', 90.0), 'C27': (9.65, 39.155, 'F', 0.0), 'C3': (7.105, 36.3, 'F', 90.0),
        'C32': (25.85, 2.635, 'B', 0.0), 'C33': (27.84, 3.87, 'B', 90.0), 'C34': (22.7, 4.905, 'F', 0.0), 'C35': (19.3, 2.845, 'B', 0.0),
        'C36': (23.745, 2.96, 'F', 0.0), 'C37': (21.65, 18.805, 'F', 90.0), 'C4': (4.585, 36.2, 'F', 90.0), 'C41': (10.85, 14.2, 'F', 90.0),
        'C42': (12.75, 2.635, 'B', 0.0), 'C43': (7.9, 12.86, 'F', 90.0), 'C44': (3.85, 38.85, 'F', 90.0), 'C45': (2.65, 38.85, 'F', 90.0),
        'C46': (8.695, 18.805, 'F', 90.0), 'C47': (13.112, 37.745, 'F', 90.0), 'C48': (23.845, 2.015, 'F', 0.0), 'C49': (23.495, 2.635, 'B', 0.0),
        'C5': (5.74, 36.2, 'F', 90.0), 'C50': (3.85, 41.25, 'F', 90.0), 'C55': (2.65, 36.45, 'F', 90.0), 'C56': (11.717, 38.295, 'F', 0.0),
        'C58': (2.65, 41.25, 'F', 90.0), 'C6': (5.15, 33.805, 'F', 0.0), 'C61': (7.617, 22.15, 'F', 90.0), 'C66': (21.65, 2.75, 'B', 0.0),
        'C67': (10.95, 12.355, 'F', 90.0), 'C7': (9.872, 38.195, 'F', 0.0), 'C70': (25.15, 29.195, 'F', 90.0), 'C71': (17.25, 2.8, 'B', 0.0),
        'C83': (34.55, 23.35, 'F', 0.0), 'C84': (21.75, 23.3, 'F', 0.0), 'C85': (35.05, 20.5, 'F', 0.0), 'C86': (30.5, 22.2, 'B', 270.0),
        'C87': (34.81, 27.055, 'F', 0.0), 'C88': (2.3, 33.665, 'F', 90.0), 'C89': (5.295, 43.25, 'F', 0.0), 'C90': (17.535, 23.343, 'F', 0.0),
        'C92': (19.4, 1.9, 'B', 0.0), 'C94': (9.3, 11.7, 'F', 0.0), 'C95': (1.88, 30.04, 'F', 90.0), 'C96': (3.245, 33.665, 'F', 90.0),
        'ESD_SW4': (35.41, 18.1, 'F', 90.0), 'R1': (35.04, 37.35, 'B', 0.0), 'R14': (19.85, 39.445, 'F', 0.0), 'R15': (15.69, 23.443, 'F', 0.0),
        'R19': (25.84, 5.75, 'F', 90.0), 'R2': (29.5, 36.05, 'F', 90.0), 'R20': (25.49, 4.355, 'F', 0.0), 'R21': (9.65, 40.55, 'F', 90.0),
        'R22': (9.65, 42.55, 'F', 90.0), 'R23': (24.095, 4.355, 'F', 90.0), 'R24': (13.7, 23.25, 'F', 0.0), 'R26': (18.1, 26.65, 'F', 90.0),
        'R28': (18.0, 28.495, 'F', 90.0), 'R29': (14.3, 31.1, 'F', 0.0), 'R3': (19.387, 34.65, 'F', 90.0), 'R30': (32.28, 9.725, 'B', 90.0),
        'R31': (32.38, 7.88, 'B', 90.0), 'R32': (12.145, 4.85, 'F', 0.0), 'R35': (9.8, 28.2, 'F', 0.0), 'R36': (11.631, 23.475, 'F', 0.0),
        'R37': (21.6, 31.42, 'F', 0.0), 'R38': (24.705, 33.845, 'F', 90.0), 'R4': (15.45, 32.212, 'F', 0.0), 'R40': (2.27, 27.85, 'F', 90.0),
        'R41': (9.15, 44.05, 'F', 0.0), 'R48': (10.85, 16.045, 'F', 90.0), 'R49': (26.1, 33.845, 'F', 0.0), 'R5': (13.2, 33.962, 'F', 90.0),
        'R50': (34.8, 34.938, 'F', 90.0), 'R56': (31.86, 23.955, 'B', 0.0), 'R57': (7.75, 18.805, 'F', 90.0), 'R58': (7.755, 43.7, 'F', 90.0),
        'R59': (6.81, 43.7, 'F', 90.0), 'R6': (13.4, 32.3, 'F', 0.0), 'R61': (9.905, 16.045, 'F', 90.0), 'R62': (9.745, 23.05, 'F', 0.0),
        'R63': (9.745, 23.995, 'F', 0.0), 'R64': (25.7, 35.4, 'F', 90.0), 'R65': (25.725, 2.52, 'F', 0.0), 'R66': (23.05, 17.9, 'F', 0.0),
        'R67': (35.25, 32.0, 'F', 0.0), 'R68': (17.42, 44.325, 'F', 90.0), 'R69': (19.805, 36.6, 'F', 0.0), 'R7': (13.012, 35.9, 'F', 90.0),
        'R70': (8.96, 16.045, 'F', 90.0), 'R71': (6.1, 32.05, 'F', 90.0), 'R72': (25.05, 27.35, 'F', 90.0), 'R73': (8.35, 23.995, 'F', 90.0),
        'R74': (8.0, 16.55, 'F', 90.0), 'R75': (7.515, 34.05, 'F', 0.0), 'R76': (18.365, 44.225, 'F', 90.0), 'R8': (19.65, 37.555, 'F', 0.0),
        'R9': (17.65, 39.294, 'F', 90.0),
    }
    # Guard J1 locked USB D+/D- via field on F.Cu so no spiral-placed passive drops onto USB vias (ESD_CC2 already placed!)
    _j1_usb_guard = ("J1_USB_VIAS", (26.5, 37.5, 32.5, 40.3))
    placed_boxes["F"].append(_j1_usb_guard)
    placed_boxes_passives["F"].append(_j1_usb_guard)
    placed_boxes_pofv_only["F"].append(_j1_usb_guard)

    _preserved_cnt = 0
    _rem_passives = []
    for ref in sorted(passives):
        if ref in preserved_1a7a96b:
            fp = fps[ref]
            px, py, ps, pa = preserved_1a7a96b[ref]
            res = spiral_search(ref, fp, px, py, ps, [pa], placed_boxes, tht_holes, max_r=0.01, step=0.25)
            if res is not None:
                x, y, s, a, box = res
                place_fp(fp, x, y, s, a)
                if ref[0] in ("R", "C") and max(box[2] - box[0], box[3] - box[1]) < 2.3:
                    fp.Reference().SetVisible(False)
                placed_boxes[s].append((ref, box))
                pbox = (box[0] - 0.10, box[1] - 0.10, box[2] + 0.10, box[3] + 0.10)
                placed_boxes_passives[s].append((ref, pbox))
                placed_boxes_pofv_only[s].append((ref, pbox))
                placed_pos[ref] = (x, y, s, a)
                _preserved_cnt += 1
                continue
        _rem_passives.append(ref)
    print(f"Preserved {_preserved_cnt}/{len(passives)} unchanged passives at exact 1a7a96b coordinates ({len(_rem_passives)} to spiral-place).")
    passives = _rem_passives

    passives.sort(key=passive_priority)
    for ref in passives:
        fp = fps[ref]
        if ref in rail_decap_seeds:
            sx, sy, pref_side = rail_decap_seeds[ref]
        else:
            sx, sy, pref_side = exact_pin_seed(ref)
        alt_side = "B" if pref_side == "F" else "F"
        angs_p = [0.0, 90.0, 180.0, 270.0]
        res = None
        for max_r, boxes_map in (
            (3.6, placed_boxes_passives),
            (3.6, placed_boxes_pofv_only),
            (6.2, placed_boxes_passives),
            (6.2, placed_boxes_pofv_only),
            (10.5, placed_boxes_pofv_only),
            (16.0, placed_boxes_pofv_only),
            (45.0, placed_boxes_pofv_only),
            (45.0, placed_boxes),
        ):
            fg = "grid" if max_r >= 30.0 else True
            res = spiral_search(ref, fp, sx, sy, pref_side, angs_p, boxes_map, tht_holes, max_r=max_r, step=0.25, use_fine=fg)
            if res is not None:
                break
            res = spiral_search(ref, fp, sx, sy, alt_side, angs_p, boxes_map, tht_holes, max_r=max_r, step=0.25, use_fine=fg)
            if res is not None:
                break
        if res is None:
            raise RuntimeError(f"Failed to place passive {ref} near ({sx:.1f}, {sy:.1f})")
        x, y, s, a, box = res
        place_fp(fp, x, y, s, a)
        if ref[0] in ("R", "C") and max(box[2] - box[0], box[3] - box[1]) < 2.3:
            fp.Reference().SetVisible(False)
        placed_boxes[s].append((ref, box))
        pbox = (box[0] - 0.10, box[1] - 0.10, box[2] + 0.10, box[3] + 0.10)
        placed_boxes_passives[s].append((ref, pbox))
        placed_boxes_pofv_only[s].append((ref, pbox))
        placed_pos[ref] = (x, y, s, a)

    print(f"Successfully placed ALL {len(placed_pos)}/{len(comps)} footprints! (F.Cu={len(placed_boxes['F'])}, B.Cu={len(placed_boxes['B'])})")
    # Hard F.Cu <= 0.90 mm height guard under OLED shield (DISP1 CG starts at Y=5.10, OLED shield at Y=6.50; Y<=5.45 clear band has >=2.10mm Z)
    for fp in board.GetFootprints():
        if fp.GetLayer() == pcbnew.F_Cu:
            fpn = str(fp.GetFPID().GetLibItemName())
            _, _, _, cy2 = get_fp_box(fp, 0.0)
            if cy2 > 5.45:
                assert not any(k in fpn for k in ("0805", "1206", "2012", "TSSOP", "SOIC", "SOT-23")), (
                    f"F.Cu OLED-cavity height violation: {fp.GetReference()} ({fpn}) extends to Y={cy2:.2f} under DISP1!"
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
        if ref_a.startswith(("CBULK", "ESD_")) or ref_a[0] not in ("R", "C", "L", "F") or ref_a.startswith(("FID", "F1")) or gi_a.GetShape() != pcbnew.SHAPE_T_SEGMENT:
            continue
        for j in range(len(silk_items)):
            if i == j:
                continue
            fp_b, ref_b, gi_b, lay_b, bx1, by1, bx2, by2 = silk_items[j]
            if fp_a is fp_b or lay_a != lay_b:
                continue
            if not (ax2 + 0.16 < bx1 or bx2 + 0.16 < ax1 or ay2 + 0.16 < by1 or by2 + 0.16 < ay1):
                # Also avoid deleting twice if both are passives: delete only the smaller/higher index or passive vs IC
                if (ref_b.startswith(("CBULK", "ESD_", "FID", "F1")) or ref_b[0] not in ("R", "C", "L", "F") or gi_b.GetShape() != pcbnew.SHAPE_T_SEGMENT) or (ref_a > ref_b):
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
    # Trim any silkscreen graphic overlapping another footprint's pad (silk_over_copper) or silk (silk_overlap)
    silk_layers = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    pad_bbs = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            ls = p.GetLayerSet()
            pbb = p.GetBoundingBox()
            pbb.Inflate(int(round(0.11 * MM)))
            if ls.Contains(pcbnew.F_Mask):
                pad_bbs[pcbnew.F_SilkS].append((fp.GetReference(), pbb))
            if ls.Contains(pcbnew.B_Mask):
                pad_bbs[pcbnew.B_SilkS].append((fp.GetReference(), pbb))
    kept_silk = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for fp in board.GetFootprints():
        fref = fp.GetReference()
        for gi in list(fp.GraphicalItems()):
            gl = gi.GetLayer()
            if gl not in silk_layers:
                continue
            gbb = gi.GetBoundingBox()
            if any(pref != fref and gbb.Intersects(pbb) for pref, pbb in pad_bbs[gl]) or any(
                sref != fref and gbb.Intersects(sbb) for sref, sbb in kept_silk[gl]
            ):
                fp.Remove(gi)
            else:
                kept_silk[gl].append((fref, gbb))

    tb.SetRevision("Rev A")
    board.Save(PCB_PATH)
    # Inject JLCPCB JLC08101H-3313 8L 1.00mm ENIG stackup into (setup ...)
    stackup_sexpr = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.0784) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.13) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.10) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.15) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.10) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In5.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 6" (type "core") (thickness 0.13) (material "FR4") (epsilon_r 4.6) (loss_tangent 0.02))
\t\t\t(layer "In6.Cu" (type "copper") (thickness 0.0175))
\t\t\t(layer "dielectric 7" (type "prepreg") (thickness 0.0784) (material "FR4") (epsilon_r 4.05) (loss_tangent 0.02))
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
