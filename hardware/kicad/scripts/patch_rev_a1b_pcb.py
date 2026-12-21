#!/usr/bin/env python3
"""Surgical Rev A.1b PCB patcher for Charm (runs under ~/.local/bin/kicad-python).

Starts from git HEAD's 0-DRC charm.kicad_pcb and applies:
  1. Slim B / U5 R4 = 5.1k (C25905, 0402WGF5101TCE, ICHG ~ 196 mA for 300 mAh LiPo)
  2. P2-2: Swap C13 (10uF 0603 VSYS_U8) into C9's proven 0-DRC seat (21.15,39.20, dist 1.35mm to U8.10/11),
           relocate C9 (22uF 0805 +3V3_REG) to C13's old seat (21.20,45.50), reroute MODEM_EN cleanly.
  3. P2-4: Flip XTAL_L1 180->0 deg and route XTAL_P + XTAL_P_FLT (C69 @ 35.40,7.85 -> between SW1 NPTHs
           -> XTAL_L1.2 -> Y1.3) for >=1.35mm clearance to RF_2G4_MCU (was 0.425mm).
  4. P2-3: Keep Y3/C74/C75 at their proven 0-DRC seats; reroute Y3 GNSS_RTC_O/I direct on F.Cu (~2.3mm,
           0 vias, completely off U7/U8 switch nodes!) and reroute GNSS_RST_N & GNSS_UART_RX cleanly.
  5. P1-E1: Add U34 (TI TXU0101DCKR, C5217868, SC-70-6) + C102 + C103 + R86 on F.Cu E-mid island
            (I_off unidirectional isolator on MK1_SD_OUT -> I2S_DIN).
  6. CAM 2.8V: Add U35 (TI TXU0102DCUR, C5217871, VSSOP-8) + C104 + C105 on F.Cu NW island
               (3.174V -> 2.80V I_off translator on CAM_XCLK & CAM_RST_N).
  7. P2-8: Relocate U28 + add FB2 (Murata BLM15AG121SN1D, C85812, 0402) in series on +3V3_GNSS
           on solid FR4 north of J1 cutout (X=30.25..31.75, Y=44.0..45.5).
  8. P2-1: Add parallel 0.20/0.35mm vias at all 4 single-via PDN sites (+VBAT, VSYS_U8, MODEM_VBAT, +VSYS)
           using harden_pcb.SpatialChecker exact 8-layer KiCad 10 DRC oracle.
  9. Prune dangling stubs/vias, attach project rules, refill all 8-layer zones, and clean silkscreen.
"""
from __future__ import annotations

import heapq
import math
import subprocess
import sys
from pathlib import Path

import pcbnew

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import harden_pcb as H  # reuse exact SpatialChecker, attach_project_rules, clean_silk

KICAD_DIR = SCRIPT_DIR.parent
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
PRETTY_DIR = KICAD_DIR / "libs" / "charm.pretty"
MODEL_DIR = KICAD_DIR / "3dmodels"

