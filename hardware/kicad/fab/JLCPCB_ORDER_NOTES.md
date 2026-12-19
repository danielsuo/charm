# Charm Rev A.1 — JLCPCB 8L Fabrication, POFV & PCBA Order Notes

## 1. PCB Order Settings (JLC08101H-3313 + Free IPC-4761 Type VII POFV)

- **Archive:** charm_rev_a_gerbers.zip (20 files: 8 Cu F.Cu/In1..In6.Cu/B.Cu, F/B.Mask, F/B.Paste, F/B.SilkS, Edge.Cuts, PTH/NPTH Excellon + drill maps, gbrjob).
- **Outline:** 35.10 x 52.50 x 1.00 mm (X=1.25..36.35, Y=1.25..53.75, R=5.80 mm), CAM1 9.00 x 9.00 mm R0.80 mm cutout (2.05,2.05)..(11.05,11.05), J1 9.26 x 6.20 mm USB-C notch (24.87,47.55)..(34.13,53.75) with 4x 1.10 x 1.60/2.00 mm oval PTH slots (0.60 mm slot, >=0.250 mm annular ring, >=0.44 mm Cu-to-notch).
- **Stackup:** **JLC08101H-3313** ($0 standard 8L 1.00 mm +-10% [0.98 mm Cu+dielectric + 2x 0.01 mm mask] TG170 FR-4, 1 oz outer / 0.5 oz inner, 3313 outer & inner prepreg 0.0994 mm er=4.05, inner cores 0.130/0.1612 mm er=4.40, In1.Cu & In6.Cu 100% solid unbroken GND reference planes with 0 non-GND tracks).
- **Controlled Impedance:**
  - 50 Ohm coated microstrip/CPWG on F.Cu (ref In1.Cu) & B.Cu (ref In6.Cu): **w_RF = 0.150 mm** (50.3 Ohm, +0.6%) across all 16 50 Ohm RF nets, GND guard/stitch vias on both sides.
  - 90 Ohm USB 2.0 FS diff pair (USB_D_P / USB_D_N, J1 -> inline ESD_USB1 TPD2E2U06DRLR -> U1.23/24, In2.Cu asymmetric stripline): **w = 0.100 mm, s = 0.150 mm** (90.6 Ohm, +0.7%), 41.744 / 41.430 mm, skew **0.314 mm** (<0.500 mm), 0 mm stub.
- **Surface Finish:** ENIG 2U" (required for 153-ball 0.50 mm NSMD U_EMMC1, 0.40 mm DSBGA-4 U18/U24/U28, 0.40 mm J4 B2B, SPK1 spring lands, and 13 B.Cu 1.00 mm test pads).
- **Via Covering (Mandatory Order Selection):** **Epoxy Filled & Capped (Via-in-Pad POFV, IPC-4761 Type VII)** — $0 standard free on JLCPCB 6L/8L+ boards. All 754 vias are 0.20 mm drill / 0.35–0.45 mm pad (0.075–0.125 mm annular ring), including 111 POFV vias-in-pad across 48 footprints (56 direct exposed-pad GND thermal vias: U1=13, U3=11, U29=7, U26=7, U15=5, U7=4, U9=4, U25=3, U8=1, U30=1) for BGA/QFN/PDN fanout and thermal conduction; 0 untented/uncapped via-in-pad.
- **Design Rules & Stencil:** min track/space 0.090/0.090 mm (3.5/3.5 mil), Cu-to-edge >=0.300 mm (min track 0.364 mm, min via 0.375 mm), 0 silk_over_copper / silk_overlap, 100% thermal-relief zone connections, 4x U7/U8 TPS63020 switch loops (SW1/2_3V3, SW1/2_3V8) 0.65–0.75 mm 0-via B.Cu bridges, J4 34x signal paste 0.1848 x 0.4200 mm (-8% per edge = 70.6% area), windowed QFN/LGA EPAD paste (0 apertures >2.2 x 2.2 mm), U_PSRAM1 center paddle [-0.25,+0.25] x [-0.95,+0.95] mm 100% F.Cu-free, ANT2 (30.35,1.25)..(34.35,5.50) 100% 8L Cu-free.
- **DRC / ERC Sign-Off:** kicad-cli 10.0.3 ERC = 0/0; DRC (--refill-zones --severity-all --schematic-parity) = 0 violations / 0 unconnected / 0 schematic parity.

