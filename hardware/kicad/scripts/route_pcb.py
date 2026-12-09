#!/usr/bin/env python3
"""
6-Layer PCB Copper Zone, Thermal/Stitching Via, Fanout, & Rust A* Router for Charm v6.

Runs after gen_pcb.py places all 179 footprints:
  1. Configures JLCPCB 6-layer DRC rules (0.09mm min trace/space, 0.30/0.15mm POFV microvias
     on U16 0.40mm WLCSP, 0.40/0.20mm standard vias elsewhere, 0.25mm edge & hole clearance).
  2. Adds solid In1.Cu GND reference plane + F.Cu/B.Cu GND pours (respecting RF keepouts).
  3. Places GND thermal/stitching vias + per-pad GND drop vias into In1.Cu.
  4. Computes non-colliding radial/POFV escape fanouts for all 368 non-GND net connections.
  5. Invokes compiled Rust 6-layer PathFinder A* router (`charm_router`).
  6. Imports routed tracks & vias, fills zones, and saves `charm.kicad_pcb`.
"""

import math
import os
import subprocess
import sys
from pathlib import Path

import pcbnew

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import gen_pcb  # noqa: E402

PCB_PATH = SCRIPT_DIR.parent / "charm.kicad_pcb"
ROUTER_SRC = SCRIPT_DIR / "charm_router.rs"
ROUTER_BIN = Path("/tmp/swarm-773349/charm_router")
ROUTE_IN = Path("/tmp/swarm-773349/route_in.txt")
ROUTE_OUT = Path("/tmp/swarm-773349/route_out.txt")

MM = 1_000_000
SCALE = 15.0  # 0.0667 mm grid (640x800 for 37.6x47.3mm 1.78" Stacked W1)
GMIN_X = int(round(1.25 * SCALE))
GMAX_X = int(round(36.35 * SCALE))
GMIN_Y = int(round(1.25 * SCALE))
GMAX_Y = int(round(46.05 * SCALE))
GMIN = GMIN_X
GMAX = GMAX_Y

ROUTING_LAYERS = [
    pcbnew.F_Cu,
    pcbnew.In2_Cu,
    pcbnew.In3_Cu,
    pcbnew.In4_Cu,
    pcbnew.B_Cu,
]
LAYER_TO_IDX = {lid: i for i, lid in enumerate(ROUTING_LAYERS)}


def pt_mm(x, y):
    return pcbnew.VECTOR2I(int(round(x * MM)), int(round(y * MM)))


def dist_pt_box(px, py, x1, y1, x2, y2):
    dx = (x1 - px) if px < x1 else ((px - x2) if px > x2 else 0.0)
    dy = (y1 - py) if py < y1 else ((py - y2) if py > y2 else 0.0)
    return math.hypot(dx, dy)


def dist_pt_seg(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    l2 = vx * vx + vy * vy
    if l2 < 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / l2))
    return math.hypot(px - (ax + t * vx), py - (ay + t * vy))


def seg_clears_seg(ax, ay, bx, by, cx, cy, dx, dy, req):
    if min(ax, bx) > max(cx, dx) + req or max(ax, bx) < min(cx, dx) - req:
        return True
    if min(ay, by) > max(cy, dy) + req or max(ay, by) < min(cy, dy) - req:
        return True
    def ccw(p1x, p1y, p2x, p2y, p3x, p3y):
        return (p3y - p1y) * (p2x - p1x) > (p2y - p1y) * (p3x - p1x)
    if ccw(ax, ay, cx, cy, dx, dy) != ccw(bx, by, cx, cy, dx, dy) and ccw(ax, ay, bx, by, cx, cy) != ccw(ax, ay, bx, by, dx, dy):
        return False
    for px, py in ((ax, ay), (bx, by), ((ax + bx) * 0.5, (ay + by) * 0.5)):
        if dist_pt_seg(px, py, cx, cy, dx, dy) < req:
            return False
    for px, py in ((cx, cy), (dx, dy), ((cx + dx) * 0.5, (cy + dy) * 0.5)):
        if dist_pt_seg(px, py, ax, ay, bx, by) < req:
            return False
    return True


def seg_clears_box(ax, ay, bx, by, x1, y1, x2, y2, req):
    if min(ax, bx) > x2 + req or max(ax, bx) < x1 - req or min(ay, by) > y2 + req or max(ay, by) < y1 - req:
        return True
    # Sample along segment (length <= 1.2mm -> 8 samples is <0.15mm step)
    n = max(4, int(math.ceil(math.hypot(bx - ax, by - ay) / 0.08)) + 1)
    for k in range(n):
        t = k / (n - 1)
        px = ax + t * (bx - ax)
        py = ay + t * (by - ay)
        if dist_pt_box(px, py, x1, y1, x2, y2) < req:
            return False
    return True


def add_track(board, layer_id, net, x1, y1, x2, y2, width_mm):
    if math.hypot(x2 - x1, y2 - y1) < 0.005:
        return
    tr = pcbnew.PCB_TRACK(board)
    tr.SetLayer(layer_id)
    tr.SetNet(net)
    tr.SetWidth(int(round(width_mm * MM)))
    tr.SetStart(pt_mm(x1, y1))
    tr.SetEnd(pt_mm(x2, y2))
    board.Add(tr)


def add_via(board, net, x, y, dia_mm=0.40, drill_mm=0.20, top_l=pcbnew.F_Cu, bot_l=pcbnew.B_Cu):
    v = pcbnew.PCB_VIA(board)
    if top_l == pcbnew.F_Cu and bot_l == pcbnew.B_Cu:
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
    else:
        v.SetViaType(pcbnew.VIATYPE_BLIND)
    v.SetLayerPair(top_l, bot_l)
    v.SetPosition(pt_mm(x, y))
    v.SetWidth(int(round(dia_mm * MM)))
    v.SetDrill(int(round(drill_mm * MM)))
    v.SetNet(net)
    v.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
    v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
    board.Add(v)


def in_rf_keepout(x, y, margin=0.0):
    for rx1, ry1, rx2, ry2 in gen_pcb.ANT1_RECTS + gen_pcb.ANT2_RECTS:
        if (rx1 - margin) <= x <= (rx2 + margin) and (ry1 - margin) <= y <= (ry2 + margin):
            return True
    return False


def add_copper_zones(board, net_objs):
    # Remove any old copper zones first (keep rule areas / RF keepouts)
    for z in list(board.Zones()):
        if not z.GetIsRuleArea():
            board.Remove(z)

    # Full 35.1x44.8mm polygon inside Edge.Cuts (0.28mm edge clearance)
    # Using exact outer boundary inset by 0.28mm; ZONE_FILLER automatically trims around cutouts & keepouts
    poly_pts = [
        (1.55, 1.55), (36.05, 1.55), (36.05, 45.75), (1.55, 45.75),
    ]

    def make_zone(layer_id, net_name, priority, clearance_mm, min_thick_mm, thermal=True):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer_id)
        z.SetNet(net_objs[net_name])
        z.SetAssignedPriority(priority)
        z.SetLocalClearance(int(round(clearance_mm * MM)))
        z.SetMinThickness(int(round(min_thick_mm * MM)))
        z.SetThermalReliefGap(int(round(0.18 * MM)))
        z.SetThermalReliefSpokeWidth(int(round(0.20 * MM)))
        if not thermal:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        else:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        ol = z.Outline()
        ol.NewOutline()
        for px, py in poly_pts:
            ol.Append(int(round(px * MM)), int(round(py * MM)))
        board.Add(z)

    # Solid unbroken In1.Cu and In4.Cu GND reference planes (omit F.Cu/B.Cu floods to prevent fragmented outer-layer islands)
    make_zone(pcbnew.In1_Cu, "GND", priority=2, clearance_mm=0.09, min_thick_mm=0.08, thermal=False)
    make_zone(pcbnew.In4_Cu, "GND", priority=2, clearance_mm=0.09, min_thick_mm=0.08, thermal=False)


def clear_existing_tracks(board):
    for t in list(board.GetTracks()):
        board.Remove(t)


def pad_layer_mask(pad):
    if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH or pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
        return 0x1F
    ls = pad.GetLayerSet()
    m = 0
    if ls.Contains(pcbnew.F_Cu):
        m |= 1 << 0
    if ls.Contains(pcbnew.B_Cu):
        m |= 1 << 4
    return m


def pad_bbox_mm(pad):
    bb = pad.GetBoundingBox()
    return (
        pcbnew.ToMM(bb.GetLeft()),
        pcbnew.ToMM(bb.GetTop()),
        pcbnew.ToMM(bb.GetRight()),
        pcbnew.ToMM(bb.GetBottom()),
    )