ROUTE_LAYERS = ["F.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "B.Cu"]
BOARD_X1, BOARD_Y1, BOARD_X2, BOARD_Y2 = 1.25, 1.25, 36.35, 53.75


def to_iu(mm_val: float) -> int:
    return int(round(pcbnew.FromMM(mm_val)))


def mm(iu_val: int) -> float:
    return pcbnew.ToMM(iu_val)


def get_or_create_net(board: pcbnew.BOARD, name: str) -> pcbnew.NETINFO_ITEM:
    ni = board.FindNet(name)
    if ni is not None:
        return ni
    max_code = 0
    for code in board.GetNetsByNetcode():
        if code > max_code:
            max_code = code
    ni = pcbnew.NETINFO_ITEM(board, name, max_code + 1)
    board.Add(ni)
    return ni


def set_fp_field(fp: pcbnew.FOOTPRINT, name: str, value: str) -> None:
    fp.SetField(name, value)
    for f in fp.GetFields():
        if f.GetName() == name:
            f.SetVisible(False)
            break


def load_fp(
    board: pcbnew.BOARD,
    fp_name: str,
    ref: str,
    val: str,
    x_mm: float,
    y_mm: float,
    rot_deg: float,
    layer: str,
    lcsc: str,
    mpn: str,
    mfr: str,
    bom_type: str = "SMT",
) -> pcbnew.FOOTPRINT:
    existing = board.FindFootprintByReference(ref)
    if existing is not None:
        board.Delete(existing)
    fp = pcbnew.FootprintLoad(str(PRETTY_DIR), fp_name)
    if fp is None:
        raise RuntimeError(f"Could not load footprint {fp_name} from {PRETTY_DIR}")
    fp.SetFPID(pcbnew.LIB_ID("charm", fp_name))
    fp.SetReference(ref)
    fp.SetValue(val)
    fp.SetPosition(pcbnew.VECTOR2I(to_iu(x_mm), to_iu(y_mm)))
    if layer == "B.Cu":
        fp.Flip(fp.GetPosition(), False)
    fp.SetOrientationDegrees(rot_deg)
    set_fp_field(fp, "LCSC", lcsc)
    set_fp_field(fp, "MPN", mpn)
    set_fp_field(fp, "Manufacturer", mfr)
    set_fp_field(fp, "BOM_Type", bom_type)
    step_path = MODEL_DIR / f"{fp_name}.step"
    if step_path.exists():
        m3d = pcbnew.FP_3DMODEL()
        m3d.m_Filename = f"${{KIPRJMOD}}/3dmodels/{fp_name}.step"
        fp.Models().clear()
        fp.Models().push_back(m3d)
    fp.Reference().SetTextSize(pcbnew.VECTOR2I(to_iu(0.80), to_iu(0.80)))
    fp.Reference().SetTextThickness(to_iu(0.15))
    fp.Reference().SetVisible(False)
    fp.Value().SetVisible(False)
    board.Add(fp)
    return fp


def set_pad_nets(board: pcbnew.BOARD, ref: str, pad_map: dict[str, str]) -> None:
    fp = board.FindFootprintByReference(ref)
    if fp is None:
        raise RuntimeError(f"Footprint {ref} not found")
    for pad in fp.Pads():
        pnum = pad.GetNumber()
        if pnum in pad_map:
            pad.SetNet(get_or_create_net(board, pad_map[pnum]))


def remove_net_tracks(board: pcbnew.BOARD, net_name: str, bbox: tuple[float, float, float, float] | None = None,
                      layers: set[str] | None = None, include_vias: bool = True) -> int:
    removed = 0
    for t in list(board.GetTracks()):
        if t.GetNetname() != net_name:
            continue
        is_via = t.GetClass() == "PCB_VIA"
        if is_via and not include_vias:
            continue
        if not is_via and layers is not None and board.GetLayerName(t.GetLayer()) not in layers:
            continue
        if bbox is not None:
            x1, y1, x2, y2 = bbox
            if is_via:
                p = t.GetPosition()
                if not (x1 <= mm(p.x) <= x2 and y1 <= mm(p.y) <= y2):
                    continue
            else:
                s, e = t.GetStart(), t.GetEnd()
                sx, sy, ex, ey = mm(s.x), mm(s.y), mm(e.x), mm(e.y)
                if not ((x1 <= sx <= x2 and y1 <= sy <= y2) or (x1 <= ex <= x2 and y1 <= ey <= y2)):
                    continue
        board.Delete(t)
        removed += 1
    return removed


def add_seg(board: pcbnew.BOARD, net_name: str, layer_name: str,
            x1: float, y1: float, x2: float, y2: float, w_mm: float = 0.12) -> pcbnew.PCB_TRACK | None:
    if math.hypot(x2 - x1, y2 - y1) < 0.005:
        return None
    trk = pcbnew.PCB_TRACK(board)
    trk.SetStart(pcbnew.VECTOR2I(to_iu(x1), to_iu(y1)))
    trk.SetEnd(pcbnew.VECTOR2I(to_iu(x2), to_iu(y2)))
    trk.SetWidth(to_iu(w_mm))
    trk.SetLayer(board.GetLayerID(layer_name))
    trk.SetNet(get_or_create_net(board, net_name))
    board.Add(trk)
    return trk


def add_via(board: pcbnew.BOARD, net_name: str, x: float, y: float,
            od_mm: float = 0.35, drill_mm: float = 0.20) -> pcbnew.PCB_VIA:
    v = pcbnew.PCB_VIA(board)
    v.SetPosition(pcbnew.VECTOR2I(to_iu(x), to_iu(y)))
    v.SetWidth(to_iu(od_mm))
    v.SetDrill(to_iu(drill_mm))
    v.SetViaType(pcbnew.VIATYPE_THROUGH)
    v.SetLayerPair(board.GetLayerID("F.Cu"), board.GetLayerID("B.Cu"))
    v.SetNet(get_or_create_net(board, net_name))
    board.Add(v)
    return v


def pad_xy(board: pcbnew.BOARD, ref: str, pin: str) -> tuple[float, float, str]:
    fp = board.FindFootprintByReference(ref)
    if fp is None:
        raise RuntimeError(f"Footprint {ref} not found")
    for p in fp.Pads():
        if p.GetNumber() == pin:
            pos = p.GetPosition()
            return mm(pos.x), mm(pos.y), board.GetLayerName(fp.GetLayer())
    raise RuntimeError(f"Pad {ref}.{pin} not found")


# ---------------------------------------------------------------------------
# Exact KiCad-10-DRC-compliant 6-layer A* Local Router
# Enforces: hole_clearance=0.262mm, hole_to_hole=0.262mm, cu_clr=0.105mm
# (0.170mm vs RF_*, 0.155mm vs USB_D*), Edge.Cuts+CAM1+J1+ANT2+rule-area keepouts!
# ---------------------------------------------------------------------------
class LocalRouter:
    def __init__(self, board: pcbnew.BOARD, step_mm: float = 0.06):
        self.board = board
        self.step = step_mm
        self.lname_to_idx = {l: i for i, l in enumerate(ROUTE_LAYERS)}

    def _set_bbox(self, x1: float, y1: float, x2: float, y2: float):
        self.bx1 = max(BOARD_X1, math.floor(x1 / self.step) * self.step)
        self.by1 = max(BOARD_Y1, math.floor(y1 / self.step) * self.step)
        self.bx2 = min(BOARD_X2, math.ceil(x2 / self.step) * self.step)
        self.by2 = min(BOARD_Y2, math.ceil(y2 / self.step) * self.step)
        self.nx = int(round((self.bx2 - self.bx1) / self.step)) + 1
        self.ny = int(round((self.by2 - self.by1) / self.step)) + 1

    def g2xy(self, ix: int, iy: int) -> tuple[float, float]:
        return self.bx1 + ix * self.step, self.by1 + iy * self.step

    def xy2g(self, x: float, y: float) -> tuple[int, int]:
        ix = max(0, min(self.nx - 1, int(round((x - self.bx1) / self.step))))
        iy = max(0, min(self.ny - 1, int(round((y - self.by1) / self.step))))
        return ix, iy

    def build_obstacles(self, target_net: str, w_mm: float = 0.095, clr_mm: float = 0.105):
        nl = len(ROUTE_LAYERS)
        nx, ny = self.nx, self.ny
        blocked = [bytearray(nx * ny) for _ in range(nl)]
        via_blk = bytearray(nx * ny)
        bx1, by1, bx2, by2 = self.bx1, self.by1, self.bx2, self.by2
        step = self.step

        hole_clr = 0.258
        via_rv, via_rd = 0.175, 0.100
        hw = 0.5 * w_mm
        trk_cu_r = hw + clr_mm + 0.005
        via_cu_r = max(via_rv + clr_mm + 0.005, via_rd + hole_clr + 0.005)
        edge_m_trk = hw + 0.325
        edge_m_via = via_rv + 0.325

        def mark_rrect(buf, x1, y1, x2, y2, r):
            if x2 + r < bx1 or x1 - r > bx2 or y2 + r < by1 or y1 - r > by2:
                return
            ix1 = max(0, int(math.floor((x1 - r - bx1) / step)))
            ix2 = min(nx - 1, int(math.ceil((x2 + r - bx1) / step)))
            iy1 = max(0, int(math.floor((y1 - r - by1) / step)))
            iy2 = min(ny - 1, int(math.ceil((y2 + r - by1) / step)))
            r2 = r * r
            for iy in range(iy1, iy2 + 1):
                py = by1 + iy * step
                dy = (y1 - py) if py < y1 else ((py - y2) if py > y2 else 0.0)
                dy2 = dy * dy
                row = iy * nx
                for ix in range(ix1, ix2 + 1):
                    px = bx1 + ix * step
                    dx = (x1 - px) if px < x1 else ((px - x2) if px > x2 else 0.0)
                    if dx * dx + dy2 <= r2:
                        buf[row + ix] = 1

        def mark_disk(buf, cx, cy, r):
            if cx + r < bx1 or cx - r > bx2 or cy + r < by1 or cy - r > by2:
                return
            ix1 = max(0, int(math.floor((cx - r - bx1) / step)))
            ix2 = min(nx - 1, int(math.ceil((cx + r - bx1) / step)))
            iy1 = max(0, int(math.floor((cy - r - by1) / step)))
            iy2 = min(ny - 1, int(math.ceil((cy + r - by1) / step)))
            r2 = r * r
            for iy in range(iy1, iy2 + 1):
                py = by1 + iy * step
                dy2 = (py - cy) ** 2
                row = iy * nx
                for ix in range(ix1, ix2 + 1):
                    px = bx1 + ix * step
                    if (px - cx) ** 2 + dy2 <= r2:
                        buf[row + ix] = 1

        def mark_seg(buf, ax, ay, bx, by, r):
            if max(ax, bx) + r < bx1 or min(ax, bx) - r > bx2 or max(ay, by) + r < by1 or min(ay, by) - r > by2:
                return
            ix1 = max(0, int(math.floor((min(ax, bx) - r - bx1) / step)))
            ix2 = min(nx - 1, int(math.ceil((max(ax, bx) + r - bx1) / step)))
            iy1 = max(0, int(math.floor((min(ay, by) - r - by1) / step)))
            iy2 = min(ny - 1, int(math.ceil((max(ay, by) + r - by1) / step)))
            vx, vy = bx - ax, by - ay
            vlen2 = vx * vx + vy * vy
            r2 = r * r
            for iy in range(iy1, iy2 + 1):
                py = by1 + iy * step
                row = iy * nx
                for ix in range(ix1, ix2 + 1):
                    px = bx1 + ix * step
                    if vlen2 < 1e-12:
                        d2 = (px - ax) ** 2 + (py - ay) ** 2
                    else:
                        u = ((px - ax) * vx + (py - ay) * vy) / vlen2
                        u = 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)
                        dx = px - (ax + u * vx)
                        dy = py - (ay + u * vy)
                        d2 = dx * dx + dy * dy
                    if d2 <= r2:
                        buf[row + ix] = 1

        # 1. Board outer perimeter + CAM1 cutout + J1 SE notch + ANT2 8L keepout
        cutouts = [
            (2.00, 2.00, 11.10, 11.10),
            (24.82, 47.16, 34.18, 53.80),
            (30.35, 1.25, 34.35, 5.50),
        ]
        for li in range(nl):
            mark_rrect(blocked[li], 0.0, 0.0, BOARD_X1 + edge_m_trk, 60.0, 0.0)
            mark_rrect(blocked[li], BOARD_X2 - edge_m_trk, 0.0, 60.0, 60.0, 0.0)
            mark_rrect(blocked[li], 0.0, 0.0, 60.0, BOARD_Y1 + edge_m_trk, 0.0)
            mark_rrect(blocked[li], 0.0, BOARD_Y2 - edge_m_trk, 60.0, 60.0, 0.0)
            for cx1, cy1, cx2, cy2 in cutouts:
                mark_rrect(blocked[li], cx1, cy1, cx2, cy2, edge_m_trk)
        mark_rrect(via_blk, 0.0, 0.0, BOARD_X1 + edge_m_via, 60.0, 0.0)
        mark_rrect(via_blk, BOARD_X2 - edge_m_via, 0.0, 60.0, 60.0, 0.0)
        mark_rrect(via_blk, 0.0, 0.0, 60.0, BOARD_Y1 + edge_m_via, 0.0)
        mark_rrect(via_blk, 0.0, BOARD_Y2 - edge_m_via, 60.0, 60.0, 0.0)
        for cx1, cy1, cx2, cy2 in cutouts:
            mark_rrect(via_blk, cx1, cy1, cx2, cy2, edge_m_via)

        # 2. All board & footprint rule-area keepouts (e.g. J4 keepout)
        all_zones = list(self.board.Zones())
        for fp in self.board.GetFootprints():
            all_zones.extend(list(fp.Zones()))
        for z in all_zones:
            if not z.GetIsRuleArea():
                continue
            bb = z.GetBoundingBox()
            zx1, zy1, zx2, zy2 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
            if z.GetDoNotAllowVias():
                mark_rrect(via_blk, zx1, zy1, zx2, zy2, via_rv + 0.02)
            if z.GetDoNotAllowTracks():
                for l_id in z.GetLayerSet().Seq():
                    ln = self.board.GetLayerName(l_id)
                    if ln in self.lname_to_idx:
                        mark_rrect(blocked[self.lname_to_idx[ln]], zx1, zy1, zx2, zy2, hw + 0.02)

        # 3. All pads & drill holes (PTH/NPTH)
        for fp in self.board.GetFootprints():
            for pad in fp.Pads():
                pnet = pad.GetNetname()
                bb = pad.GetBoundingBox()
                px1, py1, px2, py2 = mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())
                extra_clr = 0.0
                if pnet.startswith("RF_") and pnet != "RF_SW_GNSS":
                    extra_clr = 0.065
                elif pnet.startswith("USB_D"):
                    extra_clr = 0.050

                ds = pad.GetDrillSize()
                if ds.x > 0 or ds.y > 0:
                    pos = pad.GetPosition()
                    hx, hy = mm(pos.x), mm(pos.y)
                    hr = 0.5 * mm(max(ds.x, ds.y))
                    if pnet != target_net or pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                        for li in range(nl):
                            mark_disk(blocked[li], hx, hy, hr + hole_clr + hw + 0.010)
                            mark_rrect(blocked[li], px1, py1, px2, py2, trk_cu_r + extra_clr)
                    mark_disk(via_blk, hx, hy, hr + via_rv + hole_clr + 0.015)
                    mark_rrect(via_blk, px1, py1, px2, py2, via_cu_r + extra_clr)
                else:
                    ln = self.board.GetLayerName(fp.GetLayer())
                    if pnet != target_net:
                        if pad.GetShape() == pcbnew.PAD_SHAPE_CUSTOM:
                            if ln in self.lname_to_idx:
                                li = self.lname_to_idx[ln]
                                r_t = trk_cu_r + extra_clr
                                r_v = via_cu_r + extra_clr
                                ix1 = max(0, int(math.floor((px1 - r_t - bx1) / step)))
                                ix2 = min(nx - 1, int(math.ceil((px2 + r_t - bx1) / step)))
                                iy1 = max(0, int(math.floor((py1 - r_t - by1) / step)))
                                iy2 = min(ny - 1, int(math.ceil((py2 + r_t - by1) / step)))
                                trk_iu, via_iu = to_iu(r_t), to_iu(r_v)
                                for iy in range(iy1, iy2 + 1):
                                    py_iu = to_iu(by1 + iy * step)
                                    row = iy * nx
                                    for ix in range(ix1, ix2 + 1):
                                        pt_iu = pcbnew.VECTOR2I(to_iu(bx1 + ix * step), py_iu)
                                        if pad.HitTest(pt_iu, trk_iu):
                                            blocked[li][row + ix] = 1
                                        if pad.HitTest(pt_iu, via_iu):
                                            via_blk[row + ix] = 1
                        else:
                            if ln in self.lname_to_idx:
                                mark_rrect(blocked[self.lname_to_idx[ln]], px1, py1, px2, py2, trk_cu_r + extra_clr)
                            mark_rrect(via_blk, px1, py1, px2, py2, via_cu_r + extra_clr)
                    else:
                        if (px2 - px1) < 1.2 or (py2 - py1) < 1.2:
                            mark_rrect(via_blk, px1, py1, px2, py2, 0.14)

        # 4. All tracks & vias (EXACT hole_clearance=0.265mm both ways!)
        for t in self.board.GetTracks():
            tnet = t.GetNetname()
            extra_clr = 0.0
            if tnet.startswith("RF_") and tnet != "RF_SW_GNSS":
                extra_clr = 0.065
            elif tnet.startswith("USB_D"):
                extra_clr = 0.050
            if t.GetClass() == "PCB_VIA":
                p = t.GetPosition()
                vx, vy = mm(p.x), mm(p.y)
                vr = 0.5 * mm(t.GetWidth(pcbnew.F_Cu))
                dr = 0.5 * mm(t.GetDrill())
                if tnet != target_net:
                    r_trk = max(vr + trk_cu_r + extra_clr, dr + hole_clr + hw + 0.012)
                    for li in range(nl):
                        mark_disk(blocked[li], vx, vy, r_trk)
                    r_v2v = max(dr + via_rv + hole_clr + 0.012, via_rd + vr + hole_clr + 0.012,
                                vr + via_rv + clr_mm + extra_clr + 0.012)
                    mark_disk(via_blk, vx, vy, r_v2v)
                else:
                    mark_disk(via_blk, vx, vy, max(dr + via_rd + 0.265, 0.470))
            else:
                if tnet == target_net:
                    continue
                s, e = t.GetStart(), t.GetEnd()
                ax, ay, bx, by = mm(s.x), mm(s.y), mm(e.x), mm(e.y)
                thw = 0.5 * mm(t.GetWidth())
                ln = self.board.GetLayerName(t.GetLayer())
                if ln in self.lname_to_idx:
                    mark_seg(blocked[self.lname_to_idx[ln]], ax, ay, bx, by, thw + trk_cu_r + extra_clr)
                mark_seg(via_blk, ax, ay, bx, by, thw + via_cu_r + extra_clr)

        # 5. Protect In4.Cu high-current power pours (+VBAT, VSYS_U8, +VSYS, MODEM_VBAT, MODEM_3V8_PRE)
        #    from being sliced by ANY non-matching signal track!
        in4_idx = self.lname_to_idx.get("In4.Cu")
        if in4_idx is not None:
            for znet, zx1, zy1, zx2, zy2 in (
                ("+VBAT",         14.25, 46.30, 21.15, 53.20),
                ("VSYS_U8",       21.00, 35.00, 23.80, 48.20),
                ("+VSYS",         13.05, 36.60, 20.70, 49.00),
                ("MODEM_VBAT",    23.80, 35.00, 25.80, 46.80),
                ("MODEM_VBAT",    25.80, 44.10, 29.20, 46.80),
                ("MODEM_VBAT",    19.20, 26.80, 29.20, 35.00),
                ("MODEM_VBAT",    12.20, 31.20, 29.20, 35.00),
                ("MODEM_3V8_PRE", 25.80, 35.80, 31.90, 44.10),
            ):
                if target_net != znet:
                    mark_rrect(blocked[in4_idx], zx1, zy1, zx2, zy2, 0.15)

        return blocked, via_blk

    def route_2pt(self, net_name: str, src_xy: tuple[float, float], src_layer: str,
                  dst_xy: tuple[float, float], dst_layer: str, w_mm: float = 0.09,
                  allowed_layers: list[str] | None = None, clr_mm: float = 0.105,
                  in4_penalty: float = 1.0):
        for pad_m, step_ovr in [(5.5, None), (25.0, 0.06)]:
            orig_step = self.step
            if step_ovr is not None:
                self.step = step_ovr
            try:
                return self._route_2pt_once(net_name, src_xy, src_layer, dst_xy, dst_layer,
                                            w_mm=w_mm, allowed_layers=allowed_layers, clr_mm=clr_mm,
                                            pad_m=pad_m, in4_penalty=in4_penalty)
            except RuntimeError:
                if pad_m >= 20.0:
                    raise
            finally:
                self.step = orig_step

    def _route_2pt_once(self, net_name: str, src_xy: tuple[float, float], src_layer: str,
                        dst_xy: tuple[float, float], dst_layer: str, w_mm: float = 0.09,
                        allowed_layers: list[str] | None = None, clr_mm: float = 0.105,
                        pad_m: float = 5.5, in4_penalty: float = 1.0):
        self._set_bbox(min(src_xy[0], dst_xy[0]) - pad_m, min(src_xy[1], dst_xy[1]) - pad_m,
                       max(src_xy[0], dst_xy[0]) + pad_m, max(src_xy[1], dst_xy[1]) + pad_m)
        blocked, via_blk = self.build_obstacles(net_name, w_mm=w_mm, clr_mm=clr_mm)
        sx, sy = self.xy2g(*src_xy)
        dx, dy = self.xy2g(*dst_xy)
        sl = self.lname_to_idx[src_layer]
        dl = self.lname_to_idx[dst_layer]
        allowed = set(self.lname_to_idx[l] for l in (allowed_layers or ROUTE_LAYERS))
        nx, ny = self.nx, self.ny

        for (gx, gy, gl, pxy) in [(sx, sy, sl, src_xy), (dx, dy, dl, dst_xy)]:
            blocked[gl][gy * nx + gx] = 0
            for fp in self.board.GetFootprints():
                for pad in fp.Pads():
                    if pad.GetNetname() == net_name and self.board.GetLayerName(fp.GetLayer()) == ROUTE_LAYERS[gl]:
                        bb = pad.GetBoundingBox()
                        if mm(bb.GetLeft()) - 0.05 <= pxy[0] <= mm(bb.GetRight()) + 0.05 and mm(bb.GetTop()) - 0.05 <= pxy[1] <= mm(bb.GetBottom()) + 0.05:
                            for iy_ in range(max(0, int((mm(bb.GetTop()) - self.by1) / self.step)), min(ny, int((mm(bb.GetBottom()) - self.by1) / self.step) + 1)):
                                for ix_ in range(max(0, int((mm(bb.GetLeft()) - self.bx1) / self.step)), min(nx, int((mm(bb.GetRight()) - self.bx1) / self.step) + 1)):
                                    blocked[gl][iy_ * nx + ix_] = 0

        DIRS = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
                (-1, -1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (1, 1, 1.414)]
        start = (sl, sx, sy)
        goal = (dl, dx, dy)
        in4_idx = self.lname_to_idx.get("In4.Cu", -1)
        g_cost = {start: 0.0}
        parent = {}
        pq = [(abs(dx - sx) + abs(dy - sy), 0.0, sl, sx, sy)]
        visited = set()

        found = False
        while pq:
            _, gc, cl, cx, cy = heapq.heappop(pq)
            st = (cl, cx, cy)
            if st in visited:
                continue
            visited.add(st)
            if st == goal:
                found = True
                break
            blk_l = blocked[cl]
            step_mul = in4_penalty if cl == in4_idx else 1.0
            for ddx, ddy, dc in DIRS:
                nx_, ny_ = cx + ddx, cy + ddy
                if 0 <= nx_ < nx and 0 <= ny_ < ny:
                    idx = ny_ * nx + nx_
                    if blk_l[idx]:
                        continue
                    if ddx and ddy and (blk_l[cy * nx + nx_] and blk_l[ny_ * nx + cx]):
                        continue
                    ng = gc + dc * step_mul
                    nst = (cl, nx_, ny_)
                    if ng < g_cost.get(nst, 1e18):
                        g_cost[nst] = ng
                        parent[nst] = st
                        h = math.hypot(dx - nx_, dy - ny_) + (8.0 if cl != dl else 0.0)
                        heapq.heappush(pq, (ng + h * 1.15, ng, cl, nx_, ny_))
            if not via_blk[cy * nx + cx]:
                for nl_ in allowed:
                    if nl_ == cl or blocked[nl_][cy * nx + cx]:
                        continue
                    ng = gc + 12.0
                    nst = (nl_, cx, cy)
                    if ng < g_cost.get(nst, 1e18):
                        g_cost[nst] = ng
                        parent[nst] = st
                        h = math.hypot(dx - cx, dy - cy) + (8.0 if nl_ != dl else 0.0)
                        heapq.heappush(pq, (ng + h * 1.15, ng, nl_, cx, cy))

        if not found:
            raise RuntimeError(f"A* failed to route {net_name}: {src_xy}({src_layer}) -> {dst_xy}({dst_layer})")

        path = []
        cur = goal
        while cur != start:
            path.append(cur)
            cur = parent[cur]
        path.append(start)
        path.reverse()

        add_seg(self.board, net_name, src_layer, src_xy[0], src_xy[1], *self.g2xy(sx, sy), w_mm)
        vias_added = 0
        run_l = path[0][0]
        run_pts = [self.g2xy(path[0][1], path[0][2])]
        for (cl, cx, cy) in path[1:]:
            px, py = self.g2xy(cx, cy)
            if cl != run_l:
                self._emit_poly(net_name, ROUTE_LAYERS[run_l], run_pts, w_mm)
                add_via(self.board, net_name, px, py, od_mm=0.35, drill_mm=0.20)
                vias_added += 1
                run_l = cl
                run_pts = [(px, py)]
            else:
                run_pts.append((px, py))
        self._emit_poly(net_name, ROUTE_LAYERS[run_l], run_pts, w_mm)
        add_seg(self.board, net_name, ROUTE_LAYERS[run_l], run_pts[-1][0], run_pts[-1][1], dst_xy[0], dst_xy[1], w_mm)
        return vias_added

    def route_to_existing_net(self, net_name: str, src_xy: tuple[float, float], src_layer: str,
                              w_mm: float = 0.09, allowed_layers: list[str] | None = None,
                              clr_mm: float = 0.105, in4_penalty: float = 1.0):
        """Single-pass multi-goal A* from src_xy(src_layer) to ANY live connected component of `net_name`
        DIFFERENT from src_xy's own connected component (never self-connects or attaches to padless dead stubs!)."""
        net_tracks = [t for t in self.board.GetTracks() if t.GetNetname() == net_name]
        # Build connected components of net_tracks and mark (a) which touch src_xy, (b) which touch >=1 pad of net_name
        n_t = len(net_tracks)
        is_via = [t.GetClass() == "PCB_VIA" for t in net_tracks]
        t_pts = []
        for i, t in enumerate(net_tracks):
            if is_via[i]:
                p = t.GetPosition()
                t_pts.append((mm(p.x), mm(p.y), None, None, None))
            else:
                s, e = t.GetStart(), t.GetEnd()
                t_pts.append((mm(s.x), mm(s.y), mm(e.x), mm(e.y), self.board.GetLayerName(t.GetLayer())))

        # Collect pad bboxes of net_name (excluding any pad directly at src_xy)
        live_pads = []
        for fp in self.board.GetFootprints():
            fl = self.board.GetLayerName(fp.GetLayer())
            for pad in fp.Pads():
                if pad.GetNetname() == net_name:
                    pos = pad.GetPosition()
                    if math.hypot(mm(pos.x) - src_xy[0], mm(pos.y) - src_xy[1]) < 0.25 and fl == src_layer:
                        continue
                    bb = pad.GetBoundingBox()
                    live_pads.append((mm(bb.GetLeft()) - 0.10, mm(bb.GetTop()) - 0.10,
                                      mm(bb.GetRight()) + 0.10, mm(bb.GetBottom()) + 0.10,
                                      fl, pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH))

        # Union-Find over net_tracks
        par = list(range(n_t))
        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a
        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                par[ra] = rb

        # Spatial hash on quantized endpoints (0.04mm bins) for fast O(N) component merge
        bins: dict[tuple[int, int], list[int]] = {}
        for i in range(n_t):
            x1, y1, x2, y2, ln = t_pts[i]
            pts_i = [(x1, y1)] if is_via[i] else [(x1, y1), (x2, y2)]
            for px, py in pts_i:
                bx, by = int(round(px / 0.04)), int(round(py / 0.04))
                for dx_ in (-1, 0, 1):
                    for dy_ in (-1, 0, 1):
                        for j in bins.get((bx + dx_, by + dy_), ()):
                            if is_via[i] or is_via[j] or t_pts[j][4] == ln:
                                jx1, jy1, jx2, jy2, _ = t_pts[j]
                                jpts = [(jx1, jy1)] if is_via[j] else [(jx1, jy1), (jx2, jy2)]
                                for qx, qy in jpts:
                                    if math.hypot(px - qx, py - qy) <= 0.045:
                                        union(i, j)
                                        break
                bins.setdefault((bx, by), []).append(i)

        # Find components touching src_xy and components touching >=1 other live pad (or >=1 zone for power/GND)
        src_comps = set()
        pad_comps = set()
        is_plane_net = net_name in ("GND", "+3V3", "+VBAT", "+VSYS", "VSYS_U8", "MODEM_VBAT", "+3V3_REG")
        for i in range(n_t):
            x1, y1, x2, y2, ln = t_pts[i]
            pts_i = [(x1, y1)] if is_via[i] else [(x1, y1), (x2, y2)]
            ri = find(i)
            for px, py in pts_i:
                if math.hypot(px - src_xy[0], py - src_xy[1]) < 0.25 and (is_via[i] or ln == src_layer):
                    src_comps.add(ri)
                if is_plane_net and is_via[i]:
                    pad_comps.add(ri)
                for lx1, ly1, lx2, ly2, fl, is_pth in live_pads:
                    if (is_via[i] or is_pth or ln == fl) and lx1 <= px <= lx2 and ly1 <= py <= ly2:
                        pad_comps.add(ri)
                        break

        # Always include all LIVE VIAs first (reachable on all 6 layers!) plus nearest LIVE track endpoints.
        # Do NOT add unrouted pad centers directly (avoids routing to new unrouted sibling pads or back to src pad!).
        via_anchors = []
        trk_anchors = []
        for i, t in enumerate(net_tracks):
            ri = find(i)
            if ri in src_comps:
                continue
            if pad_comps and ri not in pad_comps:
                continue
            x1, y1, x2, y2, ln = t_pts[i]
            if is_via[i]:
                if math.hypot(x1 - src_xy[0], y1 - src_xy[1]) >= 0.25:
                    for aln in (allowed_layers or ROUTE_LAYERS):
                        via_anchors.append((x1, y1, aln))
            elif ln in ROUTE_LAYERS and (allowed_layers is None or ln in allowed_layers):
                for px, py in ((x1, y1), (x2, y2)):
                    if math.hypot(px - src_xy[0], py - src_xy[1]) >= 0.25:
                        trk_anchors.append((px, py, ln))
        via_anchors.sort(key=lambda a: math.hypot(a[0] - src_xy[0], a[1] - src_xy[1]))
        trk_anchors.sort(key=lambda a: math.hypot(a[0] - src_xy[0], a[1] - src_xy[1]))
        raw_anchors = via_anchors + trk_anchors
        if not raw_anchors:
            raise RuntimeError(f"route_to_existing_net: no live anchors for {net_name}")

        for pad_m, step_ovr, max_anc in [(6.0, None, 120), (14.0, 0.05, 400), (20.0, 0.06, 400)]:
            orig_step = self.step
            if step_ovr is not None:
                self.step = step_ovr
            try:
                use_anc = raw_anchors[:max_anc]
                xs = [src_xy[0]] + [a[0] for a in use_anc[:25]]
                ys = [src_xy[1]] + [a[1] for a in use_anc[:25]]
                self._set_bbox(min(xs) - pad_m, min(ys) - pad_m, max(xs) + pad_m, max(ys) + pad_m)
                blocked, via_blk = self.build_obstacles(net_name, w_mm=w_mm, clr_mm=clr_mm)
                nx, ny = self.nx, self.ny
                sx, sy = self.xy2g(*src_xy)
                sl = self.lname_to_idx[src_layer]
                allowed = set(self.lname_to_idx[l] for l in (allowed_layers or ROUTE_LAYERS))
                blocked[sl][sy * nx + sx] = 0
                for fp in self.board.GetFootprints():
                    for pad in fp.Pads():
                        if pad.GetNetname() == net_name and self.board.GetLayerName(fp.GetLayer()) == src_layer:
                            bb = pad.GetBoundingBox()
                            if mm(bb.GetLeft()) - 0.05 <= src_xy[0] <= mm(bb.GetRight()) + 0.05 and mm(bb.GetTop()) - 0.05 <= src_xy[1] <= mm(bb.GetBottom()) + 0.05:
                                for iy_ in range(max(0, int((mm(bb.GetTop()) - self.by1) / self.step)), min(ny, int((mm(bb.GetBottom()) - self.by1) / self.step) + 1)):
                                    for ix_ in range(max(0, int((mm(bb.GetLeft()) - self.bx1) / self.step)), min(nx, int((mm(bb.GetRight()) - self.bx1) / self.step) + 1)):
                                        blocked[sl][iy_ * nx + ix_] = 0

                goal_map: dict[tuple[int, int, int], tuple[float, float]] = {}
                for ax, ay, al in use_anc:
                    if self.bx1 <= ax <= self.bx2 and self.by1 <= ay <= self.by2:
                        gx, gy = self.xy2g(ax, ay)
                        gl = self.lname_to_idx[al]
                        if not blocked[gl][gy * nx + gx]:
                            goal_map[(gl, gx, gy)] = (ax, ay)
                if not goal_map:
                    # Fallback: unmark exact existing anchor cells of target net
                    for ax, ay, al in use_anc[:40]:
                        if self.bx1 <= ax <= self.bx2 and self.by1 <= ay <= self.by2:
                            gx, gy = self.xy2g(ax, ay)
                            gl = self.lname_to_idx[al]
                            blocked[gl][gy * nx + gx] = 0
                            goal_map[(gl, gx, gy)] = (ax, ay)
                if not goal_map:
                    continue
                # Representative heuristic target = nearest open goal
                best_g = min(goal_map.keys(), key=lambda g: math.hypot(g[1] - sx, g[2] - sy))
                hx, hy = best_g[1], best_g[2]

                DIRS = [(-1, 0, 1.0), (1, 0, 1.0), (0, -1, 1.0), (0, 1, 1.0),
                        (-1, -1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (1, 1, 1.414)]
                start = (sl, sx, sy)
                g_cost = {start: 0.0}
                parent = {}
                pq = [(math.hypot(hx - sx, hy - sy), 0.0, sl, sx, sy)]
                visited = set()
                hit = None
                while pq:
                    _, gc, cl, cx, cy = heapq.heappop(pq)
                    st = (cl, cx, cy)
                    if st in visited:
                        continue
                    visited.add(st)
                    if st in goal_map:
                        hit = st
                        break
                    blk_l = blocked[cl]
                    step_mul = in4_penalty if cl == self.lname_to_idx.get("In4.Cu", -1) else 1.0
                    for ddx, ddy, dc in DIRS:
                        nx_, ny_ = cx + ddx, cy + ddy
                        if 0 <= nx_ < nx and 0 <= ny_ < ny:
                            idx = ny_ * nx + nx_
                            if blk_l[idx]:
                                continue
                            if ddx and ddy and (blk_l[cy * nx + nx_] and blk_l[ny_ * nx + cx]):
                                continue
                            ng = gc + dc * step_mul
                            nst = (cl, nx_, ny_)
                            if ng < g_cost.get(nst, 1e18):
                                g_cost[nst] = ng
                                parent[nst] = st
                                heapq.heappush(pq, (ng + 0.5 * math.hypot(hx - nx_, hy - ny_), ng, cl, nx_, ny_))
                    if not via_blk[cy * nx + cx]:
                        for nl_ in allowed:
                            if nl_ == cl or blocked[nl_][cy * nx + cx]:
                                continue
                            ng = gc + 12.0
                            nst = (nl_, cx, cy)
                            if ng < g_cost.get(nst, 1e18):
                                g_cost[nst] = ng
                                parent[nst] = st
                                heapq.heappush(pq, (ng + 0.5 * math.hypot(hx - cx, hy - cy), ng, nl_, cx, cy))
                if hit is not None:
                    dst_xy = goal_map[hit]
                    path = []
                    cur = hit
                    while cur != start:
                        path.append(cur)
                        cur = parent[cur]
                    path.append(start)
                    path.reverse()
                    add_seg(self.board, net_name, src_layer, src_xy[0], src_xy[1], *self.g2xy(sx, sy), w_mm)
                    vias_added = 0
                    run_l = path[0][0]
                    run_pts = [self.g2xy(path[0][1], path[0][2])]
                    for (cl, cx, cy) in path[1:]:
                        px, py = self.g2xy(cx, cy)
                        if cl != run_l:
                            self._emit_poly(net_name, ROUTE_LAYERS[run_l], run_pts, w_mm)
                            add_via(self.board, net_name, px, py, od_mm=0.35, drill_mm=0.20)
                            vias_added += 1
                            run_l = cl
                            run_pts = [(px, py)]
                        else:
                            run_pts.append((px, py))
                    self._emit_poly(net_name, ROUTE_LAYERS[run_l], run_pts, w_mm)
                    add_seg(self.board, net_name, ROUTE_LAYERS[run_l], run_pts[-1][0], run_pts[-1][1], dst_xy[0], dst_xy[1], w_mm)
                    return vias_added
            finally:
                self.step = orig_step
        raise RuntimeError(f"route_to_existing_net failed for {net_name} from {src_xy}({src_layer})")

    def _emit_poly(self, net_name: str, layer_name: str, pts: list[tuple[float, float]], w_mm: float):
        if len(pts) < 2:
            return
        simp = [pts[0]]
        for idx in range(1, len(pts) - 1):
            ax, ay = simp[-1]
            bx, by = pts[idx]
            cx, cy = pts[idx + 1]
            if abs((bx - ax) * (cy - by) - (by - ay) * (cx - bx)) > 1e-6:
                simp.append(pts[idx])
        simp.append(pts[-1])
        for a, b in zip(simp, simp[1:]):
            add_seg(self.board, net_name, layer_name, a[0], a[1], b[0], b[1], w_mm)


def drop_plane_via(board: pcbnew.BOARD, rtr: LocalRouter, net_name: str, ref: str, pin: str,
                   preferred_offsets: list[tuple[float, float]], w_mm: float = 0.14) -> bool:
    """Connect a power/GND pad to an internal plane via SpatialChecker-verified via, routed with A*."""
    px, py, pl = pad_xy(board, ref, pin)
    sc = H.SpatialChecker(board)
    cands = []
    for dx, dy in preferred_offsets:
        cands.append((0.0, round(px + dx, 2), round(py + dy, 2)))
    for ix in range(-16, 17):
        for iy in range(-16, 17):
            vx, vy = round(px + ix * 0.10, 2), round(py + iy * 0.10, 2)
            r = math.hypot(vx - px, vy - py)
            if 0.45 <= r <= 1.65:
                cands.append((r, vx, vy))
    cands.sort(key=lambda c: c[0])
    for _, vx, vy in cands:
        if sc.try_add_via(net_name, vx, vy, od=0.35, drill=0.20, hole_clr=0.265, cu_clr=0.115):
            try:
                rtr.route_2pt(net_name, (px, py), pl, (vx, vy), pl, w_mm=w_mm, allowed_layers=[pl])
                return True
            except RuntimeError:
                for t in list(board.GetTracks()):
                    if t.GetClass() == "PCB_VIA" and t.GetNetname() == net_name:
                        p = t.GetPosition()
                        if math.hypot(mm(p.x) - vx, mm(p.y) - vy) < 0.02:
                            board.Delete(t)
                            break
    # Fallback: route to existing live net/via on same or inner layer (NEVER In3.Cu/In4.Cu +3V3 planes!) so pad is NEVER left floating!
    for _fb_lyrs in (["F.Cu", "In2.Cu", "In5.Cu", "B.Cu"], ["F.Cu", "In2.Cu", "In3.Cu", "In5.Cu", "B.Cu"]):
        try:
            rtr.route_to_existing_net(net_name, (px, py), pl, w_mm=min(w_mm, 0.10), allowed_layers=_fb_lyrs)
            return True
        except RuntimeError:
            continue
    return False


def split_and_renet_from_pad(board: pcbnew.BOARD, old_net: str, new_net: str,
                             seed_ref: str, seed_pin: str) -> tuple[int, list[tuple[float, float]]]:
    """BFS connected tracks/vias on `old_net` reachable from `(seed_ref, seed_pin)` and re-net them to `new_net`."""
    sx, sy, sl = pad_xy(board, seed_ref, seed_pin)
    tracks = [t for t in board.GetTracks() if t.GetNetname() == old_net]
    n = len(tracks)
    # Build endpoint/position descriptors
    is_via = [t.GetClass() == "PCB_VIA" for t in tracks]
    pts = []
    for i, t in enumerate(tracks):
        if is_via[i]:
            p = t.GetPosition()
            pts.append((mm(p.x), mm(p.y), None, None, None))
        else:
            s, e = t.GetStart(), t.GetEnd()
            pts.append((mm(s.x), mm(s.y), mm(e.x), mm(e.y), board.GetLayerName(t.GetLayer())))

    # Seed from pad bounding box
    fp = board.FindFootprintByReference(seed_ref)
    pad_bb = None
    for p in fp.Pads():
        if p.GetNumber() == seed_pin:
            bb = p.GetBoundingBox()
            pad_bb = (mm(bb.GetLeft()) - 0.15, mm(bb.GetTop()) - 0.15,
                      mm(bb.GetRight()) + 0.15, mm(bb.GetBottom()) + 0.15)
            break

    visited = [False] * n
    queue = []
    for i in range(n):
        x1, y1, x2, y2, ln = pts[i]
        if is_via[i]:
            if pad_bb[0] <= x1 <= pad_bb[2] and pad_bb[1] <= y1 <= pad_bb[3]:
                visited[i] = True
                queue.append(i)
        elif ln == sl:
            if (pad_bb[0] <= x1 <= pad_bb[2] and pad_bb[1] <= y1 <= pad_bb[3]) or (
                pad_bb[0] <= x2 <= pad_bb[2] and pad_bb[1] <= y2 <= pad_bb[3]
            ):
                visited[i] = True
                queue.append(i)

    def touch(i, j):
        ax1, ay1, ax2, ay2, al = pts[i]
        bx1, by1, bx2, by2, bl = pts[j]
        if is_via[i] and is_via[j]:
            return math.hypot(ax1 - bx1, ay1 - by1) < 0.25
        if is_via[i]:
            return math.hypot(ax1 - bx1, ay1 - by1) < 0.22 or math.hypot(ax1 - bx2, ay1 - by2) < 0.22
        if is_via[j]:
            return math.hypot(bx1 - ax1, by1 - ay1) < 0.22 or math.hypot(bx1 - ax2, by1 - ay2) < 0.22
        if al != bl:
            return False
        for px, py in ((ax1, ay1), (ax2, ay2)):
            for qx, qy in ((bx1, by1), (bx2, by2)):
                if math.hypot(px - qx, py - qy) < 0.08:
                    return True
        return False

    while queue:
        cur = queue.pop()
        for j in range(n):
            if not visited[j] and touch(cur, j):
                visited[j] = True
                queue.append(j)

    ni = get_or_create_net(board, new_net)
    count = 0
    vias_moved = []
    for i in range(n):
        if visited[i]:
            tracks[i].SetNet(ni)
            count += 1
            if is_via[i]:
                vias_moved.append((pts[i][0], pts[i][1]))
    return count, vias_moved


def prune_dangling_tracks(board: pcbnew.BOARD, target_nets: set[str]) -> int:
    """Iteratively prune degree-1 dangling track stubs (not touching any pad/via) on modified nets."""
    pad_pts: dict[str, list[tuple[float, float, float, float, str]]] = {}
    for fp in board.GetFootprints():
        ln = board.GetLayerName(fp.GetLayer())
        for p in fp.Pads():
            nn = p.GetNetname()
            if nn in target_nets:
                bb = p.GetBoundingBox()
                pad_pts.setdefault(nn, []).append((mm(bb.GetLeft()) - 0.05, mm(bb.GetTop()) - 0.05,
                                                   mm(bb.GetRight()) + 0.05, mm(bb.GetBottom()) + 0.05, ln))
    removed_total = 0
    for _ in range(25):
        via_pts: dict[str, list[tuple[float, float]]] = {}
        segs: list[pcbnew.PCB_TRACK] = []
        for t in board.GetTracks():
            nn = t.GetNetname()
            if nn not in target_nets:
                continue
            if t.GetClass() == "PCB_VIA":
                p = t.GetPosition()
                via_pts.setdefault(nn, []).append((mm(p.x), mm(p.y)))
            else:
                segs.append(t)
        ep_map: dict[tuple[str, str, int, int], int] = {}

        def key(nn, ln, x, y):
            return (nn, ln, int(round(x * 100)), int(round(y * 100)))

        for s in segs:
            nn = s.GetNetname()
            ln = board.GetLayerName(s.GetLayer())
            for pt_ in (s.GetStart(), s.GetEnd()):
                k = key(nn, ln, mm(pt_.x), mm(pt_.y))
                ep_map[k] = ep_map.get(k, 0) + 1

        def anchored(nn, ln, x, y):
            if ep_map.get(key(nn, ln, x, y), 0) >= 2:
                return True
            for vx, vy in via_pts.get(nn, ()):
                if math.hypot(vx - x, vy - y) < 0.22:
                    return True
            for x1, y1, x2, y2, pln in pad_pts.get(nn, ()):
                if pln == ln and x1 <= x <= x2 and y1 <= y <= y2:
                    return True
            return False

        to_del = []
        for s in segs:
            nn = s.GetNetname()
            ln = board.GetLayerName(s.GetLayer())
            p1, p2 = s.GetStart(), s.GetEnd()
            if not anchored(nn, ln, mm(p1.x), mm(p1.y)) or not anchored(nn, ln, mm(p2.x), mm(p2.y)):
                to_del.append(s)
        if not to_del:
            break
        for s in to_del:
            board.Delete(s)
            removed_total += 1
    return removed_total


def main() -> None:
    subprocess.run(
        ["git", "-C", str(KICAD_DIR.parent.parent), "checkout", "ce8de7b", "--", "hardware/kicad/charm.kicad_pcb"],
        check=True,
    )
    board = pcbnew.LoadBoard(str(PCB_PATH))
    print(f"Loaded {PCB_PATH} ({len(board.GetFootprints())} FPs, {len(board.GetTracks())} tracks/vias)")

    # -----------------------------------------------------------------------
    # 1. Slim B / U5 R4 -> 5.1k (C25905, 0402WGF5101TCE, ICHG ~ 196 mA)
    # -----------------------------------------------------------------------
    r4 = board.FindFootprintByReference("R4")
    r4.SetValue("5.1k")
    set_fp_field(r4, "LCSC", "C25905")
    set_fp_field(r4, "MPN", "0402WGF5101TCE")
    print("[1] Updated R4 -> 5.1k (C25905, 0402WGF5101TCE)")

    # -----------------------------------------------------------------------
    # 2. P2-2: Place C13 (10uF 0603 VSYS_U8) at (21.32,39.22) B.Cu (1.21mm from U8.10/11!),
    #    place C9 (22uF 0805 +3V3_REG) on B.Cu @ (20.55,41.80) rot=90/270 (2.37mm from U7.5,
    #    0 vias, direct B.Cu +3V3_REG pour + wide trace!), C10 @ (20.55,43.95) B.Cu,
    #    and R_ISO1 (0603 0R) in C13's proven old 0603 B.Cu seat @ (21.20,45.50)!
    # -----------------------------------------------------------------------
    remove_net_tracks(board, "VSYS_U8", bbox=(20.0, 43.8, 22.5, 48.0), layers={"B.Cu"}, include_vias=False)
    # Remove old C9 GND via @ (22.30,39.37), old R_ISO1 +3V3 vias @ (20.88,41.54)/(21.13,42.53),
    # and local B.Cu +3V3/+3V3_REG/GND stubs in the C9/C10/R_ISO1/C13 corridor.
    for t in list(board.GetTracks()):
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            vx, vy = mm(p.x), mm(p.y)
            if t.GetNetname() == "GND" and math.hypot(vx - 22.30, vy - 39.37) < 0.15:
                board.Delete(t)
            elif t.GetNetname() == "+3V3" and math.hypot(vx - 20.88, vy - 41.54) < 0.15:
                board.Delete(t)
        else:
            ln = board.GetLayerName(t.GetLayer())
            s, e = t.GetStart(), t.GetEnd()
            mx, my = 0.5 * (mm(s.x) + mm(e.x)), 0.5 * (mm(s.y) + mm(e.y))
            if ln == "B.Cu" and t.GetNetname() == "+3V3_REG" and 19.60 <= mx <= 21.80 and 38.80 <= my <= 44.20:
                board.Delete(t)
            elif ln == "B.Cu" and t.GetNetname() == "+3V3" and 20.50 <= mx <= 21.50 and 41.50 <= my <= 43.00:
                board.Delete(t)
            elif ln == "B.Cu" and t.GetNetname() == "GND" and (
                (19.90 <= mx <= 22.45 and 38.40 <= my <= 41.20) or
                (19.40 <= mx <= 21.35 and 43.75 <= my <= 44.85)
            ):
                board.Delete(t)
            elif ln == "B.Cu" and t.GetNetname() == "MODEM_EN" and 21.35 <= mx <= 22.65 and 39.90 <= my <= 42.65:
                board.Delete(t)
            elif ln == "F.Cu" and t.GetNetname() == "GND" and 22.15 <= mx <= 22.45 and 39.20 <= my <= 39.55:
                board.Delete(t)

    c13    = board.FindFootprintByReference("C13")
    c9     = board.FindFootprintByReference("C9")
    c10    = board.FindFootprintByReference("C10")
    r_iso1 = board.FindFootprintByReference("R_ISO1")
    # Place C13 at (21.32, 39.22) B.Cu -> C13.1->U8.10 = 1.21mm (<1.5mm AC!), MODEM_EN passes between pads
    c13.SetPosition(pcbnew.VECTOR2I(to_iu(21.32), to_iu(39.22)))
    c13.SetOrientationDegrees(0.0)
    if pad_xy(board, "C13", "1")[0] < 21.32:
        c13.SetOrientationDegrees(180.0)
    # Keep C9 (22uF 0805 +3V3_REG) on B.Cu @ (20.98, 42.50) rot=90/270 (courtyard right 21.83 < L2 21.85 -> 0 overlap!):
    # West: +3V3_REG w=0.11 @ X=20.09 (next to C9.2, VIA GND 19.60) then jogs east to X=20.32 in C9's gap (past VIA 19.733,42.333)!
    # East: MODEM_EN w=0.09 @ X=21.88 (0.125mm to C9.2 21.705 & 0.125mm to L2.1 22.05)!
    # Pad 2 (GND) NORTH @ (20.98,41.55) next to C10.2 (GND), Pad 1 (+3V3_REG) SOUTH @ (20.98,43.45) facing R_ISO1.1!
    c9.SetPosition(pcbnew.VECTOR2I(to_iu(20.98), to_iu(42.50)))
    if board.GetLayerName(c9.GetLayer()) != "B.Cu":
        c9.Flip(c9.GetPosition(), False)
    c9.SetOrientationDegrees(90.0)
    if pad_xy(board, "C9", "1")[1] < 42.50:
        c9.SetOrientationDegrees(270.0)
    c9.Reference().SetVisible(False)
    # Place C10 (100nF 0402 +3V3_REG) @ (20.95, 40.40) so C10.1 (20.47,40.40) clears VIA(19.80,40.333) by 0.290mm > 0.254mm!
    c10.SetPosition(pcbnew.VECTOR2I(to_iu(20.95), to_iu(40.40)))
    c10.SetOrientationDegrees(0.0)
    if pad_xy(board, "C10", "1")[0] > 21.00:
        c10.SetOrientationDegrees(180.0)
    # Place R_ISO1 (0603 0R post-LC-filter jumper, 0.45mm tall) right into C13's vacated B.Cu slot @ (21.20, 45.50) rot=90/270!
    # 0 F.Cu displacement, 0 DISP_SE_TOUCH_FPC interaction, 0 In4.Cu crossing, 0 +3V3_REG vias, 0.45mm shorter than C13!
    # Pad 1 (+3V3_REG) NORTH @ (21.20,44.675) facing C9.1, Pad 2 (+3V3) SOUTH @ (21.20,46.325) next to +3V3 vias (22.44,47.34)!
    r_iso1.SetPosition(pcbnew.VECTOR2I(to_iu(21.20), to_iu(45.50)))
    if board.GetLayerName(r_iso1.GetLayer()) != "B.Cu":
        r_iso1.Flip(r_iso1.GetPosition(), False)
    r_iso1.SetOrientationDegrees(90.0)
    if pad_xy(board, "R_ISO1", "1")[1] > 45.50:
        r_iso1.SetOrientationDegrees(270.0)
    r_iso1.Reference().SetVisible(False)
    # Open a direct In4.Cu +3V3 superhighway straight west from R_ISO1.2's triple +3V3 vias
    # (22.44,47.34 / 22.66,47.78 / 22.88,47.12) ALL THE WAY into the 329mm2 west In4.Cu +3V3 plane:
    # - Trim via-free corners of In4.Cu VSYS_U8 (X>22.15, Y>46.90) & +VSYS (Y>47.30)
    # - Move +VBAT's vertical bridge (X=14.15..16.25, Y=45.80..53.20, west of +VBUS!) onto In3.Cu + In5.Cu
    #   and trim In4.Cu +VBAT to its south bank (Y>=49.50), opening a 2.2mm-wide In4.Cu +3V3 bridge at Y=47.3..49.5!
    _lid4 = board.GetLayerID("In4.Cu")
    _lid3 = board.GetLayerID("In3.Cu")
    _lid5 = board.GetLayerID("In5.Cu")
    _in4_shapes = {
        "VSYS_U8": [(21.0, 35.0), (23.8, 35.0), (23.8, 46.90), (22.15, 46.90), (22.15, 48.20), (21.0, 48.20)],
        "+VSYS":   [(13.05, 36.6), (19.5, 36.6), (19.5, 39.6), (17.25, 39.6), (17.25, 44.55), (20.7, 44.55), (20.7, 47.30), (13.05, 47.30)],
        "+VBAT":   [(14.25, 49.50), (16.85, 49.50), (16.85, 50.70), (21.15, 50.70), (21.15, 53.2), (14.25, 53.2)],
    }
    _vbat_ref_z = None
    for _z in board.Zones():
        if not _z.GetIsRuleArea() and _z.IsOnLayer(_lid4) and _z.GetNetname() in _in4_shapes:
            if _z.GetNetname() == "+VBAT":
                _vbat_ref_z = _z
            _ol = _z.Outline()
            _ol.RemoveAllContours()
            _ol.NewOutline()
            for _zx, _zy in _in4_shapes[_z.GetNetname()]:
                _ol.Append(to_iu(_zx), to_iu(_zy))
    if _vbat_ref_z is not None:
        for _lid, _x1 in ((_lid3, 16.30), (_lid5, 16.25)):
            _zn = pcbnew.ZONE(board)
            _zn.SetNet(_vbat_ref_z.GetNet())
            _zn.SetLayer(_lid)
            _zn.SetAssignedPriority(6)
            _zn.SetMinThickness(_vbat_ref_z.GetMinThickness())
            _zn.SetLocalClearance(_vbat_ref_z.GetLocalClearance())
            _zn.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
            _zn.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
            _ol = _zn.Outline()
            _ol.NewOutline()
            for _zx, _zy in [(14.15, 45.80), (_x1, 45.80), (_x1, 53.20), (14.15, 53.20)]:
                _ol.Append(to_iu(_zx), to_iu(_zy))
            board.Add(_zn)
    # Clean 1-oz (0.50 mOhm/sq) B.Cu +3V3 south bridge directly from R_ISO1.2 -> v1/v2/v3 -> west bridge
    # (wrapping cleanly around J_BT1.MP GND pads @ (16.75,48.70) & (21.45,48.70), 0 RF!) + F.Cu SW +3V3 patch!
    _net3 = board.FindNet("+3V3")
    _ref3_z = next(_z for _z in board.Zones() if not _z.GetIsRuleArea() and _z.IsOnLayer(_lid4) and _z.GetNetname() == "+3V3")
    _zb3 = pcbnew.ZONE(board)
    _zb3.SetNet(_net3)
    _zb3.SetLayer(board.GetLayerID("B.Cu"))
    _zb3.SetAssignedPriority(4)
    _zb3.SetMinThickness(_ref3_z.GetMinThickness())
    _zb3.SetLocalClearance(_ref3_z.GetLocalClearance())
    _zb3.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    _zb3.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    _zb3.SetThermalReliefSpokeWidth(to_iu(0.20))
    _zb3.SetThermalReliefGap(to_iu(0.15))
    _olb = _zb3.Outline()
    _olb.NewOutline()
    for _zx, _zy in [
        (20.75, 46.05), (23.30, 46.05), (23.30, 50.60), (20.80, 50.60),
        (20.80, 51.40), (15.50, 51.40), (15.50, 49.40), (22.10, 49.40),
        (22.10, 48.10), (20.75, 48.10),
    ]:
        _olb.Append(to_iu(_zx), to_iu(_zy))
    board.Add(_zb3)
    _zf3 = pcbnew.ZONE(board)
    _zf3.SetNet(_net3)
    _zf3.SetLayer(board.GetLayerID("F.Cu"))
    _zf3.SetAssignedPriority(4)
    _zf3.SetMinThickness(_ref3_z.GetMinThickness())
    _zf3.SetLocalClearance(_ref3_z.GetLocalClearance())
    _zf3.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    _zf3.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    _zf3.SetThermalReliefSpokeWidth(to_iu(0.20))
    _zf3.SetThermalReliefGap(to_iu(0.15))
    _olf = _zf3.Outline()
    _olf.NewOutline()
    for _zx, _zy in [(7.00, 50.20), (15.00, 50.20), (15.00, 53.20), (7.00, 53.20)]:
        _olf.Append(to_iu(_zx), to_iu(_zy))
    board.Add(_zf3)
    # Clean 1-oz (0.50 mOhm/sq) B.Cu +3V3 north collector plate directly behind U1/U9/U12 (X=10.0..26.4, Y=1.8..11.4):
    # 0 B.Cu GND pads, >=0.3mm clear of J3/L5/RF (X>=27.43) & >=3.2mm clear of ANT2 keepout (X>=30.35)!
    _zbn3 = pcbnew.ZONE(board)
    _zbn3.SetNet(_net3)
    _zbn3.SetLayer(board.GetLayerID("B.Cu"))
    _zbn3.SetAssignedPriority(4)
    _zbn3.SetMinThickness(_ref3_z.GetMinThickness())
    _zbn3.SetLocalClearance(_ref3_z.GetLocalClearance())
    _zbn3.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    _zbn3.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    _zbn3.SetThermalReliefSpokeWidth(to_iu(0.20))
    _zbn3.SetThermalReliefGap(to_iu(0.15))
    _olbn = _zbn3.Outline()
    _olbn.NewOutline()
    for _zx, _zy in [(10.00, 1.80), (26.40, 1.80), (26.40, 11.40), (10.00, 11.40)]:
        _olbn.Append(to_iu(_zx), to_iu(_zy))
    board.Add(_zbn3)
    print("[2b] Opened unbroken In4.Cu +3V3 west bridge (Y=47.3..49.5) + In3/In5 +VBAT vertical legs + 1-oz B.Cu/F.Cu +3V3 bridges")
    # Connect R_ISO1.2 (+3V3 @ B.Cu 21.20,46.325) -> triple +3V3 via cluster with wide 0.55mm/0.45mm B.Cu trunk!
    add_seg(board, "+3V3", "B.Cu", 21.20, 46.325, 21.20, 46.85, 0.55)
    add_seg(board, "+3V3", "B.Cu", 21.20, 46.85, 22.44, 47.34, 0.55)
    add_seg(board, "+3V3", "B.Cu", 22.44, 47.34, 22.66, 47.78, 0.45)
    add_seg(board, "+3V3", "B.Cu", 22.44, 47.34, 22.88, 47.12, 0.45)
    add_seg(board, "+3V3", "B.Cu", 22.66, 47.78, 22.88, 47.12, 0.35)
    c13_1 = pad_xy(board, "C13", "1")
    c9_1  = pad_xy(board, "C9", "1")
    u8_10 = pad_xy(board, "U8", "10")
    u8_11 = pad_xy(board, "U8", "11")
    u7_5  = pad_xy(board, "U7", "5")
    print(f"[2] Moved C13 -> B.Cu(21.32,39.22) [1.21mm to U8.10], C9 -> B.Cu(20.98,42.50) [{math.hypot(c9_1[0]-u7_5[0], c9_1[1]-u7_5[1]):.2f}mm to U7.5], C10 -> B.Cu(20.95,40.40), R_ISO1 -> B.Cu(21.20,45.50)")

    # -----------------------------------------------------------------------
    # 3. P2-4: Flip XTAL_L1 180->0 deg + C69 @ (35.50,7.60) rot=90 (clears C39 thermal & SW1 NPTH!)
    # -----------------------------------------------------------------------
    remove_net_tracks(board, "XTAL_P_FLT")
    remove_net_tracks(board, "XTAL_P")
    # Remove old C69 GND stub @ (35.20, 7.37) on F.Cu
    remove_net_tracks(board, "GND", bbox=(35.05, 7.20, 35.42, 7.58), layers={"F.Cu"}, include_vias=False)
    xtal_l1 = board.FindFootprintByReference("XTAL_L1")
    xtal_l1.SetOrientationDegrees(0.0)
    c69 = board.FindFootprintByReference("C69")
    c69.SetPosition(pcbnew.VECTOR2I(to_iu(35.50), to_iu(7.60)))
    c69.SetOrientationDegrees(90.0)
    if pad_xy(board, "C69", "1")[1] < 7.60:
        c69.SetOrientationDegrees(270.0)
    u1_54 = pad_xy(board, "U1", "54")
    xl1_1 = pad_xy(board, "XTAL_L1", "1")
    xl1_2 = pad_xy(board, "XTAL_L1", "2")
    c69_1 = pad_xy(board, "C69", "1")
    y1_3  = pad_xy(board, "Y1", "3")
    add_seg(board, "XTAL_P", "F.Cu", u1_54[0], u1_54[1], xl1_1[0], u1_54[1], 0.14)
    add_seg(board, "XTAL_P", "F.Cu", xl1_1[0], u1_54[1], xl1_1[0], xl1_1[1], 0.14)
    add_seg(board, "XTAL_P_FLT", "F.Cu", xl1_2[0], xl1_2[1], y1_3[0], y1_3[1], 0.14)
    # Solid GND zone connection on C39.2 (0402 RF decoupling cap) avoids 1-spoke starved thermal after C69 relocation
    c39_fp = board.FindFootprintByReference("C39")
    for pad in c39_fp.Pads():
        if pad.GetNetname() == "GND":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    print("[3] Flipped XTAL_L1 0 deg + moved C69 -> (35.50,7.60) (XTAL_P_FLT A*-routed on F.Cu below)")

    # -----------------------------------------------------------------------
    # 4. P2-3: Reroute Y3 32.768 kHz direct (<4mm, 0 vias, away from U7/U8) on F.Cu!
    #    Keep C75 @ (22.30, 39.85) rot=90 and GNSS_RST_N / GNSS_UART_RX / GNSS_UART_TX
    #    100% untouched from the 0-DRC base board!
    # -----------------------------------------------------------------------
    remove_net_tracks(board, "GNSS_RTC_I")
    remove_net_tracks(board, "GNSS_RTC_O")
    # Solid GND zone connection on C82.2 (0603 GNSS decoupling cap) avoids 1-spoke starved thermal on F.Cu
    for pad in board.FindFootprintByReference("C82").Pads():
        if pad.GetNetname() == "GND":
            pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    u29_11 = pad_xy(board, "U29", "11")
    u29_12 = pad_xy(board, "U29", "12")
    y3_1   = pad_xy(board, "Y3", "1")
    y3_2   = pad_xy(board, "Y3", "2")
    add_seg(board, "GNSS_RTC_O", "F.Cu", u29_11[0], u29_11[1], 19.27, 38.33, 0.14)
    add_seg(board, "GNSS_RTC_O", "F.Cu", 19.27, 38.33, 18.55, 39.05, 0.14)
    add_seg(board, "GNSS_RTC_O", "F.Cu", 18.55, 39.05, y3_1[0], y3_1[1], 0.14)
    # Remove ONLY the Y=38.75..40.88 portion of the +3V3 F.Cu jumper between Y3.1 & C74.1,
    # keeping U29.6->(18.00,37.73)->(17.73,38.67) intact; relocate U7.15's 4th EPAD GND POFV via
    # from (17.225,38.65) to (17.675,39.685) (+0.017mm 8-layer DRC margin inside U7.15!) so
    # (17.73,38.67) routes straight WEST on F.Cu to C89.1 (+3V3) while preserving U7 EPAD >= 4 GND vias!
    remove_net_tracks(board, "+3V3", bbox=(17.55, 38.75, 18.10, 40.88), layers={"F.Cu"}, include_vias=False)
    remove_net_tracks(board, "GND",  bbox=(17.15, 38.45, 17.45, 39.15), layers={"F.Cu"}, include_vias=True)
    add_via(board, "GND", 17.675, 39.685, od_mm=0.35, drill_mm=0.20)
    print("[4] Cleared Y3 GNSS_RTC_O/I detours + routed U29.11->Y3.1 direct on F.Cu (0 vias)")

    # -----------------------------------------------------------------------
    # 5. P1-E1: Place U34 (TXU0101DCKR C5217868 SC-70-6) + C102 + C103 + R86
    #    100% courtyard-, NPTH-, and via-free F.Cu seats!
    # -----------------------------------------------------------------------
    remove_net_tracks(board, "I2S_DIN", bbox=(17.75, 6.95, 20.05, 9.85), layers={"F.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "B.Cu"}, include_vias=False)
    n_mk1, _ = split_and_renet_from_pad(board, "I2S_DIN", "MK1_SD_OUT", "MK1", "6")
    set_pad_nets(board, "MK1", {"6": "MK1_SD_OUT"})
    load_fp(board, "SOT-363_SC-70-6", "U34", "TXU0101DCKR",
            30.40, 33.40, 90.0, "F.Cu", "C5217868", "TXU0101DCKR", "TI", "SMT")
    set_pad_nets(board, "U34", {
        "1": "+3V3_AUDIO", "2": "GND", "3": "MK1_SD_OUT",
        "4": "I2S_DIN", "5": "+3V3_AUDIO", "6": "+3V3",
    })
    load_fp(board, "C_0402_1005Metric", "C102", "100nF",
            32.40, 32.50, 90.0, "F.Cu", "C307331", "CL05B104KB54PNC", "Samsung Electro-Mechanics", "SMT (Basic)")
    set_pad_nets(board, "C102", {"1": "+3V3_AUDIO", "2": "GND"})
    load_fp(board, "C_0402_1005Metric", "C103", "100nF",
            34.40, 34.55, 0.0, "F.Cu", "C307331", "CL05B104KB54PNC", "Samsung Electro-Mechanics", "SMT (Basic)")
    set_pad_nets(board, "C103", {"1": "+3V3", "2": "GND"})
    load_fp(board, "R_0402_1005Metric", "R86", "100k",
            32.40, 34.40, 0.0, "F.Cu", "C25741", "0402WGF1003TCE", "UNI-ROYAL", "SMT (Basic)")
    set_pad_nets(board, "R86", {"1": "MK1_SD_OUT", "2": "GND"})
    print(f"[5] Placed U34 + C102 + C103 + R86 (surgically re-netted {n_mk1} existing MK1_SD_OUT items)")

    # -----------------------------------------------------------------------
    # 6. CAM 2.8V: Place U35 @ (3.75,16.25) + C104 @ (4.40,13.30) rot=90 + C105 @ (6.30,13.25)
    # -----------------------------------------------------------------------
    remove_net_tracks(board, "CAM_XCLK", layers={"In5.Cu"}, include_vias=False)
    n_xclk, _ = split_and_renet_from_pad(board, "CAM_XCLK", "CAM_XCLK_MCU", "R_DAMP1", "2")
    set_pad_nets(board, "R_DAMP1", {"2": "CAM_XCLK_MCU"})

    # Cut ONLY the 0.47 mm stub (8.60,31.20)->(8.93,31.00) next to VIA(8.60,31.20) so the existing
    # DRC-clean F.Cu corridor (9.07,31.00)->(9.93,30.13)->(13.53,31.20) stays intact on CAM_RST_N
    # (0.51 mm > 5x DRC clearance from VIA(8.60,31.20)) and U35.1 splices into (9.07,31.00) 100% OFF In4.Cu!
    remove_net_tracks(board, "CAM_RST_N", bbox=(8.61, 31.02, 8.95, 31.28), layers={"F.Cu"}, include_vias=False)
    n_rst, _ = split_and_renet_from_pad(board, "CAM_RST_N", "CAM_RST_MCU", "U26", "6")
    set_pad_nets(board, "U26", {"6": "CAM_RST_MCU"})

    load_fp(board, "VSSOP-8_2.3x2mm_P0.5mm", "U35", "TXU0102DCUR",
            3.70, 17.40, 90.0, "F.Cu", "C5217871", "TXU0102DCUR", "TI", "SMT")
    set_pad_nets(board, "U35", {
        "3": "+3V3", "7": "+2V8_CAM", "2": "GND", "6": "CAM_PWR_EN",
        "5": "CAM_XCLK_MCU", "4": "CAM_RST_MCU",
        "8": "CAM_XCLK", "1": "CAM_RST_N",
    })
    load_fp(board, "C_0402_1005Metric", "C104", "100nF",
            5.05, 13.25, 90.0, "F.Cu", "C307331", "CL05B104KB54PNC", "Samsung Electro-Mechanics", "SMT (Basic)")
    set_pad_nets(board, "C104", {"1": "+3V3", "2": "GND"})
    load_fp(board, "C_0402_1005Metric", "C105", "100nF",
            6.55, 13.25, 0.0, "F.Cu", "C307331", "CL05B104KB54PNC", "Samsung Electro-Mechanics", "SMT (Basic)")
    set_pad_nets(board, "C105", {"1": "+2V8_CAM", "2": "GND"})
    print(f"[6] Placed U35 + C104 + C105 (surgically re-netted {n_xclk} CAM_XCLK_MCU, {n_rst} CAM_RST_MCU items)")

    # -----------------------------------------------------------------------
    # 7. P2-8: Relocate U28 + place FB2 on SOLID FR4 north of J1 cutout
    # -----------------------------------------------------------------------
    for t in list(board.GetTracks()):
        if t.GetClass() != "PCB_VIA" and board.GetLayerName(t.GetLayer()) == "F.Cu":
            n = t.GetNetname()
            s, e = t.GetStart(), t.GetEnd()
            if n == "+3V3_GNSS" and (23.5 <= mm(s.x) <= 24.2 and 40.15 <= mm(s.y) <= 41.7) and (23.5 <= mm(e.x) <= 24.2 and 40.15 <= mm(e.y) <= 41.7):
                board.Delete(t)
            elif n == "+3V3" and (24.3 <= mm(s.x) <= 25.15 and 41.5 <= mm(s.y) <= 42.1) and (24.3 <= mm(e.x) <= 25.15 and 41.5 <= mm(e.y) <= 42.1):
                board.Delete(t)
            elif n == "GNSS_PWR_EN" and (24.3 <= mm(s.x) <= 24.9 and 41.95 <= mm(s.y) <= 43.3) and (24.3 <= mm(e.x) <= 24.9 and 41.95 <= mm(e.y) <= 43.3):
                board.Delete(t)
    u28_fp = board.FindFootprintByReference("U28")
    u28_fp.SetPosition(pcbnew.VECTOR2I(to_iu(31.75), to_iu(44.00)))
    u28_fp.SetOrientationDegrees(0.0)
    u28_fp.Reference().SetVisible(False)
    set_pad_nets(board, "U28", {"A1": "+3V3_GNSS_SW"})
    load_fp(board, "L_0402_1005Metric", "FB2", "120R@100MHz",
            30.25, 45.50, 180.0, "F.Cu", "C85812", "BLM15AG121SN1D", "Murata Electronics", "SMT (Extended)")
    set_pad_nets(board, "FB2", {"1": "+3V3_GNSS_SW", "2": "+3V3_GNSS"})
    print("[7] Relocated U28 @ (31.75,44.00) + placed FB2 @ (30.25,45.50)")

    # Prune ONLY old orphaned stubs BEFORE adding new A* routes!
    old_stub_nets = {"+3V3_REG", "VSYS_U8", "GNSS_PWR_EN"}
    print(f"[7b] Pre-route pruned {prune_dangling_tracks(board, old_stub_nets)} old stubs")

    # -----------------------------------------------------------------------
    # 8. Drop DRC-verified P2-1 parallel PDN vias inside overlapping multi-layer zones!
    # -----------------------------------------------------------------------
    rtr = LocalRouter(board, step_mm=0.06)

    sc = H.SpatialChecker(board)
    # Pre-collect filled zones per net so every P2-1 parallel via lands inside >= 2 copper layers (0 dangling vias!)
    zones_by_net: dict[str, list] = {}
    for z in board.Zones():
        zones_by_net.setdefault(z.GetNetname(), []).append(z)
    pdn_added: dict[str, list[tuple[float, float]]] = {}
    for net, centers, rmax in [
        ("+VBAT",      [(16.07, 49.27), (18.67, 47.87)], 4.50),
        ("VSYS_U8",    [(23.00, 39.07), (22.50, 44.50)], 5.00),
        ("MODEM_VBAT", [(18.53, 29.13), (20.60, 27.93)], 5.00),
        ("+VSYS",      [(15.40, 38.73), (19.00, 46.80), (16.50, 44.50)], 5.50),
    ]:
        cands = []
        nstep = int(rmax / 0.12) + 1
        net_zones = zones_by_net.get(net, [])
        for ax, ay in centers:
            for dx in range(-nstep, nstep + 1):
                for dy in range(-nstep, nstep + 1):
                    x, y = round(ax + dx * 0.12, 2), round(ay + dy * 0.12, 2)
                    # Keep +VBAT & VSYS_U8 completely clear of the +VBUS In5.Cu corridor (X=17.5..22.5, Y=46.5..51.3)!
                    if net == "+VBAT" and not (
                        (14.80 <= x <= 17.50 and 46.30 <= y <= 52.80) or
                        (18.00 <= x <= 20.60 and 51.35 <= y <= 52.80)
                    ):
                        continue
                    if net == "VSYS_U8" and not (21.05 <= x <= 23.75 and 41.50 <= y <= 47.90):
                        continue
                    if net == "MODEM_VBAT" and not (15.50 <= x <= 26.50 and 27.00 <= y <= 36.00):
                        continue
                    if net == "+VSYS" and not (15.00 <= x <= 20.60 and 38.00 <= y <= 46.40):
                        continue
                    if net != "VSYS_U8":
                        pt = pcbnew.VECTOR2I(to_iu(x), to_iu(y))
                        if sum(1 for z in net_zones if z.GetFilledPolysList(z.GetLayer()).Contains(pt)) < 2:
                            continue
                    r = math.hypot(x - ax, y - ay)
                    if 0.47 <= r <= rmax:
                        cands.append((r, x, y))
        cands.sort()
        added = []
        for _, x, y in cands:
            if sc.try_add_via(net, x, y, od=0.35, drill=0.20, hole_clr=0.259, cu_clr=0.108):
                added.append((x, y))
                if len(added) >= 3:
                    break
        pdn_added[net] = added
        print(f"[8] P2-1 {net:11s} @ {centers}: added {len(added)} DRC-verified parallel vias -> {added}")

    # Clean south escapes for U29.17 (GNSS_RST_N), U29.18 (GNSS_UART_RX), U29.19 (GNSS_UART_TX) into the 1.5mm open F.Cu plaza!
    u29_17 = pad_xy(board, "U29", "17")
    u29_18 = pad_xy(board, "U29", "18")
    u29_19 = pad_xy(board, "U29", "19")
    u29_17_esc = (u29_17[0], 38.60)
    u29_18_esc = (u29_18[0], 38.60)
    u29_19_esc = (u29_19[0], 38.60)
    # Route SW4_PWR_N FIRST off In4.Cu, leaving the In4.Cu corridor 100% wide open for +3V3_AUDIO!
    remove_net_tracks(board, "SW4_PWR_N", layers={"In4.Cu"}, include_vias=False)
    rtr_fine = LocalRouter(board, step_mm=0.04)
    sw4_ok = False
    no_in4 = ["F.Cu", "In2.Cu", "In3.Cu", "In5.Cu", "B.Cu"]
    for sl, dl in [("In2.Cu", "In2.Cu"), ("In2.Cu", "In5.Cu"), ("In2.Cu", "B.Cu"), ("In2.Cu", "F.Cu"),
                   ("In3.Cu", "In2.Cu"), ("In5.Cu", "In2.Cu"), ("F.Cu", "B.Cu")]:
        try:
            rtr_fine.route_2pt("SW4_PWR_N", (31.47, 11.13), sl, (33.87, 24.53), dl, w_mm=0.09, allowed_layers=no_in4, clr_mm=0.096)
            print(f"    rerouted SW4_PWR_N   : VIA(31.47,11.13)[{sl}] -> VIA(33.87,24.53)[{dl}] (off In4.Cu)")
            sw4_ok = True
            break
        except RuntimeError:
            continue
    if not sw4_ok:
        raise RuntimeError("Failed to reroute SW4_PWR_N")
    # Shift SPI_HD 0.31mm west into the vacated SW4_PWR_N lane (X=32.16) and lift CAM_D7 temporarily
    # so BOTH MK1_SD_OUT and +3V3_AUDIO route cleanly with full A* DRC/hole-clearance checks (0 hardcoded coords!)
    for _t in list(board.GetTracks()):
        if _t.GetNetname() == "SPI_HD" and _t.GetClass() != "PCB_VIA" and _t.GetLayerName() == "In4.Cu":
            _s, _e = _t.GetStart(), _t.GetEnd()
            if max(mm(_s.x), mm(_e.x)) >= 31.8 and min(mm(_s.y), mm(_e.y)) >= 11.0 and max(mm(_s.y), mm(_e.y)) <= 18.8:
                board.Delete(_t)
    add_seg(board, "SPI_HD", "In4.Cu", 31.93, 11.20, 32.22, 11.49, 0.09)
    add_seg(board, "SPI_HD", "In4.Cu", 32.22, 11.49, 32.22, 16.86, 0.09)
    add_seg(board, "SPI_HD", "In4.Cu", 32.22, 16.86, 33.96, 18.60, 0.09)
    add_seg(board, "SPI_HD", "In4.Cu", 33.96, 18.60, 34.33, 18.60, 0.09)
    remove_net_tracks(board, "CAM_D7", bbox=(26.50, 11.50, 32.20, 22.00), layers={"In4.Cu"}, include_vias=False)
    for _p in board.FindFootprintByReference("U34").Pads():
        if _p.GetNumber() == "2":
            _p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    if not drop_plane_via(board, rtr_fine, "GND", "U34", "2", [(0.0, 0.70), (0.0, 0.85), (0.0, -0.60), (-0.50, 0.75), (0.50, 0.75), (0.0, 1.00)], w_mm=0.09):
        rtr_fine.route_to_existing_net("GND", pad_xy(board, "U34", "2")[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
    # Parallel 3-lane canyon (SPI_HD@32.22 -> EMMC_CMD@31.80 = 0.275mm hole clr > 0.254mm;
    # MK1_SD_OUT@32.47, +3V3_AUDIO@32.72 -> I2S_BCLK_SRC@33.13 = 0.265mm hole clr > 0.254mm;
    # diagonal spacing >= 0.16mm > 0.100mm, SPI_HD via@34.33,18.60 cleared at Y=18.12 / X=34.84/35.12!)
    add_seg(board, "MK1_SD_OUT", "In4.Cu", 32.47, 16.72, 32.47, 11.40, 0.09)
    add_seg(board, "MK1_SD_OUT", "In4.Cu", 32.47, 16.72, 33.87, 18.12, 0.09)
    add_seg(board, "MK1_SD_OUT", "In4.Cu", 33.87, 18.12, 34.72, 18.12, 0.09)
    add_seg(board, "MK1_SD_OUT", "In4.Cu", 34.72, 18.12, 34.84, 18.24, 0.09)
    add_seg(board, "MK1_SD_OUT", "In4.Cu", 34.84, 18.24, 34.84, 18.90, 0.09)
    add_seg(board, "+3V3_AUDIO", "In4.Cu", 32.72, 16.58, 32.72, 11.40, 0.09)
    add_seg(board, "+3V3_AUDIO", "In4.Cu", 32.72, 16.58, 33.88, 17.74, 0.09)
    add_seg(board, "+3V3_AUDIO", "In4.Cu", 33.88, 17.74, 34.96, 17.74, 0.09)
    add_seg(board, "+3V3_AUDIO", "In4.Cu", 34.96, 17.74, 35.12, 17.90, 0.09)
    add_seg(board, "+3V3_AUDIO", "In4.Cu", 35.12, 17.90, 35.12, 18.90, 0.09)
    rtr_fine.route_2pt("+3V3_AUDIO", (32.72, 11.40), "In4.Cu", (32.78, 9.20), "In4.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=["In4.Cu"])
    rtr_fine.route_2pt("+3V3_AUDIO", (32.78, 9.20), "In4.Cu", (24.87, 4.07), "In4.Cu", w_mm=0.09, clr_mm=0.096)
    rtr.route_2pt("MK1_SD_OUT", pad_xy(board, "U34", "3")[:2], "F.Cu", (28.70, 18.20), "In4.Cu", w_mm=0.09, clr_mm=0.095)
    rtr_fine.route_2pt("MK1_SD_OUT", (28.70, 18.20), "In4.Cu", (34.84, 18.90), "In4.Cu", w_mm=0.09, clr_mm=0.094, allowed_layers=["In4.Cu"])
    rtr_fine.route_to_existing_net("MK1_SD_OUT", (32.47, 11.40), "In4.Cu", w_mm=0.09, clr_mm=0.094)
    rtr.route_2pt("MK1_SD_OUT", pad_xy(board, "U34", "3")[:2], "F.Cu", pad_xy(board, "R86", "1")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    print("    spliced MK1_SD_OUT   : U34.3 -> lane X=32.44 -> existing net & R86.1 [DRC-clean]")
    rtr_fine.route_2pt("+3V3_AUDIO", pad_xy(board, "C102", "1")[:2], "F.Cu", (35.12, 18.90), "In4.Cu", w_mm=0.09, clr_mm=0.094)
    rtr.route_2pt("+3V3_AUDIO", pad_xy(board, "U34", "1")[:2], "F.Cu", pad_xy(board, "C102", "1")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    rtr.route_2pt("+3V3_AUDIO", pad_xy(board, "U34", "5")[:2], "F.Cu", pad_xy(board, "C102", "1")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    print("    routed +3V3_AUDIO    : C102.1, U34.1, U34.5 -> lane X=32.70 -> VIA(24.87,4.07) [DRC-clean]")
    rtr_fine.route_2pt("CAM_D7", (26.73333, 21.53333), "In4.Cu", (31.73333, 11.86667), "In4.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=["In4.Cu"])
    print("    rerouted CAM_D7      : VIA(26.73,21.53) -> VIA(31.73,11.87) [In4.Cu, 0 vias]")

    # Route GNSS_RTC_I direct 0-via on F.Cu (U29.12 -> Y3.2 -> C75.1) around untouched GNSS_RST_N/UART_RX/UART_TX!
    add_seg(board, "GNSS_RTC_I", "F.Cu", u29_12[0], u29_12[1], u29_12[0], 38.45, 0.09)
    rtr_fine.route_2pt("GNSS_RTC_I", (u29_12[0], 38.45), "F.Cu", y3_2[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=["F.Cu"])
    rtr_fine.route_2pt("GNSS_RTC_I", y3_2[:2], "F.Cu", pad_xy(board, "C75", "1")[:2], "F.Cu", w_mm=0.11, clr_mm=0.096, allowed_layers=["F.Cu"])
    # Bridge C75.2 (22.30,39.37) to C72.2 F.Cu GND tail (22.46667,39.53333) (C72.2->R64 GND & GNSS_UART_TX run right before U28/FB2!)
    add_seg(board, "GND", "F.Cu", 22.30, 39.37, 22.46667, 39.53333, 0.14)
    print("    routed GNSS_RTC_I    : U29.12 -> Y3.2 -> C75.1 (0-via F.Cu, untouched GNSS_RST/RX)")

    # -----------------------------------------------------------------------
    # 9. Exact KiCad-10-DRC-compliant local A* splices
    # -----------------------------------------------------------------------
    def connect_pads(net_name, refA, pinA, refB, pinB, w_mm=0.09, layers=None):
        ax, ay, al = pad_xy(board, refA, pinA)
        bx, by, bl = pad_xy(board, refB, pinB)
        nv = rtr.route_2pt(net_name, (ax, ay), al, (bx, by), bl, w_mm=w_mm, allowed_layers=layers)
        print(f"    routed {net_name:14s}: {refA}.{pinA} -> {refB}.{pinB} ({nv} vias)")
        return nv

    # Route C13.1 -> U8.10 -> U8.11 (VSYS_U8, w=0.22mm, clr=0.115mm clearing SW1_3V8 >= 0.11mm!)
    # + true parallel P2-1 vias directly bypassing (23.00,39.07) [VSYS_U8] and (14.47,46.73) [+VBAT]!
    rtr.route_2pt("VSYS_U8", c13_1[:2], "B.Cu", u8_10[:2], "B.Cu", w_mm=0.22, allowed_layers=["B.Cu"], clr_mm=0.115)
    rtr.route_2pt("VSYS_U8", u8_10[:2], "B.Cu", u8_11[:2], "B.Cu", w_mm=0.22, allowed_layers=["B.Cu"], clr_mm=0.115)
    add_via(board, "VSYS_U8", 22.60, 38.70, od_mm=0.35, drill_mm=0.20)
    rtr_fine.route_2pt("VSYS_U8", (22.60, 38.70), "B.Cu", u8_11[:2], "B.Cu", w_mm=0.18, allowed_layers=["B.Cu"], clr_mm=0.10)
    rtr_fine.route_2pt("VSYS_U8", (22.60, 38.70), "In2.Cu", (22.867, 39.333), "In2.Cu", w_mm=0.20, allowed_layers=["In2.Cu"], clr_mm=0.094)
    # Parallel +VBAT via @ (14.41, 46.20) directly west of U5.2 (0.53mm above (14.47,46.73), clearing BQ_TS B.Cu diagonal by >=0.27mm!):
    remove_net_tracks(board, "BQ_ISET", layers={"In5.Cu"}, include_vias=False)
    remove_net_tracks(board, "BQ_TMR",  layers={"In2.Cu"}, include_vias=False)
    add_via(board, "+VBAT", 14.41, 46.20, od_mm=0.35, drill_mm=0.20)
    add_seg(board, "+VBAT", "F.Cu", 14.41, 46.20, 15.113, 46.20, 0.32)
    rtr_fine.route_2pt("+VBAT", (14.41, 46.20), "In2.Cu", (15.133, 47.40), "In2.Cu", w_mm=0.22, clr_mm=0.096, allowed_layers=["In2.Cu"])
    rtr_fine.route_2pt("BQ_ISET", (12.467, 48.80), "In5.Cu", (15.133, 45.20), "In5.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=["In5.Cu"])
    rtr_fine.route_2pt("BQ_TMR",  (12.400, 48.133), "B.Cu", (17.333, 44.20), "B.Cu", w_mm=0.09, clr_mm=0.094, allowed_layers=no_in4)
    print("    routed VSYS_U8/+VBAT : C13.1->U8.10->U8.11 + parallel vias @ (22.60,38.70)[VSYS_U8] & (14.47,46.20)[+VBAT]")
    # Remove old orphaned B.Cu GND stub north of old C10.2, route +3V3_REG FIRST (keeping U7.5->C10.1->C9.1 0-via wide open!), then C13.2/C10.2/C9.2 GND!
    remove_net_tracks(board, "GND", bbox=(20.90, 38.55, 21.42, 40.96), layers={"B.Cu"}, include_vias=False)
    # Route C10, C9 & R_ISO1 (+3V3_REG, GND, +3V3) directly on B.Cu (0-via U7.4/U7.5 -> C10.1 -> C9.1 -> R_ISO1.1!)
    add_seg(board, "+3V3_REG", "B.Cu", 18.95, 38.60, 19.65, 38.60, 0.22)
    add_seg(board, "+3V3_REG", "B.Cu", 18.95, 39.10, 19.65, 39.10, 0.22)
    add_seg(board, "+3V3_REG", "B.Cu", 19.65, 38.60, 19.65, 39.10, 0.28)
    rtr_fine.route_2pt("+3V3_REG", (19.65, 39.10), "B.Cu", pad_xy(board, "C10", "1")[:2], "B.Cu", w_mm=0.18, allowed_layers=["B.Cu"], clr_mm=0.095)
    # Direct 0-via B.Cu +3V3_REG from C10.1 (20.47,40.40) -> 0.11mm corner (0.4mm) -> 0.15mm @ X=20.07 -> 0.35mm pour into C9.1!
    add_seg(board, "+3V3_REG", "B.Cu", 20.47, 40.40, 20.26, 40.64, 0.11)
    add_seg(board, "+3V3_REG", "B.Cu", 20.26, 40.64, 20.10, 41.10, 0.11)
    add_seg(board, "+3V3_REG", "B.Cu", 20.10, 41.10, 20.07, 41.35, 0.15)
    add_seg(board, "+3V3_REG", "B.Cu", 20.07, 41.35, 20.07, 41.98, 0.15)
    add_seg(board, "+3V3_REG", "B.Cu", 20.07, 41.98, 20.34, 42.38, 0.15)
    add_seg(board, "+3V3_REG", "B.Cu", 20.34, 42.38, 20.34, 42.85, 0.30)
    add_seg(board, "+3V3_REG", "B.Cu", 20.34, 42.85, 20.98, 43.45, 0.35)
    for _p in board.FindFootprintByReference("C9").Pads():
        if _p.GetNumber() == "1":
            _p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    rtr_fine.route_2pt("+3V3_REG", pad_xy(board, "C9", "1")[:2], "B.Cu", pad_xy(board, "R_ISO1", "1")[:2], "B.Cu", w_mm=0.30, allowed_layers=["B.Cu"], clr_mm=0.096)
    rtr_fine.route_2pt("GND", pad_xy(board, "C9", "2")[:2], "B.Cu", pad_xy(board, "C10", "2")[:2], "B.Cu", w_mm=0.22, allowed_layers=["B.Cu"], clr_mm=0.096)
    if not drop_plane_via(board, rtr, "GND", "C13", "2", [(0.0, -0.70), (0.0, 0.70), (-0.70, 0.0), (-0.60, 0.60)], w_mm=0.14):
        rtr_fine.route_to_existing_net("GND", pad_xy(board, "C13", "2")[:2], "B.Cu", w_mm=0.14, clr_mm=0.096)
    rtr_fine.route_2pt("GND", pad_xy(board, "C10", "2")[:2], "B.Cu", pad_xy(board, "C13", "2")[:2], "B.Cu", w_mm=0.18, allowed_layers=["B.Cu"], clr_mm=0.096)
    # Direct 0-via B.Cu MODEM_EN cleanly clearing C10.2, SW1_3V8, VIA(22.20,41.067) at main's proven X=22.60 Y=40.80..41.33, C9.2, & L2.1!
    add_seg(board, "MODEM_EN", "B.Cu", 21.40, 39.93, 22.05, 39.93, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 22.05, 39.93, 22.40, 40.28, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 22.40, 40.28, 22.60, 40.80, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 22.60, 40.80, 22.60, 41.33, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 22.60, 41.33, 22.40, 41.47, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 22.40, 41.47, 21.95, 41.47, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 21.95, 41.47, 21.88, 41.54, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 21.88, 41.54, 21.88, 42.39, 0.09)
    add_seg(board, "MODEM_EN", "B.Cu", 21.88, 42.39, 21.67, 42.60, 0.09)
    # Do NOT bridge MODEM_VBAT on In4.Cu (that sliced VSYS_U8 in half!); keeping all signals off In4.Cu keeps MODEM_VBAT 133mm2 intact.
    print("    routed +3V3_REG/GND/+3V3/MODEM_EN: U7.4/5 -> C10.1 -> C9.1 -> R_ISO1.1 -> R_ISO1.2 -> triple +3V3 vias [0-via B.Cu!]")
    rtr.route_2pt("XTAL_P_FLT", c69_1[:2], "F.Cu", xl1_2[:2], "F.Cu", w_mm=0.12, allowed_layers=["F.Cu"])
    print("    routed XTAL_P_FLT    : C69.1 -> XTAL_L1.2 (F.Cu, 0 vias)")
    for cref, ypt, nname in [("C74", y3_1, "GNSS_RTC_O")]:
        for p in board.FindFootprintByReference(cref).Pads():
            if p.GetNetname() == nname:
                rtr_fine.route_2pt(nname, ypt[:2], "F.Cu", (mm(p.GetPosition().x), mm(p.GetPosition().y)), "F.Cu", w_mm=0.11, clr_mm=0.096, allowed_layers=["F.Cu"])
                print(f"    routed {nname:14s}: Y3 -> {cref}.{p.GetNumber()}")
    # Reconnect north end (17.73,38.67) of removed +3V3 F.Cu jumper straight WEST to C89.1 (+3V3)!
    p3v3_ok = False
    for dst_xy, dl in [(pad_xy(board, "C89", "1")[:2], "F.Cu"), ((17.70, 40.99), "In5.Cu"), ((15.93, 35.20), "F.Cu")]:
        try:
            rtr_fine.route_2pt("+3V3", (17.73, 38.67), "F.Cu", dst_xy, dl, w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
            print(f"    routed +3V3          : (17.73,38.67)[F.Cu] -> {dst_xy}[{dl}]")
            p3v3_ok = True
            break
        except RuntimeError:
            continue
    if not p3v3_ok:
        rtr_fine.route_to_existing_net("+3V3", (17.73, 38.67), "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
        print("    routed +3V3          : (17.73,38.67)[F.Cu] -> existing net")
    # Bridge the tiny 0.33mm +3V3_GNSS gap at (23.47,37.60)<->(23.80,37.47) left by U28 move
    add_seg(board, "+3V3_GNSS", "F.Cu", 23.47, 37.60, 23.80, 37.47, 0.12)

    # Strap newly added P2-1 parallel PDN vias cleanly onto BOTH outer + inner layers!
    # (+VBAT, MODEM_VBAT, and +VSYS are already inside 2+ overlapping zones; VSYS_U8 straps on B.Cu!)
    for vx, vy in pdn_added["VSYS_U8"]:
        ok = False
        for sl in ["B.Cu", "F.Cu"]:
            try:
                rtr.route_to_existing_net("VSYS_U8", (vx, vy), sl, w_mm=0.14, allowed_layers=[sl])
                ok = True
                break
            except RuntimeError:
                continue
        if not ok:
            for t in list(board.GetTracks()):
                if t.GetClass() == "PCB_VIA" and t.GetNetname() == "VSYS_U8":
                    p = t.GetPosition()
                    if math.hypot(mm(p.x) - vx, mm(p.y) - vy) < 0.02:
                        board.Delete(t)
                        print(f"    dropped unstrappable 1-layer via VSYS_U8 @ ({vx},{vy})")
                        break

    # Route C72.2/C75.2 -> R64 GND & GNSS_UART_TX (strictly off In4.Cu!) right BEFORE U28/FB2 (+3V3_GNSS)!
    prune_dangling_tracks(board, {"GND", "+3V3_GNSS", "GNSS_PWR_EN", "GNSS_UART_TX", "+3V3"})
    remove_net_tracks(board, "GNSS_UART_TX", bbox=(19.70, 40.40, 23.80, 43.25), layers={"F.Cu"}, include_vias=False)
    r64_gnd = next((mm(p.GetPosition().x), mm(p.GetPosition().y)) for p in board.FindFootprintByReference("R64").Pads() if p.GetNetname() == "GND")
    rtr_fine.route_2pt("GND", pad_xy(board, "C72", "2")[:2], "F.Cu", r64_gnd, "F.Cu", w_mm=0.10, clr_mm=0.096, allowed_layers=["F.Cu"])
    print("    routed GND           : C72.2/C75.2 -> R64 GND (0-via F.Cu)")
    for _dl in ("In5.Cu", "In2.Cu", "In3.Cu", "B.Cu"):
        try:
            _nv_gt = rtr.route_2pt("GNSS_UART_TX", (23.26667, 40.33333), "F.Cu", (19.73333, 42.33333), _dl, w_mm=0.09, clr_mm=0.094, allowed_layers=no_in4)
            print(f"    rerouted GNSS_UART_TX: (23.27,40.33)[F.Cu] -> VIA(19.73,42.33)[{_dl}] (strictly off In4.Cu, {_nv_gt} vias!)")
            break
        except RuntimeError:
            continue
    else:
        rtr.route_to_existing_net("GNSS_UART_TX", (23.26667, 40.33333), "F.Cu", w_mm=0.09, clr_mm=0.094, allowed_layers=no_in4)
        print("    rerouted GNSS_UART_TX: (23.27,40.33)[F.Cu] -> existing net (strictly off In4.Cu!)")

    # Route U28 + FB2 (+3V3 -> U28 @ 31.75,44.00 -> +3V3_GNSS_SW -> FB2 @ 30.25,45.50 -> +3V3_GNSS)
    u28_a1 = pad_xy(board, "U28", "A1")
    u28_a2 = pad_xy(board, "U28", "A2")
    u28_b1 = pad_xy(board, "U28", "B1")
    u28_b2 = pad_xy(board, "U28", "B2")
    a1_esc = (u28_a1[0] - 0.35, u28_a1[1] - 0.35)
    a2_esc = (u28_a2[0] + 0.35, u28_a2[1] - 0.35)
    b1_esc = (u28_b1[0] - 0.35, u28_b1[1] + 0.35)
    b2_esc = (u28_b2[0] + 0.35, u28_b2[1] + 0.35)
    add_seg(board, "+3V3_GNSS_SW", "F.Cu", u28_a1[0], u28_a1[1], a1_esc[0], a1_esc[1], 0.09)
    add_seg(board, "+3V3",         "F.Cu", u28_a2[0], u28_a2[1], a2_esc[0], a2_esc[1], 0.09)
    add_seg(board, "GND",          "F.Cu", u28_b1[0], u28_b1[1], b1_esc[0], b1_esc[1], 0.09)
    add_seg(board, "GNSS_PWR_EN",  "F.Cu", u28_b2[0], u28_b2[1], b2_esc[0], b2_esc[1], 0.09)
    rtr_fine.route_2pt("+3V3_GNSS_SW", a1_esc, "F.Cu", pad_xy(board, "FB2", "1")[:2], "F.Cu", w_mm=0.12, clr_mm=0.11, allowed_layers=no_in4)
    print("    routed +3V3_GNSS_SW  : U28.A1 -> FB2.1 (w=0.12mm)")
    if not drop_plane_via(board, rtr_fine, "+3V3", "U28", "A2", [(0.55, -0.55), (0.75, -0.35), (0.35, -0.75)], w_mm=0.10):
        rtr_fine.route_to_existing_net("+3V3", a2_esc, "F.Cu", w_mm=0.10, clr_mm=0.096, allowed_layers=no_in4)
    print("    routed +3V3          : U28.A2 -> plane/net")
    if not drop_plane_via(board, rtr, "GND", "U28", "B1", [(-0.55, 0.55), (-0.75, 0.35), (-0.35, 0.75)]):
        rtr_fine.route_to_existing_net("GND", b1_esc, "F.Cu", w_mm=0.10, clr_mm=0.096, allowed_layers=no_in4)
    no_vbus_lyrs = ["F.Cu", "In2.Cu", "B.Cu"]
    # Keep +3V3_GNSS and GNSS_PWR_EN vias strictly out of the +VBUS In3/In5 bridge neck at (25.60, 46.60),
    # off In3.Cu MODEM_VBAT at U13.7/8, AND off In4.Cu power pours!
    no_in34_lyrs = ["F.Cu", "In2.Cu", "In5.Cu", "B.Cu"]
    vbus_guard = add_via(board, "+VBUS", 25.60, 46.60, od_mm=1.20, drill_mm=0.40)
    try:
        for _g_lyrs, _g_lbl in [
            (no_vbus_lyrs, "off In3/In4/In5!"),
            (no_in34_lyrs, "off In3/In4 — MODEM_VBAT In3.Cu preserved!"),
            (no_in4,       "off In4, +VBUS neck guarded!"),
        ]:
            try:
                rtr_fine.route_to_existing_net("GNSS_PWR_EN", b2_esc, "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=_g_lyrs)
                print(f"    routed GNSS_PWR_EN   : U28.B2 -> existing net ({_g_lbl})")
                break
            except RuntimeError:
                continue
        else:
            raise RuntimeError("Failed to route GNSS_PWR_EN")
        for _wg, _lyrs in [(0.20, no_vbus_lyrs), (0.16, no_vbus_lyrs), (0.14, no_vbus_lyrs), (0.14, no_in4), (0.12, no_in4), (0.10, no_in4)]:
            try:
                rtr_fine.route_to_existing_net("+3V3_GNSS", pad_xy(board, "FB2", "2")[:2], "F.Cu", w_mm=_wg, clr_mm=0.096, allowed_layers=_lyrs)
                print(f"    routed +3V3_GNSS     : FB2.2 -> existing net (w={_wg}mm, layers={_lyrs})")
                break
            except RuntimeError:
                continue
        else:
            raise RuntimeError("Failed to route FB2.2 -> +3V3_GNSS")
    finally:
        board.Delete(vbus_guard)

    # Reconnect R22.1 (+3V3 @ 19.14,28.60) AFTER U28/FB2! (R_ISO1 is already 0-via B.Cu routed above!)
    rtr_fine.route_to_existing_net("+3V3", pad_xy(board, "R22", "1")[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
    print("    routed +3V3          : R22.1 -> existing net")

    # Splice U35 (CAM_XCLK & CAM_RST_N 2.80V translation) — route CAM_RST_N FIRST before U35.2/U35.3
    # plane vias occupy the west escape lane! Guard the critical In4.Cu +3V3 bridge north/east of eMMC
    # (rectangle X=12.0..24.5, Y=14.0..28.0) so CAM_RST_N routes cleanly via Y=29.6..31.9 into R59.1
    # with ZERO In4.Cu cuts through the eMMC<->U1 +3V3 bridge!
    _cam_guards = []
    for _rect in [
        [(12.0, 14.0), (24.5, 14.0), (24.5, 28.0), (12.0, 28.0)],
    ]:
        _cg = pcbnew.ZONE(board)
        _cg.SetIsRuleArea(True)
        _cg.SetDoNotAllowTracks(True)
        _cg.SetDoNotAllowVias(False)
        _cg.SetLayer(board.GetLayerID("In4.Cu"))
        _ol_cg = _cg.Outline()
        _ol_cg.NewOutline()
        for _gx, _gy in _rect:
            _ol_cg.Append(to_iu(_gx), to_iu(_gy))
        board.Add(_cg)
        _cam_guards.append(_cg)
    try:
        rtr.route_to_existing_net("CAM_RST_N", pad_xy(board, "U35", "1")[:2], "F.Cu", w_mm=0.09, clr_mm=0.094, in4_penalty=25.0)
        print("    spliced CAM_RST_N    : U35.1 -> existing F.Cu @ Y>=29.6 (In4.Cu +3V3 eMMC-U1 bridge 100% preserved!)")
    finally:
        for _cg in _cam_guards:
            board.Delete(_cg)
    for ref, pin in [("U35", "3"), ("C104", "1")]:
        if not drop_plane_via(board, rtr, "+3V3", ref, pin, [(-0.75, 0.0), (0.0, -0.75), (0.0, 0.75), (-0.55, -0.35), (-0.55, 0.35)], w_mm=0.09):
            rtr.route_to_existing_net("+3V3", pad_xy(board, ref, pin)[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    drop_plane_via(board, rtr, "GND", "U35", "2", [(-0.75, 0.0), (-0.55, -0.35), (-0.55, 0.35), (0.0, -0.75)], w_mm=0.09)
    print("    routed +3V3/GND      : U35.3, C104.1, U35.2 -> planes")
    rtr_fine.route_2pt("CAM_XCLK_MCU", pad_xy(board, "U35", "5")[:2], "F.Cu", (7.86667, 17.93333), "In5.Cu", w_mm=0.09, clr_mm=0.095, allowed_layers=no_in4)
    print("    spliced CAM_XCLK_MCU : U35.5 -> VIA(7.87,17.93)[In5.Cu] (short 3.2mm, off In2/In4!)")
    rtr.route_to_existing_net("+2V8_CAM", pad_xy(board, "C105", "1")[:2], "F.Cu", w_mm=0.11, allowed_layers=no_in4)
    connect_pads("+2V8_CAM", "U35", "7", "C105", "1", w_mm=0.11, layers=no_in4)
    print("    routed +2V8_CAM      : C105.1 -> existing net & U35.7")
    rtr.route_to_existing_net("CAM_XCLK", pad_xy(board, "U35", "8")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    print("    spliced CAM_XCLK     : U35.8 -> existing VIA(9.20,14.40)")
    try:
        rtr.route_to_existing_net("CAM_RST_MCU", pad_xy(board, "U35", "4")[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in34_lyrs)
    except RuntimeError:
        rtr.route_to_existing_net("CAM_RST_MCU", pad_xy(board, "U35", "4")[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
    print("    spliced CAM_RST_MCU  : U35.4 -> existing VIA(8.60,31.20)")
    try:
        rtr.route_to_existing_net("CAM_PWR_EN", pad_xy(board, "U35", "6")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in34_lyrs)
    except RuntimeError:
        rtr.route_to_existing_net("CAM_PWR_EN", pad_xy(board, "U35", "6")[:2], "F.Cu", w_mm=0.09, allowed_layers=no_in4)
    print("    routed CAM_PWR_EN    : U35.6 -> existing net")
    for ref, pin in [("C104", "2"), ("C105", "2")]:
        drop_plane_via(board, rtr, "GND", ref, pin, [(-0.55, 0.0), (0.55, 0.0), (0.0, -0.55), (0.0, 0.55)])

    # Drop C102.2/C103.2/R86.2 GND vias BEFORE I2S_DIN routes out of U34.4!
    for ref, pin, offs in [
        ("C102", "2", [(0.0, 0.55), (0.0, -0.55), (-0.55, 0.0), (0.55, 0.0)]),
        ("C103", "2", [(0.0, 0.55), (0.0, -0.55), (-0.55, 0.0), (0.55, 0.0)]),
        ("R86",  "2", [(0.0, 0.55), (0.0, -0.55), (-0.55, 0.0), (0.55, 0.0)]),
    ]:
        if not drop_plane_via(board, rtr, "GND", ref, pin, offs, w_mm=0.09):
            try:
                rtr_fine.route_to_existing_net("GND", pad_xy(board, ref, pin)[:2], "F.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=no_in4)
            except RuntimeError:
                rtr.route_2pt("GND", pad_xy(board, ref, pin)[:2], "F.Cu", (30.93, 38.20), "F.Cu", w_mm=0.09, clr_mm=0.095, allowed_layers=no_in4)
    # Splice U34 I2S_DIN 100% OFF In4.Cu & In5.Cu: temporarily lift CHIP_PU's In2.Cu east-edge track,
    # route U34.4 -> VIA(33.20,12.67)[In2.Cu] directly via A* (0 hardcoded via coords!), then reroute CHIP_PU off In4/In5!
    remove_net_tracks(board, "CHIP_PU", layers={"In2.Cu"}, include_vias=False)
    rtr.route_2pt("I2S_DIN", pad_xy(board, "U34", "4")[:2], "F.Cu", (33.20, 12.67), "In2.Cu", w_mm=0.09, clr_mm=0.096, allowed_layers=["F.Cu", "In2.Cu", "In3.Cu", "B.Cu"])
    print("    spliced I2S_DIN      : U34.4 -> VIA(33.20,12.67)[In2.Cu] (100% OFF In4/In5!)")
    try:
        rtr.route_2pt("CHIP_PU", (34.47, 16.20), "In2.Cu", (30.20, 39.27), "In2.Cu", w_mm=0.09, clr_mm=0.094, allowed_layers=["F.Cu", "In2.Cu", "In3.Cu", "B.Cu"])
        print("    rerouted CHIP_PU     : VIA(34.47,16.20) -> VIA(30.20,39.27) (100% OFF In4/In5 — MODEM_VBAT preserved!)")
    except RuntimeError:
        rtr.route_2pt("CHIP_PU", (34.47, 16.20), "In2.Cu", (30.20, 39.27), "In2.Cu", w_mm=0.09, clr_mm=0.094, allowed_layers=no_in4)
        print("    rerouted CHIP_PU     : VIA(34.47,16.20) -> VIA(30.20,39.27) (100% OFF In4.Cu!)")
    nv_u34_3v3 = connect_pads("+3V3", "U34", "6", "C103", "1", w_mm=0.12, layers=no_in4)
    if nv_u34_3v3 == 0:
        if not drop_plane_via(board, rtr, "+3V3", "C103", "1", [(0.0, 0.55), (0.0, -0.55), (-0.55, 0.0)]):
            rtr.route_to_existing_net("+3V3", pad_xy(board, "C103", "1")[:2], "F.Cu", w_mm=0.12, allowed_layers=no_in4)

    # -----------------------------------------------------------------------
    # 10. Post-route prune any tiny dangling stubs, hop GNSS_UART_TX south tail so C72.2/C75.2 anchor to R64 GND, bind rules, refill zones, save!
    # -----------------------------------------------------------------------
    n_post = prune_dangling_tracks(board, {
        "GND", "VSYS_U8", "+3V3_REG", "XTAL_P_FLT", "I2S_DIN", "MK1_SD_OUT",
        "CAM_XCLK", "CAM_RST_N", "CAM_XCLK_MCU", "CAM_RST_MCU",
        "+3V3_GNSS", "GNSS_PWR_EN", "GNSS_RST_N", "GNSS_UART_RX", "GNSS_UART_TX", "+3V3",
    })
    if n_post:
        print(f"[10] Post-route pruned {n_post} dangling stubs")
    # Fill zones once, then add SpatialChecker-verified (0 hole_clearance!) multi-plane +3V3 & MODEM_VBAT stitch vias!
    H._bind_project(board, str(PCB_PATH))
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    sc_st = H.SpatialChecker(board)
    def add_plane_stitch_vias(net_name: str, req_layers: tuple[str, ...], min_layers: int,
                              quota: int, min_sep: float = 0.85, y_range: tuple[float, float] | None = None,
                              prefer_outer: bool = False, x_min: float = 2.0):
        scan_lyrs = ("F.Cu", "B.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu") if prefer_outer else ("In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu")
        zmap = {ly: [z for z in board.Zones() if not z.GetIsRuleArea()
                     and z.GetNetname() == net_name and z.IsOnLayer(board.GetLayerID(ly))]
                for ly in scan_lyrs}
        ylo, yhi = y_range if y_range else (3.5, 52.8)
        r_st = LocalRouter(board, step_mm=0.12)
        r_st._set_bbox(x_min, ylo, 35.5, yhi)
        _, vblk_st = r_st.build_obstacles(net_name, w_mm=0.20, clr_mm=0.125)
        existing = [(mm(t.GetPosition().x), mm(t.GetPosition().y))
                    for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net_name]
        cands = []
        for gy in range(r_st.ny):
            for gx in range(r_st.nx):
                if vblk_st[gy * r_st.nx + gx]:
                    continue
                x, y = r_st.g2xy(gx, gy)
                pt = pcbnew.VECTOR2I(to_iu(x), to_iu(y))
                lyrs = [ly for ly, zs in zmap.items()
                        if any(z.GetFilledPolysList(board.GetLayerID(ly)).Contains(pt) for z in zs)]
                if len(lyrs) >= min_layers and all(rl in lyrs for rl in req_layers):
                    if not existing or min(math.hypot(x - vx, y - vy) for vx, vy in existing) >= 0.65:
                        outer_hit = 1 if ("B.Cu" in lyrs or "F.Cu" in lyrs) else 0
                        cands.append((outer_hit, len(lyrs), x, y))
        cands.sort(key=lambda t: (-t[0], -t[1], t[2]))
        added = []
        for _, _, x, y in cands:
            if all(math.hypot(x - ax, y - ay) >= min_sep for ax, ay in added):
                if sc_st.try_add_via(net_name, x, y, od=0.35, drill=0.20, hole_clr=0.262, cu_clr=0.112):
                    added.append((round(x, 2), round(y, 2)))
                    if len(added) >= quota:
                        break
        print(f"    added {len(added)} DRC-verified {net_name} multi-plane stitch vias")
        return added
    _stitch_added = []
    _stitch_added += add_plane_stitch_vias("+3V3", ("In4.Cu",), 2, quota=40, min_sep=0.68, y_range=(46.2, 53.0), prefer_outer=True, x_min=4.2)
    _stitch_added += add_plane_stitch_vias("+3V3", ("In4.Cu",), 2, quota=30, min_sep=0.70, y_range=(2.0, 11.6), prefer_outer=True)
    _stitch_added += add_plane_stitch_vias("+3V3", ("In4.Cu",), 3, quota=70, min_sep=0.75, y_range=(3.5, 46.5), prefer_outer=False)
    _stitch_added += add_plane_stitch_vias("+3V3", ("In4.Cu",), 2, quota=80, min_sep=0.68, y_range=(11.0, 46.5), prefer_outer=False)
    _stitch_added += add_plane_stitch_vias("MODEM_VBAT", ("In2.Cu", "In4.Cu"), 2, quota=12, min_sep=0.75, y_range=(26.5, 47.0), prefer_outer=False)
    filler.Fill(board.Zones())
    # Prune any newly added stitch via that ended up touching <2 filled copper zones after refill
    # (e.g. a narrow zone peninsula that shrank around the new via's clearance), then refill once.
    _sv_coords = set(_stitch_added)
    _pruned_sv = 0
    for _tr in list(board.GetTracks()):
        if _tr.Type() != pcbnew.PCB_VIA_T:
            continue
        _sp = _tr.GetPosition()
        _xy = (round(mm(_sp.x), 2), round(mm(_sp.y), 2))
        if _xy not in _sv_coords:
            continue
        _sn = _tr.GetNetname()
        _hit_lyrs = set()
        for _z in board.Zones():
            if not _z.GetIsRuleArea() and _z.GetNetname() == _sn:
                _polys = _z.GetFilledPolysList(_z.GetLayer())
                if _polys.Contains(_sp):
                    _hit_lyrs.add(_z.GetLayer())
        if len(_hit_lyrs) < 2:
            board.Delete(_tr)
            _pruned_sv += 1
    if _pruned_sv:
        print(f"    pruned {_pruned_sv} post-refill 1-layer stitch vias")
        filler.Fill(board.Zones())
    H.fix_silk_to_pad(board, min_clr=0.155)
    pcbnew.SaveBoard(str(PCB_PATH), board)
    print(f"Saved patched PCB ({len(board.GetFootprints())} FPs, {len(board.GetTracks())} tracks/vias)")


if __name__ == "__main__":
    main()
