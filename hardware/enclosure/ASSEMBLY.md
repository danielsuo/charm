# Charm Rev A.1 (Wave 3) — Enclosure DFM, Z-Stackup, B-Rep Collision & Assembly SOP

- **Contract Schema:** `charm-rev-a1-wave0-lock/v5` (Rev A.1 Wave 0 Lock v5, **zero NFC**, dry indoor enclosure — zero IP54/55 seals).
- **Authoritative Wave 2 PCBA Source:** `hardware/kicad/charm.kicad_pcb` (`sha256: 0de3f00a...`) + real 245-solid populated `hardware/kicad/fab/charm-rev-a1.step` (`sha256: d109622f...`, `rev-a1-wave2` @ `40c03435e862e50df76eb155e9aacefb8ca35eb0`; zero `hardware/kicad/` edits).
- **Core Pebble Envelope:** **`37.60 × 55.00 × 15.80 mm`** (`R = 3.20 mm` vertical corners, `R = 1.05 mm` pillowed bezel/lid fillets; `46.15 × 63.70 × 15.80 mm` across external 4× `M1.6` heat-set bosses & west lanyard loop; split plane `Z = 3.95 mm`; PCB `35.10 × 52.50 × 1.00 mm` `R = 1.00 mm` corners at `X = [1.25, 36.35]`, `Y = [1.25, 53.75]`, `Z = [3.95, 4.95]`, `INNER_Z = 14.60 mm`, `1.20 mm` solid rear lid).

## 1. Rev A Mechanical P0/P1 Closure Matrix (Verified by 11,130 Exact OpenCASCADE B-Rep Checks)

