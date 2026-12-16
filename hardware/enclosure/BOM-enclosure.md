# Charm Rev A — Bucket 5 Enclosure & Mechanical BOM (`Concept A: Bronto Pebble`)

- **Baseline PCB Commit:** `3e5bef3dd4c3659680793743b24144c301748ff5` (Gate-A-GREEN 8-Layer `JLC08101H-3313` `1.00 mm`, `35.1 × 44.8 mm`, `W1-ZS-290` Zero-Solder)
- **Enclosure Envelope:** `37.60 × 47.30 × 14.20 mm` core (`41.20 × 50.50 × 14.20 mm` including crest & tail lanyard/screw lugs; fits full **`5.50 mm` `TY552325`** + `HW-04`/`HW-08` + `L_NFC1` + `1.15 mm` solid rear wall)
- **Environmental Sealing Policy (`post-091515`):** **NO IP54/55 waterproofing consumables.** Zero perimeter O-rings, zero RTV silicone, zero ePTFE acoustic membranes (`MK1` and `SPK1` are open acoustic ports), zero USB-C rubber plugs, and zero conformal coating.
- **Total Printed Mass:** **`5.71 g`** neat ASA (`1.07 g/cm³`) / **`5.40 g`** MJF PA12 (`1.01 g/cm³`) — plus **`~3.29 g`** mechanical hardware/adhesives/lanyard (`~9.00 g` total enclosure assembly).

---

## 1. Polymer & RF Safety Verdict

| Candidate Process / Polymer | Dielectric Constant $\varepsilon_r$ (2.4 GHz) | RF Safety (`ANT2`, `B2`, `L_NFC1`) | HDT ($T_g$) | Verdict |
| :--- | :---: | :--- | :---: | :--- |
| **Neat ASA (Bambu X1C + 4-Slot AMS)** | ~2.9–3.1 | **PASS** (0% carbon fiber, 0% glass fiber, zero conductive pigment) | ~95–100 °C | **PRIMARY (Home Proto / Multi-Color)** |
| **MJF PA12 Natural / Dyed (JLCPCB / Craftcloud)** | ~3.0–3.2 | **PASS** (neat nylon-12, zero conductive filler) | ~175 °C | **PROTO BATCH (`n = 5–100`)** |
| **PLA / PLA+** | ~2.7–3.0 | PASS | ~55–60 °C | **REJECTED** (warps in warm car / around `U3` LTE PA heat) |
| **ASA-CF / PETG-CF / PA-CF** | Conductive | **FAIL — FORBIDDEN** (detunes `ANT2` 2.4 GHz & `B2` 698–2690 MHz) | — | **HARD BAN** |

---

## 2. Bambu Lab X1C + 4-Slot AMS Filament Palette (CIEDE2000 Audited)

Computed directly against the **Concept A — Bronto Pebble** Dinobot color targets in CIE $L^*a^*b^*$ (`D65/2°`):

| AMS Slot | Role | Parts | Target Hex | Target CIE $L^*a^*b^*$ | Primary Neat ASA SKU (RF-Safe, 0% CF) | Actual Hex | $\Delta E_{00}$ | Fallback SKU |
| :---: | :--- | :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| **1** | **Terracotta Primary** | `01_front_shell`, `02_rear_shell`, `08_btn_sw2`, `09_btn_sw4` | `#DE7036` | `(59.3, 39.0, 50.3)` | **Polymaker PolyLite ASA Orange/Terracotta (`PA01016`)** | `#E06E35` | **0.77** | Bambu Lab ASA Orange (`45300`, $\Delta E_{00}=2.28$) |
| **2** | **Apricot Cream Accent** | `03_rear_belly_inlay`, `05_cam_trim_ring`, `07_btn_sw1_talk` | `#F5CBA0` | `(84.3, 9.0, 27.0)` | **Polymaker PolyLite ASA Natural / Warm Cream** | `#F0CFA6` | **2.70** | Polymaker PolyLite ASA Almond / Bambu ASA Warm White |
| **3** | **Burnt Sienna Detail** | `04_rear_dorsal_spots`, `10_slider_sw3_privacy` | `#A6481D` | `(42.5, 36.3, 42.7)` | **Polymaker PolyLite ASA Brown / Rust (`PA01021`)** | `#9E4722` | **2.04** | Bambu Lab ASA Red-Brown ($\Delta E_{00}=3.09$) |
| **4** | **Matte Black Optics** | `06_cam_inner_baffle` | `#1E1E22` | `(11.4, 1.0, -2.7)` | **Bambu Lab ASA Black (`45101`)** | `#1B1B1E` | **1.18** | Polymaker PolyLite ASA Black (`PA01001`) |

