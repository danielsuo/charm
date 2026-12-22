# Charm Rev A.1d — JLCPCB 8L Fabrication, POFV & PCBA Order Notes

## 1. PCB Order Settings (JLC08101H-3313 + Free IPC-4761 Type VII POFV)

- **Archive:** charm_rev_a_gerbers.zip (20 files: 8 Cu F.Cu/In1..In6.Cu/B.Cu, F/B.Mask, F/B.Paste, F/B.SilkS, Edge.Cuts, PTH/NPTH Excellon + drill maps, gbrjob).
- **Outline:** 35.10 x 52.50 x 1.00 mm (X=1.25..36.35, Y=1.25..53.75, R=1.00 mm PCB corner radius inside R=3.20 mm 37.60 x 55.00 mm shell), CAM1 9.00 x 9.00 mm R0.80 mm cutout (2.05,2.05)..(11.05,11.05), J1 9.26 x 6.20 mm USB-C notch (24.87,47.55)..(34.13,53.75) with 4x 1.10 x 1.60/2.00 mm oval PTH slots (0.60 mm slot, >=0.250 mm annular ring, >=0.44 mm Cu-to-notch).
- **Stackup:** **JLC08101H-3313** ($0 standard 8L 1.00 mm +-10% [0.98 mm Cu+dielectric + 2x 0.01 mm mask] TG170 FR-4, 1 oz outer / 0.5 oz inner, 3313 outer & inner prepreg 0.0994 mm er=4.05, inner cores 0.130/0.1612 mm er=4.40, In1.Cu & In6.Cu 100% solid unbroken GND reference planes with 0 non-GND tracks).
- **Controlled Impedance:**
  - 50 Ohm coated microstrip/CPWG on F.Cu (ref In1.Cu) & B.Cu (ref In6.Cu): **w_RF = 0.150 mm** (50.3 Ohm, +0.6%) across all 16 50 Ohm RF nets with 100.0% continuous unbroken In1.Cu/In6.Cu reference plane outside the ANT2 keepout and GND guard/stitch vias on both sides (including 5x GND stitch vias in the 2.00 mm ANT2 east ground wall X=34.35..36.00; Rev A.1b pulls `XTAL_P_FLT` >= 1.55 mm clear of `RF_2G4_MCU`).
  - 90 Ohm USB 2.0 FS diff pair (`USB_D_P` / `USB_D_N`, `J1` -> inline `ESD_USB1` `TPD2E2U06DRLR` -> **`U1.26` (`USB_D_P`) / `U1.25` (`USB_D_N`)**, `In2.Cu` asymmetric stripline referenced primarily to the solid unbroken `In1.Cu` GND plane, with `In3.Cu` carrying decoupled `+3V3`/`MODEM_3V8_PRE` planes and `In3.Cu:GNSS_UART_TX` relocated east to `x = 30.300 mm` [>= 0.790 mm clear of `USB_D_N`, >= 1.055 mm clear of `USB_D_P`, single 90° orthogonal crossing at `y = 32.850 mm`]): **w = 0.100 mm, s = 0.165 mm** (actual routed edge-to-edge gap; ~89–90 Ohm, well within 90 Ohm +-10%), true endpoint-to-endpoint matched on **both** USB-C orientations — **A-arm `J1.A6/A7 -> U1.26/25` = `37.527 / 37.545 mm` (`Δ = 0.018 mm`)** and **B-arm `J1.B6/B7 -> U1.26/25` = `37.892 / 37.897 mm` (`Δ = 0.006 mm`)** (both `<< 0.500 mm`).
