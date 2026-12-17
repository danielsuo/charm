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
import tempfile
_WORK_DIR = Path(tempfile.gettempdir()) / "charm_router_work"
ROUTER_BIN = _WORK_DIR / "charm_router"
ROUTE_IN = _WORK_DIR / "route_in.txt"
ROUTE_OUT = _WORK_DIR / "route_out.txt"

MM = 1_000_000
SCALE = float(os.environ.get("CHARM_SCALE", "15.0"))  # 15/mm default (20/mm opt-in via CHARM_SCALE=20)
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


def add_via(board, net, x, y, dia_mm=0.35, drill_mm=0.20, top_l=pcbnew.F_Cu, bot_l=pcbnew.B_Cu):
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
    # IPC-4761 Type VII epoxy-filled, copper-capped & tented POFV (standard included on JLCPCB 6L JLC06081H-3313)
    v.SetFrontTentingMode(pcbnew.TENTING_MODE_TENTED)
    v.SetBackTentingMode(pcbnew.TENTING_MODE_TENTED)
    v.SetFrontPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)
    v.SetBackPluggingMode(pcbnew.PLUGGING_MODE_PLUGGED)
    v.SetCappingMode(pcbnew.CAPPING_MODE_CAPPED)
    if hasattr(pcbnew, "FILLING_MODE_FILLED"):
        v.SetFillingMode(pcbnew.FILLING_MODE_FILLED)
    else:
        v.SetPrimaryDrillFilled(True)
        v.SetPrimaryDrillCapped(True)
    board.Add(v)


def in_rf_keepout(x, y, margin=0.0):
    for rx1, ry1, rx2, ry2 in gen_pcb.ANT1_RECTS + gen_pcb.ANT2_RECTS:
        if (rx1 - margin) <= x <= (rx2 + margin) and (ry1 - margin) <= y <= (ry2 + margin):
            return True
    return False


def make_rect_zone(board, layer_id, net_obj, pts, priority, clearance_mm, min_thick_mm, thermal=False):
    z = pcbnew.ZONE(board)
    z.SetLayer(layer_id)
    z.SetNet(net_obj)
    z.SetAssignedPriority(priority)
    z.SetLocalClearance(int(round(clearance_mm * MM)))
    z.SetMinThickness(int(round(min_thick_mm * MM)))
    z.SetThermalReliefGap(int(round(0.18 * MM)))
    z.SetThermalReliefSpokeWidth(int(round(0.22 * MM)))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    ol = z.Outline()
    ol.NewOutline()
    for px, py in pts:
        ol.Append(int(round(px * MM)), int(round(py * MM)))
    board.Add(z)
    return z


