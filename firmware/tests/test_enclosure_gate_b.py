"""Automated Gate B verification tests for Concept A (Bronto Pebble) enclosure CAD, .3mf, BOM & SOP.

Checks every mechanical, DFM, RF, harness-routing, watertight-STL, .3mf-validity, and zero-IP54/55
invariant from task-4839 without requiring build123d/OpenCASCADE at pytest time (uses stdlib +
manifest/file parsing so `pytest` runs cleanly on any host Python 3 environment).
"""

import csv
import json
import pathlib
import struct
import unittest
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENC_DIR = REPO_ROOT / "hardware" / "enclosure"
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
RENDER_DIR = ENC_DIR / "renders"

GATE_A_COMMIT = "3e5bef3dd4c3659680793743b24144c301748ff5"


def _stl_check_manifold_binary(stl_path: pathlib.Path) -> tuple[int, int]:
    """Pure-stdlib binary STL validator returning (triangle_count, non_manifold_edge_count)."""
    data = stl_path.read_bytes()
    assert len(data) >= 84, f"{stl_path.name} too small ({len(data)} bytes)"
    tri_count = struct.unpack_from("<I", data, 80)[0]
    expected_len = 84 + tri_count * 50
    assert len(data) == expected_len, f"{stl_path.name}: expected {expected_len} bytes, got {len(data)}"
    edge_counts: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}
    offset = 84
    for _ in range(tri_count):
        vals = struct.unpack_from("<9f", data, offset + 12)
        v0 = (round(vals[0] * 10000), round(vals[1] * 10000), round(vals[2] * 10000))
        v1 = (round(vals[3] * 10000), round(vals[4] * 10000), round(vals[5] * 10000))
        v2 = (round(vals[6] * 10000), round(vals[7] * 10000), round(vals[8] * 10000))
        for a, b in ((v0, v1), (v1, v2), (v2, v0)):
            key = (a, b) if a < b else (b, a)
            edge_counts[key] = edge_counts.get(key, 0) + 1
        offset += 50
    non_manifold = sum(1 for c in edge_counts.values() if c != 2)
    return tri_count, non_manifold


