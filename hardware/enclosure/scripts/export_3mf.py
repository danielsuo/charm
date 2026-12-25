#!/usr/bin/env python3
"""Package Concept A (Bronto Pebble) watertight STLs into a 100% ZERO-SUPPORT Bambu Studio X1C + 4-slot AMS .3mf plate.

Plate layout (256 x 256 mm Bambu X1C Textured/Smooth PEI bed, 100% support-free, no brim, no skirt, no raft):
  - Assembly 1 (Rear Shell Multi-Color Face-Down): 02_rear_shell (Slot 1), 03_rear_belly (Slot 2),
    04_rear_dorsal_spots (Slot 3), 05_cam_trim_ring (Slot 2) flipped 180 deg around X so Z=14.00
    outer rear face sits flat on Z=0.00 build plate (all color swaps complete in first 2 layers!).
  - Object 2 (Front Shell Face-Down): 01_front_shell (Slot 1) with Z=0.00 front face flat on bed.
  - Object 3 (Front Bezel Frame Mating-Face-Down): 11_front_bezel_frame_terracotta (Slot 1) flipped
    180 deg around X so unbroken Z=1.50 face (691 mm^2, 2.05 mm W/E rails, 0 outward chamfer) sits flat on Z=0.00 bed.
  - Objects 4-8 (Baffle + Captive Buttons + Privacy Slider): laid flat in neat row beside shells,
    with SW1/SW2/SW4 rotated 90 deg around X (L-profile flat on bed, 0.00 mm^2 overhang) and SW3
    rotated -90 deg around Y (keeper flat on bed, 43 deg chamfered fork socket).
"""

import json
import pathlib
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
OUT_3MF = CAD_DIR / "charm_bronto_pebble_x1c_ams.3mf"

AMS_COLORS = {
    1: ("Terracotta_ASA", "#DE7036FF"),
    2: ("ApricotCream_ASA", "#F5CBA0FF"),
    3: ("BurntSienna_ASA", "#A6481DFF"),
    4: ("MatteBlack_ASA", "#1E1E22FF"),
}


def load_mesh_transformed(
    stl_name, flip_x_180=False, rot_x_deg=0.0, rot_y_deg=0.0, translate=(0.0, 0.0, 0.0), zero_z=True
):
    m = trimesh.load_mesh(str(STL_DIR / f"{stl_name}.stl"), force="mesh")
    if flip_x_180:
        rot = trimesh.transformations.rotation_matrix(np.pi, [1.0, 0.0, 0.0])
        m.apply_transform(rot)
    if abs(rot_x_deg) > 1e-6:
        rot = trimesh.transformations.rotation_matrix(np.radians(rot_x_deg), [1.0, 0.0, 0.0])
        m.apply_transform(rot)
    if abs(rot_y_deg) > 1e-6:
        rot = trimesh.transformations.rotation_matrix(np.radians(rot_y_deg), [0.0, 1.0, 0.0])
        m.apply_transform(rot)
    if zero_z:
        z_min = float(m.bounds[0][2])
        m.apply_translation([0.0, 0.0, -z_min])
    if any(abs(v) > 1e-6 for v in translate):
        m.apply_translation(list(translate))
    return m


def mesh_to_xml_element(obj_id, name, mesh, pid=None, pindex=None):
    attrs = {"id": str(obj_id), "name": name, "type": "model"}
    if pid is not None and pindex is not None:
        attrs["pid"] = str(pid)
        attrs["pindex"] = str(pindex)
    obj = ET.Element("object", attrs)
    mesh_el = ET.SubElement(obj, "mesh")
    verts_el = ET.SubElement(mesh_el, "vertices")
    for vx, vy, vz in mesh.vertices:
        ET.SubElement(verts_el, "vertex", {"x": f"{vx:.6f}", "y": f"{vy:.6f}", "z": f"{vz:.6f}"})
    tris_el = ET.SubElement(mesh_el, "triangles")
    for a, b, c in mesh.faces:
        ET.SubElement(tris_el, "triangle", {"v1": str(int(a)), "v2": str(int(b)), "v3": str(int(c))})
    return obj


