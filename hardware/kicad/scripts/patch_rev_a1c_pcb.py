#!/usr/bin/env python3
"""Surgical Rev A.1c PCB patcher for Charm (runs under ~/.local/bin/kicad-python).

Eliminates the C9.2/C10.2/C13.2 B.Cu GND island (aux://kn-041342 P2-1) and
tightens GND return vias on U8 output caps (C14.2/C15.2), CBULK3.2, and C45.2:
  1. C9.2/C10.2 GND POFV via @ (21.280, 41.120) — in-pad on C9.2 (d=0.52 mm) and
     0.74 mm from C10.2, nudging F.Cu R38 +0.26 mm south (Y=41.55->41.81) and
     In5.Cu:+3V3_GNSS south to Y=41.80.
  2. C13.2 GND POFV via @ (20.150, 39.380) — in-pad on C13.2 (d=0.43 mm),
     shifting F.Cu:GNSS_RTC_I diagonal NW below U29.12 (0-via F.Cu, 9.926 mm)
     and cleanly detouring B.Cu:+3V3_REG, F.Cu:GNSS_RST_N, F.Cu:GNSS_UART_RX,
     In3.Cu:SW3_MICOFF_N, and In5.Cu:GNSS_UART_TX around the via (0 extra vias,
     0 disturbance to Y3/U7/U8/C9/R_ISO1/C13).
  3. Zero-disturbance GND POFV vias on C15.2 (28.250, 40.500, d=0.39 mm in-pad),
     C14.2 (28.200, 36.800, d=0.43 mm in-pad, slight In2.Cu:SW3_MICOFF_N nudge),
     CBULK3.2 (7.340, 23.350, d=0.56 mm), and C45.2 (18.830, 24.500, d=0.14 mm in-pad).
  4. Refills all 8-layer copper zones via pcbnew.ZONE_FILLER and cleans silkscreen.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pcbnew

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
import harden_pcb as H  # noqa: E402
import patch_rev_a1b_pcb as P1B  # noqa: E402

KICAD_DIR = SCRIPT_DIR.parent
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
IU = 1e6


def _seg_in_box(tr, layer_name: str, net_name: str, x0: float, x1: float, y0: float, y1: float, board) -> bool:
    if tr.GetClass() != "PCB_TRACK":
        return False
    if board.GetLayerName(tr.GetLayer()) != layer_name or tr.GetNetname() != net_name:
        return False
    s, e = tr.GetStart(), tr.GetEnd()
    ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
    return max(ax, bx) >= x0 and min(ax, bx) <= x1 and max(ay, by) >= y0 and min(ay, by) <= y1


def _has_gnd_via_near(board: pcbnew.BOARD, x: float, y: float, tol: float = 0.05) -> bool:
    for tr in board.GetTracks():
        if tr.GetClass() == "PCB_VIA" and tr.GetNetname() == "GND":
            p = tr.GetPosition()
            if math.hypot(p.x / IU - x, p.y / IU - y) <= tol:
                return True
    return False


def _add_chain(board: pcbnew.BOARD, layer: str, net: str, pts: list[tuple[float, float]], w: float) -> None:
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if math.hypot(bx - ax, by - ay) > 1e-4:
            H.add_track(board, layer, net, ax, ay, bx, by, w)


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB_PATH))
    if _has_gnd_via_near(board, 21.280, 41.120) and _has_gnd_via_near(board, 20.150, 39.380):
        print("patch_rev_a1c_pcb: already applied (idempotent no-op)")
        return

    # ------------------------------------------------------------------
    # 1. C9.2 / C10.2 GND POFV via @ (21.280, 41.120)
    # ------------------------------------------------------------------
    # 1a. Nudge F.Cu R38 (0402 SW3_MICOFF_N pull-up) +0.260 mm south: Y=41.550 -> 41.810
    r38 = next(fp for fp in board.GetFootprints() if fp.GetReference() == "R38")
    r38.SetPosition(pcbnew.VECTOR2I(H.pt(21.300, 41.810)))
    # Replace R38.1 (+3V3) short pad stub, and detour the F.Cu +3V3 bridge (21.133,42.533)->(22.600,42.533)
    # south of R38.2 (Y=41.810) and MODEM_EN via (21.667,42.600) so it clears R38.2 cleanly.
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "F.Cu", "+3V3", 20.75, 20.85, 41.50, 41.90, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ay, by = s.y / IU, e.y / IU
            if max(ay, by) <= 41.90:
                board.Delete(tr)
        elif _seg_in_box(tr, "F.Cu", "+3V3", 21.12, 22.62, 42.10, 42.75, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if math.hypot(e.x - s.x, e.y - s.y) > 1000 and min(ax, bx) >= 21.12 and max(ax, bx) <= 22.62 and min(ay, by) >= 42.10:
                board.Delete(tr)
    _add_chain(board, "F.Cu", "+3V3", [(20.790, 41.810), (20.800, 41.867)], 0.100)
    # Replace R38.2 (SW3_MICOFF_N) redundant double loop with clean 2-seg path to via (22.200, 41.067)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "F.Cu", "SW3_MICOFF_N", 21.70, 22.25, 41.04, 41.65, board):
            s, e = tr.GetStart(), tr.GetEnd()
            if math.hypot(e.x - s.x, e.y - s.y) > 1000:  # keep via pad dot if present
                board.Delete(tr)
    _add_chain(board, "F.Cu", "SW3_MICOFF_N", [(21.810, 41.810), (22.200, 41.420), (22.200, 41.067)], 0.090)
    # Reroute F.Cu +3V3 (21.133,42.533) -> (22.600,42.533) cleanly around R38.2 & MODEM_EN via
    lr0 = P1B.LocalRouter(board, step_mm=0.05)
    lr0.route_2pt("+3V3", (21.133, 42.533), "F.Cu", (22.600, 42.533), "F.Cu",
                  w_mm=0.115, allowed_layers=["F.Cu"], clr_mm=0.110)

    # 1b. Detour In5.Cu:+3V3_GNSS south of (21.280, 41.120) at Y=41.800
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In5.Cu", "+3V3_GNSS", 20.10, 21.70, 40.95, 42.65, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            # Only remove the north bend segments inside X<=21.66, Y<=42.60
            if max(ax, bx) <= 21.66 and max(ay, by) <= 42.60:
                board.Delete(tr)
    _add_chain(board, "In5.Cu", "+3V3_GNSS", [(21.650, 41.800), (20.140, 41.800), (20.140, 42.593)], 0.090)

    # 1c. Place GND POFV via @ (21.280, 41.120) (in-pad on C9.2, d=0.52mm; d_C10.2=0.74mm)
    H.add_via(board, "GND", 21.280, 41.120, od=0.35, drill=0.20)
    _add_chain(board, "B.Cu", "GND", [(21.160, 41.160), (21.280, 41.120), (21.430, 40.400)], 0.220)
    print("[1] Placed C9.2/C10.2 GND POFV via @ (21.280, 41.120)")

    # ------------------------------------------------------------------
    # 2. C13.2 GND POFV via @ (20.150, 39.380) — IN-PAD on C13.2 (d=0.43 mm)
    # ------------------------------------------------------------------
    # 2a. Shift F.Cu:GNSS_RTC_I diagonal NW to turn directly below U29.12 @ Y=38.330
    # (stays 100% F.Cu-only 0-via, 9.926 mm, >=0.40 mm clear of GNSS_RTC_O and >=0.15 mm
    # clear of U29.11/Y3.1) so GNSS_RST_N (X=19.40) and GNSS_UART_RX (X=19.60) clear (20.15,39.38)
    # by >=0.277 mm hole clearance.
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "F.Cu", "GNSS_RTC_I", 19.19, 20.02, 37.99, 40.06, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if min(ax, bx) >= 19.19 and max(ax, bx) <= 20.02 and min(ay, by) >= 37.99 and max(ay, by) <= 40.06:
                board.Delete(tr)
    _add_chain(
        board, "F.Cu", "GNSS_RTC_I",
        [(20.000, 38.000), (20.000, 38.330), (19.200, 39.130), (19.200, 40.040)],
        0.090,
    )

    # Remove the local track sub-chains intersecting (20.150, 39.380) before placing the via:
    # B.Cu:+3V3_REG sub-chain (19.640,39.120) -> (20.470,40.400)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "B.Cu", "+3V3_REG", 19.63, 20.50, 39.11, 40.42, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if min(ax, bx) >= 19.63 and max(ax, bx) <= 20.50 and min(ay, by) >= 39.11 and max(ay, by) <= 40.42:
                board.Delete(tr)
    # F.Cu:GNSS_RST_N segment past U29.17 fanout: (21.533,38.467) -> via (19.733,40.867)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "F.Cu", "GNSS_RST_N", 19.35, 21.54, 38.45, 40.90, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if math.hypot(e.x - s.x, e.y - s.y) > 1000 and max(ax, bx) <= 21.54:
                board.Delete(tr)
    # F.Cu:GNSS_UART_RX segment past U29.18 fanout: (21.933,38.733) -> via (19.800,40.333)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "F.Cu", "GNSS_UART_RX", 19.75, 21.94, 38.72, 40.40, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if math.hypot(e.x - s.x, e.y - s.y) > 1000 and max(ax, bx) <= 21.94:
                board.Delete(tr)
    # In5.Cu:GNSS_UART_TX diagonal (22.910,36.780) -> (19.790,39.900)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In5.Cu", "GNSS_UART_TX", 19.78, 22.92, 36.77, 39.91, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if (abs(ax - 22.910) < 0.02 and abs(bx - 19.790) < 0.02) or (
                abs(bx - 22.910) < 0.02 and abs(ax - 19.790) < 0.02
            ):
                board.Delete(tr)
    # In3.Cu:SW3_MICOFF_N (22.133,41.067) -> (20.333,39.267) -> (14.533,39.267)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In3.Cu", "SW3_MICOFF_N", 14.50, 22.15, 39.25, 41.10, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
            if min(ay, by) <= 39.30:
                board.Delete(tr)

    # 2b. Place C13.2 GND POFV via @ (20.150, 39.380) (IN-PAD on C13.2, d=0.43mm, 0.00mm pad-edge!)
    H.add_via(board, "GND", 20.150, 39.380, od=0.35, drill=0.20)
    _add_chain(board, "B.Cu", "GND", [(20.150, 39.380), (20.550, 39.220)], 0.220)
    print("[2] Placed C13.2 in-pad GND POFV via @ (20.150, 39.380)")

    # 2c. Re-route the 5 local tracks cleanly around (20.150, 39.380) with 0 extra signal vias!
    # F.Cu:GNSS_RST_N along X=19.400 lane (0.11 mm clear of GNSS_RTC_I @ 19.20, 0.11 mm clear of GNSS_UART_RX @ 19.60)
    _add_chain(
        board, "F.Cu", "GNSS_RST_N",
        [(21.533, 38.467), (20.180, 38.467), (19.400, 39.247), (19.400, 40.533), (19.733, 40.867)],
        0.090,
    )
    print("    rerouted F.Cu:GNSS_RST_N (0 extra vias)")
    # F.Cu:GNSS_UART_RX along X=19.600 lane (0.277 mm hole-clr to (20.15,39.38), >=0.112 mm clear of GNSS_RST_N)
    _add_chain(
        board, "F.Cu", "GNSS_UART_RX",
        [(21.933, 38.733), (20.200, 38.733), (19.600, 39.333), (19.600, 40.133), (19.800, 40.333)],
        0.090,
    )
    print("    rerouted F.Cu:GNSS_UART_RX (0 extra vias)")
    # B.Cu:+3V3_REG wide bridge west & south of (20.150, 39.380) to C10.1 (20.470, 40.400)
    # Clears (20.150,39.380) by 0.48 mm (0.32 mm hole) and (19.800,40.333) by 0.44 mm (0.28 mm hole)
    _add_chain(
        board, "B.Cu", "+3V3_REG",
        [(19.640, 39.120), (19.640, 39.550), (20.230, 40.140), (20.470, 40.380), (20.470, 40.400)],
        0.120,
    )
    print("    rerouted B.Cu:+3V3_REG bridge (0 extra vias)")
    # In5.Cu:GNSS_UART_TX (22.910,36.780) -> (19.790,39.900) staying on In5.Cu
    lr = P1B.LocalRouter(board, step_mm=0.05)
    lr.route_2pt("GNSS_UART_TX", (22.910, 36.780), "In5.Cu", (19.790, 39.900), "In5.Cu",
                 w_mm=0.090, allowed_layers=["In5.Cu"], clr_mm=0.105)
    print("    rerouted In5.Cu:GNSS_UART_TX (0 extra vias)")
    # In3.Cu:SW3_MICOFF_N (22.133,41.067) -> (14.533,39.267) staying on In3.Cu, detouring south of (20.150,39.380)
    lr.route_2pt("SW3_MICOFF_N", (22.133, 41.067), "In3.Cu", (14.533, 39.267), "In3.Cu",
                 w_mm=0.090, allowed_layers=["In3.Cu"], clr_mm=0.105)
    print("    rerouted In3.Cu:SW3_MICOFF_N (0 extra vias)")

    # ------------------------------------------------------------------
    # 3. Bonus zero-disturbance GND POFV vias: C15.2, C14.2, CBULK3.2, C45.2
    # ------------------------------------------------------------------
    # 3a. C15.2 (U8 MODEM_3V8_PRE output cap, in-pad, 0 track moves)
    H.add_via(board, "GND", 28.250, 40.500, od=0.35, drill=0.20)
    print("[3a] Placed C15.2 in-pad GND POFV via @ (28.250, 40.500)")

    # 3b. C14.2 (U8 MODEM_3V8_PRE output cap, in-pad, nudge In2.Cu:SW3_MICOFF_N east)
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In2.Cu", "SW3_MICOFF_N", 28.35, 28.70, 35.45, 37.95, board):
            s, e = tr.GetStart(), tr.GetEnd()
            ay, by = s.y / IU, e.y / IU
            if min(ay, by) >= 35.45 and max(ay, by) <= 37.95:
                board.Delete(tr)
    H.add_via(board, "GND", 28.200, 36.800, od=0.35, drill=0.20)
    lr.route_2pt("SW3_MICOFF_N", (28.400, 35.467), "In2.Cu", (28.400, 37.933), "In2.Cu",
                 w_mm=0.090, allowed_layers=["In2.Cu"], clr_mm=0.105)
    print("[3b] Placed C14.2 in-pad GND POFV via @ (28.200, 36.800) + nudged In2.Cu:SW3_MICOFF_N")

    # 3c. CBULK3.2 (MODEM_VBAT 100 uF bulk cap, 0 track moves)
    H.add_via(board, "GND", 7.340, 23.350, od=0.35, drill=0.20)
    _add_chain(board, "B.Cu", "GND", [(7.340, 23.350), (6.840, 23.600)], 0.220)
    print("[3c] Placed CBULK3.2 GND POFV via @ (7.340, 23.350)")

    # 3d. C45.2 (+3V3 decoupling cap, in-pad, 0 track moves)
    H.add_via(board, "GND", 18.830, 24.500, od=0.35, drill=0.20)
    print("[3d] Placed C45.2 in-pad GND POFV via @ (18.830, 24.500)")

    # ------------------------------------------------------------------
    # 4. Bind project rules, refill all 8L copper zones, clean silk, save
    # ------------------------------------------------------------------
    H._bind_project(board, str(PCB_PATH))
    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())
    H.fix_silk_to_pad(board, min_clr=0.155)
    pcbnew.SaveBoard(str(PCB_PATH), board)
    n_vias = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA")
    n_gnd = sum(1 for t in board.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "GND")
    print(f"Saved {PCB_PATH.name} ({len(board.GetFootprints())} FPs, {n_vias} vias [{n_gnd} GND])")


if __name__ == "__main__":
    main()
