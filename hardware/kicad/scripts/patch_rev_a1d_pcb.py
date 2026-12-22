#!/usr/bin/env python3
"""Surgical Rev A.1d PCB patcher for Charm (runs under ~/.local/bin/kicad-python).

Closes the Astra Electrical audit (aux://kn-041554) P2 PCB findings without
moving any component footprint, courtyard, connector, mounting hole, or outline:

  1. P2-PCB-2 — Eliminate all 4 topological single-barrel PDN via cuts:
     - Cut 1 (+VBAT J_BT1.3 -> U5.2/3, via (16.067, 49.267)):
       Route parallel In5.Cu +VBAT feeders (18.667, 47.867) -> (18.590, 51.430)
       and (20.400, 47.333) -> (20.300, 51.300) (w=0.200 mm) bridging the U5/C3
       side to the J_BT1/U6 multi-via bank without slicing In2.Cu:+3V3.
     - Cut 2 (MODEM_3V8_PRE U8.4/5 -> U13.1/2, via (31.400, 41.600)):
       Shift In2.Cu:+VSYS (30.733, 44.133) -> (32.200, 42.667) slightly SE and
       place a parallel MODEM_3V8_PRE POFV via at (30.800, 43.300) tied to the
       U13.1/2 F.Cu island and all 5 inner/bottom MODEM_3V8_PRE planes.
     - Cuts 3 & 4 (MODEM_VBAT CBULK2..5 branch, vias (8.533, 37.200) and
       (4.800, 32.133)):
       (a) Cut 3: place an in-pad MODEM_VBAT POFV via directly inside C19.1 at
       (11.950, 36.550) bridging B.Cu <-> In2.Cu:MODEM_VBAT after nudging
       In3.Cu:RF_SW_GNSS east to x=12.500 and In5.Cu:USIM_VDD west to x=11.450.
       (b) Cut 4: place a zero-blocker in-pad MODEM_VBAT POFV via on CBULK2.1 at
       (3.700, 20.200) + parallel In4.Cu feeder (w=0.140 mm) to (8.533, 37.200),
       leaving x=8.8..12.2 of the In4.Cu +3V3 highway completely uncut.

  2. P2-PCB-1 — Fix USB_D_P / USB_D_N B-arm skew (2.396 mm -> <= 0.10 mm) and
     In3.Cu:GNSS_UART_TX broadside crosstalk under the In2.Cu USB trunk:
     - Keep A6/A7 (37.527 / 37.545 mm, delta=0.018 mm) and the coupled In2.Cu
       trunk (x=29.245/29.510, w=0.100, s=0.165) intact.
     - Tighten B6 B.Cu entry (28.750, 46.775) -> (28.750, 46.300) ->
       (28.250, 45.800) (B6 = 37.891 mm) and length-match B7 on B.Cu east of
       ESD_USB1 with a clean 45-deg-mitered trombone clearing (30.800, 43.300),
       GND via (30.267, 44.600), and ESD_CC1 so |B6 - B7| <= 0.10 mm.
     - Move In3.Cu:GNSS_UART_TX vertical run from x=29.270 (directly under
       USB_D_P) east to x=30.300 (>= 0.79 mm clear of D-, >= 1.055 mm clear of
       D+) with a single 90-deg orthogonal crossing at y=32.850.

  3. Bind project rules, refill all 8-layer copper zones, clean silk, and save.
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


def _has_via_near(board: pcbnew.BOARD, net: str, x: float, y: float, tol: float = 0.05) -> bool:
    for tr in board.GetTracks():
        if tr.GetClass() == "PCB_VIA" and tr.GetNetname() == net:
            p = tr.GetPosition()
            if math.hypot(p.x / IU - x, p.y / IU - y) <= tol:
                return True
    return False


def _add_chain(board: pcbnew.BOARD, layer: str, net: str, pts: list[tuple[float, float]], w: float) -> None:
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        if math.hypot(bx - ax, by - ay) > 1e-4:
            H.add_track(board, layer, net, ax, ay, bx, by, w)


def _seg_in_box(tr, layer_name: str, net_name: str, x0: float, x1: float, y0: float, y1: float, board) -> bool:
    if tr.GetClass() != "PCB_TRACK":
        return False
    if board.GetLayerName(tr.GetLayer()) != layer_name or tr.GetNetname() != net_name:
        return False
    s, e = tr.GetStart(), tr.GetEnd()
    ax, ay, bx, by = s.x / IU, s.y / IU, e.x / IU, e.y / IU
    return min(ax, bx) >= x0 and max(ax, bx) <= x1 and min(ay, by) >= y0 and max(ay, by) <= y1


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB_PATH))
    if _has_via_near(board, "MODEM_3V8_PRE", 30.800, 43.300) and _has_via_near(board, "MODEM_VBAT", 3.700, 20.200):
        print("patch_rev_a1d_pcb: already applied (idempotent no-op)")
        return

    # ------------------------------------------------------------------
    # 1. Cut 1 (+VBAT J_BT1.3 -> U5.2/3, closing (16.067, 49.267) cut)
    # ------------------------------------------------------------------
    lr_fine = P1B.LocalRouter(board, step_mm=0.05)
    lr_fine.route_2pt(
        "+VBAT", (18.66667, 47.86667), "In5.Cu", (18.590, 51.430), "In5.Cu",
        w_mm=0.200, allowed_layers=["In5.Cu"], clr_mm=0.105,
    )
    lr_fine.route_2pt(
        "+VBAT", (20.400, 47.33333), "In5.Cu", (20.300, 51.300), "In5.Cu",
        w_mm=0.200, allowed_layers=["In5.Cu"], clr_mm=0.105,
    )
    print("[1] Added parallel +VBAT In5.Cu bridges closing (16.067, 49.267) & C3.1 cuts (In2.Cu:+3V3 untouched)")

    # ------------------------------------------------------------------
    # 2. Cut 2 (MODEM_3V8_PRE U8.4/5 -> U13.1/2, closing (31.4, 41.6) cut)
    # ------------------------------------------------------------------
    # 2a. Shift In2.Cu:+VSYS (30.733, 44.133) -> (32.200, 42.667) slightly SE so
    #     MODEM_3V8_PRE via @ (30.800, 43.300) has >= 0.80 mm hole clearance.
    removed_vsys = 0
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In2.Cu", "+VSYS", 30.70, 32.25, 42.60, 44.20, board):
            board.Delete(tr)
            removed_vsys += 1
    assert removed_vsys >= 2, f"Expected >=2 In2.Cu:+VSYS segs, removed {removed_vsys}"
    _add_chain(
        board, "In2.Cu", "+VSYS",
        [(30.73333, 44.13333), (31.300, 44.13333), (32.200, 43.23333), (32.200, 42.66667)],
        0.500,
    )
    # 2b. Place parallel MODEM_3V8_PRE POFV via @ (30.800, 43.300) and tie cleanly to
    #     U13.1/2 F.Cu track (30.550, 43.210)->(31.150, 43.210).
    H.add_via(board, "MODEM_3V8_PRE", 30.800, 43.300, od=0.35, drill=0.20)
    _add_chain(board, "F.Cu", "MODEM_3V8_PRE", [(30.800, 43.210), (30.800, 43.300)], 0.200)
    print("[2] Placed parallel MODEM_3V8_PRE POFV via @ (30.800, 43.300) + shifted In2.Cu:+VSYS SE")

    # ------------------------------------------------------------------
    # 3. Cuts 3 & 4 (MODEM_VBAT CBULK2..5 branch: (8.533, 37.2) & (4.8, 32.133))
    # ------------------------------------------------------------------
    # Cut 3 (8.533, 37.200): place an in-pad POFV via directly inside C19.1 (11.92,
    # 36.55, B.Cu -> In2.Cu:MODEM_VBAT zone) after nudging two 0.090 mm signal traces
    # (In3.Cu:RF_SW_GNSS east to x=12.500; In5.Cu:USIM_VDD west to x=11.450).
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In3.Cu", "RF_SW_GNSS", 11.55, 12.65, 35.55, 37.30, board):
            board.Delete(tr)
    _add_chain(
        board, "In3.Cu", "RF_SW_GNSS",
        [(12.600, 35.600), (12.500, 35.700), (12.500, 37.033333), (12.266670, 37.266670)],
        0.090,
    )
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In5.Cu", "USIM_VDD", 11.30, 11.70, 34.15, 36.95, board):
            board.Delete(tr)
    _add_chain(
        board, "In5.Cu", "USIM_VDD",
        [
            (11.666670, 34.200000),
            (11.666670, 35.800000),
            (11.450000, 36.016670),
            (11.450000, 36.750000),
            (11.333330, 36.866670),
            (11.333330, 36.933330),
        ],
        0.090,
    )
    H.add_via(board, "MODEM_VBAT", 11.950, 36.550, od=0.35, drill=0.20)
    # Cut 4 (4.800, 32.133): zero-blocker in-pad POFV via on CBULK2.1 (3.700, 20.200)
    # + parallel In4.Cu feeder staying at x~3.8 down to y=35.8 before turning east
    # to (8.533, 37.200), keeping x=4.1..12.2 of the In4.Cu +3V3 highway completely
    # open through the narrow y=28..35 throat, plus 5 multi-plane +3V3 stitch vias.
    H.add_via(board, "MODEM_VBAT", 3.700, 20.200, od=0.35, drill=0.20)
    lr_cbulk = P1B.LocalRouter(board, step_mm=0.10)
    lr_cbulk.route_2pt(
        "MODEM_VBAT", (3.700, 20.200), "In4.Cu", (3.850, 35.800), "In4.Cu",
        w_mm=0.125, allowed_layers=["In4.Cu"], clr_mm=0.105,
    )
    lr_cbulk.route_2pt(
        "MODEM_VBAT", (3.850, 35.800), "In4.Cu", (8.533330, 37.200000), "In4.Cu",
        w_mm=0.125, allowed_layers=["In4.Cu"], clr_mm=0.105,
    )
    for vx, vy in (
        (3.600, 47.800),
        (3.800, 49.000),
        (24.200, 49.400),
        (30.600, 25.000),
        (33.000, 37.800),
    ):
        H.add_via(board, "+3V3", vx, vy, od=0.35, drill=0.20)
    print("[3] Placed C19.1 (11.950, 36.550) & CBULK2.1 (3.700, 20.200) MODEM_VBAT POFV vias + 5 +3V3 stitch vias")

    # ------------------------------------------------------------------
    # 4. P2-PCB-1a — USB_D_P / USB_D_N B-arm length match (|B6-B7| <= 0.10 mm)
    # ------------------------------------------------------------------
    # 4a. Tighten B.Cu:USB_D_P B6 entry (28.75, 46.775) -> (28.25, 45.80) (-0.293 mm -> B6=37.891 mm)
    removed_b6 = 0
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "B.Cu", "USB_D_P", 28.20, 28.80, 45.75, 46.80, board):
            board.Delete(tr)
            removed_b6 += 1
    assert removed_b6 == 2, f"Expected 2 B6 B.Cu segs, removed {removed_b6}"
    _add_chain(
        board, "B.Cu", "USB_D_P",
        [(28.750, 46.775), (28.750, 46.300), (28.250, 45.800)],
        0.100,
    )

    # 4b. Replace B.Cu:USB_D_N B7 arm (30.25, 46.775) -> (30.32, 43.65) with a clean
    #     length-matched serpentine clearing (30.800, 43.300), GND via (30.267, 44.600),
    #     ESD_USB1.4/5, ESD_CC1.1/2, and USB_CC1.
    removed_b7 = 0
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "B.Cu", "USB_D_N", 30.20, 31.10, 43.60, 46.80, board):
            s, e = tr.GetStart(), tr.GetEnd()
            # Keep the A7 end segment (30.32, 43.48) -> (30.32, 43.65)
            ay, by = s.y / IU, e.y / IU
            if min(ay, by) >= 43.64:
                board.Delete(tr)
                removed_b7 += 1
    assert removed_b7 == 5, f"Expected 5 B7 B.Cu segs, removed {removed_b7}"
    # Exact target: B6 = 37.8915 mm, Trunk(D-) = 31.9030 mm -> Arm(B7) target = 5.9885 mm
    pts_b7 = [
        (30.250, 46.775),
        (30.250, 45.980),
        (30.750, 45.480),
        (30.750, 45.280),
        (31.260, 45.280),
        (31.260, 44.940),
        (30.750, 44.940),
        (30.750, 44.600),
        (31.260, 44.600),
        (31.260, 44.260),
        (30.750, 44.260),
        (30.750, 43.920),
        (30.890, 43.920),
        (30.890, 43.800),
        (30.470, 43.800),
        (30.320, 43.650),
    ]
    _add_chain(board, "B.Cu", "USB_D_N", pts_b7, 0.100)
    b7_arm = sum(math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in zip(pts_b7, pts_b7[1:]))
    print(f"[4] Length-matched USB B-arm: B6=37.891 mm, B7={31.9030 + b7_arm:.3f} mm (arm={b7_arm:.3f} mm)")

    # ------------------------------------------------------------------
    # 5. P2-PCB-1b — Move In3.Cu:GNSS_UART_TX off USB_D_P trunk (x=29.27 -> 30.30)
    # ------------------------------------------------------------------
    removed_gnss = 0
    for tr in list(board.GetTracks()):
        if _seg_in_box(tr, "In3.Cu", "GNSS_UART_TX", 26.60, 30.05, 31.60, 35.25, board):
            board.Delete(tr)
            removed_gnss += 1
    assert removed_gnss == 9, f"Expected 9 In3.Cu:GNSS_UART_TX segs, removed {removed_gnss}"
    _add_chain(
        board, "In3.Cu", "GNSS_UART_TX",
        [
            (29.990, 35.220),
            (30.300, 34.910),
            (30.300, 32.850),
            (27.860, 32.850),
            (26.630, 31.620),
        ],
        0.090,
    )
    print("[5] Moved In3.Cu:GNSS_UART_TX to x=30.300 (>=0.79 mm clear of USB trunk, 90-deg crossing @ y=32.850)")

    # ------------------------------------------------------------------
    # 6. Bind project rules, refill all 8L copper zones, clean silk, save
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