def build_3mf():
    manifest = json.loads((CAD_DIR / "assembly_manifest.json").read_text())
    parts = manifest["printed_parts"]

    # 3MF Core XML root
    ns_core = "http://schemas.microsoft.com/3dmanufacturing/core/2015/02"
    ns_mat = "http://schemas.microsoft.com/3dmanufacturing/material/2015/02"
    ET.register_namespace("", ns_core)
    ET.register_namespace("m", ns_mat)

    model = ET.Element(f"{{{ns_core}}}model", {
        "unit": "millimeter",
        "xml:lang": "en-US",
    })
    ET.SubElement(model, "metadata", {"name": "Title"}).text = (
        "Charm Rev A.1c Slim Option B - Bronto Pebble (38.00x55.40x14.00mm, 8L 1.00mm, 0 NFC)"
    )
    ET.SubElement(model, "metadata", {"name": "Designer"}).text = "Charm Hardware Team (Rev A.1c Slim Option B)"
    ET.SubElement(model, "metadata", {"name": "Application"}).text = "BambuStudio-01.10"
    ET.SubElement(model, "metadata", {"name": "Description"}).text = (
        "charm-rev-a1b-slim-b/v6; 38.00x55.40x14.00mm (-1.80mm Slim B); 35.10x52.50x1.00mm 8L PCB; "
        "0.27mm PCB pocket/corner clearance; 14/14 full linear WC Z-stackup; EEMB LP402535-PCM (4.0/4.3/4.73mm EOL); "
        "0 NFC; 1.05mm rear wall; 0.24mm inlays; D0.80mm MK1 duct; 30% SPK1 Poron; ENC-06 stepped flange; "
        "4-slot AMS neat ASA (RF-safe, 0% CF)"
    )

    resources = ET.SubElement(model, "resources")
    # Color group (id=1) for 3MF viewers + Bambu Studio
    cg = ET.SubElement(resources, f"{{{ns_mat}}}colorgroup", {"id": "1"})
    for slot in (1, 2, 3, 4):
        ET.SubElement(cg, f"{{{ns_mat}}}color", {"color": AMS_COLORS[slot][1]})

    build_el = ET.SubElement(model, "build")
    model_settings_objects = []

    # --- Plate Placement 1: Rear Multi-Color Face-Down Assembly ---
    # Flip 180 deg around X so outer rear face (Z=14.00) rests flat on Z=0.00 build plate!
    rear_group = [
        "02_rear_shell_terracotta",
        "03_rear_belly_inlay_cream",
        "04_rear_dorsal_spots_sienna",
        "05_cam_trim_ring_cream",
    ]
    # Compute shared Z offset from flipped rear_shell so all 4 inlays stay locked to exact relative Z!
    rear_base = load_mesh_transformed("02_rear_shell_terracotta", flip_x_180=True, zero_z=False)
    rear_z_shift = -float(rear_base.bounds[0][2])
    rear_xy_shift = (44.0 - float(rear_base.bounds[0][0]), 114.0 - float(rear_base.centroid[1]))

    next_id = 10
    rear_comp_entries = []
    for pname in rear_group:
        slot = int(parts[pname]["ams_slot"])
        m = load_mesh_transformed(pname, flip_x_180=True, zero_z=False)
        m.apply_translation([rear_xy_shift[0], rear_xy_shift[1], rear_z_shift])
        resources.append(mesh_to_xml_element(next_id, pname, m, pid=1, pindex=slot - 1))
        rear_comp_entries.append((next_id, pname, slot))
        next_id += 1

    # Create parent multi-part assembly object for Bambu Studio face-down co-print
    rear_asm_id = next_id
    next_id += 1
    rear_asm = ET.SubElement(resources, "object", {
        "id": str(rear_asm_id),
        "name": "Bronto_Pebble_Rear_Shell_AMS_Assembly",
        "type": "model",
    })
    comps_el = ET.SubElement(rear_asm, "components")
    for cid, _, _ in rear_comp_entries:
        ET.SubElement(comps_el, "component", {"objectid": str(cid)})
    ET.SubElement(build_el, "item", {"objectid": str(rear_asm_id)})
    model_settings_objects.append((rear_asm_id, "Bronto_Pebble_Rear_Shell_AMS_Assembly", 1, rear_comp_entries))

    # --- Plate Placement 2: Front Shell (Face-Down, Z=0 on bed) ---
    front_m = load_mesh_transformed("01_front_shell_terracotta", flip_x_180=False, zero_z=True)
    front_m.apply_translation([108.0 - float(front_m.bounds[0][0]), 114.0 - float(front_m.centroid[1]), 0.0])
    front_id = next_id
    next_id += 1
    resources.append(mesh_to_xml_element(front_id, "01_front_shell_terracotta", front_m, pid=1, pindex=0))
    ET.SubElement(build_el, "item", {"objectid": str(front_id)})
    model_settings_objects.append((front_id, "01_front_shell_terracotta", 1, [(front_id, "01_front_shell_terracotta", 1)]))

    # --- Plate Placement 3: Separate Support-Free Front Bezel Frame (Mating-Face-Down, Z=1.50 on bed, bevel UP) ---
    # Flipping 180 deg around X puts the unbroken 691 mm^2 Z=1.50 face (2.050 mm W/E rails, 5.15 mm N, 8.75 mm S,
    # 0.00 mm^2 outward bottom chamfer, 0.00 mm^2 >45-deg overhang, 0 micro-pins) flat on Textured/Smooth PEI!
    bezel_m = load_mesh_transformed("11_front_bezel_frame_terracotta", flip_x_180=True, zero_z=True)
    bezel_m.apply_translation([168.0 - float(bezel_m.bounds[0][0]), 114.0 - float(bezel_m.centroid[1]), 0.0])
    bezel_id = next_id
    next_id += 1
    resources.append(mesh_to_xml_element(bezel_id, "11_front_bezel_frame_terracotta", bezel_m, pid=1, pindex=0))
    ET.SubElement(build_el, "item", {"objectid": str(bezel_id)})
    model_settings_objects.append(
        (bezel_id, "11_front_bezel_frame_terracotta", 1, [(bezel_id, "11_front_bezel_frame_terracotta", 1)])
    )

    # --- Plate Placement 4: Small Trim, Baffle & Captive Button/Slider Parts ---
    # SW1/SW2/SW4 print -Z-down (rx=0, ry=0) on their full solid 1.97 x (3.40/3.20/3.00) mm base (H=2.70 mm, AR<0.90,
    # 0.00 mm^2 overhang via 43.65-deg flange ramp, rock-solid no-brim ASA bed contact!).
    # SW3 rotates -90 deg around Y so its wide keeper rests flat on Z=0.00 with 43 deg chamfered fork socket.
    small_parts = [
        ("06_cam_inner_baffle_black",     86.0, 174.0,  0.0,   0.0),
        ("07_btn_sw1_talk_cream",        106.0, 174.0,  0.0,   0.0),
        ("08_btn_sw2_snap_terracotta",   124.0, 174.0,  0.0,   0.0),
        ("09_btn_sw4_pwr_terracotta",    142.0, 174.0,  0.0,   0.0),
        ("10_slider_sw3_privacy_sienna", 162.0, 174.0,  0.0, -90.0),
    ]
    for pname, tx, ty, rx, ry in small_parts:
        slot = int(parts[pname]["ams_slot"])
        m = load_mesh_transformed(pname, flip_x_180=False, rot_x_deg=rx, rot_y_deg=ry, zero_z=True)
        m.apply_translation([tx - float(m.centroid[0]), ty - float(m.centroid[1]), 0.0])
        oid = next_id
        next_id += 1
        resources.append(mesh_to_xml_element(oid, pname, m, pid=1, pindex=slot - 1))
        ET.SubElement(build_el, "item", {"objectid": str(oid)})
        model_settings_objects.append((oid, pname, slot, [(oid, pname, slot)]))

    # Bambu Studio Metadata/model_settings.config
    ms_root = ET.Element("config")
    for oid, oname, default_slot, subparts in model_settings_objects:
        o_el = ET.SubElement(ms_root, "object", {"id": str(oid)})
        ET.SubElement(o_el, "metadata", {"key": "name", "value": oname})
        ET.SubElement(o_el, "metadata", {"key": "extruder", "value": str(default_slot)})
        for pid, pname, pslot in subparts:
            p_el = ET.SubElement(o_el, "part", {"id": str(pid), "subtype": "normal_part"})
            ET.SubElement(p_el, "metadata", {"key": "name", "value": pname})
            ET.SubElement(p_el, "metadata", {"key": "extruder", "value": str(pslot)})

    plate_el = ET.SubElement(ms_root, "plate")
    ET.SubElement(plate_el, "metadata", {"key": "plater_id", "value": "1"})
    ET.SubElement(plate_el, "metadata", {"key": "plater_name", "value": "Bronto_Pebble_X1C_4Slot_AMS_ASA"})
    for oid, _, _, _ in model_settings_objects:
        mi = ET.SubElement(plate_el, "model_instance")
        ET.SubElement(mi, "metadata", {"key": "object_id", "value": str(oid)})
        ET.SubElement(mi, "metadata", {"key": "instance_id", "value": "0"})

    # Bambu Studio Metadata/project_settings.config (X1C + AMS neat ASA profile)
    project_cfg = {
        "printer_model": "Bambu Lab X1 Carbon",
        "nozzle_diameter": ["0.4"],
        "layer_height": "0.12",
        "initial_layer_print_height": "0.12",
        "wall_generator": "arachne",
        "wall_loops": "3",
        "top_shell_layers": "5",
        "bottom_shell_layers": "5",
        "sparse_infill_density": "15%",
        "sparse_infill_pattern": "gyroid",
        "elefant_foot_compensation": "0.08",
        "xy_hole_compensation": "0.05",
        "filament_shrink": ["99.5%", "99.5%", "99.5%", "99.5%"],
        "filament_type": ["ASA", "ASA", "ASA", "ASA"],
        "filament_colour": ["#DE7036", "#F5CBA0", "#A6481D", "#1E1E22"],
        "nozzle_temperature": ["260", "260", "260", "260"],
        "hot_plate_temp": ["100", "100", "100", "100"],
        "chamber_temperature": ["50", "50", "50", "50"],
        "auxiliary_fan_speed": ["0", "0", "0", "0"],
        "enable_prime_tower": "1",
        "prime_tower_width": "20",
        "prime_tower_position_x": "222",
        "prime_tower_position_y": "222",
        "flush_into_infill": "0",
        "flush_volumes_matrix": [
            "0", "550", "350", "300",
            "350", "0", "450", "300",
            "450", "620", "0", "300",
            "600", "650", "550", "0",
        ],
        "first_layer_filament_sequence": "2,1,3,4",
        "enable_support": "0",
        "brim_type": "no_brim",
        "brim_width": "0",
        "skirt_loops": "0",
        "raft_layers": "0",
        "notes": (
            "100% ZERO-SUPPORT FDM Rev A.1f Slim Option B (38.00x55.40x14.00mm, 0.24mm 2-layer inlays @ 0.12mm first layer; "
            "no supports, no brim, no skirt, no raft). All S1..S4 fastener bosses, SW lanyard lug, <=43.3-deg exterior "
            "bevels, flat-shoulder 2-stage stepped M1.6 counterbore bridges (Z=9.20), conical HW-03 quartz seat, "
            "mating-face-down ENC-11 front bezel frame (Z=1.50 flat on PEI: 691mm^2 2-loop contact, 2.05mm W/E rails, "
            "0 outward chamfer, 0 fragile pins), SW3 chamfered east pocket, and -Z-down SW1/2/4 buttons print completely "
            "support-free directly on PEI. Preheat bed 100C x 15-20min to ~50C chamber; slow-cool <45C; carbon filter + vent VOCs."
        ),
    }

    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        '  <Default Extension="config" ContentType="text/xml"/>\n'
        '</Types>\n'
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        '</Relationships>\n'
    )

    with zipfile.ZipFile(OUT_3MF, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", ET.tostring(model, encoding="utf-8", xml_declaration=True))
        zf.writestr("Metadata/model_settings.config", ET.tostring(ms_root, encoding="utf-8", xml_declaration=True))
        zf.writestr("Metadata/project_settings.config", json.dumps(project_cfg, indent=2) + "\n")

    print(f"Exported Bambu X1C + AMS .3mf: {OUT_3MF} ({OUT_3MF.stat().st_size // 1024} KiB)")
    print(f"  Build items: {len(model_settings_objects)} (Rear 4-part face-down AMS assembly + Front shell + 5 small parts)")


if __name__ == "__main__":
    build_3mf()