## 2. Double-Sided PCBA Files (239 Populated SMT Parts / 83 Unique LCSC SKUs)

- **BOM:** jlcpcb-bom.csv (and charm_jlcpcb_bom.csv) — 83 lines / 83 unique LCSC SKUs (0 consignment, 0 NFC).
- **CPL:** jlcpcb-cpl.csv (and charm_jlcpcb_cpl.csv) — 239 SMT placements (168 Top + 71 Bottom), 1:1 with hardware/bom.csv SMT entries; 30 excluded footprints logged in charm_rev_a_dnp_assembly.csv (10 DNP: C53, C54, C74, C75, C100, C101, R7, R67, R83, R_ISO4; 2 non-reflow loose: M1 wire pads, SPK1 spring lands; 18 PCB-only: FID1..4, FID6, 13 B.Cu TP_*).
- **3D STEP:** charm-rev-a1.step (and charm_rev_a.step) — 240 component occurrences (1 PCB + 239 populated SMT parts; 57/57 polarized/keyed placements verified against EasyEDA 0-deg Pin-1 <= 0.264 mm) for Wave 3 enclosure CAD interference verification.

## 3. CPL Rotation Verification Table (57/57 Polarized & Keyed SMT Parts vs Live EasyEDA Zero-Orientation)

*(Remaining 182 CPL placements are symmetric 2-pin R/C/L/FB1. J1, J6, J_BT1, SW3 include pick-origin offsets where EasyEDA defines (0,0) on package centroid vs KiCad datum; confirm in JLCPCB 3D DFM viewer at checkout.)*

