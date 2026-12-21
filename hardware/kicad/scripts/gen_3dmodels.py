#!/usr/bin/env python3
"""Generate datasheet-dimensioned AP214 3D STEP package models for Charm Rev A.1 (all 49 SMT footprints).

Each model is authored in KiCad's local footprint 3D frame (mm, X right, Y up, Z=0 on landing copper
surface; KiCad mirrors Z below B.Cu automatically for bottom-side placements) so `kicad-cli pcb export
step --no-dnp --subst-models` and `kicad-cli pcb render` produce an exact, multi-solid populated 3D
assembly for Wave 3 enclosure B-Rep interference verification.
"""
from pathlib import Path
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color, Quantity_TOC_RGB
from OCP.STEPCAFControl import STEPCAFControl_Writer
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDataStd import TDataStd_Name
from OCP.TDocStd import TDocStd_Document
from OCP.XCAFApp import XCAFApp_Application
from OCP.XCAFDoc import XCAFDoc_ColorGen, XCAFDoc_DocumentTool
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

OUT_DIR = Path(__file__).resolve().parent.parent / "3dmodels"

# Palette (linear/sRGB 0..1)
C_IC     = (0.14, 0.15, 0.17)  # Matte epoxy IC package
C_SHIELD = (0.76, 0.78, 0.80)  # Nickel-silver RF shield / USB-C / SIM shell
C_GOLD   = (0.83, 0.68, 0.24)  # ENIG / gold-plated coax / crystal lid
C_CONN   = (0.88, 0.85, 0.78)  # Natural LCP connector housing
C_CONN_D = (0.20, 0.20, 0.22)  # Black LCP B2B / actuator
C_CAP    = (0.66, 0.46, 0.24)  # MLCC ceramic body
C_RES    = (0.18, 0.19, 0.22)  # Thick-film resistor body
C_IND    = (0.26, 0.27, 0.30)  # Molded power inductor
C_TANT   = (0.16, 0.16, 0.18)  # Kemet T520 polymer tantalum
C_ANT    = (0.92, 0.92, 0.90)  # Pulse W3008 white ceramic chip antenna

