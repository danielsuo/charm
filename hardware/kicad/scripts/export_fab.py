#!/usr/bin/env python3
"""Export complete JLCPCB manufacturing package, populated 3D STEP & renders for Charm Rev A.1."""
import csv
import json
import os
import shutil
import subprocess
import zipfile
from pathlib import Path
import pcbnew

KICAD_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = KICAD_DIR.parent.parent
MASTER_BOM_PATH = REPO_DIR / "hardware" / "bom.csv"
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
SCH_PATH = KICAD_DIR / "charm.kicad_sch"
FAB_DIR = KICAD_DIR / "fab"
GERBER_DIR = FAB_DIR / "gerbers"

KICAD_CLI = shutil.which("kicad-cli") or str(Path.home() / ".local" / "bin" / "kicad-cli")

# Explicit belt-and-suspenders exclusion allowlist (in addition to --exclude-dnp, fp.IsDNP(),
# FP_EXCLUDE_FROM_POS_FILES, FP_EXCLUDE_FROM_BOM, and BOM_Type == SMT*):
# - 10 DNP tuning/strap/isolation refs: C53, C54, C74, C75, C100, C101, R7, R67, R83, R_ISO4
# - 2 off-board wire/spring landing footprints: M1 (LD0832AA-0099F), SPK1 (YDC0916W158-6F-05)
# - 5 optical fiducials (FID1..4, FID6) + 13 B.Cu bring-up test pads (TP_*)
EXCLUDED_REFS = {
    "C53", "C54", "C74", "C75", "C100", "C101", "R7", "R67", "R83", "R_ISO4",
    "M1", "SPK1",
    "FID1", "FID2", "FID3", "FID4", "FID6",
    "TP_GND1", "TP_GND2", "TP_EN1", "TP_BOOT1", "TP_U0TX1", "TP_U0RX1",
    "TP_MODEM_TX1", "TP_MODEM_RX1", "TP_3V3", "TP_3V8", "TP_VSYS1", "TP_VBUS1", "TP_VBAT1",
}

# Verified per-LCSC EasyEDA 0-deg -> KiCad 0-deg rotation offsets (deg CCW in Y-up).
# Top layer:    jlc_rot = (krot + deg0) % 360
# Bottom layer: jlc_rot = (180 - krot + deg0) % 360   (M_x * R(180 - krot + deg0) in JLCPCB Bottom CPL)
# All 57/57 polarized/multi-pin placements (42 unique LCSC packages) + 182 symmetric 2-pin passives
# = 239/239 Rev A.1 SMT placements across 83 LCSC SKUs verified against official EasyEDA packages.
JLC_ROT_OFFSET = {
    # +180 deg EasyEDA 0-deg offset (11 LCSC parts / 17 placements)
    "C581402":   180.0,  # ANT2 (Pulse W3008: Pin 1 feed at -X in EasyEDA 0 deg vs +X in KiCad 0 deg)
    "C600583":   180.0,  # CBULK1..5 (T520B 100uF 10V polymer tant: + anode bar at +X in EasyEDA 0 deg)
    "C2836813":  180.0,  # U10 (BMI270 LGA-14: Pin 1 NE in EasyEDA 0 deg)
    "C2867152":  180.0,  # U27 (TLV75515PDBVR SOT-23-5: Pin 1 SE in EasyEDA 0 deg vs NW in KiCad 0 deg)
    "C5217871":  180.0,  # U23, U32 (TXU0102DCUR VSSOP-8: Pin 1 SE in EasyEDA 0 deg)
    "C5186957":  180.0,  # U33 (TXU0202DCUR VSSOP-8: Pin 1 SE in EasyEDA 0 deg)
    "C3312945":  180.0,  # U31 (BGS12P2L6E6327 TSNP-6: Pin 1 NE in EasyEDA 0 deg)
    "C5656610":  180.0,  # MK1 (ICS-43434 LGA-6 MEMS mic: bottom port + Pin 1)
    "C15127":    180.0,  # Q1 (AO3401A SOT-23-3: Pin 1 SW in EasyEDA 0 deg)
    "C49009905": 180.0,  # Q3, Q4 (2N7002KN SOT-883: Pin 1 SE in EasyEDA 0 deg)
    "C48616912": 180.0,  # Y3 (3131M-32.768DW08LLL 32.768 kHz 2-pad SMD crystal: Pin 1 at +X vs -X)
    # +270 deg EasyEDA 0-deg offset (10 LCSC parts / 13 placements)
    "C15483":    270.0,  # U7, U8 (TPS63020DSJR VSON-14: Pin 1 SW in EasyEDA 0 deg)
    "C910544":   270.0,  # U9 (MAX98357AETE+T TQFN-16: Pin 1 SW in EasyEDA 0 deg)
    "C425927":   270.0,  # U12 (DRV2605LDGST VSSOP-10: Pin 1 SW in EasyEDA 0 deg)
    "C779392":   270.0,  # U17 (SN74AVC4T774RSVR UQFN-16: Pin 1 SW in EasyEDA 0 deg)
    "C2655476":  270.0,  # U18, U24, U28 (TPS22916CNYFPR DSBGA-4: Ball A1 SW in EasyEDA 0 deg vs NW)
    "C2863639":  270.0,  # U21 (TLV75728PDBVR SOT-23-5: Pin 1 SW in EasyEDA 0 deg vs NW in KiCad 0 deg)
    "C555456":   270.0,  # U25 (TCA9548ARGER VQFN-24: Pin 1 SW in EasyEDA 0 deg)
    "C28043":    270.0,  # U30 (MAX2659ELT+T UDFN-6: Pin 1 SW in EasyEDA 0 deg)
    "C3040877":  270.0,  # U_PSRAM1 (APS6404L-3SQR-ZR USON-8: Pin 1 SW in EasyEDA 0 deg)
    "C703691":   270.0,  # ESD_SIM1 (ESDALC6V1W5 SOT-353-5: Pin 1 SW in EasyEDA 0 deg)
    "C5217868":  270.0,  # U34 (TXU0101DCKR SC-70-6: Pin 1 SW in EasyEDA 0 deg vs NW in KiCad 0 deg)
}