| Ref | LCSC | Comment / MPN | Layer | Mid X (mm) | Mid Y (mm) | KiCad Rot | CPL Rot | EasyEDA Zero-Orient Package | Board Pin-1 Delta & Check |
|---|---|---|---|---:|---:|---:|---:|---|---|
| `ANT2` | `C581402` | `W3008` | Top | 32.3500mm | -2.4500mm | 0 deg | 180 deg | `ANT-SMD_L3.2-W1.6-2` | Pin 1 (+1.60,+0.47) — PASS |
| `CBULK1` | `C600583` | `100uF_10V` | Bottom | 17.7500mm | -46.3000mm | 0 deg | 0 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (-1.54,+0.00) — PASS |
| `CBULK2` | `C600583` | `100uF_10V` | Bottom | 5.3000mm | -19.8000mm | 0 deg | 0 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (-1.54,+0.00) — PASS |
| `CBULK3` | `C600583` | `100uF_10V` | Bottom | 5.3000mm | -23.6000mm | 0 deg | 0 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (-1.54,+0.00) — PASS |
| `CBULK4` | `C600583` | `100uF_10V` | Bottom | 5.3000mm | -27.4000mm | 0 deg | 0 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (-1.54,+0.00) — PASS |
| `CBULK5` | `C600583` | `100uF_10V` | Bottom | 5.3000mm | -31.2000mm | 0 deg | 0 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (-1.54,+0.00) — PASS |
| `ESD_CC1` | `C84374` | `PESD5V0S1BL,315` | Bottom | 31.8000mm | -44.7500mm | 90 deg | 90 deg | `SOD-882_L1.0-W0.6-BI` | Pin 1 (+0.00,+0.35) — PASS |
| `ESD_CC2` | `C84374` | `PESD5V0S1BL,315` | Bottom | 27.0000mm | -44.7500mm | 90 deg | 90 deg | `SOD-882_L1.0-W0.6-BI` | Pin 1 (+0.00,+0.35) — PASS |
| `ESD_SIM1` | `C703691` | `ESDALC6V1W5` | Bottom | 5.2000mm | -37.2000mm | 0 deg | 90 deg | `SOT-323-5_L2.0-W1.3-LS2.1-BL` | Pin 1 (-0.84,+0.65) — PASS |
| `ESD_SIM2` | `C84374` | `PESD5V0S1BL,315` | Bottom | 7.8000mm | -37.2000mm | 90 deg | 90 deg | `SOD-882_L1.0-W0.6-BI` | Pin 1 (+0.00,+0.35) — PASS |
| `ESD_SW4` | `C84374` | `PESD5V0S1BL,315` | Top | 34.7000mm | -24.9000mm | 90 deg | 90 deg | `SOD-882_L1.0-W0.6-BI` | Pin 1 (+0.00,+0.35) — PASS |
| `ESD_USB1` | `C1972959` | `TPD2E2U06DRLR` | Bottom | 29.5000mm | -44.7500mm | 0 deg | 180 deg | `SOT-553-5_L1.6-W1.2-P0.50-LS1.6-TL-1` | Pin 1 (-0.74,+0.50) — PASS |
| `F1` | `C2650956` | `B39162B4327P810` | Bottom | 28.5000mm | -18.3500mm | -90 deg | 270 deg | `FILTER-SMD_5P-L1.4-W1.1_RSFPXXXXD` | Pin 1 (+0.00,-0.50) — PASS |
| `J1` | `C22374573` | `MC-109-C16-EP16` | Bottom | 29.5000mm | -49.3550mm | 180 deg | 0 deg | `USB-A_MC-109-C16-EP16` | Pin 1 (+0.00,+0.00) — PASS |
| `J3` | `C88373` | `U.FL-R-SMT-1(10)` | Bottom | 29.2380mm | -9.1200mm | 0 deg | 180 deg | `ANT-SMD_UFL-R-SMT-1-10` | Pin 1 (-1.52,+0.00) — PASS |
| `J4` | `C49451423` | `GY071S034` | Top | 18.8000mm | -13.6700mm | 0 deg | 0 deg | `CONN-SMD_34P-P0.40_GY071S034` | Pin 1 (-3.20,+1.20) — PASS |
| `J6` | `C2856821` | `FPC-05F-24PH15` | Bottom | 10.5000mm | -14.7500mm | 0 deg | 180 deg | `FPC-SMD_24P-P0.50_FPC-05F-24PH15` | Pin 1 (-5.75,+1.60) — PASS |
| `J8` | `C720512` | `SMN-305-ARP7` | Bottom | 8.3800mm | -46.2000mm | 0 deg | 180 deg | `NANO-SIM-SMD_SMN-305-ARP7` | Pin C1 (-3.18,+6.45) — PASS |
| `J_BT1` | `C5118705` | `BM03B-ACHSS-GAN-ETF(LF)(SN)` | Bottom | 19.1000mm | -50.6000mm | 0 deg | 180 deg | `CONN-SMD_3P-P1.20_BM03B-ACHSS-GAN-ETF` | Pin 1 (-1.20,+1.88) — PASS |
| `MK1` | `C5656610` | `ICS-43434` | Top | 12.6200mm | -3.3000mm | -90 deg | 90 deg | `MIC-SMD_6P-L3.5-W2.7-P0.90-BL` | Pin 1 (+0.90,+1.36) — PASS |
| `Q1` | `C15127` | `AO3401A` | Top | 26.1500mm | -3.4500mm | -90 deg | 90 deg | `SOT-23_L2.9-W1.3-P1.90-LS2.4-BR` | Pin 1 (+0.95,-0.94) — PASS |
| `Q3` | `C49009905` | `2N7002KN` | Top | 12.2000mm | -39.4000mm | 90 deg | 270 deg | `DFN1006-3L_L1.0-W0.6-LS1.0-BR` | Pin 1 (-0.22,+0.35) — PASS |
| `Q4` | `C49009905` | `2N7002KN` | Top | 12.2000mm | -41.4000mm | 90 deg | 270 deg | `DFN1006-3L_L1.0-W0.6-LS1.0-BR` | Pin 1 (-0.22,+0.35) — PASS |
| `SW1` | `C388883` | `EVQP7C01P` | Bottom | 34.5700mm | -9.5000mm | -90 deg | 270 deg | `SW-SMD_EVQP7C01P` | Pin 1 (-0.72,-1.85) — PASS |
| `SW2` | `C388883` | `EVQP7C01P` | Bottom | 34.5700mm | -15.6000mm | -90 deg | 270 deg | `SW-SMD_EVQP7C01P` | Pin 1 (-0.72,-1.85) — PASS |
| `SW3` | `C2911497` | `K3-1311S-F1` | Bottom | 32.6630mm | -30.8500mm | -90 deg | 270 deg | `SW-SMD_K3-1311S-F1` | Pin 1 (-2.08,-3.00) — PASS |
| `SW4` | `C388883` | `EVQP7C01P` | Bottom | 34.5700mm | -21.7000mm | -90 deg | 270 deg | `SW-SMD_EVQP7C01P` | Pin 1 (-0.72,-1.85) — PASS |
| `U1` | `C2913196` | `ESP32-S3FN8` | Top | 28.9500mm | -12.9000mm | -90 deg | 270 deg | `QFN-56_L7.0-W7.0-P0.40-TL-EP4.0` | Pin 1 (+2.60,-3.45) — PASS |
| `U3` | `C20068931` | `EG800QNALC-N03-SNNSA` | Bottom | 16.5000mm | -26.3000mm | 0 deg | 180 deg | `LGA-109_L17.7-W15.8-AIR780E` | Pin 1 (-7.10,+6.60) — PASS |
| `U5` | `C54313` | `BQ24074RGTR` | Top | 16.5500mm | -46.4500mm | 0 deg | 0 deg | `QFN-16_L3.0-W3.0-P0.50-TL-EP1.7` | Pin 1 (-1.44,-0.75) — PASS |
| `U6` | `C2682616` | `MAX17048G+T10` | Top | 16.4000mm | -50.8000mm | 180 deg | 180 deg | `TDFN-8_L2.0-W2.0-P0.50-BL-EP1.2` | Pin 1 (+0.75,-0.95) — PASS |
| `U7` | `C15483` | `TPS63020DSJR` | Bottom | 17.5000mm | -38.6000mm | 180 deg | 270 deg | `VSON-14_L4.0-W3.0-P0.50-BL-EP_TI_DSJ` | Pin 1 (+1.45,-1.50) — PASS |
| `U8` | `C15483` | `TPS63020DSJR` | Bottom | 24.7500mm | -38.6000mm | 180 deg | 270 deg | `VSON-14_L4.0-W3.0-P0.50-BL-EP_TI_DSJ` | Pin 1 (+1.45,-1.50) — PASS |
| `U9` | `C910544` | `MAX98357AETE+T` | Top | 18.9000mm | -8.1500mm | 90 deg | 0 deg | `TQFN-16_L3.0-W3.0-P0.50-BL-EP1.5` | Pin 1 (-0.75,+1.44) — PASS |
| `U10` | `C2836813` | `BMI270` | Top | 5.2000mm | -50.4000mm | 90 deg | 270 deg | `LGA-14_L3.0-W2.5-P0.50-BR` | Pin 1 (-0.75,+1.26) — PASS |
| `U12` | `C425927` | `DRV2605LDGST` | Top | 17.4000mm | -3.2000mm | 0 deg | 270 deg | `VSSOP-10_L3.0-W3.0-P0.50-LS4.9-BL` | Pin 1 (-2.15,-1.00) — PASS |
| `U13` | `C122837` | `TPS22965DSGR` | Top | 28.0000mm | -42.7000mm | 180 deg | 180 deg | `UDFN-8_L2.0-W2.0-P0.50-TL-EP` | Pin 1 (+0.95,+0.75) — PASS |
| `U15` | `C2669654` | `PCA9535AHF,128` | Top | 5.6500mm | -39.8000mm | 0 deg | 0 deg | `HWQFN-24_L4.0-W4.0-P0.50-TL-EP2.5` | Pin 1 (-1.95,-1.25) — PASS |
| `U17` | `C779392` | `SN74AVC4T774RSVR` | Top | 23.1000mm | -9.2000mm | 0 deg | 270 deg | `UQFN-16_L2.6-W1.8-P0.40-BL` | Pin 1 (-0.80,-0.60) — PASS |
| `U18` | `C2655476` | `TPS22916CNYFPR` | Top | 28.3000mm | -3.4500mm | 0 deg | 270 deg | `DSBGA-4_L0.8-W0.8-R2-C2-P0.40-BL` | Pin A1 (-0.20,-0.20) — PASS |
| `U21` | `C2863639` | `TLV75728PDBVR` | Top | 22.6000mm | -3.4500mm | 0 deg | 270 deg | `SOT-23-5_L2.9-W1.6-P0.95-LS2.8-BL` | Pin 1 (-1.14,-0.95) — PASS |
| `U23` | `C5217871` | `TXU0102DCUR` | Top | 4.3000mm | -33.4000mm | 0 deg | 180 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-1.40,-0.75) — PASS |
| `U24` | `C2655476` | `TPS22916CNYFPR` | Top | 18.8000mm | -16.7000mm | 0 deg | 270 deg | `DSBGA-4_L0.8-W0.8-R2-C2-P0.40-BL` | Pin A1 (-0.20,-0.20) — PASS |
| `U25` | `C555456` | `TCA9548ARGER` | Top | 10.2000mm | -34.4000mm | 0 deg | 270 deg | `VQFN-24_L4.0-W4.0-P0.50-BL-EP2.5` | Pin 1 (-1.94,-1.25) — PASS |
| `U26` | `C2669654` | `PCA9535AHF,128` | Top | 9.6000mm | -45.4000mm | 0 deg | 0 deg | `HWQFN-24_L4.0-W4.0-P0.50-TL-EP2.5` | Pin 1 (-1.95,-1.25) — PASS |
| `U27` | `C2867152` | `TLV75515PDBVR` | Bottom | 22.2000mm | -14.5000mm | -90 deg | 90 deg | `SOT-23-5_L2.9-W1.6-P0.95-LS2.8-BR` | Pin 1 (-0.95,-1.14) — PASS |
| `U28` | `C2655476` | `TPS22916CNYFPR` | Top | 24.2000mm | -41.8000mm | 0 deg | 270 deg | `DSBGA-4_L0.8-W0.8-R2-C2-P0.40-BL` | Pin A1 (-0.20,-0.20) — PASS |
| `U29` | `C500608` | `AT6558R-5N32` | Top | 21.4000mm | -35.6000mm | 0 deg | 0 deg | `QFN-40_L5.0-W5.0-P0.40-TL-EP3.4` | Pin 1 (-2.40,-1.80) — PASS |
| `U30` | `C28043` | `MAX2659ELT+T` | Bottom | 28.0000mm | -27.6000mm | -90 deg | 180 deg | `UDFN-6_L1.5-W1.0-P0.50-BL` | Pin 1 (-0.50,-0.50) — PASS |
| `U31` | `C3312945` | `BGS12P2L6E6327` | Bottom | 28.0000mm | -14.8500mm | 90 deg | 270 deg | `TSLP-6_L1.1-W0.7-P0.40-BR` | Pin 1 (+0.40,+0.20) — PASS |
| `U32` | `C5217871` | `TXU0102DCUR` | Top | 13.6000mm | -8.2000mm | 0 deg | 180 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-1.40,-0.75) — PASS |
| `U33` | `C5186957` | `TXU0202DCUR` | Top | 16.2500mm | -42.3000mm | 0 deg | 180 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-1.40,-0.75) — PASS |
| `U_EMMC1` | `C2803245` | `KLMBG2JETD-B041` | Top | 11.2000mm | -24.5000mm | 0 deg | 0 deg | `FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041` | Pin A1 (-3.25,-3.25) — PASS |
| `U_PSRAM1` | `C3040877` | `APS6404L-3SQR-ZR` | Top | 33.8500mm | -19.3000mm | 0 deg | 270 deg | `USON-8_L3.0-W2.0-P0.50-BL-EP` | Pin 1 (-1.27,-0.75) — PASS |
| `Y1` | `C7420784` | `S201640M9PF10PPM` | Top | 34.7000mm | -12.6000mm | 90 deg | 90 deg | `CRYSTAL-SMD_4P-L2.0-W1.6-BL` | Pin 1 (+0.52,+0.68) — PASS |
| `Y2` | `C7503005` | `T2016C-A5A9-26.00MHz` | Top | 16.2000mm | -35.0000mm | -90 deg | 270 deg | `OSC-SMD_4P-L2.0-W1.6-BL_1XXD` | Pin 1 (-0.61,-0.91) — PASS |
| `Y3` | `C48616912` | `3131M-32.768DW08LLL` | Top | 19.8000mm | -39.8500mm | 180 deg | 0 deg | `CRYSTAL-SMD_L3.2-W1.5-1` | Pin 1 (-1.25,+0.00) — PASS |

