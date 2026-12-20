# Charm Rev A (`W1-ZS-290` + `G1` + `S2`) — Gate A Exhaustive Pin, Pad, Edge, Net & Live 8L Quote/Stock Audit

> **Historical Archive Notice (Superseded by Rev A.1):** This Gate A audit covers the earlier **Rev A** (`35.10 × 44.80 mm`, `290 mAh`, with NFC) baseline. For the signed-off **Rev A.1** (`35.10 × 52.50 × 1.00 mm` 8L PCB, `37.60 × 55.00 × 15.80 mm` shell, `400 mAh` `DTP502535`, `83` SKUs / `239` placements, **zero NFC**) manufacturing & checkout spec, see [`hardware/kicad/fab/JLCPCB_ORDER_NOTES.md`](../hardware/kicad/fab/JLCPCB_ORDER_NOTES.md), [`docs/board-spec.md`](board-spec.md), [`docs/BOM.md`](BOM.md), and [`docs/SHOPPING_LIST.md`](SHOPPING_LIST.md).

> **Post-Audit Resolution Status — GATE A GREEN (`3e5bef3` + `5c0fb90`):**
> This audit was originally executed against commit `8522c4e` and returned a conditional hold for `F-01` (P1) and `F-02` (P2). All blocking findings have since been **resolved and verified**:
> - **`F-01` (P1 — RESOLVED in `3e5bef3`):** All 10 keepout zones in `hardware/kicad/charm.kicad_pcb` now span all 8 copper layers (`F.Cu, In1.Cu..In6.Cu, B.Cu`), clearing `In6.Cu` solid GND under `ANT2` and `NPTH` holes. Verified by `python3 firmware/tests/test_board_spec_sync.py` (`10x 8L-KO`), `kicad-cli pcb drc` (`0` violations), and [`render_2d_inner_layers.png`](../hardware/kicad/renders/render_2d_inner_layers.png).
> - **`F-02` (P2 — RESOLVED in `3e5bef3`):** `C57` (`100 nF` `+3V3_AUDIO`) relocated to `(14.40, 2.50)` — **`1.95 mm`** from `MK1.5` (`test_board_spec_sync.py`: `C57-MK1=1.95mm`).
> - **`F-06` (P3 — RESOLVED in `3e5bef3`):** [`docs/quotes-v6.md`](quotes-v6.md), [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv), and [`docs/board-spec.md`](board-spec.md) (`MK1` coord `12.62, 3.30`) synced to the live 8L `81`-feeder / `234`-placement baseline.
> - **`F-05` (P3 — ADDRESSED in `5c0fb90`):** `0.15 mm` Poron/Kapton spacer (`HW-03`) explicitly modeled in Concept A CAD (`Z = 2.53..2.68 mm`) and included in [`docs/SHOPPING_LIST.md`](SHOPPING_LIST.md) and [`hardware/enclosure/BOM-enclosure.csv`](../hardware/enclosure/BOM-enclosure.csv).
> - **`F-03` (P3 — MANDATORY CHECKOUT STEP):** Visually inspect and confirm Pin-1 component rotations in JLCPCB's interactive 2D/3D placement preview after uploading [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv) before payment.
> - **`F-04` (P3 — ADVISORY):** `J_NFC1/J_NFC2` `Ø2.10 mm` ENIG pads are solderable as-is; candidate for `Ø2.20 mm` fillet widening in any future Rev B spin.

---

- **Original Audit Target Commit:** `8522c4e2fee255a6aec2c9cb85feec2c989c6276` (remediated in `3e5bef3dd4c3659680793743b24144c301748ff5`)
- **Board Spec:** `8-layer` `JLC08101H-3313` `1.00 mm` ENIG + POFV (`35.1 × 44.8 mm` PCB in `W1-ZS-290` Zero-Solder; `37.60 × 47.30 × 14.20 mm` Concept A `Bronto Pebble` enclosure)
- **Original Audit Verdict (`8522c4e`):** CONDITIONAL HOLD (`1` P1 + `1` P2 + `4` P3) -> **Current Status (`3e5bef3` / `5c0fb90`):** **GREEN — READY TO ORDER**

---

## 1. Automated Gate Baseline & Gerber/Fab Receipts

