#!/usr/bin/env python3
"""Export full JLCPCB manufacturing package for Charm Rev A + G1 under hardware/kicad/fab/."""
import csv
import json
import shutil
import subprocess
import zipfile
from pathlib import Path
import pcbnew

KICAD_DIR = Path(__file__).resolve().parent.parent
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
SCH_PATH = KICAD_DIR / "charm.kicad_sch"
FAB_DIR = KICAD_DIR / "fab"
GERBER_DIR = FAB_DIR / "gerbers"

# Non-SMT / DNP / PCB-feature RefDes excluded from JLCPCB SMT BOM & CPL (234 SMT placements / 81 LCSC feeders; J_BT1, M1, J_NFC1/2 are JLCPCB SMT!)
EXCLUDED_REFS = {"C53", "C54", "TP_BOOT1", "TP_NTC1", "SPK1", "FID1", "FID2", "FID3", "FID4", "FID5", "FID6"}

# Verified per-LCSC EasyEDA 0-deg -> KiCad 0-deg rotation offsets (deg CCW in Y-up).
# Top layer:    jlc_rot = (krot + deg0) % 360
# Bottom layer: jlc_rot = (180 - krot + deg0) % 360   (horizontal X-mirror in JLCPCB Bottom CPL)
# 59/60 polarized/multi-pin placements (42 unique EasyEDA packages) + 174 2-pin passives verified
# against official LCSC/EasyEDA packages (F-02); Y2 (C47018482, HXC 1T026000VX active TCXO) has no
# public EasyEDA/LCEDA package, so deg0=0 -> 270 deg assumes standard SMD2016-4P BL Pin-1 (cf. Y1
# C7420784) and MUST be confirmed (Pin-1 dot NW) in JLCPCB's 3D viewer before payment (3D-CHK).
JLC_ROT_OFFSET = {
    # +180 deg EasyEDA 0-deg offset (12 LCSC parts / 18 placements)
    "C600583": 180.0,    # CBULK1..5 (T520B 100uF 10V polymer tant: + anode bar at +X in EasyEDA 0 deg)
    "C2836813": 180.0,   # U10 (BMI270 LGA-14: Pin 1 NE in EasyEDA 0 deg)
    "C130823": 180.0,    # U21 (RT9013-30GB SOT-23-5: Pin 1 NW vs SE)
    "C22435115": 180.0,  # U27 (RT9013-15GB SOT-23-5: Pin 1 NW vs SE)
    "C5217871": 180.0,   # U23, U32 (TXU0102DCUR VSSOP-8: Pin 1 SE in EasyEDA 0 deg)
    "C3312945": 180.0,   # U31 (BGS12P2L6E6327 TSNP-6: Pin 1 NE in EasyEDA 0 deg)
    "C5656610": 180.0,   # MK1 (ICS-43434 LGA-6 MEMS mic: bottom port + Pin 1)
    "C2894731": 180.0,   # M1 (Z3OC1T8219731 SMD ERM: leads at +X in EasyEDA 0 deg)
    "C15127": 180.0,     # Q1 (AO3401A SOT-23-3: Pin 1 SW in EasyEDA 0 deg)
    "C49009905": 180.0,  # Q3, Q4 (2N7002KN SOT-883: Pin 1 SE in EasyEDA 0 deg)
    "C32346": 180.0,     # Y3 (FC-135R 32.768 kHz 2-pad SMD crystal)
    "C5221285": 180.0,   # J_NFC1, J_NFC2 (YTC1P-6030-01 cylindrical Ø2.0 mm pogo -> 0 deg on Bot)
    # +270 deg EasyEDA 0-deg offset (10 LCSC parts / 14 placements)
    "C15483": 270.0,     # U7, U8 (TPS63020DSJR VSON-14: Pin 1 SW in EasyEDA 0 deg)
    "C910544": 270.0,    # U9 (MAX98357AETE+T TQFN-16: Pin 1 NW -> 270 deg)
    "C425927": 270.0,    # U12 (DRV2605LDGST VSSOP-10: Pin 1 SW in EasyEDA 0 deg)
    "C779392": 270.0,    # U17 (SN74AVC4T774RSVR UQFN-16: Pin 1 SW in EasyEDA 0 deg)
    "C2150095": 270.0,   # U18, U24, U28 (TPS22916BYFPR DSBGA-4: Ball A1 SW in EasyEDA 0 deg)
    "C555456": 270.0,    # U25 (TCA9548ARGER VQFN-24: Pin 1 SW in EasyEDA 0 deg)
    "C28043": 270.0,     # U30 (MAX2659ELT+T UDFN-6: Pin 1 SW in EasyEDA 0 deg)
    "C3040877": 270.0,   # U_PSRAM1 (APS6404L-3SQR-ZR USON-8: Pin 1 SW in EasyEDA 0 deg)
    "C703691": 270.0,    # ESD_SIM1 (ESDALC6V1W5 SOT-353-5: Pin 1 SW in EasyEDA 0 deg)
    "C7519": 270.0,      # ESD_USB1 (USBLC6-2SC6 SOT-23-6: Pin 1 SW in EasyEDA 0 deg)
}