- **Surface Finish & Solder Mask Openings:** ENIG 2U" (required for 153-ball 0.50 mm NSMD `U_EMMC1`, 0.40 mm DSBGA-4 `U18`/`U24`/`U28`, 0.40 mm `J4` B2B, `SPK1` spring lands, and 13 B.Cu 1.00 mm test pads). **MANDATORY JLCPCB CAM INSTRUCTION (Zero Additive Mask Expansion on `U18`/`U24`/`U28`):** `charm-F_Mask.gts` already embeds `+0.030 mm` local solder-mask margin on `U18`/`U24`/`U28` (`0.280 mm` NSMD openings on `0.220 mm` 0.40 mm-pitch DSBGA-4 pads, yielding a `0.120 mm` green LPI solder-mask web); instruct JLCPCB CAM to apply **`0.00 mm` additive solder-mask expansion on `U18`/`U24`/`U28`** (do NOT swell `F_Mask` openings further, preserving the full `0.120 mm` dam). All other pads are exported at 1:1 (`0.00 mm` KiCad clearance) for standard JLCPCB CAM LPI swell while preserving `>= 0.08 mm` green solder-mask dams on `0.40 mm` `J4` and `0.50 mm` `U_EMMC1`.
- **Via Covering (Mandatory Order Selection):** **Epoxy Filled & Capped (Via-in-Pad POFV, IPC-4761 Type VII)** — $0 standard free on JLCPCB 6L/8L+ boards. All **991 vias** (`225` GND) are **0.20 mm drill / 0.35–0.40 mm pad** (`0.075–0.100 mm` annular ring), including Rev A.1b + **Rev A.1d** parallel PDN vias/bridges eliminating **all** topological single-barrel PDN via cuts across `+VBAT` (parallel `In5.Cu` bridges `(18.667,47.867)->(18.590,51.430)` & `(20.400,47.333)->(20.300,51.300)` closing `(16.067,49.267)`), `MODEM_3V8_PRE` (parallel POFV via `(30.800,43.300)` closing `(31.400,41.600)`), and `MODEM_VBAT` (`C19.1` in-pad POFV via `(11.950,36.550)` & `CBULK2.1` in-pad POFV via `(3.700,20.200)` + `In4.Cu` parallel feeder closing `(8.533,37.200)` and `(4.800,32.133)` — verified by programmatic single-via-deletion `kicad-cli pcb drc` on scratch copies: 11/11 `rc=0`, `0` unconnected items, `0` high-current cuts across all 57 PDN vias), Rev A.1c local GND POFV vias closing the `C9.2/C10.2/C13.2` `B.Cu` GND island (`(21.28, 41.12)` @ `0.52/0.74 mm` from `C9.2/C10.2` and in-pad `(20.15, 39.38)` @ `0.43 mm` from `C13.2`) plus direct GND POFV vias on `C14.2` (`0.43 mm`), `C15.2` (`0.39 mm`), `CBULK3.2` (`0.56 mm`), and `C45.2` (`0.14 mm`) (all switching-regulator & bulk caps `<= 0.91 mm` to a GND via), multi-plane `+3V3` PDN stitch vias (80 µm 8L 2D Laplace PDN solver: `0 _pdn_errs`, `+VBAT 7.62 mΩ`, `VSYS_U8 4.05 mΩ`, `MODEM_3V8_PRE 4.26 mΩ`, `MODEM_VBAT 23.04 mΩ`, `CBULK1..5 17.79 mΩ`, `+3V3_REG 9.83 mΩ`, `+3V3->U1/eMMC/U9 24.45/14.21/23.71 mΩ`), and center-in-pad POFV thermal/return vias under `U3` (16), `U1` (13), `U26`, `U29`, `U15`, `U5` (5), `U7` (4), `U8` (4), `U9` (4), `U25`, `U30`; 0 untented/uncapped via-in-pad.
- **Design Rules & Stencil:** min track/space 0.090/0.090 mm (3.5/3.5 mil), Cu-to-edge >=0.350 mm across all 8 layers (gate >=0.300 mm), 0 silk_over_copper / silk_overlap, 0 unconnected copper islands (`ISLAND_REMOVAL_MODE_ALWAYS` on all copper zones), thermal-relief spokes on all 0402/0603 F.Cu/B.Cu zone pads, 4x `U7`/`U8` TPS63020 switch loops 0.65–0.75 mm 0-via B.Cu bridges + local `C13` `10 µF` input cap `1.21 mm` from `U8.10` (`1.36 mm` to `U8.11`), direct 0-via `F.Cu` `Y3` 32.768 kHz routing (`GNSS_RTC_O = 3.76 mm`, `GNSS_RTC_I = 9.93 mm`, clear of `U7`/`U8` switch nodes), `J4` 34x signal paste `0.1848 x 0.4200 mm` (-8% per edge = 70.6% area), windowed QFN/LGA EPAD paste (0 apertures >2.2 x 2.2 mm), `U_PSRAM1` center paddle `[-0.25,+0.25] x [-0.95,+0.95] mm` 100% F.Cu-free, `ANT2` W3008 radiating aperture `(30.35,1.25)..(34.35,5.50)` 100% 8L Cu/zone/track-free.
- **DRC / ERC Sign-Off:** kicad-cli 10.0.3 ERC = 0/0; DRC (`--severity-all --schematic-parity --exit-code-violations` **without** `--refill-zones` on persisted on-disk zone fills, AND with `--refill-zones`) = 0 violations / 0 unconnected / 0 schematic parity; all 15 exported Gerber layers + `charm_rev_a_gerbers.zip` verified byte-identical to fresh export from saved `charm.kicad_pcb`.

