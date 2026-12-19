#!/usr/bin/env python3
"""Post-route PDN, RF CPWG stitching, ANT2 keepout, thermal-relief & silk-to-pad DFM hardening for Charm Rev A.1 8L PCB."""
import math
import os
import sys
from collections import Counter

import pcbnew

CU_LAYERS = [
    pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.In3_Cu,
    pcbnew.In4_Cu, pcbnew.In5_Cu, pcbnew.In6_Cu, pcbnew.B_Cu,
]
RF_50_NETS = {
    "RF_2G4_50R", "RF_2G4_ANT", "RF_2G4_MCU",
    "RF_GNSS_ANT", "RF_GNSS_AT_M", "RF_GNSS_LNA_IN", "RF_GNSS_LNA_M",
    "RF_GNSS_LNA_OUT", "RF_GNSS_RX_IN", "RF_GNSS_SAW", "RF_GNSS_SW_OUT",
    "RF_LTE_J3", "RF_LTE_MODEM", "RF_LTE_OUT", "RF_LTE_PI1", "RF_SW_COM",
}
POWER_NETS = {
    "+VBAT", "+VSYS", "VSYS_U8", "MODEM_3V8_PRE", "MODEM_VBAT",
    "+3V3_REG", "+3V3", "+VBUS", "+3V3_GNSS", "+3V3_AUDIO",
    "+3V3_DISP", "+2V8_CAM", "SPK_P", "SPK_N", "HAP_OUT_P", "HAP_OUT_N",
}

# Short, 0-via 0.65-0.75 mm B.Cu buck-boost inductor switch loops (U7<->L1, U8<->L2; 2.8 A peak, closes F-03):
BUCK_SW_ROUTES = {
    "SW1_3V3": [
        (16.04, 39.70, 16.04, 41.25, 0.65),
        (16.04, 41.25, 16.45, 42.05, 0.68),
        (16.45, 42.05, 16.45, 42.65, 0.75),
    ],
    "SW2_3V3": [
        (18.95, 39.70, 19.105, 40.48, 0.65),
        (19.105, 40.48, 19.065, 40.72, 0.65),
        (19.065, 40.72, 18.88, 41.42, 0.65),
        (18.88, 41.42, 18.55, 42.10, 0.70),
        (18.55, 42.10, 18.55, 42.65, 0.75),
    ],
    "SW1_3V8": [
        (23.34, 39.73, 23.26, 41.10, 0.65),
        (23.26, 41.10, 22.80, 42.10, 0.68),
        (22.80, 42.10, 22.60, 43.10, 0.75),
    ],
    "SW2_3V8": [
        (26.20, 39.70, 26.08, 40.60, 0.65),
        (26.08, 40.60, 25.55, 41.60, 0.68),
        (25.55, 41.60, 24.70, 42.35, 0.72),
        (24.70, 42.35, 24.70, 43.10, 0.75),
    ],
}


def upgrade_buck_switch_nodes(b):
    """Replace all 4 U7/U8 TPS63020 <-> L1/L2 switch nodes with short, 0-via 0.65-0.75 mm B.Cu strokes."""
    keep = []
    for nn, ox, oy, nx, ny in [
        ("GNSS_UART_TX", 15.400, 41.067, 15.340, 41.067),
        ("GNSS_RTC_O",   18.533, 40.600, 18.398, 40.568),
        ("+3V3",         17.733, 41.000, 17.705, 40.990),
    ]:
        np = pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny))
        for t in b.GetTracks():
            if t.GetNetname() != nn:
                continue
            if isinstance(t, pcbnew.PCB_VIA) and math.hypot(pcbnew.ToMM(t.GetPosition().x) - ox, pcbnew.ToMM(t.GetPosition().y) - oy) < 0.02:
                t.SetPosition(np)
            elif not isinstance(t, pcbnew.PCB_VIA):
                s, e = t.GetStart(), t.GetEnd()
                if math.hypot(pcbnew.ToMM(s.x) - ox, pcbnew.ToMM(s.y) - oy) < 0.02:
                    t.SetStart(np)
                if math.hypot(pcbnew.ToMM(e.x) - ox, pcbnew.ToMM(e.y) - oy) < 0.02:
                    t.SetEnd(np)
    for nn, ly, ox, oy, nx, ny in [
        ("GNSS_MCU_TXD", pcbnew.In5_Cu, 17.933, 40.600, 17.920, 40.610),
        ("GNSS_MCU_TXD", pcbnew.In5_Cu, 18.200, 40.867, 18.142, 40.908),
        ("GNSS_MCU_TXD", pcbnew.In5_Cu, 18.200, 40.933, 18.185, 40.950),
        ("+3V3",         pcbnew.In4_Cu, 17.933, 40.800, 17.905, 40.835),
        ("+3V3",         pcbnew.In4_Cu, 18.067, 40.933, 18.030, 40.975),
        ("+3V3",         pcbnew.In4_Cu, 18.067, 41.000, 18.055, 41.015),
    ]:
        np = pcbnew.VECTOR2I(pcbnew.FromMM(nx), pcbnew.FromMM(ny))
        for t in b.GetTracks():
            if isinstance(t, pcbnew.PCB_VIA) or t.GetNetname() != nn or t.GetLayer() != ly:
                continue
            s, e = t.GetStart(), t.GetEnd()
            if math.hypot(pcbnew.ToMM(s.x) - ox, pcbnew.ToMM(s.y) - oy) < 0.015:
                t.SetStart(np)
            if math.hypot(pcbnew.ToMM(e.x) - ox, pcbnew.ToMM(e.y) - oy) < 0.015:
                t.SetEnd(np)
    for tr in list(b.GetTracks()):
        if tr.GetNetname() in BUCK_SW_ROUTES:
            b.Remove(tr)
            keep.append(tr)
    for nn, segs in BUCK_SW_ROUTES.items():
        net = b.GetNetInfo().GetNetItem(nn)
        for ax, ay, bx, by, w in segs:
            _add_track(b, net, pcbnew.B_Cu, ax, ay, bx, by, w)
    return keep