| Finding | Component / Datum | Rev A.1 Closure & Verified B-Rep Receipt |
|---|---|---|
| **ME-01** | `DISP1` (`DO0180FMST08`, `33.60 × 41.20 × 2.67 mm`) + `J4` @ `(18.80, 13.67)` `F.Cu` | Cover glass flush at `Z = [0.00, 1.50]` in `X = [2.00, 35.60], Y = [5.10, 46.30]` (`0.12 mm/side` slip clearance); `J4` plug/socket offset = **`0.00 mm`**; east FPC tail boss (`Z = 3.67`, `+0.28 mm` nom / `+0.12 mm` WC) & SE `FT3168` boss (`Z = 3.42`, `+0.53 mm` nom / `+0.37 mm` WC) sit strictly over bare `F.Cu`; back film clears `U5` (`1.00 mm` max) by `+0.33 mm` nom / `+0.04 mm` WC; `0.000 mm³` overlap vs all 168 `F.Cu` STEP solids. |
| **ME-02** | `BT1` (`DTP502535` / `PRT-13851` `400 mAh`) + `RT1` NTC + `U3` (`EG800Q-NA` `≤ 2.45 mm`) + `J_BT1` @ `(19.10, 50.60)` | Rear-lid `0.25 mm` 3M 9473PC (`HW-04`) bonds `BT1` inside ribbed bay `X = [1.45, 27.35], Y = [12.55, 50.05]`; `0.50 mm` Poron+Kapton (`HW-05`) on `U3` shield. Positive Nominal, RSS **and** full 8-term Linear WC clearance for both `5.00±0.20 / 5.50±0.22 mm` (`+1.55/+1.05` Nom, `+1.19/+0.68` RSS, **`+0.66/+0.14 mm` WC**) and `5.30 mm` fresh / **`5.83 mm` `+10%` EOL swelled** `DTP502535` (`+1.25/+0.72` Nom, `+0.95/+0.42` RSS, **`+0.56/+0.03 mm` WC**; `+0.53 mm` WC without Poron compression); `0.000 mm³` B-Rep overlap on all 4 fresh/swelled battery solids. `J_BT1` (`1.40 mm` H JST ACH 3P: `1=GND, 2=BQ_TS, 3=+VBAT`) has `+8.25 mm` nom / `+7.77 mm` WC south wire-egress headroom. |
| **ME-03** | Zero NFC (`L_NFC1`, `J_NFC1/2` purged) | `0` NFC pockets, `0` pogo cutouts, `0` NFC hardware/BOM items, `0.00 mm` NFC Z penalty, solid `1.20 mm` rear lid (`0.95 mm` min behind flush cosmetic inlays & `B2` lip). |
| **ME-04** | `B2` (`C496569` `BW4GFNX39-15B1`, `39.60 × 14.50 × 0.20 mm`) + `120 mm` RG1.13 → `J3` @ `(30.00, 9.12)` | Straight, longitudinally unbent **`40.10 mm`** west-wall pocket `Y = [11.60, 51.70], X = [0.90, 1.15], Z = [3.98, 14.60]` (`10.62 mm` vertical; also verified `0.000 mm³` with a flat unbent `40.0 × 6.0 × 0.20 mm` strip gauge!) + `0.25 mm` inner-lid lip `X = [0.90, 5.50]` (`0.90 mm` solid west wall, `0.95 mm` rear wall, disjoint from `ENC-03` belly inlay); `+0.55 mm` south of `CAM1` cutout (`0 mm` optical/baffle occlusion), `≥ 11.44 mm` from all `M1.6` metal hardware; `70.3 mm` RG1.13 coax path along south + east channel (`R_min = 6.15 mm ≥ 5.0 mm`) to `J3` with zero shell pinch or `BT1`/`M1`/`J8` collision. |
| **ME-05** | `M1` (`LD0832AA-0099F` `C2682305`, `Ø8.0 × 3.2 mm` sealed coin LRA) @ `(32.275, 23.50)` | Rigid rear-lid circular haptic cradle (`ID = 8.30 mm` = `+0.15 mm` radial slip, `1.00 mm` annular wall, `1.45 mm` rim height, `270°` north UV-tab gate) directly on `INNER_Z = 14.60 mm` for crisp shell-coupled haptics; unobstructed wire exit to `B.Cu` pads `(29.10, 23.00)` & `(29.10, 25.50)` (`+4.55 mm` nom / `+4.02 mm` WC above `SW3/4`, `M1 ∩ BT1 = 0.000 mm³`). |
| **ME-06** | `SW3` (`K3-1311S-F1`) @ `(33.70, 30.85)` + `SW1/2/4` (`EVQP7C01P`) @ `Y = 9.50 / 15.60 / 21.70` | `ENC-10` captive privacy slider fork socket (`X = [35.80, 37.10]`) engages real Wave 2 STEP knob `X = [35.05, 36.55]` by **`0.75 mm`** (and full `2.0 mm` `-F1` knob by **`1.25 mm`**) with `0.48 mm/side` Z retention flanges and **`0.000 mm³`** overlap across all 3 detents (`-1.50, 0.00, +1.50 mm`) and `±1.70 mm` WC overtravel. `ENC-07..09` captive keys align 1:1 with `SW1/2/4` stems (`X = 36.62`, `0.80 mm` internal flanges, `0.15 mm` slot clearance). |
| **ME-07** | `J1` (`MC-109-C16-EP16` `C22374573`) @ `(29.50, 46.90)` | Centered at `X = 29.50, Z = 4.93 mm`: `9.44 × 3.66 mm` stadium opening + **`12.80 × 7.40 mm`** external overmold counterbore (`0.000 mm³` vs true `C22374573` nom/WC, Wave 2 STEP `J1`, USB-C plug tongue, and all 5 Apple/Anker/USB-IF/Belkin/thick cable overmolds). |
| **ME-08** | `CAM1` (`OV5640-FF` @ `6.55, 6.55` → `J6` @ `10.50, 14.50`), `SPK1` (`19.30, 7.55`), `MK1` (`12.62, 2.59`), `J8` (`8.38, 46.20`) | `CAM1` concentric turret + `ENC-06` black baffle (`Ø7.20`) + `HW-03` `Ø8.0×1.0` quartz (`Ø7.00` clear, `0.0 mm³` bore probe); `SPK1` isolated acoustic wall + **`15/15` open `Ø1.20 mm` holes** (`16.96 mm² = 21.6%` OAR, `0.80 mm` min web); `MK1` Poron-coupled `Ø1.00 mm` north L-duct (`0.0 mm³` probe); `J8` hinged Nano-SIM 0–90° arc clears `U3` by `+3.75 mm` (`0.000 mm³` vs all `B.Cu` STEP solids). |
| **ME-09** | `ANT2` (`PulseLarsen W3008` @ `32.35, 2.45`, keepout `[30.35..34.35, 1.25..5.50]`) & `4× M1.6` bosses | Closest metal fastener (`S3` @ `19.60, -1.55`) is **`9.61 mm`** outside `ANT2` keepout (`S1 = 22.22`, `S4 = 34.52`, `S2 = 51.14 mm`); all 4 bosses have `2.40 mm` (`1.50D`) thread engagement, `1.025 mm` annular wall, `1.15 mm` blind floor, and `4× Ø4.40 mm` integral shear dowels. |