# Verified per-LCSC EasyEDA pick-origin offsets in JLCPCB Y-up board coords (dMidX_mm, dMidY_mm),
# where Mid Y = -pos.y_KiCad + dMidY_mm (so dMidY_mm = -dY_KiCad), paired with the exact verified
# placement pose in JLC_CENTROID_POSE so rotating/flipping a part fails fast instead of mis-shifting (F-02).
JLC_CENTROID_OFFSET = {
    "C22374573": (0.000, -2.455),  # J1 USB-C (Bot 180->0 deg): KiCad SMT-row origin -> EasyEDA body center (Y 39.200->41.655)
    "C2894731":  (0.000, +2.625),  # M1 ERM (Bot 270->90 deg): KiCad spring center -> EasyEDA pad-span midpoint (Y 26.650->24.025)
    "C2911497":  (-1.037, 0.000),  # SW3 1P3T (Bot 270->270 deg): KiCad boss axis -> EasyEDA lead/boss midpoint (X 34.550->33.513)
    "C88373":    (-0.762, 0.000),  # J3 U.FL (Bot 0->180 deg): KiCad coax center -> EasyEDA 3-pad bbox midpoint (X 30.000->29.238)
    "C2856821":  (-0.250, 0.000),  # J6 24P FPC (Bot 270->270 deg): KiCad body center -> EasyEDA pad+tab midpoint (X 4.150->3.900)
}
JLC_CENTROID_POSE = {
    "C22374573": (False, 180.0),   # J1 on B.Cu @ krot=180 deg
    "C2894731":  (False, 270.0),   # M1 on B.Cu @ krot=270 deg
    "C2911497":  (False, 270.0),   # SW3 on B.Cu @ krot=270 deg
    "C88373":    (False,   0.0),   # J3 on B.Cu @ krot=0 deg
    "C2856821":  (False, 270.0),   # J6 on B.Cu @ krot=270 deg
}


def compute_jlc_cpl(mx_mm: float, my_kicad_mm: float, krot_deg: float, is_top: bool, lcsc: str):
    """Map KiCad (x_mm, y_down_mm, rot_deg, layer, lcsc) -> JLCPCB Y-up (mid_x, mid_y, jlc_rot)."""
    krot = krot_deg % 360.0
    if lcsc in JLC_CENTROID_OFFSET:
        exp_top, exp_krot = JLC_CENTROID_POSE[lcsc]
        if is_top != exp_top or abs(((krot - exp_krot + 180.0) % 360.0) - 180.0) > 1e-3:
            raise ValueError(
                f"JLC_CENTROID_OFFSET[{lcsc}] verified for is_top={exp_top}, krot={exp_krot}, "
                f"got is_top={is_top}, krot={krot}; re-project offset for new pose"
            )
    dx, dy = JLC_CENTROID_OFFSET.get(lcsc, (0.0, 0.0))
    deg0 = JLC_ROT_OFFSET.get(lcsc, 0.0)
    jlc_rot = ((krot + deg0) if is_top else (180.0 - krot + deg0)) % 360.0
    return mx_mm + dx, -my_kicad_mm + dy, jlc_rot


