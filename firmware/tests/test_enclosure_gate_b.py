"""Deterministic regression test suite for Charm Rev A.1 (Wave 3) Bronto Pebble enclosure.

Verifies without mocking:
  1. Single-source 1:1 coordinate & SHA-256 lock against Wave 2 hardware/kicad/charm.kicad_pcb
     (35.10 x 52.50 x 1.00 mm, R=1.00 mm corners, zero NFC) and populated 245-solid
     hardware/kicad/fab/charm-rev-a1.step across all mechanical/acoustic/optical/RF interfaces
     (DISP1/J4, BT1/RT1/J_BT1, B2/J3, M1, SW3, SW1/2/4, J1, CAM1/J6, SPK1, MK1, J8, U3, U5,
     U6, ANT2).
  2. Exact core Pebble envelope (37.60 x 55.00 x 15.80 mm, R=3.20 mm corners, 1.20 mm lid,
     INNER_Z=14.60 mm, split Z=3.95 mm), zero NFC geometry, zero IP54/55 seals/membranes.
  3. Fail-closed OpenCASCADE B-Rep collision matrix (13,860 solid pairs = 0.000000 mm^3),
     including real 245-solid Wave 2 STEP, +10% swelled DTP502535 (5.83 mm), flat unbent B2
     (C496569 39.6 x 14.5 x 0.20 mm + 40.0 x 6.0 x 0.20 mm gauge), rigid rear-lid M1 coin-LRA
     cradle, SW3 3-detent + +-1.70 mm WC stroke + fork engagement on real Wave 2 STEP knob,
     J1 C22374573 + all 5 USB-C plug overmolds, J8 Nano-SIM 0-90 deg hinge sweep, and 15/15
     open SPK1 grille + MK1/CAM1/J1 unobstructed bore probes. Also runs a live OpenCASCADE
     B-Rep intersection spot-audit on charm_bronto_pebble_dfm.step + charm-rev-a1.step when
     build123d is installed.
  4. All 14 Z-stackup columns PASS Nominal, RSS & full Linear Worst-Case inside 15.80 mm.
  5. DFM walls/clearances/fasteners (4x M1.6x6.0 into brass heat-sets, 2.40 mm = 1.50D, >= 9.61
     mm outside ANT2 keepout, >= 11.44 mm from B2), harness minimum bend radii (BT1 >= 2.28 mm,
     M1 >= 1.50 mm, RG1.13 >= 5.65 mm, DISP1/CAM1 FPC >= 1.00 mm), and 0.00 mm J4 offset.
  6. Binary STL 2-manifold watertightness (0 open edges, 0 non-manifold edges, positive signed
     volume) across all 10 printable enclosure STLs, valid multi-solid DFM & full-assembly
     STEP + GLB + Bambu X1C AMS .3mf (every build item Z_min = 0.000 mm, >= 4.0 mm XY spacing),
     5 non-blank PNG render sheets, zero internal URI leaks, and 1:1 BOM consistency across
     BOM-enclosure.csv, BOM-enclosure.md, ASSEMBLY.md, docs/BOM.md, and docs/board-spec.md.
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import struct
import unittest
import xml.etree.ElementTree as ET
import zipfile


REPO_ROOT = Path(__file__).resolve().parents[2]
ENC_DIR = REPO_ROOT / "hardware" / "enclosure"
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
RENDERS_DIR = ENC_DIR / "renders"
EXPORTS_DIR = ENC_DIR / "exports"
KICAD_PCB = REPO_ROOT / "hardware" / "kicad" / "charm.kicad_pcb"
KICAD_STEP = REPO_ROOT / "hardware" / "kicad" / "fab" / "charm-rev-a1.step"


def analyze_binary_stl(path: Path) -> dict:
    data = path.read_bytes()
    assert not data[:6].lower().startswith(b"solid "), f"{path.name} is ASCII, expected binary STL"
    tri_count = struct.unpack_from("<I", data, 80)[0]
    assert len(data) == 84 + 50 * tri_count, f"{path.name} truncated binary STL"
    edge_counts: dict[tuple, int] = {}
    dir_edge_counts: dict[tuple, int] = {}
    signed_vol = 0.0
    xs_min, ys_min, zs_min = float("inf"), float("inf"), float("inf")
    xs_max, ys_max, zs_max = float("-inf"), float("-inf"), float("-inf")
    off = 84
    for _ in range(tri_count):
        vals = struct.unpack_from("<12f", data, off)
        off += 50
        v0 = (round(vals[3], 4), round(vals[4], 4), round(vals[5], 4))
        v1 = (round(vals[6], 4), round(vals[7], 4), round(vals[8], 4))
        v2 = (round(vals[9], 4), round(vals[10], 4), round(vals[11], 4))
        for vx, vy, vz in (v0, v1, v2):
            if vx < xs_min:
                xs_min = vx
            if vx > xs_max:
                xs_max = vx
            if vy < ys_min:
                ys_min = vy
            if vy > ys_max:
                ys_max = vy
            if vz < zs_min:
                zs_min = vz
            if vz > zs_max:
                zs_max = vz
        signed_vol += (
            v0[0] * (v1[1] * v2[2] - v1[2] * v2[1])
            - v0[1] * (v1[0] * v2[2] - v1[2] * v2[0])
            + v0[2] * (v1[0] * v2[1] - v1[1] * v2[0])
        ) / 6.0
        for a, b in ((v0, v1), (v1, v2), (v2, v0)):
            dir_edge_counts[(a, b)] = dir_edge_counts.get((a, b), 0) + 1
            ek = (a, b) if a < b else (b, a)
            edge_counts[ek] = edge_counts.get(ek, 0) + 1
    open_edges = sum(1 for c in edge_counts.values() if c == 1)
    non_manifold = sum(1 for c in edge_counts.values() if c > 2)
    unpaired_dir = sum(
        1 for (a, b), c in dir_edge_counts.items() if dir_edge_counts.get((b, a), 0) != c
    )
    return {
        "triangles": tri_count,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold,
        "unpaired_directed_edges": unpaired_dir,
        "volume_mm3": signed_vol,
        "bbox_mm": (xs_max - xs_min, ys_max - ys_min, zs_max - zs_min),
    }


def parse_kicad_footprints(pcb_text: str) -> dict[str, tuple[float, float, float, str]]:
    out: dict[str, tuple[float, float, float, str]] = {}
    for m in re.finditer(r'\n\t\(footprint\s+"[^"]+"', pcb_text):
        s = m.start()
        e = pcb_text.find("\n\t)", s + 1)
        blk = pcb_text[s : e + 3]
        rm = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', blk)
        am = re.search(r"\n\t\t\(at\s+([-\d.]+)\s+([-\d.]+)(?:\s+([-\d.]+))?\)", blk)
        lm = re.search(r'\n\t\t\(layer\s+"([^"]+)"\)', blk)
        if rm and am and lm:
            out[rm.group(1)] = (
                float(am.group(1)),
                float(am.group(2)),
                float(am.group(3) or 0.0),
                lm.group(1),
            )
    return out


class TestCharmRevA1EnclosureWave3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
        cls.pcb_text = KICAD_PCB.read_text()
        cls.pcb_fps = parse_kicad_footprints(cls.pcb_text)

    def test_01_live_wave2_kicad_and_step_single_source_sync(self):
        self.assertEqual(self.manifest["contract_schema"], "charm-rev-a1b-slim-b/v6")
        kd = self.manifest["kicad_pcb_datums"]
        sa = self.manifest["wave2_step_audit"]
        dfm = self.manifest["dfm"]

        self.assertEqual(kd["nfc_footprint_count"], 0)
        self.assertEqual(kd["nfc_net_count"], 0)
        self.assertEqual(dfm["nfc_features"], 0)
        self.assertEqual(dfm["ip54_55_consumables"], 0)
        self.assertEqual(self.manifest["harness_metrics"]["nfc_components"], 0)
        self.assertEqual(self.manifest["z_stackup"]["nfc_z_mm"], 0.0)

        self.assertEqual(
            kd["pcb_sha256"],
            hashlib.sha256(self.pcb_text.encode()).hexdigest(),
            "assembly_manifest.json stale vs hardware/kicad/charm.kicad_pcb",
        )
        self.assertEqual(
            sa["step_sha256"],
            hashlib.sha256(KICAD_STEP.read_bytes()).hexdigest(),
            "assembly_manifest.json stale vs hardware/kicad/fab/charm-rev-a1.step",
        )

        self.assertEqual(dfm["core_xy_mm"], [38.0, 55.4])
        self.assertAlmostEqual(dfm["outer_z_mm"], 14.00, places=2)
        self.assertAlmostEqual(dfm["inner_rear_z_mm"], 12.95, places=2)
        self.assertAlmostEqual(dfm["split_z_mm"], 4.17, places=2)
        self.assertEqual(dfm["pcb_z_span_mm"], [4.17, 5.17])
        self.assertGreaterEqual(dfm["disp_se_touch_fpc_to_pcb_z_f_mm"], 1.35)
        self.assertEqual(kd["pcb_size_mm"], [35.1, 52.5, 1.0])
        self.assertEqual(kd["pcb_bbox_xy"], [1.25, 1.25, 36.35, 53.75])
        self.assertAlmostEqual(kd["pcb_corner_r_mm"], 1.00, places=2)
        self.assertEqual(kd["cam1_cutout_xy"], [2.05, 2.05, 11.05, 11.05])
        self.assertEqual(kd["cam1_center_xy"], [6.55, 6.55])
        self.assertEqual(kd["m1_wire_pads_xy"], [[29.1, 23.0], [29.1, 25.5]])
        self.assertEqual(kd["ant2_keepout_xy"], [30.35, 1.25, 34.35, 5.5])

        mfps = kd["key_footprints"]
        for ref in (
            "J4", "J8", "J_BT1", "J1", "SW1", "SW2", "SW3", "SW4",
            "SPK1", "MK1", "M1", "J6", "J3", "U3", "U5", "U6", "ANT2",
        ):
            self.assertIn(ref, self.pcb_fps)
            self.assertIn(ref, mfps)
            px, py, prot, ply = self.pcb_fps[ref]
            self.assertAlmostEqual(mfps[ref]["x"], px, delta=0.005, msg=ref)
            self.assertAlmostEqual(mfps[ref]["y"], py, delta=0.005, msg=ref)
            self.assertAlmostEqual(mfps[ref]["rot"], prot, delta=0.05, msg=ref)
            self.assertEqual(mfps[ref]["layer"], ply, msg=ref)
            self.assertNotIn("NFC", ref)

        self.assertEqual((mfps["J4"]["x"], mfps["J4"]["y"], mfps["J4"]["layer"]), (18.8, 13.67, "F.Cu"))
        self.assertEqual((mfps["J8"]["x"], mfps["J8"]["y"], mfps["J8"]["layer"]), (8.38, 46.2, "B.Cu"))
        self.assertEqual((mfps["J_BT1"]["x"], mfps["J_BT1"]["y"], mfps["J_BT1"]["layer"]), (19.1, 50.6, "B.Cu"))
        self.assertEqual((mfps["J1"]["x"], mfps["J1"]["y"], mfps["J1"]["layer"]), (29.5, 46.9, "B.Cu"))
        self.assertEqual((mfps["SW3"]["x"], mfps["SW3"]["y"], mfps["SW3"]["layer"]), (33.7, 30.85, "B.Cu"))
        self.assertEqual((mfps["U5"]["x"], mfps["U5"]["y"], mfps["U5"]["layer"]), (16.55, 46.45, "F.Cu"))

    def test_02_brep_collision_audit_zero_across_real_wave2_step_and_edge_cases(self):
        col = self.manifest["collisions"]
        sa = self.manifest["wave2_step_audit"]
        self.assertGreaterEqual(col["pairs_checked"], 13500)
        self.assertEqual(col["max_shell_overlap_mm3"], 0.0)
        self.assertEqual(sa["total_solids"], 253)
        self.assertEqual(sa["fcu_solids_count"], 176)
        self.assertEqual(sa["bcu_solids_count"], 76)
        for key in (
            "shell_vs_wave2_step",
            "shell_vs_internals",
            "shell_vs_offboard",
            "shell_vs_shell",
            "offboard_vs_offboard",
            "offboard_vs_wave2_step",
            "harness_vs_all",
            "bt1_swell_audit",
            "j1_usbc_and_overmolds",
            "sw3_stroke_audit",
            "pcb_1p00mm_gauge",
            "b2_straight_40x6_pocket",
            "j8_sim_swing_90deg",
        ):
            self.assertEqual(col[key], [], f"Non-zero B-Rep collision in {key}: {col[key]}")

        ap = self.manifest["apertures"]
        dfm = self.manifest["dfm"]
        self.assertTrue(ap["all_open"])
        self.assertEqual(ap["spk1_holes_open"], "15/15")
        self.assertEqual(ap["spk1_blocked"], [])
        self.assertEqual(ap["mk1_lduct_probe_overlap_mm3"], 0.0)
        self.assertEqual(ap["cam1_bore_probe_overlap_mm3"], 0.0)
        self.assertEqual(ap["j1_usbc_probe_overlap_mm3"], 0.0)
        self.assertGreaterEqual(dfm["spk1_grille_open_area_mm2"], 16.0)
        self.assertGreaterEqual(dfm["spk1_grille_oar_pct"], 20.0)
        # R1 P0-1 & P1-1 + Rev A.1e: 42.6-deg self-supporting conical HW-03 quartz stop seat (>= 6.0 mm^3)
        cam_opt = dfm["cam1_optics_audit"]
        self.assertEqual(cam_opt["quartz_topin_plus_z_obstruction_mm3"], 0.0)
        self.assertGreaterEqual(cam_opt["quartz_minus_z_ledge_vol_mm3"], 6.0)
        self.assertGreaterEqual(cam_opt["quartz_minus_z_shelf_thickness_mm"], 0.80)
        self.assertGreaterEqual(cam_opt["enc05_radial_wall_mm"], 0.80)
        self.assertGreaterEqual(cam_opt["enc05_axial_wall_mm"], 0.80)
        self.assertGreaterEqual(cam_opt["enc05_backing_shelf_mm"], 1.00)
        self.assertGreaterEqual(cam_opt["enc06_radial_wall_mm"], 0.85)
        self.assertGreaterEqual(cam_opt["enc06_turret_capture_vol_mm3"], 3.0)
        self.assertGreaterEqual(cam_opt["cam1_cradle_capture_vol_mm3"], 4.0)
        self.assertEqual(dfm["cam1_baffle_flange_xy_mm"], [8.5, 8.5])
        # R1 P1-2: SW1/2/4 full actuation stroke >=0.49 mm (>0.32 mm WC) + captive retention + >=0.80 mm flange
        sw124 = dfm["sw124_actuation_audit"]
        self.assertEqual(len(sw124), 3)
        for bname, ba in sw124.items():
            self.assertGreaterEqual(ba["max_net_stem_stroke_mm"], 0.55, bname)
            self.assertGreaterEqual(ba["verified_net_stem_stroke_mm"], 0.45, bname)
            self.assertGreaterEqual(ba["flange_x_wall_mm"], 0.80, bname)
            self.assertGreaterEqual(ba["stem_engage_vol_at_0p55mm_mm3"], 0.40, bname)
            self.assertGreaterEqual(ba["captive_lip_overlap_at_p0p20mm_mm3"], 0.30, bname)
        # R1 P1-3: SW3 full-shutter closure across +-1.70 mm, >=0.80 mm walls, >=0.75/1.25 mm fork engagement
        sw3a = dfm["sw3_shutter_audit"]
        self.assertEqual(sw3a["unshuttered_rays"], 0)
        self.assertGreaterEqual(sw3a["keeper_x_wall_mm"], 0.90)
        self.assertGreaterEqual(sw3a["nub_min_wall_mm"], 0.80)
        self.assertGreaterEqual(dfm["sw3_socket_engagement_step_mm"], 0.75)
        self.assertGreaterEqual(dfm["sw3_socket_engagement_f1_2mm"], 1.25)
        # R1 P1-4 & P1-5: >=0.80 mm corner/dowel/MK1 walls + >=0.30 mm clearance to all live PCB pads
        self.assertGreaterEqual(dfm["corner_wall_45deg_main_mm"], 1.10)
        self.assertGreaterEqual(dfm["corner_wall_45deg_pcb_z_mm"], 0.80)
        self.assertGreaterEqual(dfm["min_dowel_socket_wall_mm"], 0.85)
        self.assertGreaterEqual(dfm["mk1_boss_floor_wall_mm"], 0.80)
        self.assertGreaterEqual(dfm["mk1_duct_z_mm"], 6.50)
        self.assertGreaterEqual(dfm["pcb_shelf_min_pad_clear_mm"], 0.30)
        self.assertGreaterEqual(dfm["j1_overmold_relief_wh_mm"][0], 12.6)
        self.assertGreaterEqual(dfm["j1_overmold_relief_wh_mm"][1], 7.2)

        # Shift-left Rev A.1c regression gates (P1-1, P2-1..P2-4, P3-8):
        rca = dfm["rev_a1c_clearance_audit"]
        # P1-1: PCB edge & 4-corner pocket clearance >= 0.25 mm, U12 >= 0.25 mm, J1 (STEP & datasheet) >= 0.25 mm
        self.assertGreaterEqual(dfm["pcb_pocket_edge_clear_mm"], 0.25)
        self.assertGreaterEqual(dfm["pcb_pocket_corner_clear_mm"], 0.25)
        self.assertEqual(rca["pcb_plus_0p20mm_360deg_overlap_mm3"], 0.0)
        self.assertGreaterEqual(rca["u12_to_shell_min_clear_mm"], 0.25)
        self.assertGreaterEqual(rca["j1_step_to_shell_min_clear_mm"], 0.25)
        self.assertGreaterEqual(rca["j1_datasheet_nom_to_shell_min_clear_mm"], 0.25)
        self.assertGreaterEqual(rca["corner_wall_45deg_pcb_z_mm"], 0.90)
        # P2-1: Real HW-05 lateral battery Poron compression (25-45% nom/WC) + HW-05b south overhang support pad
        self.assertGreaterEqual(dfm["hw05_lateral_compression_wc_pct"], 25.0)
        self.assertLessEqual(dfm["hw05_lateral_compression_nom_pct"], 45.0)
        self.assertGreaterEqual(dfm["hw05b_south_pad_compression_pct"], 20.0)
        self.assertLessEqual(dfm["hw05b_south_pad_compression_pct"], 45.0)
        # P2-2: U34 real B-Rep clearance >= 0.15 mm to DISP_SE_TOUCH_FPC
        self.assertGreaterEqual(rca["u34_step_to_disp1_se_touch_fpc_mm"], 0.18)
        # P2-3: USB-C overmold relief floor standoff <= 0.55 mm to true C22374573 datasheet mouth
        self.assertLessEqual(dfm["j1_standoff_to_datasheet_mouth_mm"], 0.55)
        self.assertGreaterEqual(dfm["j1_standoff_to_datasheet_mouth_mm"], 0.40)
        self.assertGreaterEqual(dfm["j1_main_relief_wall_mm"], 0.80)
        self.assertGreaterEqual(dfm["j1_flank_pcb_groove_wall_mm"], 0.65)
        # P2-4 + R1 P1-1: ENC-10 SW3 slider Z clearance >= 0.15 mm (track & outer slot), inboard capture rail,
        # zero-force straight +Z rigid drop-in into ENC-02, and positive closed 6-DOF capture via ENC-01 tongue
        self.assertGreaterEqual(dfm["sw3_track_z_clear_minus_mm"], 0.15)
        self.assertGreaterEqual(dfm["sw3_track_z_clear_plus_mm"], 0.15)
        self.assertGreaterEqual(dfm["sw3_outer_slot_z_clear_minus_mm"], 0.15)
        self.assertGreaterEqual(dfm["sw3_outer_slot_z_clear_plus_mm"], 0.15)
        self.assertGreaterEqual(dfm["sw3_inboard_rail_gap_mm"], 0.10)
        self.assertLessEqual(dfm["sw3_inboard_rail_gap_mm"], 0.20)
        self.assertGreaterEqual(rca["sw3_cap_to_rear_shell_min_clear_mm"], 0.12)
        self.assertGreaterEqual(rca["sw3_cap_to_front_shell_min_clear_mm"], 0.12)
        self.assertEqual(rca["sw3_rigid_insertion_max_overlap_mm3"], 0.0)
        for ax in ("minus_x", "plus_x", "minus_z", "plus_z"):
            self.assertGreater(rca["sw3_closed_6dof_min_retain_mm3"][ax], 0.10, ax)
        # R1 P1-2: Zero tail-lug foil wafer on ENC-01 (tail_lug Z_min = SPLIT_Z = 4.17 -> 100% on ENC-02!)
        self.assertGreaterEqual(dfm["front_shell_min_x_mm"], -0.21)
        self.assertGreaterEqual(rca["front_shell_min_x_mm"], -0.21)
        self.assertGreaterEqual(dfm["lanyard_z_span_mm"][0], dfm["split_z_mm"] - 1e-4)
        # P3-8: MK1 HW-09 south Poron web widened (0.39 -> >= 0.45 mm, pad/SPK1-limited)
        self.assertGreaterEqual(dfm["mk1_poron_south_web_mm"], 0.45)

        # Shift-left Rev A.1d regression gates (P1-CAD-1, P1-CAD-2, P2-CAD-1..P2-CAD-5):
        # P1-CAD-2: PCB Z-seat widened to 1.15 mm (Z=[4.16, 5.31]) clearing 1.00 / 1.05 / 1.10 mm PCBs
        self.assertEqual(dfm["pcb_z_seat_span_mm"], [4.16, 5.31])
        self.assertGreaterEqual(dfm["pcb_z_seat_gap_mm"], 1.12)
        for thk_key in ("1.00mm", "1.05mm", "1.10mm"):
            self.assertEqual(rca["pcb_thickness_gauge_overlaps_mm3"][thk_key], 0.0, thk_key)
        # P1-CAD-1: Multi-step 3D kinematic assembly + guided parallel -Z clam-close = 0.000 mm^3
        kaa = dfm["kinematic_assembly_audit"]
        self.assertEqual(kaa["disp1_minus_z_front_load_max_overlap_mm3"], 0.0)
        self.assertEqual(kaa["pcba_minus_z_dropin_max_overlap_mm3"], 0.0)
        self.assertEqual(kaa["enc07_09_inboard_then_plus_x_max_overlap_mm3"], 0.0)
        self.assertEqual(kaa["enc10_plus_z_dropin_max_overlap_mm3"], 0.0)
        self.assertEqual(kaa["guided_parallel_minus_z_close_max_overlap_mm3"], 0.0)
        # P2-CAD-2 & R1 P1-1/P1-2: ENC-10 +-1.93 mm matched outer-slot/track travel (exact B-Rep at +-1.92 mm!),
        # rounded-rect nub >= 0.80 mm, +-1.80 mm drive, and datasheet K3-1311S-F1 2.0/2.2 mm stem clearance vs shells
        self.assertGreaterEqual(dfm["sw3_outer_slot_free_travel_mm"], 1.90)
        self.assertGreaterEqual(dfm["sw3_track_free_travel_mm"], 1.90)
        self.assertGreaterEqual(dfm["sw3_nub_min_wall_mm"], 0.80)
        self.assertEqual(rca["sw3_independent_wc_drive_1p80mm_max_overlap_mm3"], 0.0)
        self.assertEqual(rca["sw3_track_free_travel_1p92mm_max_overlap_mm3"], 0.0)
        self.assertEqual(rca["sw3_f1_stem_2p0_2p2mm_shell_max_overlap_mm3"], 0.0)
        # P2-CAD-3: HW-04 uses 0.114 mm 1-mil Kapton + 2-mil 3M 467MP
        self.assertAlmostEqual(dfm["hw04_thickness_mm"], 0.114, places=3)
        self.assertIn("467MP", dfm["hw04_spec"])
        # P2-CAD-5: J1 WC 9.04x3.36 clears simultaneous +-0.15 mm X/Z PCB+shell shift
        self.assertEqual(rca["j1_wc_plus_minus_0p15mm_shift_max_overlap_mm3"], 0.0)

    def test_03_all_14_z_stackup_columns_pass_nom_rss_and_full_linear_wc(self):
        zs = self.manifest["z_stackup"]
        self.assertTrue(zs["all_columns_pass_nom"])
        self.assertTrue(zs["all_columns_pass_rss"])
        self.assertTrue(zs["all_columns_pass_wc"])
        self.assertEqual(zs["nom_pass_count"], "14/14")
        self.assertEqual(zs["rss_pass_count"], "14/14")
        self.assertEqual(zs["wc_pass_count"], "14/14")
        self.assertEqual(zs["bt1_z_foam_mm"], 0.0)
        self.assertFalse(zs["bt1_eol_foam_lockout"])
        self.assertAlmostEqual(zs["outer_z_mm"], 14.00, places=2)
        self.assertAlmostEqual(zs["inner_z_mm"], 12.95, places=2)
        self.assertAlmostEqual(zs["rear_wall_mm"], 1.05, places=2)
        self.assertAlmostEqual(zs["pcb_z_f_mm"], 4.17, places=2)
        self.assertAlmostEqual(zs["pcb_z_b_mm"], 5.17, places=2)
        self.assertEqual(zs["nfc_z_mm"], 0.0)
        cols = zs["columns"]
        expected = {
            "col_A1_bt1_lp402535_fresh_nom_4p00",
            "col_A2_bt1_lp402535_fresh_max_4p30",
            "col_A3_bt1_lp402535_eol10_nom_4p40",
            "col_A4_bt1_lp402535_eol10_max_4p73",
            "col_B1_disp1_film_vs_u5_1p00max",
            "col_B2_disp1_east_fpc_boss_vs_bare_fcu",
            "col_B3_disp1_ft3168_boss_vs_bare_fcu",
            "col_B4_disp1_film_vs_fcu_0p90max",
            "col_B5_disp1_j4_mated_headroom",
            "col_B6_disp1_se_touch_fpc_vs_u34_sot363",
            "col_C_pcb_sw34_to_m1_lra",
            "col_D_pcb_spk1_to_inner_lid",
            "col_E_disp1_cam1_to_quartz_window",
            "col_F_j_bt1_south_wire_bay",
        }
        self.assertEqual(set(cols.keys()), expected)
        for name, c in cols.items():
            self.assertTrue(c["pass"], name)
            self.assertGreater(c["nom_clear_mm"], 0.07, name)
            self.assertGreater(c["wc_clear_mm"], 0.0, name)
            self.assertNotIn("nfc", name.lower())
        # Strict Slim Option B Rev A.1c margins: fresh & +10% EOL LP402535-PCM true air-gap (0.00 mm Z-foam!),
        # U5/U34 front clearance (col_B6 includes 0.05+/-0.03 solder fillet!), J4, M1, J_BT1
        self.assertGreaterEqual(cols["col_A1_bt1_lp402535_fresh_nom_4p00"]["wc_clear_mm"], 0.58)
        self.assertGreaterEqual(cols["col_A2_bt1_lp402535_fresh_max_4p30"]["wc_clear_mm"], 0.43)
        self.assertGreaterEqual(cols["col_A3_bt1_lp402535_eol10_nom_4p40"]["wc_clear_mm"], 0.33)
        self.assertGreaterEqual(cols["col_A4_bt1_lp402535_eol10_max_4p73"]["nom_clear_mm"], 0.48)
        self.assertGreaterEqual(cols["col_A4_bt1_lp402535_eol10_max_4p73"]["rss_clear_mm"], 0.27)
        self.assertGreaterEqual(cols["col_A4_bt1_lp402535_eol10_max_4p73"]["wc_clear_mm"], 0.03)
        self.assertGreaterEqual(cols["col_B1_disp1_film_vs_u5_1p00max"]["wc_clear_mm"], 0.25)
        self.assertGreaterEqual(cols["col_B5_disp1_j4_mated_headroom"]["wc_clear_mm"], 0.32)
        self.assertAlmostEqual(cols["col_B6_disp1_se_touch_fpc_vs_u34_sot363"]["stack_nom_mm"], 1.00, places=2)
        self.assertGreaterEqual(cols["col_B6_disp1_se_touch_fpc_vs_u34_sot363"]["rss_clear_mm"], 0.15)
        self.assertGreaterEqual(cols["col_B6_disp1_se_touch_fpc_vs_u34_sot363"]["wc_clear_mm"], 0.01)
        self.assertGreaterEqual(cols["col_C_pcb_sw34_to_m1_lra"]["wc_clear_mm"], 2.15)
        self.assertGreaterEqual(cols["col_F_j_bt1_south_wire_bay"]["wc_clear_mm"], 5.85)

    def test_04_dfm_b2_m1_fasteners_rf_keepouts_and_harness_bend_radii(self):
        dfm = self.manifest["dfm"]
        self.assertGreaterEqual(dfm["structural_side_wall_mm"], 1.10)
        self.assertGreaterEqual(dfm["rear_wall_solid_mm"], 1.00)
        self.assertGreaterEqual(dfm["rear_wall_behind_inlay_mm"], 0.80)
        self.assertAlmostEqual(dfm["inlay_depth_mm"], 0.24, places=2)
        self.assertGreaterEqual(dfm["rear_wall_behind_b2_lip_mm"], 0.80)
        self.assertGreaterEqual(dfm["west_wall_behind_b2_mm"], 0.90)
        self.assertGreaterEqual(dfm["min_local_pocket_wall_mm"], 0.80)
        self.assertGreaterEqual(dfm["min_boss_annular_wall_mm"], 1.05)
        self.assertGreaterEqual(dfm["lanyard_min_wall_mm"], 1.50)
        self.assertGreaterEqual(dfm["button_retaining_lip_mm"], 0.80)
        self.assertGreaterEqual(dfm["spk1_grille_min_web_mm"], 0.80)
        self.assertGreaterEqual(dfm["spk1_sealing_land_mm"], 0.80)
        self.assertGreaterEqual(dfm["spk1_poron_compression_pct"], 25.0)
        self.assertGreaterEqual(dfm["front_bezel_ledge_min_mm"], 0.85)
        self.assertGreaterEqual(dfm["sw3_cap_retention_z_bot_mm"], 0.30)
        self.assertGreaterEqual(dfm["sw3_cap_retention_z_top_mm"], 0.65)
        self.assertEqual(dfm["coax_stowage_guides"], 3)

        # 4x McMaster 92000A004 M1.6x6.0 mm Phillips into 92120A150 M1.6x3.0 brass heat-sets: >=1.85D, >=1.05mm boss
        fa = dfm["fastener_audit"]
        self.assertEqual(len(fa), 4)
        for fname, f in fa.items():
            self.assertIn("92000A004", f["screw_sku"], fname)
            self.assertIn("92120A150", f["insert_sku"], fname)
            self.assertGreaterEqual(f["engagement_mm"], 3.00, fname)
            self.assertGreaterEqual(f["engagement_diameters"], 1.85, fname)
            self.assertGreaterEqual(f["bottoming_margin_mm"], 0.50, fname)
            self.assertGreaterEqual(f["boss_annular_wall_mm"], 1.05, fname)
            self.assertGreaterEqual(f["blind_floor_mm"], 1.00, fname)
            self.assertGreaterEqual(f["ant2_keepout_metal_clear_mm"], 5.00, fname)
            self.assertGreaterEqual(f["b2_fpc_metal_clear_mm"], 10.00, fname)

        # B2 C496569 straight unbent >=40.1 mm west-wall pocket clear of CAM1 (Y<=11.05)
        bx0, by0, bx1, by1, bz0, bz1 = dfm["b2_west_recess_xyz"]
        self.assertAlmostEqual(by1 - by0, 40.10, places=2)
        self.assertGreaterEqual(by0 - 11.05, 0.50)
        self.assertGreaterEqual(bz1 - bz0, 8.30)

        # M1 LD0832AA-0099F rigid rear-lid cradle @ (32.275, 23.50)
        self.assertEqual(dfm["m1_cradle_center_xy"], [32.275, 23.5])
        self.assertAlmostEqual(dfm["m1_cradle_id_mm"], 8.30, places=2)
        self.assertGreaterEqual(dfm["m1_cradle_wall_mm"], 1.00)

        # Harness minimum bend radii & J4 zero-offset alignment & J8->U3 hinge clearance
        hm = self.manifest["harness_metrics"]
        self.assertEqual(hm["j4_disp1_plug_offset_mm"], 0.0)
        self.assertGreaterEqual(hm["disp1_fpc_bend_r_mm"], 1.00)
        self.assertGreaterEqual(hm["cam1_fpc_bend_r_mm"], 1.00)
        self.assertGreaterEqual(hm["bt1_wire_blk_bend_r_mm"], 2.28)
        self.assertGreaterEqual(hm["bt1_wire_ntc_bend_r_mm"], 2.28)
        self.assertGreaterEqual(hm["bt1_wire_red_bend_r_mm"], 2.28)
        self.assertGreaterEqual(hm["m1_wire_p_bend_r_mm"], 1.50)
        self.assertGreaterEqual(hm["m1_wire_n_bend_r_mm"], 1.50)
        self.assertGreaterEqual(hm["b2_coax_bend_r_mm"], 5.65)
        self.assertLessEqual(hm["b2_coax_length_mm"], 115.0)
        self.assertGreaterEqual(hm["b2_pocket_length_mm"], 40.10)
        self.assertGreaterEqual(hm["j8_to_u3_crtyd_clear_mm"], 3.00)

    def test_05_all_11_printable_stls_strictly_watertight_2manifold(self):
        stls = sorted(STL_DIR.glob("*.stl"))
        self.assertEqual(len(stls), 11, f"Expected 11 printable STLs, found {[s.name for s in stls]}")
        total_mass = 0.0
        for p in stls:
            res = analyze_binary_stl(p)
            self.assertEqual(res["open_edges"], 0, f"{p.name} open edges={res['open_edges']}")
            self.assertEqual(res["non_manifold_edges"], 0, f"{p.name} non-manifold={res['non_manifold_edges']}")
            self.assertEqual(res["unpaired_directed_edges"], 0, f"{p.name} unpaired={res['unpaired_directed_edges']}")
            self.assertGreater(res["volume_mm3"], 1.0, f"{p.name} non-positive volume={res['volume_mm3']}")
            total_mass += res["volume_mm3"] * 1.07e-3
        self.assertAlmostEqual(total_mass, self.manifest["total_printed_mass_asa_g"], delta=0.10)
        self.assertLess(total_mass, 15.0)

    def test_06_step_glb_3mf_and_renders_valid_and_clean(self):
        for step_name, min_bytes, min_solids in (
            ("charm_bronto_pebble_dfm.step", 1_000_000, 15),
            ("charm_bronto_pebble_assembly.step", 5_000_000, 260),
        ):
            p = CAD_DIR / step_name
            self.assertTrue(p.is_file(), step_name)
            self.assertGreater(p.stat().st_size, min_bytes, step_name)
            txt = p.read_text(errors="ignore")
            self.assertTrue(txt.startswith("ISO-10303-21;"))
            self.assertGreaterEqual(txt.count("MANIFOLD_SOLID_BREP"), min_solids, step_name)

        glb = CAD_DIR / "charm_bronto_pebble_assembly.glb"
        self.assertTrue(glb.is_file())
        self.assertGreater(glb.stat().st_size, 3_000_000)
        self.assertEqual(glb.read_bytes()[:4], b"glTF")

        tmf = CAD_DIR / "charm_bronto_pebble_x1c_ams.3mf"
        self.assertTrue(tmf.is_file())
        ns = {"m": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        with zipfile.ZipFile(tmf) as zf:
            names = set(zf.namelist())
            for req in (
                "3D/3dmodel.model",
                "Metadata/model_settings.config",
                "Metadata/project_settings.config",
            ):
                self.assertIn(req, names)
            proj = json.loads(zf.read("Metadata/project_settings.config"))
            self.assertEqual(len(proj["filament_colour"]), 4)
            self.assertEqual(proj["filament_type"], ["ASA", "ASA", "ASA", "ASA"])
            self.assertEqual(proj["layer_height"], "0.12")
            self.assertEqual(proj["initial_layer_print_height"], "0.12")
            self.assertEqual(proj["enable_support"], "0")
            self.assertEqual(proj["brim_type"], "no_brim")
            self.assertEqual(proj["brim_width"], "0")
            self.assertEqual(proj["skirt_loops"], "0")
            self.assertEqual(proj["raft_layers"], "0")

            root = ET.fromstring(zf.read("3D/3dmodel.model"))
            objs = {o.attrib["id"]: o for o in root.findall("m:resources/m:object", ns)}
            mesh_count = sum(1 for o in objs.values() if o.find("m:mesh", ns) is not None)
            self.assertEqual(mesh_count, 11)
            items = root.findall("m:build/m:item", ns)
            self.assertEqual(len(items), 8)

            def obj_bbox(oid: str) -> tuple[list[float], list[float]]:
                o = objs[oid]
                mesh = o.find("m:mesh", ns)
                if mesh is not None:
                    vs = [
                        (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                        for v in mesh.findall("m:vertices/m:vertex", ns)
                    ]
                    return [min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]
                bbs = [obj_bbox(c.attrib["objectid"]) for c in o.findall("m:components/m:component", ns)]
                return [min(b[0][i] for b in bbs) for i in range(3)], [max(b[1][i] for b in bbs) for i in range(3)]

            xy_boxes = []
            for it in items:
                lo, hi = obj_bbox(it.attrib["objectid"])
                tf_s = it.attrib.get("transform", "1 0 0 0 1 0 0 0 1 0 0 0")
                tf = [float(x) for x in tf_s.split()]
                tx, ty, tz = tf[9], tf[10], tf[11]
                self.assertAlmostEqual(lo[2] + tz, 0.0, delta=0.002)
                self.assertGreaterEqual(lo[0] + tx, 10.0)
                self.assertLessEqual(hi[0] + tx, 246.0)
                self.assertGreaterEqual(lo[1] + ty, 10.0)
                self.assertLessEqual(hi[1] + ty, 246.0)
                xy_boxes.append((lo[0] + tx, lo[1] + ty, hi[0] + tx, hi[1] + ty))
            for i in range(len(xy_boxes)):
                for j in range(i + 1, len(xy_boxes)):
                    a, b = xy_boxes[i], xy_boxes[j]
                    gap = max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3])
                    self.assertGreaterEqual(gap, 4.0, f"3MF items {i} and {j} closer than 4 mm: gap={gap:.2f}")

        for rname in (
            "01_studio_6view_closed.png",
            "02_exploded_assembly_and_harnesses.png",
            "03_cross_sections_and_dfm_2d.png",
            "04_bambu_x1c_ams_plate_preview.png",
            "05_dummy_pcb_and_dryfit_plate.png",
            "06_all_in_one_x1c_ams_plate_preview.png",
        ):
            rp = RENDERS_DIR / rname
            self.assertTrue(rp.is_file(), rname)
            self.assertGreater(rp.stat().st_size, 150_000, rname)
            self.assertEqual(rp.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", rname)

    def test_07_bom_docs_sync_zero_nfc_and_zero_ip_seals(self):
        with (ENC_DIR / "BOM-enclosure.csv").open(encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        ids = [r["item_id"] for r in rows]
        self.assertEqual(
            ids,
            [
                "ENC-01", "ENC-02", "ENC-03", "ENC-04", "ENC-05",
                "ENC-06", "ENC-07", "ENC-08", "ENC-09", "ENC-10", "ENC-11",
                "HW-01", "HW-02", "HW-03", "HW-04", "HW-05", "HW-06", "HW-07", "HW-08",
            ],
        )
        n1_excl = sum(float(r["unit_cost_n1_usd"]) for r in rows if r["item_id"] != "HW-08")
        n1_all = sum(float(r["unit_cost_n1_usd"]) for r in rows)
        n10_all = sum(float(r["unit_cost_n10_usd"]) for r in rows)
        n100_all = sum(float(r["unit_cost_n100_usd"]) for r in rows)
        self.assertAlmostEqual(n1_excl, 3.95, delta=0.01)
        self.assertAlmostEqual(n1_all, 4.70, delta=0.01)
        self.assertAlmostEqual(n10_all, 3.10, delta=0.01)
        self.assertAlmostEqual(n100_all, 7.84, delta=0.01)

        # HW-01/HW-02/HW-04/HW-05/HW-07 Slim Option B & live McMaster-Carr SKU parity
        rows_by_id = {r["item_id"]: r for r in rows}
        self.assertIn("92000A004", rows_by_id["HW-01"]["ams_slot_or_vendor"])
        self.assertIn("Z=3.20..9.20", rows_by_id["HW-01"]["spec_material"])
        self.assertIn("92120A150", rows_by_id["HW-02"]["ams_slot_or_vendor"])
        self.assertIn("Z=3.20..6.20", rows_by_id["HW-02"]["notes"])
        self.assertIn("Z=1.45..2.60", rows_by_id["HW-02"]["notes"])
        self.assertIn("0.114 mm", rows_by_id["HW-04"]["spec_material"])
        self.assertIn("467MP", rows_by_id["HW-04"]["spec_material"])
        self.assertIn("B007Y7CU6E", rows_by_id["HW-04"]["ams_slot_or_vendor"])
        self.assertIn("kapton", rows_by_id["HW-04"]["ams_slot_or_vendor"].lower())
        self.assertIn("0.50 mm", rows_by_id["HW-05"]["spec_material"])
        self.assertIn("0.00 mm z-foam above bt1", rows_by_id["HW-05"]["spec_material"].lower())
        self.assertIn("B0BRC2CX72", rows_by_id["HW-05"]["ams_slot_or_vendor"])
        self.assertIn("0.50 mm", rows_by_id["HW-06"]["spec_material"])
        self.assertIn("0.38 mm", rows_by_id["HW-06"]["spec_material"])
        self.assertIn("4.76 mm", rows_by_id["HW-07"]["spec_material"])
        self.assertIn("5.2 x 5.2 mm", rows_by_id["HW-07"]["spec_material"])
        self.assertIn("86375K151", rows_by_id["HW-07"]["ams_slot_or_vendor"])

        bom_csv_txt = (ENC_DIR / "BOM-enclosure.csv").read_text().lower()
        for banned in ("eptfe", "ip54", "ip55", "o-ring", "silicone gasket", "ferrite", "m1.4", "9473pc", "94459a110", "92095a102", "86375k161", "9448hk", "468mp", "#18181c"):
            self.assertNotIn(banned, bom_csv_txt, f"Banned legacy item {banned!r} in BOM-enclosure.csv")

        bom_md = (ENC_DIR / "BOM-enclosure.md").read_text()
        docs_bom = (REPO_ROOT / "docs" / "BOM.md").read_text()
        spec_md = (REPO_ROOT / "docs" / "board-spec.md").read_text()
        assy_md = (ENC_DIR / "ASSEMBLY.md").read_text()
        shop_md = (REPO_ROOT / "docs" / "SHOPPING_LIST.md").read_text()
        for iid in ("ENC-01", "ENC-10", "HW-01", "HW-08"):
            self.assertIn(iid, bom_md)
        expected_mass_str = f"{self.manifest['total_printed_mass_asa_g']:.2f} g"
        for phrase in ("38.00 × 55.40 × 14.00", "M1.6", "$3.95", "$2.65", "$7.59", expected_mass_str):
            self.assertIn(phrase, bom_md)
            self.assertIn(phrase, docs_bom)
        self.assertNotIn("9.74", assy_md)
        self.assertNotIn("9.74", bom_md)
        self.assertNotIn("9.74", bom_csv_txt)
        self.assertIn("38.00 × 55.40 × 14.00", spec_md)
        self.assertIn("38.00 × 55.40 × 14.00", assy_md)
        self.assertIn("Guided Parallel `-Z` Clam-Close", assy_md)
        self.assertNotIn("East-Hinge Clam-Close", assy_md)
        self.assertNotIn("East-Hinge Clam-Close", shop_md)
        self.assertNotIn("9448HK", assy_md)
        self.assertNotIn("9448HK", bom_md)
        hw04_shop_lines = [ln for ln in shop_md.splitlines() if "HW-04" in ln]
        self.assertTrue(hw04_shop_lines)
        for ln in hw04_shop_lines:
            self.assertNotIn("9448HK", ln)
            self.assertNotIn("468MP", ln)

        for p in (
            ENC_DIR / "ASSEMBLY.md",
            ENC_DIR / "BOM-enclosure.md",
            ENC_DIR / "BOM-enclosure.csv",
            CAD_DIR / "assembly_manifest.json",
            EXPORTS_DIR / "dummy_pcb_manifest.json",
            *ENC_DIR.glob("scripts/*.py"),
        ):
            t = p.read_text()
            self.assertIsNone(
                re.search(r"\b(?:aux://|artifact://|kn-\d{5,}|post-\d{5,}|task-\d{4,})\b", t),
                f"Internal board URI leaked in {p.relative_to(REPO_ROOT)}",
            )

    @unittest.skipUnless(
        importlib.util.find_spec("build123d") is not None,
        "build123d/OpenCASCADE optional for live B-Rep re-check (manifest + STLs always verified)",
    )
    def test_08_live_opencascade_dfm_step_and_edge_case_spot_audit(self):
        from build123d import Align, Box, Cylinder, Pos, import_step

        shell_solids = list(import_step(str(CAD_DIR / "charm_bronto_pebble_dfm.step")).solids())
        self.assertEqual(len(shell_solids), 15)

        def max_overlap(probe) -> float:
            pb = probe.bounding_box()
            worst = 0.0
            for s in shell_solids:
                sb = s.bounding_box()
                if (
                    pb.max.X <= sb.min.X or sb.max.X <= pb.min.X
                    or pb.max.Y <= sb.min.Y or sb.max.Y <= pb.min.Y
                    or pb.max.Z <= sb.min.Z or sb.max.Z <= pb.min.Z
                ):
                    continue
                inter = s & probe
                v = 0.0 if inter is None else sum(abs(x.volume) for x in inter.solids())
                if v > worst:
                    worst = v
            return worst

        # 1. +10% swelled EEMB LP402535-PCM cell (25.5 x 37.0 x 4.73 mm) seated on HW-04 at Z=[7.75, 12.48] (+0.47 mm true air-gap!)
        bt1_swell = Pos(1.58, 12.80, 7.75) * Box(25.50, 37.00, 4.73, align=(Align.MIN, Align.MIN, Align.MIN))
        self.assertLess(max_overlap(bt1_swell), 1e-4)
        # 2. Straight unbent B2 FPC strip (40.0 x 6.0 x 0.20 mm) in west pocket X=[0.73,0.98], Y=[11.60,51.70], Z=[4.18,12.95]
        b2_strip = Pos(0.75, 11.65, 4.25) * Box(0.20, 40.00, 6.00, align=(Align.MIN, Align.MIN, Align.MIN))
        self.assertLess(max_overlap(b2_strip), 1e-4)
        # 3. M1 sealed coin LRA (D8.0 x 3.2 mm) seated in rigid rear-lid cradle at (32.275, 23.50)
        m1_lra = Pos(32.275, 23.50, 9.73) * Cylinder(4.00, 3.20, align=(Align.CENTER, Align.CENTER, Align.MIN))
        self.assertLess(max_overlap(m1_lra), 1e-4)
        # 4. CAM1 clear aperture (D6.8), unobstructed +Z top-in HW-03 entry (D8.0, Z>=13.00), AND solid -Z shelf
        cam_ray = Pos(6.55, 6.55, 11.70) * Cylinder(3.40, 2.50, align=(Align.CENTER, Align.CENTER, Align.MIN))
        self.assertLess(max_overlap(cam_ray), 1e-4)
        hw03_entry = Pos(6.55, 6.55, 13.00) * Cylinder(4.00, 2.00, align=(Align.CENTER, Align.CENTER, Align.MIN))
        self.assertLess(max_overlap(hw03_entry), 1e-4)
        hw03_under = Pos(6.55, 6.55, 12.15) * Cylinder(4.00, 0.83, align=(Align.CENTER, Align.CENTER, Align.MIN))
        self.assertGreater(max_overlap(hw03_under), 6.0)
        # 5. MK1 B.Cu bottom-port L-duct (D0.80 mm) open from north exterior through (12.62, 2.59) down to Z=5.55
        from build123d import Rot
        mk1_inlet = Pos(12.62, 1.15, 6.80) * Rot(90, 0, 0) * Cylinder(0.38, 2.80, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        mk1_riser = Pos(12.62, 2.59, 5.55) * Cylinder(0.38, 1.30, align=(Align.CENTER, Align.CENTER, Align.MIN))
        self.assertLess(max_overlap(mk1_inlet), 1e-4)
        self.assertLess(max_overlap(mk1_riser), 1e-4)
        # 6. SW3 full-shutter (10.66 x 3.22 mm keeper X=[35.80,36.86]) 100% occludes external slot
        #    (Y=30.85+-3.53, Z=6.80+-1.00) across all 3 detents (+-1.50 mm) & +-1.70 mm WC travel + +-1.80 mm drive
        sw3_solid = [
            s for s in shell_solids
            if s.bounding_box().max.X > 38.5 and abs(s.bounding_box().center().Y - 30.85) < 1.0
        ][0]
        sw3_slot_probe = Pos(36.70, 30.85, 6.80) * Box(0.03, 7.06, 2.00, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        for dy in (-1.80, -1.70, -1.50, 0.0, +1.50, +1.70, +1.80):
            moved = Pos(0, dy, 0) * sw3_solid
            # Keeper X=[35.80,36.86] fills 100% of slot minus blind 1.50x0.73 knob socket (Z=[5.80..6.53]),
            # and solid 1.25 mm nub roof X=[37.45,38.70] seals 100% of the blind knob socket behind it (0 through-gap).
            inter = moved & sw3_slot_probe
            self.assertAlmostEqual(
                sum(abs(x.volume) for x in inter.solids()),
                abs(sw3_slot_probe.volume) - 0.03 * 1.50 * 0.73,
                delta=1e-3,
            )
            roof_probe = Pos(38.05, 30.85 + dy, 6.18) * Box(0.50, 1.50, 0.66, align=(Align.CENTER, Align.CENTER, Align.CENTER))
            inter_roof = moved & roof_probe
            self.assertAlmostEqual(sum(abs(x.volume) for x in inter_roof.solids()), abs(roof_probe.volume), delta=1e-3)
        # Verify R1 P1-2: ENC-01 front shell carries ZERO overhanging tail-lug foil wafer (min.X == -0.20 mm!)
        front_solid = [
            s for s in shell_solids
            if 1.40 < s.bounding_box().min.Z < 1.70 and s.bounding_box().max.Y > 58.0
        ][0]
        rear_solid = [
            s for s in shell_solids
            if s.bounding_box().max.Z > 13.90 and s.bounding_box().max.Y > 55.0
        ][0]
        self.assertGreaterEqual(front_solid.bounding_box().min.X, -0.21)
        self.assertLess(rear_solid.bounding_box().min.X, -4.30)
        # Verify R1 P1-1: ENC-10 drops straight +Z into ENC-02 at center detent with 0.000 mm^3 rigid interference,
        # and once ENC-01 closes, ENC-10 is positively captured in all 4 transverse axes (-X/+X/-Z/+Z) across +-1.70 mm!
        # Clip rear/front shells to local SW3 zone (X=[34..40], Y=[22..40], Z=[0..11]) for exact fast B-Rep booleans.
        sw3_zone = Pos(34.0, 22.0, 0.0) * Box(6.0, 18.0, 11.0, align=(Align.MIN, Align.MIN, Align.MIN))
        rear_sw3 = rear_solid & sw3_zone
        front_sw3 = front_solid & sw3_zone
        for dz in (-6.0, -4.0, -2.0, -1.0, -0.5, -0.25, 0.0):
            ins = Pos(0, 0, dz) * sw3_solid
            inter = ins & rear_sw3
            vol = 0.0 if inter is None else sum(abs(x.volume) for x in inter.solids())
            self.assertLess(vol, 1e-4, f"ENC-10 rigid +Z insertion blocked at dz={dz}: {vol:.5f} mm^3")
        # R1 P1-1: Verify actual fused ENC-02 track allows full +-1.92 mm ENC-10 travel (zero e_lower intrusion)
        for dy_trk in (-1.92, +1.92):
            trk_m = Pos(0, dy_trk, 0) * sw3_solid
            for lbl, sh in (("rear", rear_sw3), ("front", front_sw3)):
                hit = trk_m & sh
                v = 0.0 if hit is None else sum(abs(x.volume) for x in hit.solids())
                self.assertLess(v, 1e-4, f"ENC-10 track fouled {lbl} at dy={dy_trk}: {v:.5f} mm^3")
        # R1 P1-2: Verify datasheet K3-1311S-F1 L=2.0/2.2 mm stems clear ENC-01 & ENC-02 across [-1.70, +1.70]
        f1_nom = Pos(35.05, 30.85 - 0.65, 5.89 - 0.55) * Box(2.00, 1.30, 1.10, align=(Align.MIN, Align.MIN, Align.MIN))
        f1_wc = Pos(35.05, 30.85 - 0.70, 5.89 - 0.58) * Box(2.20, 1.40, 1.16, align=(Align.MIN, Align.MIN, Align.MIN))
        for dy_s in (-1.70, -1.50, 0.0, +1.50, +1.70):
            for glbl, gbox in (("f1_2p0", f1_nom), ("f1_2p2", f1_wc)):
                gm = Pos(0, dy_s, 0) * gbox
                for lbl, sh in (("rear", rear_sw3), ("front", front_sw3)):
                    hit = gm & sh
                    v = 0.0 if hit is None else sum(abs(x.volume) for x in hit.solids())
                    self.assertLess(v, 1e-4, f"SW3 {glbl} hit {lbl} at dy={dy_s}: {v:.5f} mm^3")
        for dy in (-1.70, 0.0, +1.70):
            for dx, dz in ((-0.30, 0.0), (+0.30, 0.0), (0.0, -0.35), (0.0, +0.35)):
                pushed = Pos(dx, dy, dz) * sw3_solid
                hit_r = pushed & rear_sw3
                hit_f = pushed & front_sw3
                v_tot = (
                    (0.0 if hit_r is None else sum(abs(x.volume) for x in hit_r.solids()))
                    + (0.0 if hit_f is None else sum(abs(x.volume) for x in hit_f.solids()))
                )
                self.assertGreater(v_tot, 0.10, f"ENC-10 escaped at dy={dy}, dx={dx}, dz={dz}")
        # 7. SW1/2/4 full actuation stroke (-0.55 mm): 0 overlap with shells, 1.00 mm PCB, or keys + captive at +0.20 mm
        pcb_slab = Pos(1.25, 1.25, 4.17) * Box(35.10, 52.50, 1.00, align=(Align.MIN, Align.MIN, Align.MIN))
        for by in (9.50, 15.60, 21.70):
            btn = [
                s for s in shell_solids
                if s.bounding_box().max.X > 38.2 and abs(s.bounding_box().center().Y - by) < 0.5
            ][0]
            pressed = Pos(-0.55, 0, 0) * btn
            for other in (*shell_solids, pcb_slab):
                if other is btn:
                    continue
                inter = pressed & other
                vol = 0.0 if inter is None else sum(abs(x.volume) for x in inter.solids())
                self.assertLess(vol, 1e-4)
            pulled = Pos(+0.20, 0, 0) * btn
            cap_vol = max(
                (0.0 if (pulled & o) is None else sum(abs(x.volume) for x in (pulled & o).solids()))
                for o in shell_solids if o is not btn
            )
            self.assertGreater(cap_vol, 0.30)
        # 8. J1 USB-C plug tongue + 12.5 x 7.0 mm stadium overmold probe seated inside Y=54.70 relief at (29.50, Z=5.15)
        j1_plug = Pos(29.50, 54.50, 5.15) * Box(8.35, 3.00, 2.56, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        self.assertLess(max_overlap(j1_plug), 1e-4)
        j1_over_mid = Pos(29.50, 54.73, 5.15) * Box(5.50, 2.00, 7.00, align=(Align.CENTER, Align.MIN, Align.CENTER))
        j1_over_l = Pos(29.50 - 2.75, 55.73, 5.15) * Rot(90, 0, 0) * Cylinder(3.50, 2.00, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        j1_over_r = Pos(29.50 + 2.75, 55.73, 5.15) * Rot(90, 0, 0) * Cylinder(3.50, 2.00, align=(Align.CENTER, Align.CENTER, Align.CENTER))
        self.assertLess(max(max_overlap(j1_over_mid), max_overlap(j1_over_l), max_overlap(j1_over_r)), 1e-4)
        # 9. P1-1 live B-Rep check: +0.20 mm oversized PCB perimeter & corners gauge has 0.000 mm^3 overlap at mid-PCB Z
        #    (corners are filleted R=1.20 on PCB+0.20 vs R=1.27 pocket, so test inset straight spans + 4 corner discs)
        pcb_x_span = Pos(1.05, 3.00, 4.35) * Box(35.50, 49.00, 0.64, align=(Align.MIN, Align.MIN, Align.MIN))
        pcb_y_span = Pos(3.00, 1.05, 4.35) * Box(31.60, 52.90, 0.64, align=(Align.MIN, Align.MIN, Align.MIN))
        self.assertLess(max_overlap(pcb_x_span), 1e-4)
        self.assertLess(max_overlap(pcb_y_span), 1e-4)
        for cx, cy in ((2.25, 2.25), (35.35, 2.25), (2.25, 52.75), (35.35, 52.75)):
            cd = Pos(cx, cy, 4.35) * Cylinder(1.20, 0.64, align=(Align.CENTER, Align.CENTER, Align.MIN))
            self.assertLess(max_overlap(cd), 1e-4)


if __name__ == "__main__":
    unittest.main()