## 2. Verified Nominal, RSS & Full Linear Worst-Case Z-Stackup (`15.80 mm` Outer / `14.60 mm` Inner, `0` NFC)

| Column | Stack Path | Budget (mm) | Stack Nom (mm) | Nom Gap (mm) | RSS Gap (mm) | Linear WC Gap (mm) | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| `A1` | `PCB_Z_B` → `U3` + `HW-05` Poron + `BT1` (`5.00±0.20` fresh) + `HW-04` 9473PC → `INNER_Z` | `9.65` | `8.10` | **`+1.550`** | **`+1.191`** | **`+0.660`** | PASS |
| `A2` | `PCB_Z_B` → `U3` + `HW-05` + `BT1` (`5.50±0.22` `+10%` EOL) + `HW-04` → `INNER_Z` | `9.65` | `8.60` | **`+1.050`** | **`+0.680`** | **`+0.140`** | PASS |
| `A3` | `PCB_Z_B` → `U3` + `HW-05` + `BT1` (`DTP502535` `5.30` fresh max) + `HW-04` → `INNER_Z` | `9.65` | `8.40` | **`+1.250`** | **`+0.952`** | **`+0.560`** | PASS |
| `A4` | `PCB_Z_B` → `U3` + `HW-05` + `BT1` (`DTP502535` `5.50±0.33` = **`5.83` `+10%` EOL**) + `HW-04` → `INNER_Z` | `9.65` | `8.60` | **`+1.050`** | **`+0.605`** | **`+0.030`** | PASS |
| `A5` | `PCB_Z_B` → `U3` + `HW-05` + fixed **`5.83 mm`** swelled `DTP502535` + `HW-04` + all 7 remaining tols | `9.65` | `8.93` | **`+0.720`** | **`+0.422`** | **`+0.030`** | PASS |
| `B1` | `DISP1` rear film (`Z = 2.67`) → `U5` `BQ24074` (`1.00 mm` max) on `PCB_Z_F = 3.95` | `1.28` | `0.95` | **`+0.330`** | **`+0.176`** | **`+0.040`** | PASS |
| `B2` | `Z = 0` → `DISP1` + `1.00 mm` east FPC boss (`Z = 3.67`) → bare `F.Cu` (`3.95`) | `3.95` | `3.67` | **`+0.280`** | **`+0.167`** | **`+0.120`** | PASS |
| `B3` | `Z = 0` → `DISP1` + `0.75 mm` SE `FT3168` boss (`Z = 3.42`) → bare `F.Cu` (`3.95`) | `3.95` | `3.42` | **`+0.530`** | **`+0.417`** | **`+0.370`** | PASS |
| `B4` | `DISP1` rear film (`Z = 2.67`) → `0.90 mm` `F.Cu` ICs/passives (`U1/U29/U_EMMC1`) | `1.28` | `0.95` | **`+0.330`** | **`+0.213`** | **`+0.140`** | PASS |
| `B5` | `DISP1` rear film (`Z = 2.67`) → `J4` mated `34P` B2B (`0.95 mm` stack) on `F.Cu` | `1.28` | `0.95` | **`+0.330`** | **`+0.206`** | **`+0.120`** | PASS |
| `C` | `PCB_Z_B` → `SW3/4` (`1.40 mm`) → `M1` `LD0832AA-0099F` + PSA (`3.70 mm` on `INNER_Z`) | `9.65` | `5.10` | **`+4.550`** | **`+4.307`** | **`+4.020`** | PASS |
| `D` | `PCB_Z_B` → `SPK1` (`2.80` + `0.40` `HW-06` foam) → `INNER_Z = 14.60` | `9.65` | `3.20` | **`+6.450`** | **`+6.190`** | **`+5.890`** | PASS |
| `E` | `DISP1` (`Z = 2.67`) → `CAM1` `OV5640-FF` (`5.10 mm` thru `9×9` PCB cutout) → `HW-03` quartz (`14.60`) | `11.88` | `5.10` | **`+6.780`** | **`+6.532`** | **`+6.300`** | PASS |
| `F` | `PCB_Z_B` → `J_BT1` (`BM03B-ACHSS-GAN-ETF`, `1.40 mm` H) → south wire bay `INNER_Z` | `9.65` | `1.40` | **`+8.250`** | **`+8.002`** | **`+7.770`** | PASS |