# footprint_name -> (wx, hy, hz, cx, cy, z0, rgb) in mm (exact datasheet + Wave 0 v5 §6.2 Z-stack)
MODELS = {
    # Tall mechanical / RF / connector anchors (verified 1:1 with kn-039084 v5 §6.2 & datasheets)
    "Quectel_EG800Q_LGA-109":                        (15.80, 17.70, 2.40,  0.000,  0.000,  0.00, C_SHIELD),
    "Hanbo_MC-109-C16-EP16":                         ( 8.94,  7.35, 3.16,  0.000, -3.340, -0.93, C_SHIELD),
    "CHIN-BAN_GY071S034_B2B-34P":                    ( 9.20,  2.96, 0.70,  0.000,  0.000,  0.00, C_CONN_D),
    "XUNPU_FPC-05F-24PH15":                          (15.80,  3.80, 1.50,  0.000, -0.115,  0.00, C_CONN),
    "XUNPU_SMN-305-ARP7":                            (11.20, 13.65, 1.40,  0.000, -0.075,  0.00, C_SHIELD),
    "JST_BM03B-ACHSS-GAN-ETF":                       ( 6.00,  4.30, 1.40,  0.000,  0.000,  0.00, C_CONN),
    "U.FL_Hirose_U.FL-R-SMT-1_Vertical":             ( 2.60,  2.60, 0.45,  0.000,  0.000,  0.00, C_CONN),
    "SW_SPST_EVQP7C":                                ( 3.50,  2.90, 1.35,  0.000,  0.000,  0.00, C_SHIELD),
    "K3-1311S-F1":                                   (10.50,  2.70, 1.40,  0.000,  0.000,  0.00, C_SHIELD),
    "PulseLarsen_W3008":                             ( 3.20,  1.60, 1.10,  0.000,  0.000,  0.00, C_ANT),
    "InvenSense_ICS-43434_LGA-6":                    ( 3.50,  2.65, 0.98,  0.000,  0.000,  0.00, C_SHIELD),
    # Power inductors & polymer tantalum bulk capacitors
    "CP_EIA-3528-21_Kemet-B":                        ( 3.50,  2.80, 2.10,  0.000,  0.000,  0.00, C_TANT),
    "YSMC0320H-1R5MB_3x3":                           ( 3.00,  3.00, 2.00,  0.000,  0.000,  0.00, C_IND),
    # Digital, RF, PMIC, audio & sensor ICs
    "QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias":   ( 7.00,  7.00, 0.85,  0.000,  0.000,  0.00, C_IC),
    "LFBGA-153_11.5x13mm_Layout14x14_P0.5mm":        (11.50, 13.00, 0.80,  0.000,  0.000,  0.00, C_IC),
    "APMemory_USON-8_3x2mm":                         ( 3.00,  2.00, 0.55,  0.000,  0.000,  0.00, C_IC),
    "QFN-40-1EP_5x5mm_P0.4mm_EP3.4x3.4mm":           ( 5.00,  5.00, 0.90,  0.000,  0.000,  0.00, C_IC),
    "VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm":          ( 3.00,  3.00, 1.00,  0.000,  0.000,  0.00, C_IC),
    "Maxim_MAX17048G_DFN-8":                         ( 2.00,  2.00, 0.80,  0.000,  0.000,  0.00, C_IC),
    "TI_TPS63020DSJR_VSON-14":                       ( 3.00,  4.00, 1.00,  0.000,  0.000,  0.00, C_IC),
    "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm":        ( 3.00,  3.00, 0.80,  0.000,  0.000,  0.00, C_IC),
    "Bosch_LGA-14_3x2.5mm_P0.5mm":                   ( 3.00,  2.50, 0.83,  0.000,  0.000,  0.00, C_IC),
    "TSSOP-10_3x3mm_P0.5mm":                         ( 3.00,  3.00, 1.10,  0.000,  0.000,  0.00, C_IC),
    "TI_TPS22965DSGR_UDFN-8":                        ( 2.00,  2.00, 0.80,  0.000,  0.000,  0.00, C_IC),
    "NXP_PCA9535AHF_HWQFN-24":                       ( 4.00,  4.00, 0.80,  0.000,  0.000,  0.00, C_IC),
    "TI_UQFN-16_1.8x2.6mm_P0.4mm":                   ( 1.80,  2.60, 0.55,  0.000,  0.000,  0.00, C_IC),
    "TI_TPS22916CNYFPR_DSBGA-4":                     ( 0.78,  0.78, 0.50,  0.000,  0.000,  0.00, C_IC),
    "SOT-23-5":                                      ( 1.60,  2.90, 1.15,  0.000,  0.000,  0.00, C_IC),
    "SOT-23":                                        ( 1.30,  2.90, 1.10,  0.000,  0.000,  0.00, C_IC),
    "SOT-353_SC-70-5":                               ( 1.25,  2.00, 1.10,  0.000,  0.000,  0.00, C_IC),
    "SOT-363_SC-70-6":                               ( 1.25,  2.00, 1.10,  0.000,  0.000,  0.00, C_IC),
    "Texas_R-PDSO-N5_DRL-5":                         ( 1.20,  1.60, 0.60,  0.000,  0.000,  0.00, C_IC),
    "VSSOP-8_2.3x2mm_P0.5mm":                        ( 2.00,  2.30, 0.90,  0.000,  0.000,  0.00, C_IC),
    "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias": (4.00, 4.00, 0.90,  0.000,  0.000,  0.00, C_IC),
    "Maxim_uDFN-6_1.5x1.0mm_P0.5mm":                 ( 1.00,  1.50, 0.75,  0.000,  0.000,  0.00, C_IC),
    "Infineon_TSLP-6-4_0.7x1.1mm":                   ( 0.70,  1.10, 0.40,  0.000,  0.000,  0.00, C_IC),
    "Qualcomm_B39162B4327P810_1.4x1.1mm":            ( 1.10,  1.40, 0.45,  0.000,  0.000,  0.00, C_GOLD),
    "D_SOD-882":                                     ( 1.00,  0.60, 0.50,  0.000,  0.000,  0.00, C_IC),
    "Diodes_DFN1006-3":                              ( 1.00,  0.60, 0.50,  0.000,  0.000,  0.00, C_IC),
    # Crystals & TCXO
    "Crystal_SMD_2016-4Pin_2.0x1.6mm":               ( 2.00,  1.60, 0.55,  0.000,  0.000,  0.00, C_GOLD),
    "DAPU_T2016C_2.0x1.6mm":                         ( 1.60,  2.00, 0.80,  0.000,  0.000,  0.00, C_GOLD),
    "Crystal_SMD_3215-2Pin_3.2x1.5mm":               ( 3.20,  1.50, 0.90,  0.000,  0.000,  0.00, C_GOLD),
    # SMD passives
    "C_0402_1005Metric":                             ( 1.00,  0.50, 0.50,  0.000,  0.000,  0.00, C_CAP),
    "C_0603_1608Metric":                             ( 1.60,  0.80, 0.80,  0.000,  0.000,  0.00, C_CAP),
    "C_0805_2012Metric":                             ( 2.00,  1.25, 1.25,  0.000,  0.000,  0.00, C_CAP),
    "R_0402_1005Metric":                             ( 1.00,  0.50, 0.35,  0.000,  0.000,  0.00, C_RES),
    "R_0603_1608Metric":                             ( 1.60,  0.80, 0.45,  0.000,  0.000,  0.00, C_RES),
    "R_0805_2012Metric":                             ( 2.00,  1.25, 0.55,  0.000,  0.000,  0.00, C_RES),
    "L_0402_1005Metric":                             ( 1.00,  0.50, 0.50,  0.000,  0.000,  0.00, C_IND),
    "L_0603_1608Metric":                             ( 1.60,  0.80, 0.80,  0.000,  0.000,  0.00, C_IND),
}


