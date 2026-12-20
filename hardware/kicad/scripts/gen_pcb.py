#!/usr/bin/env python3
"""
Generate Charm Rev A.1 (`35.10 x 52.50 x 1.00 mm`, 8-layer JLCPCB `JLC08101H-3313` ENIG)
KiCad 10 PCB (`charm.kicad_pcb`) aligned 1:1 with Wave 1 schematics and `kn-039084` v5:
  - 275 schematic components = 269 on-board footprints (239 populated SMT / 83 LCSC SKUs,
    10 DNP, 13 accessible B.Cu bring-up test pads, 5 global optical fiducials FID1..4/FID6,
    SPK1, M1 wire pads) + 6 off-board `Charm_Assembly_Only` parts; 0 NFC parts.
  - Exact `JLC08101H-3313` 1.0000 mm 8-layer stackup (0.0994 mm 3313 er=4.05 outer prepreg,
    L1 F.Cu 1oz / L2 In1.Cu unbroken GND / L3 In2.Cu Sig H + 90-ohm USB diff /
    L4 In3.Cu Sig V + USB GND ref / L5 In4.Cu split power planes / L6 In5.Cu Sig H2 /
    L7 In6.Cu unbroken GND / L8 B.Cu 1oz; w_RF=0.150 mm 50.3-ohm CPWG;
    w_USB=0.100 mm / s_USB=0.165 mm 89.6-ohm stripline).
  - Strict >=0.300 mm copper-to-edge, >=0.254 mm hole-to-Cu & hole-to-hole,
    >=0.090/0.090 mm trace/space, 0.35/0.20 mm IPC-4761 Type VII POFV vias,
    >=0.150 mm silk-to-pad, 0 courtyard overlaps, 153/153 U_EMMC1 balls intact,
    0 copper in ANT2 8L keepout [30.35..34.35, 1.25..5.50], U_PSRAM1 center paddle,
    and J4 inner keepout, and 0 F.Cu footprints in DISP1 bare-F.Cu boss keepouts.
"""
import math
import os
import re
import subprocess
import tempfile
import pcbnew

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
KICAD_DIR = os.path.dirname(SCRIPT_DIR)
LIB_DIR = os.path.join(KICAD_DIR, "libs", "charm.pretty")
SCH_PATH = os.path.join(KICAD_DIR, "charm.kicad_sch")
PCB_PATH = os.path.join(KICAD_DIR, "charm.kicad_pcb")
NET_PATH = os.path.join(tempfile.gettempdir(), "charm_rev_a1.net")
MM = 1_000_000.0

# ---------------------------------------------------------------------------
# 1. Authoritative Rev A.1 Mechanical Envelope & Keepouts (kn-039084 v5, mm)
#    Shell: [0.00, 37.60] x [0.00, 55.00] x [0.00, 15.80], CORNER_R = 3.20
#    PCB:   [1.25, 36.35] x [1.25, 53.75] (35.10 x 52.50 x 1.00 mm), R = 1.00
#    Z:     PCB_Z_F = 3.95, PCB_Z_B = 4.95, INNER_Z = 14.60, OUTER_Z = 15.80
# ---------------------------------------------------------------------------
SHELL_W, SHELL_H = 37.60, 55.00
PCB_X1, PCB_Y1, PCB_X2, PCB_Y2 = 1.25, 1.25, 36.35, 53.75
PCB_CORNER_R = 1.00
CU_EDGE_MIN = 0.30

CAM1_RECT = (2.05, 2.05, 11.05, 11.05)          # 9.00 x 9.00 mm R=0.80 flush OV5640-FF cutout
J1_NOTCH = (24.87, 47.56, 34.13, 53.75)         # 9.26 x 6.19 mm mid-mount USB-C notch (J1 @ 29.50, 46.90; +0.310mm to SMT row, +0.440mm to S1)
J1_DOG_W, J1_DOG_D = 0.70, 0.35                 # Front-corner router relief (>=0.38mm to J1 pads, opens full 9.26mm)
ANT2_RECTS = [(30.35, 1.25, 34.35, 5.50)]       # 4.00 x 4.25 mm Pulse W3008 8-layer copper keepout (v5 sec 2.1/7)

# DISP1 bare-F.Cu boss keepouts (v5 sec 4.1/7: 0 F.Cu footprints) & Z-clearance zones
DISP1_BOSS_KEEP_F = [
    (20.60, 17.60, 31.37, 31.32),               # East display-FPC mated-plug boss bare-F.Cu keepout
    (25.50, 35.10, 31.50, 41.10),               # SE FT3168 touch-IC epoxy boss bare-F.Cu keepout
]
DISP1_SE_STRIP_F = (25.44, 30.82, 32.16, 44.95) # SE touch-FPC corridor (F.Cu H <= 0.80 mm only)
DISP1_CG_F = (2.00, 5.10, 35.60, 46.30)         # DO0180FMST08 33.60 x 41.20 mm cover glass

# B.Cu assembly envelopes (for height budget & bring-up test-pad unobstructed access)
SPK1_BAY_B = (11.38, 3.38, 27.23, 11.68)        # SPK1 HDK-150808ZA-8P (body Y=3.55..11.55; 0 other B.Cu parts)
BT1_SHADOW_B = (1.45, 11.85, 28.10, 50.75)      # BT1 PRT-13851/DTP502535 cell + cradle + south wire bay
M1_CRADLE_B = (32.275, 23.50, 4.55)             # M1 LD0832AA-0099F raised rear-lid pocket (cx, cy, r_shadow)
B2_WEST_KEEP_B = (1.25, 11.60, 2.15, 51.70)     # B2 BW4GFNX39-15B1 40.1 mm straight west pocket clearance

# Tall F.Cu components (>0.90 mm) restricted to top/bottom F.Cu clear bands outside DISP1_CG_F
TALL_FCU_PARTS = {"MK1", "U12", "U21", "Q1", "ANT2"}  # U5 (1.00 mm max) permitted on F.Cu X <= 20.0 per v5 sec 4.1
# F.Cu parts with 0.80 < H <= 1.00 mm (excluded from DISP1_SE_STRIP_F)
MED_FCU_PARTS = {
    "U1", "U5", "U6", "U9", "U10", "U15", "U23", "U25", "U26",
    "U29", "U32", "U33", "J4", "L9", "Y3", "C81", "C82", "C42", "C94",
}

EDGE_PARTS = {"J1", "SW1", "SW2", "SW3", "SW4", "ANT2"}

# Exact datasheet/v5 locked mechanical anchors (asserted 0.00 mm displacement)
LOCKED_ANCHORS = {
    "J1", "SW1", "SW2", "SW3", "SW4", "ANT2", "MK1",
    "J4", "J6", "SPK1", "J3", "U3", "J8", "J_BT1", "M1",
}

TP_REFS = {
    "TP_GND1", "TP_GND2", "TP_EN1", "TP_BOOT1", "TP_U0TX1", "TP_U0RX1",
    "TP_MODEM_TX1", "TP_MODEM_RX1", "TP_3V3", "TP_3V8", "TP_VSYS1", "TP_VBUS1", "TP_VBAT1",
}
TP_LABELS = {
    "TP_GND1": "GND", "TP_GND2": "GND", "TP_EN1": "EN", "TP_BOOT1": "BOOT",
    "TP_U0TX1": "UTX", "TP_U0RX1": "URX", "TP_MODEM_TX1": "MTX", "TP_MODEM_RX1": "MRX",
    "TP_3V3": "3V3", "TP_3V8": "3V8", "TP_VSYS1": "VSYS", "TP_VBUS1": "VBUS", "TP_VBAT1": "VBAT",
}


def pt(x, y):
    return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))


def boxes_overlap(a, b, gap=0.0):
    return not (a[2] <= b[0] - gap or a[0] >= b[2] + gap or a[3] <= b[1] - gap or a[1] >= b[3] + gap)


def point_in_pcb(x, y, margin=0.0):
    """Return True iff (x, y) lies inside solid FR-4 at least `margin` mm from every Edge.Cuts feature."""
    if x < PCB_X1 + margin or x > PCB_X2 - margin or y < PCB_Y1 + margin or y > PCB_Y2 - margin:
        return False
    jx1, jy1, jx2, _jy2 = J1_NOTCH
    if (jx1 - margin) < x < (jx2 + margin) and y > jy1 - margin:
        return False
    if ((jx1 - margin) < x < (jx1 + J1_DOG_W + margin) or (jx2 - J1_DOG_W - margin) < x < (jx2 + margin)) and y > jy1 - J1_DOG_D - margin:
        return False
    for cx, cy, rf, sx_o, sy_o in (
        (PCB_X1 + PCB_CORNER_R, PCB_Y1 + PCB_CORNER_R, PCB_CORNER_R, -1, -1),
        (PCB_X2 - PCB_CORNER_R, PCB_Y1 + PCB_CORNER_R, PCB_CORNER_R, +1, -1),
        (PCB_X2 - PCB_CORNER_R, PCB_Y2 - PCB_CORNER_R, PCB_CORNER_R, +1, +1),
        (PCB_X1 + PCB_CORNER_R, PCB_Y2 - PCB_CORNER_R, PCB_CORNER_R, -1, +1),
        (jx1 - 0.50, PCB_Y2 - 0.50, 0.50, +1, +1),
        (jx2 + 0.50, PCB_Y2 - 0.50, 0.50, -1, +1),
    ):
        dx_c = (x - cx) * sx_o
        dy_c = (y - cy) * sy_o
        if 0.0 < dx_c <= rf and 0.0 < dy_c <= rf and math.hypot(dx_c, dy_c) > (rf - margin):
            return False
    # CAM1 9.0x9.0mm interior cutout with R=0.80mm corners
    cx1, cy1, cx2, cy2 = CAM1_RECT
    if (cx1 - margin) < x < (cx2 + margin) and (cy1 - margin) < y < (cy2 + margin):
        cr = 0.80
        in_corner = False
        for ccx, ccy, sx_i, sy_i in (
            (cx1 + cr, cy1 + cr, -1, -1),
            (cx2 - cr, cy1 + cr, +1, -1),
            (cx2 - cr, cy2 - cr, +1, +1),
            (cx1 + cr, cy2 - cr, -1, +1),
        ):
            dx_i = (x - ccx) * sx_i
            dy_i = (y - ccy) * sy_i
            if dx_i > 0.0 and dy_i > 0.0:
                in_corner = True
                if math.hypot(dx_i, dy_i) < cr + margin:
                    return False
        if not in_corner:
            return False
    return True


def rect_in_pcb(x1, y1, x2, y2, margin=CU_EDGE_MIN):
    nx = max(3, int(math.ceil((x2 - x1) / 0.35)) + 1)
    ny = max(3, int(math.ceil((y2 - y1) / 0.35)) + 1)
    for ix in range(nx):
        x = x1 + (x2 - x1) * ix / (nx - 1)
        for iy in range(ny):
            y = y1 + (y2 - y1) * iy / (ny - 1)
            if not point_in_pcb(x, y, margin=margin):
                return False
    return True