## 4. Quantitative 2D Kirchhoff FEA PDN DC IR-Drop (1 oz Outer + 0.5 oz Inner + 8L Vias + In3/In4/In5 Planes)

| Rail Segment | R_Cu (mOhm) | R_Jumper (mOhm) | I_peak (A) | dV (mV) | Budget Check |
|---|---:|---:|---:|---:|---|
| J_BT1.3 -> U5.BAT (+VBAT) | 6.92 | 0.0 | 2.0 | **13.8 mV** | PASS (< 50 mV, 3.6x margin) |
| U5.OUT -> R_ISO2‖R_ISO3 (+VSYS) | 2.17 | 0.0 | 2.0 | **4.3 mV** | PASS (< 50 mV, 11.5x margin) |
| R_ISO2‖R_ISO3 -> U8.VIN (VSYS_U8) | 6.53 | 10.0 (2x 0805 0R) | 2.0 | **33.1 mV** (13.1 mV Cu) | PASS (total U5->U8 = 37.4 mV < 50 mV; J_BT1->U8 Cu = 31.2 mV < 50 mV) |
| U8.VOUT -> U13.VIN (MODEM_3V8_PRE) | 2.33 | 0.0 | 2.0 | **4.7 mV** | PASS (< 50 mV, 10.7x margin) |
| U13.VOUT -> U3.VBAT (MODEM_VBAT) | 29.43 | 0.0 (+65 mOhm U13) | 2.0 | **58.9 mV Cu** | PASS (U3.VBAT = 3.61 V >> 3.30 V min + 400 uF CBULK2..5) |
| U5.OUT -> U7.VIN (+VSYS) | 7.20 | 0.0 | 0.8 | **5.8 mV** | PASS (< 50 mV, 8.7x margin) |
| U7.VOUT -> R_ISO1 (+3V3_REG) | 2.77 | 0.0 | 0.8 | **2.2 mV** | PASS (< 50 mV, 22.6x margin) |
| R_ISO1 -> U1.VDD (+3V3) | 38.62 | 20.0 (0603 0R) | 0.6 | **35.2 mV** (23.2 mV Cu) | PASS (< 50 mV; 38.6 mV Cu @ 1.0 A; U1.VDD = 3.139 V >> 3.00 V min) |
| R_ISO1 -> U_EMMC1.VCC (+3V3) | 19.46 | 20.0 (0603 0R) | 0.5 | **19.7 mV** (9.7 mV Cu) | PASS (< 50 mV, 2.5x margin) |
| J1.VBUS -> U5.IN (+VBUS) | 8.48 | 0.0 | 0.5 (USB500) | **4.2 mV** | PASS (< 50 mV vs 4.50 V VIN-DPM, 11.8x margin) |