## 3. Print Settings (FDM Bambu X1C 4-Slot ASA & JLCPCB SLA Resin)

- **FDM (`cad/charm_bronto_pebble_x1c_ams.3mf` / dry-fit `exports/charm_rev_a_dryfit_x1c_ams.3mf`):** Bambu Lab X1C, `0.4 mm` nozzle, `0.12 mm` layer (`0.20 mm` first layer), Arachne walls (`3` loops, `5` top/bottom, `15%` gyroid), neat ASA (`260 °C` / `100 °C` bed / `50 °C` pre-soaked chamber, `0%` aux fan, `99.5%` XY shrink, `5 mm` outer brim, `20 mm` prime tower, `first_layer_filament_sequence = 2,1,3,4`). Every mesh sits flush at `Z_min = 0.000 mm`; slow-cool below `45 °C` before releasing.
- **SLA Resin (`cad/charm_bronto_pebble_dfm.step` or `cad/stl/*.stl`):** JLCPCB `9000R` / `Somos Ledo 6060` (shells & keys) + `Imagine Black` (`ENC-06` baffle), `0.05 mm` layer; all structural walls `≥ 1.15 mm`, rear wall `1.20 mm`, local pockets `≥ 0.80 mm`, boss walls `1.025 mm`, `15/15` `Ø1.20 mm` speaker holes self-draining.

## 4. 10-Step Bench Assembly & Service Sequence (Zero Trapped Wires)

1. **Heat-Set Inserts (`ENC-01` + `4× HW-02`):** Using an `M1.6` heat-set tip at `230 °C` (ASA) or cyanoacrylate/epoxy (SLA), press 4× `M1.6 × 2.5 × OD2.5 mm` brass inserts flush to `Z = 3.65 mm` in `S1 (6.80, -1.55)`, `S3 (19.60, -1.55)`, `S4 (39.15, 41.20)`, and `S2 (17.50, 56.55)`.
2. **Rear Optics (`ENC-02` + `HW-03` + `ENC-06`):** Seat `HW-03` `Ø8.0 × 1.0 mm` quartz window into `ENC-05`/`ENC-02` exterior rebate (`Z = 14.60..15.60`) with a thin 3M 467MP ring; press `ENC-06` black baffle into the interior `CAM1` turret (`Z = 11.90..14.35`). Verify all 15 `SPK1` grille holes are clear.
3. **Rear-Lid Subassembly (`B2`, `M1`, `BT1 + RT1`):**
   - Peel `B2` (`C496569` `BW4GFNX39-15B1`) PSA and seat straight into the `40.10 mm` west-wall pocket `Y = [11.60, 51.70]` with its `3.7 mm` lip flat in the `Z = 14.60..14.85` lid recess and RG1.13 coax exiting south (`R ≥ 6 mm`).
   - Peel `M1` (`LD0832AA-0099F` `C2682305`) 3M PSA and press firmly into the `(32.275, 23.50)` circular lid cradle with the wire tab pointing north (`270°`).
   - Apply `HW-04` (`0.25 mm` 3M 9473PC) inside the `BT1` lid bay and bond `BT1` (`DTP502535`/`PRT-13851` `400 mAh`, with `RT1` `10 kΩ` NTC Kapton-taped to pouch flank) with the 3-wire JST `ACHR-03V-S` lead exiting south (`Y = 49.80`). Verify pinout (`1 = GND BLK`, `2 = BQ_TS YEL`, `3 = +VBAT RED`) with a DMM before mating.