## 2. Double-Sided PCBA Files (247 Populated SMT Parts / 83 Unique LCSC SKUs)

- **BOM:** jlcpcb-bom.csv (and charm_jlcpcb_bom.csv) — **83 lines / 83 unique LCSC SKUs** (0 consignment, 0 NFC; Rev A.1b adds `U34` `TXU0101DCKR` `C5217868`, `U35` `TXU0102DCUR` `C5217871`, `FB2` `C85812`, `C102..C105` `C307331`, `R86` `C25741`, and consolidates `R4` from `3.3k` `C25890` -> `5.1k` `C25905` for Slim Option B `LP402535-PCM`, net 0 SKU delta).
- **CPL:** jlcpcb-cpl.csv (and charm_jlcpcb_cpl.csv) — **247 SMT placements (176 Top + 71 Bottom)**, 1:1 with `hardware/bom.csv` SMT entries; 30 excluded footprints logged in `charm_rev_a_dnp_assembly.csv` (10 DNP: `C53`, `C54`, `C74`, `C75`, `C100`, `C101`, `R7`, `R67`, `R83`, `R_ISO4`; 2 non-reflow loose: `M1` wire pads, `SPK1` spring lands; 18 PCB-only: `FID1..4`, `FID6`, 13 B.Cu `TP_*`).
- **3D STEP (Wave 3 Mechanical Handoff):** `charm-rev-a1.step` (and `charm_rev_a.step`) — 248 component occurrences (1 PCB + 247 populated SMT parts; 59/59 polarized/keyed placements verified against EasyEDA 0-deg Pin-1; 0 `ENC-01` front-shelf, `ENC-02` rear-hold-down, or `DISP1` rear-boss collisions). Key Wave 3 interface notes: `SW3` (`K3-1311S-F1`, B.Cu `(33.70, 30.85, -90 deg)`) body `X=[32.35,35.05], Y=[25.60,36.10], H=1.40 mm` with outward `+X` actuator knob `X=[35.05,36.55], Y=[30.20,31.50]`; `J1` (`MC-109-C16-EP16`) tongue `Y=53.91`; `J_BT1` (`BM03B-ACHSS-GAN-ETF`) `H=1.40 mm`; `U5` (`BQ24074RGTR`) `H=1.00 mm`; `J8` (`SMN-305-ARP7` Nano-SIM) at B.Cu `(8.38, 46.20)`.

## 3. CPL Rotation Verification Table (59/59 Polarized & Keyed SMT Parts vs Live EasyEDA Zero-Orientation)

*(Remaining 188 CPL placements are symmetric 2-pin R/C/L/FB1/FB2. J1, J3, J6, SW3 include pick-origin offsets where EasyEDA defines (0,0) on package centroid vs KiCad datum; confirm in JLCPCB 3D DFM viewer at checkout.)*