> **All 4 primary filament matches achieve $\Delta E_{00} \le 2.70$** (near-imperceptible visual match) using 100% neat, RF-transparent ASA with **zero** metallic/CF additives!

---

## 3. Printed Parts Inventory (10 Watertight STLs — `0` Open Edges, All Flush `Z = 0.00` in `.3mf`)

| ID | STL File (`hardware/enclosure/cad/stl/`) | AMS Slot | Solids | Triangles | Watertight | Volume ($\text{mm}^3$) | ASA Mass (g) | PA12 Mass (g) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `ENC-01` | `01_front_shell_terracotta.stl` | 1 | 1 | 5,096 | **YES** (`0` open) | 1,384.60 | 1.48 | 1.40 |
| `ENC-02` | `02_rear_shell_terracotta.stl` | 1 | 1 | 15,044 | **YES** (`0` open) | 3,838.60 | 4.11 | 3.88 |
| `ENC-03` | `03_rear_belly_inlay_cream.stl` | 2 | 1 | 104 | **YES** (`0` open) | 28.10 | 0.03 | 0.03 |
| `ENC-04` | `04_rear_dorsal_spots_sienna.stl` | 3 | 5 | 1,304 | **YES** (`0` open) | 12.40 | 0.01 | 0.01 |
| `ENC-05` | `05_cam_trim_ring_cream.stl` | 2 | 1 | 612 | **YES** (`0` open) | 28.90 | 0.03 | 0.03 |
| `ENC-06` | `06_cam_inner_baffle_black.stl` | 4 | 1 | 408 | **YES** (`0` open) | 7.50 | 0.01 | 0.01 |
| `ENC-07` | `07_btn_sw1_talk_cream.stl` | 2 | 1 | 236 | **YES** (`0` open) | 11.40 | 0.01 | 0.01 |
| `ENC-08` | `08_btn_sw2_snap_terracotta.stl` | 1 | 1 | 236 | **YES** (`0` open) | 9.80 | 0.01 | 0.01 |
| `ENC-09` | `09_btn_sw4_pwr_terracotta.stl` | 1 | 1 | 236 | **YES** (`0` open) | 9.80 | 0.01 | 0.01 |
| `ENC-10` | `10_slider_sw3_privacy_sienna.stl` | 3 | 1 | 236 | **YES** (`0` open) | 5.00 | 0.01 | 0.01 |
| **Total** | **`charm_bronto_pebble_x1c_ams.3mf`** | **4 slots** | **14** | **23,512** | **10/10 YES** | **5,336.10** | **5.71 g** | **5.40 g** |

---

## 4. Non-Printed Mechanical Hardware, Spacers & Adhesives (Zero IP54/55)