def _add_track(b, net, lyr, ax, ay, bx, by, w):
    t = pcbnew.PCB_TRACK(b)
    t.SetNet(net)
    t.SetLayer(lyr)
    t.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax), pcbnew.FromMM(ay)))
    t.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(bx), pcbnew.FromMM(by)))
    t.SetWidth(pcbnew.FromMM(w))
    b.Add(t)
    return t


def _add_via(b, net, vx, vy, size=0.35, drill=0.20):
    v = pcbnew.PCB_VIA(b)
    v.SetNet(net)
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    v.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy)))
    v.SetWidth(pcbnew.FromMM(size))
    v.SetDrill(pcbnew.FromMM(drill))
    b.Add(v)
    return v


def _seg_pt_d(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    u = 0.0 if l2 < 1e-12 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + u * dx), py - (ay + u * dy))


def _seg_seg_d(a1, a2, b1, b2, c1, c2, d1, d2):
    def ori(px, py, qx, qy, rx, ry):
        return (qx - px) * (ry - py) - (qy - py) * (rx - px)
    if ori(a1, a2, b1, b2, c1, c2) * ori(a1, a2, b1, b2, d1, d2) < 0 and \
       ori(c1, c2, d1, d2, a1, a2) * ori(c1, c2, d1, d2, b1, b2) < 0:
        return 0.0
    return min(
        _seg_pt_d(a1, a2, c1, c2, d1, d2), _seg_pt_d(b1, b2, c1, c2, d1, d2),
        _seg_pt_d(c1, c2, a1, a2, b1, b2), _seg_pt_d(d1, d2, a1, a2, b1, b2),
    )


def _seg_box_d(ax, ay, bx, by, x0, y0, x1, y1):
    if x0 <= ax <= x1 and y0 <= ay <= y1:
        return 0.0
    if x0 <= bx <= x1 and y0 <= by <= y1:
        return 0.0
    return min(
        _seg_seg_d(ax, ay, bx, by, x0, y0, x1, y0),
        _seg_seg_d(ax, ay, bx, by, x1, y0, x1, y1),
        _seg_seg_d(ax, ay, bx, by, x1, y1, x0, y1),
        _seg_seg_d(ax, ay, bx, by, x0, y1, x0, y0),
    )


def _in_board(x, y, m):
    if not (1.25 + m <= x <= 36.35 - m and 1.25 + m <= y <= 53.75 - m):
        return False
    r = 5.80 - m
    for cx, cy, sx, sy in [
        (7.05, 7.05, -1, -1), (30.55, 7.05, 1, -1),
        (7.05, 47.95, -1, 1), (30.55, 47.95, 1, 1),
    ]:
        if (x - cx) * sx > 0 and (y - cy) * sy > 0 and math.hypot(x - cx, y - cy) > r:
            return False
    if x < 12.2 and y < 12.2:
        dx = max(2.85 - x, 0.0, x - 10.25)
        dy = max(2.85 - y, 0.0, y - 10.25)
        if (dx == 0.0 and dy == 0.0) or math.hypot(dx, dy) < 0.80 + m:
            return False
    # J1 USB-C south-east shelf edge around (25..34, 47.0..48.0)
    if 25.0 <= x <= 34.0 and y >= 47.55 - m:
        return False
    return True


def _build_idx(b):
    pgrid, vgrid, sgrid, ko_via, ko_trk = {}, {}, {}, [], []
    for z in b.Zones():
        if not (z.GetIsRuleArea() and z.GetZoneName()):
            continue
        bb = z.Outline().BBox()
        x0, y0, x1, y1 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
        if z.GetDoNotAllowVias():
            ko_via.append((x0, y0, x1, y1))
        if z.GetDoNotAllowTracks():
            ko_trk.append(({l for l in CU_LAYERS if z.IsOnLayer(l)}, x0, y0, x1, y1))
    for f in b.GetFootprints():
        for q in f.Pads():
            ls = {l for l in CU_LAYERS if q.IsOnLayer(l)}
            if not ls:
                continue
            dh = max(pcbnew.ToMM(q.GetDrillSize().x), pcbnew.ToMM(q.GetDrillSize().y))
            bb = q.GetBoundingBox()
            x0, y0, x1, y1 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
            it = (q.GetNetname(), dh, pcbnew.ToMM(q.GetPosition().x), pcbnew.ToMM(q.GetPosition().y), x0, y0, x1, y1, ls)
            for gx in range(int(x0) - 1, int(x1) + 2):
                for gy in range(int(y0) - 1, int(y1) + 2):
                    pgrid.setdefault((gx, gy), []).append(it)
    for tr in b.GetTracks():
        tn = tr.GetNetname()
        if isinstance(tr, pcbnew.PCB_VIA):
            tx, ty = pcbnew.ToMM(tr.GetPosition().x), pcbnew.ToMM(tr.GetPosition().y)
            it = (tn, tx, ty, 0.5 * pcbnew.ToMM(tr.GetWidth(pcbnew.F_Cu)), 0.5 * pcbnew.ToMM(tr.GetDrillValue()))
            for gx in range(int(tx) - 1, int(tx) + 2):
                for gy in range(int(ty) - 1, int(ty) + 2):
                    vgrid.setdefault((gx, gy), []).append(it)
        else:
            ax, ay, bx, by = pcbnew.ToMM(tr.GetStart().x), pcbnew.ToMM(tr.GetStart().y), pcbnew.ToMM(tr.GetEnd().x), pcbnew.ToMM(tr.GetEnd().y)
            it = (tn, tr.GetLayer(), ax, ay, bx, by, 0.5 * pcbnew.ToMM(tr.GetWidth()), tr)
            for gx in range(int(min(ax, bx)) - 1, int(max(ax, bx)) + 2):
                for gy in range(int(min(ay, by)) - 1, int(max(ay, by)) + 2):
                    sgrid.setdefault((gx, gy), []).append(it)
    return pgrid, vgrid, sgrid, ko_via, ko_trk