| Ref | LCSC | Comment / MPN | Layer | Mid X (mm) | Mid Y (mm) | KiCad Rot | CPL Rot | EasyEDA Zero-Orient Package | Board Pin-1 Delta & Check |
|---|---|---|---|---:|---:|---:|---:|---|---|
| `ANT2` | `C581402` | `W3008` | Top | 32.3500mm | -2.4500mm | 0 deg | 180 deg | `ANT-SMD_L3.2-W1.6-2` | Pin 1 (+1.60,+0.47) — PASS |
| `CBULK1` | `C600583` | `100uF_10V` | Bottom | 17.7500mm | -46.3000mm | 180 deg | 180 deg | `CAP-SMD_L3.5-W2.8` | Pin 1 (+1.54,+0.00) — PASS |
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
| `U28` | `C2655476` | `TPS22916CNYFPR` | Top | 31.7500mm | -44.0000mm | 0 deg | 270 deg | `DSBGA-4_L0.8-W0.8-R2-C2-P0.40-BL` | Pin A1 (-0.20,-0.20) — PASS |
| `U29` | `C500608` | `AT6558R-5N32` | Top | 21.4000mm | -35.6000mm | 0 deg | 0 deg | `QFN-40_L5.0-W5.0-P0.40-TL-EP3.4` | Pin 1 (-2.40,-1.80) — PASS |
| `U30` | `C28043` | `MAX2659ELT+T` | Bottom | 28.0000mm | -27.6000mm | -90 deg | 180 deg | `UDFN-6_L1.5-W1.0-P0.50-BL` | Pin 1 (-0.50,-0.50) — PASS |
| `U31` | `C3312945` | `BGS12P2L6E6327` | Bottom | 28.0000mm | -14.8500mm | 90 deg | 270 deg | `TSLP-6_L1.1-W0.7-P0.40-BR` | Pin 1 (+0.40,+0.20) — PASS |
| `U32` | `C5217871` | `TXU0102DCUR` | Top | 13.6000mm | -8.2000mm | 0 deg | 180 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-1.40,-0.75) — PASS |
| `U33` | `C5186957` | `TXU0202DCUR` | Top | 16.2500mm | -42.3000mm | 0 deg | 180 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-1.40,-0.75) — PASS |
| `U34` | `C5217868` | `TXU0101DCKR` | Top | 30.4000mm | -33.4000mm | 90 deg | 0 deg | `SOT-363_L2.1-W1.3-P0.65-LS2.1-BL` | Pin 1 (-0.65,+0.84) — PASS |
| `U35` | `C5217871` | `TXU0102DCUR` | Top | 3.7000mm | -17.4000mm | 90 deg | 270 deg | `VSSOP-8_L2.3-W2.0-P0.50-LS3.1-BR` | Pin 1 (-0.75,+1.40) — PASS |
| `U_EMMC1` | `C2803245` | `KLMBG2JETD-B041` | Top | 11.2000mm | -24.5000mm | 0 deg | 0 deg | `FBGA-153_L13.0-W11.5-P0.50_KLMAG1JETD-B041` | Pin A1 (-3.25,-3.25) — PASS |
| `U_PSRAM1` | `C3040877` | `APS6404L-3SQR-ZR` | Top | 33.8500mm | -19.3000mm | 0 deg | 270 deg | `USON-8_L3.0-W2.0-P0.50-BL-EP` | Pin 1 (-1.27,-0.75) — PASS |
| `Y1` | `C7420784` | `S201640M9PF10PPM` | Top | 34.7000mm | -12.6000mm | 90 deg | 90 deg | `CRYSTAL-SMD_4P-L2.0-W1.6-BL` | Pin 1 (+0.52,+0.68) — PASS |
| `Y2` | `C7503005` | `T2016C-A5A9-26.00MHz` | Top | 16.2000mm | -35.0000mm | -90 deg | 270 deg | `OSC-SMD_4P-L2.0-W1.6-BL_1XXD` | Pin 1 (-0.61,-0.91) — PASS |
| `Y3` | `C48616912` | `3131M-32.768DW08LLL` | Top | 19.8000mm | -39.8500mm | 180 deg | 0 deg | `CRYSTAL-SMD_L3.2-W1.5-1` | Pin 1 (-1.25,+0.00) — PASS |

## 4. Quantitative 8-Layer Gerber-Copper 2D Finite-Volume Laplace PDN DC IR-Drop

*(Exact 2D finite-volume sheet-resistance solve at `h = 80 um` over physical filled-zone polygons, exact-width tracks, via annular pads, and unbloated SMD pad interiors: 1 oz F.Cu/B.Cu `0.493 mOhm/sq`, 0.5 oz In1..In6.Cu `0.986 mOhm/sq`, 8-layer `0.20 mm` drill / `18 um` Cu plated-via barrels `1.675 mOhm/mm`, Jacobi-PCG `tol = 1e-11`, Kirchhoff flux conservation `|I_src - I_snk| / I <= 1.2e-8`. Every high-current rail passes `< 50.0 mV @ 2.0 A`, and `+3V3` passes `< 15 mV` Cu / `< 33 mV` total incl. `R_ISO1` at `0.6 A`.)*

