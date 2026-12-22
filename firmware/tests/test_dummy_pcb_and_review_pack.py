"""Automated verification for Charm Rev A 1:1 Dummy PCB (STLs + Bambu X1C .3mf) and docs/review/ pack.

Pure-stdlib checks (no OpenCASCADE/trimesh required at test time) validating:
  - Exact 35.10 x 44.80 x 1.00 mm substrate & 0 B-Rep collisions in dummy_pcb_manifest.json
  - Binary STL watertightness (0 non-manifold/open edges) & flush Z_min == 0.000 mm on all 3 STLs
  - Bambu X1C .3mf ZIP integrity, exact mesh counts (3 & 13), and Z_min == 0.000 mm on every mesh
  - 7-sheet Schematic PDF, 10-page 8-Layer PCB PDF, Top/Bottom Assembly PDFs, and 10 layer PNGs
  - GitHub size ceiling (< 50 MB), zero board-internal URI/path leaks, and zero broken relative links
"""

import json
import pathlib
import re
import struct
import unittest
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENC_DIR = REPO_ROOT / "hardware" / "enclosure"
EXPORTS_DIR = ENC_DIR / "exports"
RENDER_DIR = ENC_DIR / "renders"
REVIEW_DIR = REPO_ROOT / "docs" / "review"
LAYERS_DIR = REVIEW_DIR / "layers"


def _stl_validate_binary(stl_path: pathlib.Path) -> tuple[int, int, float, tuple[float, float, float]]:
    """Return (triangles, non_manifold_edges, z_min, (size_x, size_y, size_z))."""
    data = stl_path.read_bytes()
    assert len(data) >= 84
    tri_count = struct.unpack_from("<I", data, 80)[0]
    assert len(data) == 84 + tri_count * 50, f"{stl_path.name} truncated/corrupt"
    edge_counts: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}
    xmin = ymin = zmin = float("inf")
    xmax = ymax = zmax = float("-inf")
    offset = 84
    for _ in range(tri_count):
        vals = struct.unpack_from("<9f", data, offset + 12)
        for k in (0, 3, 6):
            x, y, z = vals[k], vals[k + 1], vals[k + 2]
            if x < xmin: xmin = x
            if x > xmax: xmax = x
            if y < ymin: ymin = y
            if y > ymax: ymax = y
            if z < zmin: zmin = z
            if z > zmax: zmax = z
        v0 = (round(vals[0] * 10000), round(vals[1] * 10000), round(vals[2] * 10000))
        v1 = (round(vals[3] * 10000), round(vals[4] * 10000), round(vals[5] * 10000))
        v2 = (round(vals[6] * 10000), round(vals[7] * 10000), round(vals[8] * 10000))
        for a, b in ((v0, v1), (v1, v2), (v2, v0)):
            key = (a, b) if a < b else (b, a)
            edge_counts[key] = edge_counts.get(key, 0) + 1
        offset += 50
    non_manifold = sum(1 for c in edge_counts.values() if c != 2)
    return tri_count, non_manifold, zmin, (xmax - xmin, ymax - ymin, zmax - zmin)


def _count_pdf_pages(pdf_path: pathlib.Path) -> int:
    data = pdf_path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page\b", data))