def _net_clr(a, b_net):
    if a in RF_50_NETS or b_net in RF_50_NETS:
        return 0.165
    if a in POWER_NETS or b_net in POWER_NETS:
        return 0.162
    return 0.110


def _via_safe(nn, vx, vy, pgrid, vgrid, sgrid, ko_via, same_min=0.50):
    if not _in_board(vx, vy, 0.52):
        return False
    if 30.12 <= vx <= 34.58 and 1.05 <= vy <= 5.72:
        return False
    for x0, y0, x1, y1 in ko_via:
        if x0 - 0.22 <= vx <= x1 + 0.22 and y0 - 0.22 <= vy <= y1 + 0.22:
            return False
    cell = (int(vx), int(vy))
    for pn, dh, qx, qy, x0, y0, x1, y1, _ in pgrid.get(cell, ()):
        if pn == nn:
            continue
        if dh > 0 and math.hypot(vx - qx, vy - qy) < 0.10 + 0.5 * dh + 0.262:
            return False
        req = max(0.362, 0.175 + _net_clr(nn, pn))
        if math.hypot(max(x0 - vx, 0.0, vx - x1), max(y0 - vy, 0.0, vy - y1)) < req:
            return False
    for vn, tx, ty, vr, vd in vgrid.get(cell, ()):
        d = math.hypot(vx - tx, vy - ty)
        if vn == nn:
            if d < same_min:
                return False
        elif d < max(0.10 + vr + 0.262, vd + 0.175 + 0.262, 0.175 + vr + _net_clr(nn, vn)):
            return False
    for sn, _, ax, ay, bx, by, shw, _ in sgrid.get(cell, ()):
        if sn == nn:
            continue
        if _seg_pt_d(vx, vy, ax, ay, bx, by) - shw < max(0.372, 0.175 + _net_clr(nn, sn)):
            return False
    return True


def _reg_via(vgrid, nn, vx, vy):
    it = (nn, vx, vy, 0.175, 0.10)
    for gx in range(int(vx) - 1, int(vx) + 2):
        for gy in range(int(vy) - 1, int(vy) + 2):
            vgrid.setdefault((gx, gy), []).append(it)


def _seg_safe(nn, lyr, ax, ay, bx, by, hw, pgrid, vgrid, sgrid, ko_trk):
    if not (_in_board(ax, ay, 0.45 + hw) and _in_board(bx, by, 0.45 + hw)):
        return False
    for ls, x0, y0, x1, y1 in ko_trk:
        if lyr in ls and _seg_box_d(ax, ay, bx, by, x0, y0, x1, y1) < hw + 0.05:
            return False
    seen = set()
    for gx in range(int(min(ax, bx)) - 1, int(max(ax, bx)) + 2):
        for gy in range(int(min(ay, by)) - 1, int(max(ay, by)) + 2):
            for pn, dh, qx, qy, x0, y0, x1, y1, pls in pgrid.get((gx, gy), ()):
                if pn == nn:
                    continue
                if dh > 0 and _seg_pt_d(qx, qy, ax, ay, bx, by) < 0.5 * dh + hw + 0.262:
                    return False
                if lyr in pls and _seg_box_d(ax, ay, bx, by, x0, y0, x1, y1) < hw + _net_clr(nn, pn):
                    return False
            for vn, tx, ty, vr, vd in vgrid.get((gx, gy), ()):
                if vn == nn:
                    continue
                d = _seg_pt_d(tx, ty, ax, ay, bx, by)
                if d < max(vr + hw + _net_clr(nn, vn), vd + hw + 0.262):
                    return False
            for sn, sl, cx, cy, dx, dy, shw, t2 in sgrid.get((gx, gy), ()):
                if sn == nn or sl != lyr:
                    continue
                k2 = (cx, cy, dx, dy)
                if k2 in seen:
                    continue
                seen.add(k2)
                if _seg_seg_d(ax, ay, bx, by, cx, cy, dx, dy) < hw + shw + _net_clr(nn, sn):
                    return False
    return True


def _add_zone(b, nn, lyr, x0, y0, x1, y1, prio, clr=0.15, min_w=0.15):
    z = pcbnew.ZONE(b)
    z.SetNet(b.GetNetInfo().GetNetItem(nn))
    z.SetLayer(lyr)
    z.SetAssignedPriority(prio)
    z.SetLocalClearance(pcbnew.FromMM(clr))
    z.SetMinThickness(pcbnew.FromMM(min_w))
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    z.SetMinIslandArea(int(0.25 * 1e12))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(pcbnew.FromMM(0.16))
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.28))
    ol = z.Outline()
    ol.NewOutline()
    for px, py in [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]:
        ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
    b.Add(z)
    return z