| ID | Component | Spec / MPN | Qty | Function / Z-Placement | Cost @ `n=1` | Cost @ `n=10` | Cost @ `n=100` |
| :--- | :--- | :--- | :---: | :--- | :---: | :---: | :---: |
| `HW-01A` | Axial Fasteners | **M1.4 × 6.0 mm** 304 SS Pan-Head (McMaster `96817A707`) | 2 | Crest `(6.80,-0.55)` & Tail `(-0.35,40.30)`; exact `6.00 mm` shank, `2.20 mm` engagement | $0.22 | $0.14 | $0.07 |
| `HW-01B` | Radial Fasteners | **M1.4 × 3.0 mm** 304 SS Pan-Head (McMaster `96817A702`) | 2 | East side-locks (`Y=12.68/38.20, Z=10.55`); exact `3.00 mm` shank, `2.55 mm` engagement, `0` coax breach | $0.22 | $0.14 | $0.07 |
| `HW-02` | Optical Window | **Ø7.96 × 1.00 mm** AR-coated quartz/borosilicate glass disc | 1 | `CAM1` lens protection (`Z=13.20..14.20`) in stepped `ENC-05` rebate | $0.85 | $0.60 | $0.35 |
| `HW-03` | **`F-05` Spacer** | **0.15 mm** Rogers Poron 4701-30 / Kapton frame (`29.6 × 37.4 mm`) | 1 | Behind `DISP1` shield (`Z=2.53..2.68`); frames `J4` (`0.80 mm`) over `0.90 mm` `F.Cu` ICs | $0.35 | $0.20 | $0.10 |
| `HW-04` | `BT1` Dielectric | **0.07 mm (1-mil)** Kapton PI film (`23.0 × 25.0 mm`, 3M 5413) | 1 | Insulates `BT1` & `HW-08` from `U3` (`EG800Q-NA`) shield (`Z=7.01..7.08`) | $0.15 | $0.08 | $0.04 |
| `HW-05` | `CAM1` Cushion | **4.88 mm** open-cell Poron block (`7.9 × 7.9 mm`) | 1 | `Z=2.75..7.63`; gently seats `OV5640` into rear baffle | $0.20 | $0.12 | $0.06 |
| `HW-06` | `SPK1` Preload | **0.45 mm** Poron foam pad (`14.2 × 7.2 mm`) | 1 | `Z=7.25..7.70`; gently preloads `SPK1` onto `B.Cu` springs | $0.15 | $0.08 | $0.04 |
| `HW-07` | `DISP1` PSA | **3M 467MP** 2 mil perimeter frame (`1.2 mm` wide) | 1 | Bonds `1.78"` `DISP1` cover glass (`33.6×41.2 mm`) into `ENC-01` | $0.25 | $0.15 | $0.07 |
| `HW-08` | `BT1` Pull-Tab | **3M 300LSE** / stretch-release strip (`10 × 22 × 0.15 mm`) | 1 | Modeled at `Z=7.09..7.24`; serviceable `5.50 mm` `TY552325` retention | $0.20 | $0.12 | $0.05 |
| `HW-09` | Lanyard (Opt.) | Ø1.8 mm braided charm cord w/ breakaway clasp | 1 | Tail hip `Ø2.2 mm` lanyard bore `(-1.75, 43.30)` | $0.75 | $0.45 | $0.25 |
| — | *IP54/55 Items* | *Gaskets, O-rings, ePTFE membranes, USB-C boot, RTV* | **0** | **Explicitly omitted per `post-091515`** | **$0.00** | **$0.00** | **$0.00** |

---

## 5. Total Bucket 5 Unit Economics Summary

| Volume Tier | Manufacturing Route | Printed Parts (incl. purge/service) | Mechanical HW & Adhesives | **Total Bucket 5 / Unit** |
| :--- | :--- | :---: | :---: | :---: |
| **`n = 1` (Home Proto)** | Bambu Lab X1C + 4-Slot AMS (Neat ASA, `~5.7 g` part + `~6 g` prime tower) | ~$0.42 (material) | $3.34 | **~$3.76** *(excl. spool capex)* |
| **`n = 10` (Pilot Batch)** | Bambu X1C full plate (4–6 sets/plate) **or** JLCPCB MJF PA12 (`~$11.50/set` + dye) | ~$0.42 (X1C) / ~$11.50 (MJF) | $2.08 | **$2.50** *(X1C)* / **$13.58** *(MJF PA12)* |
| **`n = 100` (Small Run)** | JLC3DP / Craftcloud MJF PA12 or 2-shot urethane cast | ~$6.11 | $1.10 | **~$7.21** |