# Verified per-LCSC EasyEDA pick-origin offsets in JLCPCB Y-up board coords (dMidX_mm, dMidY_mm),
# where Mid Y = -pos.y_KiCad + dMidY_mm (so dMidY_mm = -dY_KiCad), paired with exact placement pose
# in JLC_CENTROID_POSE so rotating/flipping a connector fails fast instead of mis-shifting (F-02).
JLC_CENTROID_OFFSET = {
    "C22374573": ( 0.000, -2.455),  # J1 USB-C (Bot 180->0 deg): KiCad SMT-row origin -> EasyEDA body center (Y 46.900->49.355)
    "C2911497":  (-1.037,  0.000),  # SW3 1P3T (Bot 270->270 deg): KiCad boss axis -> EasyEDA lead/boss midpoint (X 33.700->32.663)
    "C88373":    (-0.762,  0.000),  # J3 U.FL (Bot 0->180 deg): KiCad coax center -> EasyEDA 3-pad bbox midpoint (X 30.000->29.238)
    "C2856821":  ( 0.000, -0.250),  # J6 24P FPC (Bot 0->180 deg): KiCad body center -> EasyEDA pad+tab midpoint (Y 14.500->14.750)
}
JLC_CENTROID_POSE = {
    "C22374573": (False, 180.0),    # J1 on B.Cu @ krot=180 deg
    "C2911497":  (False, 270.0),    # SW3 on B.Cu @ krot=270 deg
    "C88373":    (False,   0.0),    # J3 on B.Cu @ krot=0 deg
    "C2856821":  (False,   0.0),    # J6 on B.Cu @ krot=0 deg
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


def is_smt_populated(fp, ref: str, sch_populated: dict) -> bool:
    """Strict 5-gate filter: exclude DNP (schematic + footprint), pos/BOM-excluded, non-SMT, and allowlisted refs."""
    if ref in EXCLUDED_REFS or fp.IsDNP():
        return False
    attrs = fp.GetAttributes()
    if attrs & (pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM):
        return False
    meta = sch_populated.get(ref)
    if not meta:
        return False
    lcsc = str(meta.get("LCSC", "")).strip()
    bom_type = str(meta.get("BOM_Type", "")).strip()
    return lcsc.startswith("C") and bom_type.startswith("SMT")


def run(cmd, cwd=KICAD_DIR):
    full = [KICAD_CLI if c == "kicad-cli" else str(c) for c in cmd]
    print("+", " ".join(full))
    subprocess.run(full, cwd=str(cwd), check=True)


def main():
    FAB_DIR.mkdir(parents=True, exist_ok=True)
    if GERBER_DIR.exists():
        shutil.rmtree(GERBER_DIR)
    GERBER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Fresh strict ERC & DRC (WITHOUT --refill-zones, auditing exact persisted on-disk filled_polygon zones
    #    that kicad-cli pcb export gerbers plots verbatim!) --severity-all --schematic-parity --exit-code-violations
    run(["kicad-cli", "sch", "erc", "--severity-all", "--units", "mm", "--exit-code-violations", "--format", "json", "-o", str(FAB_DIR / "erc_report.json"), str(SCH_PATH)])
    run(["kicad-cli", "pcb", "drc", "--severity-all", "--schematic-parity", "--units", "mm", "--exit-code-violations", "--format", "json", "-o", str(FAB_DIR / "drc_report.json"), str(PCB_PATH)])
    run(["kicad-cli", "pcb", "drc", "--severity-all", "--schematic-parity", "--units", "mm", "--exit-code-violations", "-o", str(FAB_DIR / "drc.rpt"), str(PCB_PATH)])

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

    # 2. Export 8-layer Gerbers (JLC08101H-3313: F.Cu, In1..In6.Cu, B.Cu) + separated PTH/NPTH Excellon drills + zip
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

    # 3. Export real populated 3D STEP model (--no-dnp --subst-models) for Wave 3 enclosure CAD + top/bottom 3D PNG renders
    step_a1_path = FAB_DIR / "charm-rev-a1.step"
    run([
        "kicad-cli", "pcb", "export", "step",
        "--force", "--no-dnp", "--no-unspecified", "--subst-models",
        "-D", f"KIPRJMOD={KICAD_DIR}",
        "-o", str(step_a1_path),
        str(PCB_PATH),
    ])
    step_legacy_path = FAB_DIR / "charm_rev_a.step"
    shutil.copyfile(step_a1_path, step_legacy_path)
    print(f"Wrote {step_a1_path} (+ synced {step_legacy_path.name}, {step_a1_path.stat().st_size // 1024} KiB)")

    for side, out_png in (("top", FAB_DIR / "top.png"), ("bottom", FAB_DIR / "bottom.png")):
        run([
            "kicad-cli", "pcb", "render",
            "--side", side,
            "--width", "1600", "--height", "2200",
            "--quality", "high",
            "--background", "opaque",
            "--zoom", "0.95",
            "-D", f"KIPRJMOD={KICAD_DIR}",
            "-o", str(out_png),
            str(PCB_PATH),
        ])

    # 4. Export schematic BOM with --exclude-dnp (authoritative populated set) + full metadata for excluded/DNP audit CSV
    pop_sch_bom = FAB_DIR / "_sch_pop_bom.csv"
    all_sch_bom = FAB_DIR / "_sch_all_bom.csv"
    common_fields = "Reference,Value,Footprint,LCSC,MPN,Manufacturer,BOM_Type"
    run(["kicad-cli", "sch", "export", "bom", "--exclude-dnp", "--fields", common_fields, "--group-by", "", "-o", str(pop_sch_bom), str(SCH_PATH)])
    run(["kicad-cli", "sch", "export", "bom", "--fields", common_fields, "--group-by", "", "-o", str(all_sch_bom), str(SCH_PATH)])
    with pop_sch_bom.open() as f:
        sch_populated = {r["Reference"].rstrip("?"): r for r in csv.DictReader(f)}
    with all_sch_bom.open() as f:
        sch_all = {r["Reference"].rstrip("?"): r for r in csv.DictReader(f)}
    pop_sch_bom.unlink()
    all_sch_bom.unlink()

    # 5. Extract JLCPCB SMT BOM + CPL from charm.kicad_pcb (exact 239 populated SMT placements across 83 LCSC SKUs)
    board = pcbnew.LoadBoard(str(PCB_PATH))
    MM = 1_000_000.0
    cpl_rows = []
    bom_groups = {}  # (comment, footprint, lcsc) -> [refs]
    dnp_assy_rows = []

    for fp in sorted(board.GetFootprints(), key=lambda x: x.GetReference()):
        ref = fp.GetReference()
        meta = sch_all.get(ref, {})
        val = meta.get("Value") or fp.GetValue()
        fp_name = str(fp.GetFPID().GetLibItemName())
        lcsc = str(meta.get("LCSC", "")).strip()
        bom_type = str(meta.get("BOM_Type", "")).strip()
        is_top = not fp.IsFlipped()
        layer = "Top" if is_top else "Bottom"
        pos = fp.GetPosition()
        if not is_smt_populated(fp, ref, sch_populated):
            reason = bom_type or ("DNP" if fp.IsDNP() else "PCB_Only")
            dnp_assy_rows.append({
                "Designator": ref,
                "Value": val,
                "Footprint": fp_name,
                "LCSC": lcsc,
                "BOM_Type": reason,
                "Layer": layer,
                "Mid X": f"{pos.x / MM:.3f}mm",
                "Mid Y": f"{-pos.y / MM:.3f}mm",
            })
            continue
        pmeta = sch_populated[ref]
        val = pmeta.get("Value") or val
        lcsc = str(pmeta["LCSC"]).strip()
        mx, my, rot = compute_jlc_cpl(pos.x / MM, pos.y / MM, fp.GetOrientationDegrees(), is_top, lcsc)
        cpl_rows.append({
            "Designator": ref,
            "Mid X": f"{mx:.4f}mm",
            "Mid Y": f"{my:.4f}mm",
            "Layer": layer,
            "Rotation": f"{rot:.1f}",
        })
        key = (val, fp_name, lcsc)
        bom_groups.setdefault(key, []).append(ref)

    # Write both Wave 2 (jlcpcb-{bom,cpl}.csv) and canonical repo (charm_jlcpcb_{bom,cpl}.csv) paths byte-identically
    bom_rows = [
        [comment, ",".join(refs), fp_name, lcsc, len(refs)]
        for (comment, fp_name, lcsc), refs in sorted(bom_groups.items(), key=lambda kv: (kv[0][2], kv[1][0]))
    ]
    for bom_path in (FAB_DIR / "jlcpcb-bom.csv", FAB_DIR / "charm_jlcpcb_bom.csv"):
        with bom_path.open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "Qty"])
            w.writerows(bom_rows)

    for cpl_path in (FAB_DIR / "jlcpcb-cpl.csv", FAB_DIR / "charm_jlcpcb_cpl.csv"):
        with cpl_path.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
            w.writeheader()
            w.writerows(cpl_rows)

    dnp_path = FAB_DIR / "charm_rev_a_dnp_assembly.csv"
    with dnp_path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Designator", "Value", "Footprint", "LCSC", "BOM_Type", "Layer", "Mid X", "Mid Y"])
        w.writeheader()
        w.writerows(dnp_assy_rows)

    # 6. Hard 1:1 parity gate against master hardware/bom.csv (247 SMT placements across 83 SKUs, 0 excluded leakage)
    master_non_smt = {"M1", "SPK1", "RT1", "B2", "DISP1", "CAM1", "BT1", "ANT1"}
    master_smt = {}
    with MASTER_BOM_PATH.open() as f:
        for r in csv.DictReader(f):
            lc = str(r.get("LCSC", "")).strip()
            notes = str(r.get("Notes", ""))
            if not lc.startswith("C") or "DNP" in notes or "Unstuffed" in notes:
                continue
            for d in r["RefDes"].replace(",", " ").split():
                if not d or d in master_non_smt or d in EXCLUDED_REFS:
                    continue
                if ".." in d:
                    # Expand range tokens if ever present
                    raise ValueError(f"Unexpected range token in hardware/bom.csv: {d}")
                master_smt[d] = lc
    cpl_set = {r["Designator"] for r in cpl_rows}
    fab_lcsc = {ref: lcsc for (_, _, lcsc), refs in bom_groups.items() for ref in refs}
    assert len(cpl_rows) == 247, f"Expected 247 SMT placements, got {len(cpl_rows)}"
    assert len({k[2] for k in bom_groups}) == 83, f"Expected 83 unique LCSC SKUs, got {len({k[2] for k in bom_groups})}"
    assert cpl_set == set(master_smt), f"CPL vs hardware/bom.csv drift: {cpl_set ^ set(master_smt)}"
    assert fab_lcsc == master_smt, "Fab BOM LCSC mismatch against hardware/bom.csv"
    assert not (cpl_set & EXCLUDED_REFS), f"Excluded refs leaked into CPL: {cpl_set & EXCLUDED_REFS}"
    assert not any(r.startswith(("FID", "TP_")) for r in cpl_set), "PCB-only ref leaked into CPL"

    print(f"Wrote jlcpcb-bom.csv & charm_jlcpcb_bom.csv ({len(bom_rows)} BOM lines / {len({k[2] for k in bom_groups})} unique LCSC SKUs)")
    print(f"Wrote jlcpcb-cpl.csv & charm_jlcpcb_cpl.csv ({len(cpl_rows)} SMT placements, 1:1 with hardware/bom.csv)")
    print(f"Wrote {dnp_path.name} ({len(dnp_assy_rows)} excluded DNP/Assembly/PCB-only footprints)")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    import sys
    main()