| Rail / Combined Copper Chain | R_Cu (mOhm) | R_Jumper / Switch (mOhm) | dV_Cu @ 2.0 A (mV) | dV @ Operating I_peak | Budget Check |
|---|---:|---:|---:|---:|---|
| `J_BT1.3 -> U5.2/3` (`+VBAT`) | 7.62 | 0.0 | **15.2 mV** | 15.2 mV @ 2.0 A | PASS (< 50 mV, 3.3x margin; R_Cu <= 10 mOhm) |
| `J1.A4B9/B4A9 -> U5.13` (`+VBUS`) | 21.24 | 0.0 | **42.5 mV** | 10.6 mV @ 0.5 A (USB500) | PASS (< 50 mV @ 2.0 A; 4.7x margin @ USB500 vs 4.50 V VIN-DPM) |
| `U5.10/11 -> R_ISO2‖R_ISO3.1` (`+VSYS`) | 2.75 | 0.0 | **5.5 mV** | 5.5 mV @ 2.0 A | PASS (< 50 mV, 9.1x margin) |
| `R_ISO2‖R_ISO3.2 -> U8.10/11` (`VSYS_U8`) | 4.05 | 10.0 (2x 0805 0R) | **8.1 mV** | 28.1 mV total @ 2.0 A | PASS (**U5->U8 Cu = 6.80 mOhm / 13.6 mV**, total w/ 2x0R = **33.6 mV** < 50 mV; J_BT1->U8 Cu = 14.42 mOhm / 28.8 mV) |
| `U8.4/5 -> U13.1/2` (`MODEM_3V8_PRE`) | 4.26 | 0.0 | **8.5 mV** | 8.5 mV @ 2.0 A | PASS (< 50 mV, 5.9x margin) |
| `U13.7/8 -> U3.42/43` (`MODEM_VBAT`) | 23.04 | 0.0 (+35 typ / 65 max U13) | **46.1 mV** | 46.1 mV Cu @ 2.0 A | PASS (< 50 mV; U8->U13->U3 Cu = 27.30 mOhm / 54.6 mV, total w/ U13 = 124.6 mV typ / 184.6 mV max -> **U3.VBAT = 3.675 V typ / 3.615 V min >> 3.30 V**) |
| `CBULK1..5.1 -> U3.42/43` (`MODEM_VBAT` 500 uF) | 17.79 | 0.0 | **35.6 mV** | 35.6 mV @ 2.0 A | PASS (< 50 mV across 500 uF bulk bank; **CBULK1.1 alone = 24.71 mOhm / 49.4 mV < 50 mV** + local MLCCs C17/C18 at U3.42/43) |
| `U5.10/11 -> U7.10/11` (`+VSYS`) | 13.59 | 0.0 | **27.2 mV** | 10.9 mV @ 0.8 A | PASS (< 50 mV, 1.8x @ 2.0 A / 4.6x @ 0.8 A) |
| `U7.4/5 -> R_ISO1.1` (`+3V3_REG`) | 9.83 | 0.0 | **19.7 mV** | 7.9 mV @ 0.8 A | PASS (< 50 mV, 2.5x @ 2.0 A / 6.4x @ 0.8 A) |
| `R_ISO1.2 -> U1.2/3/20/46/55/56` (`+3V3`) | 24.45 | 20.0 (0603 0R) | **48.9 mV** | 26.7 mV total (14.7 mV Cu) @ 0.6 A | PASS (< 50 mV even @ 2.0 A; U7->R_ISO1->U1 total = **32.6 mV** @ 0.6 A < 35 mV, 0 chokes) |
| `R_ISO1.2 -> U_EMMC1.E6/F5/J10/K9` (`+3V3`) | 14.21 | 20.0 (0603 0R) | **28.4 mV** | 17.1 mV total (7.1 mV Cu) @ 0.5 A | PASS (< 50 mV even @ 2.0 A; U7->R_ISO1->U_EMMC1 Cu = 24.04 mOhm / 48.1 mV @ 2.0 A, total = **26.4 mV** @ 0.6 A < 30 mV) |
| `R_ISO1.2 -> U9.7/8` (`+3V3` MAX98357A) | 23.71 | 20.0 (0603 0R) | **47.4 mV** | 26.2 mV total (14.2 mV Cu) @ 0.6 A | PASS (U7->R_ISO1->U9 total = **32.1 mV** [20.1 mV Cu] @ 0.6 A peak class-D < 35 mV, 0 chokes) |

---