| Check | Command / Artifact | Result |
|---|---|---|
| **KiCad Schematic ERC (7 sheets)** | `kicad-cli sch erc --severity-all --exit-code-violations` ([`erc_report.json`](../hardware/kicad/fab/erc_report.json)) | **PASS** (`0` errors, `0` warnings) |
| **KiCad PCB DRC + Parity** | `kicad-cli pcb drc --refill-zones --severity-all --schematic-parity --exit-code-violations` ([`drc_report.json`](../hardware/kicad/fab/drc_report.json)) | **PASS** (`0` violations, `0` unconnected, `0` parity errors) |
| **Board Spec Sync Suite** | `python3 firmware/tests/test_board_spec_sync.py` | **ALL PASS** (`8L 1.00mm stack=1.000mm`, `10x 8L-KO`, `C57-MK1=1.95mm`, `ESD_SIM1=B.Cu`, `5 FIDs`, `PDN5`, `USB med_sep=0.270mm skew=0.41mm`) |
| **Gerbers + Drills + STEP** | [`charm_rev_a_gerbers.zip`](../hardware/kicad/fab/charm_rev_a_gerbers.zip) + [`charm-job.gbrjob`](../hardware/kicad/fab/gerbers/charm-job.gbrjob) + [`charm_rev_a.step`](../hardware/kicad/fab/charm_rev_a.step) | **20 Gerber/drill files** (`F_Cu, In1..In6_Cu, B_Cu`, masks, pastes, silks, `Edge_Cuts`, PTH+NPTH), `LayerNumber=8`, `BoardThickness=1.0`, `Finish=ENIG` |
| **BOM / CPL Reconciliation** | [`hardware/bom.csv`](../hardware/bom.csv) + [`charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv) + [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv) + [`charm_rev_a_dnp_assembly.csv`](../hardware/kicad/fab/charm_rev_a_dnp_assembly.csv) | `89` BOM lines / `243` refs = **`81` SMT feeders (`23B+58E`, `234` placements: `177` Top + `57` Bottom)** + `2` DNP (`C53,C54`) + `3` Loose (`SPK1,B2,L_NFC1`) + `4` Bench (`DISP1,TP1,CAM1,BT1`) + `7` PCB-only (`FID1..4,FID6,TP_BOOT1,TP_NTC1`) |

---

## 2. Findings Summary (P1 / P2 / P3)

| Sev | ID | Status | Component / Layer / File | Exact Evidence (`8522c4e`) | Resolution / Required Action |
|---|---|---|---|---|---|
| **P1** | **F-01** | **RESOLVED (`3e5bef3`)** | `RF_KEEPOUT_ANT2` & `NPTH_KO_MK1/SW1..4` (`In5.Cu`, `In6.Cu`) in `charm.kicad_pcb` + `charm-In6_Cu.g6` | All 6 keepout `(zone ...)` blocks in `charm.kicad_pcb` listed `(layers "F.Cu" "B.Cu" "In1.Cu" "In2.Cu" "In3.Cu" "In4.Cu")` — omitting `"In5.Cu"` and `"In6.Cu"` (`gen_pcb.py` `LSET.AllCuMask()` bug on KiCad 10), causing `In6.Cu` GND plane to pour under `ANT2` `(28.35, 1.25)..(36.35, 6.40)`. | Fixed `gen_pcb.py` to span all 8 copper layers (`10x 8L-KO`), refilled zones, re-exported `hardware/kicad/fab/`, and added automated §8f guard in `test_board_spec_sync.py`. |
| **P2** | **F-02** | **RESOLVED (`3e5bef3`)** | `C57` (`100 nF`, `+3V3_AUDIO`) vs `MK1.5` (`ICS-43434`) & `U32.6/7` (`TXU0102`) | `C57` was placed at `(10.70, 29.60)` (`Top`) — `24.96 mm` away from `MK1.5` `(11.7, 4.7)` and `16.37 mm` from `U32.6/7`, as the sole bypass cap on `+3V3_AUDIO`. | Relocated `C57` adjacent to `MK1.5` in the top acoustic band (`1.95 mm` from `MK1.5`; verified by `test_board_spec_sync.py`). |
| **P3** | **F-03** | **CHECKOUT GATE** | `charm_jlcpcb_cpl.csv` (`export_fab.py` line 125) | `export_fab.py` exports raw KiCad `GetOrientationDegrees() % 360.0`. Custom `gen_libs.py` footprints have mixed Pin-1 angles relative to EasyEDA/JLCPCB tape-and-reel zero orientation. | **Mandatory checkout step:** Verify/adjust component rotations in JLCPCB's interactive 3D/2D DFM placement preview before confirming PCBA order (see [`docs/SHOPPING_LIST.md`](SHOPPING_LIST.md) §1.1). |
| **P3** | **F-04** | **ADVISORY** | `J_NFC1/J_NFC2` (`C5221285`, `YTC1P-6030-01`) pad annular fillet | `gen_libs.py` line 527 defines `Ø2.10 mm` circular SMD pad for `Ø2.00 mm` pogo base flange (`+0.05 mm` radial heel fillet, `0.40 mm` pad-to-pad gap at `2.50 mm` c-c pitch). | Solderable with ENIG; optional widening to `Ø2.20 mm` (`+0.10 mm` fillet, `0.30 mm` gap) in a future layout spin. |
| **P3** | **F-05** | **ADDRESSED (`5c0fb90`)** | `F.Cu` `0.90 mm` IC max height vs `J4` (`C49451423`) `0.80 mm` mated H | `U1, U5, U29, U23, U32, Y3, 0603` under `DISP1` shield (`Y>=6.50`) reach `0.85–0.90 mm` max while `J4` mated H is `0.80 mm`. | Modeled `0.15 mm` Poron/Kapton spacer (`HW-03`, `Z=2.53..2.68 mm`) around `J4` (`0.80+0.15=0.95 mm`) behind `DISP1` shield in Concept A CAD & [`ASSEMBLY.md`](../hardware/enclosure/ASSEMBLY.md). |
| **P3** | **F-06** | **RESOLVED (`3e5bef3`)** | `docs/quotes-v6.md`, `hardware/quotes-v6.csv`, `docs/board-spec.md` | `quotes-v6.*` still listed pre-Wave-2b 6L `73`-feeder / `207`-part numbers; `board-spec.md` cited `MK1 (15.50, 3.30)` vs actual PCB `(12.62, 3.30)`. | Synced `quotes-v6.*` to live 8L `81`-feeder / `234`-part numbers and updated `MK1` coord to `(12.62, 3.30)` in `board-spec.md`. |

---

## 3. Primary Datasheet Cross-Check (Wave 2b + Critical ICs/Connectors/RF)

15/17 target primary datasheet PDFs were downloaded live from JLCPCB's signed Aliyun OSS URLs (`%PDF`, `65 KB–4.2 MB`) and inspected alongside JLCPCB API metadata:

| Ref(s) | MPN / LCSC | Layer / Pos / CPL Rot | Primary Datasheet Check | Result |
|---|---|---|---|---|
| **`J_BT1`** | `HCTL HC-1.0-2PLT` (`C2845370`, `10,518` stk) | `B.Cu (17.45, 43.47)` `krot=180°` / CPL `0°` | `C2845370.pdf` p.1 (`A=1.00, B=4.30, H=4.4±0.2`, pins `0.70×1.71`, MP `1.20×2.50 @ ±1.61`, span `4.62 mm`). Updated in Phase 0 (`F-01`, see [`PRE_ORDER_SIGNOFF_CHECKLIST.md`](PRE_ORDER_SIGNOFF_CHECKLIST.md)): genuine JST `pad 1 (GND, '-')` at `16.950, 42.015` (west; right in bottom view), `pad 2 (+VBAT, '+')` at `17.950, 42.015` (east; left in bottom view), bold `-`/`+` on `B.SilkS` & `B.Fab`, `MP` tabs at `Y=44.530` (south) — matches TinyCircuits `ASR00007` (`TY552325`, `Pin 1=GND Black, Pin 2=+VBAT Red`). | **PASS (`F-01` fixed)** |
| **`M1`** | `KOTL Z3OC1T8219731` (`C2894731`, `20,470` stk) | `B.Cu (29.10, 26.65)` `rot=270.0` | `C2894731.pdf` p.13 (`11 MAX × 4.6 MAX × 3.60 mm`, terminals `1.60×1.00 @ ±1.60 mm`, `4.4×3.4 mm` anchor). `M1` bbox `X=[26.65..31.55], Y=[21.35..32.25]` clears `BT1` (`X<=26.50`, `0.00 mm²` overlap). | **PASS** |
| **`J_NFC1/2`** | `YIYUAN YTC1P-6030-01` (`C5221285`, `2,518` stk) | `B.Cu (16.20/18.70, 39.88)` `rot=0.0` | `C5221285.pdf` p.1 (`6030`: `A=6.0, B=3.0 -> 9.0 mm` free, `7.50 mm` working H, `Ø2.00 mm` base). Final Concept A `B.Cu`-to-`L_NFC1` gap = `8.18 mm` (`0.82 mm` stroke, `6.00..9.00 mm` valid window). `2.50 mm` c-c pitch mates `1.50 mm`-wide `L_NFC1` pads. | **PASS** *(P3 pad Ø2.10)* |
| **`ESD_SIM1`** | `ST ESDALC6V1W5` (`C703691`, `16,014` stk) | `B.Cu (5.20, 30.00)` `rot=0.0` | `C703691.pdf` p.1 (`SOT323-5L`, `1.10 mm` max H, `Pin 2=GND`, `Pins 1,3,4,5` = `I/O1..4`, `V_RM=3.0 V, V_BR>=6.1 V, 7.5 pF`). Relocated from `F.Cu` to `B.Cu` beside `J8`; clears `BT1` (`2.40 mm` Z-budget) and `J8` 90° door arc. | **PASS** |
| **`J8`** | `XUNPU SMN-305-ARP7` (`C720512`, `40,403` stk) | `B.Cu (8.33, 38.70)` `krot=0°` / CPL `180°` | `C720512.pdf` p.1 (`1.40 mm` H, `6.35 mm` `1.27 mm`-pitch `C1..C7`, `4.10/8.80 mm` shield/`SW` rows aligned in Phase 0 `F-07`, `S/W` closes to `C5=GND` `WITH CARD` -> `AT+QSIMDET=1,0`). | **PASS (`F-07` fixed)** |
| **`SW3`** | `HRO K3-1311S-F1` (`C2911497`, `871` stk) | `B.Cu (34.55, 30.85)` `rot=270.0` | `C2911497.pdf` p.1 (`±3.00/±1.50 mm` leads, `±5.30 mm` shell tabs, `2× Ø0.90 mm` NPTH @ `±2.50 mm`). Zoomed circuit diagram confirms **`Pin 3 = COM = GND`**, switching to `1 (LOCK)`, `2 (MIC_LIVE_N)`, `4 (MIC-OFF)`. | **PASS** |
| **`F1` / `U30` / `U31`** | `TA0757A` (`C498204`) / `MAX2659ELT+T` (`C28043`) / `BGS12P2L6E6327` (`C3312945`) | `B.Cu` (`F1` `0°`, `U30` `0°`, `U31` `90°`) | Verified against all 3 PDFs: `U31` (`CTRL=0 -> RF1 LTE`, `CTRL=1 -> RF2 GNSS`), `F1` (`C=In`, `A=Out`, `B/D/E=GND`, `B.Cu` mirror matches Top View rotated `180°`), `U30` (`1,2=GND`, `3=RFIN`, `4,5=+3V3_GNSS`, `6=RFOUT`). | **PASS** |
| **`U29` / `Y2` / `Y3`** | `AT6558R-5N32` (`C500608`) / `1T026000VX` (`C47018482`) / `32.768kHz` (`C32346`) | `Top` (`0°` / `270°` / `180°`) | `C500608.pdf` p.6-7 & p.22 (`QFN-40 5×5 EP3.4×3.4`): `VDD_BK` (`Pin 6`) on `+3V3` (`1.4–3.6 V`), `VX_OUT` (`Pin 2`, `2.7–3.6 V`) powers `Y2` (`1.8–3.3 V`), `XREF` (`Pin 3`) AC-coupled `1 nF`, `DX_OUT` (`Pin 22`) -> `2.2 µH L9` -> `VCORE` (`Pin 23`), `UART0 TX/RX` (`19/18`) -> `22 Ω` -> `GPIO2/18`. | **PASS** |
| **`J1`** | `Hanbo MC-109-C16-EP16` (`C22374573`, `3,818` stk) | `B.Cu (29.50, 39.20)` `rot=180.0` | `C22374573.pdf` p.1 (`9.24 mm` cutout -> `9.26 mm` PCB notch + `R0.40 mm` dogbones, `11.24 mm` shell, `3.16 mm` H -> `+0.56 mm` above `F.Cu` `< 0.80 mm` `J4` mated H). | **PASS** |
| **`SPK1` / `MK1`** | `HDK-150808ZA-8P` (`C52164134`) / `ICS-43434` (`C5656610`) | `SPK1 B.Cu (19.30, 7.55)` / `MK1 Top (12.62, 3.30)` | `C52164134.pdf` p.6 (`13.75 mm` c-c spring pads -> `±6.875 mm`, `0.00 mm²` overlap w/ `BT1`); `C5656610.pdf` (U-pattern + `Pad 3` annular ring around `Ø0.80 mm` NPTH port, `Y=1.35..5.25` north of `DISP1` shield `Y>=6.50`). | **PASS** |
| **`U1`, `U_EMMC1`, `U_PSRAM1`, `U3`, `U5..U28`, `J4`, `J6`, `FID1..6`** | Full remaining BOM & PCB features | `F.Cu` / `B.Cu` | All netlist connections, `J6` `k -> 25-k` bottom-contact DVP remap, `J4` (`6,30,32,34` NC, `IM1=1, IM0=0`), `I2C0` address map (`0x20, 0x21, 0x36, 0x53/57, 0x68, 0x70` + `U25` Ch0..2 `0x5A, 0x3C, 0x38/0x15`), and `5` fiducials (`FID1..3 F.Cu`, `FID4,FID6 B.Cu`, `>=1.13 mm` pad clearance) verified clean. | **PASS** |

---

## 4. RF, USB Impedance & Plane Audit

- **14/14 RF Nets:** All 14 active RF nets (`RF_2G4_ANT/MCU`, `RF_LTE_MODEM/PI1/OUT/J3`, `RF_SW_COM`, `RF_GNSS_SW_OUT/ANT/SAW/LNA_IN/LNA_OUT/AT_M/RX_IN`) are routed cleanly at **`0.115 mm`** (`50 Ω` CPWG over `78.4 µm` outer prepreg `JLC08101H-3313`), with `1` RF via on `RF_GNSS_AT_M` (`(27.667, 21.267)`).
- **USB Diff Pair (`USB_D_P / USB_D_N`):** `57.411 mm` vs `57.818 mm` (`0.407 mm` skew), `0.115 mm` outer / `0.105 mm` inner (`90 Ω` coupled), `5` matched vias each.
- **Monolithic GND Planes:** `In1.Cu` (`L2`) and `In6.Cu` (`L7`) contain `0.000 mm` non-GND routing, and (as of `3e5bef3`) both planes cleanly respect `RF_KEEPOUT_ANT2` and all `NPTH_KO_*` zones.

---

## 5. Live JLCPCB 8-Layer Quote & 85-SKU LCSC Stock Audit (`2026-12-15T22:55Z..23:25Z`)

### 5.1 Live JLCPCB 8-Layer Bare PCB Quote (`calculationGoodsCostsNew`, `JLC08101H-3313`, `1.00 mm`, `ENIG-RoHS`, `POFV`, `0.2mm via`, `±10%` Impedance)
- **35.1 × 44.8 mm Bare 8L PCB:** **`$156.62`** @ Q5 | **`$187.01`** @ Q10 | **`$223.70`** @ Q25 | **`$232.07`** @ Q50 *(includes `ENIG` `$16.80–$18.40`, `Impedance Control ±10%` `$33.08`, `Min via 0.2mm/(0.3/0.35mm)` `$16.74–$17.52`, `POFV` `$0.00`)*.
- **70 × 70 mm w/ PCBA Breakaway Rails (Q5):** **`$157.43`** (`+$0.81` over bare `35.1 × 44.8 mm`!).
- **8L `0.80 mm` (`JLC08081H-3313`) Q5 Comparison:** **`$156.62`** (identical bare PCB price to `1.00 mm`).
- *(Note: JLCPCB's `calculationGoodsCostsNew` returns `smtPriceInfo: None` when no BOM/CPL files are uploaded to the web session; SMT parts Q1 unit cost sum from live LCSC `getComponentDetail` across the `234` populated SMT placements is **`$90.83/bd`** before PCBA setup/extended-feeder/placement labor & multi-unit breaks.)*

### 5.2 Live LCSC Stock Check (`85 / 85` SKUs in Stock — `0` OOS)
Queried live against `https://cart.jlcpcb.com/shoppingCart/smtGood/getComponentDetail` for all `81` SMT BOM SKUs + `3` loose LCSC (`SPK1, B2, L_NFC1`) + `1` DNP (`C53, C54`):
- **`83 / 85` SKUs** have `>= 100` units (`85/85` have `componentStatus = "yes"` and sufficient stock for **Q5–Q25**).
- **`2` SKUs `< 100` units:**
  1. **`C2669654`** (`U15, U26` `PCA9535AHF,128`, `2/bd` SMT): **`99` in stock** -> safe through **Q49** (`10` pcs Q5, `20` pcs Q10, `50` pcs Q25); for **Q50 (`100` pcs)**, substitute `TCA9535RTWR` (`C129354`).
  2. **`C17350773`** (`L_NFC1` `Molex 1462360111`, `1/bd` loose assembly): **`39` in stock** -> safe through **Q39** (order loose units early if planning `>=40` units).