def run(cmd, cwd=KICAD_DIR):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=str(cwd), check=True)


def main():
    FAB_DIR.mkdir(parents=True, exist_ok=True)
    if GERBER_DIR.exists():
        shutil.rmtree(GERBER_DIR)
    GERBER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Fresh ERC & DRC (--refill-zones --severity-all --schematic-parity --exit-code-violations) receipts into fab/
    run(["kicad-cli", "sch", "erc", "--severity-all", "--exit-code-violations", "--format", "json", "-o", str(FAB_DIR / "erc_report.json"), str(SCH_PATH)])
    run(["kicad-cli", "pcb", "drc", "--refill-zones", "--severity-all", "--schematic-parity", "--exit-code-violations", "--format", "json", "-o", str(FAB_DIR / "drc_report.json"), str(PCB_PATH)])

    erc = json.loads((FAB_DIR / "erc_report.json").read_text())
    erc_err = sum(1 for sh in erc.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "error")
    erc_wrn = sum(1 for sh in erc.get("sheets", []) for v in sh.get("violations", []) if v.get("severity") == "warning")
    drc = json.loads((FAB_DIR / "drc_report.json").read_text())
    drc_err = len(drc.get("violations", []))
    drc_unc = len(drc.get("unconnected_items", []))
    drc_par = len(drc.get("schematic_parity", []))
    print(f"Receipts -> ERC: {erc_err} errors / {erc_wrn} warnings | DRC: {drc_err} violations / {drc_unc} unconnected / {drc_par} schematic-parity")
    assert erc_err == 0 and erc_wrn == 0, f"ERC failed: {erc_err}e/{erc_wrn}w"
    assert drc_err == 0 and drc_unc == 0 and drc_par == 0, f"DRC failed: {drc_err}v/{drc_unc}u/{drc_par}p"

    # 2. Export 8-layer Gerbers (JLC08101H-3313: F.Cu, In1..In6.Cu, B.Cu) + Excellon drills + zip
    run([
        "kicad-cli", "pcb", "export", "gerbers",
        "--layers", "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,In5.Cu,In6.Cu,B.Cu,F.Mask,B.Mask,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,Edge.Cuts",
        "--subtract-soldermask",
        "-o", str(GERBER_DIR) + "/",
        str(PCB_PATH),
    ])
    run([
        "kicad-cli", "pcb", "export", "drill",
        "--format", "excellon",
        "--excellon-units", "mm",
        "--excellon-oval-format", "route",
        "--excellon-separate-th",
        "--drill-origin", "absolute",
        "--generate-map",
        "--map-format", "gerberx2",
        "-o", str(GERBER_DIR) + "/",
        str(PCB_PATH),
    ])
    zip_path = FAB_DIR / "charm_rev_a_gerbers.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(GERBER_DIR.iterdir()):
            if p.is_file():
                zf.write(p, p.name)
    print(f"Wrote {zip_path} ({zip_path.stat().st_size // 1024} KiB)")

    # 3. Export 3D STEP model
    step_path = FAB_DIR / "charm_rev_a.step"
    run(["kicad-cli", "pcb", "export", "step", "--no-dnp", "--subst-models", "-o", str(step_path), str(PCB_PATH)])

    # 4. Export raw schematic BOM to read LCSC, MPN, BOM_Type per RefDes
    raw_sch_bom = FAB_DIR / "_sch_raw_bom.csv"
    run([
        "kicad-cli", "sch", "export", "bom",
        "--fields", "Reference,Value,Footprint,LCSC,MPN,Manufacturer,BOM_Type",
        "--group-by", "",
        "-o", str(raw_sch_bom),
        str(SCH_PATH),
    ])
    sch_meta = {}
    with raw_sch_bom.open() as f:
        for r in csv.DictReader(f):
            ref = r["Reference"].rstrip("?")
            sch_meta[ref] = r
    raw_sch_bom.unlink()

    # 5. Extract JLCPCB SMT BOM + CPL directly from charm.kicad_pcb (0-rotation KiCad coords, exact 207 SMT placements)
    board = pcbnew.LoadBoard(str(PCB_PATH))
    MM = 1_000_000.0
    cpl_rows = []
    bom_groups = {}  # (comment, footprint, lcsc) -> [refs]
    dnp_assy_rows = []

    for fp in sorted(board.GetFootprints(), key=lambda x: x.GetReference()):
        ref = fp.GetReference()
        meta = sch_meta.get(ref, {})
        val = meta.get("Value") or fp.GetValue()
        fp_name = str(fp.GetFPID().GetLibItemName())
        lcsc = meta.get("LCSC", "")
        bom_type = meta.get("BOM_Type", "")
        if ref in EXCLUDED_REFS or not str(lcsc).startswith("C") or not bom_type.startswith("SMT"):
            dnp_assy_rows.append({
                "Designator": ref,
                "Value": val,
                "Footprint": fp_name,
                "LCSC": lcsc,
                "BOM_Type": bom_type or "Excluded",
                "Layer": "Top" if fp.GetLayer() == pcbnew.F_Cu else "Bottom",
                "Mid X": f"{fp.GetPosition().x / MM:.3f}mm",
                "Mid Y": f"{-fp.GetPosition().y / MM:.3f}mm",
            })
            continue
        pos = fp.GetPosition()
        is_top = fp.GetLayer() == pcbnew.F_Cu
        layer = "Top" if is_top else "Bottom"
        # Apply verified EasyEDA 0-deg rotation, Bottom X-mirror, and Y-up pick-origin offset (F-02)
        mx, my, rot = compute_jlc_cpl(
            pos.x / MM, pos.y / MM, fp.GetOrientationDegrees(), is_top, lcsc
        )
        cpl_rows.append({
            "Designator": ref,
            "Mid X": f"{mx:.4f}mm",
            "Mid Y": f"{my:.4f}mm",
            "Layer": layer,
            "Rotation": f"{rot:.1f}",
        })
        key = (val, fp_name, lcsc)
        bom_groups.setdefault(key, []).append(ref)

    bom_path = FAB_DIR / "charm_jlcpcb_bom.csv"
    with bom_path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Qty"])
        for (comment, fp_name, lcsc), refs in sorted(bom_groups.items(), key=lambda kv: (kv[0][2], kv[1][0])):
            w.writerow([comment, ",".join(refs), fp_name, lcsc, len(refs)])

    cpl_path = FAB_DIR / "charm_jlcpcb_cpl.csv"
    with cpl_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        w.writeheader()
        w.writerows(cpl_rows)

    dnp_path = FAB_DIR / "charm_rev_a_dnp_assembly.csv"
    with dnp_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Designator", "Value", "Footprint", "LCSC", "BOM_Type", "Layer", "Mid X", "Mid Y"])
        w.writeheader()
        w.writerows(dnp_assy_rows)

    print(f"Wrote {bom_path} ({len(bom_groups)} unique LCSC BOM lines)")
    print(f"Wrote {cpl_path} ({len(cpl_rows)} SMT placements)")
    print(f"Wrote {dnp_path} ({len(dnp_assy_rows)} DNP/Assembly/PCB entries)")
    assert len(cpl_rows) == 234, f"Expected 234 SMT placements, got {len(cpl_rows)}"
    assert len({k[2] for k in bom_groups}) == 81, f"Expected 81 unique LCSCs, got {len({k[2] for k in bom_groups})}"


if __name__ == "__main__":
    main()
