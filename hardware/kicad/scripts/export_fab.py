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
        mx = pos.x / MM
        # KiCad Y increases downward; JLCPCB Gerber origin Y increases upward
        my = -pos.y / MM
        layer = "Top" if fp.GetLayer() == pcbnew.F_Cu else "Bottom"
        rot = fp.GetOrientationDegrees() % 360.0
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