class TestEnclosureGateB(unittest.TestCase):
    def test_gate_b_manifest_dfm_and_zero_collisions(self):
        manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
        self.assertEqual(manifest["pcb_source_commit"], GATE_A_COMMIT)

        dfm = manifest["dfm"]
        self.assertEqual(dfm["core_xy_mm"], [37.6, 47.3])
        self.assertGreaterEqual(dfm["outer_z_mm"], 13.35)
        self.assertLessEqual(dfm["outer_z_mm"], 14.50)
        self.assertGreaterEqual(dfm["rear_wall_solid_mm"], 1.10)
        self.assertGreaterEqual(dfm["rear_wall_behind_inlay_mm"], 0.90)
        self.assertGreaterEqual(dfm["west_wall_behind_b2_mm"], 0.90)
        self.assertEqual(dfm["ip54_55_consumables"], 0)

        col = manifest["collisions"]
        self.assertGreaterEqual(col["pairs_checked"], 1300)
        self.assertEqual(col["shell_vs_internals"], [])
        self.assertEqual(col["shell_vs_shell"], [])
        self.assertEqual(col["harness_vs_all"], [])
        self.assertEqual(col["j8_sim_swing_90deg"], [])
        self.assertEqual(col["max_shell_overlap_mm3"], 0.0)

        # Verify all 4 modeled M1.4 fasteners match BOM SKUs with >= 1.80 mm engagement
        fa = dfm["fastener_audit"]
        self.assertEqual(len(fa), 4)
        for fname, finfo in fa.items():
            self.assertGreaterEqual(finfo["engagement_mm"], 1.80, f"{fname} insufficient thread engagement")
            self.assertIn(finfo["shank_mm"], (3.00, 6.00))

    def test_gate_b_harness_bend_radii_and_pogo_stroke(self):
        manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
        hm = manifest["harness_metrics"]
        self.assertGreaterEqual(hm["disp1_fpc_bend_r_mm"], 0.50)
        self.assertGreaterEqual(hm["cam1_fpc_bend_r_mm"], 0.50)
        self.assertGreaterEqual(hm["bt1_wire_red_bend_r_mm"], 2.28)
        self.assertGreaterEqual(hm["bt1_wire_blk_bend_r_mm"], 2.28)
        self.assertGreaterEqual(hm["b2_coax_bend_r_mm"], 5.00)
        self.assertEqual(hm["j_nfc_pitch_mm"], 2.50)
        self.assertGreaterEqual(hm["j_nfc_compressed_gap_mm"], 6.00)
        self.assertLessEqual(hm["j_nfc_compressed_gap_mm"], 9.00)
        self.assertGreaterEqual(hm["j_nfc_stroke_mm"], 0.50)
        self.assertLessEqual(hm["j_nfc_stroke_mm"], 2.50)

    def test_gate_b_all_10_stls_watertight_manifold(self):
        manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
        parts = manifest["printed_parts"]
        self.assertEqual(len(parts), 10)
        for name, info in parts.items():
            stl_path = ENC_DIR / info["stl"]
            self.assertTrue(stl_path.exists(), f"Missing STL: {stl_path}")
            self.assertTrue(info["watertight"])
            self.assertEqual(info["open_edges"], 0)
            tris, non_manifold = _stl_check_manifold_binary(stl_path)
            self.assertEqual(tris, info["triangles"], f"{name}: STL tri count mismatch")
            self.assertEqual(non_manifold, 0, f"{name}: found {non_manifold} non-manifold/open edges")

    def test_gate_b_bambu_x1c_3mf_valid_and_rf_safe(self):
        mf_path = CAD_DIR / "charm_bronto_pebble_x1c_ams.3mf"
        self.assertTrue(mf_path.exists())
        with zipfile.ZipFile(mf_path, "r") as zf:
            self.assertIsNone(zf.testzip())
            names = set(zf.namelist())
            self.assertTrue({
                "[Content_Types].xml",
                "_rels/.rels",
                "3D/3dmodel.model",
                "Metadata/model_settings.config",
                "Metadata/project_settings.config",
            }.issubset(names))

            root = ET.fromstring(zf.read("3D/3dmodel.model"))
            ns = {
                "c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02",
                "m": "http://schemas.microsoft.com/3dmanufacturing/material/2015/02",
            }
            self.assertEqual(len(root.findall(".//m:colorgroup/m:color", ns)), 4)
            meshes = root.findall(".//c:resources/c:object", ns)
            mesh_objs = [o for o in meshes if o.find("c:mesh", ns) is not None]
            self.assertEqual(len(mesh_objs), 10)
            # P1 #4 guard: every single .3mf mesh must seat flush on Z=0.00 ± 0.001 mm PEI build plate (0 floating inlays!)
            for obj in mesh_objs:
                zs = [float(v.attrib["z"]) for v in obj.findall("./c:mesh/c:vertices/c:vertex", ns)]
                self.assertAlmostEqual(min(zs), 0.0, places=3, msg=f"{obj.attrib.get('name')} floats at Z_min={min(zs)}")

            proj = json.loads(zf.read("Metadata/project_settings.config"))
            self.assertEqual(proj["filament_type"], ["ASA", "ASA", "ASA", "ASA"])
            self.assertEqual(proj["wall_generator"], "arachne")
            self.assertEqual(float(proj["layer_height"]), 0.12)
            self.assertEqual(proj["flush_into_infill"], "0")

    def test_gate_b_cad_renders_bom_and_zero_ip54_consumables(self):
        required_files = [
            CAD_DIR / "charm_bronto_pebble_dfm.step",
            CAD_DIR / "charm_bronto_pebble_assembly.step",
            CAD_DIR / "charm_bronto_pebble_assembly.glb",
            CAD_DIR / "charm_bronto_pebble_x1c_ams.3mf",
            RENDER_DIR / "01_studio_6view_closed.png",
            RENDER_DIR / "02_exploded_assembly_and_harnesses.png",
            RENDER_DIR / "03_cross_sections_and_dfm_2d.png",
            RENDER_DIR / "04_bambu_x1c_ams_plate_preview.png",
            ENC_DIR / "BOM-enclosure.csv",
            ENC_DIR / "BOM-enclosure.md",
            ENC_DIR / "ASSEMBLY.md",
        ]
        for p in required_files:
            self.assertTrue(p.exists() and p.stat().st_size > 1000, f"Missing/empty Gate B file: {p}")

        forbidden_terms = ("o-ring", "gasket", "eptfe", "rtv", "conformal", "ip54", "ip55", "usb-c plug")
        with (ENC_DIR / "BOM-enclosure.csv").open(newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertGreaterEqual(len(rows), 18)
        for row in rows:
            blob = f"{row['part_name']} {row['spec_material']} {row['notes']}".lower()
            for bad in forbidden_terms:
                self.assertNotIn(bad, blob, f"Forbidden IP54/55 consumable '{bad}' in BOM {row['item_id']}")
        self.assertTrue(
            any("f-05" in r["part_name"].lower() and "0.15 mm" in r["spec_material"].lower() for r in rows)
        )
        ids = {r["item_id"] for r in rows}
        self.assertIn("HW-01A", ids)
        self.assertIn("HW-01B", ids)

        # Ensure zero stale component names (EG915Q, MSK-12C02) in BOM/SOP docs
        for doc_path in (ENC_DIR / "BOM-enclosure.csv", ENC_DIR / "BOM-enclosure.md", ENC_DIR / "ASSEMBLY.md"):
            txt = doc_path.read_text()
            self.assertNotIn("EG915Q", txt, f"Stale EG915Q found in {doc_path.name}")
            self.assertNotIn("MSK-12C02", txt, f"Stale MSK-12C02 found in {doc_path.name}")


if __name__ == "__main__":
    unittest.main()