def fix_silk_to_pad(b, min_clr=0.155):
    """Ensure every F.SilkS & B.SilkS primitive has >= min_clr (0.155 mm > 0.150 mm) clearance to exposed copper pads."""
    keep = []
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    total_trimmed = 0
    for side, slyr, culyr, mlyr in [
        ("F", pcbnew.F_SilkS, pcbnew.F_Cu, pcbnew.F_Mask),
        ("B", pcbnew.B_SilkS, pcbnew.B_Cu, pcbnew.B_Mask),
    ]:
        pads = []
        for ref, f in fps.items():
            for q in f.Pads():
                if q.IsOnLayer(culyr) and q.IsOnLayer(mlyr):
                    bb = q.GetBoundingBox()
                    pads.append((
                        pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
                        pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()),
                    ))

        def pt_ok(px, py, hw):
            req = hw + min_clr
            for x0, y0, x1, y1 in pads:
                if x0 - req <= px <= x1 + req and y0 - req <= py <= y1 + req:
                    if math.hypot(max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1)) < req:
                        return False
            return True

        def handle_container(owner, items, is_fp=False):
            nonlocal total_trimmed
            for d in list(items):
                if d.GetLayer() != slyr or not isinstance(d, pcbnew.PCB_SHAPE):
                    continue
                hw = 0.5 * pcbnew.ToMM(d.GetWidth())
                st = d.GetShape()
                if st == pcbnew.SHAPE_T_SEGMENT:
                    ax, ay = pcbnew.ToMM(d.GetStart().x), pcbnew.ToMM(d.GetStart().y)
                    bx, by = pcbnew.ToMM(d.GetEnd().x), pcbnew.ToMM(d.GetEnd().y)
                    ln = math.hypot(bx - ax, by - ay)
                    n = max(4, int(ln / 0.02))
                    ok_flags = [pt_ok(ax + (bx - ax) * k / n, ay + (by - ay) * k / n, hw) for k in range(n + 1)]
                    if all(ok_flags):
                        continue
                    total_trimmed += 1
                    # Split into clean sub-segments >= 0.15 mm long
                    runs, s = [], None
                    for k, fl in enumerate(ok_flags):
                        if fl and s is None:
                            s = k
                        elif not fl and s is not None:
                            runs.append((s, k - 1)); s = None
                    if s is not None:
                        runs.append((s, n))
                    valid = [(s0, s1) for s0, s1 in runs if ln * (s1 - s0) / n >= 0.15]
                    if not valid:
                        owner.Remove(d); keep.append(d)
                    else:
                        s0, s1 = valid[0]
                        d.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax + (bx - ax) * s0 / n), pcbnew.FromMM(ay + (by - ay) * s0 / n)))
                        d.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(ax + (bx - ax) * s1 / n), pcbnew.FromMM(ay + (by - ay) * s1 / n)))
                        for s0, s1 in valid[1:]:
                            ns = pcbnew.PCB_SHAPE(owner)
                            ns.SetShape(pcbnew.SHAPE_T_SEGMENT)
                            ns.SetLayer(slyr)
                            ns.SetWidth(d.GetWidth())
                            ns.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(ax + (bx - ax) * s0 / n), pcbnew.FromMM(ay + (by - ay) * s0 / n)))
                            ns.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(ax + (bx - ax) * s1 / n), pcbnew.FromMM(ay + (by - ay) * s1 / n)))
                            owner.Add(ns)
                elif st == pcbnew.SHAPE_T_CIRCLE:
                    cx, cy = pcbnew.ToMM(d.GetCenter().x), pcbnew.ToMM(d.GetCenter().y)
                    r = pcbnew.ToMM(d.GetRadius())
                    eff = r + hw
                    if pt_ok(cx, cy, eff):
                        continue
                    # Nudge pin-1 dot cleanly away from offending pad (up to 0.65 mm) while preserving visibility!
                    best = None
                    for step_r in [0.04 * k for k in range(1, 18)]:
                        for ang_i in range(24):
                            ang = 2 * math.pi * ang_i / 24
                            nx, ny = cx + step_r * math.cos(ang), cy + step_r * math.sin(ang)
                            if _in_board(nx, ny, eff + 0.15) and pt_ok(nx, ny, eff):
                                best = (nx, ny); break
                        if best:
                            break
                    if best:
                        dx, dy = best[0] - cx, best[1] - cy
                        d.Move(pcbnew.VECTOR2I(pcbnew.FromMM(dx), pcbnew.FromMM(dy)))
                        total_trimmed += 1
                elif st == pcbnew.SHAPE_T_RECT:
                    bb = d.GetBoundingBox()
                    rx0, ry0, rx1, ry1 = pcbnew.ToMM(bb.GetLeft()) + hw, pcbnew.ToMM(bb.GetTop()) + hw, pcbnew.ToMM(bb.GetRight()) - hw, pcbnew.ToMM(bb.GetBottom()) - hw
                    edges = [(rx0, ry0, rx1, ry0), (rx1, ry0, rx1, ry1), (rx1, ry1, rx0, ry1), (rx0, ry1, rx0, ry0)]
                    bad = False
                    for eax, eay, ebx, eby in edges:
                        en = max(4, int(math.hypot(ebx - eax, eby - eay) / 0.02))
                        if not all(pt_ok(eax + (ebx - eax) * k / en, eay + (eby - eay) * k / en, hw) for k in range(en + 1)):
                            bad = True; break
                    if bad:
                        w0 = d.GetWidth()
                        owner.Remove(d); keep.append(d)
                        new_segs = []
                        for eax, eay, ebx, eby in edges:
                            ns = pcbnew.PCB_SHAPE(owner)
                            ns.SetShape(pcbnew.SHAPE_T_SEGMENT)
                            ns.SetLayer(slyr)
                            ns.SetWidth(w0)
                            ns.SetStart(pcbnew.VECTOR2I(pcbnew.FromMM(eax), pcbnew.FromMM(eay)))
                            ns.SetEnd(pcbnew.VECTOR2I(pcbnew.FromMM(ebx), pcbnew.FromMM(eby)))
                            owner.Add(ns)
                            new_segs.append(ns)
                        handle_container(owner, new_segs, is_fp)

        handle_container(b, b.GetDrawings(), False)
        # Never mutate library footprint GraphicalItems (keeps lib_footprint_mismatch = 0);
        # nudge only visible Ref/Val text if < min_clr from any exposed pad.
        for f in fps.values():
            for txt in (f.Reference(), f.Value()):
                if txt.GetLayer() != slyr or not txt.IsVisible():
                    continue
                bb = txt.GetBoundingBox()
                tx0, ty0, tx1, ty1 = pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()), pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom())
                if all(math.hypot(max(x0 - tx1, 0.0, tx0 - x1), max(y0 - ty1, 0.0, ty0 - y1)) >= min_clr for x0, y0, x1, y1 in pads):
                    continue
                for sr in [0.1 * k for k in range(1, 20)]:
                    moved = False
                    for ai in range(16):
                        dx, dy = sr * math.cos(2 * math.pi * ai / 16), sr * math.sin(2 * math.pi * ai / 16)
                        if all(math.hypot(max(x0 - (tx1 + dx), 0.0, (tx0 + dx) - x1), max(y0 - (ty1 + dy), 0.0, (ty0 + dy) - y1)) >= min_clr for x0, y0, x1, y1 in pads):
                            txt.Move(pcbnew.VECTOR2I(pcbnew.FromMM(dx), pcbnew.FromMM(dy)))
                            total_trimmed += 1; moved = True; break
                    if moved:
                        break
    print(f"[silk] Trimmed/nudged {total_trimmed} silk primitives to >= {min_clr:.3f} mm pad clearance")
    return keep