## 5. Pre-Order Checkout Controls, Live Stock Watch & Bring-Up Addendum

### 5.1 Mandatory Standard Double-Sided PCBA Checkout Controls (`F-01`)
- **PCBA Service Tier & Fab Rules:** **Standard PCBA — Both Sides (Top + Bottom)** on **8L `JLC08101H-3313` `1.00 mm` ENIG**, **`3.5 mil` (`0.090 mm`)** outer trace/space capability (`83` unique LCSC SKUs: `24` Basic + `2` Preferred + `57` Extended per live JLCPCB tier classification, **`247` SMT placements [`176` Top + `71` Bottom]**, `0` consignment; order `PCB Qty = 5`, `Assembly Qty = 2` or `5`; realistic Q5 turnkey checkout total **`~$885–$915`** incl. double-sided setup, extended feeders, BGA/DSBGA X-ray, nano-coated stencil, and rails).
- **Stencil Specification:** Request **`0.10 mm` nano-coated stainless stencil** (preferred) or **`0.12 mm → 0.08 mm` Top step-down** over `0.40 mm` pitch `J4` (`C49451423`) and `0.40 mm` `DSBGA-4` `U18`/`U24`/`U28` (`C2655476`).
- **Solder Paste:** **SAC305 Type-4** lead-free (`Sn96.5/Ag3.0/Cu0.5`, no-clean).
- **X-Ray Inspection:** **Mandatory X-ray** on `U_EMMC1` (`FBGA-153`, `0.50 mm` NSMD) and `U18`/`U24`/`U28` (`DSBGA-4`, `0.40 mm`).
- **Reflow Sequence:** **Top (`F.Cu`) 1st, Bottom (`B.Cu`) 2nd** (keeps heavier `B.Cu` components — `U3` LGA-109, `J1`, `J8`, `CBULK1..5` — supported during the second reflow pass).
- **Solder Mask:** **Green LPI** (tightest JLCPCB solder-mask dam capability around `0.40 mm` B2B/DSBGA and `0.50 mm` BGA pads; do not select Matte Black or White).
- **Flux Wash & `MK1` Acoustic Port Protection:** **No-wash flux**; require **Kapton port-seal tape over `MK1` (`ICS-43434`) bottom `Ø0.80 mm` acoustic NPTH** during reflow/handling (never aqueous or ultrasonic wash `MK1`).
- **Order Number & Panelization:** **Remove Order Number = Yes** (no `JLCJLCJLCJLC` silkscreen placeholder on board). Select **Panel by JLCPCB (`≥ 70 × 70 mm` breakaway stamp-hole rails)** with **3 Top + 3 Bottom optical fiducials** on rails and **routed overhang clearance** along the south `J1` USB-C notch (`Y = 53.75 mm`, tongue `+0.16 mm`) and east `SW1`/`SW2`/`SW4`/`SW3` edge (`X = 36.35 mm`, actuators `+0.20..+0.27 mm`).
- **Confirm Parts Placement = Yes:** Review all **59** polarized/keyed Pin-1 markers (incl. Rev A.1b `U34` `TXU0101DCKR` and `U35` `TXU0102DCUR`) and the 4 EasyEDA centroid-offset parts (`J1`, `J3`, `J6`, `SW3`) in JLCPCB's 3D DFM viewer before authorizing reflow — specifically spot-check `Y2` Pin 1 NW, `CBULK1` `180°` vs `CBULK2..5` `0°` polarity bar, **`J4` SW Pin 1**, `U34`/`U35` Pin 1 SW, and `J_BT1` 3P keying.

### 5.2 Live Low-Stock Watchlist (`F-03`, Audited Dec 20, 2026)
- **`U15`/`U26` `PCA9535AHF,128` (`C2669654`, 2/bd SMT):** **`87` in stock** — order promptly or substitute pin-for-pin drop-in `TCA9535RTWR` (`C129354`, `>5,000` in stock).
- **`SPK1` `HDK-150808ZA-8P` (`C52164134`, 1/bd loose LCSC):** **`126` in stock** — co-order Q5 + spares immediately.
- **`U3` `EG800QNALC-N03-SNNSA` (`C20068931`, 1/bd SMT):** **`159` in stock** — pre-reserve Q5 at checkout.