def in_rf_keepout(x, y, margin=0.0):
    for rx1, ry1, rx2, ry2 in ANT2_RECTS:
        if (rx1 - margin) <= x <= (rx2 + margin) and (ry1 - margin) <= y <= (ry2 + margin):
            return True
    return False


def rect_hits_rf_keepout(x1, y1, x2, y2, margin=0.0):
    return any(boxes_overlap((x1, y1, x2, y2), r, gap=margin) for r in ANT2_RECTS)


def add_rounded_poly_edge(board, vertices, radii, layer=pcbnew.Edge_Cuts, width_mm=0.10):
    """Draw a closed rounded polygon of lines and tangent arcs on `layer`."""
    n = len(vertices)
    segs = []
    for i in range(n):
        p_prev = vertices[(i - 1) % n]
        p_cur = vertices[i]
        p_next = vertices[(i + 1) % n]
        r = radii[i]
        if r <= 1e-6:
            segs.append((p_cur, None, p_cur))
            continue
        v1 = (p_prev[0] - p_cur[0], p_prev[1] - p_cur[1])
        v2 = (p_next[0] - p_cur[0], p_next[1] - p_cur[1])
        l1 = math.hypot(*v1)
        l2 = math.hypot(*v2)
        u1 = (v1[0] / l1, v1[1] / l1)
        u2 = (v2[0] / l2, v2[1] / l2)
        dot = max(-1.0, min(1.0, u1[0] * u2[0] + u1[1] * u2[1]))
        half_ang = 0.5 * math.acos(dot)
        d = r / math.tan(half_ang)
        t1 = (p_cur[0] + u1[0] * d, p_cur[1] + u1[1] * d)
        t2 = (p_cur[0] + u2[0] * d, p_cur[1] + u2[1] * d)
        bis = (u1[0] + u2[0], u1[1] + u2[1])
        bl = math.hypot(*bis)
        ub = (bis[0] / bl, bis[1] / bl)
        cd = r / math.sin(half_ang)
        center = (p_cur[0] + ub[0] * cd, p_cur[1] + ub[1] * cd)
        a1 = math.atan2(t1[1] - center[1], t1[0] - center[0])
        a2 = math.atan2(t2[1] - center[1], t2[0] - center[0])
        da = a2 - a1
        while da <= -math.pi:
            da += 2 * math.pi
        while da > math.pi:
            da -= 2 * math.pi
        amid = a1 + 0.5 * da
        mid = (center[0] + r * math.cos(amid), center[1] + r * math.sin(amid))
        segs.append((t1, mid, t2))

    w = int(round(width_mm * MM))
    for i in range(n):
        t1, mid, t2 = segs[i]
        if mid is not None:
            arc = pcbnew.PCB_SHAPE(board)
            arc.SetShape(pcbnew.SHAPE_T_ARC)
            arc.SetLayer(layer)
            arc.SetWidth(w)
            arc.SetArcGeometry(pt(*t1), pt(*mid), pt(*t2))
            board.Add(arc)
        nxt_t1 = segs[(i + 1) % n][0]
        if math.hypot(nxt_t1[0] - t2[0], nxt_t1[1] - t2[1]) > 1e-4:
            ln = pcbnew.PCB_SHAPE(board)
            ln.SetShape(pcbnew.SHAPE_T_SEGMENT)
            ln.SetLayer(layer)
            ln.SetWidth(w)
            ln.SetStart(pt(*t2))
            ln.SetEnd(pt(*nxt_t1))
            board.Add(ln)


def add_rect_outline(board, x1, y1, x2, y2, layer, width_mm=0.08):
    add_rounded_poly_edge(board, [(x1, y1), (x2, y1), (x2, y2), (x1, y2)], [0, 0, 0, 0], layer, width_mm)


def add_silk_text(board, text, x, y, layer, h_mm=0.80, w_mm=0.80, thick_mm=0.12, rot_deg=0.0):
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetLayer(layer)
    t.SetPosition(pt(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(int(round(w_mm * MM)), int(round(h_mm * MM))))
    t.SetTextThickness(int(round(thick_mm * MM)))
    t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER)
    t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
    if layer == pcbnew.B_SilkS:
        t.SetMirrored(True)
    if abs(rot_deg) > 1e-3:
        t.SetTextAngleDegrees(rot_deg)
    board.Add(t)
    return t