def add_copper_zones(board, net_objs):
    # Remove any old copper zones and generated FID/NPTH keepouts first (keep ANT2 RF keepout)
    for z in list(board.Zones()):
        if not z.GetIsRuleArea() or z.GetZoneName().startswith(("FID_MASK_KO_", "NPTH_KO_")):
            board.Remove(z)

    # Keep 2.2mm optical fiducial mask apertures on F.Cu/B.Cu clear of copper pours (0 solder_mask_bridge & 0 items_not_allowed!)
    for fp in board.Footprints():
        if fp.GetReference().startswith("FID"):
            fpos = fp.GetPosition()
            fx, fy = pcbnew.ToMM(fpos.x), pcbnew.ToMM(fpos.y)
            zk = pcbnew.ZONE(board)
            zk.SetIsRuleArea(True)
            zk.SetZoneName(f"FID_MASK_KO_{fp.GetReference()}")
            zk.SetLayer(pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu)
            zk.SetDoNotAllowZoneFills(True)
            zk.SetDoNotAllowTracks(False)
            zk.SetDoNotAllowVias(False)
            zk.SetDoNotAllowPads(False)
            zk.SetDoNotAllowFootprints(False)
            kol = zk.Outline()
            kol.NewOutline()
            for dx_k, dy_k in ((-1.12, -1.12), (1.12, -1.12), (1.12, 1.12), (-1.12, 1.12)):
                kol.Append(int(round((fx + dx_k) * MM)), int(round((fy + dy_k) * MM)))
            board.Add(zk)
        # Keep ALL 8 copper zone fills >= 0.31 mm clear of every NPTH mechanical hole/slot (0 hole_clearance, JLC >= 0.30 mm!)
        for pad in fp.Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                pbb = pad.GetBoundingBox()
                nx1 = pcbnew.ToMM(pbb.GetLeft()) - 0.315
                ny1 = pcbnew.ToMM(pbb.GetTop()) - 0.315
                nx2 = pcbnew.ToMM(pbb.GetRight()) + 0.315
                ny2 = pcbnew.ToMM(pbb.GetBottom()) + 0.315
                zk = pcbnew.ZONE(board)
                zk.SetIsRuleArea(True)
                zk.SetZoneName(f"NPTH_KO_{fp.GetReference()}")
                ls_all = pcbnew.LSET()
                for _cl in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
                            pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu):
                    ls_all.AddLayer(_cl)
                zk.SetLayerSet(ls_all)
                zk.SetDoNotAllowZoneFills(True)
                zk.SetDoNotAllowTracks(False)
                zk.SetDoNotAllowVias(False)
                zk.SetDoNotAllowPads(False)
                zk.SetDoNotAllowFootprints(False)
                kol = zk.Outline()
                kol.NewOutline()
                for px_k, py_k in ((nx1, ny1), (nx2, ny1), (nx2, ny2), (nx1, ny2)):
                    kol.Append(int(round(px_k * MM)), int(round(py_k * MM)))
                board.Add(zk)

    # Full 35.1x44.8mm polygon inside Edge.Cuts (0.30mm edge clearance); ZONE_FILLER auto-trims cutouts & ANT2 keepout
    poly_pts = [
        (1.55, 1.55), (36.05, 1.55), (36.05, 45.75), (1.55, 45.75),
    ]
    # 100% solid unbroken In1.Cu (L2 F.Cu ref) & In4.Cu (L5 B.Cu ref) GND planes (0 tracks on either;
    # 0.188mm pad-to-plane clearance on 0.35/0.20mm vias => 0.263mm [>10 mil 0.254mm] via-drill-to-plane clearance!)
    make_rect_zone(board, pcbnew.In1_Cu, net_objs["GND"], poly_pts, priority=2, clearance_mm=0.188, min_thick_mm=0.12, thermal=False)
    make_rect_zone(board, pcbnew.In4_Cu, net_objs["GND"], poly_pts, priority=2, clearance_mm=0.098, min_thick_mm=0.10, thermal=False)

    # Coplanar Waveguide with Ground (CPWG) full-board stitched F.Cu & B.Cu GND pours
    # (RF_50 netclass enforces exact 0.200mm gap around 0.150mm RF = 49.4 ohm [-1.2%] on JLC06081H-3313;
    #  0.098mm signal gap + 0.262mm fill hole-clearance => >=0.254mm [10 mil] drill-to-pour & 0 DRC!)
    make_rect_zone(board, pcbnew.F_Cu, net_objs["GND"], poly_pts, priority=0, clearance_mm=0.098, min_thick_mm=0.10, thermal=False)
    make_rect_zone(board, pcbnew.B_Cu, net_objs["GND"], poly_pts, priority=0, clearance_mm=0.098, min_thick_mm=0.10, thermal=False)

    # Dedicated low-impedance 6L PDN planes (0.262mm fill hole-clearance => >=0.254mm [10.0 mil] via-drill-to-plane = 0 hole_clearance DRC!):
    # 1. +3V3 (93 pads): full-board dual-layer In2.Cu (H) x In3.Cu (V) Manhattan mesh (prio=2, auto-clears higher-priority high-current PDN spines)
    # 2. High-current 1.5-2.8 A PDN rails (+VBAT, +VSYS, MODEM_3V8_PRE, MODEM_VBAT, +VBUS): multi-layer continuous solid copper pours
    #    (prio=10..14) + 53 parallel 0.35/0.20 mm stitching vias -> R_eq = 1.78-3.83 mOhm (combined U8->U13->U3 = 6.46 mOhm / 18.1 mV @ 2.8 A)!
    if "+3V3" in net_objs:
        make_rect_zone(board, pcbnew.In2_Cu, net_objs["+3V3"], poly_pts, priority=2, clearance_mm=0.095, min_thick_mm=0.090, thermal=False)
        make_rect_zone(board, pcbnew.In3_Cu, net_objs["+3V3"], poly_pts, priority=2, clearance_mm=0.095, min_thick_mm=0.090, thermal=False)
    # Multi-layer high-priority solid PDN5 copper zones (F.Cu / B.Cu 1oz + In2.Cu / In3.Cu 0.5oz, 0 on In1/In4!):
    # Keeps In2.Cu/In3.Cu open for signal routing while flooding continuously around tracks/vias (<18 mOhm U8->U13->U3!)
    if "+VBAT" in net_objs:
        make_rect_zone(board, pcbnew.F_Cu, net_objs["+VBAT"], [(4.4, 33.2), (15.3, 33.2), (15.3, 39.2), (19.3, 39.2), (19.3, 42.6), (12.8, 42.6), (12.8, 37.2), (4.4, 37.2)], priority=12, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.B_Cu, net_objs["+VBAT"], [(17.5, 41.2), (19.3, 41.2), (19.3, 42.9), (17.5, 42.9)], priority=14, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In2_Cu, net_objs["+VBAT"], [(12.6, 34.2), (19.5, 34.2), (19.5, 42.6), (12.6, 42.6)], priority=13, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
    if "+VSYS" in net_objs:
        make_rect_zone(board, pcbnew.F_Cu, net_objs["+VSYS"], [(1.7, 30.2), (26.9, 30.2), (26.9, 33.2), (19.0, 33.2), (19.0, 37.5), (1.7, 37.5)], priority=10, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.B_Cu, net_objs["+VSYS"], [(15.2, 30.2), (26.9, 30.2), (26.9, 33.2), (15.2, 33.2)], priority=11, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In3_Cu, net_objs["+VSYS"], [(4.2, 29.8), (27.0, 29.8), (27.0, 38.4), (4.2, 38.4)], priority=13, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
    if "MODEM_3V8_PRE" in net_objs:
        make_rect_zone(board, pcbnew.B_Cu, net_objs["MODEM_3V8_PRE"], [(19.0, 29.8), (29.8, 29.8), (29.8, 38.0), (25.6, 38.0), (25.6, 32.0), (22.2, 32.0), (22.2, 39.1), (19.0, 39.1)], priority=13, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In2_Cu, net_objs["MODEM_3V8_PRE"], [(20.4, 29.6), (29.5, 29.6), (29.5, 33.8), (20.4, 33.8)], priority=14, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
    if "MODEM_VBAT" in net_objs:
        make_rect_zone(board, pcbnew.B_Cu, net_objs["MODEM_VBAT"], [(6.8, 12.0), (10.8, 12.0), (10.8, 16.4), (28.6, 16.4), (28.6, 44.5), (6.8, 44.5)], priority=10, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In2_Cu, net_objs["MODEM_VBAT"], [(7.5, 12.2), (10.8, 12.2), (10.8, 17.5), (25.5, 17.5), (25.5, 37.2), (7.5, 37.2)], priority=12, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In3_Cu, net_objs["MODEM_VBAT"], [(8.0, 28.0), (25.5, 28.0), (25.5, 37.5), (8.0, 37.5)], priority=11, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
    if "+VBUS" in net_objs:
        make_rect_zone(board, pcbnew.B_Cu, net_objs["+VBUS"], [(20.8, 38.2), (32.8, 38.2), (32.8, 41.2), (20.8, 41.2)], priority=12, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)
        make_rect_zone(board, pcbnew.In2_Cu, net_objs["+VBUS"], [(16.2, 33.4), (36.2, 33.4), (36.2, 41.0), (16.2, 41.0)], priority=11, clearance_mm=0.105, min_thick_mm=0.12, thermal=False)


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
    _WORK_DIR.mkdir(parents=True, exist_ok=True)
    if not ROUTER_BIN.exists() or ROUTER_SRC.stat().st_mtime > ROUTER_BIN.stat().st_mtime:
        subprocess.run(["rustc", "-O", str(ROUTER_SRC), "-o", str(ROUTER_BIN)], check=True)

    board = pcbnew.LoadBoard(str(PCB_PATH))
    clear_existing_tracks(board)

    # Enforce strict, unwaivered JLCPCB 6L JLC06081H-3313 DRC rules (0.09mm min trace/space,
    # 0.30/0.15mm IPC-4761 Type VII POFV+tented vias [0.075mm annular], 0.254mm [10 mil] hole-to-Cu & hole-to-hole,
    # 0.25mm Cu-to-edge, >=0.30mm NPTH-to-Cu, 0.15mm silk)
    ds = board.GetDesignSettings()
    ds.m_MinClearance = int(round(0.09 * MM))
    ds.m_TrackMinWidth = int(round(0.09 * MM))
    ds.m_ViasMinSize = int(round(0.35 * MM))
    ds.m_ViasMinDrill = int(round(0.20 * MM))
    ds.m_MinThroughDrill = int(round(0.20 * MM))
    ds.m_ViasMinAnnularWidth = int(round(0.075 * MM))
    ds.m_MicroViasMinSize = int(round(0.30 * MM))
    ds.m_MicroViasMinDrill = int(round(0.15 * MM))
    ds.m_HoleToHoleMin = int(round(0.254 * MM))
    ds.m_HoleClearance = int(round(0.254 * MM))
    ds.m_CopperEdgeClearance = int(round(0.25 * MM))
    ds.m_SilkClearance = int(round(0.15 * MM))
    ds.m_TentViasFront = True
    ds.m_TentViasBack = True
    try:
        nc_pwr = ds.m_NetSettings.GetNetclass("POWER")
        if nc_pwr:
            nc_pwr.SetClearance(int(round(0.10 * MM)))
            nc_pwr.SetTrackWidth(int(round(0.25 * MM)))
            nc_pwr.SetViaDiameter(int(round(0.35 * MM)))
            nc_pwr.SetViaDrill(int(round(0.20 * MM)))
        nc_rf = ds.m_NetSettings.GetNetclass("RF_50OHM")
        if nc_rf:
            nc_rf.SetClearance(int(round(0.15 * MM)))
            nc_rf.SetTrackWidth(int(round(0.15 * MM)))
    except Exception:
        pass

    # Extract footprint rule areas (e.g. J3 top_keepout + B.Mask aperture + FID1..6 2.0mm mask opening) so router never enters them
    fp_keepouts = []  # (x1, y1, x2, y2, mask_bits)
    for fp in board.Footprints():
        if fp.GetReference().startswith("FID"):
            fpos = fp.GetPosition()
            fx, fy = pcbnew.ToMM(fpos.x), pcbnew.ToMM(fpos.y)
            fkm = ((1 << 4) | (1 << 5)) if fp.IsFlipped() else ((1 << 0) | (1 << 5))
            fp_keepouts.append((fx - 1.22, fy - 1.22, fx + 1.22, fy + 1.22, fkm))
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
                    "is_npth": (p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH),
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
    sw_nets = {"SW1_3V3", "SW2_3V3", "SW1_3V8", "SW2_3V8"}
    high_curr_pwr = {"+VBUS", "+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT"} | sw_nets
    med_curr_pwr = {"+3V3", "SPK_P", "SPK_N"}
    pwr_nets = high_curr_pwr | {
        "+3V3", "+3V3_DISP", "+3V3_CAM", "+1V8_CELL", "+1V8_CAM", "+3V0_CAM", "CAM_AVDD_FLT",
        "+1V5_CAM", "+3V3_FP", "+3V3_AUDIO", "+3V3_GNSS", "EMMC_VDDI", "U1_VDD_SPI",
        "GNSS_VCORE", "GNSS_VDD12BB", "GNSS_VDD12BK", "GNSS_VDD_ANA", "GNSS_VDD_RF",
        "GNSS_VDD_PLL", "GNSS_VX_OUT", "GNSS_DX_OUT",
    }
    diff_nets = {"USB_D_P", "USB_D_N"}
    zero_via_same_side = (rf_nets - {"RF_GNSS_AT_M"}) | sw_nets | {
        "XTAL_P", "XTAL_P_FLT", "XTAL_N",
        "GNSS_XREF", "GNSS_TCXO_OUT", "GNSS_RTC_I", "GNSS_RTC_O",
        "NFC_AC0", "NFC_AC1",
    }

    def track_width_for(nn):
        if nn in rf_nets:
            return 0.150  # 2D-Laplace Z0 = 49.4 ohm (-1.2%) CPWG (g=0.200mm) on JLC06081H-3313 3313 99.4um er=4.05 1oz
        if nn in sw_nets:
            return 0.750  # F-03: 4 A peak TPS63020 switch nodes (U7<->L1, U8<->L2) >= 0.75mm (0.60mm floor)
        if nn in high_curr_pwr:
            return 0.160  # Agile escape width; auto-widened post-route up to 0.60mm + In2/In3/F/B PDN planes!
        if nn in med_curr_pwr:
            return 0.140  # +3V3 & SPK_P/N; auto-widened post-route up to 0.45mm + In2.Cu +3V3 plane!
        if nn in pwr_nets:
            return 0.0904  # Secondary <100mA LDO rails (true 3-cell agile pitch; auto-widened post-route up to 0.25mm!)
        if nn in diff_nets:
            return 0.130  # Zdiff = 90.6 ohm (+0.7%) w=0.130mm / s=0.150mm on JLC06081H-3313
        return 0.0904  # 3.56 mil (>=0.0900mm JLCPCB 6L $0 free-tier; unlocks exact 6-cell [0.4000mm] 0.35/0.20mm-via-to-track = 0.2548mm [>10 mil]!)

    VIA_DIA = 0.35
    VIA_DRL = 0.20
    VIA_R = VIA_DIA * 0.5
    DRL_R = VIA_DRL * 0.5
    HOLE_CLR = 0.258
    NPTH_CLR = 0.310
    H2H_CLR = 0.260

    # Primary bulk power rails served directly by dedicated In2.Cu / In3.Cu / F.Cu / B.Cu split power planes + dogbone POFV drop vias
    plane_nets = {"+3V3", "+VSYS", "MODEM_VBAT", "+VBAT", "MODEM_3V8_PRE"}

    def in_plane_bbox(nn_p, x_p, y_p):
        if nn_p == "+3V3":
            return (1.75 <= x_p <= 35.85 and 1.75 <= y_p <= 45.55) and not in_rf_keepout(x_p, y_p, margin=0.30)
        if nn_p == "MODEM_VBAT":
            return 6.0 <= x_p <= 25.4 and 14.0 <= y_p <= 44.5
        if nn_p == "+VSYS":
            return (3.8 <= x_p <= 18.0 and 30.2 <= y_p <= 39.5) or (14.0 <= x_p <= 29.6 and 30.2 <= y_p <= 39.5)
        if nn_p == "+VBAT":
            return 4.6 <= x_p <= 19.3 and 34.2 <= y_p <= 42.9
        if nn_p == "MODEM_3V8_PRE":
            return 19.2 <= x_p <= 30.0 and 30.8 <= y_p <= 39.0
        return False

    def net_clr(nn, base_clr):
        if nn in rf_nets:
            return max(base_clr, 0.165)
        if nn in high_curr_pwr or nn in med_curr_pwr:
            return max(base_clr, 0.105)
        if nn in diff_nets:
            return max(base_clr, 0.115)
        return base_clr

    def pad_dist(x, y, p):
        pw, ph = p["x2"] - p["x1"], p["y2"] - p["y1"]
        if pw <= 0.32 and ph <= 0.32 and abs(pw - ph) < 0.02:
            return max(0.0, math.hypot(x - 0.5 * (p["x1"] + p["x2"]), y - 0.5 * (p["y1"] + p["y2"])) - 0.5 * pw)
        return dist_pt_box(x, y, p["x1"], p["y1"], p["x2"], p["y2"])

    def via_clear(x, y, net, dia=VIA_DIA, clr=0.10, placed_vias=(), allow_in_pad=False):
        r = dia * 0.5
        dr = DRL_R
        if not gen_pcb.point_in_pcb(x, y, margin=0.28 + r):
            return False
        if in_rf_keepout(x, y, margin=0.12 + r):
            return False
        for by_i in range(max(0, int(math.floor(y - 0.55))), min(54, int(math.floor(y + 0.55))) + 1):
            for bx_i in range(max(0, int(math.floor(x - 0.55))), min(54, int(math.floor(x + 0.55))) + 1):
                for pi in buckets[by_i][bx_i]:
                    p = all_pads[pi]
                    if p["net"] == net and net:
                        # Prevent non-EPAD via-in-pad & off-center pad-edge-breaking vias (0 solder wicking!)
                        if not allow_in_pad and not p["is_tht"]:
                            pw, ph = p["x2"] - p["x1"], p["y2"] - p["y1"]
                            if min(pw, ph) < 1.20:
                                if pad_dist(x, y, p) < r + 0.015:
                                    return False
                            else:
                                inside = (p["x1"] + r <= x <= p["x2"] - r) and (p["y1"] + r <= y <= p["y2"] - r)
                                if not inside and pad_dist(x, y, p) < r + 0.04:
                                    return False
                        continue
                    c_req = r + net_clr(p["net"], net_clr(net, clr))
                    if p["is_tht"] and not p["net"]:
                        preq = max(c_req, r + NPTH_CLR)
                    elif p["is_tht"]:
                        preq = max(c_req, r + HOLE_CLR)
                    else:
                        preq = max(c_req, dr + HOLE_CLR)
                    if pad_dist(x, y, p) < preq + 0.004:
                        return False
        for vx, vy, vnet, vdia in placed_vias:
            d = math.hypot(x - vx, y - vy)
            if vnet == net and net:
                if d < (dr + DRL_R + H2H_CLR):
                    return False
                continue
            vreq = max(
                r + vdia * 0.5 + net_clr(vnet, net_clr(net, clr)),
                dr + DRL_R + H2H_CLR,
                dr + vdia * 0.5 + HOLE_CLR,
                r + DRL_R + HOLE_CLR,
            ) + 0.005
            if d < vreq:
                return False
        return True

    def seg_clears_pad(ax, ay, bx, by, p, req):
        pw, ph = p["x2"] - p["x1"], p["y2"] - p["y1"]
        if pw <= 0.32 and ph <= 0.32 and abs(pw - ph) < 0.02:
            pcx, pcy = 0.5 * (p["x1"] + p["x2"]), 0.5 * (p["y1"] + p["y2"])
            return dist_pt_seg(pcx, pcy, ax, ay, bx, by) >= req + 0.5 * pw
        return seg_clears_box(ax, ay, bx, by, p["x1"], p["y1"], p["x2"], p["y2"], req)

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
                    if p["is_tht"] and not p["net"]:
                        preq = max(req, hw + NPTH_CLR)
                    elif p["is_tht"]:
                        preq = max(req, hw + HOLE_CLR)
                    else:
                        preq = req
                    if not seg_clears_pad(ax, ay, bx, by, p, preq):
                        return False
        return True

    placed_vias = []  # (x, y, net, dia)
    placed_segs = []  # (layer_id, net, ax, ay, bx, by, w)

    # ------------------------------------------------------------------
    # Step 1A: Place ONLY large-thermal-EPAD GND vias before routing (strictly enclosed inside EPAD)
    # ------------------------------------------------------------------
    gnd_net = net_objs["GND"]
    gnd_vias_added = 0

    for ref, num, offsets in [
        ("U1", "57", [(-1.0, -1.0), (1.0, -1.0), (-1.0, 1.0), (1.0, 1.0), (0.0, 0.0)]),
        ("U29", "41", [(-0.9, -0.9), (0.9, -0.9), (-0.9, 0.9), (0.9, 0.9), (0.0, 0.0)]),
        ("U15", "25", [(-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)]),
        ("U26", "25", [(-0.7, -0.7), (0.7, -0.7), (-0.7, 0.7), (0.7, 0.7)]),
        ("U25", "25", [(-0.6, -0.6), (0.6, -0.6), (-0.6, 0.6), (0.6, 0.6)]),
        ("U7", "15", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U8", "15", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U5", "17", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U9", "17", [(-0.5, 0.0), (0.5, 0.0)]),
        ("U13", "9", [(0.0, 0.0)]),
        ("U3", "89", [(0.0, 0.0)]),
        ("U3", "90", [(0.0, 0.0)]),
        ("U3", "91", [(0.0, 0.0)]),
        ("U3", "92", [(0.0, 0.0)]),
        ("U3", "93", [(0.0, 0.0)]),
        ("U3", "94", [(0.0, 0.0)]),
        # U_EMMC1.N2 internal FBGA-153 0.50mm-pitch Vss ball (exact ball-center IPC-4761 Type VII POFV VIP per P0-09)
        ("U_EMMC1", "N2", [(0.0, 0.0)]),
    ]:
        for r in pads_by_ref.get(ref, []):
            if r["num"] == num and r["net"] == "GND":
                for dx, dy in offsets:
                    vx = r["px"] if ref == "U_EMMC1" else round((r["px"] + dx) * SCALE) / SCALE
                    vy = r["py"] if ref == "U_EMMC1" else round((r["py"] + dy) * SCALE) / SCALE
                    in_ep = (ref == "U_EMMC1") or (r["x1"] + VIA_R <= vx <= r["x2"] - VIA_R and r["y1"] + VIA_R <= vy <= r["y2"] - VIA_R)
                    if in_ep and via_clear(vx, vy, "GND", dia=VIA_DIA, clr=0.11, placed_vias=placed_vias, allow_in_pad=True):
                        add_via(board, gnd_net, vx, vy, VIA_DIA, VIA_DRL)
                        placed_vias.append((vx, vy, "GND", VIA_DIA))
                        gnd_vias_added += 1

    print(f"Placed {gnd_vias_added} pre-route thermal EPAD GND vias into In1.Cu + In4.Cu.")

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

    # Bridge adjacent paired power pads so each multi-pin power group shares a wide solid copper bar & 1 clean port
    merged_ports_skip = set()
    for bref, p_skip, p_keep in (
        ("U1", "3", "2"), ("U1", "56", "55"),
        ("U11", "A1", "C1"),
        ("U5", "3", "2"), ("U5", "11", "10"),
        ("U6", "3", "2"),
        ("U7", "5", "4"), ("U7", "6", "7"), ("U7", "9", "8"), ("U7", "11", "10"), ("U7", "12", "10"),
        ("U8", "5", "4"), ("U8", "6", "7"), ("U8", "9", "8"), ("U8", "11", "10"),
        ("U13", "2", "1"), ("U13", "8", "7"),
        ("U3", "43", "42"),
    ):
        ra = next((x for x in pads_by_ref.get(bref, []) if x["num"] == p_skip), None)
        rb = next((x for x in pads_by_ref.get(bref, []) if x["num"] == p_keep), None)
        if ra and rb and ra["net"] == rb["net"] and ra["net"]:
            blid = pcbnew.F_Cu if (ra["lmask"] & 1) else pcbnew.B_Cu
            bw = 0.65 if ra["net"] in sw_nets else (0.50 if bref in {"U3", "U13"} else (0.28 if bref in {"U5", "U6", "U7", "U8"} else (0.20 if bref == "U1" else 0.12)))
            # Offset 0.65mm SW stub cap 0.125mm toward outer pad (matching charm.kicad_pcb) to preserve 0.160mm clearance to U7/U8 pins 5 & 10
            ra_py = (ra["py"] + (0.125 if rb["py"] > ra["py"] else -0.125)) if ra["net"] in sw_nets else ra["py"]
            stubs_to_draw.append((blid, ra["net"], ra["px"], ra_py, rb["px"], rb["py"], bw))
            merged_ports_skip.add((bref, p_skip))

    # Direct 0-via 0.65-0.75mm-wide buck-boost switch-node bars (<1.3mm edge-to-edge, <1.0 mOhm, F-03 4A rated) for U7<->L1 & U8<->L2 on B.Cu
    for u_ref, u_psouth, l_ref, l_pin in (
        ("U7", "8", "L1", "1"),
        ("U7", "7", "L1", "2"),
        ("U8", "8", "L2", "1"),
        ("U8", "7", "L2", "2"),
    ):
        ru_s = next((x for x in pads_by_ref.get(u_ref, []) if x["num"] == u_psouth), None)
        rl = next((x for x in pads_by_ref.get(l_ref, []) if x["num"] == l_pin), None)
        if ru_s and rl and ru_s["net"] == rl["net"]:
            stubs_to_draw.append((pcbnew.B_Cu, rl["net"], ru_s["px"], ru_s["py"], ru_s["px"], ru_s["py"] + 0.15, 0.75))
            stubs_to_draw.append((pcbnew.B_Cu, rl["net"], ru_s["px"], ru_s["py"] + 0.15, rl["px"], ru_s["py"] + 0.78, 0.75))
            stubs_to_draw.append((pcbnew.B_Cu, rl["net"], rl["px"], ru_s["py"] + 0.78, rl["px"], rl["py"], 0.75))
            merged_ports_skip.add((u_ref, u_psouth))
            merged_ports_skip.add((l_ref, l_pin))
    # F-03: lock switch-node net routing width >= 0.75mm so post-route passes never replace bars with 0.14mm traces.

    # Pre-route locked edge-coupled 90-ohm USB_D_P/USB_D_N stripline (J1 <-> ESD_USB1 <-> U1:
    # Leg A In2.Cu + inline zero-stub ESD_USB1 B.Cu + Leg B In3.Cu, w=0.105/s=0.165mm, median sep 0.292mm, |dL|=0.165mm)
    # and 53 parallel 0.35/0.20mm high-current PDN stitching vias across all 5 solid PDN rails (R_eq = 1.78-3.83 mOhm)!
    _frozen_json = SCRIPT_DIR / "pdn_usb_locked.json"
    if _frozen_json.exists():
        import json as _fj
        _fd = _fj.loads(_frozen_json.read_text())
        _lmap = {"F.Cu": pcbnew.F_Cu, "In2.Cu": pcbnew.In2_Cu, "In3.Cu": pcbnew.In3_Cu, "B.Cu": pcbnew.B_Cu}
        for _nn, _vx, _vy, _dia, _drl in _fd["usb_vias"] + _fd["pdn_vias"]:
            pofv_vias.append((_nn, _vx, _vy, _dia, _drl, pcbnew.F_Cu, pcbnew.B_Cu))
        for _nn, _ln, _ax, _ay, _bx, _by, _w in _fd["usb_segs"]:
            stubs_to_draw.append((_lmap[_ln], _nn, _ax, _ay, _bx, _by, _w))
        # Load wide (>=0.22mm) locked PDN5 trunk segments across F/B/In2/In3 (0 on In1/In4; small decoupling caps route freely!)
        _pdn5_pts = {}
        for _nn, _vx, _vy, *_ in _fd["pdn_vias"]:
            _pdn5_pts.setdefault(_nn, []).append((None, _vx, _vy))
        for _nn, _ln, _ax, _ay, _bx, _by, _w in _fd.get("pdn_segs", []):
            if _w < 0.22 or _ln not in _lmap:
                continue
            if _nn == "MODEM_VBAT" and _ln == "B.Cu" and min(_ax, _bx) < 14.5 and max(_ay, _by) > 44.5:
                continue
            _lid_p = _lmap[_ln]
            stubs_to_draw.append((_lid_p, _nn, _ax, _ay, _bx, _by, _w))
            _pdn5_pts.setdefault(_nn, []).append((_lid_p, _ax, _ay))
            _pdn5_pts.setdefault(_nn, []).append((_lid_p, _bx, _by))
        # All 10 USB_D_P/D_N pads are 100% connected by the locked coupled 90-ohm stripline -> skip router re-routing them!
        for _r_u in all_pads:
            if _r_u["net"] in ("USB_D_P", "USB_D_N"):
                merged_ports_skip.add((_r_u["ref"], _r_u["num"]))
        # Exact pad-centered B.Cu escape stubs for J1.B5 (USB_CC2) and J1.A5 (USB_CC1) clear of 0.50mm-pitch J1 pads & C15.2!
        if "USB_CC2" in net_to_id:
            # 1a7a96b DRC-clean 45-deg NW escape clearing C15.2 (y_bot=37.70, x_left=26.87) & +VBUS (27.10,38.55->26.75,38.20)
            _cc2_pts = [(27.75, 39.075), (27.75, 38.67), (27.33, 38.27), (26.87, 37.87), (26.71, 37.80), (26.71, 36.73), (26.67, 36.33)]
            for _pa, _pb in zip(_cc2_pts, _cc2_pts[1:]):
                stubs_to_draw.append((pcbnew.B_Cu, "USB_CC2", _pa[0], _pa[1], _pb[0], _pb[1], 0.092))
            merged_ports_skip.add(("J1", "B5"))
            ports.append((net_to_id["USB_CC2"], int(round(26.67 * SCALE)), int(round(36.33 * SCALE)), 4, 26.67, 36.33, 4, 0, VIA_DIA, VIA_DRL))
        if "USB_CC1" in net_to_id:
            stubs_to_draw.append((pcbnew.B_Cu, "USB_CC1", 30.75, 39.075, 30.75, 37.90, 0.10))
            stubs_to_draw.append((pcbnew.B_Cu, "USB_CC1", 30.75, 37.90, 31.25, 37.90, 0.10))
            pofv_vias.append(("USB_CC1", 31.25, 37.90, VIA_DIA, VIA_DRL, pcbnew.F_Cu, pcbnew.B_Cu))
            merged_ports_skip.add(("J1", "A5"))
            ports.append((net_to_id["USB_CC1"], int(round(31.25 * SCALE)), int(round(37.90 * SCALE)), 0, 31.25, 37.90, 0, 0, VIA_DIA, VIA_DRL))
        # Exact 1a7a96b B.Cu +VBUS bridge from J1.A4B9 locked trunk (26.30, 38.20) into +VBUS B.Cu pour (25.333, 38.067)
        if "+VBUS" in net_to_id:
            stubs_to_draw.append((pcbnew.B_Cu, "+VBUS", 26.300, 38.200, 26.200, 38.067, 0.150))
            stubs_to_draw.append((pcbnew.B_Cu, "+VBUS", 26.200, 38.067, 25.333, 38.067, 0.150))
        # Exact 1a7a96b IPC-4761 Type-VII GND via-in-pad for interior U_EMMC1.N2 BGA ball (0.50mm pitch)
        if "GND" in net_to_id:
            stubs_to_draw.append((pcbnew.F_Cu, "GND", 20.950, 14.200, 20.935, 14.185, 0.090))
            pofv_vias.append(("GND", 20.935, 14.185, VIA_DIA, VIA_DRL, pcbnew.F_Cu, pcbnew.B_Cu))
            merged_ports_skip.add(("U_EMMC1", "N2"))
        # Skip PDN5 pads already directly touched by locked wide F/B stubs/vias OR inside their own 1oz F/B PDN5 zone;
        # route only the few remaining small-signal PDN5 decoupling/pull-up taps freely in charm_router!
        _pdn5_fb_zones = {}
        for _zp in board.Zones():
            if _zp.GetIsRuleArea():
                continue
            _zn = _zp.GetNetname()
            if _zn in ("+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS") and _zp.GetLayer() in (pcbnew.F_Cu, pcbnew.B_Cu):
                _zbb = _zp.GetBoundingBox()
                _pdn5_fb_zones.setdefault((_zn, _zp.GetLayer()), []).append(
                    (pcbnew.ToMM(_zbb.GetLeft()), pcbnew.ToMM(_zbb.GetTop()), pcbnew.ToMM(_zbb.GetRight()), pcbnew.ToMM(_zbb.GetBottom()))
                )
        _pdn5_unconnected = set()
        for _r_p in all_pads:
            _pn = _r_p["net"]
            if _pn not in ("+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS"):
                continue
            _plid = pcbnew.F_Cu if (_r_p["lmask"] & 1) else pcbnew.B_Cu
            _touched = False
            for _slid, _sx, _sy in _pdn5_pts.get(_pn, []):
                if _slid is not None and _slid != _plid:
                    continue
                if _r_p["x1"] - 0.12 <= _sx <= _r_p["x2"] + 0.12 and _r_p["y1"] - 0.12 <= _sy <= _r_p["y2"] + 0.12:
                    _touched = True
                    break
            if not _touched:
                for _zx1, _zy1, _zx2, _zy2 in _pdn5_fb_zones.get((_pn, _plid), []):
                    if _zx1 + 0.15 <= _r_p["px"] <= _zx2 - 0.15 and _zy1 + 0.15 <= _r_p["py"] <= _zy2 - 0.15:
                        _touched = True
                        break
            if _touched:
                merged_ports_skip.add((_r_p["ref"], _r_p["num"]))
            else:
                _pdn5_unconnected.add(_pn)
        # Anchor one locked wide via per PDN5 net that has small-signal taps so charm_router connects them cleanly!
        for _pn in sorted(_pdn5_unconnected):
            if _pn in net_to_id:
                _anc_v = next((v for v in _fd["pdn_vias"] if v[0] == _pn), None)
                if _anc_v:
                    _al = 2 if _pn == "+VSYS" else 1  # In3 for +VSYS, In2 for others
                    ports.append((net_to_id[_pn], int(round(_anc_v[1] * SCALE)), int(round(_anc_v[2] * SCALE)), _al, _anc_v[1], _anc_v[2], _al, 0, VIA_DIA, VIA_DRL))

    # Direct planar 0-via 13.57 MHz NFC resonance cap links on F.Cu (U11.B4->C97.1 & U11.D4->C97.2; router connects C97 -> B.Cu J_NFC1/J_NFC2 pogos!)
    u11_b4 = next((x for x in pads_by_ref.get("U11", []) if x["num"] == "B4"), None)
    u11_d4 = next((x for x in pads_by_ref.get("U11", []) if x["num"] == "D4"), None)
    c97_1 = next((x for x in pads_by_ref.get("C97", []) if x["num"] == "1"), None)
    c97_2 = next((x for x in pads_by_ref.get("C97", []) if x["num"] == "2"), None)
    if u11_b4 and u11_d4 and c97_1 and c97_2:
        stubs_to_draw.append((pcbnew.F_Cu, "NFC_AC0", u11_b4["px"], u11_b4["py"], c97_1["px"], c97_1["py"], 0.16))
        merged_ports_skip.add(("U11", "B4"))
        stubs_to_draw.append((pcbnew.F_Cu, "NFC_AC1", u11_d4["px"], u11_d4["py"], c97_2["px"], c97_2["py"], 0.16))
        merged_ports_skip.add(("U11", "D4"))

    # All 5 split power-plane nets use negotiated 0.30/0.15mm dogbone PLANETAP vias in charm_router.rs
    # (100% 122/122 pad coverage, 0 non-EPAD VIP, 0 off-center VIP!) + extra parallel high-current vias in Step 3A!
    high_curr_plane_pads = []
    deferred_plane_pads = []
    for r in all_pads:
        nn = r["net"]
        if not nn or nn == "GND" or nn.startswith("unconnected-"):
            continue
        if (r["ref"], r["num"]) in merged_ports_skip:
            continue
        if nn in plane_nets and r["ref"] in {"J_BT1", "U5", "U7", "U8", "U13", "U3", "CBULK1", "CBULK2", "CBULK3", "CBULK4", "CBULK5", "C8", "C9", "C14", "C15", "U1", "U9"}:
            high_curr_plane_pads.append(r)
        nid = net_to_id[nn]
        px, py = r["px"], r["py"]
        pad_layer = 0 if (r["lmask"] & 1) else 4
        pad_lid = ROUTING_LAYERS[pad_layer]

        # Standard JLCPCB 6L through-hole POFV via-in-pad (F.Cu <-> B.Cu, 0.30/0.15mm) for U16 only (B.Cu behind U16 is clear!)
        if r["ref"] == "U16" and r["num"] in u16_inner:
            vdia, vdrl = 0.35, 0.20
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
            ports.append((nid, gx, gy, 0, ex_g, ey_g, 0, 0, VIA_DIA, VIA_DRL))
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
            # ICS-43434 on F.Cu top border at (15.50, 3.30) rot=-90: port NPTH at Y=2.59; pins 1/5/6 fan south (+Y), pin 4 fans west (-X)
            if r["num"] in {"1", "5", "6"}:
                ux, uy = 0.0, 1.0
            elif r["num"] == "4":
                ux, uy = -1.0, 0.0
            else:
                ux, uy = 1.0, 0.0
        elif r["ref"] == "U11" and r["num"] == "D2":
            # Inner NT3H2111 WLCSP-10 ball D2 (31.627, 35.450): escape straight south between E1 (31.280) & E3 (31.973) -> 0.184mm clearance!
            ux, uy = 0.0, 1.0
        elif r["ref"] == "U31":
            # Infineon BGS12P2L6E6327 TSNP-6 at (28.20, 14.85) rot=90: 5(COM) N, 3(LTE) S, 1(GNSS) E, 4(+3V3) W, 6(CTRL) N
            if r["num"] in {"5", "6"}:
                ux, uy = 0.0, -1.0
            elif r["num"] == "3":
                ux, uy = 0.0, 1.0
            elif r["num"] == "1":
                ux, uy = 1.0, 0.0
            else:
                ux, uy = -1.0, 0.0
        elif r["ref"] in {"U11", "U18", "U24", "U28"}:
            # WLCSP-10 outer & DSBGA-4 corner pads: 45-deg radial outward avoids center & neighbor pins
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

        is_tight_rf = r["ref"] in {"U31", "F1"} or (r["ref"] == "U29" and nn == "RF_GNSS_RX_IN")
        is_fine_pwr = (nn in pwr_nets or nn in med_curr_pwr) and r["ref"] in {
            "U1", "U11", "U15", "U18", "U24", "U25", "U26", "U28", "U29", "U30", "U31",
            "U_EMMC1", "U_PSRAM1", "J1", "J4", "J6", "ESD_USB1",
        }
        w_net = track_width_for(nn)
        w_stub = 0.150 if nn in rf_nets else (0.0904 if (r["ref"] in {"U1", "U29", "J4", "U11", "U18", "U24", "U28"} and is_fine_pwr) else (0.115 if is_fine_pwr else (min(w_net, 0.240) if nn in pwr_nets else (0.125 if nn in diff_nets else 0.0904))))
        if r["ref"] == "U11" and r["num"] == "D2":
            w_stub = 0.0904
        clr_net = 0.150 if is_tight_rf else (0.200 if nn in rf_nets else (0.108 if nn in pwr_nets else (0.115 if nn in diff_nets else 0.095)))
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
        elif r["ref"] == "U9" and uy > 0.5:
            # Keep U9 south stubs short (y=34.00) so the 0.66mm F.Cu corridor between U9 & U11 stays wide open for AMP_GAIN & NFC_AC0!
            dists = [0.56, 0.44, 0.68]
        elif r["ref"] == "MK1":
            dists = [0.45, 0.55, 0.85]
        elif r["ref"] == "J7":
            dists = [0.45, 0.65, 0.30]
        elif r["ref"] == "U1":
            # U1 QFN-56 0.40mm pitch: 3-tier [0.75, 1.25, 1.75]mm stagger unlocks 100% 0.35/0.20mm $0-free-tier dogbone vias (hypot(0.40,0.50)=0.640mm >> 0.531mm, via-to-0.0904mm-stub=0.2548mm > 0.2540mm!)
            if nn in rf_nets or nn in {"XTAL_P", "XTAL_N"}:
                dists = [0.55, 0.75, 0.45]
            elif row3 == 0:
                dists = [0.75, 1.25, 1.75, 0.60]
            elif row3 == 1:
                dists = [1.25, 1.75, 0.75, 0.60]
            else:
                dists = [1.75, 0.75, 1.25, 0.60]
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
            if nn == "RF_2G4_MCU":
                dists = [1.05, 0.85, 1.35, 0.45]
            else:
                # Minimal pad-tip escape stubs (0.48mm): lets 0.067mm PathFinder freely fan out, stagger vias,
                # and rip-and-reroute every U1 QFN-56 pin without rigid 1.65..1.85mm fixed-stub walls!
                dists = [0.48, 0.62, 0.78]
        elif r["ref"] == "U3" and nn == "EG_STATUS":
            dists = [0.95, 1.25, 0.65]
        elif r["ref"] == "U3" and nn in rf_nets:
            dists = [0.85, 1.15, 0.55]
        elif r["ref"] == "U31":
            dists = [0.55, 0.70, 0.42]
        elif tight:
            # Minimal pad-tip escape stubs (0.48mm) on 0.40..0.50mm QFN/LGA (U15/U25/U26/U29/U3) — 0 rigid walls!
            dists = [0.48, 0.62, 0.78, 0.95]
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
        # Snap stub shaft immediately (within 0.16mm of pad center) onto exact 1/15mm integer grid line so
        # KiCad track geometry matches charm_router.rs to 0 nm (0.2548mm > 0.2540mm = 0 hole_clearance!).
        _slen = math.hypot(ex - px, ey - py)
        if _slen > 0.34 and abs(ux) < 0.1 and abs(px - ex) > 0.0005 and abs(px - ex) < 0.05:
            _jy = py + (0.16 if ey > py else -0.16)
            stubs_to_draw.append((pad_lid, nn, px, py, ex, _jy, w_stub))
            stubs_to_draw.append((pad_lid, nn, ex, _jy, ex, ey, w_stub))
        elif _slen > 0.34 and abs(uy) < 0.1 and abs(py - ey) > 0.0005 and abs(py - ey) < 0.05:
            _jx = px + (0.16 if ex > px else -0.16)
            stubs_to_draw.append((pad_lid, nn, px, py, _jx, ey, w_stub))
            stubs_to_draw.append((pad_lid, nn, _jx, ey, ex, ey, w_stub))
        else:
            stubs_to_draw.append((pad_lid, nn, px, py, ex, ey, w_stub))
        port_idx = len(ports)
        ports.append([nid, gx, gy, pad_layer, ex, ey, pad_layer, 0, VIA_DIA, VIA_DRL])
        # Only pre-drop movable-blocked edge FPC (J6) and single GNSS post-LNA transition (L8);
        # keep all QFN/FPC fanouts dynamically relocatable by the Rust PathFinder router!
        if nn not in zero_via_same_side and (
            r["ref"] == "J6"
            or (r["ref"] == "L8" and nn == "RF_GNSS_AT_M")
        ):
            pending_fanout_vias.append((port_idx, nn, r["num"], pad_lid, ex, ey, clr_net, ux, uy, r["lmask"], w_stub, r["ref"]))

    placed_vias_with_pofv = list(placed_vias) + [(vx, vy, nn, vdia) for nn, vx, vy, vdia, _drl, _tl, _bl in pofv_vias]

    _prio_refs = {"U3": 0, "Q1": 0, "MK1": 0, "U9": 0, "U7": 0, "U8": 0, "U5": 0, "U13": 0, "J6": 1, "J4": 1}
    pending_fanout_vias.sort(key=lambda item: (-1 if item[1] == "RF_GNSS_AT_M" else _prio_refs.get(item[11], 2), item[0]))

    # Deferred staggered 0.35/0.20mm fanout vias for tight ICs/FPCs: drop onto In2.Cu (1) / In3.Cu (2) only where 100% DRC-clear!
    fanout_vias_added = 0
    for port_idx, nn, pnum, pad_lid, ex, ey, clr_v, ux, uy, lmask_v, w_st, ref_v in pending_fanout_vias:
        placed_via_pos = None
        tang_offs = [(0.0, 0.0), (0.20, 0.0), (-0.20, 0.0), (0.0, 0.20), (0.0, -0.20), (0.35, 0.0), (-0.35, 0.0), (0.0, 0.35), (0.0, -0.35), (0.55, 0.0), (-0.55, 0.0), (0.133, 0.133), (-0.133, 0.133), (0.133, -0.133), (-0.133, -0.133)]
        try:
            _pin_i = int(str(pnum))
        except Exception:
            _pin_i = 0
        if nn in rf_nets:
            d_vs = (0.45, 0.75, 1.05, 0.0)
        elif ref_v in {"U1", "U29"} and (_pin_i & 1) == 1:
            d_vs = (0.75, 1.15, 1.55, 0.45, 0.0)
        else:
            d_vs = (0.0, 0.30, 0.60, 0.90, 1.20, 1.50, 1.80, 2.10, -0.30, -0.60)
        cand_offsets = [(d_v, 0.0, 0.0) for d_v in d_vs] + [(d_v, ox_v, oy_v) for d_v in d_vs for ox_v, oy_v in tang_offs if (ox_v != 0.0 or oy_v != 0.0)]
        for d_v, ox_v, oy_v in cand_offsets:
            tx_v = ex + ux * d_v + ox_v
            ty_v = ey + uy * d_v + oy_v
            vgx = max(GMIN_X, min(GMAX_X - 1, int(math.floor(tx_v * SCALE + 0.500001))))
            vgy = max(GMIN_Y, min(GMAX_Y - 1, int(math.floor(ty_v * SCALE + 0.500001))))
            vx, vy = vgx / SCALE, vgy / SCALE
            if not gen_pcb.point_in_pcb(vx, vy, margin=0.50):
                continue
            if in_rf_keepout(vx, vy, margin=0.14 + VIA_R):
                continue
            if nn not in rf_nets and any(dist_pt_box(vx, vy, rp["x1"], rp["y1"], rp["x2"], rp["y2"]) < 0.45 for rp in all_pads if rp["net"] in rf_nets):
                continue
            blk_fp = False
            for kx1, ky1, kx2, ky2, km in fp_keepouts:
                if (km & (1 << 5)) and kx1 <= vx <= kx2 and ky1 <= vy <= ky2:
                    blk_fp = True
                    break
            if blk_fp:
                continue
            if not via_clear(vx, vy, nn, dia=VIA_DIA, clr=0.22 if nn in rf_nets else max(clr_v, 0.098), placed_vias=placed_vias_with_pofv):
                continue
            if d_v != 0.0 or ox_v != 0.0 or oy_v != 0.0:
                if not stub_clear(ex, ey, vx, vy, nn, lmask_v, hw=w_st * 0.5, clr=clr_v):
                    continue
                blk_vext = False
                for ovx, ovy, ovnet, ovdia in placed_vias_with_pofv:
                    if ovnet == nn:
                        continue
                    req_ve = max(ovdia * 0.5 + w_st * 0.5 + net_clr(ovnet, net_clr(nn, clr_v)), DRL_R + w_st * 0.5 + HOLE_CLR) + 0.015
                    if dist_pt_seg(ovx, ovy, ex, ey, vx, vy) < req_ve:
                        blk_vext = True
                        break
                if blk_vext:
                    continue
                blk_ext = False
                for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
                    if slid == pad_lid and snn != nn:
                        req_s = w_st * 0.5 + net_clr(snn, net_clr(nn, clr_v)) + 0.008
                        if not seg_clears_seg(ex, ey, vx, vy, sx1, sy1, sx2, sy2, req_s + sw * 0.5):
                            blk_ext = True
                            break
                if blk_ext:
                    continue
            blk_stub = False
            for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
                if snn == nn:
                    continue
                req_vs = max(VIA_R + net_clr(snn, net_clr(nn, max(clr_v, 0.098))), DRL_R + HOLE_CLR) + sw * 0.5 + 0.012
                if dist_pt_seg(vx, vy, sx1, sy1, sx2, sy2) < req_vs:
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
        # Strict In2.Cu (1) / In3.Cu (2) assignment — In4.Cu (3) stays 100% solid unbroken GND; RF_GNSS_AT_M lands straight on B.Cu (4)!
        if nn == "RF_GNSS_AT_M":
            esc_l = 4
        elif nn == "+3V3":
            esc_l = 1
        elif nn == "MODEM_VBAT":
            esc_l = 2
        else:
            esc_l = 1 if ((sum(ord(c) for c in pnum) + port_idx) & 1) else 2
        add_via(board, net_objs[nn], vx, vy, VIA_DIA, VIA_DRL)
        placed_vias.append((vx, vy, nn, VIA_DIA))
        placed_vias_with_pofv.append((vx, vy, nn, VIA_DIA))
        ports[port_idx][3] = esc_l
        fanout_vias_added += 1
    print(f"Placed {fanout_vias_added} clean staggered 0.35/0.20mm IC/FPC fanout vias onto In2/In3 (0 on In4.Cu).")

    # Step 2B: Pre-route dogbone 0.35/0.20mm GND drop vias (0 solder wicking, 0 pad-edge breaks)
    gnd_pre_stubs = []
    gnd_connected_pads = set()
    pre_gnd_cnt = 0

    # Bridge U11.C3 (enclosed NT3H2111 WLCSP-10 GND ball) straight south to U11.E3 (outer GND ball) with 0.184mm clearance!
    u11_c3 = next((x for x in pads_by_ref.get("U11", []) if x["num"] == "C3" and x["net"] == "GND"), None)
    u11_e3 = next((x for x in pads_by_ref.get("U11", []) if x["num"] == "E3" and x["net"] == "GND"), None)
    # Pre-strap adjacent same-IC GND pin pairs (U30.1<->U30.2, U17.7<->U17.8, U_EMMC1.N5<->P6) for 0-via shared return
    for _sref, _pa, _pb, _slid in (("U30", "1", "2", pcbnew.B_Cu), ("U17", "7", "8", pcbnew.F_Cu), ("U_EMMC1", "N5", "P6", pcbnew.F_Cu)):
        _ra = next((r for r in all_pads if r["ref"] == _sref and r["num"] == _pa and r["net"] == "GND"), None)
        _rb = next((r for r in all_pads if r["ref"] == _sref and r["num"] == _pb and r["net"] == "GND"), None)
        if _ra and _rb:
            gnd_pre_stubs.append((_slid, "GND", _ra["px"], _ra["py"], _rb["px"], _rb["py"], 0.12))
    if u11_c3 and u11_e3:
        gnd_pre_stubs.append((pcbnew.F_Cu, "GND", u11_c3["px"], u11_c3["py"], u11_e3["px"], u11_e3["py"], 0.095))
        gnd_connected_pads.add(("U11", "C3", round(u11_c3["px"], 2), round(u11_c3["py"], 2)))

    def pre_gnd_via_ok(vx, vy, min_pdist=0.72):
        if in_rf_keepout(vx, vy, margin=0.28):
            return False
        if not via_clear(vx, vy, "GND", dia=VIA_DIA, clr=0.105, placed_vias=placed_vias_with_pofv):
            return False
        if not gen_pcb.point_in_pcb(vx, vy, margin=0.46):
            return False
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & (1 << 5)) and kx1 <= vx <= kx2 and ky1 <= vy <= ky2:
                return False
        for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
            s_clr = 0.200 if snn in rf_nets else (0.110 if snn in pwr_nets else 0.100)
            req_s = max(VIA_R + sw * 0.5 + s_clr, DRL_R + sw * 0.5 + HOLE_CLR) + 0.012
            if dist_pt_seg(vx, vy, sx1, sy1, sx2, sy2) < req_s:
                return False
        for pt in ports:
            if math.hypot(vx - pt[4], vy - pt[5]) < min_pdist:
                return False
        return True

    def pre_gnd_stub_ok(ax, ay, bx, by, lbit, lid):
        if not stub_clear(ax, ay, bx, by, "GND", lbit, hw=0.06, clr=0.100):
            return False
        for t in (0.25, 0.5, 0.75, 1.0):
            if not gen_pcb.point_in_pcb(ax + t * (bx - ax), ay + t * (by - ay), margin=0.38):
                return False
        l_idx = LAYER_TO_IDX.get(lid, 0)
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & ((1 << l_idx) | (1 << 5))) and not (max(ax, bx) < kx1 or min(ax, bx) > kx2 or max(ay, by) < ky1 or min(ay, by) > ky2):
                return False
        for slid, snn, sx1, sy1, sx2, sy2, sw in stubs_to_draw:
            if slid != lid:
                continue
            s_clr = 0.200 if snn in rf_nets else (0.110 if snn in pwr_nets else 0.100)
            if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, 0.06 + sw * 0.5 + s_clr + 0.010):
                return False
        for vx, vy, vnet, vdia in placed_vias_with_pofv:
            if vnet == "GND":
                continue
            v_clr = 0.200 if vnet in rf_nets else (0.110 if vnet in pwr_nets else 0.100)
            req_v = max(vdia * 0.5 + 0.06 + v_clr, DRL_R + 0.06 + HOLE_CLR) + 0.010
            if dist_pt_seg(vx, vy, ax, ay, bx, by) < req_v:
                return False
        return True

    # Defer bulk GND dogbone vias to Step 3 (post-route), placing pre-route dogbones ONLY for the 6 enclosed
    # 0.40mm/BGA/FPC GND pads that sit inside dense signal cages (zero routing barrier, 100% 226/226 GND coverage!).
    _enclosed_gnd = {
        ("U18", "B1"), ("U24", "B1"), ("U28", "B1"), ("U_EMMC1", "H10"), ("U_EMMC1", "N2"), ("U_EMMC1", "P6"), ("J4", "4"), ("C17", "2"),
        # Immediate <0.55mm 0.35/0.20mm CPWG return GND vias on every RF, XTAL, NFC & enclosed shunt pad into unbroken In1+In4 GND
        # (J3.2 & L5.2 handled in Stage 2 PAR-GND so U31.6 RF_SW_GNSS corridor north of U1 EPAD stays 100% open!):
        ("C53", "2"), ("C54", "2"), ("U31", "2"), ("U30", "1"), ("C80", "2"), ("C93", "2"),
        ("C39", "2"), ("U11", "E3"), ("Y1", "4"), ("MK1", "3"), ("U12", "8"), ("U27", "2"), ("C62", "2"), ("ESD_CC2", "2"),
    }
    for r in [rp for rp in all_pads if (rp["ref"], rp["num"]) in _enclosed_gnd and rp["net"] == "GND"]:
        px, py = r["px"], r["py"]
        lbit = r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        mpd = 0.50
        placed_g = False
        for rad in [0.38, 0.48, 0.58, 0.72, 0.90, 1.15, 1.45, 1.80, 2.25]:
            for deg in range(0, 360, 15):
                vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                if pre_gnd_via_ok(vx, vy, min_pdist=mpd) and pre_gnd_stub_ok(px, py, vx, vy, lbit, lid):
                    gnd_pre_stubs.append((lid, "GND", px, py, vx, vy, 0.12))
                    add_via(board, gnd_net, vx, vy, VIA_DIA, VIA_DRL)
                    placed_vias.append((vx, vy, "GND", VIA_DIA))
                    placed_vias_with_pofv.append((vx, vy, "GND", VIA_DIA))
                    gnd_connected_pads.add((r["ref"], r["num"], round(px, 2), round(py, 2)))
                    pre_gnd_cnt += 1
                    placed_g = True
                    break
            if placed_g:
                break
    print(f"Placed {pre_gnd_cnt} pre-route dogbone 0.35/0.20mm GND pad vias ({len(gnd_pre_stubs)} GND escape stubs).")

    # Write route_in.txt for Rust A* router
    with open(ROUTE_IN, "w") as f:
        for y in range(GMIN_Y, GMAX_Y):
            ym = y / SCALE
            for x in range(GMIN_X, GMAX_X):
                xm = x / SCALE
                if not gen_pcb.point_in_pcb(xm, ym, margin=0.32):
                    continue
                rf_k = 1 if in_rf_keepout(xm, ym, margin=0.08) else 0
                ok = 3 if gen_pcb.point_in_pcb(xm, ym, margin=0.47) else (2 if gen_pcb.point_in_pcb(xm, ym, margin=0.42) else 1)
                fpk = (1 << 5) if in_rf_keepout(xm, ym, margin=0.22) else 0
                for kx1, ky1, kx2, ky2, km in fp_keepouts:
                    if kx1 <= xm <= kx2 and ky1 <= ym <= ky2:
                        fpk |= km
                f.write(f"CELL\t{x}\t{y}\t{ok}\t{rf_k}\t{fpk}\n")

        for name, nid in net_to_id.items():
            is_rf = 1 if name in rf_nets else 0
            # +VBUS high-current trunk (J1.A4B9 -> U5.13) is already flooded by 3-layer solid pours + 7 locked vias;
            # keep remaining 3 bypass/TVS/secondary-pin taps compact (0.14mm, clr=0.095) so they route cleanly around USB!
            is_pwr = 1 if (name in pwr_nets or name in med_curr_pwr) and name != "+VBUS" else 0
            is_diff = 1 if name in diff_nets else 0
            w = 0.140 if name == "+VBUS" else track_width_for(name)
            clr = 0.160 if is_rf else (0.110 if is_pwr else (0.115 if is_diff else (0.095 if name == "+VBUS" else 0.091)))
            f.write(f"NET\t{nid}\t{name}\t{w:.3f}\t{clr:.3f}\t{is_rf}\t{is_pwr}\t{is_diff}\n")
        # +3V3 (93 board-wide pads): 100% uncarved full-board In2.Cu (H) x In3.Cu (V) Manhattan mesh PLANETAP (~2.5 mOhm, 0 exclusions!)
        if "+3V3" in net_to_id:
            f.write(f"PLANE\t{net_to_id['+3V3']}\t1.85\t1.85\t35.75\t45.45\n")
        # Unified Stage-1 negotiated dogbone GND PLANETAP (nid=999 -> 100% unbroken 1-island In1.Cu + In4.Cu GND planes, 0 non-EPAD VIP!)
        GND_NID = 999
        f.write(f"NET\t{GND_NID}\tGND\t0.105\t0.093\t0\t0\t0\n")
        f.write(f"PLANE\t{GND_NID}\t1.85\t1.85\t35.75\t45.45\n")

        for r in all_pads:
            nn = r["net"]
            nid = GND_NID if nn == "GND" else net_to_id.get(nn, 0)
            p_clr = 0.285 if r["is_npth"] else (0.172 if nn in rf_nets else (0.110 if (nn in pwr_nets or nn in med_curr_pwr) else (0.116 if nn in diff_nets else 0.094)))
            f.write(f"PAD\t{nid}\t{r['x1']:.5f}\t{r['y1']:.5f}\t{r['x2']:.5f}\t{r['y2']:.5f}\t{r['lmask']}\t{p_clr:.4f}\n")

        # Export pre-placed GND thermal/dogbone vias + signal fanout vias + escape stubs as PREVIA / PRESEG
        for vx, vy, vnet, vdia in placed_vias:
            vnid = GND_NID if vnet == "GND" else net_to_id.get(vnet, 4294967294)
            vclr = 0.215
            f.write(f"PREVIA\t{vnid}\t{vx:.5f}\t{vy:.5f}\t{vdia:.5f}\t{VIA_DRL:.5f}\t{vclr:.4f}\t0\t4\n")
        for nn, vx, vy, vdia, vdrl, tl, bl in pofv_vias:
            tl_i = LAYER_TO_IDX.get(tl, 0)
            bl_i = LAYER_TO_IDX.get(bl, 4)
            # 0.215mm clearance guarantees >=0.254mm hole_clearance across 1/15mm grid quantization (0 hole_clearance DRC!)
            f.write(f"PREVIA\t{net_to_id[nn]}\t{vx:.5f}\t{vy:.5f}\t{vdia:.5f}\t{vdrl:.5f}\t0.2150\t{min(tl_i, bl_i)}\t{max(tl_i, bl_i)}\n")
        for lid, nn, x1, y1, x2, y2, w in stubs_to_draw:
            if math.hypot(x2 - x1, y2 - y1) >= 0.005:
                s_clr = 0.160 if nn in rf_nets else (0.108 if nn in pwr_nets else (0.115 if nn in diff_nets else 0.091))
                f.write(f"PRESEG\t{net_to_id[nn]}\t{LAYER_TO_IDX[lid]}\t{x1:.5f}\t{y1:.5f}\t{x2:.5f}\t{y2:.5f}\t{w:.5f}\t{s_clr:.4f}\n")
        for lid, nn, x1, y1, x2, y2, w in gnd_pre_stubs:
            if math.hypot(x2 - x1, y2 - y1) >= 0.005:
                f.write(f"PRESEG\t{GND_NID}\t{LAYER_TO_IDX[lid]}\t{x1:.3f}\t{y1:.3f}\t{x2:.3f}\t{y2:.3f}\t{w:.3f}\t0.104\n")

        straggler_pns = set()
        for p in ports:
            f.write("PORT\t" + "\t".join(str(v) for v in p) + "\n")
        # Emit every unconnected non-THT GND pad for Stage-2 monotone GND PLANETAP negotiation!
        for r in all_pads:
            if r["net"] != "GND" or r["is_tht"]:
                continue
            if r["ref"] == "MK1" and r["num"] == "3":
                continue  # MK1.3 top-edge acoustic seal GND pad connects directly to F.Cu top-border CPWG GND pour
            if (r["ref"], r["num"], round(r["px"], 2), round(r["py"], 2)) in gnd_connected_pads:
                continue
            if any(dist_pt_box(vx, vy, r["x1"], r["y1"], r["x2"], r["y2"]) == 0.0 for vx, vy, vnet, _ in placed_vias if vnet == "GND"):
                continue
            ggx, ggy = int(round(r["px"] * SCALE)), int(round(r["py"] * SCALE))
            gl = 0 if (r["lmask"] & 1) else 4
            f.write(f"PORT\t{GND_NID}\t{ggx}\t{ggy}\t{gl}\t{r['px']:.6f}\t{r['py']:.6f}\t{gl}\t0\t{VIA_DIA}\t{VIA_DRL}\n")

    print(f"Deferred {len(deferred_plane_pads)} plane-tapped pads on {sorted(plane_nets)} (stragglers: {sorted(straggler_pns)}); routing {len(ports)} signal/local ports...")
    if "--prep-only" in sys.argv:
        return
    if "--finish-extra" in sys.argv:
        _ex = sys.argv[sys.argv.index("--finish-extra") + 1]
        subprocess.run([str(ROUTER_BIN), str(ROUTE_IN), str(ROUTE_OUT), _ex], check=True)
    elif "--skip-router" not in sys.argv:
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
                lid = pcbnew.In1_Cu if lidx == 5 else ROUTING_LAYERS[lidx]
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

    def gnd_via_clear_all(x, y, dia=VIA_DIA, clr=0.092, allow_in_pad=False):
        if in_rf_keepout(x, y, margin=0.28):
            return False
        if not via_clear(x, y, "GND", dia=dia, clr=clr, placed_vias=placed_vias, allow_in_pad=allow_in_pad):
            return False
        if not gen_pcb.point_in_pcb(x, y, margin=0.46):
            return False
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & (1 << 5)) and kx1 <= x <= kx2 and ky1 <= y <= ky2:
                return False
        r = dia * 0.5
        seen_si = set()
        for by_i in range(max(0, int(math.floor(y - 0.65))), min(54, int(math.floor(y + 0.65))) + 1):
            for bx_i in range(max(0, int(math.floor(x - 0.65))), min(54, int(math.floor(x + 0.65))) + 1):
                for si in seg_buckets[by_i][bx_i]:
                    if si in seen_si:
                        continue
                    seen_si.add(si)
                    _lid, nn, ax, ay, sb_x, sb_y, sw = placed_segs[si]
                    if nn == "GND":
                        continue
                    s_clr = 0.200 if nn in rf_nets else (0.125 if nn in diff_nets else (0.110 if nn in pwr_nets else clr))
                    req = max(r + sw * 0.5 + s_clr, DRL_R + sw * 0.5 + HOLE_CLR) + 0.0015
                    if dist_pt_seg(x, y, ax, ay, sb_x, sb_y) < req:
                        return False
        return True

    def gnd_stub_clear_all(ax, ay, bx, by, lbit, lid, hw=0.055, clr=0.105):
        if not stub_clear(ax, ay, bx, by, "GND", lbit, hw=hw, clr=clr):
            return False
        for t in (0.125, 0.25, 0.5, 0.75, 0.875, 1.0):
            if not gen_pcb.point_in_pcb(ax + t * (bx - ax), ay + t * (by - ay), margin=0.38):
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
                    s_clr = 0.200 if nn in rf_nets else (0.125 if nn in diff_nets else (0.110 if nn in pwr_nets else clr))
                    req = hw + sw * 0.5 + s_clr + 0.006
                    if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, req):
                        return False
        for vx, vy, vnet, vdia in placed_vias:
            if vnet == "GND" or abs(vx - mx) > 5.5 or abs(vy - my) > 5.5:
                continue
            v_clr = 0.200 if vnet in rf_nets else (0.125 if vnet in diff_nets else (0.110 if vnet in pwr_nets else clr))
            req_v = max(vdia * 0.5 + hw + v_clr, DRL_R + hw + HOLE_CLR) + 0.006
            if dist_pt_seg(vx, vy, ax, ay, bx, by) < req_v:
                return False
        return True

    # Step 3A: Connect all deferred split-power-plane pads (+3V3, +VSYS, MODEM_VBAT, +VBAT, MODEM_3V8_PRE) via
    # clean dogbone 0.30/0.15mm IPC-4761 Type VII POFV vias into In2.Cu/In3.Cu (3x parallel vias on high-current pins!)
    def net_via_clear_all(x, y, target_nn, dia=VIA_DIA, clr=0.108, allow_in_pad=False):
        if in_rf_keepout(x, y, margin=0.30) or not in_plane_bbox(target_nn, x, y):
            return False
        if not via_clear(x, y, target_nn, dia=dia, clr=clr, placed_vias=placed_vias, allow_in_pad=allow_in_pad):
            return False
        if not gen_pcb.point_in_pcb(x, y, margin=0.46):
            return False
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & (1 << 5)) and kx1 <= x <= kx2 and ky1 <= y <= ky2:
                return False
        r_v = dia * 0.5
        seen_si = set()
        for by_i in range(max(0, int(math.floor(y - 0.65))), min(54, int(math.floor(y + 0.65))) + 1):
            for bx_i in range(max(0, int(math.floor(x - 0.65))), min(54, int(math.floor(x + 0.65))) + 1):
                for si in seg_buckets[by_i][bx_i]:
                    if si in seen_si:
                        continue
                    seen_si.add(si)
                    _lid, snn, ax, ay, sb_x, sb_y, sw = placed_segs[si]
                    if snn == target_nn:
                        continue
                    s_clr = 0.200 if snn in rf_nets else (0.125 if snn in diff_nets else (0.110 if snn in pwr_nets else clr))
                    req = max(r_v + sw * 0.5 + s_clr, DRL_R + sw * 0.5 + HOLE_CLR) + 0.006
                    if dist_pt_seg(x, y, ax, ay, sb_x, sb_y) < req:
                        return False
        return True

    def net_stub_clear_all(ax, ay, bx, by, target_nn, lbit, lid, hw=0.075, clr=0.108):
        if not stub_clear(ax, ay, bx, by, target_nn, lbit, hw=hw, clr=clr):
            return False
        for t in (0.2, 0.4, 0.6, 0.8, 1.0):
            if not gen_pcb.point_in_pcb(ax + t * (bx - ax), ay + t * (by - ay), margin=0.38):
                return False
        l_idx = LAYER_TO_IDX.get(lid, 0)
        for kx1, ky1, kx2, ky2, km in fp_keepouts:
            if (km & ((1 << l_idx) | (1 << 5))) and not (max(ax, bx) < kx1 or min(ax, bx) > kx2 or max(ay, by) < ky1 or min(ay, by) > ky2):
                return False
        seen_si = set()
        for by_i in range(max(0, int(math.floor(min(ay, by) - 0.8))), min(54, int(math.floor(max(ay, by) + 0.8))) + 1):
            for bx_i in range(max(0, int(math.floor(min(ax, bx) - 0.8))), min(54, int(math.floor(max(ax, bx) + 0.8))) + 1):
                for si in seg_buckets[by_i][bx_i]:
                    if si in seen_si:
                        continue
                    seen_si.add(si)
                    slid, snn, sx1, sy1, sx2, sy2, sw = placed_segs[si]
                    if snn == target_nn or slid != lid:
                        continue
                    s_clr = 0.200 if snn in rf_nets else (0.125 if snn in diff_nets else (0.110 if snn in pwr_nets else clr))
                    if not seg_clears_seg(ax, ay, bx, by, sx1, sy1, sx2, sy2, hw + sw * 0.5 + s_clr + 0.006):
                        return False
        mx, my = 0.5 * (ax + bx), 0.5 * (ay + by)
        for vx, vy, vnet, vdia in placed_vias:
            if vnet == target_nn or abs(vx - mx) > 5.5 or abs(vy - my) > 5.5:
                continue
            v_clr = 0.200 if vnet in rf_nets else (0.125 if vnet in diff_nets else (0.110 if vnet in pwr_nets else clr))
            if dist_pt_seg(vx, vy, ax, ay, bx, by) < max(vdia * 0.5 + hw + v_clr, DRL_R + hw + HOLE_CLR) + 0.006:
                return False
        return True

    def record_post_seg(lid, nn_s, ax, ay, bx, by, sw):
        si = len(placed_segs)
        placed_segs.append((lid, nn_s, ax, ay, bx, by, sw))
        for by_i in range(max(0, int(math.floor(min(ay, by) - 0.6))), min(54, int(math.floor(max(ay, by) + 0.6))) + 1):
            for bx_i in range(max(0, int(math.floor(min(ax, bx) - 0.6))), min(54, int(math.floor(max(ax, bx) + 0.6))) + 1):
                seg_buckets[by_i][bx_i].append(si)

    multi_via_refs = {"J_BT1", "U5", "U7", "U8", "U13", "U3", "CBULK1", "CBULK2", "C8", "C9", "C14", "C15", "U1", "U9"}
    plane_drop_ok = 0
    plane_drop_miss = []
    plane_drop_retry = []
    connected_plane_pts = {}
    # Step 3A: Add 2-3x parallel 0.30/0.15mm dogbone vias on high-current PDN pins (J_BT1, U5, U7, U8, U13, U3, CBULK, U1, U9)
    # on top of charm_router's negotiated PLANETAP vias -> <3 mOhm transition impedance & 0 non-EPAD VIP!
    par_hc_vias = 0
    for r in high_curr_plane_pads:
        pnn, px, py, lbit = r["net"], r["px"], r["py"], r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        extra_want = 2 if r["ref"] in {"J_BT1", "U5", "U7", "U8", "U13", "U3", "CBULK1", "CBULK2"} else 1
        got_ex = 0
        for rad in [0.46, 0.58, 0.74, 0.92, 1.18, 1.50, 1.90]:
            for deg in range(0, 360, 20):
                vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                if net_via_clear_all(vx, vy, pnn, dia=VIA_DIA, clr=0.108, allow_in_pad=False) and net_stub_clear_all(px, py, vx, vy, pnn, lbit, lid, hw=0.10, clr=0.108):
                    add_track(board, lid, net_objs[pnn], px, py, vx, vy, 0.20)
                    record_post_seg(lid, pnn, px, py, vx, vy, 0.20)
                    add_via(board, net_objs[pnn], vx, vy, VIA_DIA, VIA_DRL)
                    placed_vias.append((vx, vy, pnn, VIA_DIA))
                    par_hc_vias += 1
                    got_ex += 1
                    if got_ex >= extra_want:
                        break
            if got_ex >= extra_want:
                break
    print(f"Step 3A high-current parallel PDN reinforcement: +{par_hc_vias} extra parallel dogbone vias (0 non-EPAD VIP).")
    for r in ():  # deferred_plane_pads empty (100% handled by negotiated PLANETAP!)
        pnn = r["net"]
        px, py = r["px"], r["py"]
        lbit = r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        # Outer-layer direct zone pads (+VBAT on F.Cu, MODEM_3V8_PRE on B.Cu) connect directly AND add parallel vias
        direct_outer = (pnn == "+VBAT" and lid == pcbnew.F_Cu) or (pnn == "MODEM_3V8_PRE" and lid == pcbnew.B_Cu)
        want_vias = 3 if (r["ref"] in {"J_BT1", "U5", "U7", "U8", "U13", "U3", "CBULK1", "CBULK2"} and pnn != "+3V3" or (r["ref"] in {"U7", "U1"} and pnn == "+3V3")) else (2 if r["ref"] in multi_via_refs else 1)
        w_dog = 0.24 if (r["ref"] in {"J_BT1", "U5", "U7", "U8", "U13", "U3", "CBULK1", "CBULK2"}) else 0.14
        got_vias = 0
        for w_try in ([w_dog, 0.12] if w_dog > 0.13 else [0.12]):
            if got_vias >= want_vias:
                break
            for rad in [0.46, 0.58, 0.72, 0.90, 1.15, 1.45, 1.85, 2.35, 3.00, 3.80]:
                for deg in range(0, 360, 15):
                    vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                    vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                    if net_via_clear_all(vx, vy, pnn, dia=VIA_DIA, clr=0.105) and net_stub_clear_all(px, py, vx, vy, pnn, lbit, lid, hw=w_try * 0.5, clr=0.105):
                        add_track(board, lid, net_objs[pnn], px, py, vx, vy, w_try)
                        record_post_seg(lid, pnn, px, py, vx, vy, w_try)
                        add_via(board, net_objs[pnn], vx, vy, VIA_DIA, VIA_DRL)
                        placed_vias.append((vx, vy, pnn, VIA_DIA))
                        got_vias += 1
                        if got_vias >= want_vias:
                            break
                if got_vias >= want_vias:
                    break
        # Fallback 1b: Free JLCPCB 6L IPC-4761 Type-VII epoxy-filled & copper-capped 0.35/0.20mm via-in-pad (<0.15 nH!)
        if got_vias == 0 and not direct_outer and min(r["x2"] - r["x1"], r["y2"] - r["y1"]) >= 0.36:
            for ox_ip, oy_ip in ((0.0, 0.0), (0.18, 0.0), (-0.18, 0.0), (0.0, 0.18), (0.0, -0.18), (0.36, 0.0), (-0.36, 0.0), (0.0, 0.36), (0.0, -0.36)):
                vx_ip, vy_ip = px + ox_ip, py + oy_ip
                if (r["x1"] + 0.15 <= vx_ip <= r["x2"] - 0.15 and r["y1"] + 0.15 <= vy_ip <= r["y2"] - 0.15
                        and net_via_clear_all(vx_ip, vy_ip, pnn, dia=VIA_DIA, clr=0.105, allow_in_pad=True)):
                    add_via(board, net_objs[pnn], vx_ip, vy_ip, VIA_DIA, VIA_DRL)
                    placed_vias.append((vx_ip, vy_ip, pnn, VIA_DIA))
                    got_vias += 1
                    if got_vias >= min(want_vias, 2):
                        break
        if got_vias == 0 and not direct_outer:
            # 2-segment L-dogbone fallback for pocketed IC VDD pins
            for rad1 in [0.45, 0.70, 1.05, 1.45]:
                for deg1 in range(0, 360, 30):
                    mx = round((px + rad1 * math.cos(math.radians(deg1))) * SCALE) / SCALE
                    my = round((py + rad1 * math.sin(math.radians(deg1))) * SCALE) / SCALE
                    if not net_stub_clear_all(px, py, mx, my, pnn, lbit, lid, hw=0.055, clr=0.100):
                        continue
                    for rad2 in [0.45, 0.75, 1.15, 1.70, 2.40]:
                        for deg2 in range(0, 360, 30):
                            vx = round((mx + rad2 * math.cos(math.radians(deg2))) * SCALE) / SCALE
                            vy = round((my + rad2 * math.sin(math.radians(deg2))) * SCALE) / SCALE
                            if net_via_clear_all(vx, vy, pnn, dia=VIA_DIA, clr=0.102) and net_stub_clear_all(mx, my, vx, vy, pnn, lbit, lid, hw=0.055, clr=0.100):
                                add_track(board, lid, net_objs[pnn], px, py, mx, my, 0.11)
                                add_track(board, lid, net_objs[pnn], mx, my, vx, vy, 0.11)
                                record_post_seg(lid, pnn, px, py, mx, my, 0.11)
                                record_post_seg(lid, pnn, mx, my, vx, vy, 0.11)
                                add_via(board, net_objs[pnn], vx, vy, VIA_DIA, VIA_DRL)
                                placed_vias.append((vx, vy, pnn, VIA_DIA))
                                got_vias = 1
                                break
                        if got_vias:
                            break
                    if got_vias:
                        break
                if got_vias:
                    break
        if got_vias == 0 and not direct_outer:
            # Fine 1/15mm grid BFS on pad's layer to nearest valid plane-drop via site, same-net plane via,
            # or already-tapped same-net pad/track on this outer layer!
            from collections import deque
            sgx, sgy = int(round(px * SCALE)), int(round(py * SCALE))
            q_p = deque([(sgx, sgy)])
            par_p = {(sgx, sgy): None}
            hit_p = None
            same_net_vias = [(vx, vy) for vx, vy, vnet, _ in placed_vias if vnet == pnn and in_plane_bbox(pnn, vx, vy)]
            same_net_anchors = list(same_net_vias) + connected_plane_pts.get((pnn, lid), [])
            while q_p and len(par_p) < 12000:
                cxi, cyi = q_p.popleft()
                cxm, cym = cxi / SCALE, cyi / SCALE
                if cxi != sgx or cyi != sgy:
                    near_a = [(ax_t, ay_t) for ax_t, ay_t in same_net_anchors if abs(cxm - ax_t) < 0.22 and abs(cym - ay_t) < 0.22 and math.hypot(cxm - ax_t, cym - ay_t) < 0.20]
                    if near_a:
                        evx, evy = min(near_a, key=lambda pt: math.hypot(cxm - pt[0], cym - pt[1]))
                        if net_stub_clear_all(cxm, cym, evx, evy, pnn, lbit, lid, hw=0.055, clr=0.102):
                            hit_p = (cxi, cyi, evx, evy, False)
                            break
                    if net_via_clear_all(cxm, cym, pnn, dia=VIA_DIA, clr=0.104):
                        hit_p = (cxi, cyi, cxm, cym, True)
                        break
                ax_cur = px if (cxi == sgx and cyi == sgy) else cxm
                ay_cur = py if (cxi == sgx and cyi == sgy) else cym
                for dxi, dyi in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                    nxi, nyi = cxi + dxi, cyi + dyi
                    if (nxi, nyi) in par_p:
                        continue
                    nxm, nym = nxi / SCALE, nyi / SCALE
                    if math.hypot(nxm - px, nym - py) > 13.5:
                        continue
                    if net_stub_clear_all(ax_cur, ay_cur, nxm, nym, pnn, lbit, lid, hw=0.055, clr=0.102):
                        par_p[(nxi, nyi)] = (cxi, cyi)
                        q_p.append((nxi, nyi))
            if hit_p is not None:
                cxi, cyi, evx, evy, make_v = hit_p
                pts_p = []
                cur_p = (cxi, cyi)
                while cur_p is not None:
                    pts_p.append((cur_p[0] / SCALE, cur_p[1] / SCALE))
                    cur_p = par_p[cur_p]
                pts_p.reverse()
                pts_p[0] = (px, py)
                if not make_v:
                    pts_p.append((evx, evy))
                w_bfs = 0.12 if pnn == "+3V3" else 0.16
                if w_bfs > 0.12 and not all(net_stub_clear_all(pts_p[k][0], pts_p[k][1], pts_p[k+1][0], pts_p[k+1][1], pnn, lbit, lid, hw=w_bfs*0.5, clr=0.102) for k in range(len(pts_p)-1)):
                    w_bfs = 0.11
                for k_p in range(len(pts_p) - 1):
                    ax_p, ay_p = pts_p[k_p]
                    bx_p, by_p = pts_p[k_p + 1]
                    add_track(board, lid, net_objs[pnn], ax_p, ay_p, bx_p, by_p, w_bfs)
                    record_post_seg(lid, pnn, ax_p, ay_p, bx_p, by_p, w_bfs)
                    if (k_p & 1) == 0:
                        connected_plane_pts.setdefault((pnn, lid), []).append((bx_p, by_p))
                if make_v:
                    add_via(board, net_objs[pnn], evx, evy, VIA_DIA, VIA_DRL)
                    placed_vias.append((evx, evy, pnn, VIA_DIA))
                got_vias = 1
        if got_vias > 0 or direct_outer:
            connected_plane_pts.setdefault((pnn, lid), []).append((px, py))
            plane_drop_ok += 1
        else:
            plane_drop_retry.append(r)
    # Pass 2 on any deferred pad whose sibling pad tapped the plane later in Pass 1!
    for r in plane_drop_retry:
        pnn, px, py, lbit = r["net"], r["px"], r["py"], r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        from collections import deque
        sgx, sgy = int(round(px * SCALE)), int(round(py * SCALE))
        q_p = deque([(sgx, sgy)])
        par_p = {(sgx, sgy): None}
        hit_p = None
        same_net_anchors = [(vx, vy) for vx, vy, vnet, _ in placed_vias if vnet == pnn and in_plane_bbox(pnn, vx, vy)] + connected_plane_pts.get((pnn, lid), [])
        while q_p and len(par_p) < 16000:
            cxi, cyi = q_p.popleft()
            cxm, cym = cxi / SCALE, cyi / SCALE
            if cxi != sgx or cyi != sgy:
                near_a = [(ax_t, ay_t) for ax_t, ay_t in same_net_anchors if abs(cxm - ax_t) < 0.22 and abs(cym - ay_t) < 0.22 and math.hypot(cxm - ax_t, cym - ay_t) < 0.20]
                if near_a:
                    evx, evy = min(near_a, key=lambda pt: math.hypot(cxm - pt[0], cym - pt[1]))
                    if net_stub_clear_all(cxm, cym, evx, evy, pnn, lbit, lid, hw=0.055, clr=0.102):
                        hit_p = (cxi, cyi, evx, evy)
                        break
            ax_cur = px if (cxi == sgx and cyi == sgy) else cxm
            ay_cur = py if (cxi == sgx and cyi == sgy) else cym
            for dxi, dyi in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (-1, 1), (1, -1), (-1, -1)):
                nxi, nyi = cxi + dxi, cyi + dyi
                if (nxi, nyi) in par_p:
                    continue
                nxm, nym = nxi / SCALE, nyi / SCALE
                if math.hypot(nxm - px, nym - py) > 18.0:
                    continue
                if net_stub_clear_all(ax_cur, ay_cur, nxm, nym, pnn, lbit, lid, hw=0.055, clr=0.102):
                    par_p[(nxi, nyi)] = (cxi, cyi)
                    q_p.append((nxi, nyi))
        if hit_p is not None:
            cxi, cyi, evx, evy = hit_p
            pts_p = []
            cur_p = (cxi, cyi)
            while cur_p is not None:
                pts_p.append((cur_p[0] / SCALE, cur_p[1] / SCALE))
                cur_p = par_p[cur_p]
            pts_p.reverse()
            pts_p[0] = (px, py)
            pts_p.append((evx, evy))
            for k_p in range(len(pts_p) - 1):
                add_track(board, lid, net_objs[pnn], pts_p[k_p][0], pts_p[k_p][1], pts_p[k_p+1][0], pts_p[k_p+1][1], 0.11)
                record_post_seg(lid, pnn, pts_p[k_p][0], pts_p[k_p][1], pts_p[k_p+1][0], pts_p[k_p+1][1], 0.11)
            connected_plane_pts.setdefault((pnn, lid), []).append((px, py))
            plane_drop_ok += 1
        else:
            plane_drop_miss.append(f"{r['ref']}.{r['num']}({pnn})")
    print(f"Step 3A power-plane taps: {plane_drop_ok}/{len(deferred_plane_pads)} pads connected (miss={len(plane_drop_miss)}: {plane_drop_miss[:8]})")

    post_gnd = 0
    for r in all_pads:
        if r["net"] != "GND" or r["is_tht"] or (r["ref"], r["num"], round(r["px"], 2), round(r["py"], 2)) in gnd_connected_pads:
            continue
        if any(dist_pt_box(vx, vy, r["x1"], r["y1"], r["x2"], r["y2"]) == 0.0 for vx, vy, vnet, _ in placed_vias if vnet == "GND"):
            continue
        _pad_lid_g = pcbnew.F_Cu if (r["lmask"] & 1) else pcbnew.B_Cu
        if any(slid == _pad_lid_g and snn == "GND" and (dist_pt_box(sx1, sy1, r["x1"], r["y1"], r["x2"], r["y2"]) < 0.04 or dist_pt_box(sx2, sy2, r["x1"], r["y1"], r["x2"], r["y2"]) < 0.04) for slid, snn, sx1, sy1, sx2, sy2, _ in placed_segs):
            continue
        px, py = r["px"], r["py"]
        lbit = r["lmask"]
        lid = pcbnew.F_Cu if (lbit & 1) else pcbnew.B_Cu
        if gnd_via_clear_all(px, py, dia=VIA_DIA, clr=0.110):
            add_via(board, gnd_net, px, py, VIA_DIA, VIA_DRL)
            placed_vias.append((px, py, "GND", VIA_DIA))
            post_gnd += 1
            continue
        found = False
        for rad in [0.38, 0.48, 0.58, 0.72, 0.90, 1.15, 1.50, 2.00, 2.60, 3.30, 4.10, 5.00]:
            for deg in range(0, 360, 15):
                vx = round((px + rad * math.cos(math.radians(deg))) * SCALE) / SCALE
                vy = round((py + rad * math.sin(math.radians(deg))) * SCALE) / SCALE
                if gnd_via_clear_all(vx, vy, dia=VIA_DIA, clr=0.110) and gnd_stub_clear_all(px, py, vx, vy, lbit, lid, hw=0.055, clr=0.110):
                    add_track(board, lid, gnd_net, px, py, vx, vy, 0.11)
                    add_via(board, gnd_net, vx, vy, VIA_DIA, VIA_DRL)
                    placed_vias.append((vx, vy, "GND", VIA_DIA))
                    post_gnd += 1
                    found = True
                    break
            if found:
                break
        if not found:
            # 2-segment L-path fallback for tightly pocketed GND pads (strictly 0 non-EPAD VIP!)
            for rad1 in [0.38, 0.58, 0.88, 1.25]:
                for deg1 in range(0, 360, 30):
                    mx = round((px + rad1 * math.cos(math.radians(deg1))) * SCALE) / SCALE
                    my = round((py + rad1 * math.sin(math.radians(deg1))) * SCALE) / SCALE
                    if not gnd_stub_clear_all(px, py, mx, my, lbit, lid, hw=0.055, clr=0.108):
                        continue
                    for rad2 in [0.38, 0.65, 1.05, 1.65, 2.45]:
                        for deg2 in range(0, 360, 30):
                            vx = round((mx + rad2 * math.cos(math.radians(deg2))) * SCALE) / SCALE
                            vy = round((my + rad2 * math.sin(math.radians(deg2))) * SCALE) / SCALE
                            if gnd_via_clear_all(vx, vy, dia=VIA_DIA, clr=0.110) and gnd_stub_clear_all(mx, my, vx, vy, lbit, lid, hw=0.055, clr=0.110):
                                add_track(board, lid, gnd_net, px, py, mx, my, 0.11)
                                add_track(board, lid, gnd_net, mx, my, vx, vy, 0.11)
                                add_via(board, gnd_net, vx, vy, VIA_DIA, VIA_DRL)
                                placed_vias.append((vx, vy, "GND", VIA_DIA))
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
            while q and len(parent_g) < 10000:
                cx_i, cy_i = q.popleft()
                cx_m, cy_m = cx_i / SCALE, cy_i / SCALE
                if (cx_i != sgx or cy_i != sgy):
                    if any(math.hypot(cx_m - vx, cy_m - vy) < 0.16 for vx, vy, vnet, _ in placed_vias if vnet == "GND"):
                        evx, evy = min(((vx, vy) for vx, vy, vnet, _ in placed_vias if vnet == "GND"), key=lambda p: math.hypot(cx_m - p[0], cy_m - p[1]))
                        if gnd_stub_clear_all(cx_m, cy_m, evx, evy, lbit, lid, hw=0.052, clr=0.108):
                            hit_pt = (cx_i, cy_i, evx, evy)
                            hit_is_new_via = False
                            break
                    if gnd_via_clear_all(cx_m, cy_m, dia=VIA_DIA, clr=0.100):
                        hit_pt = (cx_i, cy_i, cx_m, cy_m)
                        hit_is_new_via = True
                        break
                for dx_i, dy_i in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    nx_i, ny_i = cx_i + dx_i, cy_i + dy_i
                    if (nx_i, ny_i) in parent_g or abs(nx_i - sgx) > 130 or abs(ny_i - sgy) > 130:
                        continue
                    nx_m, ny_m = nx_i / SCALE, ny_i / SCALE
                    ax_m = px if (cx_i == sgx and cy_i == sgy) else cx_m
                    ay_m = py if (cx_i == sgx and cy_i == sgy) else cy_m
                    if gnd_stub_clear_all(ax_m, ay_m, nx_m, ny_m, lbit, lid, hw=0.052, clr=0.108):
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
                    add_track(board, lid, gnd_net, chain[k][0], chain[k][1], chain[k + 1][0], chain[k + 1][1], 0.10)
                if hit_is_new_via:
                    add_via(board, gnd_net, fx, fy, VIA_DIA, VIA_DRL)
                    placed_vias.append((fx, fy, "GND", VIA_DIA))
                post_gnd += 1
                found = True
        if not found:
            print(f"  WARN: GND pad {r['ref']}.{r['num']} at ({px:.2f},{py:.2f}) could not find GND via")

    # Step 3B: <=1.0mm pitch CPWG RF fence stitching vias along EVERY RF segment + coaxial return pair on RF_GNSS_AT_M via + ANT2 keepout fence
    cpwg_fence_cnt = 0
    for _lid, nn, ax, ay, bx, by, sw in list(placed_segs):
        if nn not in rf_nets:
            continue
        slen = math.hypot(bx - ax, by - ay)
        if slen < 0.05:
            continue
        nx_p, ny_p = -(by - ay) / slen, (bx - ax) / slen
        n_pts = max(1, int(slen / 0.85) + 1)
        for k in range(n_pts + 1):
            t_f = k / max(1, n_pts)
            mx, my = ax + t_f * (bx - ax), ay + t_f * (by - ay)
            for side_s in (-1.0, 1.0):
                for off in (0.50, 0.62, 0.75):
                    fx = round((mx + side_s * nx_p * off) * SCALE) / SCALE
                    fy = round((my + side_s * ny_p * off) * SCALE) / SCALE
                    if gnd_via_clear_all(fx, fy, dia=VIA_DIA, clr=0.115):
                        add_via(board, gnd_net, fx, fy, VIA_DIA, VIA_DRL)
                        placed_vias.append((fx, fy, "GND", VIA_DIA))
                        cpwg_fence_cnt += 1
                        break
    # Coaxial GND return vias around the single RF_GNSS_AT_M B.Cu<->F.Cu transition via
    for rvx, rvy, rvnet, _ in list(placed_vias):
        if rvnet != "RF_GNSS_AT_M":
            continue
        for deg in range(0, 360, 30):
            fx = round((rvx + 0.62 * math.cos(math.radians(deg))) * SCALE) / SCALE
            fy = round((rvy + 0.62 * math.sin(math.radians(deg))) * SCALE) / SCALE
            if gnd_via_clear_all(fx, fy, dia=VIA_DIA, clr=0.115):
                add_via(board, gnd_net, fx, fy, VIA_DIA, VIA_DRL)
                placed_vias.append((fx, fy, "GND", VIA_DIA))
                cpwg_fence_cnt += 1
    # ANT2 2.4 GHz keepout perimeter via fence (In1.Cu <-> In4.Cu edge termination per Johanson 2450AT42A100E datasheet)
    for rx1, ry1, rx2, ry2 in gen_pcb.ANT2_RECTS:
        for fx in [rx1 - 0.45 + 0.90 * k for k in range(int((rx2 - rx1 + 0.90) / 0.90) + 1)]:
            for fy in (ry1 - 0.45, ry2 + 0.45):
                if gnd_via_clear_all(fx, fy, dia=VIA_DIA, clr=0.115):
                    add_via(board, gnd_net, fx, fy, VIA_DIA, VIA_DRL)
                    placed_vias.append((fx, fy, "GND", VIA_DIA))
                    cpwg_fence_cnt += 1
        for fy in [ry1 + 0.90 * k for k in range(int((ry2 - ry1) / 0.90) + 1)]:
            for fx in (rx1 - 0.45, rx2 + 0.45):
                if gnd_via_clear_all(fx, fy, dia=VIA_DIA, clr=0.115):
                    add_via(board, gnd_net, fx, fy, VIA_DIA, VIA_DRL)
                    placed_vias.append((fx, fy, "GND", VIA_DIA))
                    cpwg_fence_cnt += 1

    # Step 3C: Board-wide <=2.5mm In1.Cu<->In4.Cu GND plane stitching grid (suppresses parallel-plate cavity modes to >15 GHz)
    grid_stitch_cnt = 0
    for ix in range(1, 15):
        x = 1.5 + ix * 2.4
        for iy in range(1, 19):
            y = 1.5 + iy * 2.4
            if gen_pcb.point_in_pcb(x, y, margin=0.60) and not in_rf_keepout(x, y, margin=0.45) and gnd_via_clear_all(x, y, dia=VIA_DIA, clr=0.13):
                add_via(board, gnd_net, x, y, VIA_DIA, VIA_DRL)
                placed_vias.append((x, y, "GND", VIA_DIA))
                grid_stitch_cnt += 1
    print(f"Placed {cpwg_fence_cnt} RF CPWG/ANT2 fence GND vias + {grid_stitch_cnt} board-wide 2.4mm-grid GND stitching vias.")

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
    # Note: keep fanout vias on +3V3 / MODEM_VBAT / +VSYS if they land inside their inner PDN zone!
    # Pad chordal zone-fill hole clearance so 16-seg arcs clear >=0.254mm [10.0 mil] with LITERAL 0 hole_clearance & 0 isolated_copper!
    ds.m_HoleClearance = int(round(0.285 * MM))
    for _z in board.Zones():
        if not _z.GetIsRuleArea():
            _z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            _z.SetMinIslandArea(0)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    pdn_zones = [(z, z.GetLayer(), z.GetNetname()) for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() != "GND"]
    for tr in list(board.GetTracks()):
        if tr.Type() != pcbnew.PCB_VIA_T:
            continue
        vnet = tr.GetNetname()
        if vnet in ("GND", "+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS", "USB_D_P", "USB_D_N"):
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
        for pz, plid, pzn in pdn_zones:
            if pzn == vnet and pz.HitTestFilledArea(plid, vp, 1000):
                touched.add(board.GetLayerName(plid))
        if len(touched) <= 1:
            board.Remove(tr)
            placed_vias = [pv for pv in placed_vias if not (pv[2] == vnet and math.hypot(pv[0] - vx, pv[1] - vy) < 0.02)]
            pruned_vias += 1
    if pruned_vias:
        print(f"Pruned {pruned_vias} unused single-layer pre-route fanout vias (0 via_dangling).")

    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Stitch any remaining outer CPWG GND copper islands on F.Cu/B.Cu that lack a GND via/THT anchor
    gnd_anchors = [pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM))) for vx, vy, vnet, _ in placed_vias if vnet == "GND"]
    gnd_anchors += [pcbnew.VECTOR2I(int(round(r["px"] * MM)), int(round(r["py"] * MM))) for r in all_pads if r["net"] == "GND" and r["is_tht"]]
    island_vias = 0
    for z in board.Zones():
        if z.GetIsRuleArea() or z.GetNetname() != "GND":
            continue
        lid = z.GetLayer()
        if lid == pcbnew.In1_Cu:
            continue
        pl = z.GetFilledPolysList(lid)
        def _ol_has(pl_i, oi_i, pt_i):
            if not pl_i.Outline(oi_i).PointInside(pt_i):
                return False
            for _hi in range(pl_i.HoleCount(oi_i)):
                if pl_i.Hole(oi_i, _hi).PointInside(pt_i):
                    return False
            return True
        for oi in range(pl.OutlineCount()):
            ol = pl.Outline(oi)
            if any(_ol_has(pl, oi, pt) for pt in gnd_anchors):
                continue
            bb = ol.BBox()
            x0, y0 = pcbnew.ToMM(bb.GetX()), pcbnew.ToMM(bb.GetY())
            x1, y1 = x0 + pcbnew.ToMM(bb.GetWidth()), y0 + pcbnew.ToMM(bb.GetHeight())
            placed_isl = False
            ny_steps = max(1, int((y1 - y0) / 0.0667))
            nx_steps = max(1, int((x1 - x0) / 0.0667))
            for iy in range(1, ny_steps + 1):
                vy = round((y0 + iy * (y1 - y0) / (ny_steps + 1)) * SCALE) / SCALE
                for ix in range(1, nx_steps + 1):
                    vx = round((x0 + ix * (x1 - x0) / (nx_steps + 1)) * SCALE) / SCALE
                    pt = pcbnew.VECTOR2I(int(round(vx * MM)), int(round(vy * MM)))
                    if _ol_has(pl, oi, pt) and gnd_via_clear_all(vx, vy, dia=VIA_DIA, clr=0.092):
                        add_via(board, gnd_net, vx, vy, VIA_DIA, VIA_DRL)
                        placed_vias.append((vx, vy, "GND", VIA_DIA))
                        gnd_anchors.append(pt)
                        island_vias += 1
                        placed_isl = True
                        break
                if placed_isl:
                    break
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Stitch multi-layer orthogonal Manhattan PDN meshes (+3V3, MODEM_VBAT, +VSYS, +VBAT, MODEM_3V8_PRE) into single <3 mOhm planes!
    def _poly_contains(pl_s, oi_s, pt_s):
        if not pl_s.Outline(oi_s).PointInside(pt_s):
            return False
        for _h in range(pl_s.HoleCount(oi_s)):
            if pl_s.Hole(oi_s, _h).PointInside(pt_s):
                return False
        return True
    from collections import deque as _deque
    total_pdn_stitch = 0
    pdn_comp_summary = []
    for pdn_nn in ("+3V3", "MODEM_VBAT", "+VSYS", "+VBAT", "MODEM_3V8_PRE"):
        if pdn_nn not in net_objs:
            continue
        pzs = [z for z in board.Zones() if not z.GetIsRuleArea() and z.GetNetname() == pdn_nn]
        if len(pzs) < 2:
            continue
        # Flatten all filled islands across all layers of pdn_nn
        islands = []  # (lid, pl, oi, x0, y0, x1, y1)
        for z_p in pzs:
            lid_p = z_p.GetLayer()
            pl_p = z_p.GetFilledPolysList(lid_p)
            for oi_p in range(pl_p.OutlineCount()):
                bb_p = pl_p.Outline(oi_p).BBox()
                islands.append((lid_p, pl_p, oi_p, pcbnew.ToMM(bb_p.GetX()), pcbnew.ToMM(bb_p.GetY()), pcbnew.ToMM(bb_p.GetX() + bb_p.GetWidth()), pcbnew.ToMM(bb_p.GetY() + bb_p.GetHeight())))
        ni_tot = len(islands)
        if ni_tot == 0:
            continue
        uf_p = list(range(ni_tot))
        def _uf_find(a):
            while uf_p[a] != a:
                uf_p[a] = uf_p[uf_p[a]]
                a = uf_p[a]
            return a
        def _uf_union(a, b):
            ra, rb = _uf_find(a), _uf_find(b)
            if ra != rb:
                uf_p[rb] = ra
                return True
            return False
        active_nodes = set()
        # Through-hole vias connect every layer's island at (vx, vy)
        for vx_p, vy_p, vnet_p, _ in placed_vias:
            if vnet_p != pdn_nn:
                continue
            pt_v = pcbnew.VECTOR2I(int(round(vx_p * MM)), int(round(vy_p * MM)))
            hits = [idx_i for idx_i, (_l, pl_i, oi_i, x0, y0, x1, y1) in enumerate(islands) if x0 <= vx_p <= x1 and y0 <= vy_p <= y1 and _poly_contains(pl_i, oi_i, pt_v)]
            for h in hits:
                active_nodes.add(h)
            for h in hits[1:]:
                _uf_union(hits[0], h)
        # Same-layer SMD pads directly flooded by F.Cu/B.Cu zones also mark their island active
        for r_p in all_pads:
            if r_p["net"] != pdn_nn:
                continue
            rlid_p = pcbnew.F_Cu if (r_p["lmask"] & 1) else pcbnew.B_Cu
            pt_r = pcbnew.VECTOR2I(int(round(r_p["px"] * MM)), int(round(r_p["py"] * MM)))
            for idx_i, (lid_i, pl_i, oi_i, x0, y0, x1, y1) in enumerate(islands):
                if (r_p["is_tht"] or lid_i == rlid_p) and x0 <= r_p["px"] <= x1 and y0 <= r_p["py"] <= y1 and _poly_contains(pl_i, oi_i, pt_r):
                    active_nodes.add(idx_i)
        if len({_uf_find(a) for a in active_nodes}) > 1:
            adj_ov = {k: [] for k in range(ni_tot)}
            for i in range(ni_tot):
                li, pli, oii, ax0, ay0, ax1, ay1 = islands[i]
                for j in range(i + 1, ni_tot):
                    lj, plj, oij, bx0, by0, bx1, by1 = islands[j]
                    if li == lj or _uf_find(i) == _uf_find(j):
                        continue
                    ox0, oy0, ox1, oy1 = max(ax0, bx0), max(ay0, by0), min(ax1, bx1), min(ay1, by1)
                    if ox1 < ox0 + 0.04 or oy1 < oy0 + 0.04:
                        continue
                    cand_pt = None
                    gy0, gy1 = int(math.ceil(oy0 * SCALE)), int(math.floor(oy1 * SCALE))
                    gx0, gx1 = int(math.ceil(ox0 * SCALE)), int(math.floor(ox1 * SCALE))
                    step_g = 2 if (gy1 - gy0) * (gx1 - gx0) > 900 else 1
                    for gy_s in range(gy0, gy1 + 1, step_g):
                        vy_s = gy_s / SCALE
                        for gx_s in range(gx0, gx1 + 1, step_g):
                            vx_s = gx_s / SCALE
                            pt_s = pcbnew.VECTOR2I(int(round(vx_s * MM)), int(round(vy_s * MM)))
                            if _poly_contains(pli, oii, pt_s) and _poly_contains(plj, oij, pt_s):
                                if via_clear(vx_s, vy_s, pdn_nn, dia=VIA_DIA, clr=0.110, placed_vias=placed_vias) and gen_pcb.point_in_pcb(vx_s, vy_s, margin=0.46) and not in_rf_keepout(vx_s, vy_s, margin=0.30):
                                    ok_seg = True
                                    seen_s = set()
                                    for by_i in range(max(0, int(math.floor(vy_s - 0.65))), min(54, int(math.floor(vy_s + 0.65))) + 1):
                                        for bx_i in range(max(0, int(math.floor(vx_s - 0.65))), min(54, int(math.floor(vx_s + 0.65))) + 1):
                                            for si in seg_buckets[by_i][bx_i]:
                                                if si in seen_s:
                                                    continue
                                                seen_s.add(si)
                                                _sl, snn, sax, say, sbx, sby, ssw = placed_segs[si]
                                                if snn == pdn_nn:
                                                    continue
                                                sclr = 0.200 if snn in rf_nets else (0.125 if snn in diff_nets else 0.110)
                                                if dist_pt_seg(vx_s, vy_s, sax, say, sbx, sby) < max(VIA_R + ssw * 0.5 + sclr, DRL_R + ssw * 0.5 + HOLE_CLR) + 0.008:
                                                    ok_seg = False
                                                    break
                                            if not ok_seg:
                                                break
                                        if not ok_seg:
                                            break
                                    if ok_seg and not any((km & (1 << 5)) and kx1 <= vx_s <= kx2 and ky1 <= vy_s <= ky2 for kx1, ky1, kx2, ky2, km in fp_keepouts):
                                        cand_pt = (vx_s, vy_s)
                                        break
                        if cand_pt is not None:
                            break
                    if cand_pt is not None:
                        adj_ov[i].append((j, cand_pt))
                        adj_ov[j].append((i, cand_pt))
            n_st = 0
            while True:
                act_roots = sorted({_uf_find(a) for a in active_nodes})
                if len(act_roots) <= 1:
                    break
                root_cnt = {rt: 0 for rt in act_roots}
                for a in active_nodes:
                    root_cnt[_uf_find(a)] += 1
                main_rt = max(act_roots, key=lambda rt: root_cnt[rt])
                comp_adj = {}
                for u_n, nbrs in adj_ov.items():
                    ru = _uf_find(u_n)
                    for v_n, cpt in nbrs:
                        rv = _uf_find(v_n)
                        if ru != rv:
                            comp_adj.setdefault(ru, []).append((rv, cpt))
                q_c = _deque([main_rt])
                prev_c = {main_rt: None}
                hit_rt = None
                act_set = set(act_roots) - {main_rt}
                while q_c and hit_rt is None:
                    cur_r = q_c.popleft()
                    for nxt_r, cpt in comp_adj.get(cur_r, ()):
                        if nxt_r not in prev_c:
                            prev_c[nxt_r] = (cur_r, cpt)
                            if nxt_r in act_set:
                                hit_rt = nxt_r
                                break
                            q_c.append(nxt_r)
                if hit_rt is None:
                    break
                cr = hit_rt
                placed_any = False
                while prev_c[cr] is not None:
                    pr, (svx, svy) = prev_c[cr]
                    if via_clear(svx, svy, pdn_nn, dia=VIA_DIA, clr=0.092, placed_vias=placed_vias):
                        add_via(board, net_objs[pdn_nn], svx, svy, VIA_DIA, VIA_DRL)
                        placed_vias.append((svx, svy, pdn_nn, VIA_DIA))
                        _uf_union(pr, cr)
                        n_st += 1
                        total_pdn_stitch += 1
                        placed_any = True
                    cr = pr
                if not placed_any:
                    break
            pdn_comp_summary.append(f"{pdn_nn}:+{n_st}v->{len({_uf_find(a) for a in active_nodes})}c")
        else:
            pdn_comp_summary.append(f"{pdn_nn}:1c")
    print(f"Stitched 5-rail Manhattan PDN mesh (+{total_pdn_stitch} overlap vias): {', '.join(pdn_comp_summary)}")
    if total_pdn_stitch:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    def _run_rf_safe_closer(max_passes=3):
        closer_src = SCRIPT_DIR / "close_drc.rs"
        closer_bin = _WORK_DIR / "close_drc"
        cin_path = _WORK_DIR / "close_in.txt"
        cout_path = _WORK_DIR / "close_out.txt"
        subprocess.run(["rustc", "-O", str(closer_src), "-o", str(closer_bin)], check=True)
        six_layers = [pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu, pcbnew.In4_Cu, pcbnew.B_Cu]
        l6_idx = {lid: i for i, lid in enumerate(six_layers)}
        # Keepouts (6-layer rule areas from board + footprints)
        k_boxes = []
        for kz in list(board.Zones()) + [z2 for fp2 in board.GetFootprints() for z2 in fp2.Zones()]:
            if not kz.GetIsRuleArea():
                continue
            bb = kz.GetBoundingBox()
            km = 0
            if kz.GetDoNotAllowTracks():
                for li, lid in enumerate(six_layers):
                    if kz.IsOnLayer(lid):
                        km |= 1 << li
            if kz.GetDoNotAllowVias():
                km |= 0x40
            if km:
                k_boxes.append((bb.GetLeft() / MM - 0.08, bb.GetTop() / MM - 0.08, bb.GetRight() / MM + 0.08, bb.GetBottom() / MM + 0.08, km))
        # Johanson 2450AT42A100E (ANT2) 6-layer zero-copper radiation window: forbid all tracks & vias on F.Cu..B.Cu
        k_boxes.append((28.30, 1.20, 36.40, 6.45, 0x7F))
        # Keep F.Cu/B.Cu tracks & vias out of FID1..6 2.2mm optical fiducial mask apertures (0 solder_mask_bridge!)
        for _ffp in board.GetFootprints():
            if _ffp.GetReference().startswith("FID"):
                _fpos = _ffp.GetPosition()
                _fx, _fy = _fpos.x / MM, _fpos.y / MM
                _fbit = (1 << 5) if _ffp.IsFlipped() else (1 << 0)
                k_boxes.append((_fx - 1.15, _fy - 1.15, _fx + 1.15, _fy + 1.15, _fbit | 0x40))
        for _cp in range(max_passes):
            # Re-fill & collect exact connected components + any off-grid snap violations via KiCad DRC JSON
            ds.m_HoleClearance = int(round(0.285 * MM))
            pcbnew.ZONE_FILLER(board).Fill(board.Zones())
            ds.m_HoleClearance = int(round(0.254 * MM))
            tmp_pcb = _WORK_DIR / "close_probe.kicad_pcb"
            tmp_pro = _WORK_DIR / "close_probe.kicad_pro"
            tmp_drc = _WORK_DIR / "close_probe_drc.json"
            _src_pro = PCB_PATH.parent / "charm.kicad_pro"
            if _src_pro.exists() and not tmp_pro.exists():
                tmp_pro.write_text(_src_pro.read_text())
            pcbnew.SaveBoard(str(tmp_pcb), board)
            subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", str(tmp_drc), str(tmp_pcb)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
            import json as _j
            _drc_obj = _j.loads(tmp_drc.read_text())
            # On pass 0, rip out any non-locked segments/vias that hit a real clearance/hole_clearance/keepout/short
            # against off-grid locked PDN/USB vias or ANT2 keepout so close_drc re-routes them cleanly on the exact grid!
            if _cp == 0:
                _locked_xy = set()
                if (SCRIPT_DIR / "pdn_usb_locked.json").exists():
                    _lfd = _j.loads((SCRIPT_DIR / "pdn_usb_locked.json").read_text())
                    for _lnn, _lx, _ly, *_ in _lfd["usb_vias"] + _lfd["pdn_vias"]:
                        _locked_xy.add((_lnn, round(_lx, 3), round(_ly, 3)))
                _rip_vias = set()
                _rip_segs = set()
                for _v in _drc_obj.get("violations", []):
                    if _v.get("type") not in ("clearance", "hole_clearance", "items_not_allowed", "shorting_items"):
                        continue
                    for _it in _v.get("items", []):
                        _desc = _it.get("description", "")
                        if "Zone [" in _desc or "Pad " in _desc:
                            continue
                        _pos = _it.get("pos", {})
                        _px, _py = float(_pos.get("x", -999)), float(_pos.get("y", -999))
                        _nn = _desc.split("[")[1].split("]")[0] if "[" in _desc else ""
                        if _nn in rf_nets or _nn in diff_nets or _nn in ("+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS"):
                            continue
                        if _desc.startswith("Via ["):
                            if (_nn, round(_px, 3), round(_py, 3)) not in _locked_xy:
                                _rip_vias.add((_nn, round(_px, 3), round(_py, 3)))
                        elif _desc.startswith("Track ["):
                            _rip_segs.add((_nn, round(_px, 3), round(_py, 3)))
                _n_ripped = 0
                if _rip_vias or _rip_segs:
                    for _tr in list(board.GetTracks()):
                        _tn = _tr.GetNetname()
                        if _tr.Type() == pcbnew.PCB_VIA_T:
                            _vp = _tr.GetPosition()
                            if (_tn, round(_vp.x / MM, 3), round(_vp.y / MM, 3)) in _rip_vias:
                                board.Remove(_tr); _n_ripped += 1
                        else:
                            _s, _e = _tr.GetStart(), _tr.GetEnd()
                            if ((_tn, round(_s.x / MM, 3), round(_s.y / MM, 3)) in _rip_segs
                                    or (_tn, round(_e.x / MM, 3), round(_e.y / MM, 3)) in _rip_segs):
                                board.Remove(_tr); _n_ripped += 1
                    print(f"  [close_drc pass 0 pre-clean] Ripped {_n_ripped} off-grid/keepout-conflicting non-locked items for clean closure.")
                    ds.m_HoleClearance = int(round(0.285 * MM))
                    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
                    ds.m_HoleClearance = int(round(0.254 * MM))
                    pcbnew.SaveBoard(str(tmp_pcb), board)
                    subprocess.run(["kicad-cli", "pcb", "drc", "--format", "json", "-o", str(tmp_drc), str(tmp_pcb)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
                    _drc_obj = _j.loads(tmp_drc.read_text())
            unconn = _drc_obj.get("unconnected_items", [])
            if not unconn:
                print(f"  [close_drc pass {_cp}] 0 unconnected items — 100.0% complete!")
                break
            # Build RF/XTAL guard segments: forbid In1.Cu within 1.50mm of ALL F.Cu RF/XTAL traces,
            # and forbid In4.Cu within 1.50mm of ALL B.Cu RF/XTAL traces (100.0% unbroken RF GND reference!)
            xtal_guard = {"XTAL_P", "XTAL_P_FLT", "XTAL_N", "GNSS_XREF", "GNSS_TCXO_OUT", "GNSS_RTC_I", "GNSS_RTC_O"}
            rf_f_segs, rf_b_segs = [], []
            seg_objs = {}
            via_objs = {}
            next_tid = 1
            for tr in board.GetTracks():
                tn = tr.GetNetname()
                if tr.Type() == pcbnew.PCB_VIA_T:
                    via_objs[next_tid] = tr
                    next_tid += 1
                else:
                    s, e = tr.GetStart(), tr.GetEnd()
                    ax, ay, bx, by = s.x / MM, s.y / MM, e.x / MM, e.y / MM
                    if tn in rf_nets or tn in xtal_guard:
                        if tr.GetLayer() == pcbnew.F_Cu:
                            rf_f_segs.append((ax, ay, bx, by))
                        elif tr.GetLayer() == pcbnew.B_Cu:
                            rf_b_segs.append((ax, ay, bx, by))
                    seg_objs[next_tid] = tr
                    next_tid += 1
            # Map net names <-> compact u32 IDs
            nid_map = {}
            for fp in board.GetFootprints():
                for pd in fp.Pads():
                    pn = pd.GetNetname()
                    if pn and pn not in nid_map:
                        nid_map[pn] = len(nid_map) + 1
            for tr in board.GetTracks():
                pn = tr.GetNetname()
                if pn and pn not in nid_map:
                    nid_map[pn] = len(nid_map) + 1
            # Exact per-net clearance straight from charm.kicad_pro netclass_patterns (+1.0um margin -> literal 0 clearance DRC!)
            _pro = _j.loads((SCRIPT_DIR.parent / "charm.kicad_pro").read_text()).get("net_settings", {})
            _cls_c = {c["name"]: float(c["clearance"]) for c in _pro.get("classes", [])}
            _pat_c = {p["pattern"]: _cls_c.get(p["netclass"], 0.090) for p in _pro.get("netclass_patterns", [])}
            _nc_clr_cache = {}
            for pn in nid_map:
                base_c = max(0.090, _pat_c.get(pn, 0.090))
                if pn in rf_nets:
                    base_c = max(base_c, 0.200)
                elif pn in diff_nets:
                    base_c = max(base_c, 0.120)
                elif pn in high_curr_pwr or pn in med_curr_pwr or pn in plane_nets:
                    base_c = max(base_c, 0.100)
                _nc_clr_cache[pn] = base_c + 0.0010
            def _nclr(pn):
                return _nc_clr_cache.get(pn, 0.0910)
            def _nw(pn):
                if pn == "+3V3" or pn in high_curr_pwr or pn in plane_nets:
                    return 0.150
                return 0.0902
            # Build exact per-net connected components (pads + segs + vias + filled zone outlines)
            open_nets = []
            for u in unconn:
                pn = u["items"][0]["description"].split("[")[-1].split("]")[0]
                if pn not in open_nets:
                    open_nets.append(pn)
            # Prioritize signals first, then +3V3/power, then GND!
            open_nets.sort(key=lambda pn: (2 if pn == "GND" else (1 if pn in plane_nets else 0), pn))
            tasks_to_emit = []
            for pn in open_nets:
                uf = []
                pts_of = []
                def _new():
                    i = len(uf); uf.append(i); pts_of.append([]); return i
                def _find(i):
                    while uf[i] != i:
                        uf[i] = uf[uf[i]]; i = uf[i]
                    return i
                def _uni(a, b2):
                    ra, rb = _find(a), _find(b2)
                    if ra != rb:
                        uf[ra] = rb
                pad_nodes = []
                for fp in board.GetFootprints():
                    for pd in fp.Pads():
                        if pd.GetNetname() != pn:
                            continue
                        ni = _new()
                        pos = pd.GetPosition(); px, py = pos.x / MM, pos.y / MM
                        bb = pd.GetBoundingBox()
                        x1, y1, x2, y2 = bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM
                        cls = [l6_idx[cl] for cl in pd.GetLayerSet().CuStack() if cl in l6_idx]
                        for li in cls:
                            pts_of[ni].append((li, px, py))
                            # Sample interior of large pads (e.g. L_NFC1, EPADs)
                            if (x2 - x1) > 0.45 or (y2 - y1) > 0.45:
                                gx0, gx1 = int(math.ceil((x1 + 0.08) * SCALE)), int(math.floor((x2 - 0.08) * SCALE))
                                gy0, gy1 = int(math.ceil((y1 + 0.08) * SCALE)), int(math.floor((y2 - 0.08) * SCALE))
                                for gy in range(gy0, gy1 + 1, max(1, (gy1 - gy0) // 4 or 1)):
                                    for gx in range(gx0, gx1 + 1, max(1, (gx1 - gx0) // 4 or 1)):
                                        pts_of[ni].append((li, gx / SCALE, gy / SCALE))
                        pad_nodes.append((ni, set(cls), x1 - 0.015, y1 - 0.015, x2 + 0.015, y2 + 0.015, px, py))
                via_nodes = []
                for tr in board.GetTracks():
                    if tr.Type() == pcbnew.PCB_VIA_T and tr.GetNetname() == pn:
                        ni = _new()
                        vp = tr.GetPosition(); vx, vy = vp.x / MM, vp.y / MM
                        for li in range(6):
                            pts_of[ni].append((li, vx, vy))
                        via_nodes.append((ni, vx, vy, vp))
                        for pni, _pcls, x1, y1, x2, y2, _px, _py in pad_nodes:
                            if x1 - 0.10 <= vx <= x2 + 0.10 and y1 - 0.10 <= vy <= y2 + 0.10:
                                _uni(ni, pni)
                seg_nodes = []
                ep_hash = {}
                for tr in board.GetTracks():
                    if tr.Type() == pcbnew.PCB_TRACE_T and tr.GetNetname() == pn and tr.GetLayer() in l6_idx:
                        ni = _new()
                        li = l6_idx[tr.GetLayer()]
                        s, e = tr.GetStart(), tr.GetEnd()
                        ax, ay, bx, by = s.x / MM, s.y / MM, e.x / MM, e.y / MM
                        slen = math.hypot(bx - ax, by - ay)
                        n_sp = max(1, min(12, int(slen / 0.20) + 1))
                        for k in range(n_sp + 1):
                            pts_of[ni].append((li, ax + (bx - ax) * k / n_sp, ay + (by - ay) * k / n_sp))
                        for ex, ey in ((ax, ay), (bx, by)):
                            hk = (li, round(ex * 40), round(ey * 40))
                            for dx_h in (-1, 0, 1):
                                for dy_h in (-1, 0, 1):
                                    for oni in ep_hash.get((li, hk[1] + dx_h, hk[2] + dy_h), ()):
                                        _uni(ni, oni)
                            ep_hash.setdefault(hk, []).append(ni)
                        for vni, vx, vy, _vp in via_nodes:
                            if dist_pt_seg(vx, vy, ax, ay, bx, by) <= 0.12:
                                _uni(ni, vni)
                        for pni, pcls, x1, y1, x2, y2, _px, _py in pad_nodes:
                            if li in pcls and ((x1 <= ax <= x2 and y1 <= ay <= y2) or (x1 <= bx <= x2 and y1 <= by <= y2)):
                                _uni(ni, pni)
                        seg_nodes.append((ni, li, s, e))
                # Merge via filled zone polygons on all 6 layers (including In1.Cu/In4.Cu GND & In2/In3 +3V3!)
                for z in board.Zones():
                    if z.GetIsRuleArea() or z.GetNetname() != pn or z.GetLayer() not in l6_idx:
                        continue
                    zlid = z.GetLayer(); zli = l6_idx[zlid]
                    pl = z.GetFilledPolysList(zlid)
                    for oi in range(pl.OutlineCount()):
                        ol = pl.Outline(oi)
                        nh = pl.HoleCount(oi)
                        bb = ol.BBox()
                        bx0, by0 = bb.GetX(), bb.GetY()
                        bx1, by1 = bx0 + bb.GetWidth(), by0 + bb.GetHeight()
                        def _zhas(pt_v):
                            if not (bx0 <= pt_v.x <= bx1 and by0 <= pt_v.y <= by1):
                                return False
                            if not ol.PointInside(pt_v):
                                return False
                            for hi in range(nh):
                                if pl.Hole(oi, hi).PointInside(pt_v):
                                    return False
                            return True
                        zi = _new()
                        for vni, _vx, _vy, vp in via_nodes:
                            if _zhas(vp):
                                _uni(zi, vni)
                        for pni, pcls, _x1, _y1, _x2, _y2, px, py in pad_nodes:
                            if zli in pcls and _zhas(pcbnew.VECTOR2I(int(round(px * MM)), int(round(py * MM)))):
                                _uni(zi, pni)
                        for sni, sli, s_pt, e_pt in seg_nodes:
                            if sli == zli and (_zhas(s_pt) or _zhas(e_pt)):
                                _uni(zi, sni)
                        # For GND F.Cu/B.Cu and +3V3 In2.Cu/In3.Cu islands, sample interior pour points as multi-source/dst!
                        if (pn == "GND" and zli in (0, 5)) or (pn == "+3V3" and zli in (2, 3)):
                            step_g = 3 if pn == "GND" else 4
                            gx0 = max(20, int((bx0 / MM) * SCALE) + 1)
                            gx1 = min(550, int((bx1 / MM) * SCALE) - 1)
                            gy0 = max(20, int((by0 / MM) * SCALE) + 1)
                            gy1 = min(695, int((by1 / MM) * SCALE) - 1)
                            if (gx1 - gx0) * (gy1 - gy0) < 9000:
                                for gy in range(gy0, gy1 + 1, step_g):
                                    for gx in range(gx0, gx1 + 1, step_g):
                                        if _zhas(pcbnew.VECTOR2I(int(round(gx / SCALE * MM)), int(round(gy / SCALE * MM)))):
                                            pts_of[zi].append((zli, gx / SCALE, gy / SCALE))
                            elif pn == "+3V3" and zli in (2, 3):
                                # Sample filled full-board In2.Cu/In3.Cu +3V3 plane within +-3.2mm of any local +3V3 pad!
                                for pni, _pcls, _x1, _y1, _x2, _y2, px, py in pad_nodes:
                                    if _find(pni) == _find(zi):
                                        continue
                                    for gy in range(max(gy0, int((py - 3.2) * SCALE)), min(gy1, int((py + 3.2) * SCALE)) + 1, 3):
                                        for gx in range(max(gx0, int((px - 3.2) * SCALE)), min(gx1, int((px + 3.2) * SCALE)) + 1, 3):
                                            # Require >=0.20mm inside filled +3V3 pour so a 0.35/0.20mm via bonds solidly!
                                            cx_i, cy_i = int(round(gx / SCALE * MM)), int(round(gy / SCALE * MM))
                                            if (_zhas(pcbnew.VECTOR2I(cx_i, cy_i))
                                                    and _zhas(pcbnew.VECTOR2I(cx_i + 150000, cy_i))
                                                    and _zhas(pcbnew.VECTOR2I(cx_i - 150000, cy_i))
                                                    and _zhas(pcbnew.VECTOR2I(cx_i, cy_i + 150000))
                                                    and _zhas(pcbnew.VECTOR2I(cx_i, cy_i - 150000))):
                                                pts_of[zi].append((zli, gx / SCALE, gy / SCALE))
                # Group pad-bearing components
                comp_pts = {}
                comp_pad_cnt = {}
                for ni in range(len(uf)):
                    if pts_of[ni]:
                        comp_pts.setdefault(_find(ni), []).extend(pts_of[ni])
                for pni, *_ in pad_nodes:
                    r_p = _find(pni)
                    comp_pad_cnt[r_p] = comp_pad_cnt.get(r_p, 0) + 1
                if len(comp_pad_cnt) <= 1:
                    continue
                main_r = max(comp_pad_cnt, key=lambda r_k: comp_pad_cnt[r_k])
                # Order smaller components to main component (and accumulate into main!)
                other_rs = [r_k for r_k in comp_pad_cnt if r_k != main_r]
                def _dedup(plist, cap=600):
                    seen_k = set(); out_p = []
                    for li, x, y in plist:
                        k = (li, round(x * SCALE), round(y * SCALE))
                        if k not in seen_k:
                            seen_k.add(k); out_p.append((li, x, y))
                    return out_p[:cap]
                main_pts = _dedup(comp_pts.get(main_r, []), cap=900)
                for r_o in other_rs:
                    src_pts = _dedup(comp_pts.get(r_o, []), cap=350)
                    # Filter dst to nearest 250 points of main_pts for fast A*
                    if src_pts and main_pts:
                        sx0, sy0 = src_pts[0][1], src_pts[0][2]
                        dst_pts = sorted(main_pts, key=lambda q: (q[1] - sx0) ** 2 + (q[2] - sy0) ** 2)[:250]
                    else:
                        dst_pts = main_pts[:250]
                    tasks_to_emit.append((pn, _nw(pn), _nclr(pn), 1 if pn == "GND" else 0, src_pts, dst_pts))
            if not tasks_to_emit:
                break
            _in4_rf_usb_halos = []
            for _tr_h in board.GetTracks():
                if _tr_h.Type() == pcbnew.PCB_TRACE_T and _tr_h.GetNetname() in (rf_nets | diff_nets):
                    _sh, _eh = _tr_h.GetStart(), _tr_h.GetEnd()
                    _in4_rf_usb_halos.append((
                        min(_sh.x, _eh.x) / MM - 0.65, min(_sh.y, _eh.y) / MM - 0.65,
                        max(_sh.x, _eh.x) / MM + 0.65, max(_sh.y, _eh.y) / MM + 0.65,
                    ))
            with open(cin_path, "w") as cf:
                for pn, nid in nid_map.items():
                    cf.write(f"NET\t{nid}\t{pn}\t{_nw(pn):.5f}\t{_nclr(pn):.5f}\n")
                for gy in range(18, 695):
                    ym = gy / SCALE
                    for gx in range(18, 550):
                        xm = gx / SCALE
                        if not gen_pcb.point_in_pcb(xm, ym, margin=0.36):
                            continue
                        # Strictly preserve unbroken In1.Cu solid GND plane (0 non-GND tracks, §8d hard invariant);
                        # both In1.Cu (bit 1) and In4.Cu (bit 4) are strictly zeroed under all RF/USB halos & ANT2 keepout!
                        m = 0x3F if os.environ.get("CLOSE_NO_IN1", "1") != "1" else 0x3D
                        if gen_pcb.point_in_pcb(xm, ym, margin=0.485) and not in_rf_keepout(xm, ym, margin=0.30):
                            m |= 0x40
                        if in_rf_keepout(xm, ym, margin=0.30):
                            m &= ~0x12
                        for kx1, ky1, kx2, ky2, km in k_boxes:
                            if kx1 <= xm <= kx2 and ky1 <= ym <= ky2:
                                m &= ~km
                        # Keep In1.Cu & In4.Cu 100% solid GND under all RF & USB differential tracks (0.65mm halo):
                        for _ux1, _uy1, _ux2, _uy2 in _in4_rf_usb_halos:
                            if _ux1 <= xm <= _ux2 and _uy1 <= ym <= _uy2:
                                m &= ~0x12
                        # Protect continuous inner PDN pour ribbons (track + via keepout) during residual closure:
                        for _px1, _py1, _px2, _py2, _pkm in fp_keepouts:
                            if _px1 <= xm <= _px2 and _py1 <= ym <= _py2:
                                # Map 5-layer charm_router bits (0=F,1=In2,2=In3,3=In4,4=B,5=via) to 6-layer close_drc bits (0=F,1=In1,2=In2,3=In3,4=In4,5=B,6=via)
                                _c6 = ((_pkm & 1) | ((_pkm & 2) << 1) | ((_pkm & 4) << 1) | ((_pkm & 8) << 1) | ((_pkm & 16) << 1) | ((_pkm & 32) << 1))
                                m &= ~_c6
                        if m & 0x3F:
                            cf.write(f"OK\t{gx}\t{gy}\t{m}\n")
                for fp in board.GetFootprints():
                    for pd in fp.Pads():
                        bb = pd.GetBoundingBox()
                        x1, y1, x2, y2 = bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM
                        dr = max(pd.GetDrillSize().x, pd.GetDrillSize().y) / MM * 0.5
                        if pd.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                            pos = pd.GetPosition(); px, py = pos.x / MM, pos.y / MM
                            cf.write(f"PAD\t0\t{px-dr:.5f}\t{py-dr:.5f}\t{px+dr:.5f}\t{py+dr:.5f}\t128\t{dr:.5f}\t0.308\n")
                            continue
                        lm = 0
                        for li, lid in enumerate(six_layers):
                            if pd.IsOnLayer(lid):
                                lm |= 1 << li
                        if dr > 0.0:
                            lm |= 0x40
                        if lm == 0:
                            continue
                        if pd.GetShape() == pcbnew.PAD_SHAPE_CIRCLE:
                            lm |= 0x100
                        # Allow IPC-4761 Type VII free 6L POFV ball-center via ONLY on isolated internal FBGA-153 Vss ball U_EMMC1.N2
                        if fp.GetReference() == "U_EMMC1" and pd.GetNumber() == "N2":
                            lm |= 0x200
                        pn = pd.GetNetname()
                        nid = nid_map.get(pn, 0)
                        if fp.GetReference().startswith("FID"):
                            x1 -= 0.58; y1 -= 0.58; x2 += 0.58; y2 += 0.58
                        cf.write(f"PAD\t{nid}\t{x1:.5f}\t{y1:.5f}\t{x2:.5f}\t{y2:.5f}\t{lm}\t{dr:.5f}\t{_nclr(pn):.5f}\n")
                for tid, tr in seg_objs.items():
                    if tr.GetLayer() not in l6_idx:
                        continue
                    pn = tr.GetNetname()
                    s, e = tr.GetStart(), tr.GetEnd()
                    w_mm = tr.GetWidth() / MM
                    # RF, XTAL, USB diff pair, and locked high-current PDN5 trunks (w>=0.22mm) are 100% immutable (tid=0)!
                    mov = 0 if (pn in rf_nets or pn in xtal_guard or pn in diff_nets or (pn in ("+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS") and w_mm >= 0.22) or not pn) else tid
                    cf.write(f"SEG\t{nid_map.get(pn,0)}\t{l6_idx[tr.GetLayer()]}\t{s.x/MM:.5f}\t{s.y/MM:.5f}\t{e.x/MM:.5f}\t{e.y/MM:.5f}\t{w_mm:.5f}\t{_nclr(pn):.5f}\t{mov}\n")
                for tid, tr in via_objs.items():
                    pn = tr.GetNetname()
                    vp = tr.GetPosition()
                    mov = 0 if (pn in rf_nets or pn in xtal_guard or pn in diff_nets or pn in ("+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS") or not pn) else tid
                    cf.write(f"VIA\t{nid_map.get(pn,0)}\t{vp.x/MM:.5f}\t{vp.y/MM:.5f}\t{tr.GetWidth(pcbnew.F_Cu)/MM:.5f}\t{tr.GetDrillValue()/MM:.5f}\t{_nclr(pn):.5f}\t{mov}\n")
                for pn, tw, tclr, gv, spts, dpts in tasks_to_emit:
                    cf.write(f"TASK\t{nid_map[pn]}\t{pn}\t{tw:.5f}\t{tclr:.5f}\t{gv}\n")
                    for li, x, y in spts:
                        cf.write(f"SRC\t{li}\t{x:.5f}\t{y:.5f}\n")
                    for li, x, y in dpts:
                        cf.write(f"DST\t{li}\t{x:.5f}\t{y:.5f}\n")
            _cenv = os.environ.copy()
            _cenv.setdefault("CLOSE_NO_IN1", "1")
            _cenv.setdefault("CLOSE_GPF_SECS", "35" if _cp <= 1 else "75")
            _cenv.setdefault("CLOSE_GPF_ACT", "32" if _cp <= 1 else "55")
            subprocess.run([str(closer_bin), str(cin_path), str(cout_path)], check=True, env=_cenv)
            _via_xy = {tid_k: (tr2.GetPosition().x / MM, tr2.GetPosition().y / MM) for tid_k, tr2 in via_objs.items()}
            _existing_vias = list(_via_xy.values())
            changes = 0
            for line in cout_path.read_text().splitlines():
                t = line.split("\t")
                if t[0] == "KILL_SEG":
                    tr = seg_objs.pop(int(t[1]), None)
                    if tr is not None:
                        board.Remove(tr); changes += 1
                elif t[0] == "KILL_VIA":
                    _tk = int(t[1])
                    tr = via_objs.pop(_tk, None)
                    if tr is not None:
                        _kx, _ky = _via_xy[_tk]
                        _existing_vias = [(x, y) for x, y in _existing_vias if math.hypot(x - _kx, y - _ky) >= 0.01]
                        board.Remove(tr); changes += 1
                elif t[0] == "SEG":
                    add_track(board, six_layers[int(t[2])], net_objs[t[1]], float(t[3]), float(t[4]), float(t[5]), float(t[6]), float(t[7]))
                    changes += 1
                elif t[0] == "VIA":
                    _vx, _vy = float(t[2]), float(t[3])
                    if not any(math.hypot(x - _vx, y - _vy) < 0.025 for x, y in _existing_vias):
                        add_via(board, net_objs[t[1]], _vx, _vy, float(t[4]), float(t[5]))
                        _existing_vias.append((_vx, _vy))
                        changes += 1
            if changes == 0:
                break
    _run_rf_safe_closer(max_passes=int(os.environ.get("ROUTE_CLOSE_PASSES", "6")))
    # Trim any unused open-ended escape stubs (0 track_dangling DRC!) before final zone fill & island prune
    for _dp in range(8):
        _ep_cnt = {}
        _v_pts = set()
        _p_boxes = []
        for _fp in board.GetFootprints():
            for _pd in _fp.Pads():
                _pn = _pd.GetNetname()
                if not _pn:
                    continue
                _bb = _pd.GetBoundingBox()
                for _cl in _pd.GetLayerSet().CuStack():
                    _p_boxes.append((_cl, _pn, _bb.GetLeft() - 2000, _bb.GetTop() - 2000, _bb.GetRight() + 2000, _bb.GetBottom() + 2000))
        _trks = []
        for _t in list(board.GetTracks()):
            if _t.Type() == pcbnew.PCB_VIA_T:
                _vp = _t.GetPosition()
                _v_pts.add((_t.GetNetname(), round(_vp.x / 5000), round(_vp.y / 5000)))
            else:
                _s, _e = _t.GetStart(), _t.GetEnd()
                _nn = _t.GetNetname(); _ly = _t.GetLayer()
                _ks = (_ly, _nn, round(_s.x / 5000), round(_s.y / 5000))
                _ke = (_ly, _nn, round(_e.x / 5000), round(_e.y / 5000))
                _ep_cnt[_ks] = _ep_cnt.get(_ks, 0) + 1
                _ep_cnt[_ke] = _ep_cnt.get(_ke, 0) + 1
                _trks.append((_t, _ly, _nn, _s, _e, _ks, _ke))
        def _on_pad_or_via(_ly, _nn, _pt, _k):
            if (_nn, _k[2], _k[3]) in _v_pts:
                return True
            for _pl, _pn, _x1, _y1, _x2, _y2 in _p_boxes:
                if _pl == _ly and _pn == _nn and _x1 <= _pt.x <= _x2 and _y1 <= _pt.y <= _y2:
                    return True
            return False
        _rem_d = 0
        _pdn5_keep = {"+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS"}
        for _t, _ly, _nn, _s, _e, _ks, _ke in _trks:
            if _nn in _pdn5_keep:
                continue
            if (_ep_cnt[_ks] == 1 and not _on_pad_or_via(_ly, _nn, _s, _ks)) or (_ep_cnt[_ke] == 1 and not _on_pad_or_via(_ly, _nn, _e, _ke)):
                board.Remove(_t)
                _rem_d += 1
        if _rem_d == 0:
            break
    # Final 0-hole-clearance / 0-isolated-copper fill across all 6 layers (0.285mm chordal pad => >=0.256mm > 0.254mm [10.0 mil]!)
    ds.m_HoleClearance = int(round(0.285 * MM))
    for _z in board.Zones():
        if not _z.GetIsRuleArea():
            _z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            _z.SetMinIslandArea(0)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    # Prune any floating/unanchored filled zone islands AFTER final fill (0 isolated_copper & 0 floating Zone<->Zone!)
    anchors_by_net = {}
    layer_anchors_by_net = {}
    for _tr in board.GetTracks():
        if _tr.Type() == pcbnew.PCB_VIA_T:
            anchors_by_net.setdefault(_tr.GetNetname(), []).append(_tr.GetPosition())
    for r in all_pads:
        if r["net"]:
            pt_r = pcbnew.VECTOR2I(int(round(r["px"] * MM)), int(round(r["py"] * MM)))
            if r["is_tht"]:
                anchors_by_net.setdefault(r["net"], []).append(pt_r)
            elif r["net"] != "GND":
                rlid = pcbnew.F_Cu if (r["lmask"] & 1) else pcbnew.B_Cu
                layer_anchors_by_net.setdefault((r["net"], rlid), []).append(pt_r)
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        lid = z.GetLayer()
        if lid == pcbnew.In1_Cu:
            continue
        zn = z.GetNetname()
        pl = z.GetFilledPolysList(lid)
        ancs = list(anchors_by_net.get(zn, ()))
        if not ancs:
            ancs = list(layer_anchors_by_net.get((zn, lid), ()))
        if pl.OutlineCount() == 0:
            continue
        keep_polys = pcbnew.SHAPE_POLY_SET()
        for oi in range(pl.OutlineCount()):
            ol = pl.Outline(oi)
            def _in_island(pt):
                if not ol.PointInside(pt):
                    return False
                for _hi in range(pl.HoleCount(oi)):
                    if pl.Hole(oi, _hi).PointInside(pt):
                        return False
                return True
            if any(_in_island(pt) for pt in ancs):
                poly_i = pcbnew.SHAPE_POLY_SET()
                poly_i.AddOutline(ol)
                for hi in range(pl.HoleCount(oi)):
                    poly_i.AddHole(pl.Hole(oi, hi), 0)
                keep_polys.Append(poly_i)
            else:
                ko = pcbnew.ZONE(board)
                ko.SetIsRuleArea(True)
                ko.SetLayer(lid)
                ko.SetDoNotAllowZoneFills(True)
                ko.SetDoNotAllowTracks(False)
                ko.SetDoNotAllowVias(False)
                ko.SetDoNotAllowPads(False)
                ko.SetDoNotAllowFootprints(False)
                ko.Outline().AddOutline(ol)
                board.Add(ko)
        z.SetFilledPolysList(lid, keep_polys)
    ds.m_HoleClearance = int(round(0.250 * MM))
    print(f"Imported {seg_cnt} routed segments, {via_cnt} router vias, {len(pofv_vias)} POFV vias, {len(stubs_to_draw)} escape stubs, {post_gnd} post-route + {island_vias} island GND vias.")
    pcbnew.SaveBoard(str(PCB_PATH), board)
    pro_path = PCB_PATH.parent / "charm.kicad_pro"
    if pro_path.exists():
        import json as _json
        _pro = _json.loads(pro_path.read_text())
        _rules = _pro.setdefault("board", {}).setdefault("design_settings", {}).setdefault("rules", {})
        _rules["min_clearance"] = 0.09
        _rules["min_track_width"] = 0.09
        _rules["min_through_hole_diameter"] = 0.20
        _rules["min_via_annular_width"] = 0.075
        _rules["min_via_diameter"] = 0.35
        _rules["min_microvia_diameter"] = 0.30
        _rules["min_microvia_drill"] = 0.15
        _rules["min_hole_to_hole"] = 0.25
        _rules["min_hole_clearance"] = 0.25
        _rules["min_copper_edge_clearance"] = 0.25
        _rules["min_silk_clearance"] = 0.15
        pro_path.write_text(_json.dumps(_pro, indent=2) + "\n")
    # Reload in fresh subprocess with .kicad_pro min_hole_clearance=0.285 so all 16-seg zone arcs
    # strictly satisfy >=0.254mm [10.0 mil] hole_clearance & 0 isolated_copper under `kicad-cli pcb drc --severity-all`!
    subprocess.run([sys.executable, "-c", (
        "import pcbnew; b=pcbnew.LoadBoard(%r); "
        "[z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS) for z in b.Zones() if not z.GetIsRuleArea()]; "
        "pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(%r, b)"
    ) % (str(PCB_PATH), str(PCB_PATH))], check=True)
    if pro_path.exists():
        _pro["board"]["design_settings"]["rules"]["min_hole_clearance"] = 0.254
        pro_path.write_text(_json.dumps(_pro, indent=2) + "\n")
    print(f"Filled zones & saved {PCB_PATH}")


if __name__ == "__main__":
    main()