def write_step(name: str, spec: tuple) -> None:
    wx, hy, hz, cx, cy, z0, rgb = spec
    app = XCAFApp_Application.GetApplication_s()
    doc = TDocStd_Document(TCollection_ExtendedString("MDTV-XCAF"))
    app.NewDocument(TCollection_ExtendedString("MDTV-XCAF"), doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

    def add_shape(shape, color, label_name):
        lbl = st.AddShape(shape, False)
        TDataStd_Name.Set_s(lbl, TCollection_ExtendedString(label_name))
        ct.SetColor(lbl, Quantity_Color(*color, Quantity_TOC_RGB), XCAFDoc_ColorGen)

    p1 = gp_Pnt(cx - 0.5 * wx, cy - 0.5 * hy, z0)
    p2 = gp_Pnt(cx + 0.5 * wx, cy + 0.5 * hy, z0 + hz)
    add_shape(BRepPrimAPI_MakeBox(p1, p2).Shape(), rgb, name)

    # Secondary sub-features for coax receptacle & side-actuated switches (exact total height)
    if name == "U.FL_Hirose_U.FL-R-SMT-1_Vertical":
        ax = gp_Ax2(gp_Pnt(0.0, 0.0, 0.45), gp_Dir(0.0, 0.0, 1.0))
        add_shape(BRepPrimAPI_MakeCylinder(ax, 1.00, 0.80).Shape(), C_GOLD, f"{name}_coax")
    elif name == "SW_SPST_EVQP7C":
        add_shape(BRepPrimAPI_MakeBox(gp_Pnt(-0.85, -2.05, 0.25), gp_Pnt(0.85, -1.45, 1.10)).Shape(), C_CONN_D, f"{name}_stem")
    elif name == "K3-1311S-F1":
        add_shape(BRepPrimAPI_MakeBox(gp_Pnt(-0.65, -2.85, 0.20), gp_Pnt(0.65, -1.35, 1.20)).Shape(), C_CONN_D, f"{name}_knob")

    writer = STEPCAFControl_Writer()
    writer.SetColorMode(True)
    writer.SetNameMode(True)
    assert writer.Transfer(doc), f"Transfer failed for {name}"
    out_path = OUT_DIR / f"{name}.step"
    assert writer.Write(str(out_path)) == IFSelect_RetDone, f"Write failed for {name}"


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, spec in sorted(MODELS.items()):
        write_step(name, spec)
    print(f"Generated {len(MODELS)} AP214 3D STEP models in {OUT_DIR}")


if __name__ == "__main__":
    main()