4. **PCBA Prep (`Wave 2 PCB`):** Apply `HW-05` (`0.50 mm` Poron+Kapton) centered on `U3` shield, `HW-06` `MK1` Poron ring around `(12.62, 2.59)` on `F.Cu`, and insert the 4FF Nano-SIM into `J8` `(8.38, 46.20)` and latch closed. Solder `M1` `+`/`-` `32 AWG` leads (`~25 mm` service slack) to `B.Cu` `M1` pads `(29.10, 23.00)` and `(29.10, 25.50)`.
5. **Display Mate & Front Bezel (`DISP1` + `ENC-01`):** Place `HW-07` `0.05 mm` 3M 467MP perimeter frame in `ENC-01` glass ledge and `0.30 mm` Poron dot over `J4` tail; snap `DISP1` 34P plug onto `J4` `(18.80, 13.67)` (`0.00 mm` offset; confirm tactile click), then lower `PCBA + DISP1` into `ENC-01` until `F.Cu` seats on all 7 `Z = 3.95 mm` shelves and `DISP1` glass sits flush at `Z = 0.00 mm`.
6. **Camera & Speaker (`CAM1` + `SPK1`):** Place `HW-07` front foam cushion on `DISP1` back inside the `9 × 9 mm` `CAM1` cutout, drop `OV5640-FF` lens-up through the cutout, and latch its 24P FPC into `J6` `(10.50, 14.50)`. Seat `SPK1` (`C52164134`) + `HW-06` backing pad over `(19.30, 7.55)`.
7. **Captive East Controls (`ENC-07..10`):** With `SW3` set to its center detent (`Y = 30.85`), drop `ENC-07` (Cream `SW1`), `ENC-08` (`SW2`), `ENC-09` (`SW4`), and `ENC-10` (Sienna `SW3` slider) into `ENC-02`'s east slots from inside.
8. **RF Coax & Battery Mate (`J3` + `J_BT1`):** Snap `B2`'s IPEX-1/U.FL plug vertically onto `J3` `(30.00, 9.12)` and dress the RG1.13 coax along the east channel (`X ≈ 31.8, Z ≈ 8.5`, below `M1`) and south bay (`Y ≈ 51.8`, `R ≥ 6 mm`). Push the 3-pin JST `ACHR-03V-S` battery plug into `J_BT1` `(19.10, 50.60)`.
9. **Close Shell (`ENC-02` + `4× HW-01`):** Invert `ENC-02` onto `ENC-01`, guiding the 4× `Ø4.40 mm` shear dowels home while confirming `ENC-10`'s fork captures `SW3`'s `X = [35.05, 36.55]` knob and `CAM1` enters `ENC-06`. Install 4× `HW-01` `M1.6 × 6.0 mm` Torx T5 screws in an X-pattern (`S1 → S4 → S3 → S2`) to **`0.10–0.12 N·m`** (two-finger snug).
10. **Post-Close QA & Service Disassembly:** Verify crisp click/return on `SW1/2/4`, full 3-detent travel (`±1.50 mm`) on `SW3`, full USB-C plug seat + `U5` charge current on `J1`, and unobstructed `MK1`/`SPK1`/`CAM1`. To swap Nano-SIM (`J8`) or service `BT1`: remove `4× HW-01`, lift `ENC-02` hinge-open to the west, unplug `J_BT1` first, then open `J8`'s hinged lid (`+3.75 mm` clear of `U3`).

## 5. Deterministic Rebuild & Verification Commands

```bash
python3 hardware/enclosure/scripts/build_bronto_pebble.py   # 11,130 B-Rep pairs = 0.000000 mm^3, 14/14 Z-stacks, 10 STLs, STEP, GLB
python3 hardware/enclosure/scripts/export_3mf.py            # Bambu X1C 4-slot AMS .3mf (Z_min = 0.000 mm)
python3 hardware/enclosure/scripts/build_dummy_pcb.py       # 1:1 Rev A.1 Dummy PCB STLs, STEP & dry-fit .3mf (0.000000 mm^3)
python3 hardware/enclosure/scripts/render_enclosure_views.py
python3 hardware/enclosure/scripts/render_dummy_pcb_views.py
python3 -m unittest discover -s firmware/tests -v
```