def main():
    Path("/tmp/swarm-773349").mkdir(parents=True, exist_ok=True)
    if not ROUTER_BIN.exists() or ROUTER_SRC.stat().st_mtime > ROUTER_BIN.stat().st_mtime:
        subprocess.run(["rustc", "-O", str(ROUTER_SRC), "-o", str(ROUTER_BIN)], check=True)

    board = pcbnew.LoadBoard(str(PCB_PATH))
    clear_existing_tracks(board)

    # Update DRC design settings for JLCPCB 6-layer capability (0.09mm min trace/space, 0.30/0.15mm POFV, tented vias)
    ds = board.GetDesignSettings()
    ds.m_MinClearance = int(round(0.09 * MM))
    ds.m_TrackMinWidth = int(round(0.09 * MM))
    ds.m_ViasMinSize = int(round(0.30 * MM))
    ds.m_ViasMinDrill = int(round(0.15 * MM))
    ds.m_MinThroughDrill = int(round(0.15 * MM))
    ds.m_ViasMinAnnularWidth = int(round(0.075 * MM))
    ds.m_MicroViasMinSize = int(round(0.30 * MM))
    ds.m_MicroViasMinDrill = int(round(0.15 * MM))
    ds.m_HoleToHoleMin = int(round(0.25 * MM))
    ds.m_HoleClearance = int(round(0.17 * MM))
    ds.m_CopperEdgeClearance = int(round(0.25 * MM))
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    try:
        nc_pwr = ds.m_NetSettings.GetNetclass("POWER")
        if nc_pwr:
            nc_pwr.SetClearance(int(round(0.105 * MM)))
            nc_pwr.SetTrackWidth(int(round(0.16 * MM)))
    except Exception:
        pass

    # Extract footprint rule areas (e.g. J3 top_keepout + B.Mask aperture) so router never enters them
    fp_keepouts = []  # (x1, y1, x2, y2, mask_bits)
    for fp in board.Footprints():
        for g in fp.GraphicalItems():
            if isinstance(g, pcbnew.ZONE) and g.GetIsRuleArea():
                bb = g.GetBoundingBox()
                ls = g.GetLayerSet()
                mask = 0
                for li, lid in enumerate(ROUTING_LAYERS):
                    if ls.Contains(lid):
                        mask |= (1 << li)
                if g.GetDoNotAllowVias() or g.GetDoNotAllowTracks() or g.GetDoNotAllowCopperPour():
                    mask |= (1 << 5)
                fp_keepouts.append((
                    pcbnew.ToMM(bb.GetLeft()) - 0.45,
                    pcbnew.ToMM(bb.GetTop()) - 0.45,
                    pcbnew.ToMM(bb.GetRight()) + 0.45,
                    pcbnew.ToMM(bb.GetBottom()) + 0.45,
                    mask,
                ))
            elif fp.GetReference() == "J3" and isinstance(g, pcbnew.PCB_SHAPE) and g.GetLayer() in (pcbnew.F_Mask, pcbnew.B_Mask):
                bb = g.GetBoundingBox()
                m_bit = (1 << 0) if g.GetLayer() == pcbnew.F_Mask else (1 << 4)
                fp_keepouts.append((
                    pcbnew.ToMM(bb.GetLeft()) - 0.35,
                    pcbnew.ToMM(bb.GetTop()) - 0.35,
                    pcbnew.ToMM(bb.GetRight()) + 0.35,
                    pcbnew.ToMM(bb.GetBottom()) + 0.35,
                    m_bit | (1 << 5),
                ))

    net_objs = {str(n.GetNetname()): n for n in board.GetNetsByName().values() if str(n.GetNetname())}
    add_copper_zones(board, net_objs)

    # Gather ALL copper pads across all footprints (skip F.Mask/F.Paste-only pads with lmask == 0)
    all_pads = []
    pads_by_ref = {}
    for fp in board.Footprints():
        ref = fp.GetReference()
        fpos = fp.GetPosition()
        fcx, fcy = pcbnew.ToMM(fpos.x), pcbnew.ToMM(fpos.y)
        for p in fp.Pads():
            lmask = pad_layer_mask(p)
            if lmask == 0:
                continue
            nn = str(p.GetNetname())
            px, py = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            rot_deg = p.GetOrientation().AsDegrees() % 90.0
            if 10.0 < rot_deg < 80.0 and str(p.GetNumber()) == "5":
                sx = pcbnew.ToMM(p.GetSize().x) * 0.5
                boxes = [
                    (px - sx * 0.72, py - sx * 0.72, px + sx * 0.72, py + sx * 0.72),
                    (px - sx * 1.18, py - sx * 0.42, px + sx * 1.18, py + sx * 0.42),
                    (px - sx * 0.42, py - sx * 1.18, px + sx * 0.42, py + sx * 1.18),
                ]
            else:
                boxes = [pad_bbox_mm(p)]
            for bi_box, (x1, y1, x2, y2) in enumerate(boxes):
                rec = {
                    "ref": ref,
                    "num": str(p.GetNumber()),
                    "net": nn,
                    "px": px,
                    "py": py,
                    "x1": x1,
                    "y1": y1,
                    "x2": x2,
                    "y2": y2,
                    "lmask": lmask,
                    "fcx": fcx,
                    "fcy": fcy,
                    "is_tht": (lmask == 0x1F),
                }
                all_pads.append(rec)
                if bi_box == 0:
                    pads_by_ref.setdefault(ref, []).append(rec)

    # Build spatial bucket for fast pad collision checks in Python too
    buckets = [[[] for _ in range(55)] for _ in range(55)]
    for i, r in enumerate(all_pads):
        for by in range(max(0, int(math.floor(r["y1"] - 0.8))), min(54, int(math.floor(r["y2"] + 0.8))) + 1):
            for bx in range(max(0, int(math.floor(r["x1"] - 0.8))), min(54, int(math.floor(r["x2"] + 0.8))) + 1):
                buckets[by][bx].append(i)

    def nearby_pads(x, y):
        bx = max(0, min(54, int(math.floor(x))))
        by = max(0, min(54, int(math.floor(y))))
        return buckets[by][bx]

    rf_nets = {"RF_LTE_MODEM", "RF_LTE_PI1", "RF_LTE_OUT", "RF_LTE_J3", "RF_LTE_ANT", "RF_2G4_MCU", "RF_2G4_ANT",
               "RF_SW_COM", "RF_GNSS_SW_OUT", "RF_GNSS_ANT", "RF_GNSS_SAW", "RF_GNSS_LNA_M", "RF_GNSS_LNA_IN",
               "RF_GNSS_LNA_OUT", "RF_GNSS_AT_M", "RF_GNSS_RX_IN"}
    high_curr_pwr = {"+VBUS", "+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8"}
    pwr_nets = high_curr_pwr | {
        "+3V3", "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V0_CAM", "CAM_AVDD_FLT",
        "+1V5_CAM", "+3V3_FP", "+3V3_AUDIO", "+3V3_GNSS", "EMMC_VDDI", "U1_VDD_SPI",
        "GNSS_VCORE", "GNSS_VDD12BB", "GNSS_VDD12BK", "GNSS_VDD_ANA", "GNSS_VDD_RF",
        "GNSS_VDD_PLL", "GNSS_VX_OUT", "GNSS_DX_OUT",
    }
    diff_nets = {"USB_D_P", "USB_D_N"}

    def net_clr(nn, base_clr):
        if nn in rf_nets:
            return max(base_clr, 0.165)
        if nn in pwr_nets:
            return max(base_clr, 0.115)
        if nn in diff_nets:
            return max(base_clr, 0.105)
        return base_clr

    def via_clear(x, y, net, dia=0.40, clr=0.10, placed_vias=()):
        r = dia * 0.5
        if not gen_pcb.point_in_pcb(x, y, margin=0.27 + r):
            return False
        if in_rf_keepout(x, y, margin=0.10 + r):
            return False
        for pi in nearby_pads(x, y):
            p = all_pads[pi]
            if p["net"] == net and net:
                continue
            preq = r + net_clr(p["net"], net_clr(net, clr))
            if p["is_tht"] and not p["net"]:
                preq = max(preq, 0.42)
            if dist_pt_box(x, y, p["x1"], p["y1"], p["x2"], p["y2"]) < preq:
                return False
        for vx, vy, vnet, vdia in placed_vias:
            vreq = max(dia * 0.5 + vdia * 0.5 + net_clr(vnet, net_clr(net, clr)), 0.20 + 0.25)
            if math.hypot(x - vx, y - vy) < vreq:
                return False
        return True

    def stub_clear(ax, ay, bx, by, net, lbit, hw=0.05, clr=0.10):
        seen_pi = set()
        for by_i in range(max(0, int(math.floor(min(ay, by) - 0.8))), min(54, int(math.floor(max(ay, by) + 0.8))) + 1):
            for bx_i in range(max(0, int(math.floor(min(ax, bx) - 0.8))), min(54, int(math.floor(max(ax, bx) + 0.8))) + 1):
                for pi in buckets[by_i][bx_i]:
                    if pi in seen_pi:
                        continue
                    seen_pi.add(pi)
                    p = all_pads[pi]
                    if p["net"] == net:
                        continue
                    if (p["lmask"] & lbit) == 0:
                        continue
                    req = hw + net_clr(p["net"], net_clr(net, clr))
                    preq = max(req, hw + 0.195) if (p["is_tht"] and not p["net"]) else req
                    if not seg_clears_box(ax, ay, bx, by, p["x1"], p["y1"], p["x2"], p["y2"], preq):
                        return False
        return True

    placed_vias = []  # (x, y, net, dia)
    placed_segs = []  # (layer_id, net, ax, ay, bx, by, w)

    # ------------------------------------------------------------------
    # Step 1A: Place ONLY large-thermal-pad & POFV GND vias before routing
    # (Individual 0402/QFN GND drop vias are placed AFTER signals so they never block escapes!)
    # ------------------------------------------------------------------
    gnd_net = net_objs["GND"]
    gnd_vias_added = 0

    for ref, num, offsets in [
        ("U1", "57", [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (0.0, 0.0)]),
        ("U15", "25", [(-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)]),
        ("U26", "25", [(-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)]),
        ("U25", "25", [(-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)]),
        ("U7", "11", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U8", "11", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U5", "17", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U9", "17", [(-0.5, 0.0), (0.5, 0.0)]),
    ]:
        for r in pads_by_ref.get(ref, []):
            if r["num"] == num:
                for dx, dy in offsets:
                    vx = round((r["px"] + dx) * SCALE) / SCALE
                    vy = round((r["py"] + dy) * SCALE) / SCALE
                    if via_clear(vx, vy, "GND", dia=0.40, clr=0.11, placed_vias=placed_vias):
                        add_via(board, gnd_net, vx, vy, 0.40, 0.20)
                        placed_vias.append((vx, vy, "GND", 0.40))
                        gnd_vias_added += 1

    print(f"Placed {gnd_vias_added} pre-route thermal GND vias into In1.Cu.")

    # ------------------------------------------------------------------
    # Step 2: Assign net IDs & export board grid + non-GND escape ports
    # ------------------------------------------------------------------
    non_gnd_names = sorted({r["net"] for r in all_pads if r["net"] and r["net"] != "GND"})
    net_to_id = {name: i + 1 for i, name in enumerate(non_gnd_names)}

    # Build escape ports for every non-GND pad
    ports = []
    stubs_to_draw = []  # (layer_id, net_name, x1, y1, x2, y2, width)
    pofv_vias = []      # (net_name, x, y, dia, drill, top_l, bot_l)

    # U16 POFV via-in-pad (F.Cu <-> B.Cu, 0.30/0.15mm):
    # - 22 enclosed balls (ZERO F.Cu stubs over NC pads!), spread across all 4 layers (L1/L2/L3/L4) with >=0.80mm same-layer spacing!
    u16_inner = {"B2", "B3", "B4", "B5", "B6", "C2", "C8", "C9", "C10", "C11",
                 "D2", "D3", "D4", "D5", "D6", "D10", "D11", "D12", "D13"}
    u16_diag_fanout = {}
    # U_EMMC sits over U3 on B.Cu so it uses ZERO POFV vias; inner balls escape cleanly through omitted NC channels!
    emmc_diag_fanout = {
        "C2":  [(-0.25,  0.25), (-1.05,  1.05)],   # EMMC_VDDI exits SW
        "K5":  [(-0.25,  0.25), (-2.75,  2.75)],   # EMMC_RSTN exits SW past Y=18.10
        "M6":  [(-0.30,  0.00), (-0.30, -0.50), (1.75, -0.50)],  # EMMC_CLK exits E via M7/N7/P7 NC
        "M5":  [(-0.65,  0.00), (-0.65, -1.50), (1.75, -1.50)],  # EMMC_CMD exits E via M8/N8/P8 NC
        "C6":  [(-0.25, -0.25), (-1.75, -1.75)],   # +3V3 exits NW past X=26.55
        "E6":  [(-0.25, -0.25), (-2.25, -2.25)],   # +3V3 exits NW past X=26.55
        "F5":  [(-0.50, -0.50), (-0.75, -0.75), (-2.75, -2.75)],
        "J10": [( 0.25, -0.25), ( 2.25, -2.25)],   # +3V3 exits NE past Y=11.60
        "K9":  [( 0.25, -0.25), ( 2.25, -2.25)],   # +3V3 exits NE past X=33.05
        "M4":  [( 0.50,  0.00), ( 1.00, -0.50), ( 1.75, -0.50)],
        "N4":  [( 0.50, -0.50), ( 1.25, -0.50)],
        "P5":  [( 0.75,  0.00)],
        "P3":  [( 0.75,  0.00)],
    }

    def rot_emmc_steps(dx, dy, steps):
        for _ in range(steps % 4):
            dx, dy = dy, -dx
        return dx, dy

    emmc_fp = board.FindFootprintByReference("U_EMMC1")
    emmc_steps = int(round(((emmc_fp.GetOrientationDegrees() if emmc_fp else 90.0) - 90.0) / 90.0)) % 4

    pending_fanout_vias = []  # deferred until ALL stubs_to_draw are locked so stubs never cross earlier fanout vias

    # Bridge adjacent 0.40mm-pitch +3V3 pads on U1 (U1.2<->U1.3 and U1.55<->U1.56) on F.Cu so each pair shares 1 clean port
    merged_ports_skip = set()
    for bref, p_skip, p_keep in (("U1", "3", "2"), ("U1", "56", "55")):
        r_skip = next((r for r in all_pads if r["ref"] == bref and r["num"] == p_skip and r["net"] == "+3V3"), None)
        r_keep = next((r for r in all_pads if r["ref"] == bref and r["num"] == p_keep and r["net"] == "+3V3"), None)
        if r_skip and r_keep:
            stubs_to_draw.append((pcbnew.F_Cu, "+3V3", r_skip["px"], r_skip["py"], r_keep["px"], r_keep["py"], 0.20))
            merged_ports_skip.add((bref, p_skip))

    for r in all_pads:
        nn = r["net"]
        if not nn or nn == "GND":
            continue
        if (r["ref"], r["num"]) in merged_ports_skip:
            continue
        nid = net_to_id[nn]
        px, py = r["px"], r["py"]
        pad_layer = 0 if (r["lmask"] & 1) else 4
        pad_lid = ROUTING_LAYERS[pad_layer]

        # Standard JLCPCB 6L through-hole POFV via-in-pad (F.Cu <-> B.Cu, 0.30/0.15mm) for U16 only (B.Cu behind U16 is clear!)
        if r["ref"] == "U16" and r["num"] in u16_inner:
            vdia, vdrl = 0.30, 0.15
            col_num = int("".join(c for c in r["num"] if c.isdigit()) or "0")
            u16_layer_map = {
                "A3": 4, "B2": 1, "B3": 3, "B4": 2, "B5": 1, "B6": 3,
                "C2": 2, "C8": 1, "C9": 3, "C10": 2, "C11": 1,
                "D2": 4, "D3": 2, "D4": 4, "D5": 2, "D6": 4,
                "C12": 4, "D7": 1, "D10": 4, "D11": 3, "D12": 2, "D13": 4, "E12": 1, "E13": 3,
            }
            esc_layer = u16_layer_map.get(r["num"], 1 if ((ord(r["num"][0]) + col_num) & 1) else 3)
            vx, vy = px, py
            pofv_vias.append((nn, vx, vy, vdia, vdrl, pcbnew.F_Cu, pcbnew.B_Cu))
            gx = max(GMIN, min(GMAX - 1, int(math.floor(vx * SCALE + 0.500001))))
            gy = max(GMIN, min(GMAX - 1, int(math.floor(vy * SCALE + 0.500001))))
            ex, ey = gx / SCALE, gy / SCALE
            stubs_to_draw.append((ROUTING_LAYERS[esc_layer], nn, vx, vy, ex, ey, 0.092))
            ports.append((nid, gx, gy, esc_layer, vx, vy, pad_layer, 1, vdia, vdrl))
            continue

        if (r["ref"] == "U16" and r["num"] in u16_diag_fanout) or (r["ref"] == "U_EMMC1" and r["num"] in emmc_diag_fanout):
            pts = (u16_diag_fanout if r["ref"] == "U16" else emmc_diag_fanout)[r["num"]]
            cur_x, cur_y = px, py
            for dx_u, dy_u in pts:
                if r["ref"] == "U_EMMC1" and emmc_steps:
                    dx_u, dy_u = rot_emmc_steps(dx_u, dy_u, emmc_steps)
                nx_u, ny_u = px + dx_u, py + dy_u
                stubs_to_draw.append((pcbnew.F_Cu, nn, cur_x, cur_y, nx_u, ny_u, 0.092))
                cur_x, cur_y = nx_u, ny_u
            gx = max(GMIN, min(GMAX - 1, int(round(cur_x * SCALE))))
            gy = max(GMIN, min(GMAX - 1, int(round(cur_y * SCALE))))
            ex_g, ey_g = gx / SCALE, gy / SCALE
            if math.hypot(ex_g - cur_x, ey_g - cur_y) >= 0.005:
                stubs_to_draw.append((pcbnew.F_Cu, nn, cur_x, cur_y, ex_g, ey_g, 0.092))
            ports.append((nid, gx, gy, 0, ex_g, ey_g, 0, 0, 0.30, 0.15))
            continue

        # Standard outer/SMD pad: try snapped cell first, then radial outward escape!
        gx0 = max(GMIN, min(GMAX - 1, int(round(px * SCALE))))
        gy0 = max(GMIN, min(GMAX - 1, int(round(py * SCALE))))
        ex0, ey0 = gx0 / SCALE, gy0 / SCALE

        # Determine outward direction from pad shape first (long-axis of QFN/FPC pad!), else footprint center
        pw = r["x2"] - r["x1"]
        ph = r["y2"] - r["y1"]
        dx_f = px - r["fcx"]
        dy_f = py - r["fcy"]
        if r["ref"] == "J1":
            # Mid-mount USB-C on bottom edge: ALWAYS fan north (-Y) into PCB FR4, never south into J1_NOTCH!
            ux, uy = 0.0, -1.0
        elif r["ref"] == "MK1":
            # ICS-43434 on B.Cu at rot=90 (pins 1..3 north at Y=19.35 away from NPTH at Y=22.25; pins 4/6 east/west)
            if r["num"] in {"1", "2", "3"}:
                ux, uy = 0.0, -1.0
            elif r["num"] == "4":
                ux, uy = -1.0, 0.0
            else:
                ux, uy = 1.0, 0.0
        elif r["ref"] == "U11" and r["num"] == "D2":
            # Inner WLCSP ball D2 (33.225, 37.500): escape straight west between C1 (37.20) & E1 (37.80)
            ux, uy = -1.0, 0.0
        elif r["ref"] in {"U11", "U18", "U24", "U28"}:
            # WLCSP-10 & WLCSP-4 corner/staggered pads: 45-deg radial outward avoids center & neighbor pins
            ux = 0.7071 if dx_f >= 0 else -0.7071
            uy = 0.7071 if dy_f >= 0 else -0.7071
        elif pw > ph * 1.4:
            ux, uy = (1.0 if dx_f >= 0 else -1.0), 0.0
        elif ph > pw * 1.4:
            ux, uy = 0.0, (1.0 if dy_f >= 0 else -1.0)
        elif abs(dx_f) >= abs(dy_f):
            ux, uy = (1.0 if dx_f >= 0 else -1.0), 0.0
        else:
            ux, uy = 0.0, (1.0 if dy_f >= 0 else -1.0)

        is_tight_rf = r["ref"] == "U31" or (r["ref"] == "U29" and nn == "RF_GNSS_RX_IN")
        w_stub = 0.11 if is_tight_rf else (0.18 if nn in rf_nets else 0.092)
        w_net = 0.18 if nn in rf_nets else (0.16 if nn in high_curr_pwr else (0.12 if nn in pwr_nets else (0.13 if nn in diff_nets else 0.092)))
        clr_net = 0.092 if is_tight_rf else (0.155 if nn in rf_nets else (0.110 if nn in high_curr_pwr else (0.105 if nn in pwr_nets else 0.092)))
        req_net = w_stub * 0.5 + clr_net
        chosen = None

        # Staggered planar fanout (let Rust router place vias on-demand so we never form a via picket fence!)
        tight = r["ref"] in {"U1", "U3", "U10", "U11", "U12", "U13", "U15", "U23", "U25", "U26", "U27", "U28", "U29", "U30", "U31", "F1", "Y2", "Y3", "U5", "U7", "U8", "U9", "U21", "J1", "J4", "J6", "J8", "MK1", "ESD_USB1", "ESD_SIM1", "Q1", "Q3", "Q4", "Y1"}
        p_idx = sum(ord(c) for c in r["num"]) % 3
        p_num_i = int("".join(c for c in r["num"] if c.isdigit()) or "0")
        row3 = p_num_i % 3 if p_num_i > 0 else p_idx
        if r["ref"] == "U_EMMC1":
            # U_EMMC BGA balls snap to nearest 0.10mm corridor midpoint (+0.25mm) on F.Cu
            dists = [0.0, 0.25, -0.25, 0.45, -0.45]
        elif r["ref"] == "J1":
            dists = [0.65, 1.35, 2.05, 0.95, 0.45] if (p_idx & 1) else [1.35, 0.65, 2.05, 0.95, 0.45]
        elif r["ref"] == "J8":
            # J8 sits next to BT1_NOTCH (X=22.0): fan +X under body first so pins stay in board_ok==2 FR4!
            dists = ([-0.65, -1.35, -2.05, 0.45] if (p_idx & 1) else [-1.35, -0.65, -2.05, 0.45])
        elif r["ref"] == "J3":
            # U.FL center pin is outside top_keepout: fan outward away from J3 body (+X/+Y), never into keepout!
            dists = [0.60, 0.90, 0.45]
        elif r["ref"] == "U11" and r["num"] == "D2":
            dists = [0.67, 0.80, 0.55]
        elif r["ref"] in {"U11", "U18", "U24", "U28"}:
            dists = [0.60, 0.75, 0.90, 0.48]
        elif r["ref"] == "U6":
            dists = [0.65, 0.85, 0.45]
        elif r["ref"] == "MK1":
            dists = [0.45, 0.55, 0.85]
        elif r["ref"] == "J7":
            dists = [0.45, 0.65, 0.30]
        elif r["ref"] == "J4":
            # J4 GY071S034 (0.40mm pitch, 2 rows: odd at +1.20mm +Y, even at -1.20mm -Y) -> 3-row stagger clearing 0.425mm pad tips!
            ux, uy = 0.0, (1.0 if (int(r["num"]) % 2 == 1) else -1.0)
            row_j4 = (int(r["num"]) // 2) % 3
            if row_j4 == 0:
                dists = [0.70, 1.15, 1.60, 0.58]
            elif row_j4 == 1:
                dists = [1.15, 1.60, 0.70, 0.58]
            else:
                dists = [1.60, 0.70, 1.15, 0.58]
        elif r["ref"] == "J6":
            # J6 0.50mm pitch (px=2.55, PCB left=1.00 -> stay >=1.50mm): 3 tight staggered rows inside x=[1.53..1.87]!
            if row3 == 0:
                dists = [0.68, 0.86, 1.02, 0.55]
            elif row3 == 1:
                dists = [0.86, 1.02, 0.68, 0.55]
            else:
                dists = [1.02, 0.68, 0.86, 0.55]
        elif r["ref"] in {"U15", "U25", "U26"}:
            if nn in rf_nets:
                dists = [0.45, 0.60, 0.30]
            elif row3 == 0:
                dists = [0.75, 1.35, 1.05, 0.55]
            elif row3 == 1:
                dists = [1.35, 0.75, 1.05, 0.55]
            else:
                dists = [1.05, 1.55, 0.75, 0.55]
        elif r["ref"] == "U17":
            dists = [0.75, 1.15, 0.55, 0.45]
        elif r["ref"] == "U19":
            dists = [0.0, 0.45]
        elif r["ref"] == "U12":
            dists = [0.45, 0.75, 0.0]
        elif r["ref"] == "U_PSRAM1":
            dists = [0.65, 0.90, 0.45]
        elif r["ref"] == "U1":
            p_i4 = p_num_i % 4
            if nn == "RF_2G4_MCU":
                dists = [1.05, 0.85, 1.35, 0.45]
            elif uy < -0.5:
                r3_u1 = p_num_i % 3
                dists = [0.65, 1.05, 1.45] if r3_u1 == 0 else ([1.05, 1.45, 0.65] if r3_u1 == 1 else [1.45, 0.65, 1.05])
            elif uy > 0.5:
                if r["num"] in {"29", "31"}:
                    dists = [0.85, 1.25]
                elif r["num"] == "30":
                    dists = [1.45, 1.65, 1.25]
                else:
                    r3_u1 = p_num_i % 3
                    dists = [0.65, 1.05, 1.45] if r3_u1 == 0 else ([1.05, 1.45, 0.65] if r3_u1 == 1 else [1.45, 0.65, 1.05])
            elif ux > 0.5:
                dists = [0.45, 0.70, 0.95]
            elif p_i4 == 0:
                dists = [0.85, 1.35, 1.85, 0.45]
            elif p_i4 == 1:
                dists = [0.90, 1.35, 1.80, 0.45]
            elif p_i4 == 2:
                dists = [1.35, 1.80, 0.45, 0.90]
            else:
                dists = [1.80, 0.45, 0.90, 1.35]
        elif r["ref"] == "U3" and nn == "EG_STATUS":
            dists = [0.95, 1.25, 0.65]
        elif r["ref"] == "U3" and nn in rf_nets:
            dists = [0.85, 1.15, 0.55]
        elif r["ref"] == "U31":
            dists = [0.55, 0.70, 0.42]
        elif tight:
            if row3 == 0:
                dists = [0.55, 1.35, 2.05, 0.85, 0.45]
            elif row3 == 1:
                dists = [1.35, 2.05, 0.55, 0.85, 0.45]
            else:
                dists = [2.05, 1.35, 0.55, 0.85, 0.45]
        else:
            dists = [0.0, 0.45, 0.60, 0.75]

        def stub_clear_stubs(ax, ay, bx, by, nn_s, lid_s, hw_s, clr_s):
            req_s = hw_s + clr_s + 0.04
            for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
                if slid != lid_s or snn == nn_s:
                    continue
                if min(ax, bx) > max(sx1, sx2) + req_s + sw or max(ax, bx) < min(sx1, sx2) - req_s - sw:
                    continue
                if min(ay, by) > max(sy1, sy2) + req_s + sw or max(ay, by) < min(sy1, sy2) - req_s - sw:
                    continue
                if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, req_s + sw * 0.5):
                    return False
                if math.hypot(bx - sx2, by - sy2) < 0.28:
                    return False
            for vx, vy, vnn, vdia in placed_vias:
                if vnn == nn_s:
                    continue
                if dist_pt_seg(vx, vy, ax, ay, bx, by) < (vdia * 0.5 + hw_s + clr_s + 0.02):
                    return False
            for vnn, vx, vy, vdia, _drl, _tl, _bl in pofv_vias:
                if vnn == nn_s:
                    continue
                if dist_pt_seg(vx, vy, ax, ay, bx, by) < (vdia * 0.5 + hw_s + clr_s + 0.02):
                    return False
            return True

        for d in dists:
            tx = px + ux * d
            ty = py + uy * d
            gx = max(GMIN_X, min(GMAX_X - 1, int(round(tx * SCALE))))
            gy = max(GMIN_Y, min(GMAX_Y - 1, int(round(ty * SCALE))))
            ex, ey = gx / SCALE, gy / SCALE
            if not gen_pcb.point_in_pcb(ex, ey, margin=0.38):
                continue
            if in_rf_keepout(ex, ey, margin=0.12) and nn not in rf_nets:
                continue
            fpk_blk = False
            for kx1, ky1, kx2, ky2, km in fp_keepouts:
                if (km & (1 << pad_layer)) and kx1 <= ex <= kx2 and ky1 <= ey <= ky2:
                    fpk_blk = True
                    break
            if fpk_blk:
                continue
            if stub_clear(px, py, ex, ey, nn, r["lmask"], hw=w_stub * 0.5, clr=clr_net) and stub_clear_stubs(px, py, ex, ey, nn, pad_lid, w_stub * 0.5, clr_net):
                ok_end = True
                for pi in nearby_pads(ex, ey):
                    p = all_pads[pi]
                    if p["net"] == nn or (p["lmask"] & r["lmask"]) == 0:
                        continue
                    if dist_pt_box(ex, ey, p["x1"], p["y1"], p["x2"], p["y2"]) < req_net:
                        ok_end = False
                        break
                if ok_end:
                    chosen = (gx, gy, ex, ey)
                    break

        if chosen is None:
            for rad in [0.3, 0.4, 0.5, 0.6, 0.8, 1.0]:
                for deg in range(0, 360, 30):
                    tx = px + rad * math.cos(math.radians(deg))
                    ty = py + rad * math.sin(math.radians(deg))
                    gx = max(GMIN_X, min(GMAX_X - 1, int(round(tx * SCALE))))
                    gy = max(GMIN_Y, min(GMAX_Y - 1, int(round(ty * SCALE))))
                    ex, ey = gx / SCALE, gy / SCALE
                    if not gen_pcb.point_in_pcb(ex, ey, margin=0.38):
                        continue
                    if in_rf_keepout(ex, ey, margin=0.12) and nn not in rf_nets:
                        continue
                    if stub_clear(px, py, ex, ey, nn, r["lmask"], hw=0.05, clr=clr_net) and stub_clear_stubs(px, py, ex, ey, nn, pad_lid, 0.05, clr_net):
                        ok_end = True
                        for pi in nearby_pads(ex, ey):
                            p = all_pads[pi]
                            if p["net"] == nn or (p["lmask"] & r["lmask"]) == 0:
                                continue
                            if dist_pt_box(ex, ey, p["x1"], p["y1"], p["x2"], p["y2"]) < req_net:
                                ok_end = False
                                break
                        if ok_end:
                            chosen = (gx, gy, ex, ey)
                            break
                if chosen is not None:
                    break

        if chosen is None:
            print(f"  STUB_FALLBACK {r['ref']}.{r['num']} ({nn}) at ({px:.2f},{py:.2f})")
            chosen = (gx0, gy0, ex0, ey0)

        gx, gy, ex, ey = chosen
        stubs_to_draw.append((pad_lid, nn, px, py, ex, ey, w_stub))
        port_idx = len(ports)
        ports.append([nid, gx, gy, pad_layer, ex, ey, pad_layer, 0, 0.30, 0.15])
        if (nn not in rf_nets or (r["ref"] in {"U29", "L8"} and nn == "RF_GNSS_RX_IN")) and (
            r["ref"] in {"U1", "U_PSRAM1", "U5", "U7", "U8", "U9", "U10", "U12", "U13", "U15", "U21", "U23", "U25", "U26", "U28", "U29", "U17", "J1", "J4", "J6", "J8", "MK1", "ESD_SIM1", "SW1", "SW2", "SW3", "SW4"}
            or (r["ref"] == "U31" and nn == "RF_SW_GNSS")
            or (r["ref"] in {"U30", "C80"} and nn == "+3V3_GNSS")
            or r["ref"] == "R52"
            or (r["ref"] == "R65" and nn == "GNSS_MCU_RXD")
            or (r["ref"] == "C57" and nn == "+3V3_AUDIO")
            or (r["ref"] == "U3" and (nn in pwr_nets or nn in {"EG_STATUS", "MODEM_RX", "MODEM_TX", "EG_UART_TX", "EG_UART_RX", "EG_PWRKEY_N", "EG_RESET_N"}))
        ):
            # Drop staggered fanout vias on all tight ICs/FPCs (allowing 0.45mm U1 stubs to step out via d_v)
            if not (r["ref"] == "U1" and math.hypot(ex - px, ey - py) < 0.40):
                pending_fanout_vias.append((port_idx, nn, r["num"], pad_lid, ex, ey, clr_net, ux, uy, r["lmask"], w_stub, r["ref"]))

    # Include POFV vias in placed_vias so deferred fanout vias never collide with U16 POFV!
    placed_vias_with_pofv = list(placed_vias) + [(vx, vy, nn, vdia) for nn, vx, vy, vdia, _drl, _tl, _bl in pofv_vias]

    # Prioritize RF_GNSS_RX_IN + U3/Q1/U9/J6/J7/MK1 ahead of U1/U29 so tight side-overlap edges never starve
    _prio_refs = {"U3": 0, "Q1": 0, "MK1": 0, "U9": 0, "J6": 1, "J7": 1, "J4": 1}
    pending_fanout_vias.sort(key=lambda item: (-1 if item[1] == "RF_GNSS_RX_IN" else _prio_refs.get(item[11], 2), item[0]))

    # Deferred staggered fanout vias for tight ICs/FPCs: drop onto In2.Cu (1) / In3.Cu (2) only where 100% DRC-clear!
    fanout_vias_added = 0
    for port_idx, nn, pnum, pad_lid, ex, ey, clr_v, ux, uy, lmask_v, w_st, ref_v in pending_fanout_vias:
        placed_via_pos = None
        tang_offs = [(0.0, 0.0), (0.20, 0.0), (-0.20, 0.0), (0.0, 0.20), (0.0, -0.20), (0.35, 0.0), (-0.35, 0.0), (0.0, 0.35), (0.0, -0.35), (0.55, 0.0), (-0.55, 0.0), (0.133, 0.133), (-0.133, 0.133), (0.133, -0.133), (-0.133, -0.133)]
        # Stagger U1 (0.40mm pitch) odd vs even pins onto separate via rings (0.60mm offset -> sqrt(0.4^2+0.6^2)=0.72mm > 0.50mm!)
        try:
            _pin_i = int(str(pnum))
        except Exception:
            _pin_i = 0
        if nn in rf_nets:
            d_vs = (0.90, 1.20, 1.50, 0.60, 0.30, 0.0)
        elif ref_v == "U1" and (_pin_i & 1) == 1:
            d_vs = (0.60, 0.90, 1.20, 0.30, 1.50, 0.0)
        else:
            d_vs = (0.0, 0.30, 0.60, 0.90, 1.20, 1.50, 1.80, 2.10, -0.30, -0.60)
        cand_offsets = [(d_v, 0.0, 0.0) for d_v in d_vs] + [(d_v, ox_v, oy_v) for d_v in d_vs for ox_v, oy_v in tang_offs if (ox_v != 0.0 or oy_v != 0.0)]
        for d_v, ox_v, oy_v in cand_offsets:
            if True:
                tx_v = ex + ux * d_v + ox_v
                ty_v = ey + uy * d_v + oy_v
                vgx = max(GMIN_X, min(GMAX_X - 1, int(math.floor(tx_v * SCALE + 0.500001))))
                vgy = max(GMIN_Y, min(GMAX_Y - 1, int(math.floor(ty_v * SCALE + 0.500001))))
                vx, vy = vgx / SCALE, vgy / SCALE
                if ref_v == "U19" and vx >= 44.0 and vy <= 43.1:
                    continue
                if not gen_pcb.point_in_pcb(vx, vy, margin=0.50):
                    continue
                if in_rf_keepout(vx, vy, margin=0.12):
                    continue
                if nn not in rf_nets and any(dist_pt_box(vx, vy, rp["x1"], rp["y1"], rp["x2"], rp["y2"]) < 0.42 for rp in all_pads if rp["net"] in rf_nets):
                    continue
                blk_fp = False
                for kx1, ky1, kx2, ky2, km in fp_keepouts:
                    if (km & (1 << 5)) and kx1 <= vx <= kx2 and ky1 <= vy <= ky2:
                        blk_fp = True
                        break
                if blk_fp:
                    continue
                if not via_clear(vx, vy, nn, dia=0.30, clr=0.25 if nn in rf_nets else max(clr_v, 0.095), placed_vias=placed_vias_with_pofv):
                    continue
                if d_v != 0.0 or ox_v != 0.0 or oy_v != 0.0:
                    if not stub_clear(ex, ey, vx, vy, nn, lmask_v, hw=w_st * 0.5, clr=clr_v):
                        continue
                    blk_vext = False
                    for ovx, ovy, ovnet, ovdia in placed_vias_with_pofv:
                        if ovnet == nn:
                            continue
                        req_ve = ovdia * 0.5 + w_st * 0.5 + net_clr(ovnet, net_clr(nn, clr_v)) + 0.02
                        if dist_pt_seg(ovx, ovy, ex, ey, vx, vy) < req_ve:
                            blk_vext = True
                            break
                    if blk_vext:
                        continue
                    blk_ext = False
                    for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
                        if slid == pad_lid and snn != nn:
                            req_s = w_st * 0.5 + net_clr(snn, net_clr(nn, clr_v)) + 0.04
                            if not seg_clears_seg(ex, ey, vx, vy, sx1, sy1, sx2, sy2, req_s + sw * 0.5):
                                blk_ext = True
                                break
                    if blk_ext:
                        continue
                # Ensure via copper (r=0.15) doesn't crowd any OTHER-net escape stub (respecting RF/PWR/DIFF clearances)
                blk_stub = False
                for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
                    if snn == nn:
                        continue
                    req_vs = 0.15 + net_clr(snn, net_clr(nn, max(clr_v, 0.095))) + 0.015
                    if dist_pt_seg(vx, vy, sx1, sy1, sx2, sy2) < req_vs + sw * 0.5:
                        blk_stub = True
                        break
                if blk_stub:
                    continue
                placed_via_pos = (vgx, vgy, vx, vy, math.hypot(vx - ex, vy - ey))
                break
        if placed_via_pos is None:
            continue
        vgx, vgy, vx, vy, d_v = placed_via_pos
        if d_v != 0.0 and math.hypot(vx - ex, vy - ey) >= 0.005:
            stubs_to_draw.append((pad_lid, nn, ex, ey, vx, vy, w_st))
            ports[port_idx][1] = vgx
            ports[port_idx][2] = vgy
            ports[port_idx][4] = vx
            ports[port_idx][5] = vy
        esc_l = 1 if ((sum(ord(c) for c in pnum) + port_idx) & 1) else 2
        if nn in rf_nets:
            esc_l = 1
        elif nn in pwr_nets:
            esc_l = 3 if (port_idx & 1) else 2
        add_via(board, net_objs[nn], vx, vy, 0.30, 0.15)
        placed_vias.append((vx, vy, nn, 0.30))
        placed_vias_with_pofv.append((vx, vy, nn, 0.30))
        ports[port_idx][3] = esc_l
        fanout_vias_added += 1
    print(f"Placed {fanout_vias_added} clean staggered IC/FPC fanout vias onto In2/In3.")

    # Step 2B: Pre-route GND drop vias for dense SMD/BGA pads BEFORE Rust router fills In2/In3/In4!
    # Because signal escapes (stubs_to_draw + fanout vias) are already placed, pre_gnd never blocks signal escapes.
    gnd_pre_stubs = []
    gnd_connected_pads = set()
    pre_gnd_cnt = 0

    def pre_gnd_via_ok(vx, vy, min_pdist=0.72):
        if in_rf_keepout(vx, vy, margin=0.25):
            return False
        if not via_clear(vx, vy, "GND", dia=0.30, clr=0.105, placed_vias=placed_vias_with_pofv):
            return False
        if not gen_pcb.point_in_pcb(vx, vy, margin=0.40):
            return False
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & (1 << 5)) and kx1 <= vx <= kx2 and ky1 <= vy <= ky2:
                return False
        for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
            s_clr = 0.155 if snn in rf_nets else (0.110 if snn in high_curr_pwr else (0.105 if snn in pwr_nets else 0.100))
            req_s = max(0.15 + sw * 0.5 + s_clr, 0.075 + sw * 0.5 + 0.195) + 0.015
            if dist_pt_seg(vx, vy, sx1, sy1, sx2, sy2) < req_s:
                return False
        # Never park a pre-route GND via right on top of a signal/power PORT exit (lets Rust router escape cleanly first)
        for pt in ports:
            if math.hypot(vx - pt[4], vy - pt[5]) < min_pdist:
                return False
        return True

    def pre_gnd_stub_ok(ax, ay, bx, by, lbit, lid):
        if not stub_clear(ax, ay, bx, by, "GND", lbit, hw=0.05, clr=0.100):
            return False
        for t in (0.25, 0.5, 0.75, 1.0):
            if not gen_pcb.point_in_pcb(ax + t * (bx - ax), ay + t * (by - ay), margin=0.36):
                return False
        l_idx = LAYER_TO_IDX.get(lid, 0)
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & ((1 << l_idx) | (1 << 5))) and not (max(ax, bx) < kx1 or min(ax, bx) > kx2 or max(ay, by) < ky1 or min(ay, by) > ky2):
                return False
        for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
            if slid != lid:
                continue
            s_clr = 0.155 if snn in rf_nets else (0.110 if snn in high_curr_pwr else (0.105 if snn in pwr_nets else 0.100))
            if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, 0.05 + sw * 0.5 + s_clr + 0.010):
                return False
        for vx, vy, vnet, vdia in placed_vias_with_pofv:
            if vnet == "GND":
                continue
            v_clr = 0.155 if vnet in rf_nets else (0.110 if vnet in high_curr_pwr else (0.105 if vnet in pwr_nets else 0.100))
            req_v = max(vdia * 0.5 + 0.05 + v_clr, 0.075 + 0.05 + 0.195) + 0.010
            if dist_pt_seg(vx, vy, ax, ay, bx, by) < req_v:
                return False
        return True

    for r in all_pads:
        if r["net"] != "GND" or r["is_tht"]:
            continue
        if any(dist_pt_box(vx, vy, r["x1"], r["y1"], r["x2"], r["y2"]) == 0.0 for vx, vy, vnet, _ in placed_vias_with_pofv if vnet == "GND"):
            continue
        px, py = r["px"], r["py"]
        lbit = r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        mpd = 0.36 if r["ref"] == "J3" else 0.72
        gx0 = round(px * SCALE) / SCALE
        gy0 = round(py * SCALE) / SCALE
        if math.hypot(gx0 - px, gy0 - py) <= 0.05 and pre_gnd_via_ok(gx0, gy0, min_pdist=mpd):
            add_via(board, gnd_net, gx0, gy0, 0.30, 0.15)
            placed_vias.append((gx0, gy0, "GND", 0.30))
            placed_vias_with_pofv.append((gx0, gy0, "GND", 0.30))
            if math.hypot(gx0 - px, gy0 - py) >= 0.005:
                gnd_pre_stubs.append((lid, "GND", px, py, gx0, gy0, 0.10))
            gnd_connected_pads.add((r["ref"], r["num"], round(px, 2), round(py, 2)))
            pre_gnd_cnt += 1
            continue
        placed_g = False
        for rad in [0.25, 0.35, 0.45, 0.55, 0.70, 0.90, 1.15, 1.45, 1.80, 2.25]:
            for deg in range(0, 360, 15):
                vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                if pre_gnd_via_ok(vx, vy, min_pdist=mpd) and pre_gnd_stub_ok(px, py, vx, vy, lbit, lid):
                    gnd_pre_stubs.append((lid, "GND", px, py, vx, vy, 0.10))
                    add_via(board, gnd_net, vx, vy, 0.30, 0.15)
                    placed_vias.append((vx, vy, "GND", 0.30))
                    placed_vias_with_pofv.append((vx, vy, "GND", 0.30))
                    gnd_connected_pads.add((r["ref"], r["num"], round(px, 2), round(py, 2)))
                    pre_gnd_cnt += 1
                    placed_g = True
                    break
            if placed_g:
                break
    print(f"Placed {pre_gnd_cnt} pre-route GND pad vias ({len(gnd_pre_stubs)} GND escape stubs).")

    # Write route_in.txt for Rust A* router
    with open(ROUTE_IN, "w") as f:
        for y in range(GMIN_Y, GMAX_Y):
            ym = y / SCALE
            for x in range(GMIN_X, GMAX_X):
                xm = x / SCALE
                if not gen_pcb.point_in_pcb(xm, ym, margin=0.305):
                    continue
                rf_k = 1 if in_rf_keepout(xm, ym, margin=0.04) else 0
                ok = 3 if gen_pcb.point_in_pcb(xm, ym, margin=0.44) else (2 if gen_pcb.point_in_pcb(xm, ym, margin=0.345) else 1)
                fpk = 0
                for kx1, ky1, kx2, ky2, km in fp_keepouts:
                    if kx1 <= xm <= kx2 and ky1 <= ym <= ky2:
                        fpk |= km
                f.write(f"CELL\t{x}\t{y}\t{ok}\t{rf_k}\t{fpk}\n")

        for name, nid in net_to_id.items():
            is_rf = 1 if name in rf_nets else 0
            is_hc = 1 if name in high_curr_pwr else 0
            is_pwr = 1 if name in pwr_nets else 0
            is_diff = 1 if name in diff_nets else 0
            w = 0.18 if is_rf else (0.16 if is_hc else (0.12 if is_pwr else (0.13 if is_diff else 0.092)))
            clr = 0.155 if is_rf else (0.110 if is_hc else (0.105 if is_pwr else 0.092))
            f.write(f"NET\t{nid}\t{name}\t{w:.3f}\t{clr:.3f}\t{is_rf}\t{is_pwr}\t{is_diff}\n")

        for r in all_pads:
            nn = r["net"]
            nid = net_to_id.get(nn, 0)
            p_clr = 0.155 if nn in rf_nets else (0.110 if nn in high_curr_pwr else (0.105 if nn in pwr_nets else 0.092))
            f.write(f"PAD\t{nid}\t{r['x1']:.3f}\t{r['y1']:.3f}\t{r['x2']:.3f}\t{r['y2']:.3f}\t{r['lmask']}\t{p_clr:.3f}\n")

        # Export pre-placed GND thermal/POFV vias + signal fanout/POFV vias + escape stubs as PREVIA / PRESEG
        for vx, vy, vnet, vdia in placed_vias:
            vnid = net_to_id.get(vnet, 4294967294)
            vclr = 0.165 if vnet in rf_nets else (0.125 if vnet == "GND" else (0.105 if vnet in pwr_nets else 0.096))
            f.write(f"PREVIA\t{vnid}\t{vx:.3f}\t{vy:.3f}\t{vdia:.3f}\t{0.15 if vdia < 0.35 else 0.20:.3f}\t{vclr:.3f}\t0\t4\n")
        for nn, vx, vy, vdia, vdrl, tl, bl in pofv_vias:
            tl_i = LAYER_TO_IDX.get(tl, 0)
            bl_i = LAYER_TO_IDX.get(bl, 4)
            f.write(f"PREVIA\t{net_to_id[nn]}\t{vx:.3f}\t{vy:.3f}\t{vdia:.3f}\t{vdrl:.3f}\t0.095\t{min(tl_i, bl_i)}\t{max(tl_i, bl_i)}\n")
        for lid, nn, x1, y1, x2, y2, w in stubs_to_draw:
            if math.hypot(x2 - x1, y2 - y1) >= 0.005:
                s_clr = 0.155 if nn in rf_nets else (0.110 if nn in high_curr_pwr else (0.105 if nn in pwr_nets else 0.095))
                f.write(f"PRESEG\t{net_to_id[nn]}\t{LAYER_TO_IDX[lid]}\t{x1:.3f}\t{y1:.3f}\t{x2:.3f}\t{y2:.3f}\t{w:.3f}\t{s_clr:.3f}\n")
        for lid, nn, x1, y1, x2, y2, w in gnd_pre_stubs:
            if math.hypot(x2 - x1, y2 - y1) >= 0.005:
                f.write(f"PRESEG\t4294967294\t{LAYER_TO_IDX[lid]}\t{x1:.3f}\t{y1:.3f}\t{x2:.3f}\t{y2:.3f}\t{w:.3f}\t0.105\n")

        for p in ports:
            f.write("PORT\t" + "\t".join(str(v) for v in p) + "\n")

    print(f"Exported {len(ports)} ports across {len(net_to_id)} non-GND nets; running Rust 6-layer router...")
    if "--prep-only" in sys.argv:
        return
    subprocess.run([str(ROUTER_BIN), str(ROUTE_IN), str(ROUTE_OUT)], check=True)

    # Import POFV vias, fanout stubs, and routed tracks/vias
    for nn, vx, vy, vdia, vdrl, tl, bl in pofv_vias:
        add_via(board, net_objs[nn], vx, vy, vdia, vdrl, tl, bl)
        placed_vias.append((vx, vy, nn, vdia))
    for lid, nn, x1, y1, x2, y2, w in stubs_to_draw:
        add_track(board, lid, net_objs[nn], x1, y1, x2, y2, w)
        placed_segs.append((lid, nn, x1, y1, x2, y2, w))
    for lid, _nn, x1, y1, x2, y2, w in gnd_pre_stubs:
        add_track(board, lid, gnd_net, x1, y1, x2, y2, w)
        placed_segs.append((lid, "GND", x1, y1, x2, y2, w))

    seg_cnt = 0
    via_cnt = 0
    with open(ROUTE_OUT) as f:
        for line in f:
            t = line.rstrip("\n").split("\t")
            if t[0] == "SEG":
                nn, lidx, x1, y1, x2, y2, w = t[1], int(t[2]), float(t[3]), float(t[4]), float(t[5]), float(t[6]), float(t[7])
                lid = ROUTING_LAYERS[lidx]
                add_track(board, lid, net_objs[nn], x1, y1, x2, y2, w)
                placed_segs.append((lid, nn, x1, y1, x2, y2, w))
                seg_cnt += 1
            elif t[0] == "VIA":
                nn, x, y, dia, drl = t[1], float(t[2]), float(t[3]), float(t[4]), float(t[5])
                if any(abs(x - vx) < 0.02 and abs(y - vy) < 0.02 for vx, vy, _vn, _vd in placed_vias):
                    continue
                add_via(board, net_objs[nn], x, y, dia, drl)
                placed_vias.append((x, y, nn, dia))
                via_cnt += 1

    # ------------------------------------------------------------------
    # Step 3: Post-route GND drop vias & stitching vias (clear of all signals!)
    # ------------------------------------------------------------------
    # Spatial hash for placed segments
    seg_buckets = [[[] for _ in range(55)] for _ in range(55)]
    for si, (_lid, _nn, ax, ay, bx, by, _w) in enumerate(placed_segs):
        for by_i in range(max(0, int(math.floor(min(ay, by) - 0.6))), min(54, int(math.floor(max(ay, by) + 0.6))) + 1):
            for bx_i in range(max(0, int(math.floor(min(ax, bx) - 0.6))), min(54, int(math.floor(max(ax, bx) + 0.6))) + 1):
                seg_buckets[by_i][bx_i].append(si)

    def gnd_via_clear_all(x, y, dia=0.30, clr=0.105):
        if in_rf_keepout(x, y, margin=0.25):
            return False
        if not via_clear(x, y, "GND", dia=dia, clr=clr, placed_vias=placed_vias):
            return False
        if not gen_pcb.point_in_pcb(x, y, margin=0.38):
            return False
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & (1 << 5)) and kx1 <= x <= kx2 and ky1 <= y <= ky2:
                return False
        r = dia * 0.5
        seen_si = set()
        for by_i in range(max(0, int(math.floor(y - 0.6))), min(54, int(math.floor(y + 0.6))) + 1):
            for bx_i in range(max(0, int(math.floor(x - 0.6))), min(54, int(math.floor(x + 0.6))) + 1):
                for si in seg_buckets[by_i][bx_i]:
                    if si in seen_si:
                        continue
                    seen_si.add(si)
                    _lid, nn, ax, ay, sb_x, sb_y, sw = placed_segs[si]
                    if nn == "GND":
                        continue
                    s_clr = 0.155 if nn in rf_nets else (0.125 if nn in diff_nets else clr)
                    req = max(r + sw * 0.5 + s_clr, 0.075 + sw * 0.5 + 0.185) + 0.005
                    if dist_pt_seg(x, y, ax, ay, sb_x, sb_y) < req:
                        return False
        return True

    def gnd_stub_clear_all(ax, ay, bx, by, lbit, lid, hw=0.05, clr=0.105):
        if not stub_clear(ax, ay, bx, by, "GND", lbit, hw=hw, clr=clr):
            return False
        for t in (0.125, 0.25, 0.5, 0.75, 0.875, 1.0):
            if not gen_pcb.point_in_pcb(ax + t * (bx - ax), ay + t * (by - ay), margin=0.36):
                return False
        l_idx = LAYER_TO_IDX.get(lid, 0)
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & ((1 << l_idx) | (1 << 5))) and not (max(ax, bx) < kx1 or min(ax, bx) > kx2 or max(ay, by) < ky1 or min(ay, by) > ky2):
                return False
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        seen_si = set()
        for by_i in range(max(0, int(math.floor(min(ay, by) - 0.8))), min(54, int(math.floor(max(ay, by) + 0.8))) + 1):
            for bx_i in range(max(0, int(math.floor(min(ax, bx) - 0.8))), min(54, int(math.floor(max(ax, bx) + 0.8))) + 1):
                for si in seg_buckets[by_i][bx_i]:
                    if si in seen_si:
                        continue
                    seen_si.add(si)
                    slid, nn, sx1, sy1, sx2, sy2, sw = placed_segs[si]
                    if nn == "GND" or slid != lid:
                        continue
                    s_clr = 0.155 if nn in rf_nets else (0.125 if nn in diff_nets else clr)
                    req = hw + sw * 0.5 + s_clr + 0.005
                    if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, req):
                        return False
        for vx, vy, vnet, vdia in placed_vias:
            if vnet == "GND" or abs(vx - mx) > 5.5 or abs(vy - my) > 5.5:
                continue
            v_clr = 0.155 if vnet in rf_nets else (0.125 if vnet in diff_nets else clr)
            req_v = max(vdia * 0.5 + hw + v_clr, 0.075 + hw + 0.185) + 0.005
            if dist_pt_seg(vx, vy, ax, ay, bx, by) < req_v:
                return False
        return True

    post_gnd = 0
    for r in all_pads:
        if r["net"] != "GND" or r["is_tht"] or (r["ref"], r["num"], round(r["px"], 2), round(r["py"], 2)) in gnd_connected_pads:
            continue
        if any(dist_pt_box(vx, vy, r["x1"], r["y1"], r["x2"], r["y2"]) == 0.0 for vx, vy, vnet, _ in placed_vias if vnet == "GND"):
            continue
        px, py = r["px"], r["py"]
        lbit = r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        if gnd_via_clear_all(px, py, dia=0.30, clr=0.115):
            add_via(board, gnd_net, px, py, 0.30, 0.15)
            placed_vias.append((px, py, "GND", 0.30))
            post_gnd += 1
            continue
        found = False
        for rad in [0.25, 0.35, 0.45, 0.55, 0.70, 0.90, 1.15, 1.50, 2.00, 2.60, 3.30, 4.10, 5.00]:
            for deg in range(0, 360, 15):
                vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                if gnd_via_clear_all(vx, vy, dia=0.30, clr=0.115) and gnd_stub_clear_all(px, py, vx, vy, lbit, lid, hw=0.05, clr=0.115):
                    add_track(board, lid, gnd_net, px, py, vx, vy, 0.10)
                    add_via(board, gnd_net, vx, vy, 0.30, 0.15)
                    placed_vias.append((vx, vy, "GND", 0.30))
                    post_gnd += 1
                    found = True
                    break
            if found:
                break
        if not found:
            # 2-segment L-path fallback for tightly pocketed GND pads (e.g. U24/U18/QFN perimeter)
            for rad1 in [0.35, 0.55, 0.85, 1.20]:
                for deg1 in range(0, 360, 30):
                    mx = round((px + rad1 * math.cos(math.radians(deg1))) * SCALE) / SCALE
                    my = round((py + rad1 * math.sin(math.radians(deg1))) * SCALE) / SCALE
                    if not gnd_stub_clear_all(px, py, mx, my, lbit, lid, hw=0.05, clr=0.110):
                        continue
                    for rad2 in [0.35, 0.60, 1.00, 1.60, 2.40]:
                        for deg2 in range(0, 360, 30):
                            vx = round((mx + rad2 * math.cos(math.radians(deg2))) * SCALE) / SCALE
                            vy = round((my + rad2 * math.sin(math.radians(deg2))) * SCALE) / SCALE
                            if gnd_via_clear_all(vx, vy, dia=0.30, clr=0.115) and gnd_stub_clear_all(mx, my, vx, vy, lbit, lid, hw=0.05, clr=0.115):
                                add_track(board, lid, gnd_net, px, py, mx, my, 0.10)
                                add_track(board, lid, gnd_net, mx, my, vx, vy, 0.10)
                                add_via(board, gnd_net, vx, vy, 0.30, 0.15)
                                placed_vias.append((vx, vy, "GND", 0.30))
                                post_gnd += 1
                                found = True
                                break
                        if found:
                            break
                    if found:
                        break
                if found:
                    break
        if not found:
            # Fine 1/15mm grid BFS fallback on pad's layer (F.Cu or B.Cu) to nearest valid GND via site or existing GND via
            from collections import deque
            sgx = int(round(px * SCALE))
            sgy = int(round(py * SCALE))
            q = deque([(sgx, sgy)])
            parent_g = {(sgx, sgy): None}
            hit_pt = None
            hit_is_new_via = False
            while q and len(parent_g) < 16000:
                cx_i, cy_i = q.popleft()
                cx_m, cy_m = cx_i / SCALE, cy_i / SCALE
                if (cx_i != sgx or cy_i != sgy):
                    if any(math.hypot(cx_m - vx, cy_m - vy) < 0.14 for vx, vy, vnet, _ in placed_vias if vnet == "GND"):
                        evx, evy = min(((vx, vy) for vx, vy, vnet, _ in placed_vias if vnet == "GND"), key=lambda p: math.hypot(cx_m - p[0], cy_m - p[1]))
                        if gnd_stub_clear_all(cx_m, cy_m, evx, evy, lbit, lid, hw=0.048, clr=0.096):
                            hit_pt = (cx_i, cy_i, evx, evy)
                            hit_is_new_via = False
                            break
                    if gnd_via_clear_all(cx_m, cy_m, dia=0.30, clr=0.098):
                        hit_pt = (cx_i, cy_i, cx_m, cy_m)
                        hit_is_new_via = True
                        break
                for dx_i, dy_i in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    nx_i, ny_i = cx_i + dx_i, cy_i + dy_i
                    if (nx_i, ny_i) in parent_g or abs(nx_i - sgx) > 115 or abs(ny_i - sgy) > 115:
                        continue
                    nx_m, ny_m = nx_i / SCALE, ny_i / SCALE
                    ax_m = px if (cx_i == sgx and cy_i == sgy) else cx_m
                    ay_m = py if (cx_i == sgx and cy_i == sgy) else cy_m
                    if gnd_stub_clear_all(ax_m, ay_m, nx_m, ny_m, lbit, lid, hw=0.048, clr=0.096):
                        parent_g[(nx_i, ny_i)] = (cx_i, cy_i)
                        q.append((nx_i, ny_i))
            if hit_pt is not None:
                hx, hy, fx, fy = hit_pt
                chain = []
                cur_n = (hx, hy)
                while cur_n is not None:
                    chain.append((px, py) if cur_n == (sgx, sgy) else (cur_n[0] / SCALE, cur_n[1] / SCALE))
                    cur_n = parent_g[cur_n]
                chain.reverse()
                if (chain[-1][0] != fx or chain[-1][1] != fy):
                    chain.append((fx, fy))
                for k in range(len(chain) - 1):
                    add_track(board, lid, gnd_net, chain[k][0], chain[k][1], chain[k + 1][0], chain[k + 1][1], 0.096)
                if hit_is_new_via:
                    add_via(board, gnd_net, fx, fy, 0.30, 0.15)
                    placed_vias.append((fx, fy, "GND", 0.30))
                post_gnd += 1
                found = True
        if not found:
            print(f"  WARN: GND pad {r['ref']}.{r['num']} at ({px:.2f},{py:.2f}) could not find GND via")

    for x in [i * 2.5 for i in range(1, 15)]:
        for y in [2.0, 15.0, 30.0, 44.5]:
            if gen_pcb.point_in_pcb(x, y, margin=0.65) and not in_rf_keepout(x, y, margin=0.50) and gnd_via_clear_all(x, y, dia=0.35, clr=0.16):
                add_via(board, gnd_net, x, y, 0.35, 0.18)
                placed_vias.append((x, y, "GND", 0.35))
                post_gnd += 1
    for y in [i * 2.5 for i in range(1, 18)]:
        for x in [11.5, 25.0, 35.0]:
            if gen_pcb.point_in_pcb(x, y, margin=0.65) and not in_rf_keepout(x, y, margin=0.50) and gnd_via_clear_all(x, y, dia=0.35, clr=0.16):
                add_via(board, gnd_net, x, y, 0.35, 0.18)
                placed_vias.append((x, y, "GND", 0.35))
                post_gnd += 1

    # Prune unused pre-route non-GND fanout vias that only touch <=1 copper layer (eliminates via_dangling)
    non_gnd_segs = []
    for t in board.GetTracks():
        if t.Type() == pcbnew.PCB_TRACE_T and t.GetNetname() != "GND":
            s, e = t.GetStart(), t.GetEnd()
            non_gnd_segs.append((t.GetNetname(), t.GetLayerName(), s.x / MM, s.y / MM, e.x / MM, e.y / MM))
    non_gnd_pads = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            pnet = pad.GetNetname()
            if not pnet or pnet == "GND":
                continue
            bb = pad.GetBoundingBox()
            ls = [board.GetLayerName(lid) for lid in pad.GetLayerSet().CuStack() if board.GetLayerName(lid).endswith(".Cu")]
            non_gnd_pads.setdefault(pnet, []).append((bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM, ls))
    pruned_vias = 0
    for tr in list(board.GetTracks()):
        if tr.Type() != pcbnew.PCB_VIA_T:
            continue
        vnet = tr.GetNetname()
        if vnet == "GND":
            continue
        vp = tr.GetPosition()
        vx, vy = vp.x / MM, vp.y / MM
        touched = set()
        for sn, sl, ax, ay, bx, by in non_gnd_segs:
            if sn == vnet and dist_pt_seg(vx, vy, ax, ay, bx, by) <= 0.025:
                touched.add(sl)
        for x1, y1, x2, y2, pls in non_gnd_pads.get(vnet, ()):
            if dist_pt_box(vx, vy, x1, y1, x2, y2) <= 0.025:
                touched.update(pls)
        if len(touched) <= 1:
            board.Remove(tr)
            pruned_vias += 1
    if pruned_vias:
        print(f"Pruned {pruned_vias} unused single-layer pre-route fanout vias (0 via_dangling).")

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Stitch any remaining copper islands on F.Cu/B.Cu/In4.Cu that lack a GND via/THT anchor
    gnd_anchors = [pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM))) for vx, vy, vnet, _ in placed_vias if vnet == "GND"]
    gnd_anchors += [pcbnew.VECTOR2I(int(round(r["px"] * MM)), int(round(r["py"] * MM))) for r in all_pads if r["net"] == "GND" and r["is_tht"]]
    island_vias = 0
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        lid = z.GetLayer()
        if lid == pcbnew.In1_Cu:
            continue
        pl = z.GetFilledPolysList(lid)
        for oi in range(pl.OutlineCount()):
            ol = pl.Outline(oi)
            if any(ol.PointInside(pt) for pt in gnd_anchors):
                continue
            bb = ol.BBox()
            x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
            x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
            placed_isl = False
            ny_steps = max(1, int((y1 - y0) / 0.10))
            nx_steps = max(1, int((x1 - x0) / 0.10))
            for iy in range(1, ny_steps + 1):
                vy = round((y0 + iy * (y1 - y0) / (ny_steps + 1)) * SCALE) / SCALE
                for ix in range(1, nx_steps + 1):
                    vx = round((x0 + ix * (x1 - x0) / (nx_steps + 1)) * SCALE) / SCALE
                    pt = pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM)))
                    if ol.PointInside(pt) and gnd_via_clear_all(vx, vy, dia=0.30, clr=0.115):
                        add_via(board, gnd_net, vx, vy, 0.30, 0.15)
                        placed_vias.append((vx, vy, "GND", 0.30))
                        gnd_anchors.append(pt)
                        island_vias += 1
                        placed_isl = True
                        break
                if placed_isl:
                    break
    if island_vias > 0:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    print(f"Imported {seg_cnt} routed segments, {via_cnt} router vias, {len(pofv_vias)} POFV vias, {len(stubs_to_draw)} escape stubs, {post_gnd} post-route + {island_vias} island GND vias.")
    pcbnew.SaveBoard(str(PCB_PATH), board)
    pro_path = PCB_PATH.parent / "charm.kicad_pro"
    if pro_path.exists():
        import json as _json
        _pro = _json.loads(pro_path.read_text())
        _rules = _pro.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
        _rules["min_through_hole_diameter"] = 0.15
        _rules["min_via_annular_width"] = 0.075
        _rules["min_via_diameter"] = 0.3
        pro_path.write_text(_json.dumps(_pro, indent=2) + "\n")
    print(f"Filled zones & saved {PCB_PATH}")


if __name__ == "__main__":
    main()