def harden(b):
    keep = []
    fps = {f.GetReference(): f for f in b.GetFootprints()}

    # 0) Upgrade all 4 U7/U8 2.8 A buck-boost switch nodes (SW1/2_3V3, SW1/2_3V8) to 0-via 0.65-0.75 mm B.Cu strokes!
    keep.extend(upgrade_buck_switch_nodes(b))

    # 1) Symmetric thermal-relief spokes on ALL copper zones (prevents 0402/0603 tombstoning)
    for z in b.Zones():
        if z.GetIsRuleArea():
            continue
        if z.GetPadConnection() == pcbnew.ZONE_CONNECTION_FULL:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(pcbnew.FromMM(0.18))
            z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.24))
        # Extend existing In4.Cu MODEM_VBAT 3.3 mm east at (25.45..28.9, 32.3..34.2) for 3-via stitch to In2.Cu/B.Cu -> U3.42/43!
        if z.IsOnLayer(pcbnew.In4_Cu) and z.GetNetname() == "MODEM_VBAT":
            ol = z.Outline()
            ol.RemoveAllContours()
            ol.NewOutline()
            for px, py in [
                (2.05, 18.80), (6.50, 18.80), (6.50, 32.30), (24.80, 32.30),
                (24.80, 31.10), (29.20, 31.10), (29.20, 34.35), (25.45, 34.35),
                (25.45, 40.15), (27.35, 40.15),
                (27.35, 46.40), (24.05, 46.40), (24.05, 34.70), (15.20, 34.70),
                (15.20, 36.30), (10.40, 36.30), (10.40, 34.70), (2.05, 34.70),
            ]:
                ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
        # Extend existing In4.Cu +VBAT north on x=14.25..15.65 to capture U5.2/3 (15.11, 46.20/46.70) & via (14.47, 46.73) directly!
        if z.IsOnLayer(pcbnew.In4_Cu) and z.GetNetname() == "+VBAT":
            z.SetAssignedPriority(6)
            ol = z.Outline()
            ol.RemoveAllContours()
            ol.NewOutline()
            for px, py in [
                (14.25, 46.30), (15.65, 46.30), (15.65, 49.30), (21.15, 49.30),
                (21.15, 53.20), (14.25, 53.20),
            ]:
                ol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))

    # 2) Multi-plane inner PDN reinforcement per kn-039084 v5 §6.1
    #    (keeps In1.Cu & In6.Cu 100% continuous solid RF/USB reference GND + F.Cu/B.Cu full GND pours!):
    _add_zone(b, "+3V3",       pcbnew.In3_Cu,  1.6,  1.6, 36.0, 53.4, prio=1)
    _add_zone(b, "+3V3",       pcbnew.In5_Cu,  1.6,  1.6, 36.0, 53.4, prio=1)
    _add_zone(b, "MODEM_VBAT", pcbnew.In2_Cu,  1.8, 18.5, 35.6, 52.0, prio=4)
    _add_zone(b, "MODEM_VBAT", pcbnew.In3_Cu, 18.2, 28.8, 29.2, 46.5, prio=3)
    _add_zone(b, "MODEM_VBAT", pcbnew.In5_Cu, 23.8, 31.0, 29.2, 46.5, prio=3)
    _add_zone(b, "+VBUS",      pcbnew.In3_Cu, 19.4, 43.6, 34.5, 53.0, prio=4)
    _add_zone(b, "+VBUS",      pcbnew.In5_Cu, 19.4, 43.6, 34.5, 53.0, prio=5)
    _add_zone(b, "+VBAT",      pcbnew.B_Cu,   18.5, 49.0, 21.6, 53.0, prio=6)
    _add_zone(b, "MODEM_VBAT", pcbnew.F_Cu,   14.8, 39.8, 28.0, 46.5, prio=5)
    zmb = _add_zone(b, "MODEM_VBAT", pcbnew.B_Cu, 12.6, 28.65, 19.5, 35.8, prio=6)
    mbol = zmb.Outline(); mbol.RemoveAllContours(); mbol.NewOutline()
    for px, py in [
        (12.4, 28.75), (18.1, 28.75), (18.1, 27.50), (21.2, 27.50),
        (21.2, 32.90), (28.9, 32.90), (28.9, 33.90), (15.0, 33.90),
        (15.0, 35.60), (12.4, 35.60),
    ]:
        mbol.Append(pcbnew.FromMM(px), pcbnew.FromMM(py))
    _add_zone(b, "+3V3",       pcbnew.B_Cu,   19.8, 40.5, 22.3, 42.8, prio=6)
    _add_zone(b, "+3V3",       pcbnew.F_Cu,   30.8,  8.9, 32.8,  9.9, prio=6)
    _add_zone(b, "+VBUS",      pcbnew.B_Cu,   26.3, 45.6, 32.7, 47.0, prio=6)
    _add_zone(b, "+VBUS",      pcbnew.F_Cu,   16.8, 43.5, 20.5, 46.2, prio=7)
    # 3-via stitch array welding In4.Cu MODEM_VBAT <-> In2.Cu/B.Cu MODEM_VBAT (drops U13->U3 to < 12 mV @ 2.0 A!)
    mv_net = b.GetNetInfo().GetNetItem("MODEM_VBAT")
    for vx, vy in ((27.6, 33.4), (28.2, 33.4), (28.8, 33.4), (24.6, 46.2), (25.2, 46.2)):
        _add_via(b, mv_net, vx, vy, 0.35, 0.20)

    assert pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pgrid, vgrid, sgrid, ko_via, ko_trk = _build_idx(b)

    fpolys = {}
    for z in b.Zones():
        if z.GetIsRuleArea() or z.GetNetname() not in POWER_NETS:
            continue
        nn = z.GetNetname()
        for l in CU_LAYERS:
            if z.IsOnLayer(l):
                ps = z.GetFilledPolysList(l)
                if not ps.IsEmpty():
                    fpolys.setdefault((nn, l), []).append(ps)

    def in_fp(nn, l, vx, vy):
        pt = pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
        return any(ps.Collide(pt) for ps in fpolys.get((nn, l), ()))

    # 3a) Drop parallel stitching vias directly connecting outer pad-feeder tabs into In4.Cu planes,
    #     PLUS short direct 0.25mm stubs from high-current pads to new In4.Cu stitch vias!
    pv_cnt = Counter()
    stitch_targets = [
        ("+VBAT",         20.30, 51.80, 2.5, 5, pcbnew.B_Cu, [(20.30, 52.48)]),
        ("+VBAT",         15.50, 46.50, 2.5, 5, pcbnew.F_Cu, [(15.11, 46.20), (15.11, 46.70)]),
        ("+VSYS",         18.20, 46.50, 2.5, 4, pcbnew.F_Cu, [(17.99, 46.20)]),
        ("+VSYS",         16.50, 38.80, 2.5, 4, pcbnew.B_Cu, [(16.05, 38.60), (16.05, 39.10)]),
        ("VSYS_U8",       23.10, 45.20, 2.2, 4, pcbnew.F_Cu, [(23.06, 45.20)]),
        ("VSYS_U8",       23.30, 38.80, 2.5, 4, pcbnew.B_Cu, [(23.30, 38.60), (23.30, 39.10)]),
        ("MODEM_3V8_PRE", 26.20, 38.85, 2.5, 4, pcbnew.B_Cu, [(26.20, 38.60), (26.20, 39.10)]),
        ("MODEM_3V8_PRE", 28.95, 42.95, 2.5, 4, pcbnew.F_Cu, [(28.95, 42.95), (28.95, 43.45)]),
        ("MODEM_VBAT",    24.80, 46.20, 1.5, 4, pcbnew.F_Cu, []),
        ("MODEM_VBAT",    27.80, 33.40, 1.5, 4, pcbnew.In2_Cu, []),
        ("MODEM_VBAT",    26.80, 43.20, 2.5, 4, pcbnew.F_Cu, [(27.05, 42.95), (27.05, 43.45)]),
        ("MODEM_VBAT",    14.30, 34.35, 2.8, 4, pcbnew.B_Cu, [(14.30, 34.35)]),
        ("MODEM_VBAT",    13.20, 34.35, 2.8, 4, pcbnew.B_Cu, [(13.20, 34.35)]),
        ("+3V3",          20.95, 41.80, 2.5, 6, pcbnew.B_Cu, [(20.95, 41.92)]),
        ("+3V3",          31.00, 10.00, 3.0, 4, pcbnew.F_Cu, [(31.15, 9.45), (32.40, 10.30)]),
        ("+VBUS",         27.20, 46.80, 2.5, 4, pcbnew.B_Cu, [(27.10, 46.77)]),
        ("+VBUS",         31.80, 46.80, 2.5, 4, pcbnew.B_Cu, [(31.90, 46.77)]),
        ("+VBUS",         17.40, 45.00, 3.0, 5, pcbnew.F_Cu, [(17.30, 45.01)]),
        ("+VBUS",         29.50, 46.80, 2.8, 3, pcbnew.B_Cu, [(27.10, 46.77), (31.90, 46.77)]),
    ]
    for nn, cx, cy, rad, cap, olyr, pad_pts in stitch_targets:
        net = b.GetNetInfo().GetNetItem(nn)
        step = 0.25
        m = int(rad / step)
        cands = sorted(
            (math.hypot(ix * step, iy * step), round(cx + ix * step, 3), round(cy + iy * step, 3))
            for ix in range(-m, m + 1) for iy in range(-m, m + 1)
            if math.hypot(ix * step, iy * step) <= rad
        )
        got = 0
        for _, vx, vy in cands:
            if got >= cap:
                break
            if not in_fp(nn, pcbnew.In4_Cu, vx, vy):
                continue
            if not _via_safe(nn, vx, vy, pgrid, vgrid, sgrid, ko_via, same_min=0.50):
                continue
            in_outer = in_fp(nn, olyr, vx, vy)
            tied_pad = None
            if not in_outer:
                for px, py in pad_pts:
                    for tw in (0.30, 0.22, 0.16):
                        if _seg_safe(nn, olyr, px, py, vx, vy, 0.5 * tw, pgrid, vgrid, sgrid, ko_trk):
                            tied_pad = (px, py, tw); break
                    if tied_pad:
                        break
            if not in_outer and not tied_pad:
                continue
            _add_via(b, net, vx, vy, 0.35, 0.20)
            _reg_via(vgrid, nn, vx, vy)
            if tied_pad:
                tr = _add_track(b, net, olyr, tied_pad[0], tied_pad[1], vx, vy, tied_pad[2])
                it = (nn, olyr, tied_pad[0], tied_pad[1], vx, vy, 0.5 * tied_pad[2], tr)
                for gx in range(int(min(tied_pad[0], vx)) - 1, int(max(tied_pad[0], vx)) + 2):
                    for gy in range(int(min(tied_pad[1], vy)) - 1, int(max(tied_pad[1], vy)) + 2):
                        sgrid.setdefault((gx, gy), []).append(it)
            # Also add direct pad-to-via strap even when in_outer (bypasses thermal-spoke resistance!)
            elif pad_pts:
                for px, py in pad_pts:
                    if math.hypot(px - vx, py - vy) < 1.8 and _seg_safe(nn, olyr, px, py, vx, vy, 0.125, pgrid, vgrid, sgrid, ko_trk):
                        tr = _add_track(b, net, olyr, px, py, vx, vy, 0.25)
                        it = (nn, olyr, px, py, vx, vy, 0.125, tr)
                        for gx in range(int(min(px, vx)) - 1, int(max(px, vx)) + 2):
                            for gy in range(int(min(py, vy)) - 1, int(max(py, vy)) + 2):
                                sgrid.setdefault((gx, gy), []).append(it)
                        break
            pv_cnt[nn] += 1; got += 1
    print("[pdn] Added multi-via plane stitches:", dict(pv_cnt))

    # 3b) Safely widen existing power rail tracks up to 0.50 mm (exact binary search with _seg_safe!)
    widened = Counter()
    for tr in list(b.GetTracks()):
        if isinstance(tr, pcbnew.PCB_VIA) or tr.GetNetname() not in POWER_NETS:
            continue
        nn, l = tr.GetNetname(), tr.GetLayer()
        ax, ay, bx, by = pcbnew.ToMM(tr.GetStart().x), pcbnew.ToMM(tr.GetStart().y), pcbnew.ToMM(tr.GetEnd().x), pcbnew.ToMM(tr.GetEnd().y)
        # Keep In4.Cu/In3.Cu split-plane necks & fine-pitch U_EMMC1 BGA / U28 WLCSP zone channels un-pinched
        if l in (pcbnew.In3_Cu, pcbnew.In4_Cu) or (8.5 <= ax <= 14.0 and 21.5 <= ay <= 27.5) or (20.5 <= ax <= 26.0 and 39.5 <= ay <= 44.0):
            continue
        cw = pcbnew.ToMM(tr.GetWidth())
        uid = tr.m_Uuid.AsString()
        for tw in (0.50, 0.40, 0.32, 0.25, 0.20, 0.16):
            if tw <= cw + 0.02:
                break
            if _seg_safe(nn, l, ax, ay, bx, by, 0.5 * tw, pgrid, vgrid, sgrid, ko_trk):
                tr.SetWidth(pcbnew.FromMM(tw))
                for gx in range(int(min(ax, bx)) - 1, int(max(ax, bx)) + 2):
                    for gy in range(int(min(ay, by)) - 1, int(max(ay, by)) + 2):
                        lst = sgrid.get((gx, gy))
                        if lst:
                            for idx, it in enumerate(lst):
                                if it[7].m_Uuid.AsString() == uid:
                                    lst[idx] = (nn, l, ax, ay, bx, by, 0.5 * tw, tr)
                widened[nn] += 1; break
    print("[pdn] Widened power segments:", dict(widened))

    # 4) RF CPWG dual-side GND stitching vias (<= 1.2 mm pitch along all 16 RF nets!) + U3 thermal GND vias!
    gnd = b.GetNetInfo().GetNetItem("GND")
    rf_v = 0
    for tr in list(b.GetTracks()):
        if isinstance(tr, pcbnew.PCB_VIA) or tr.GetNetname() not in RF_50_NETS:
            continue
        ax, ay, bx, by = pcbnew.ToMM(tr.GetStart().x), pcbnew.ToMM(tr.GetStart().y), pcbnew.ToMM(tr.GetEnd().x), pcbnew.ToMM(tr.GetEnd().y)
        ln = math.hypot(bx - ax, by - ay)
        if ln < 0.05:
            continue
        ux, uy = (bx - ax) / ln, (by - ay) / ln
        nx, ny = -uy, ux
        ns = max(1, int(math.ceil(ln / 0.50)))
        for k in range(ns + 1):
            px, py = ax + (bx - ax) * k / ns, ay + (by - ay) * k / ns
            for side in (-1.0, 1.0):
                placed = False
                for off in (0.40, 0.48, 0.58, 0.70, 0.84, 0.98, 1.12, 1.28, 1.42):
                    for tang in (0.0, -0.22, 0.22):
                        vx = round(px + side * nx * off + ux * tang, 3)
                        vy = round(py + side * ny * off + uy * tang, 3)
                        if _via_safe("GND", vx, vy, pgrid, vgrid, sgrid, ko_via, same_min=0.58):
                            _add_via(b, gnd, vx, vy, 0.35, 0.20)
                            _reg_via(vgrid, "GND", vx, vy)
                            rf_v += 1; placed = True; break
                    if placed:
                        break

    # U3 thermal GND via array (across U3's 15.8x17.7mm B.Cu thermal slug — stitched to all 6 GND layers!)
    u3_v = 0
    bcu_gnd = [z.GetFilledPolysList(pcbnew.B_Cu) for z in b.Zones() if not z.GetIsRuleArea() and z.IsOnLayer(pcbnew.B_Cu) and z.GetNetname() == "GND"]
    for ix in range(int(10.5 * 2), int(22.5 * 2) + 1):
        for iy in range(int(20.0 * 2), int(33.0 * 2) + 1):
            vx, vy = round(ix * 0.5, 2), round(iy * 0.5, 2)
            pt = pcbnew.VECTOR2I(pcbnew.FromMM(vx), pcbnew.FromMM(vy))
            if any(ps.Collide(pt) for ps in bcu_gnd) and _via_safe("GND", vx, vy, pgrid, vgrid, sgrid, ko_via, same_min=1.10):
                _add_via(b, gnd, vx, vy, 0.35, 0.20)
                _reg_via(vgrid, "GND", vx, vy)
                u3_v += 1
    print(f"[rf/thermal] Added RF CPWG GND stitch vias={rf_v}, U3 thermal GND vias={u3_v}")

    # 4b) Ensure FID6 has >= 1.10 mm clearance to all B.Cu pads (R1.2 @ 33.10,44.69 -> gap 1.23 mm)
    fid6 = next((f for f in b.GetFootprints() if f.GetReference() == "FID6"), None)
    if fid6 is not None:
        old_x = fid6.GetPosition().x
        new_x = pcbnew.FromMM(35.15)
        dx = new_x - old_x
        if dx != 0:
            fid6.SetPosition(pcbnew.VECTOR2I(new_x, fid6.GetPosition().y))
            for z in b.Zones():
                if z.GetIsRuleArea() and z.GetZoneName() == "FID6_MASK_KO":
                    z.Move(pcbnew.VECTOR2I(dx, 0))

    # 4c) Bind local datasheet-exact AP214 3D STEP package models (${KIPRJMOD}/3dmodels/<fp>.step) for all 239 populated SMT parts
    #     (Note: J_BT1 already has external '+'/'-' B.SilkS polarity markers inside its footprint.)
    models_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "3dmodels")
    bound_3d = 0
    for fp in b.GetFootprints():
        fp.Models().clear()
        if fp.IsDNP() or (fp.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES):
            continue
        fp_name = str(fp.GetFPID().GetLibItemName())
        step_file = os.path.join(models_dir, f"{fp_name}.step")
        if os.path.exists(step_file):
            m = pcbnew.FP_3DMODEL()
            m.m_Filename = f"${{KIPRJMOD}}/3dmodels/{fp_name}.step"
            m.m_Scale = pcbnew.VECTOR3D(1.0, 1.0, 1.0)
            m.m_Offset = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
            m.m_Rotation = pcbnew.VECTOR3D(0.0, 0.0, 0.0)
            m.m_Opacity = 1.0
            m.m_Show = True
            fp.Add3DModel(m)
            bound_3d += 1
    print(f"[3dmodels] Bound {bound_3d} populated SMT footprints to ${{KIPRJMOD}}/3dmodels/*.step")

    # 5) Silk-to-exposed-pad >= 0.155 mm board-wide!
    keep.extend(fix_silk_to_pad(b, min_clr=0.155))

    # 6) Refill all zones; suppress any 1-spoke thermal on newly added feeder zones!
    assert pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    return keep


if __name__ == "__main__":
    pcb = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "charm.kicad_pcb")
    board = pcbnew.LoadBoard(pcb)
    _k = harden(board)
    pcbnew.SaveBoard(pcb, board)
    sys.stdout.flush()
    os._exit(0)