# ---------------------------------------------------------------------------
# 2. Export & Parse Wave 1 KiCad Schematic Netlist (1:1 parity)
# ---------------------------------------------------------------------------
def parse_netlist():
    kicad_cli = os.environ.get("KICAD_CLI", "kicad-cli")
    if not os.path.isabs(kicad_cli):
        cand = os.path.expanduser("~/.local/bin/kicad-cli")
        if os.path.isfile(cand):
            kicad_cli = cand
    subprocess.run(
        [kicad_cli, "sch", "export", "netlist", "--output", NET_PATH, SCH_PATH],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    txt = open(NET_PATH).read()
    comp_sec = txt[txt.find("(components"):txt.find("(libparts")]
    comp_blocks = re.findall(
        r'\t\t\(comp\s+\(ref "([^"]+)"\)\s+\(value "([^"]+)"\)\s+\(footprint "([^"]+)"(.*?)\n\t\t\)',
        comp_sec,
        re.S,
    )
    comps = []
    offboard = []
    for ref, val, fp_name, body in comp_blocks:
        fp_short = fp_name.split(":")[1]
        if fp_short == "Charm_Assembly_Only":
            offboard.append(ref)
            continue

        def _prop(k):
            m = re.search(rf'\(property\s+\(name "{k}"\)\s+\(value "([^"]*)"\)\)', body)
            if m:
                return m.group(1)
            m = re.search(rf'\(field\s+\(name "{k}"\)\s+"([^"]*)"\)', body)
            return m.group(1) if m else ""

        bom_type = _prop("BOM_Type")
        is_dnp = bool(re.search(r'\(property\s+\(name "dnp"\)', body)) or bom_type == "DNP"
        excl_bom = bom_type == "PCB"
        excl_pos = is_dnp or not bom_type.startswith("SMT")
        comps.append({
            "ref": ref,
            "val": val,
            "fp": fp_short,
            "lcsc": _prop("LCSC"),
            "mpn": _prop("MPN"),
            "mfr": _prop("Manufacturer"),
            "bom_type": bom_type,
            "dnp": is_dnp,
            "excl_bom": excl_bom,
            "excl_pos": excl_pos,
        })

    nets_sec = txt[txt.find("\t(nets\n"):]
    net_blocks = re.findall(
        r'\t\t\(net\n\t\t\t\(code "(\d+)"\)\n\t\t\t\(name "([^"]+)"\)(.*?)\n\t\t\)',
        nets_sec,
        re.S,
    )
    nets = {}
    pin_net = {}
    unconn_nets = {}
    for _code, name, body in net_blocks:
        nodes = re.findall(r'\(ref "([^"]+)"\)\s+\(pin "([^"]+)"\)', body)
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
    return comps, offboard, nets, pin_net, unconn_nets


# ---------------------------------------------------------------------------
# 3. Authoritative Rev A.1 Placement Table (kn-039084 v5 + PDN/RF/SI/DFM)
# ---------------------------------------------------------------------------
FIXED_PLACEMENTS = {
    # === B.Cu: Locked mechanical anchors (kn-039084 v5 exact coordinates) ===
    "J1":       (29.50, 46.90, "B", 180.0),   # Mid-mount USB-C (MC-109-C16-EP16, 1.10mm S1 slots, >=0.44mm to Edge.Cuts)
    "SW1":      (34.57,  9.50, "B", 270.0),   # East TALK button (EVPBB2A9B000, +4.00mm S of ANT2 keepout)
    "SW2":      (34.57, 15.60, "B", 270.0),   # East SNAP button (EVPBB2A9B000)
    "SW4":      (34.57, 21.70, "B", 270.0),   # East POWER button (EVPBB2A9B000)
    "SW3":      (33.70, 30.85, "B", 270.0),   # East PRIVACY 1P3T slider (K3-1311S-F1 symmetric datum, >=0.30mm to Edge.Cuts)
    "SPK1":     (19.30,  7.55, "B",   0.0),   # HDK-150808ZA-8P spring-contact speaker (bay Y=3.38..11.85, clears BT1 12.55)
    "J6":       (10.50, 14.50, "B",   0.0),   # XUNPU FPC-05F-24PH15 24P DVP FPC (-Y mouth to CAM1, 1.50mm H <= 2.40mm)
    "U3":       (16.50, 26.30, "B",   0.0),   # Quectel EG800Q-NA (2.40mm H, +3.70mm N of J8, thermal GND via grid)
    "J8":       ( 8.38, 46.20, "B",   0.0),   # XUNPU SMN-305-ARP7 4FF Nano-SIM (1.40mm H, +3.50mm S of U3, +0.35mm to SW R1.00 corner)
    "J_BT1":    (19.10, 50.60, "B",   0.0),   # JST BM03B-ACHSS-GAN-ETF 3P (-Y entry to BT1 wire bay; 1=GND W '-', 2=TS, 3=+VBAT E '+')
    "M1":       (29.10, 24.25, "B", 180.0),   # LD0832AA-0099F wire pads @ (29.10, 23.00) & (29.10, 25.50), clear of cradle (32.275, 23.50)
    "J3":       (30.00,  9.12, "B",   0.0),   # U.FL for B2 BW4GFNX39-15B1 coax (+3.62mm S of ANT2, straight coax channel, In6 C-comp cutout)

    # === B.Cu: Inline 0-stub USB ESD + SIM ESD + +1V5_CAM LDO ===
    "ESD_USB1": (29.50, 44.75, "B",   0.0),   # TPD2E2U06DRLR inline 1.5mm N of J1 A6/A7/B6/B7 (3=D_N W, 5=D_P E, 4=GND, 0.00mm stub)
    "ESD_CC1":  (31.80, 44.75, "B",  90.0),   # USB_CC1 ESD <2.0mm from J1.A5
    "ESD_CC2":  (27.00, 44.75, "B",  90.0),   # USB_CC2 ESD <2.0mm from J1.B5
    "R1":       (33.10, 45.20, "B",  90.0),   # USB_CC1 5.1k RD right at J1.A5
    "R2":       (25.90, 45.20, "B",  90.0),   # USB_CC2 5.1k RD right at J1.B5
    "ESD_SIM1": ( 5.20, 37.20, "B",   0.0),   # ESDALC6V1W5 SOT-353-5 (1.10mm H <= 2.40mm) <2.0mm N of J8 SIM pads
    "ESD_SIM2": ( 7.80, 37.20, "B",  90.0),   # USIM_DET ESD <2.0mm N of J8.SW
    "C51":      ( 9.20, 37.20, "B",  90.0),   # USIM_VDD 100nF bypass <2.0mm N of J8.C1
    "U27":      (22.20, 14.50, "B", 270.0),   # TLV75515PDBVR 1.50V SOT-23-5 (1.15mm H <= 2.40mm) beside J6 DVDD
    "C28":      (20.15, 13.70, "B",  90.0),   # U27 +3V3_CAM 1uF input cap (<1.8mm from U27.1)
    "C30":      (24.25, 14.50, "B",  90.0),   # U27 +1V5_CAM 1uF output cap (<1.8mm from U27.5)
    "C62":      (20.15, 15.60, "B",  90.0),   # J6.15 +1V5_CAM local 100nF bypass
    "R_DAMP6":  ( 5.65, 17.30, "B",   0.0),   # 33R CAM_PCLK source damping <2.0mm from J6 CAM_PCLK_RAW

    # === B.Cu: 5x 100uF 10V T520B MODEM_VBAT bulk bank (1.90mm H <= 2.40mm) ===
    "CBULK2":   ( 5.30, 19.80, "B",   0.0),   # West of U3 (v5 target zone X=2.85..7.75, Y=18.1..33.0, clears B2 west, J6 & U3)
    "CBULK3":   ( 5.30, 23.60, "B",   0.0),
    "CBULK4":   ( 5.30, 27.40, "B",   0.0),
    "CBULK5":   ( 5.30, 31.20, "B",   0.0),
    "CBULK1":   (17.75, 46.30, "B", 180.0),   # South MODEM_VBAT bulk (Pad 1 east -> clear U5.17 5x GND POFV vias)

    # === B.Cu: High-current TPS63020 buck-boost pair (1.90-2.00mm H <= 2.40mm, 0-via 0.80mm SW bars) ===
    "U7":       (17.50, 38.60, "B", 180.0),   # TPS63020DSJR +3V3_REG (SW1/2 face S to L1, VOUT=4/5 E, VIN=10/11/12 W)
    "L1":       (17.50, 42.65, "B",   0.0),   # 1.5uH +3V3 inductor (2.00mm H; 1=SW1 W, 2=SW2 E, direct 0-via 0.80mm bars)
    "C8":       (21.15, 37.30, "B",   0.0),   # 22uF 0805 +3V3_REG out cap 1 (<1.8mm from U7.4/5)
    "C9":       (21.15, 39.20, "B",   0.0),   # 22uF 0805 +3V3_REG out cap 2 (<1.5mm from U7.4/5)
    "C10":      (20.85, 40.90, "B",   0.0),   # 100nF +3V3_REG HF bypass
    "R_ISO1":   (20.85, 42.65, "B",  90.0),   # 0R 0603 +3V3_REG -> +3V3 isolation jumper right at C8/C9 -> +3V3 plane
    "C6":       (14.55, 39.60, "B",  90.0),   # 10uF 0603 +VSYS input cap (<1.4mm from U7.10/11/12)
    "C7":       (14.55, 37.40, "B",  90.0),   # 100nF +VSYS HF input cap
    "R10":      (19.05, 36.85, "B",   0.0),   # U7 FB_3V3 top divider (<2.2mm from U7.3, clear under U29.6 +3V3 via)
    "R11":      (17.05, 35.95, "B",   0.0),   # U7 FB_3V3 bottom divider (<2.0mm from U7.3)
    "C11":      (19.05, 34.95, "B",   0.0),   # U7 FB_3V3 feedforward cap (<1.2mm across R10)

    "U8":       (24.75, 38.60, "B", 180.0),   # TPS63020DSJR MODEM_3V8_PRE (SW1/2 face S to L2, VOUT=4/5 E, VIN=10/11 W)
    "L2":       (24.45, 42.65, "B",   0.0),   # 1.5uH 3.8V inductor (2.00mm H; 1=SW1 W, 2=SW2 E, direct 0-via 0.80mm bars; clears R2!)
    "C14":      (27.85, 38.00, "B",  90.0),   # 22uF 0805 MODEM_3V8_PRE out cap 1 (<1.5mm from U8.4/5)
    "C15":      (27.85, 40.90, "B",  90.0),   # 22uF 0805 MODEM_3V8_PRE out cap 2 (<1.8mm from U8.4/5)
    "C12":      (22.55, 36.10, "B",   0.0),   # 10uF 0603 VSYS_U8 input cap (<1.6mm from U8.1/10/11)
    "C13":      (22.10, 44.50, "B",  90.0),   # 100nF VSYS_U8 HF input cap
    "R12":      (26.55, 35.95, "B",   0.0),   # U8 FB_3V8 top divider (<2.0mm from U8.3 — eliminates 34.7mm trace!)
    "R13":      (24.65, 35.95, "B",   0.0),   # U8 FB_3V8 bottom divider (<2.0mm from U8.3)
    "C16":      (25.60, 34.95, "B",   0.0),   # U8 FB_3V8 feedforward cap

    # === B.Cu: 50-ohm CPWG LTE + GNSS RF front-end (0-via over unbroken In6.Cu GND) ===
    "L5":       (27.40, 12.15, "B", 180.0),   # 27nH RF ESD shunt on J3.1 -> C76 (1 E on RF line, 2 W GND)
    "C76":      (28.15, 13.45, "B",  90.0),   # 33pF DC block J3.1 -> U31.5 COM
    "U31":      (28.00, 14.85, "B",  90.0),   # Infineon BGS12P2L6E6327 SPDT (5=COM N, 3=LTE SW, 1=GNSS SE, 4=VDD NW, 6=CTRL NE)
    "C92":      (26.35, 14.20, "B",   0.0),   # U31.4 +3V3 100nF bypass (<1.2mm from U31.4 — kills 18.7mm decap!)
    "C93":      (29.60, 13.95, "B",   0.0),   # U31.6 RF_SW_GNSS 100pF RF bypass (<1.2mm from U31.6)
    "C54":      (25.85, 16.20, "B", 180.0),   # LTE pi shunt 2 (DNP, 1 E RF_LTE_OUT 0-stub, 2 W GND)
    "L4":       (26.15, 17.80, "B",  90.0),   # LTE pi series 0R (2 N RF_LTE_OUT -> 1 S RF_LTE_PI1)
    "C53":      (25.85, 19.40, "B", 180.0),   # LTE pi shunt 1 (DNP, 1 E RF_LTE_PI1 0-stub, 2 W GND)
    "C52":      (25.75, 31.80, "B",  90.0),   # 33pF LTE DC block right beside U3.35 (23.60, 32.90), clean 0.150mm CPWG
    "C77":      (28.50, 16.55, "B", 270.0),   # 47pF GNSS DC block U31.1 -> F1.1 (clears U31 B.SilkS pin-1 dot)
    "F1":       (28.50, 18.35, "B", 270.0),   # TDK B39162B4327P810 1575.42MHz SAW (1.4x1.1mm; 1=IN N, 4=OUT SW, 2/3/5=GND)
    "C78":      (28.35, 20.15, "B", 270.0),   # 100pF DC block F1.4 -> L7
    "L7":       (28.35, 21.85, "B", 270.0),   # 6.8nH LNA input match (1 N -> 2 S -> U30.3; 2.6mm E of LTE w/ GND via wall!)
    "U30":      (28.00, 27.60, "B", 270.0),   # MAX2659ELT+T GNSS LNA (3=IN NE, 6=OUT SW, 4/5=VCC SE, 1/2=GND NW)
    "C80":      (29.70, 28.20, "B",  90.0),   # 33nF U30.4/5 +3V3_GNSS bypass (<1.3mm from U30.4/5)
    "C79":      (27.50, 29.55, "B", 270.0),   # 100pF LNA output DC block (1 N -> 2 S) -> CPWG + twin-GND via to L8/U29.40

    # === B.Cu: 13 Accessible Day-1 Bring-Up Test Pads (0 overlap w/ DISP1, BT1, M1 cradle, SPK1, ANT2, B2) ===
    "TP_GND1":      (30.20, 38.20, "B", 0.0),
    "TP_3V3":       (32.50, 38.20, "B", 0.0),
    "TP_3V8":       (34.80, 38.20, "B", 0.0),
    "TP_EN1":       (30.20, 40.05, "B", 0.0),
    "TP_BOOT1":     (32.50, 40.05, "B", 0.0),
    "TP_VSYS1":     (34.80, 40.05, "B", 0.0),
    "TP_U0TX1":     (30.20, 41.90, "B", 0.0),
    "TP_U0RX1":     (32.50, 41.90, "B", 0.0),
    "TP_VBUS1":     (34.80, 41.90, "B", 0.0),
    "TP_VBAT1":     (32.50, 43.55, "B", 0.0),
    "TP_GND2":      (32.20, 25.15, "B", 0.0),
    "TP_MODEM_TX1": (31.95, 27.30, "B", 0.0),
    "TP_MODEM_RX1": (34.45, 27.30, "B", 0.0),

    # === F.Cu: Top clear band Y < 5.10 (above DISP1 CG — holds all 5 >0.90mm F.Cu parts + ANT2) ===
    "ANT2":     (32.35,  2.45, "F",   0.0),   # Pulse W3008 2.4GHz chip antenna inside [30.35..34.35, 1.25..5.50] 8L keepout
    "C101":     (35.30,  3.10, "F",  90.0),   # ANT2 feed DNP shunt 2 (just E of X=34.35 keepout, 1 S RF, 2 N GND)
    "R85":      (35.15,  4.80, "F",  90.0),   # 0R ANT2 feed series jumper (RF_2G4_ANT -> RF_2G4_50R, outside keepout)
    "C100":     (34.85,  6.25, "F",   0.0),   # ANT2 feed DNP shunt 1 (on RF_2G4_50R, S of Y=5.50 keepout)
    "C40":      (32.40,  6.40, "F", 180.0),   # 2.4GHz harmonic pi shunt 2 (1.0pF, S of Y=5.50 keepout)
    "L3":       (32.40,  7.40, "F",  90.0),   # 2.4GHz harmonic pi series (2.4nH -> U1.1 @ 32.40, 9.15)
    "C39":      (33.75,  7.95, "F",   0.0),   # 2.4GHz harmonic pi shunt 1 (1.5pF right at U1.1, 0-via 0.150mm CPWG)
    "MK1":      (12.62,  3.30, "F", 270.0),   # ICS-43434 MEMS mic (0.98mm H, port @ 12.62,2.59, frozen to enclosure duct)
    "U12":      (17.40,  3.20, "F",   0.0),   # DRV2605LDGST haptic driver (1.10mm H, Y=1.42..4.98 < 5.10 DISP1 CG)
    "U21":      (22.20,  3.45, "F", 270.0),   # TLV75728PDBVR +2V8_CAM 1A LDO (1.15mm H, Y < 5.10 DISP1 CG)
    "Q1":       (25.40,  3.45, "F", 270.0),   # AO3401A +3V3_AUDIO PFET (1.00mm H, Y < 5.10 DISP1 CG)
    "U18":      (28.30,  3.45, "F",   0.0),   # TPS22916CNYFPR +3V3_CAM DSBGA-4 (0.50mm H, +1.4mm W of ANT2 keepout 30.35)

    # === F.Cu: ESP32-S3FN8 + 40MHz XTAL + Quad PSRAM + Damping (100% clear of DISP1 east boss [20.60..31.37, 17.60..31.32]) ===
    "U1":       (28.95, 12.90, "F", 270.0),   # ESP32-S3FN8 QFN-56 (0.85mm H; crtyd [25.10..32.80, 9.05..16.75])
    "Y1":       (34.70, 12.60, "F",  90.0),   # S201640M9PF10PPM 40MHz XTAL (<1.6mm from U1.53/54, 0-via planar F.Cu)
    "XTAL_L1":  (33.50, 11.15, "F",  90.0),   # 24nH XTAL_P series inductor (<1.2mm from U1.54 & Y1.3, 0-via F.Cu)
    "C69":      (34.10,  9.55, "F",   0.0),   # 12pF XTAL_P_FLT load cap (<1.1mm from XTAL_L1, 0-via F.Cu, clears SW1 NPTH)
    "C22":      (10.80,  5.55, "F",   0.0),   # J4 +3V3 100nF bypass (clears J4 F.SilkS pin-1 dot & chevron)
    "C68":      (34.90, 14.30, "F", 180.0),   # 12pF XTAL_N load cap (0-via F.Cu)
    "R_DAMP4":  (35.05, 15.10, "F",  90.0),   # 33R I2S_BCLK damping (<1.8mm from U1.45)
    "R_DAMP1":  (32.55, 17.15, "F",   0.0),   # 47R CAM_XCLK damping (near U1.36, E of 31.37 boss)
    "R_DAMP2":  (27.20,  7.75, "F",  90.0),   # 33R OLED_SCLK damping (<1.4mm from U1.14)
    "R_DAMP3":  (23.75, 15.10, "F", 180.0),   # 22R EMMC_CLK damping (pad 1 direct 1.24mm W of U1.27, pad 2 faces U_EMMC1)
    "R_ISO4":   (22.75, 16.55, "F",   0.0),   # 0R DNP U1_VDD_SPI -> +3V3 jumper (clear of U1.27..29 SW fanout, N of 17.60 boss)
    "U_PSRAM1": (33.85, 19.30, "F",   0.0),   # APS6404L-3SQR-ZR USON-8 (pins 1..3 CS/SPI_Q/WP face W toward U1.32..34, 0 paddle cross)
    "C70":      (33.85, 21.75, "F",   0.0),   # U_PSRAM1 U1_VDD_SPI 1uF local bypass (<1.5mm from U_PSRAM1.8)
    "R55":      (33.85, 22.85, "F",   0.0),   # PSRAM_CS_N 10k pullup beside U_PSRAM1.1
    "U17":      (23.10,  9.20, "F",   0.0),   # SN74AVC4T774RSVR 1.8V<->3.3V modem UART translator (0.55mm H)

    # === F.Cu: DISP1 J4 B2B (EXACT 18.80, 13.67 per v5!) + U24 + U32 + U_EMMC1 153-ball ===
    "J4":       (18.80, 13.67, "F",   0.0),   # CHIN-BAN GY071S034 34P B2B (EXACT v5 (18.80,13.67), 0.80mm H, -8% paste)
    "U24":      (18.80, 16.70, "F",   0.0),   # TPS22916CNYFPR +3V3_DISP DSBGA-4 (0.50mm H, <1.8mm S of J4, W of 20.60 boss)
    "U32":      (13.60,  8.20, "F",   0.0),   # TXU0102DCUR mic clock gate (0.90mm H, between MK1 & U1)
    "R_DAMP5":  (16.10,  7.40, "F",  90.0),   # 33R MIC_BCLK damping (<1.8mm from U32.7)
    "U_EMMC1":  (11.20, 24.50, "F",   0.0),   # Samsung KLMBG2JETD-B041 32GB eMMC (153/153 balls, 0.80mm H, C2/N2 clear of U3 pads)
    "C41":      ( 4.40, 22.25, "F",  90.0),   # EMMC_VDDI 1uF bypass right W of U_EMMC1.C2
    "C42":      ( 4.30, 25.80, "F",  90.0),   # U_EMMC1 +3V3 4.7uF 0603 local bulk
    "C43":      ( 4.40, 28.40, "F",  90.0),   # U_EMMC1 +3V3 100nF local decap

    # === F.Cu: GNSS AT6558R + TCXO Y2 + 32kHz Y3 + U28 + U33 (100% clear of BOTH DISP1 bosses & SE strip!) ===
    "U29":      (21.40, 35.60, "F",   0.0),   # AT6558R-5N32 QFN-40 (0.85mm H; crtyd [18.45..24.35, 32.65..38.55])
    "L8":       (19.60, 31.95, "F", 270.0),   # 6.2nH GNSS RF input match (1 N -> 2 S, 0.86mm direct to U29.40, 0-via F.Cu CPWG)
    "C87":      (20.60, 30.40, "F",  90.0),   # AT6558R VDD_PLL 100nF (1 S @ 30.88 -> straight 0-via F.Cu direct to U29.38)
    "C86":      (18.00, 32.00, "F",   0.0),   # AT6558R VDD_RF  100nF (1 E @ 18.48 -> 1.8mm 0-via F.Cu direct to U29.39)
    "R20":      (17.55, 10.60, "F",   0.0),   # +1.35mm north of J4.12 for unobstructed J4 north-row dogbone fanout
    "R50":      (15.45, 10.60, "F",   0.0),   # +1.35mm north of J4.2..8 for unobstructed J4 north-row dogbone fanout
    "C96":      (20.00, 10.60, "F",   0.0),   # +1.35mm north of J4.18..24 for unobstructed J4 north-row dogbone fanout
    "C84":      (17.55, 36.85, "F",   0.0),   # U29 GNSS_VDD12BK local bypass (<1.5mm direct W of U29.10!)
    "C85":      (24.90, 34.80, "F",   0.0),   # U29 GNSS_VDD_ANA local bypass (<1.5mm)
    "C59":      (19.90,  3.20, "F",  90.0),   # U12 DRV_REG 1uF local bypass (<1.5mm)
    "Y2":       (16.20, 35.00, "F", 270.0),   # YXC YSO510TP 26MHz TCXO (C7503005, 0.80mm H; 1=NC, 3=OUT, 4=VCC, 0-via)
    "C91":      (17.75, 35.55, "F",  90.0),   # 1nF TCXO AC-coupling inline Y2.3 -> U29.3 (0-via F.Cu)
    "C90":      (16.20, 32.90, "F",   0.0),   # 100nF Y2.4 GNSS_VX_OUT bypass (<1.2mm from Y2.4)
    "Y3":       (19.80, 39.85, "F", 180.0),   # YXC X321532768SI 32.768kHz (C48616912, 0.90mm H; <1.5mm S of U29.11/12, 0-via)
    "C74":      (17.30, 39.85, "F",  90.0),   # Y3 DNP load cap 1 (0-via F.Cu)
    "C75":      (22.30, 39.85, "F",  90.0),   # Y3 DNP load cap 2 (0-via F.Cu)
    "L9":       (24.40, 39.85, "F",  90.0),   # 2.2uH GNSS VCORE inductor (outside [25.50..31.50] & <25.44; near U29.23)
    "C81":      (24.30, 31.95, "F",   0.0),   # 4.7uF 0603 GNSS_VCORE cap near U29.23 (outside SE strip)
    "U28":      (24.20, 41.80, "F",   0.0),   # TPS22916CNYFPR +3V3_GNSS DSBGA-4 (0.50mm H)
    "C72":      (22.90, 41.80, "F",  90.0),   # U28 +3V3 input cap
    "C73":      (25.50, 41.80, "F",  90.0),   # U28 +3V3_GNSS output cap (0.50mm H <= 0.80mm, S of 41.10 boss)
    "U33":      (16.00, 41.90, "F",   0.0),   # TXU0202DCUR GNSS UART dual-supply isolator (0.90mm H, +3V3/+3V3_GNSS boundary)
    "C98":      (13.85, 41.40, "F",  90.0),   # U33.3 +3V3 100nF bypass (<1.5mm)
    "C99":      (18.15, 41.40, "F",  90.0),   # U33.7 +3V3_GNSS 100nF bypass (<1.5mm)
    "R80":      (13.85, 42.90, "F",   0.0),   # 100k GNSS_MCU_RXD pullup to +3V3 right at U33.4
    "R81":      (18.15, 42.90, "F",   0.0),   # 100k GNSS_UART_RX pullup to +3V3_GNSS right at U33.8

    # === F.Cu: South Power Hub (U5 BQ24074 @ X<=20.0, U6 MAX17048, U13 TPS22965, R_ISO2||R_ISO3) ===
    "U5":       (16.40, 46.20, "F",   0.0),   # BQ24074RGTR charger (1.00mm max, X=16.4<=20.0 per v5 sec 4.1, 5x EP thermal vias)
    "C1":       (19.60, 44.10, "F",   0.0),   # U5.13 +VBUS 4.7uF 0603 input cap (<1.6mm from U5.13, clears U5.14-16 N escape)
    "C3":       (19.35, 46.20, "F",  90.0),   # U5.10/11 +VSYS 4.7uF 0603 output cap (<1.4mm from U5.10/11)
    "C5":       (13.45, 45.80, "F",  90.0),   # U5.2/3 +VBAT 4.7uF 0603 cap (<1.5mm from U5.2/3)
    "R_ISO2":   (21.40, 45.20, "F",   0.0),   # 0R 0805 +VSYS -> VSYS_U8 jumper #1 (0.55mm H; bridges U5 +VSYS to U8 VSYS_U8)
    "R_ISO3":   (21.40, 47.00, "F",   0.0),   # 0R 0805 +VSYS -> VSYS_U8 jumper #2 (parallel w/ R_ISO2 -> <=10mOhm)
    "U13":      (28.00, 42.70, "F", 180.0),   # TPS22965DSGR WSON-8 (0.75mm H <= 0.80mm, S of 41.10 boss; 1/2/4 E from U8, 7/8 W to MODEM_VBAT)
    "C18":      (25.30, 43.40, "F",  90.0),   # U13.7/8 MODEM_VBAT 10uF 0603 output cap (<1.6mm)
    "C17":      (28.00, 44.60, "F",   0.0),   # U13.6 CT 10nF soft-start cap (<1.4mm)
    "U6":       (16.40, 50.80, "F", 180.0),   # MAX17048G+T10 fuel gauge (right above J_BT1.3 +VBAT & U5.2/3, 4x EP vias)
    "C4":       (19.20, 50.80, "F",  90.0),   # U6 +VBAT 1uF local bypass (<1.6mm)

    # === F.Cu: I2C Mux, Dual GPIO Expanders, Modem Status, Audio Amp, IMU ===
    "U25":      (10.20, 34.40, "F",   0.0),   # TCA9548ARGER I2C mux (0.85mm H, clean west-center hub)
    "U15":      ( 5.65, 39.80, "F",   0.0),   # PCA9535AHF,128 #1 @ 0x20 (0.85mm H; +0.45mm E for wide W pin-5 MODEM_EN fanout)
    "U26":      ( 9.60, 45.40, "F",   0.0),   # PCA9535AHF,128 #2 @ 0x21 (0.85mm H)
    "U23":      ( 4.30, 33.40, "F",   0.0),   # TXU0102DCUR modem RI/STATUS translator (0.90mm H)
    "U10":      ( 5.20, 50.40, "F",  90.0),   # BMI270 6-axis IMU (0.83mm H, quiet SW corner away from bucks/RF)
    "U9":       (18.80,  8.60, "F",  90.0),   # MAX98357AETE+T Class-D amp (0.80mm H, directly above SPK1 for <3mm SPK_P/N!)
    "Q3":       (12.20, 39.40, "F",  90.0),   # 2N7002KN MODEM_PWRKEY driver
    "Q4":       (12.20, 41.40, "F",  90.0),   # 2N7002KN MODEM_RESET driver
    "ESD_SW4":  (34.40, 24.40, "F",  90.0),   # SW4_PWR_N ESD right by SW4

    # === 5x Global Optical Fiducials (1.0mm ENIG Cu / 2.0mm mask opening, >=1.0mm clearance, wide diagonal spread) ===
    "FID1":     ( 3.20, 12.90, "F",   0.0),   # NW F.Cu fiducial
    "FID2":     (34.85, 29.50, "F",   0.0),   # E  F.Cu fiducial (31.6 x 34.3 mm 3-point triangle, 100% clear of U1 fanout!)
    "FID3":     ( 2.85, 52.15, "F",   0.0),   # SW F.Cu fiducial (32.1 x 44.5 mm 3-point triangle)
    "FID4":     ( 3.30, 35.20, "B",   0.0),   # W  B.Cu fiducial (clears B2 west 2.15, CBULK5, ESD_SIM1)
    "FID6":     (34.80, 44.60, "B",   0.0),   # SE B.Cu fiducial (32.9 mm diagonal baseline w/ FID4)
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
            w = pcbnew.ToMM(g.GetWidth()) * 0.5
            cxs.extend((pcbnew.ToMM(gb.GetX()) + w, pcbnew.ToMM(gb.GetRight()) - w))
            cys.extend((pcbnew.ToMM(gb.GetY()) + w, pcbnew.ToMM(gb.GetBottom()) - w))
    xs, ys = [], []
    for p in fp.Pads():
        bb = p.GetBoundingBox()
        xs.extend((pcbnew.ToMM(bb.GetX()) - pad_margin, pcbnew.ToMM(bb.GetRight()) + pad_margin))
        ys.extend((pcbnew.ToMM(bb.GetY()) - pad_margin, pcbnew.ToMM(bb.GetBottom()) + pad_margin))
    if cxs and xs:
        return (min(min(cxs), min(xs)), min(min(cys), min(ys)), max(max(cxs), max(xs)), max(max(cys), max(ys)))
    if cxs:
        return (min(cxs), min(cys), max(cxs), max(cys))
    if xs:
        return (min(xs), min(ys), max(xs), max(ys))
    bb = fp.GetBoundingBox(False, False)
    return (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def record_tht_holes(ref, fp, tht_holes):
    for p in fp.Pads():
        if p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
            bb = p.GetBoundingBox()
            is_npth = p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            m = 0.34 if is_npth else 0.28
            tht_holes.append((
                ref,
                pcbnew.ToMM(bb.GetX()) - m,
                pcbnew.ToMM(bb.GetY()) - m,
                pcbnew.ToMM(bb.GetRight()) + m,
                pcbnew.ToMM(bb.GetBottom()) + m,
            ))


_FP_EXT_CACHE = {}


def get_fp_local_ext(ref, fp, side, ang):
    key = (ref, side, round(ang % 360.0, 1))
    ext = _FP_EXT_CACHE.get(key)
    if ext is None:
        place_fp(fp, 20.0, 25.0, side, ang)
        b = get_fp_box(fp, pad_margin=0.02)
        pads = []
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            pads.append((
                p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH,
                pcbnew.ToMM(bb.GetX()) - 20.0,
                pcbnew.ToMM(bb.GetY()) - 25.0,
                pcbnew.ToMM(bb.GetRight()) - 20.0,
                pcbnew.ToMM(bb.GetBottom()) - 25.0,
            ))
        ext = ((b[0] - 20.0, b[1] - 25.0, b[2] - 20.0, b[3] - 25.0), pads)
        _FP_EXT_CACHE[key] = ext
    return ext


def is_valid_placement(ref, fp, x, y, side, ang, placed_boxes, tht_holes):
    (dx1, dy1, dx2, dy2), lpads = get_fp_local_ext(ref, fp, side, ang)
    box = (x + dx1, y + dy1, x + dx2, y + dy2)

    # Fast same-side courtyard/pad overlap reject FIRST (with +0.04mm guard; +0.25mm around fiducials)
    is_fid = ref.startswith("FID")
    for oref, obox in placed_boxes[side]:
        extra = 0.25 if (is_fid or oref.startswith("FID")) else 0.04
        if boxes_overlap(box, obox, gap=extra):
            return None

    # 2. ANT2 8-layer keepout [30.35..34.35, 1.25..5.50]: 0 other footprints on F.Cu or B.Cu!
    if ref != "ANT2" and rect_hits_rf_keepout(box[0], box[1], box[2], box[3], margin=0.15):
        return None

    # 3. F.Cu DISP1 bare-F.Cu boss keepouts & Z-envelope rules (kn-039084 v5 sec 4.1 & 7)
    if side == "F":
        for broi in DISP1_BOSS_KEEP_F:
            if boxes_overlap(box, broi, gap=0.05):
                return None
        if ref in TALL_FCU_PARTS and boxes_overlap(box, DISP1_CG_F, gap=-0.22):
            return None
        if ref in MED_FCU_PARTS and boxes_overlap(box, DISP1_SE_STRIP_F, gap=0.02):
            return None
        if ref == "U5" and x > 20.0:
            return None
    else:
        if ref != "SPK1" and boxes_overlap(box, SPK1_BAY_B, gap=0.05):
            return None
        if ref not in LOCKED_ANCHORS and boxes_overlap(box, B2_WEST_KEEP_B, gap=0.0):
            return None
        if boxes_overlap(box, (11.90, 1.85, 13.35, 3.30), gap=0.0):
            return None
        if ref in TP_REFS:
            if boxes_overlap(box, BT1_SHADOW_B, gap=0.05):
                return None
            if math.hypot(x - M1_CRADLE_B[0], y - M1_CRADLE_B[1]) < M1_CRADLE_B[2] + 0.55:
                return None

    # 4. Zero collision with opposite/same-side PTH/NPTH holes & annular rings
    for href, hx1, hy1, hx2, hy2 in tht_holes:
        if href != ref and boxes_overlap(box, (hx1, hy1, hx2, hy2), gap=0.02):
            return None

    # 5. Every single copper pad >= 0.300 mm from Edge.Cuts; non-edge courtyards inside PCB
    if ref not in EDGE_PARTS and ref not in LOCKED_ANCHORS:
        if not rect_in_pcb(box[0], box[1], box[2], box[3], margin=0.10):
            return None
    if is_fid and not rect_in_pcb(x - 1.10, y - 1.10, x + 1.10, y + 1.10, margin=0.0):
        return None
    pad_margin = CU_EDGE_MIN + (0.002 if ref in LOCKED_ANCHORS else 0.025)
    for is_npth, px1, py1, px2, py2 in lpads:
        if not rect_in_pcb(x + px1, y + py1, x + px2, y + py2, margin=0.25 if is_npth else pad_margin):
            return None

    return box


def spiral_search(ref, fp, sx, sy, side, angs, placed_boxes, tht_holes, max_r=45.0, step=0.25):
    for ang in angs:
        box = is_valid_placement(ref, fp, sx, sy, side, ang, placed_boxes, tht_holes)
        if box is not None:
            return (sx, sy, side, ang, box)
    if max_r <= 0.02:
        return None
    r = step
    while r <= max_r + 1e-6:
        n_pts = max(8, int(round(2 * math.pi * r / step)))
        for k in range(n_pts):
            theta = 2 * math.pi * k / n_pts
            x = round((sx + r * math.cos(theta)) * 20.0) / 20.0
            y = round((sy + r * math.sin(theta)) * 20.0) / 20.0
            if x < PCB_X1 or x > PCB_X2 or y < PCB_Y1 or y > PCB_Y2:
                continue
            for ang in angs:
                box = is_valid_placement(ref, fp, x, y, side, ang, placed_boxes, tht_holes)
                if box is not None:
                    return (x, y, side, ang, box)
        r += step
    return None


def main():
    comps, offboard, nets, pin_net, unconn_nets = parse_netlist()
    assert len(comps) == 269, f"Expected 269 on-board components (275 total - 6 off-board), got {len(comps)}"

    board = pcbnew.BOARD()

    # 1. Configure 8 copper layers, 1.00 mm JLC08101H-3313 stackup, and strict JLCPCB 8L free-tier DRC
    board.SetCopperLayerCount(8)
    ds = board.GetDesignSettings()
    ds.SetBoardThickness(int(round(1.00 * MM)))
    ds.m_TrackMinWidth = int(round(0.09 * MM))
    ds.m_ViasMinSize = int(round(0.35 * MM))
    ds.m_ViasMinDrill = int(round(0.20 * MM))
    ds.m_MinThroughDrill = int(round(0.20 * MM))
    ds.m_ViasMinAnnularWidth = int(round(0.075 * MM))
    ds.m_CopperEdgeClearance = int(round(CU_EDGE_MIN * MM))   # Strict >= 0.300 mm board-wide!
    ds.m_HoleToHoleMin = int(round(0.254 * MM))               # Strict >= 0.254 mm (10 mil)
    ds.m_HoleClearance = int(round(0.254 * MM))               # Strict >= 0.254 mm (10 mil)
    ds.m_MinClearance = int(round(0.09 * MM))
    ds.m_SilkClearance = int(round(0.15 * MM))                # Strict >= 0.150 mm silk-to-pad

    tb = board.GetTitleBlock()
    tb.SetTitle("Charm Rev A.1 — 8L Wearable AI Companion Mainboard")
    tb.SetRevision("Rev A.1")
    tb.SetDate("2026-12-19")
    tb.SetComment(0, "35.10 x 52.50 x 1.00 mm | 8L JLC08101H-3313 ENIG | IPC-4761 Type VII POFV ($0)")
    tb.SetComment(1, "50R CPWG (F.Cu/B.Cu ref In1/In6 GND): w=0.150mm g=0.220mm | 90R USB (In2 ref In1+In3 GND): w=0.100mm s=0.165mm")

    # 2. Register all schematic nets (including unconnected-* single-pin nets for 0-warning --schematic-parity)
    net_objs = {}
    for net_name in sorted(set(nets.keys()) | set(unconn_nets.keys())):
        ni = pcbnew.NETINFO_ITEM(board, net_name)
        board.Add(ni)
        net_objs[net_name] = ni

    nc_mgr = ds.m_NetSettings

    def add_nc(name, tw, cl, via_d=0.35, via_dr=0.20, diff_w=0.10, diff_g=0.165):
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
    add_nc("RF_50OHM", 0.15, 0.15)                            # w_RF=0.150mm (+0.200mm CPWG zone gap) -> 50.3 ohm on JLC08101H-3313 3313 0.0994mm PP
    add_nc("DIFF_90", 0.10, 0.12, diff_w=0.10, diff_g=0.165)  # w=0.100mm s=0.165mm -> 89.6 ohm on In2.Cu (ref In1+In3 GND)

    rf_nets = {
        "RF_2G4_50R", "RF_2G4_ANT", "RF_2G4_MCU", "RF_GNSS_ANT", "RF_GNSS_AT_M",
        "RF_GNSS_LNA_IN", "RF_GNSS_LNA_M", "RF_GNSS_LNA_OUT", "RF_GNSS_RX_IN",
        "RF_GNSS_SAW", "RF_GNSS_SW_OUT", "RF_LTE_J3", "RF_LTE_MODEM", "RF_LTE_OUT",
        "RF_LTE_PI1", "RF_SW_COM",
    }
    pwr_nets = {
        "+1V5_CAM", "+1V8_CELL", "+2V8_CAM", "+3V3", "+3V3_AUDIO", "+3V3_CAM",
        "+3V3_DISP", "+3V3_GNSS", "+3V3_REG", "+VBAT", "+VBUS", "+VSYS", "VSYS_U8",
        "CAM_AVDD_FLT", "EMMC_VDDI", "GNSS_DX_OUT", "GNSS_VCORE", "GNSS_VDD12BB",
        "GNSS_VDD12BK", "GNSS_VDD_ANA", "GNSS_VDD_PLL", "GNSS_VDD_RF", "GNSS_VX_OUT",
        "MODEM_3V8_PRE", "MODEM_VBAT", "SW1_3V3", "SW1_3V8", "SW2_3V3", "SW2_3V8",
        "U1_VDD_SPI",
    }
    diff_nets = {"USB_D_P", "USB_D_N"}

    for net_name in net_objs:
        if net_name in rf_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "RF_50OHM")
        elif net_name in pwr_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "POWER")
        elif net_name in diff_nets:
            nc_mgr.SetNetclassPatternAssignment(net_name, "DIFF_90")
    nc_mgr.RecomputeEffectiveNetclasses()

    # 3. Edge.Cuts: 35.10 x 52.50 mm ([1.25..36.35] x [1.25..53.75], R=1.00) + J1_NOTCH + CAM1 9.0x9.0mm cutout
    outer_verts = [
        (PCB_X1, PCB_Y1),
        (PCB_X2, PCB_Y1),
        (PCB_X2, PCB_Y2),
        (J1_NOTCH[2], PCB_Y2),
        (J1_NOTCH[2], J1_NOTCH[1] - J1_DOG_D),
        (J1_NOTCH[2] - J1_DOG_W, J1_NOTCH[1] - J1_DOG_D),
        (J1_NOTCH[2] - J1_DOG_W, J1_NOTCH[1]),
        (J1_NOTCH[0] + J1_DOG_W, J1_NOTCH[1]),
        (J1_NOTCH[0] + J1_DOG_W, J1_NOTCH[1] - J1_DOG_D),
        (J1_NOTCH[0], J1_NOTCH[1] - J1_DOG_D),
        (J1_NOTCH[0], PCB_Y2),
        (PCB_X1, PCB_Y2),
    ]
    outer_radii = [
        PCB_CORNER_R, PCB_CORNER_R, PCB_CORNER_R,
        0.50, J1_DOG_D, J1_DOG_D, 0.17, 0.17, J1_DOG_D, J1_DOG_D, 0.50,
        PCB_CORNER_R,
    ]
    add_rounded_poly_edge(board, outer_verts, outer_radii, pcbnew.Edge_Cuts, 0.10)
    add_rounded_poly_edge(
        board,
        [(CAM1_RECT[0], CAM1_RECT[1]), (CAM1_RECT[2], CAM1_RECT[1]),
         (CAM1_RECT[2], CAM1_RECT[3]), (CAM1_RECT[0], CAM1_RECT[3])],
        [0.80, 0.80, 0.80, 0.80],
        pcbnew.Edge_Cuts,
        0.10,
    )

    # Mechanical & manufacturing reference outlines on Dwgs.User (kn-039084 v5)
    add_rect_outline(board, 0.00, 0.00, SHELL_W, SHELL_H, pcbnew.Dwgs_User, 0.10)
    add_rect_outline(board, *DISP1_CG_F, pcbnew.Dwgs_User, 0.10)
    add_rect_outline(board, 3.50, 6.50, 34.11, 44.90, pcbnew.Dwgs_User, 0.08)
    for _broi in DISP1_BOSS_KEEP_F:
        add_rect_outline(board, *_broi, pcbnew.Dwgs_User, 0.08)
    add_rect_outline(board, 1.45, 12.55, 27.40, 50.05, pcbnew.Dwgs_User, 0.08)
    add_rect_outline(board, 2.30, 2.30, 10.80, 10.80, pcbnew.Dwgs_User, 0.08)
    for _aroi in ANT2_RECTS:
        add_rect_outline(board, *_aroi, pcbnew.Dwgs_User, 0.08)

    # 4. Rule Areas:
    # 4a. ANT2 Pulse W3008 8-layer copper keepout [30.35..34.35, 1.25..5.50] across ALL 8 copper layers
    inner_bot_cu = pcbnew.LSET()
    for _cl in (pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
                pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu):
        inner_bot_cu.AddLayer(_cl)
    f_only = pcbnew.LSET()
    f_only.AddLayer(pcbnew.F_Cu)

    for rx1, ry1, rx2, ry2 in ANT2_RECTS:
        zb = pcbnew.ZONE(board)
        zb.SetIsRuleArea(True)
        zb.SetZoneName("RF_KEEPOUT_ANT2_IN1_B")
        zb.SetLayerSet(inner_bot_cu)
        zb.SetDoNotAllowZoneFills(True)
        zb.SetDoNotAllowVias(True)
        zb.SetDoNotAllowTracks(True)
        zb.SetDoNotAllowPads(True)
        zb.SetDoNotAllowFootprints(True)
        olb = zb.Outline()
        olb.NewOutline()
        for vx, vy in ((rx1, ry1), (rx2, ry1), (rx2, ry2), (rx1, ry2)):
            olb.Append(int(round(vx * MM)), int(round(vy * MM)))
        board.Add(zb)

        zf = pcbnew.ZONE(board)
        zf.SetIsRuleArea(True)
        zf.SetZoneName("RF_KEEPOUT_ANT2_FCU")
        zf.SetLayerSet(f_only)
        zf.SetDoNotAllowZoneFills(True)
        zf.SetDoNotAllowVias(True)
        zf.SetDoNotAllowTracks(False)
        zf.SetDoNotAllowPads(False)
        zf.SetDoNotAllowFootprints(False)
        olf = zf.Outline()
        olf.NewOutline()
        for vx, vy in ((rx1, ry1), (rx2, ry1), (rx2, ry2), (rx1, ry2)):
            olf.Append(int(round(vx * MM)), int(round(vy * MM)))
        board.Add(zf)

    # 4b. J3.1 U.FL signal-pad In6.Cu shunt-capacitance compensation cutout (P2-RF-18; referenced to In5.Cu GND)
    in6_only = pcbnew.LSET()
    in6_only.AddLayer(pcbnew.In6_Cu)
    zj3 = pcbnew.ZONE(board)
    zj3.SetIsRuleArea(True)
    zj3.SetZoneName("RF_J3_PAD1_IN6_CCOMP")
    zj3.SetLayerSet(in6_only)
    zj3.SetDoNotAllowZoneFills(True)
    zj3.SetDoNotAllowVias(True)
    zj3.SetDoNotAllowTracks(True)
    olj3 = zj3.Outline()
    olj3.NewOutline()
    for vx, vy in ((27.90, 8.57), (29.05, 8.57), (29.05, 9.67), (27.90, 9.67)):
        olj3.Append(int(round(vx * MM)), int(round(vy * MM)))
    board.Add(zj3)

    # 5. Load all 269 on-board footprints with 100% pad integrity (incl. all 153/153 U_EMMC1 balls) & exact flags
    fps = {}
    for c in comps:
        ref = c["ref"]
        fp = pcbnew.FootprintLoad(LIB_DIR, c["fp"])
        if fp is None:
            raise RuntimeError(f"Missing footprint {c['fp']} for {ref}")
        fp.SetFPID(pcbnew.LIB_ID("charm", c["fp"]))
        fp.SetReference(ref)
        fp.SetValue(c["val"])
        fp.SetDNP(bool(c["dnp"]))
        fp.SetExcludedFromBOM(bool(c["excl_bom"]))
        fp.SetExcludedFromPosFiles(bool(c["excl_pos"]))
        fp.Reference().SetVisible(False)
        fp.Value().SetVisible(False)
        for _fk, _fv in (("LCSC", c["lcsc"]), ("MPN", c["mpn"]), ("Manufacturer", c["mfr"]), ("BOM_Type", c["bom_type"])):
            if _fv:
                fp.SetField(_fk, _fv)
                _fld = fp.GetField(_fk)
                if _fld is not None:
                    _fld.SetVisible(False)
        board.Add(fp)
        for p in fp.Pads():
            pnum = p.GetNumber()
            if pnum:
                nname = pin_net.get((ref, pnum))
                if nname and nname in net_objs:
                    p.SetNet(net_objs[nname])
        if ref == "U_EMMC1":
            assert len(list(fp.Pads())) == 153, f"U_EMMC1 must preserve all 153 balls, got {len(list(fp.Pads()))}"
        fps[ref] = fp

    # 6. Place LOCKED_ANCHORS first at exact kn-039084 v5 coordinates (assert 0.00 mm displacement!)
    placed_boxes = {"F": [], "B": []}
    tht_holes = []
    placed_pos = {}

    for ref in sorted(LOCKED_ANCHORS):
        sx, sy, side, ang = FIXED_PLACEMENTS[ref]
        fp = fps[ref]
        box = is_valid_placement(ref, fp, sx, sy, side, ang, placed_boxes, tht_holes)
        if box is None:
            raise RuntimeError(f"Locked v5 anchor {ref} failed validation at ({sx}, {sy}, {side}, {ang})")
        place_fp(fp, sx, sy, side, ang)
        placed_boxes[side].append((ref, box))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (sx, sy, side, ang)

    # 7. Place remaining FIXED_PLACEMENTS in deterministic priority order
    rem_fixed = [r for r in FIXED_PLACEMENTS if r not in LOCKED_ANCHORS]
    for r in rem_fixed:
        if r not in fps:
            raise RuntimeError(f"FIXED_PLACEMENTS contains unknown ref {r}")
    nudged = []
    for ref in rem_fixed:
        sx, sy, side, ang = FIXED_PLACEMENTS[ref]
        fp = fps[ref]
        res = spiral_search(ref, fp, sx, sy, side, [ang], placed_boxes, tht_holes, max_r=0.01)
        if res is None:
            res = spiral_search(ref, fp, sx, sy, side, [ang], placed_boxes, tht_holes, max_r=2.5, step=0.15)
        if res is None:
            angs = [ang, (ang + 180) % 360] if (ref.startswith("CBULK") or ref in TP_REFS) else [
                ang, (ang + 90) % 360, (ang + 180) % 360, (ang + 270) % 360
            ]
            res = spiral_search(ref, fp, sx, sy, side, angs, placed_boxes, tht_holes, max_r=8.0, step=0.20)
        if res is None:
            raise RuntimeError(f"Failed to place fixed component {ref} near ({sx}, {sy}, {side})")
        x, y, s, a, box = res
        if math.hypot(x - sx, y - sy) > 0.02 or abs((a - ang) % 360.0) > 0.1:
            nudged.append((ref, sx, sy, side, ang, x, y, s, a))
            print(f"  [nudge] {ref:12s}: ({sx:5.2f},{sy:5.2f},{side},{ang:3.0f}) -> ({x:5.2f},{y:5.2f},{s},{a:3.0f})")
        place_fp(fp, x, y, s, a)
        placed_boxes[s].append((ref, box))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (x, y, s, a)

    # 8. Place remaining local decoupling/pull-up/pull-down/bias passives tight beside their target IC pins
    corridor_guards_f = [
        ("RF_2G4_LANE", (31.50,  5.50, 35.90,  9.20)),
        ("XTAL_40M",    (33.20,  8.80, 36.10, 14.50)),
        ("RF_GNSS_F",   (18.60, 30.80, 21.00, 33.00)),
        ("TCXO_26M",    (15.20, 33.40, 19.20, 36.60)),
        ("RTC_32K",     (16.60, 38.60, 23.00, 40.90)),
    ]
    corridor_guards_b = [
        ("RF_B_LANE",   (24.90,  8.50, 29.80, 33.20)),
        ("SW_3V3_BAR",  (15.50, 39.80, 19.50, 41.60)),
        ("SW_3V8_BAR",  (22.80, 39.80, 26.80, 41.60)),
        ("USB_J1_LANE", (28.00, 43.40, 31.00, 47.40)),
    ]
    guarded_boxes = {
        "F": list(placed_boxes["F"]) + corridor_guards_f,
        "B": list(placed_boxes["B"]) + corridor_guards_b,
    }
    moated_boxes = {"F": list(guarded_boxes["F"]), "B": list(guarded_boxes["B"])}
    for mref in (
        "U1", "U3", "U5", "U6", "U7", "U8", "U9", "U10", "U12", "U13", "U15",
        "U17", "U18", "U21", "U23", "U24", "U25", "U26", "U27", "U28", "U29",
        "U30", "U31", "U32", "U33", "U_EMMC1", "U_PSRAM1", "J1", "J4", "J6", "J8", "J_BT1",
    ):
        pm = 1.35 if mref == "J4" else (0.75 if mref in ("U1", "U29", "U25", "U15", "U26") else 0.45)
        mside = "B" if fps[mref].IsFlipped() else "F"
        moated_boxes[mside].append((f"{mref}_MOAT", get_fp_box(fps[mref], pad_margin=pm)))
    # Keep J4's 17-pin N & S dogbone-via fanout strips [15.40..22.20, 11.20..16.10] 100% clear of auto-placed passives!
    guarded_boxes["F"].append(("J4_FANOUT", (15.40, 11.20, 22.20, 16.10)))

    explicit_seeds = {
        # U1 ESP32-S3FN8 VDD3P3 / VDDA / VDD_RTC / CHIP_PU / BOOT / strapping
        "C32": (30.60,  7.60, "F"), "C33": (29.20,  7.60, "F"), "C34": (25.20, 10.60, "F"),
        "C35": (25.20, 12.20, "F"), "C36": (28.60, 17.00, "F"), "C37": (30.20, 17.00, "F"),
        "C94": (25.00,  7.40, "F"), "C96": (31.30,  7.60, "F"),
        "C38": (30.60,  6.40, "F"), "R19": (29.20,  6.40, "F"), "R20": (27.80,  6.40, "F"),
        "R56": (34.90, 16.50, "F"),
        # U29 AT6558R GNSS local decaps & bias
        "C82": (17.50, 37.30, "F"), "C83": (24.90, 35.40, "F"), "C84": (24.90, 36.80, "F"),
        "C85": (24.90, 38.10, "F"), "C86": (17.50, 33.40, "F"), "C87": (21.20, 31.95, "F"),
        "C88": (22.80, 31.95, "F"), "C89": (17.50, 38.40, "F"),
        "R64": (24.20, 43.20, "F"), "R67": (23.60, 39.20, "F"),
        # J4 DISP1 + U24 +3V3_DISP local decaps & straps
        "C20": (17.40, 16.70, "F"), "C21": (20.00, 16.70, "F"), "C22": (15.60, 16.40, "F"),
        "C23": (14.20, 16.40, "F"), "C24": (22.80, 16.40, "F"), "C95": (21.40, 16.40, "F"),
        "R15": (18.80, 18.00, "F"),
        # U18 (+3V3_CAM), U21 (+2V8_CAM), FB1/C61 (CAM_AVDD_FLT), C60 (J6 +2V8_CAM)
        "C25": (28.30,  2.10, "F"), "C26": (28.30,  4.80, "F"), "R60": (29.55,  3.45, "F"),
        "C27": (22.20,  5.55, "F"), "C29": (20.40,  5.55, "F"),
        "FB1": (12.80, 12.20, "F"), "C61": (11.20, 12.20, "F"), "C60": ( 9.60, 12.20, "F"),
        # MK1, Q1, U32, U12, U9 audio/haptic local decaps
        "C56": (25.40,  5.55, "F"), "C57": (14.55,  2.55, "F"), "R51": (26.90,  5.55, "F"),
        "R52": (14.55,  4.55, "F"), "C71": (13.60,  6.20, "F"),
        "R77": (11.80,  7.40, "F"), "R78": (11.80,  8.60, "F"), "R79": (11.80,  9.80, "F"),
        "C58": (17.40,  5.70, "F"), "C59": (19.00,  5.70, "F"),
        "C31": (18.80,  6.10, "F"), "R33": (16.40,  9.20, "F"),
        "R49": (16.40, 10.40, "F"), "R50": (20.80, 10.80, "F"),
        # U_EMMC1 local +3V3 decaps & pullups
        "C44": (18.45, 22.80, "F"), "C45": (18.45, 24.40, "F"),
        "R26": (11.80, 17.00, "F"), "R27": (10.20, 17.00, "F"),
        "R30": (10.20, 31.70, "F"), "R31": (11.80, 31.70, "F"), "R32": ( 4.65, 29.80, "F"),
        # U17, U23, U3 modem local decaps & bias
        "C49": (21.20,  8.60, "F"), "C50": (21.20, 10.00, "F"), "R84": (23.10,  7.20, "F"),
        "C48": ( 4.30, 31.40, "F"), "C55": ( 4.30, 35.40, "F"), "R83": ( 6.50, 33.40, "F"),
        "C19": (13.60, 36.20, "B"), "C46": (11.80, 36.20, "B"), "C47": (23.60, 16.40, "B"),
        # U25, U15, U26, U10 local decaps
        "C63": (13.20, 34.40, "F"), "C64": ( 5.20, 37.00, "F"),
        "C65": ( 9.60, 42.40, "F"), "C66": ( 5.20, 48.20, "F"),
        # U5 BQ24074 + U6 MAX17048 + U13 TPS22965 bias resistors
        "C2":  (14.80, 43.95, "F"), "R3":  (16.40, 48.55, "F"), "R4":  (14.60, 48.55, "F"),
        "R5":  (18.20, 48.55, "F"), "R6":  (13.45, 47.40, "F"), "R7":  (13.45, 44.20, "F"),
        "R82": (13.45, 48.80, "F"), "R8":  (14.20, 50.80, "F"), "R9":  (16.40, 52.50, "F"),
        "R14": (30.80, 42.70, "F"),
    }

    big_rails = pwr_nets | {"GND"}
    unplaced = [r for r in sorted(fps.keys()) if r not in placed_pos]

    def pin_seed(ref):
        if ref in explicit_seeds:
            return explicit_seeds[ref]
        sig_pts = []
        pwr_pts = []
        for p in fps[ref].Pads():
            nn = pin_net.get((ref, p.GetNumber()), "")
            if not nn or nn == "GND" or nn.startswith("unconnected-"):
                continue
            for oref, opin in nets.get(nn, []):
                if oref != ref and oref in placed_pos:
                    side_o = placed_pos[oref][2]
                    for op in fps[oref].Pads():
                        if op.GetNumber() == opin:
                            pos = op.GetPosition()
                            entry = (pcbnew.ToMM(pos.x), pcbnew.ToMM(pos.y), side_o)
                            if nn in big_rails:
                                pwr_pts.append(entry)
                            else:
                                sig_pts.append(entry)
                            break
        pts = sig_pts or pwr_pts
        if not pts:
            return (15.0, 35.0, "F")
        f_cnt = sum(1 for _, _, s in pts if s == "F")
        side = "F" if f_cnt >= len(pts) - f_cnt else "B"
        sx = sum(p[0] for p in pts) / len(pts)
        sy = sum(p[1] for p in pts) / len(pts)
        return (sx, sy, side)

    unplaced.sort(key=lambda r: (0 if r in explicit_seeds else 1, 0 if r.startswith("C") else 1, r))
    for ref in unplaced:
        fp = fps[ref]
        sx, sy, pref_side = pin_seed(ref)
        alt_side = "B" if pref_side == "F" else "F"
        angs = [0.0, 90.0, 180.0, 270.0]
        res = None
        for max_r, bmap, sides, stp in (
            (3.0, moated_boxes, (pref_side,), 0.25),
            (3.0, guarded_boxes, (pref_side,), 0.25),
            (6.0, moated_boxes, (pref_side,), 0.35),
            (6.0, guarded_boxes, (pref_side,), 0.35),
            (12.0, guarded_boxes, (pref_side, alt_side), 0.50),
            (25.0, placed_boxes, (pref_side, alt_side), 0.60),
        ):
            for sd in sides:
                res = spiral_search(ref, fp, sx, sy, sd, angs, bmap, tht_holes, max_r=max_r, step=stp)
                if res is not None:
                    break
            if res is not None:
                break
        if res is None:
            raise RuntimeError(f"Failed to place passive {ref} seeded at ({sx:.2f}, {sy:.2f}, {pref_side})")
        x, y, s, a, box = res
        place_fp(fp, x, y, s, a)
        pbox = (box[0] - 0.08, box[1] - 0.08, box[2] + 0.08, box[3] + 0.08)
        placed_boxes[s].append((ref, box))
        guarded_boxes[s].append((ref, pbox))
        moated_boxes[s].append((ref, pbox))
        record_tht_holes(ref, fp, tht_holes)
        placed_pos[ref] = (x, y, s, a)

    # 9. Silkscreen markings: J_BT1 external '-' (Pin 1 GND W) & '+' (Pin 3 +VBAT E), 13 B.Cu TP labels, Rev A.1 badge
    add_silk_text(board, "-", 16.55, 52.45, pcbnew.B_SilkS, 0.90, 0.90, 0.15)
    add_silk_text(board, "+", 21.50, 52.45, pcbnew.B_SilkS, 0.90, 0.90, 0.15)
    add_silk_text(board, "CHARM REV A.1", 19.30, 5.20, pcbnew.B_SilkS, 0.85, 0.85, 0.13)
    add_silk_text(board, "8L JLC08101H-3313", 19.30, 9.90, pcbnew.B_SilkS, 0.80, 0.80, 0.12)
    add_silk_text(board, "CHARM A.1", 25.80, 21.00, pcbnew.F_SilkS, 0.85, 0.85, 0.13)

    tp_label_offsets = {
        "TP_GND1": (0.0, -1.12), "TP_3V3": (0.0, -1.12), "TP_3V8": (0.0, -1.12),
        "TP_EN1": (0.0, -1.05), "TP_BOOT1": (0.0, -1.05), "TP_VSYS1": (0.0, -1.05),
        "TP_U0TX1": (0.0, +1.08), "TP_U0RX1": (0.0, +1.08), "TP_VBUS1": (0.0, +1.08),
        "TP_VBAT1": (+1.45, -1.00),
        "TP_GND2": (0.0, -1.08), "TP_MODEM_TX1": (0.0, +1.08), "TP_MODEM_RX1": (0.0, +1.08),
    }
    for tref, (dx, dy) in sorted(tp_label_offsets.items()):
        tx, ty, _ts, _ta = placed_pos[tref]
        add_silk_text(board, TP_LABELS[tref], tx + dx, ty + dy, pcbnew.B_SilkS, 0.80, 0.72, 0.10)

    mask_pads = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    for fp in board.GetFootprints():
        for p in fp.Pads():
            ls = p.GetLayerSet()
            is_hole = p.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH)
            bb = p.GetBoundingBox()
            pbox = (pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))
            if is_hole or ls.Contains(pcbnew.F_Mask):
                mask_pads[pcbnew.F_SilkS].append(pbox)
            if is_hole or ls.Contains(pcbnew.B_Mask):
                mask_pads[pcbnew.B_SilkS].append(pbox)

    def silk_box_clean(sbox, layer, kept, pad_clr=0.175, edge_clr=0.22):
        if not rect_in_pcb(sbox[0], sbox[1], sbox[2], sbox[3], margin=edge_clr):
            return False
        for pb in mask_pads[layer]:
            if boxes_overlap(sbox, pb, gap=pad_clr):
                return False
        for _kref, kb in kept:
            if boxes_overlap(sbox, kb, gap=0.06):
                return False
        return True

    kept_silk = {pcbnew.F_SilkS: [], pcbnew.B_SilkS: []}
    removed_silk = 0
    for fp in board.GetFootprints():
        fref = fp.GetReference()
        for gi in fp.GraphicalItems():
            gl = gi.GetLayer()
            if gl not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                continue
            gb = gi.GetBoundingBox()
            sbox = (pcbnew.ToMM(gb.GetX()), pcbnew.ToMM(gb.GetY()), pcbnew.ToMM(gb.GetRight()), pcbnew.ToMM(gb.GetBottom()))
            kept_silk[gl].append((fref, sbox))

    for dwg in list(board.GetDrawings()):
        if not isinstance(dwg, pcbnew.PCB_TEXT):
            continue
        gl = dwg.GetLayer()
        if gl not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            continue
        gb = dwg.GetBoundingBox()
        sbox = (pcbnew.ToMM(gb.GetX()), pcbnew.ToMM(gb.GetY()), pcbnew.ToMM(gb.GetRight()), pcbnew.ToMM(gb.GetBottom()))
        if silk_box_clean(sbox, gl, kept_silk[gl], pad_clr=0.175, edge_clr=0.22):
            kept_silk[gl].append((dwg.GetText(), sbox))
        else:
            ox, oy = pcbnew.ToMM(dwg.GetPosition().x), pcbnew.ToMM(dwg.GetPosition().y)
            placed_txt = False
            for r in (0.15, 0.30, 0.45, 0.65, 0.90):
                for ddx, ddy in ((0, -r), (0, r), (-r, 0), (r, 0), (-r, -r), (r, -r), (-r, r), (r, r)):
                    dwg.SetPosition(pt(ox + ddx, oy + ddy))
                    gb2 = dwg.GetBoundingBox()
                    sb2 = (pcbnew.ToMM(gb2.GetX()), pcbnew.ToMM(gb2.GetY()), pcbnew.ToMM(gb2.GetRight()), pcbnew.ToMM(gb2.GetBottom()))
                    if silk_box_clean(sb2, gl, kept_silk[gl], pad_clr=0.175, edge_clr=0.22):
                        kept_silk[gl].append((dwg.GetText(), sb2))
                        placed_txt = True
                        break
                if placed_txt:
                    break
            if not placed_txt:
                board.Remove(dwg)

    # 10. Post-placement invariant assertions (shift-left fail-fast gate)
    assert len(list(board.GetFootprints())) == 269
    smt_cnt = sum(1 for c in comps if c["bom_type"].startswith("SMT") and not c["dnp"])
    dnp_cnt = sum(1 for c in comps if c["dnp"])
    assert smt_cnt == 239 and dnp_cnt == 10, f"Expected 239 SMT + 10 DNP, got {smt_cnt} + {dnp_cnt}"
    for aref in LOCKED_ANCHORS:
        ex, ey, es, ea = FIXED_PLACEMENTS[aref]
        ax, ay, asd, aa = placed_pos[aref]
        assert math.hypot(ax - ex, ay - ey) < 1e-3 and asd == es and abs((aa - ea) % 360.0) < 1e-2, (
            f"Locked anchor {aref} drifted: {(ax, ay, asd, aa)} != {(ex, ey, es, ea)}"
        )
    for tref in TP_REFS:
        tx, ty, tsd, _ = placed_pos[tref]
        assert tsd == "B", f"{tref} must be on B.Cu"
        assert not boxes_overlap((tx - 0.5, ty - 0.5, tx + 0.5, ty + 0.5), BT1_SHADOW_B)
        assert not boxes_overlap((tx - 0.5, ty - 0.5, tx + 0.5, ty + 0.5), SPK1_BAY_B)
        assert math.hypot(tx - M1_CRADLE_B[0], ty - M1_CRADLE_B[1]) >= M1_CRADLE_B[2] + 0.5
    j4_silk = [g for g in fps["J4"].GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]
    assert len(j4_silk) >= 1, "J4 Pin-1 F.SilkS marker must remain intact!"

    board.Save(PCB_PATH)

    # 11. Inject exact JLCPCB JLC08101H-3313 8-layer 1.0000 mm ENIG physical stackup into (setup ...)
    stackup_sexpr = """\t\t(stackup
\t\t\t(layer "F.SilkS" (type "Top Silk Screen"))
\t\t\t(layer "F.Paste" (type "Top Solder Paste"))
\t\t\t(layer "F.Mask" (type "Top Solder Mask") (color "Green") (thickness 0.01))
\t\t\t(layer "F.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "dielectric 1" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In1.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 2" (type "core") (thickness 0.13) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In2.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 3" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In3.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 4" (type "core") (thickness 0.1612) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In4.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 5" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "In5.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 6" (type "core") (thickness 0.13) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))
\t\t\t(layer "In6.Cu" (type "copper") (thickness 0.0152))
\t\t\t(layer "dielectric 7" (type "prepreg") (thickness 0.0994) (material "FR4 3313") (epsilon_r 4.05) (loss_tangent 0.02))
\t\t\t(layer "B.Cu" (type "copper") (thickness 0.035))
\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (color "Green") (thickness 0.01))
\t\t\t(layer "B.Paste" (type "Bottom Solder Paste"))
\t\t\t(layer "B.SilkS" (type "Bottom Silk Screen"))
\t\t\t(copper_finish "ENIG")
\t\t\t(dielectric_constraints yes)
\t\t)
"""
    with open(PCB_PATH, "r") as f:
        txt = f.read()
    if "\t\t(stackup\n" not in txt:
        txt = txt.replace("\t(setup\n", "\t(setup\n" + stackup_sexpr, 1)
        with open(PCB_PATH, "w") as f:
            f.write(txt)

    f_cnt = sum(1 for _, _, s, _ in placed_pos.values() if s == "F")
    b_cnt = sum(1 for _, _, s, _ in placed_pos.values() if s == "B")
    print(
        f"Saved {PCB_PATH}: 35.10x52.50x1.00mm 8L JLC08101H-3313, {len(placed_pos)} footprints "
        f"(F.Cu={f_cnt}, B.Cu={b_cnt}; 239 SMT + 10 DNP + 13 B.Cu TP + 5 FID + SPK1 + M1), "
        f"{len(nets)} active nets, {len(nudged)} minor nudges, {removed_silk} trimmed silk items."
    )


if __name__ == "__main__":
    main()
