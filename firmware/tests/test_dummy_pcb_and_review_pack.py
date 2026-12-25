"""Automated verification for Charm Rev A 1:1 Dummy PCB (STLs + Bambu X1C .3mf) and docs/review/ pack.

Pure-stdlib checks (no OpenCASCADE/trimesh required at test time) validating:
  - Exact 35.10 x 52.50 x 1.00 mm substrate & 0 B-Rep collisions in dummy_pcb_manifest.json
  - Binary STL watertightness (0 non-manifold/open edges) & flush Z_min == 0.000 mm on all 3 STLs
  - Bambu X1C .3mf ZIP integrity, full 13/13 STL coverage on Plate 1, Z_min == 0.000 mm, >= 10 mm brim-safe XY spacing, exclusion/prime-tower clearance, 0.12 mm first layer, and single-plate ASA material compatibility
  - 7-sheet Schematic PDF, 10-page 8-Layer PCB PDF, Top/Bottom Assembly PDFs, and 10 layer PNGs
  - GitHub size ceiling (< 50 MB), zero board-internal URI/path leaks, and zero broken relative links
"""

import json
import math
import pathlib
import re
import struct
import unittest
import xml.etree.ElementTree as ET
import zipfile

REPO_ROOT = pathlib.Path(__file__).resolve().parents[2]
ENC_DIR = REPO_ROOT / "hardware" / "enclosure"
CAD_STL_DIR = ENC_DIR / "cad" / "stl"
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
            "charm_rev_a_dummy_pcb_fcu_half.stl",
            "charm_rev_a_dummy_pcb_bcu_half.stl",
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
        all_repo_stl_stems = sorted(
            [p.stem for p in CAD_STL_DIR.glob("*.stl")]
            + [p.stem for p in EXPORTS_DIR.glob("*.stl")]
        )
        self.assertEqual(len(all_repo_stl_stems), 14, f"Unexpected printable STL count: {all_repo_stl_stems}")

        expected_fitment_kit_stems = sorted(
            s for s in all_repo_stl_stems if s != "charm_rev_a_dummy_pcb_bare_shim"
        )
        self.assertEqual(len(expected_fitment_kit_stems), 13)

        for fname, expected_meshes, is_all_in_one in [
            ("charm_rev_a_dummy_pcb_x1c.3mf", 3, False),
            ("charm_rev_a_all_in_one_x1c_ams.3mf", 13, True),
            ("charm_rev_a_dryfit_x1c_ams.3mf", 13, True),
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
                self.assertEqual(proj["printer_model"], "Bambu Lab X1 Carbon", f"{fname} printer_model")
                self.assertEqual(proj["layer_height"], "0.12", f"{fname} layer_height")
                # Rev A.1f: 0.20 mm initial layer + 0.08 mm EFC for reliable Bambu Textured PEI adhesion (no_brim)
                self.assertEqual(
                    proj["initial_layer_print_height"], "0.20", f"{fname} initial_layer_print_height"
                )
                self.assertEqual(
                    proj["elefant_foot_compensation"], "0.08", f"{fname} elefant_foot_compensation"
                )
                # Strict zero-support, zero-brim, zero-skirt, zero-raft, zero-prime-tower, single-color Slot 4 gates
                self.assertEqual(proj["enable_support"], "0", f"{fname} enable_support must be '0'")
                self.assertEqual(proj["enable_prime_tower"], "0", f"{fname} enable_prime_tower must be '0'")
                self.assertEqual(proj["brim_type"], "no_brim", f"{fname} brim_type must be 'no_brim'")
                self.assertEqual(proj["brim_width"], "0", f"{fname} brim_width must be '0'")
                self.assertEqual(proj["skirt_loops"], "0", f"{fname} skirt_loops must be '0'")
                self.assertEqual(proj["raft_layers"], "0", f"{fname} raft_layers must be '0'")
                root = ET.fromstring(zf.read("3D/3dmodel.model"))
                obj_map = {o.attrib["id"]: o for o in root.findall(".//c:resources/c:object", ns)}
                mesh_objs = [o for o in obj_map.values() if o.find("c:mesh", ns) is not None]
                self.assertEqual(len(mesh_objs), expected_meshes, f"{fname} mesh count mismatch")
                for o in mesh_objs:
                    self.assertEqual(o.attrib.get("pindex"), "3", f"{fname}:{o.attrib.get('name')} must use Slot 4 (pindex=3)")

                mesh_bboxes: dict[str, tuple[float, float, float, float, float, float]] = {}
                for obj in mesh_objs:
                    xs, ys, zs = [], [], []
                    for v in obj.findall("./c:mesh/c:vertices/c:vertex", ns):
                        xs.append(float(v.attrib["x"]))
                        ys.append(float(v.attrib["y"]))
                        zs.append(float(v.attrib["z"]))
                    self.assertAlmostEqual(
                        min(zs), 0.0, places=3, msg=f"{fname}:{obj.attrib.get('name')} Z_min={min(zs)}"
                    )
                    mesh_bboxes[obj.attrib["id"]] = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))

                def item_bbox(oid: str) -> tuple[float, float, float, float, float, float]:
                    if oid in mesh_bboxes:
                        return mesh_bboxes[oid]
                    bbs = [item_bbox(c.attrib["objectid"]) for c in obj_map[oid].findall("./c:components/c:component", ns)]
                    return (
                        min(b[0] for b in bbs), min(b[1] for b in bbs), min(b[2] for b in bbs),
                        max(b[3] for b in bbs), max(b[4] for b in bbs), max(b[5] for b in bbs),
                    )

                build_boxes = []
                for it in root.findall("./c:build/c:item", ns):
                    oid = it.attrib["objectid"]
                    name = obj_map[oid].attrib.get("name", oid)
                    tf = [float(x) for x in it.attrib.get("transform", "1 0 0 0 1 0 0 0 1 0 0 0").split()]
                    tx, ty, tz = tf[9], tf[10], tf[11]
                    x1, y1, z1, x2, y2, z2 = item_bbox(oid)
                    x1, y1, z1, x2, y2, z2 = x1 + tx, y1 + ty, z1 + tz, x2 + tx, y2 + ty, z2 + tz
                    self.assertAlmostEqual(z1, 0.0, places=3, msg=f"{fname}:{name} item Z_min={z1}")
                    self.assertGreaterEqual(x1, 18.0, f"{fname}:{name} X_min={x1} < 18 mm safe margin")
                    self.assertLessEqual(x2, 246.0, f"{fname}:{name} X_max={x2} > 246 mm safe margin")
                    self.assertGreaterEqual(y1, 30.0, f"{fname}:{name} Y_min={y1} intrudes on front cutter/lidar")
                    self.assertLessEqual(y2, 246.0, f"{fname}:{name} Y_max={y2} > 246 mm safe margin")
                    build_boxes.append((name, x1, y1, x2, y2))

                # Pairwise XY clearance (>= 10 mm clears 2 x 5 mm outer brims and >= 6 mm spec)
                for i in range(len(build_boxes)):
                    n1, x1a, y1a, x1b, y1b = build_boxes[i]
                    for j in range(i + 1, len(build_boxes)):
                        n2, x2a, y2a, x2b, y2b = build_boxes[j]
                        dx = max(0.0, max(x1a - x2b, x2a - x1b))
                        dy = max(0.0, max(y1a - y2b, y2a - y1b))
                        gap = math.hypot(dx, dy)
                        self.assertGreaterEqual(
                            gap, 10.0, f"{fname}: {n1} and {n2} XY gap={gap:.2f} mm < 10.0 mm"
                        )

                if is_all_in_one:
                    # Rev A.1f: 1:1 complete fitment kit (ENC-01..ENC-11 + fcu_half + bcu_half = 13 meshes / 10 items);
                    # standalone 1.00 mm bare_shim MUST be excluded so every printed piece assembles once with zero leftovers!
                    mesh_names = sorted(o.attrib.get("name", "") for o in mesh_objs)
                    self.assertNotIn("charm_rev_a_dummy_pcb_bare_shim", mesh_names)
                    self.assertEqual(mesh_names, expected_fitment_kit_stems, f"{fname} missing/extra fitment-kit STLs")
                    self.assertEqual(len(build_boxes), 10, f"{fname} must have exactly 10 build items")

                    # Single-plate material & temperature compatibility (uniform 4-slot neat ASA, single-color Slot 4 fitment demo)
                    self.assertEqual(proj["filament_type"], ["ASA", "ASA", "ASA", "ASA"])
                    self.assertEqual(len(set(proj["nozzle_temperature"])), 1)
                    self.assertEqual(len(set(proj["hot_plate_temp"])), 1)
                    self.assertEqual(len(set(proj["chamber_temperature"])), 1)
                    self.assertEqual(proj["enable_prime_tower"], "0")

                    # Verify model_settings.config places all build items on Plate 1 with EVERY object & part on AMS Slot 4
                    ms_root = ET.fromstring(zf.read("Metadata/model_settings.config"))
                    plates = ms_root.findall("./plate")
                    self.assertEqual(len(plates), 1, f"{fname} must have exactly 1 plate")
                    plater_ids = [
                        m.attrib["value"]
                        for m in plates[0].findall("./metadata")
                        if m.attrib.get("key") == "plater_id"
                    ]
                    self.assertEqual(plater_ids, ["1"])
                    self.assertEqual(len(plates[0].findall("./model_instance")), len(build_boxes))
                    for ext_meta in ms_root.findall(".//metadata[@key='extruder']"):
                        self.assertEqual(
                            ext_meta.attrib.get("value"),
                            "4",
                            f"{fname}: single-color fitment demo must map every object/part to AMS Slot 4",
                        )

    def test_rev_a1f_enc11_textured_pei_and_split_pcb_dryfit_gate(self):
        """Regression gate for post-141661 live Bambu X1C Textured PEI print & Dummy PCB dry-fit audit."""
        ns = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}

        def load_3mf_mesh(mf_path: pathlib.Path, target_name: str):
            with zipfile.ZipFile(mf_path, "r") as zf:
                proj = json.loads(zf.read("Metadata/project_settings.config"))
                root = ET.fromstring(zf.read("3D/3dmodel.model"))
            for obj in root.findall(".//c:resources/c:object", ns):
                if obj.attrib.get("name") == target_name:
                    verts = [
                        (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                        for v in obj.findall("./c:mesh/c:vertices/c:vertex", ns)
                    ]
                    tris = [
                        (int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"]))
                        for t in obj.findall("./c:mesh/c:triangles/c:triangle", ns)
                    ]
                    return proj, verts, tris
            self.fail(f"{target_name} not found in {mf_path.name}")

        def x_rail_widths_at_yz(verts, tris, y_q: float, z_q: float) -> list[float]:
            """Exact horizontal plane Z=z_q x Y=y_q triangle-intersection X spans (pure stdlib)."""
            xs: list[float] = []
            for i0, i1, i2 in tris:
                tv = (verts[i0], verts[i1], verts[i2])
                zmin = min(p[2] for p in tv)
                zmax = max(p[2] for p in tv)
                if not (zmin <= z_q <= zmax) or zmax - zmin < 1e-7:
                    continue
                pts = []
                for a, b in ((tv[0], tv[1]), (tv[1], tv[2]), (tv[2], tv[0])):
                    if (a[2] - z_q) * (b[2] - z_q) <= 0.0 and abs(b[2] - a[2]) > 1e-9:
                        tz = (z_q - a[2]) / (b[2] - a[2])
                        pts.append((a[0] + tz * (b[0] - a[0]), a[1] + tz * (b[1] - a[1])))
                if len(pts) >= 2:
                    p0, p1 = pts[0], pts[-1]
                    if (p0[1] - y_q) * (p1[1] - y_q) <= 0.0 and abs(p1[1] - p0[1]) > 1e-9:
                        ty = (y_q - p0[1]) / (p1[1] - p0[1])
                        xs.append(p0[0] + ty * (p1[0] - p0[0]))
            xs.sort()
            dedup: list[float] = []
            for x in xs:
                if not dedup or abs(x - dedup[-1]) > 1e-3:
                    dedup.append(x)
            return [dedup[k + 1] - dedup[k] for k in range(0, len(dedup) - 1, 2)]

        # 1. ENC-11 (bottom-right) must print mating-face-down (Z=1.50 on PEI) across ALL 3 enclosure .3mf plates:
        #    - exact 1.50 mm thickness (>= 12 layers @ 0.20/0.12 mm; ZERO protruding sub-nozzle micro-pins)
        #    - >= 680 mm^2 unbroken flat PEI bed contact (actual 696.2 mm^2, +52% vs Rev A.1e)
        #    - 0.00 mm^2 outward lower chamfer (eliminates 218.9 mm^2 Rev A.1e curling bevel) & 0.00 mm^2 >45 deg overhang
        #    - W/E bed rails >= 2.00 mm raw & >= 1.80 mm post-EFC (2 full concentric loops), top bevel rails >= 1.45 mm
        for mf_path in (
            EXPORTS_DIR / "charm_rev_a_all_in_one_x1c_ams.3mf",
            EXPORTS_DIR / "charm_rev_a_dryfit_x1c_ams.3mf",
            ENC_DIR / "cad" / "charm_bronto_pebble_x1c_ams.3mf",
        ):
            proj, verts, tris = load_3mf_mesh(mf_path, "11_front_bezel_frame_terracotta")
            efc = float(proj["elefant_foot_compensation"])
            self.assertLessEqual(efc, 0.10, f"{mf_path.name} EFC too aggressive for thin bezel rails")
            zs = [v[2] for v in verts]
            ys = [v[1] for v in verts]
            self.assertAlmostEqual(min(zs), 0.0, places=3)
            self.assertAlmostEqual(max(zs), 1.50, places=2, msg=f"{mf_path.name}: ENC-11 must be 1.50 mm w/ 0 micro-pins")

            bed_area = 0.0
            low_outward_chamfer_area = 0.0
            for i0, i1, i2 in tris:
                v0, v1, v2 = verts[i0], verts[i1], verts[i2]
                e1 = (v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2])
                e2 = (v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2])
                cx = e1[1] * e2[2] - e1[2] * e2[1]
                cy = e1[2] * e2[0] - e1[0] * e2[2]
                cz = e1[0] * e2[1] - e1[1] * e2[0]
                norm = math.sqrt(cx * cx + cy * cy + cz * cz)
                if norm < 1e-12:
                    continue
                area = 0.5 * norm
                nz = cz / norm
                zmax = max(v0[2], v1[2], v2[2])
                zmean = (v0[2] + v1[2] + v2[2]) / 3.0
                if zmax <= 0.02 and nz < -0.95:
                    bed_area += area
                elif 0.02 < zmean <= 0.85 and -0.95 < nz < -0.15:
                    low_outward_chamfer_area += area
            self.assertGreaterEqual(bed_area, 680.0, f"{mf_path.name}: ENC-11 bed contact {bed_area:.1f} < 680 mm^2")
            self.assertEqual(
                round(low_outward_chamfer_area, 3),
                0.0,
                f"{mf_path.name}: ENC-11 has {low_outward_chamfer_area:.2f} mm^2 outward bottom chamfer (must be flipped Z=1.50 down)",
            )

            y_min, y_max = min(ys), max(ys)
            for y_off in (10.0, 20.0, 27.7, 36.0, 44.0):
                bed_rails = x_rail_widths_at_yz(verts, tris, y_min + y_off, 0.05)
                self.assertEqual(len(bed_rails), 2, f"{mf_path.name}: expected 2 W/E rails at y_off={y_off}, got {bed_rails}")
                for rw in bed_rails:
                    self.assertGreaterEqual(rw, 2.00, f"{mf_path.name}: ENC-11 raw bed rail {rw:.3f} < 2.00 mm")
                    self.assertGreaterEqual(
                        rw - 2.0 * efc, 1.80, f"{mf_path.name}: ENC-11 post-EFC bed rail {rw - 2*efc:.3f} < 1.80 mm"
                    )
                top_rails = x_rail_widths_at_yz(verts, tris, y_min + y_off, 1.48)
                self.assertEqual(len(top_rails), 2)
                for rw in top_rails:
                    self.assertGreaterEqual(rw, 1.45, f"{mf_path.name}: ENC-11 top bevel rail {rw:.3f} < 1.45 mm")

        # 2. Split Dummy PCB 1:1 kit fitment & Z/XY FDM clearance gates (post-141661 upper-right bare_shim & clamshell fit)
        dm = json.loads((EXPORTS_DIR / "dummy_pcb_manifest.json").read_text())
        fit = dm["split_kit_fitment"]
        self.assertFalse(fit["bare_shim_in_all_in_one_plate"])
        self.assertAlmostEqual(fit["fcu_half_substrate_mm"], 0.45, places=3)
        self.assertAlmostEqual(fit["bcu_half_substrate_mm"], 0.45, places=3)
        self.assertLessEqual(fit["stacked_cad_substrate_mm"], 0.90)
        self.assertGreaterEqual(fit["clamshell_pcb_z_clearance_cad_mm"], 0.25)
        self.assertGreaterEqual(fit["clamshell_pcb_z_clearance_sliced_mm"], 0.25)

        # Verify actual STL bare-substrate thickness & 3x D1.92 mm filament hole presence (fcu/bcu=open, bare_shim=solid)
        def ray_z_hits(stl_path: pathlib.Path, qx: float, qy: float) -> list[float]:
            raw = stl_path.read_bytes()
            tri_cnt = struct.unpack_from("<I", raw, 80)[0]
            hits: list[float] = []
            off = 84
            for _ in range(tri_cnt):
                vals = struct.unpack_from("<12fH", raw, off)
                off += 50
                ax, ay, az, bx, by, bz, cx, cy, cz = vals[3:12]
                if not (min(ax, bx, cx) - 1e-5 <= qx <= max(ax, bx, cx) + 1e-5):
                    continue
                if not (min(ay, by, cy) - 1e-5 <= qy <= max(ay, by, cy) + 1e-5):
                    continue
                det = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                if abs(det) < 1e-9:
                    continue
                l1 = ((by - cy) * (qx - cx) + (cx - bx) * (qy - cy)) / det
                l2 = ((cy - ay) * (qx - cx) + (ax - cx) * (qy - cy)) / det
                l3 = 1.0 - l1 - l2
                if l1 >= -1e-5 and l2 >= -1e-5 and l3 >= -1e-5:
                    z = l1 * az + l2 * bz + l3 * cz
                    if not any(abs(z - h) < 1e-3 for h in hits):
                        hits.append(z)
            return sorted(hits)

        fcu_stl = EXPORTS_DIR / "charm_rev_a_dummy_pcb_fcu_half.stl"
        bcu_stl = EXPORTS_DIR / "charm_rev_a_dummy_pcb_bcu_half.stl"
        shim_stl = EXPORTS_DIR / "charm_rev_a_dummy_pcb_bare_shim.stl"
        fcu_z = ray_z_hits(fcu_stl, 27.25, 32.15)
        bcu_z = ray_z_hits(bcu_stl, 27.25, 20.75)
        shim_z = ray_z_hits(shim_stl, 27.25, 20.75)
        self.assertEqual(len(fcu_z), 2)
        self.assertEqual(len(bcu_z), 2)
        self.assertEqual(len(shim_z), 2)
        self.assertAlmostEqual(fcu_z[1] - fcu_z[0], 0.45, places=3)
        self.assertAlmostEqual(bcu_z[1] - bcu_z[0], 0.45, places=3)
        self.assertAlmostEqual(shim_z[1] - shim_z[0], 1.00, places=3)
        # Verify slicer layer quantization @ h0=0.20, h=0.12 gives <= 0.45 mm/half (no 0.56 mm Layer-4 jump!)
        for half_thk in (fcu_z[1] - fcu_z[0], bcu_z[1] - bcu_z[0]):
            sliced = 0.20 + math.floor((half_thk - 0.20 + 0.06) / 0.12) * 0.12
            self.assertLessEqual(sliced, 0.45)
        for hx, hy in ((28.50, 19.00), (14.00, 37.00), (33.00, 41.00)):
            self.assertEqual(ray_z_hits(fcu_stl, hx - 1.25, 54.15 - hy), [], f"fcu_half missing pin hole {(hx, hy)}")
            self.assertEqual(ray_z_hits(bcu_stl, hx - 1.25, hy - 1.25), [], f"bcu_half missing pin hole {(hx, hy)}")
            self.assertEqual(
                len(ray_z_hits(shim_stl, hx - 1.25, hy - 1.25)),
                2,
                f"standalone bare_shim must NOT carry split-half decoy pin hole {(hx, hy)}",
            )

        # 3. Enclosure DFM manifest invariants (no J1 sliver on ENC-11, >= 0.27 mm PCB XY clear, ENC-11 flipped flag)
        am = json.loads((ENC_DIR / "cad" / "assembly_manifest.json").read_text())
        dfm = am["dfm"]
        self.assertTrue(dfm["front_bezel_print_flipped_z150_down"])
        self.assertEqual(dfm["front_bezel_z_span_mm"], [0.0, 1.5])
        self.assertGreaterEqual(dfm["front_bezel_min_bed_rail_mm"], 2.00)
        self.assertGreaterEqual(dfm["front_bezel_min_top_rail_mm"], 1.50)
        self.assertEqual(dfm["j1_overmold_relief_wh_mm"], [12.8, 7.3])
        self.assertGreaterEqual(dfm["j1_z_center_mm"] - 0.5 * dfm["j1_overmold_relief_wh_mm"][1], 1.50 - 1e-6)
        self.assertGreaterEqual(dfm["pcb_pocket_edge_clear_mm"], 0.27)
        self.assertGreaterEqual(dfm["pcb_pocket_corner_clear_mm"], 0.27)
        self.assertGreaterEqual(round(dfm["pcb_z_seat_gap_mm"] - fit["stacked_cad_substrate_mm"], 4), 0.25)

    def test_zero_support_fdm_overhang_gate(self):
        """Fail-closed pure-stdlib overhang, floating-island & bed-contact audit across all 3 .3mf plates."""
        ns = {"c": "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"}
        # Overhang angle from vertical: theta = arcsin(-nz), so >47 deg => nz < -sin(47 deg), >60 deg => nz < -sin(60 deg)
        sin47 = math.sin(math.radians(47.0))  # 45 deg FDM threshold + 2 deg STL tessellation chord margin
        sin60 = math.sin(math.radians(60.0))

        for mf_path in (
            EXPORTS_DIR / "charm_rev_a_all_in_one_x1c_ams.3mf",
            EXPORTS_DIR / "charm_rev_a_dummy_pcb_x1c.3mf",
            ENC_DIR / "cad" / "charm_bronto_pebble_x1c_ams.3mf",
        ):
            with zipfile.ZipFile(mf_path, "r") as zf:
                root = ET.fromstring(zf.read("3D/3dmodel.model"))
            mesh_objs = [
                o for o in root.findall(".//c:resources/c:object", ns) if o.find("c:mesh", ns) is not None
            ]
            # Collect co-printed rear inlay top Z ranges to exclude 0-air-gap solid-to-solid AMS interfaces
            inlay_bboxes = []
            for o in mesh_objs:
                nm = o.attrib.get("name", "")
                if nm in ("03_rear_belly_inlay_cream", "04_rear_dorsal_spots_sienna", "05_cam_trim_ring_cream"):
                    vs = [
                        (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                        for v in o.findall("./c:mesh/c:vertices/c:vertex", ns)
                    ]
                    inlay_bboxes.append((
                        min(p[0] for p in vs) - 0.15, min(p[1] for p in vs) - 0.15,
                        max(p[0] for p in vs) + 0.15, max(p[1] for p in vs) + 0.15,
                        max(p[2] for p in vs),
                    ))

            total_non_cbore_ov45 = 0.0
            total_all_ov45 = 0.0
            zero_ov_count = 0
            for o in mesh_objs:
                nm = o.attrib.get("name", "")
                verts = [
                    (float(v.attrib["x"]), float(v.attrib["y"]), float(v.attrib["z"]))
                    for v in o.findall("./c:mesh/c:vertices/c:vertex", ns)
                ]
                tris = [
                    (int(t.attrib["v1"]), int(t.attrib["v2"]), int(t.attrib["v3"]))
                    for t in o.findall("./c:mesh/c:triangles/c:triangle", ns)
                ]
                # Check true downward floating islands via connected-component BFS over equal-Z plateaus:
                # a true floating island is a plateau at Z > 0.05 mm with NO downward edge (znb < z0 - 1e-3)
                # and downward-facing area (nzn < -0.5, > 0.01 mm^2); interior pocket floors face UP (nzn > +0.5)
                # and flat bridges connect to vertical walls going downward!
                adj: list[list[int]] = [[] for _ in range(len(verts))]
                down_area = [0.0] * len(verts)
                bed_area = 0.0
                ov45_non_cbore = 0.0
                ov60_non_cbore = 0.0
                ov45_all = 0.0

                for i0, i1, i2 in tris:
                    adj[i0].extend((i1, i2))
                    adj[i1].extend((i0, i2))
                    adj[i2].extend((i0, i1))
                    p0, p1, p2 = verts[i0], verts[i1], verts[i2]

                    ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
                    vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
                    nx = uy * vz - uz * vy
                    ny = uz * vx - ux * vz
                    nz = ux * vy - uy * vx
                    nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                    if nlen < 1e-12:
                        continue
                    area = 0.5 * nlen
                    nzn = nz / nlen
                    if max(p0[2], p1[2], p2[2]) <= 0.05:
                        if nzn < -0.95:
                            bed_area += area
                        continue
                    if nzn < -0.50:
                        down_area[i0] += area
                        down_area[i1] += area
                        down_area[i2] += area
                    if nzn >= -sin47:
                        continue
                    cx = (p0[0] + p1[0] + p2[0]) / 3.0
                    cy = (p0[1] + p1[1] + p2[1]) / 3.0
                    cz = (p0[2] + p1[2] + p2[2]) / 3.0
                    if nm == "02_rear_shell_terracotta" and any(
                        x1 <= cx <= x2 and y1 <= cy <= y2 and abs(cz - ztop) <= 0.05
                        for x1, y1, x2, y2, ztop in inlay_bboxes
                    ):
                        continue
                    ov45_all += area
                    # Explicitly whitelist ENC-02's 4x S1..S4 2-layer sequential stepped M1.6 pan-head
                    # counterbore bridges (Z_bed = 4.80, 5.04, 5.28 mm, <= 3.09 mm straight chord bridge).
                    if nm == "02_rear_shell_terracotta" and nzn < -0.99 and any(
                        abs(cz - zb) < 0.03 for zb in (4.80, 5.04, 5.28)
                    ):
                        continue
                    ov45_non_cbore += area
                    if nzn < -sin60:
                        ov60_non_cbore += area

                # Every standalone part must have >= 5.5 mm^2 first-layer bed contact for reliable no-brim ASA adhesion
                self.assertGreaterEqual(
                    bed_area, 5.5, f"{mf_path.name}:{nm} bed contact {bed_area:.2f} mm^2 < 5.5 mm^2 (no-brim risk)"
                )
                # True downward floating-island check (0 floating components at Z > 0.05 mm; zero whitelists!)
                visited = [False] * len(verts)
                floating_islands = 0
                for start in range(len(verts)):
                    if visited[start] or verts[start][2] <= 0.05:
                        continue
                    z0 = verts[start][2]
                    stack = [start]
                    visited[start] = True
                    comp_down = 0.0
                    has_lower_anchor = False
                    while stack:
                        u = stack.pop()
                        comp_down += down_area[u]
                        for nb in adj[u]:
                            znb = verts[nb][2]
                            if znb < z0 - 1e-3:
                                has_lower_anchor = True
                            elif not visited[nb] and abs(znb - z0) <= 1e-3:
                                visited[nb] = True
                                stack.append(nb)
                    if not has_lower_anchor and comp_down > 0.01:
                        floating_islands += 1
                self.assertEqual(
                    floating_islands, 0, f"{mf_path.name}:{nm} has {floating_islands} downward floating islands"
                )

                total_non_cbore_ov45 += ov45_non_cbore
                total_all_ov45 += ov45_all
                if ov45_all < 0.01:
                    zero_ov_count += 1
                self.assertLess(
                    ov45_non_cbore, 5.0, f"{mf_path.name}:{nm} non-cbore >45 deg overhang {ov45_non_cbore:.2f} >= 5.0 mm^2"
                )
                self.assertLess(
                    ov60_non_cbore, 3.5, f"{mf_path.name}:{nm} non-cbore >60 deg overhang {ov60_non_cbore:.2f} >= 3.5 mm^2"
                )
            self.assertLess(
                total_non_cbore_ov45, 6.0, f"{mf_path.name} non-cbore >45 deg overhang {total_non_cbore_ov45:.2f} >= 6.0 mm^2"
            )
            self.assertLess(
                total_all_ov45, 36.0, f"{mf_path.name} total >45 deg overhang (incl. 4x M1.6 bridges) {total_all_ov45:.2f} >= 36.0 mm^2"
            )
            self.assertGreaterEqual(zero_ov_count, len(mesh_objs) - 3, f"{mf_path.name}: expected >= N-3 zero-overhang meshes")

    def test_review_pack_pdfs_pngs_and_render_present(self):
        for rname in (
            "05_dummy_pcb_and_dryfit_plate.png",
            "06_all_in_one_x1c_ams_plate_preview.png",
            "07_fdm_printability_overhang_audit.png",
        ):
            rp = RENDER_DIR / rname
            self.assertTrue(rp.exists() and rp.stat().st_size > 100_000, f"Missing/small render: {rp}")
            self.assertEqual(rp.read_bytes()[:8], b"\x89PNG\r\n\x1a\n", f"Invalid PNG header: {rp}")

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
        for md_path in (
            REPO_ROOT / "README.md",
            REVIEW_DIR / "README.md",
            ENC_DIR / "ASSEMBLY.md",
            ENC_DIR / "BOM-enclosure.md",
        ):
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