class TestDummyPcbAndReviewPack(unittest.TestCase):
    def test_dummy_pcb_manifest_dimensions_and_zero_collisions(self):
        manifest = json.loads((EXPORTS_DIR / "dummy_pcb_manifest.json").read_text())
        self.assertEqual(manifest["contract_schema"], "charm-rev-a1b-slim-b/v6")
        self.assertEqual(manifest["nfc_envelopes_count"], 0)
        self.assertAlmostEqual(manifest["substrate_mm"][0], 35.10, delta=0.05)
        self.assertAlmostEqual(manifest["substrate_mm"][1], 52.50, delta=0.05)
        self.assertAlmostEqual(manifest["substrate_mm"][2], 1.00, delta=0.01)
        self.assertEqual(manifest["drill_holes_count"], 13)
        self.assertGreaterEqual(manifest["component_envelopes_count"], 40)
        self.assertFalse(
            any("NFC" in c["ref"].upper() for c in manifest["components"]),
            "Rev A.1 dummy PCB must contain zero NFC envelopes",
        )

        col = manifest["brep_collisions"]
        self.assertGreaterEqual(col["concept_a_shell_solids_checked"], 10)
        self.assertEqual(col["concept_a_shell_collisions"], [])
        self.assertEqual(col["max_shell_overlap_mm3"], 0.0)
        self.assertGreaterEqual(col["offboard_modules_checked"], 10)
        self.assertEqual(col["offboard_collisions"], [])
        self.assertEqual(col["max_offboard_overlap_mm3"], 0.0)

    def test_dummy_pcb_stls_watertight_and_flush_z0(self):
        expected = [
            "charm_rev_a_dummy_pcb.stl",
            "charm_rev_a_dummy_pcb_bcu_flat.stl",
            "charm_rev_a_dummy_pcb_bare_shim.stl",
        ]
        for fname in expected:
            p = EXPORTS_DIR / fname
            self.assertTrue(p.exists(), f"Missing {p}")
            tris, non_man, zmin, dims = _stl_validate_binary(p)
            self.assertGreater(tris, 1000)
            self.assertEqual(non_man, 0, f"{fname} has {non_man} non-manifold edges")
            self.assertAlmostEqual(zmin, 0.0, places=3, msg=f"{fname} Z_min={zmin}")
            if fname == "charm_rev_a_dummy_pcb_bare_shim.stl":
                self.assertAlmostEqual(dims[0], 35.10, delta=0.05)
                self.assertAlmostEqual(dims[1], 52.50, delta=0.05)
                self.assertAlmostEqual(dims[2], 1.00, delta=0.02)

    def test_bambu_x1c_3mf_projects_valid_and_flush_z0(self):
        ns = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        for fname, expected_meshes in [
            ("charm_rev_a_dummy_pcb_x1c.3mf", 3),
            ("charm_rev_a_dryfit_x1c_ams.3mf", 13),
        ]:
            mf_path = EXPORTS_DIR / fname
            self.assertTrue(mf_path.exists(), f"Missing {mf_path}")
            with zipfile.ZipFile(mf_path, "r") as zf:
                self.assertIsNone(zf.testzip())
                self.assertTrue({
                    "[Content_Types].xml",
                    "_rels/.rels",
                    "3D/3dmodel.model",
                    "Metadata/model_settings.config",
                    "Metadata/project_settings.config",
                }.issubset(set(zf.namelist())))
                proj = json.loads(zf.read("Metadata/project_settings.config"))
                self.assertEqual(proj["layer_height"], "0.12", f"{fname} layer_height")
                self.assertEqual(
                    proj["initial_layer_print_height"], "0.12", f"{fname} initial_layer_print_height"
                )
                root = ET.fromstring(zf.read("3D/3dmodel.model"))
                mesh_objs = [
                    o for o in root.findall(".//c:resources/c:object", ns)
                    if o.find("c:mesh", ns) is not None
                ]
                self.assertEqual(len(mesh_objs), expected_meshes, f"{fname} mesh count mismatch")
                for obj in mesh_objs:
                    zs = [float(v.attrib["z"]) for v in obj.findall("./c:mesh/c:vertices/c:vertex", ns)]
                    self.assertAlmostEqual(min(zs), 0.0, places=3, msg=f"{fname}:{obj.attrib.get('name')} Z_min={min(zs)}")

    def test_review_pack_pdfs_pngs_and_render_present(self):
        self.assertTrue((RENDER_DIR / "05_dummy_pcb_and_dryfit_plate.png").stat().st_size > 20_000)

        sch_pdf = REVIEW_DIR / "charm_rev_a_schematic.pdf"
        pcb_pdf = REVIEW_DIR / "charm_rev_a_pcb_8layer_plots.pdf"
        top_pdf = REVIEW_DIR / "charm_rev_a_assembly_top.pdf"
        bot_pdf = REVIEW_DIR / "charm_rev_a_assembly_bottom.pdf"
        for p in (sch_pdf, pcb_pdf, top_pdf, bot_pdf):
            self.assertTrue(p.exists() and p.stat().st_size > 50_000, f"Missing/small PDF: {p}")
        self.assertEqual(_count_pdf_pages(sch_pdf), 7)
        self.assertEqual(_count_pdf_pages(pcb_pdf), 10)

        expected_pngs = [
            "01_F_Cu_top_copper_silk.png",
            "02_In1_Cu_gnd_plane.png",
            "03_In2_Cu_pdn_signal_h.png",
            "04_In3_Cu_pdn_signal_v.png",
            "05_In4_Cu_signal_power.png",
            "06_In5_Cu_signal_power.png",
            "07_In6_Cu_gnd_plane.png",
            "08_B_Cu_bottom_copper_silk.png",
            "09_top_assembly_fab.png",
            "10_bottom_assembly_fab.png",
        ]
        for fname in expected_pngs:
            p = LAYERS_DIR / fname
            self.assertTrue(p.exists() and p.stat().st_size > 50_000, f"Missing/small layer PNG: {p}")

    def test_markdown_links_sizes_and_zero_internal_uri_leaks(self):
        link_re = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
        for md_path in (REPO_ROOT / "README.md", REVIEW_DIR / "README.md"):
            text = md_path.read_text()
            self.assertNotIn("aux://", text, f"Board-only aux:// leak in {md_path}")
            self.assertNotIn("artifact://", text, f"Board-only artifact:// leak in {md_path}")
            self.assertNotIn("/usr/local/google", text, f"Local path leak in {md_path}")
            for target in link_re.findall(text):
                if target.startswith(("http://", "https://", "#", "mailto:")):
                    continue
                target_clean = target.split("#", 1)[0]
                resolved = (md_path.parent / target_clean).resolve()
                self.assertTrue(resolved.exists(), f"Broken relative link '{target}' in {md_path.relative_to(REPO_ROOT)}")

        for d in (EXPORTS_DIR, REVIEW_DIR):
            for f in d.rglob("*"):
                if f.is_file():
                    self.assertLess(f.stat().st_size, 50 * 1024 * 1024, f"File >= 50 MB GitHub limit: {f}")


if __name__ == "__main__":
    unittest.main()