### 5.3 Mandatory 30-Second Pre-Order `J4` Donor DMM Chirality & GND Continuity Gate (`NEW-HW-02`)
- Before clicking Pay on JLCPCB (and again before mating any new donor panel batch), unlatch the `34P` `0.40 mm` B2B flex on a physical Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`DO0180FMST08`, Amazon FBA `B0DSVK5576`) donor panel and run a 30-second DMM continuity/diode check: (1) confirm CCW pin numbering (`J4` `Pin 1`/`2` vs `Pin 33`/`34` GND/rail matches `charm.kicad_sch`), and (2) **explicitly verify donor flex pins `23`, `25`, `29`, `31` are `GND` or Hi-Z/NC** (not driven by any non-GND display power/signal rail, because Charm ties `J4.23/25/29/31` to `GND` on the PCB). If a donor batch uses CW numbering, rebuild with `CHARM_J4_CHIRALITY=CW` before ordering.

### 5.4 First-Board Bench Bring-Up Checklist
- **Stage-by-Stage Rail Isolation:** Use `R_ISO1` (`+3V3_REG → +3V3`) and `R_ISO2‖R_ISO3` (`+VSYS → VSYS_U8`) for isolated rail verification (`+3V3 = 3.174 V` nom / `≤ 3.338 V` PFM peak `< 3.40 V` `U31` abs max; `MODEM_3V8_PRE = 3.833 V`).
- **`U7`/`U8` (`TPS63020DSJR`) + `L1`/`L2` (`YSMC0320H-1R5MB` `1.5 µH` `6.5 A I_sat`) Ripple & `LP402535-PCM` Cold-Burst Bench Qualification (Rev A.1d):** `EG800Q-NA` is **LTE Cat 1 bis only** (no 2 A 2G/GSM burst; `~550–700 mA` typ / `<= 850 mA` max @ `+23 dBm`, `P_VSYS = 3.41–4.58 W`). Both `U7` output caps (`C8` + `C9` `2× 22 µF` 0805 + `C10` `100 nF`) and `R_ISO1` sit 0-via on `B.Cu` alongside `U7.4/5`; `C13` (`10 µF` 0603) sits `1.21 mm` from `U8.10/11` on `B.Cu`. **Before untethered battery deployment, run current-limited bench qualification** (`2.0 A` lab supply limit first, then physical Slim Option B **EEMB `LP402535-PCM`** `320 mAh` nom / `300 mAh` min, `4.00/4.30 mm`, `<= 160 mΩ` ESR, `2.0C` `640 mA` cont discharge, `DW01+8205A` PCM `I_OC = 2.0–4.0 A` typ, `R4 = 5.1 kΩ ±1%` -> `174.5 mA` typ / `193.1 mA` max [`975 / 5049 = 0.644C` @ `300 mAh` min] charge): scope `SW1`/`SW2` inductor ripple, `+3V3` / `MODEM_VBAT` droop, and **cold LTE burst peak battery current (`1.564 A` @ `10 °C`, `R_path = 493 mΩ`, `OCV >= 3.70 V`, `V_U8 >= 2.93 V`, `< 2.0 A` `J_BT1` rating)** + warm TX (`25 °C`, `R_path = 365 mΩ`, `OCV >= 3.50 V`, `0.85 A`, `V_U8 >= 2.83 V`) to confirm the `DW01+8205A` PCM does not trip under cold LTE B12/B13 `+23 dBm` bursts with the `3550 mV` warm OCV gate and `<= 25%` 60 s PPP uplink duty limiter active, and confirm `U34` (`TXU0101DCKR`) holds `+3V3_AUDIO = 0.00 V` when `SW3 != LIVE` even with `GPIO42` driven HIGH.
- **Charger Thermal Cutoff, `I2C0`, `VDD_SPI` & RF VNA Checks:** Verify `U5` + `RT1` `47.2 °C` HW / `43.0 °C` FW `CHG_CE` inhibit (including 45 s RTC thermal wake while charging in deep sleep); scope `I2C0` 400 kHz rise time (`R28`/`R29 = 3.6 kΩ`, `2.7 kΩ` fallback if bus capacitance nears corner); verify `U1_VDD_SPI ≥ 2.75 V` during flash + PSRAM DMA (`R_ISO4` DNP ready); check `EG_STATUS` logic level (`R83` DNP); and VNA-tune `ANT2` (`W3008`) return loss via DNP pi-match pads `C53`/`C54`/`C100`/`C101` inside the closed neat-ASA shell.

