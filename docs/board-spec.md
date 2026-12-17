# Charm Option B Tier 3 — `1.78"` Stacked Watch (`W1` Final Rev A + `G1`) (`board-spec-v6-square.md`)

_Locked Final Rev A Krypton-remediated + `W1-ZS-290` zero-solder architectural specification (`v25 / 1.78" Stacked W1-ZS-290 + S2 - FP1 + G1 Standalone GPS — Zero-Solder Hand Assembly`, Dec 15, 2026) implementing the **`1.78"` Stacked `W1-ZS-290` + `S2` + `G1`** architecture: **watch-sized `37.6 × 47.3 × 13.35 mm` 3-tier stacked slab (`Display | PCB | Battery`)** (`13.05 mm` w/ legacy `502530`) built on a **`35.1 × 44.8 mm` 8-layer `JLC08101H-3313` `1.00 mm` ENIG PCB** (`78.4 µm` outer prepreg -> `0.115 mm` 50-ohm CPWG, dual pure monolithic `In1.Cu` + `In6.Cu` GND planes, `1,434.1 mm²` net FR4, **zero `BT1` PCB cutout**, `9.0 × 9.0 mm` `CAM1` through-cutout, `9.26 × 6.30 mm` `J1` bottom-right USB-C notch w/ `R0.40 mm` dogbones & `11.24 mm` `S1` pitch), **`DO0180FMST08` (`1.78"` `368 × 448` AMOLED + `2.5D` cover glass + `FT3168`/`CST820` touch, `2.67 mm` / `2.70 mm` w/ foam)** harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock)** mating **`CHIN-BAN GY071S034` (`C49451423`, `AXE534127` `C6863072` drop-in)**, **stacked zero-solder `TinyCircuits TY552325` (`290 mAh`, `5.5 × 23 × 25 mm`, factory JST-SH 1.0 mm 2P plug) mating `J_BT1` (`HCTL HC-1.0-2PLT`, `C2845370`, `Pin 1=GND`, `Pin 2=+VBAT`, `rot=180` on `B.Cu`, `228 mA` `~0.79C` charge + `R7` `10 kΩ` NTC)**, **100% FLUSH `5 MP` `OV5640-FF` DVP camera (`+4.90 mm` inner-lid margin, bottom-contact `J6` `k -> 25-k`, `3.0 V` `DOVDD`/`AVDD` via `FB1 120Ω@100MHz` + `1.5 V` `DVDD`)**, **`S2` internal hinged 4FF Nano-SIM (`J8` `XUNPU SMN-305-ARP7` `C720512`, active-LOW `AT+QSIMDET=1,0`, `ESD_SIM1` `ESDALC6V1W5` `C703691` on `B.Cu` beside `J8`, `0` consignment)**, **`G1` standalone multi-constellation GNSS (`U29` `AT6558R-5N32` + `F1` `TA0757A` SAW + `U30` `MAX2659ELT+T` LNA + `Y2` `1T026000VX` `C47018482` `1.8–3.3 V ±0.5 ppm` `26 MHz` TCXO + `Y3` `32.768 kHz` + `VDD_BK=+3V3` hot-start) sharing `J3` `U.FL` (`B2` `Bat Wireless BW4GFNX39-15B1` `C496569` `39.6 × 14.5 × 0.20 mm` wideband LTE+GNSS FPC, VNA-verified `VSWR ~2.0` @ `1575.42 MHz`) via cold-switched `U31` (`Infineon BGS12P2L6E6327` `C3312945`) RF SPDT + `L5` `27 nH` ESD shunt**, **`0` `FP1`/`J7`/`ATECC608B` (`ESP32-S3` Secure Boot v2 + Flash Encryption + `BLE + BMI270 + 3×3` swipe unlock)**, **`ESP32-S3FN8` (`C2913196`) + `APS6404L-3SQR-ZR` (`C3040877`) + `Y1` `S201640M9PF10PPM` (`C7420784` `40 MHz ±10 ppm`)**, `L_NFC1` `Molex 1462360111` (`C17350773`) ferrite NFC FPC (`13.57 MHz`) contacted solderlessly via **`J_NFC1`/`J_NFC2` (`YIYUAN YTC1P-6030-01`, `C5221285`, `9.0 mm` free / `7.50 mm` working H SMT pogo pins on exact `2.50 mm` c-c pitch `(16.20/18.70, 39.88)`)**, `MK1` `ICS-43434` in top acoustic border (`Y=3.30 mm`) + `U32` `TXU0102` `I_off` isolator, bottom mid-mount USB-C (`J1`), **PCBA reflow-soldered SMD ERM `M1` (`KOTL Z3OC1T8219731`, `C2894731`, `3.0 V` `11.0 × 4.6 × 3.60 mm`)** in east `B.Cu` bay `(29.10, 26.65)`, and soldered `32 GB` eMMC (`U_EMMC1`)._

---

## 0. Executive Summary & Evolution History (`Opt B` -> `Opt 2D` -> `L1a-S1` -> `1.78" Stacked W1`)

### 0.1 Why `ESP32-S3` Stayed `ESP32-S3FN8` (`0` Delta from Option 2D)
- **Option B (`v6` initial):** Used `ESP32-S3-PICO-1-N8R8` (`C7545129`, `33` free GPIOs after internal Octal PSRAM locks `GPIO26` + `GPIO33..37`) because `U16` (`HX6538-A` WLCSP65) handled all `12` camera DVP lines.
- **Option 2D (`v20`):** Dropped `U16` (`HX6538-A`, zero LCSC stock) so the ESP32-S3 drives the `24-pin` DVP camera directly (`+12` `LCD_CAM` wires = **`38/38` GPIOs**). Switched `U1` to discrete **`ESP32-S3FN8` (`C2913196`) + `APS6404L-3SQR-ZR` (`C3040877`, `8 MB` Quad PSRAM) + `T201640MFBDE2X` (`C20885029`, `40 MHz`)**, freeing `GPIO33–37` at `3.3 V`.
- **`1.78"` Stacked `W1` (`v22`, current baseline):** **ZERO `ESP32-S3` hardware or pinout change from Option 2D!** Keeps all `38/38` GPIOs (`ESP32-S3FN8` + `APS6404L` + `40 MHz` XTAL). *(Note: `ESP32-S3-PICO-1-N8R8` has only `33` GPIOs and is `-5` pins short for `S1`, whereas `N8R2` has only `2 MB` PSRAM — too tight for `5 MP` JPEG + LVGL + TLS; `S3-PICO-1-N8R8` only fits the optional `+ RV1103G1` `S2` variant.)*

### 0.2 `1.78"` Stacked `W1` Summary Scorecard

| Parameter | Prior `L1a-S1` (`1.93"` Cutout) | Locked **`1.78"` Stacked `W1` Final Rev A (`+S2 -FP1 +G1`)** | Root Physical Driver |
|---|---|---|---|
| **Outer Envelope** | `40.5 × 51.0 × 8.01 mm` (`38.0 × 48.5 mm` PCB w/ `BT1` cutout) | **`37.6 × 47.3 × 13.35 mm`** (`W1-ZS-290` `TY552325` + `1.00 mm` 8L PCB **`35.1 × 44.8 mm`**; **`13.05 mm`** w/ `502530`; **`12.05 mm`** w/ `402530`) | Watch-sized XY (`-1.4 mm` narrower than Apple Watch `46 mm` `39.0 × 46.0 mm`; `0.00 mm` XY growth from 6L->8L Option 2E); stacking `BT1` in Tier 3 eliminates the `BT1` PCB cutout (`1,455.6 mm²` net FR4) and keeps `OV5640-FF` **100% flush (`+4.50 mm` margin)**. |
| **Display & Touch (`DISP1`)** | `CFAL368448A0-0193DW` (`1.933"`, `19P` ZIF `C2889269`) | **`DO0180FMST08`** (`1.78"` `368×448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch, `33.60 × 41.20 × 2.55 mm` / `2.70 mm` w/ foam) harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock)** | Mates **`CHIN-BAN GY071S034` (`C49451423`, `18,355` stk @ `$0.166`, `0.77/0.80 mm` mated H)**; `J4.17 IM1=1` (`R62` PU), `J4.19 IM0=0` (`R63` PD -> `IM[2:0]=010` QSPI), `J4.16/18/20 TP_VDD=+3V3_DISP` (`+C95`), `J4.23/25/29/31=GND`, **Pins `6, 30, 32, 34` strictly `NC`**. |
| **Compute (`U1` + `U_PSRAM1`)** | `ESP32-S3FN8` + `APS6404L` + `40 MHz` | **`ESP32-S3FN8` + `APS6404L-3SQR-ZR` + `Y1` `S201640M9PF10PPM` (`C7420784` `±10 ppm`)**; Secure Boot v2 + Flash Enc (`0` `ATECC608B`) | `38/38` native `3.3 V` GPIOs + `8 MB` Flash + `8 MB` Quad PSRAM (`CONFIG_SPIRAM_MODE_QUAD=y`) + `C96 10 nF` HF `VDDA` bypass. |
| **Camera (`CAM1`)** | `OV5640-FF` `5 MP` (`8.5×8.5×5.10 mm`) | **`OV5640-FF` `5 MP` (`2592×1944` JPEG, `8.5 × 8.5 × 5.10 mm` 24P DVP)** in `9.0 × 9.0 mm` TL PCB cutout — **100% FLUSH (`+4.40 mm` inner-lid margin)** | Bottom-contact `J6` (`C2856821`) `k -> 25-k` pin remap; `U21` `RT9013-30GB` (`C130823` `+3V0_CAM` `DOVDD` + `FB1` `BLM15AG121SN1D` `0.19 Ω` / `C61` `AVDD` LC filter keeping `AVDD >= 2.93 V` + `U25 Ch1` PUs) sequenced ahead of `U27` `RT9013-15GB` (`C22435115` `+1V5_CAM` `DVDD`; `OV2640` disabled). |
| **Cellular & SIM (`U3`, `J8`, `U17`, `U31`)** | `EG800Q-NA` + `U4` `MFF2` (`DNP`) + `J3`/`B2` | **`EG800Q-NA` (`C20068931`) + `J8` `XUNPU SMN-305-ARP7` (`C720512`, `0` consignment) + `ESD_SIM1` `ESDALC6V1W5` (`C703691` `<=10 pF`) + `U17` `SN74AVC4T774RSVR` (`C779392`) + `U31` `BGS12P2L6E6327` (`C3312945`) + `L5` `27 nH` + `J3` `U.FL` -> `B2` `Bat Wireless BW4GFNX39-15B1` (`C496569`)** | `J8` `S/W` closes to `C5 GND` on card insert (active-LOW **`AT+QSIMDET=1,0`**); `B2` `BW4GFNX39-15B1` (`39.6 × 14.5 × 0.20 mm`, `3,453` LCSC stk, `120 mm` RG1.13 + IPEX-1) has primary datasheet VNA-verified **`VSWR ~2.0` (`RL ~-9.5 dB`, `~37%` eff) at `1575.42 MHz` GNSS L1** + `<=2.2` across LTE bands and conforms smoothly across the west inner sidewall + `4.5 mm` rear-lid perimeter lip; cold-switched `U31` SPDT (`40–54 dB` isolation). |
| **Standalone GPS (`G1`) & Unlock (`-FP1`)** | `FP1` `J7` SPI3 strip; `0` GPS | **`U29` `AT6558R-5N32` (`C500608`) + `F1` `TA0757A` (`C498204`) + `U30` `MAX2659ELT+T` (`C28043`) + `Y2` `1T026000VX` (`C47018482` `1.8–3.3 V ±0.5 ppm` `26 MHz` TCXO) + `Y3` `32.768 kHz` (`C32346`) + `L9` `MPL1608S2R2MHT` (`C98327` `750 mA` `I_sat`) + `U28` `TPS22916BYFPR` (`C2150095`)**; **`FP1` removed** | `U29.6 VDD_BK` on always-on `+3V3` for `<2 s` hot-start; `GPIO2/18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3`, `U26 P0.6` (`RF_SW_GNSS`); `0.00 mm` outer shell growth. |
| **Battery (`BT1`) & Zero-Solder Mating** | `501525` (`~150–180 mAh` in PCB cutout) | **`TinyCircuits TY552325` (`290 mAh`, `5.50 × 23.0 × 25.0 mm`, factory JST-SH 1.0 mm 2P plug)** in Tier 3 behind `0.20 mm` Kapton barrier mating **`J_BT1` (`HCTL HC-1.0-2PLT` `C2845370`, vertical top-entry `4.40 mm` H south of `BT1`, `Pin 1=GND`, `Pin 2=+VBAT`)**; `U5` `BQ24074` `R4=3.9 kΩ` (`228 mA` `~0.79C <= 1C`), `R3=3.4 kΩ` (`456 mA`), `EN2=+VSYS`, `R7` `10 kΩ` NTC (`C77131`), `PGOOD# -> U26 P0.7` | **Zero-solder bench assembly (`W1-ZS-290`):** `0` hand-solder joints! `J_BT1` vertical top-entry mates `TY552325` plug directly (JST `Pin 1=GND/Black` west `16.950`, `Pin 2=+VBAT/Red` east `17.950` on `B.Cu rot=180`, verified on primary `C2845370` PDF + TinyCircuits `ASR00007` & `ASL2112`). Legacy `502530` (`12.85 mm`) or `W3` `502535` (`400 mAh`) remain optional envelope variants. |
| **BOM & Placement (`F.Cu` vs `B.Cu`)** | `U7/U8/MK1` on `F.Cu` (`<= 1.00 mm`) | **`234` populated SMT parts (`81` feeders [`23B+58E`] / `1,155` joints / `0` consignment — includes `J_BT1` `C2845370`, `M1` `C2894731`, `J_NFC1/J_NFC2` `C5221285`) + `3` loose LCSC (`SPK1` spring-contact, `L_NFC1` pogo-contact, `B2` U.FL snap = `85/85` LCSC SKUs incl. DNP in stock) + `2` DNP (`C53/C54`) + `4` bench modules (`243` BOM refs) + `8` PCB-only (`FID1..6`, `TP_BOOT1`, `TP_NTC1`)** | `MK1` relocated to top `F.Cu` acoustic border (`Y=3.30 mm`, `F.CrtYd 1.35..5.25` strictly inside `PCB_Y1=1.25`, `F.Fab 1.55..5.05 < 5.10` CG, port `@ Y=2.59 mm` outside `DISP1` OLED `Y>=6.50` & `SPK1` `Y>=3.22`); `SPK1 ∩ BT1 = 0.00 mm²`, `M1 ∩ BT1 = 0.00 mm²`; 7-sheet `kicad-cli sch erc` = `0` errors / `0` warnings. |

---

## 1. Mechanical Envelope, Cutout XY Partitioning & Z-Stack Math

### 1.1 Outer Watch Envelope & Alternatives (`W1`, `W2`, `W3`)
- **`W1` (Locked Primary — 8L Option 2E):** **`37.6 × 47.3 × 13.35 mm`** (`W1-ZS-290` `TY552325` + `1.00 mm` JLCPCB 8L `JLC08101H-3313` PCB; **`13.05 mm`** w/ `502530`; **`12.05 mm`** w/ `402530`) using the unchanged **`35.1 × 44.8 mm`** PCB (`1.25 mm` non-conductive perimeter wall; `0.00 mm` XY change). (`-1.4 mm` narrower than Apple Watch `46 mm` `39.0 × 46.0 × 9.7 mm`, `-1.65 to -1.95 mm` thinner than Waveshare `1.8"` `15.0 mm` case.)
- **`W3` (US-Stocked UL1642 Battery Variant):** **`38.6 × 47.3 × 13.05 mm`** (`36.1 × 44.8 mm` PCB, `1,500.4 mm²` net FR4) widens XY by `+1.0 mm` to seat **SparkFun `PRT-13851` `502535` (`400 mAh` UL1642, `5.20 × 25.00 × 35.30 mm`)** horizontally in Tier 3 (`Z >= 2.60 mm` behind `B.Cu`, clearing `1.40 mm` `SW1..4` bodies).
- **`W2` (Reference `46 mm` Watch Height):** `37.6 × 46.0 × 12.05 mm` (`502530`) requires a custom `<= 40.0 mm` cover lens (Waveshare's harvested `41.20 mm` `2.5D` cover glass overhangs `46.0 mm` by `-0.25 mm` unless keeping `46.8–47.3 mm`).

### 1.2 Exact `W1` PCB Cutouts, Keepouts & `0`-Overlap Placement (`35.1 × 44.8 mm`)
*Coordinates verified `0`-overlap & `0`-OOB across the `35.1 × 44.8 mm` 8L `JLC08101H-3313` board (243 BOM refs + 8 PCB-only items; Wave 1 Krypton footprint/schematic baseline, 8L zero-solder re-route):*

| Zone / Cutout / Bay | Exact Coordinates (`mm`, `0,0` = Outer Top-Left; PCB `1.25..36.35, 1.25..46.05`) | Area / Span | Contents & Placement Rules |
|---|---|---|---|
| **1. `DISP1` (`DO0180FMST08`)** | CG: `(2.00, 5.10) .. (35.60, 46.30)` / Shield: `(3.50, 6.50) .. (34.11, 44.90)` | `33.60 × 41.20` / `30.61 × 38.40` | `1.50 mm` `2.5D` CG + `1.02 mm` OLED/CTP shield + `0.15 mm` rear foam (`2.70 mm` max Tier 1); bottom-biased to leave **`5.15 mm`** top RF + `MK1` acoustic clear band. |
| **2. `CAM1` (`OV5640-FF`) Cutout** | `(2.05, 2.05) .. (11.05, 11.05)` (`9.0 × 9.0 mm` TL PCB cutout, `R >= 0.8 mm`) | `81.00 mm²` | Through-cutout holding `OV5640-FF` (`8.5 × 8.5 × 5.10 mm`) seated on a `~2.5–4.0 mm` Poron spacer behind `DISP1`; bottom-contact `J6` (`k -> 25-k`) sits immediately south on `B.Cu`. |
| **3. `J1` USB-C Bottom Notch** | `(24.87, 39.75) .. (34.13, 46.05)` (`9.26 × 6.30 mm` BR PCB notch + `R0.40 mm` dogbones) | `~59.0 mm²` PCB notch | Mid-mount `MC-109-C16-EP16` (`>= 9.24 mm` clearance, exact `S1` `11.24 mm` c-c [`±5.62 mm`] at `Y=+1.15/+5.15 mm` [`4.00 mm` spacing] w/ `0.60 mm` oval slots, `+0.49 mm` Cu-to-notch & `+0.73 mm` Cu-to-`PCB_X2`, `3.16 mm` body) centered `@ X=29.50, Y=39.20 mm` (`Z <= 2.60 mm` behind `B.Cu`). |
| **4. `ANT2` Top-Right Keepout** | `(28.35, 1.25) .. (36.35, 6.40)` (`8.00 × 5.15 mm`) | `41.20 mm²` | Ground-free 8L keepout for `2450AT42A100E` (`C2917719`). **`OLED_shield ∩ ANT2 = 0.00 mm²`**, **`BT1 ∩ ANT2 = 0.00 mm²`**, **`SPK1 ∩ ANT2 = 0.00 mm²`**. |
| **5. `MK1` + `SPK1` Top Acoustic Band** | `MK1`: `(12.62, 3.30)` `F.Cu` (port `@ (12.62, 2.59)`); `SPK1`: `(19.30, 7.55)` `B.Cu` (`Y=3.22..11.85`) | `~133 mm²` | `MK1` `ICS-43434` (`F.CrtYd Y=1.30..5.29` inside `PCB_Y1=1.25`, `F.Fab 1.55..5.05 < 5.10` CG) `Ø0.80 mm` port opens unobstructed north of `SPK1` & `DISP1` (`C57` `100 nF` `+3V3_AUDIO` local bypass at `B.Cu (14.40, 2.50)`, `3.44 mm` from `MK1.5`); `SPK1` `HDK-150808ZA-8P` (`±6.875 mm` opposite-end spring pads) sits strictly above `BT1` (`0.00 mm²` overlap). |
| **6. `BT1` (`TY552325`) + `J_BT1` + `J_NFC1/2` + `L_NFC1` + `B2`** | `BT1`: `(3.50, 12.05) .. (26.50, 37.05)`; `J_BT1`: `(17.45, 43.47)` `B.Cu`; `J_NFC1/2`: `(16.20, 39.88)` & `(18.70, 39.88)` `B.Cu` (`2.50 mm` c-c pitch mating `1.50 mm`-wide `L_NFC1` pads); `M1`: `(29.10, 26.65)` `B.Cu` east bay; `L_NFC1`: `23.0 × 27.3 × 0.27 mm` on `BT1` rear; `B2`: `39.6 × 14.5 × 0.20 mm` west wall + rear lip | `23.0 × 25.0 × 5.50 mm` | Stacked behind `B.Cu` (`U3` `2.40 mm` max) with **zero PCB cutout**; factory JST-SH 1.0 mm plug drops vertically into `J_BT1` (`HCTL HC-1.0-2PLT` `C2845370`, `4.40 mm` H south of `BT1`, `rot=180`, JST `Pin 1=GND` west `16.950`, `Pin 2=+VBAT` east `17.950`); `M1` (`KOTL Z3OC1T8219731` `C2894731`, `3.60 mm` H) sits in the freed east `B.Cu` bay `(29.10, 26.65)` (`M1 ∩ BT1 = 0.00 mm²`); ferrite-backed `L_NFC1` (`Molex 1462360111`) presses directly onto `J_NFC1`/`J_NFC2` (`YTC1P-6030-01` `C5221285`, `9.0 mm` free / `7.50 mm` working H pogos at `2.50 mm` c-c pitch); `B2` (`BW4GFNX39-15B1`, VNA `VSWR ~2.0` @ `1575 MHz`) conforms smoothly inside the west inner sidewall + rear-lid perimeter lip. |
| **7. Rigid `8L` PCB (`F.Cu` / `B.Cu`)** | `35.1 × 44.8 mm` (`1,434.1 mm²` net FR4 after `CAM1` + `J1` cutouts; `FID1..3` `F.Cu` + `FID4+FID6` `B.Cu`) | **`234` SMT + `2` DNP + `10` mech/fid** | **`F.Cu` (`<= 0.90 mm` under `DISP1`; `MK1` `0.98 mm` & `U12`/`U21`/`Q1` `1.10–1.15 mm` in `Y<5.10` clear band above `DISP1`):** `J4` (`0.80 mm`), `U1` (`0.85 mm`), `U_EMMC1` (`0.80 mm`), `U_PSRAM1` (`0.55 mm`), `Y1` (`S201640M9PF10PPM` `0.50 mm`), `U5` (`0.90 mm`), `U6` (`0.75 mm`), `U9` (`0.80 mm`), `U10` (`0.80 mm`), `U11` (`0.55 mm`), `U13` (`0.75 mm`), `U15`/`U26` (`0.75 mm`), `U17` (`0.55 mm`), `U18`/`U24`/`U28` (`0.50 mm`), `U23`/`U32` (`0.90 mm`), `U29` (`0.90 mm`), `Y2` (`1T026000VX` `0.70 mm`), `Y3` (`0.90 mm`), `Q1` (`1.10 mm`), `Q3`/`Q4` (`0.50 mm`), `MK1` (`0.98 mm`), `U12` (`1.10 mm`), `U21` (`1.15 mm`). **`B.Cu` (`<= 2.40 mm` under `BT1`):** `U3` (`2.40 mm`), `CBULK1..5` (`10 V` `T520` polymer `2.10 mm`), `L1`/`L2` (`2.00 mm`), `M1` (`KOTL Z3OC1T8219731` `C2894731` `3.60 mm` SMD ERM bar in freed east `B.Cu` bay `(29.10, 26.65)` outside `BT1`), `J_BT1` (`HC-1.0-2PLT` `C2845370` `4.40 mm` vertical top-entry south of `BT1`, `rot=180`), `J_NFC1`/`J_NFC2` (`YTC1P-6030-01` `C5221285` `9.0 mm` free / `7.50 mm` working H pogos at `2.50 mm` c-c pitch), `J6` (`1.50 mm`), `J8` (`1.40 mm`), `ESD_SIM1` (`ESDALC6V1W5` `C703691` `1.10 mm` beside `J8`), `SW3` (`1.40 mm`), `SW1`/`SW2`/`SW4` (`1.35 mm` outward `+X`), `J3` (`1.25 mm`), `U27` (`1.15 mm`), `U25` (`0.80 mm`), `U7`/`U8` (`1.00 mm`), `F1` (`0.60 mm`), `U30` (`0.55 mm`), `U31` (`0.31 mm`), `SPK1` (`2.50/3.00 mm` above `BT1`). |

### 1.3 Verified Zone-by-Zone Z-Stack Budget (`13.35 mm` `W1-ZS-290` / `13.05 mm` `502530`, Flush `5 MP`)

| Stack Layer | Battery + PCB Zone (`TY552325` `W1-ZS-290`) | `CAM1` (`OV5640-FF` Through-Cutout) | `SPK1` (Top-Center Above `BT1`) | `J1` USB-C Notch |
|---|---|---|---|---|
| **Tier 1 — Front Display (`DISP1`)** | `2.70 mm` (`1.50` CG + `1.02` OLED + `0.15` foam) | `2.70 mm` (`DISP1` front face) | `2.70 mm` | `2.70 mm` |
| **Tier 2a — `F.Cu` Thin Side** | **`0.90 mm` max** (`U1`, `J4` mated `0.80`, `U5`, `U23`, `U_EMMC`) | *Cutout (`0 mm` PCB)* | `0.90 mm` | *Notched* |
| **Tier 2b — 8-Layer FR4 Core** | **`1.00 mm`** *(`JLC08101H-3313` ENIG + POFV)* | *Cutout (`0 mm` PCB)* | **`1.00 mm`** | *Notched (`0 mm`)* |
| **Tier 2c — `B.Cu` Tall Side** | **`2.40 mm` max** (`U3` `EG800Q-NA`; `M1` `3.60 mm` in east `B.Cu` bay `(29.10, 26.65)`; `J_NFC1/2` `9.0 mm` free / `7.50 mm` working H at `2.50 mm` c-c pitch) | **`5.10 mm`** (`OV5640-FF` in `Z=2.70..7.80 mm`) | **`3.00 mm`** (`2.50` body + `0.50` sponge -> `Z=7.60 mm`) | **`3.16 mm`** (`Z <= 6.96 mm`) |
| **Tier 3 — Barrier + `BT1` (`TY552325`)** | `0.20 mm` Kapton/air + **`5.50 mm`** (`TY552325`; `5.20 mm` w/ `502530`) | *Air / clear behind rear lid* | *Clear above `BT1`* | *Clear* |
| **Rear Housing Lid** | `0.65 mm` (`inner face @ 12.70 mm`) | `0.65 mm` (flush optical window) | `0.65 mm` (speaker vents) | `0.65 mm` |
| **Zone Total (`13.35 mm` Env)** | **`13.35 mm`** (`13.05 mm` w/ `502530`; `12.05 mm` w/ `402530`) | **`7.80 mm` stack -> `+4.90 mm` inner-lid FLUSH margin!** | **`8.25 mm` (`7.60 mm` internal) -> `+5.10 mm` spare** | **`+5.74 mm` spare** |

---

## 2. Core Compute, Memory & Soldered eMMC (`U1`, `U_PSRAM`, `Y1`, `U_EMMC`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U1` | **`ESP32-S3FN8`** | `C2913196` (`2,137` stock, `$3.30`) | `QFN-56 7.0 × 7.0 × 0.85 mm` SoC integrating **`8 MB` internal Quad SPI Flash** (`SPICS0`, `SPIHD/WP/CLK/Q/D` = `GPIO27..32`). Because `ESP32-S3FN8` has no internal Octal PSRAM, **`GPIO33–GPIO37` remain completely free `3.3 V` GPIOs**, yielding **`38` usable GPIOs** (`GPIO0–21`, `GPIO33–48`). Native `GPIO19/20` USB-Serial/JTAG handles console + flashing (reclaiming `GPIO43/44`). `LNA_IN` feeds `ANT2` via a `50 Ω` `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). *(Zero delta from Opt 2D.)* |
| `U_PSRAM` | **`APS6404L-3SQR-ZR`** | `C3040877` (`816` stock, `$4.91`) | `USON-8L 2.0 × 3.0 × 0.55 mm` **`8 MB` (`64 Mbit`) `3.3 V` Quad SPI PSRAM** (`133 MHz` max, `80 MHz` ESP-IDF `CONFIG_SPIRAM_MODE_QUAD=y`). Wired to `U1` SPI1 (`SPICS1` `GPIO26` + `10 kΩ` PU to `VDD_SPI`, `CLK -> SPICLK/GPIO30`, `SI/SIO0 -> SPID/GPIO32`, `SO/SIO1 -> SPIQ/GPIO31`, `SIO2 -> SPIWP/GPIO28`, `SIO3 -> SPIHD/GPIO27`, `VDD -> VDD_SPI 3.3 V` with `GPIO45` strapped `LOW` via `10 kΩ` PD). Preserves full `8 MB` Flash + `8 MB` PSRAM parity! |
| `Y1` | **SST `S201640M9PF10PPM`** | `C7420784` (`2,676` stock, `$0.109`) | `SMD2016-4P` (`2.0 × 1.6 × 0.50 mm`), `40 MHz`, `C_L = 9 pF`, **`±10 ppm` initial / `±10 ppm` temp** (meets Espressif ESP32-S3 RF spec; replaces `±20 ppm` `T201640MFBDE2X`). Paired w/ `2 × 12 pF` C0G (`C1547`, `C_L ≈ 12/2 + 3 = 9 pF`) + `24 nH` harmonic filter `XTAL_L1` (`C74301` `SDCL1005C24NJTDF`) on `XTAL_P`. |
| `U_EMMC1` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** | `C2803245` (`728` stock, `$30.07`) | `FBGA-153 11.5 × 13.0 × 0.80 mm` (`<= 0.90 mm`). Configured for `3.3 V VCC` & `3.3 V VCCQ` (zero level shifter) in **1-bit SDMMC** mode (`EMMC_CLK` `GPIO21`, `EMMC_CMD` `GPIO38`, `EMMC_D0` `GPIO39` -> `5 MB/s` @ `40 MHz`), outer-2-row BGA balls only. |
| `J1` | **Hanbo `MC-109-C16-EP16`** | `C22374573` (`3,833` stock, `$0.242`) | Bottom-edge mid-mount 16-pin USB-C (`3.16 mm` H) in `9.26 × 6.30 mm` bottom-right notch (`+R0.40 mm` dogbones, exact `S1` `11.24 mm` c-c [`±5.62 mm`] at `Y=+1.15/+5.15 mm` [`4.00 mm` spacing], `0.60 mm` oval slots; `CC1/CC2` `5.1 kΩ` `Rd`, `VBUS` -> `U5`, `D+/D-` -> `GPIO19/20`). |
| `ESD_USB1`, `ESD_CC1/2` | **`USBLC6-2SC6`** (`C7519`) + `2×` **`PESD5V0S1BL,315`** (`C84374`) | `7,540` / `64,329` stock | USB 2.0 `D+/D-` & `VBUS` ESD (`SOT-23-6L`) + low-capacitance bidirectional `±15 kV` TVS diodes on `USB_CC1`/`USB_CC2` (`SOD-882`). |

---

## 3. Display & Touch (`DISP1`, `TP1`, `J4`, `U24`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `DISP1` | **Waveshare `1.78"` `DO0180FMST08` (`368 × 448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch)** | Harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock)** (`RP2350-Touch-AMOLED-1.8-EN` `$25.99` OOS; US Prime `B0DSVK5576` `$39.99`) | `33.60 × 41.20 × 1.50 mm` `2.5D` CG + `30.61 × 38.40 × 1.02 mm` cell + `0.15 mm` rear foam = `2.67 mm` (`2.70 mm` Z-budget); `SH8601` (`x_gap=0`) + `FT3168` (`0x38`) on V1, or `CO5300AF-05` (`x_gap=16`) + `CST820` (`0x15`) on rev `2026-11-24+` / C6-1.8. **Single `3.3 V` supply** (`Pin 24 VCI` + `Pin 26 VDDIO` -> `U24` `+3V3_DISP`). |
| `J4` | **`CHIN-BAN GY071S034`** (`34P 0.40 mm` B2B socket, **`0.77 mm` / `0.80 mm` mated H**, `F.Cu`) | **`C49451423` (`18,355` stock, `$0.1659`)** *(exact drop-in: Panasonic `AXE534127` `C6863072`)* | Mates `DO0180FMST08` `AXE534124` plug. **Krypton-verified 34P + 4-shield pinout (`SPEC-DO0180FMST08` + `ws_s3`/`ws_rp` schematics):** `1=LCD_RST_N` (`U15 P0.0`, `R73 100k` PD), `2=LCD_TE` (`U15 P1.2`, `R70 100k` PD; `0x34 TEOFF` at init), `3=GND`, `4=GND`, `5=OLED_D0` (`GPIO4`), `6=NC`, `7=OLED_D1` (`GPIO5`), `8=TP_SCL` (`U25 SC2`), `9=OLED_SCLK` (`GPIO9`), `10=TP_SDA` (`U25 SD2`), `11=OLED_CS_N` (`GPIO8`, `10 kΩ` PU), `12=TP_INT_N` (`U15 P1.3`, `10 kΩ` `R61` PU to `+3V3_DISP`), `13=OLED_D2` (`GPIO6`), `14=TP_RST_N` (`U15 P0.1`, `R74 100k` PD), `15=OLED_D3` (`GPIO7`), **`16=+3V3_DISP` (`TP_VDD`)**, **`17=OLED_IM1` (`10 kΩ` `R62` PU to `+3V3_DISP`)**, **`18=+3V3_DISP` (`TP_VDD`)**, **`19=OLED_IM0` (`10 kΩ` `R63` PD to `GND` -> `IM[2:0]=010` QSPI)**, **`20=+3V3_DISP` (`TP_VDD`, `+C95 100 nF`)**, `21=GND`, `22=DSI_PWR_EN` (`10 kΩ` `R48` PU to `+3V3_DISP`), `23=GND`, `24=VCI` (`+3V3_DISP`), `25=GND`, `26=VDDIO` (`+3V3_DISP`), `27=GND`, `28=GND`, `29=GND`, **`30=NC`**, `31=GND`, **`32=NC`**, `33=GND`, `34=NC`, `35..38=GND` (4 shield tabs). **CRITICAL:** Pins `6, 30, 32, 34` strictly `NC` (`30/32` carry internal `ELVDD/ELVSS`). |
| `U24` | **`TPS22916BYFPR`** | `C2150095` (`12,247` stock, `$0.1756`) | Ultra-thin `DSBGA-4` (`0.78 × 0.78 × 0.50 mm`, `0.40 mm` pitch, `A1=VOUT, A2=VIN, B1=GND, B2=ON`, `2 A` / `18 mΩ`) `3.3 V` load switch gating `DISP1` (`VCI`, `VDDIO`, `TP_VDD`, `DSI_PWR_EN`, `IM1`, `TP_INT_N`) + `U25 Ch2` `R35/R36` `4.7 kΩ` pull-ups via `U15 P0.5` (`DISP_PWR_EN`, `100 kΩ` PD -> `< 0.5 µA` sleep). |

---

## 4. Cellular Cat-1 bis, `S2` Hinged Nano-SIM (`J8`), Shared `U31` RF Switch & `G1` Standalone GNSS

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U3` | **Quectel `EG800QNALC-N03-SNNSA` (`EG800Q-NA`)** | `C20068931` (`181` stock, `$15.03`) | `17.7 × 15.8 × 2.40 mm` LGA-109 (`B.Cu`, governs `<= 2.40 mm` under `BT1`). North America **LTE Cat-1 bis** (`B2/B4/B5/B12/B13/B66`, **`10 Mbps DL / 5 Mbps UL`**, **single antenna**), `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep (`CFUN=0`) / `4.5 mA` idle, up to **`~2.0 A` TX burst**. `1.8 V` digital I/O domain (`VDD_EXT`). `Pin 79 USIM_DET` -> `J8 S/W`. |
| `U17` | **`SN74AVC4T774RSVR`** | `C779392` (`111,341` stock, `$0.521`) | `4-bit` dual-supply `1.8 V <-> 3.3 V` translator (`UQFN-16`, `1.8 × 2.6 × 0.55 mm` -> `F.Cu <= 0.90 mm`) for **2-wire `UART1` (`TX/RX`; `RTS/CTS` dropped)** — `OE#=GND`, `DIR1=+1V8_CELL`, `DIR2=GND`, unused Ch3/Ch4 inputs grounded. |
| `U23` | **`TXU0102DCUR`** | `C5217871` (`6,142` stock, `$0.856`) | `2-bit` push-pull `1.8 V -> 3.3 V` translator (`VSSOP-8`, `0.90 mm` -> `F.Cu`) for `MODEM_RI_N` & `MODEM_STATUS`. |
| `Q3`, `Q4` | **`2N7002KN`** | `C49009905` (`14,547` stock, `$0.0218`) | `DFN1006-3L` (`1.0 × 0.6 × 0.50 mm`, `F.Cu`) low-side drivers for `U3 PWRKEY` (`U26 P0.2`, `100 kΩ` PD) & `U3 RESET_N` (`U15 P0.6`). |
| `J8`, `ESD_SIM1/2` | **`XUNPU SMN-305-ARP7`** (`C720512`, `B.Cu 1.40 mm`) + **`ESDALC6V1W5`** (`C703691`, `<=10 pF`) + **`PESD5V0S1BL`** (`C84374`) | `40,613` / `8,669` / `64,329` stock (`$0.203` / `$0.114` / `$0.033`) | **`S2` internal hinged 4FF Nano-SIM socket (`13.0 × 14.1 × 1.40 mm`, `GND/SW` tabs at `Y=-2.95/+5.85 mm`, `0` consignment)**. `J8 S/W` is normally-open without card (`R52 100 kΩ` PU to `+1V8_CELL`) and **closes to `C5 GND` (active-LOW) when card is inserted** -> `U3 Pin 79 USIM_DET` (**`AT+QSIMDET=1,0`**), with `22 Ω` `R44–R46`, `10 kΩ` `R47` PU, `100 nF` `C51`, ultra-low-cap `ESDALC6V1W5` (`6–10 pF`, replacing `90 pF` `ESDA6V1W5`), and `ESD_SIM2` on `USIM_DET`. |
| `J3`, `B2`, `L5` | **Hirose `U.FL-R-SMT-1(10)`** (`C88373`) + **`Bat Wireless BW4GFNX39-15B1`** (`C496569`) + **`LQG15HS27NJ02D` `27 nH`** (`C12669`) | `J3`: `47,480` stk (`$0.207`); `B2`: `3,453` LCSC stk (`$0.591`); `L5`: `40,278` stk (`$0.018`) | `J3` (`B.Cu`) feeds `U31 RFIN` via `C76` (`100 pF`) with `L5` `27 nH` shunt to `GND` for `±8 kV` IEC 61000-4-2 RF-port ESD. Compact **`BW4GFNX39-15B1`** (`39.6 × 14.5 × 0.20 mm` adhesive FPC, `120 mm` `Ø1.13 mm` RG1.13 + IPEX-1/U.FL, `700–2700 MHz`) has primary datasheet VNA-verified **`VSWR ~2.0` (`RL ~-9.5 dB`, `~37%` eff) at `1575.42 MHz` GNSS L1** and `<= 2.2` VSWR across LTE B2/B4/B5/B12/B13/B66 (replacing oversize `90.4 × 15.0 mm` `FXUB16` & high-VSWR `AICF002`); conforms smoothly inside the `44.8 × 9.5 mm` west inner sidewall + `4.5 mm` rear-lid perimeter lip with `0.00 mm` outer shell growth (coax custom-shortened to `45–60 mm` at production; ships inside LCSC box). |
| `U31` | **Infineon `BGS12P2L6E6327` RF SPDT** | `C3312945` (`3,966` stock, `$0.370`) | `TSLP-6-4` (`0.70 × 1.10 × 0.31 mm`, `B.Cu`), `+38.5 dBm` cold-switched RF SPDT sharing `J3`/`B2` between **`RF1` (`U3` LTE via `C52 100pF` + `L4 0R`, boot default `CTRL=0` via `R68 10k` PD + `C93 100pF`)** and **`RF2` (`G1` GNSS via `C77 100pF`, `CTRL=1` from `U26 P0.6 RF_SW_GNSS`, `C92 100pF` VDD bypass)**. Chosen over passive diplexer because `1575.42 MHz` GPS L1 vs `1710 MHz` LTE B4/B66 UL (`8.2%` guard) needs `40–54 dB` isolation (`+23 dBm` -> `-17 dBm` at `F1`); firmware enforces cold-switch interlock (`AT+CFUN=4` + `25 ms` before `CTRL=1`). |
| `U28` | **`TPS22916BYFPR`** (`+3V3_GNSS` gate) | `C2150095` (`12,247` stock, `$0.1756`) | `DSBGA-4` (`0.40 mm` pitch, `0.50 mm` H, `F.Cu`), driven by `U15 P0.7 GNSS_PWR_EN` (`100 kΩ` `R64` PD) -> `<1 µA` GNSS off current. |
| `F1`, `U30` | **`TST TA0757A` SAW** (`C498204`) + **`MAX2659ELT+T` LNA** (`C28043`) | `2,181` / `13,987` stock (`$0.244` / `$1.292`) | `1575.42 MHz` SAW (`>40 dB` LTE rejection, `B.Cu 0.60 mm`, top-view verified `C=IN, A=(+0.5875,-0.2875)=OUT, B/D/E=GND`) -> `C78 470pF` + `L7 6.8nH` (`C82919`) -> `MAX2659ELT+T` (`20.5 dB` gain, `0.8 dB NF`, `B.Cu 0.55 mm`, `C80 33nF`) -> `C79 100pF` + `L8 6.2nH` (`C668465`) -> `U29.40 RF_IN`. |
| `U29`, `Y2`, `Y3`, `L9` | **`AT6558R-5N32`** (`C500608`) + **`HXC 1T026000VX`** (`C47018482`) + **`Q13FC13500004`** (`C32346`) + **`MPL1608S2R2MHT`** (`C98327`) | `5,477` / `2,610` / `461,405` / `53,771` stock (`$0.735` / `$0.512` / `$0.148` / `$0.066`) | Multi-constellation `GPS + BeiDou + GLONASS` SoC (`QFN-40 5.0 × 5.0 × 0.90 mm`, `F.Cu`), **`Pin 6 VDD_BK` + `C89` on always-on `+3V3` (`~7–12 µA` backup for `<2 s` hot-start RTC/BBR)**, wide-supply **`1.8–3.3 V ±0.5 ppm` `26 MHz` TCXO `1T026000VX`** (`C91 1nF`; replaces `2.94 V`-max `1XXD26000MAA`), `32.768 kHz` RTC crystal (`C74/C75 22pF`), core buck `L9 2.2µH` (`I_sat=750 mA >= 500 mA`) + `C81 4.7µF`. Wired to `UART2` (`GPIO2 RXD`, `GPIO18 TXD` via `22 Ω` `R65/R66`), `U15 P1.1` (`1PPS`, `R69 100k` PD), and `U26 P0.3` (`RST_N`, `R67 10k` PU to `+3V3_GNSS`). |
| `ANT2` | **Johanson `2450AT42A100E`** | `C2917719` (`1,376` stock, `$0.969`) | `5.0 × 2.0 × 1.1 mm` `2.4 GHz` Wi-Fi/BLE ceramic antenna in the **Top-Right keepout (`X=28.35..36.35, Y=1.25..6.40`, `8.00 × 5.15 mm`)** (`0.00 mm²` overlap with `DISP1` shield, `BT1`, or `SPK1`), fed from `U1 LNA_IN` via `50 Ω` CPWG + `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). |

---

## 5. Unlock & Hardware Security (`-FP1`), Flush `5 MP` `OV5640-FF` Camera (`CAM1`), Audio, Sensors & NFC

- **Unlock & Hardware Security (`0` `FP1`, `0` `ATECC608B`):**
  - Top-edge `FP1` / `J7` / `Q5` / `Q6` / `SPI3_HOST` and external `ATECC608B` are **removed** in Final Rev A (`GPIO2`/`GPIO18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3` now drive **`G1` `AT6558R-5N32` GNSS**; `GPIO45` retains its `10 kΩ` `R56` PD strapping resistor).
  - Device security relies on **`ESP32-S3FN8` hardware Secure Boot v2 + Flash Encryption** (protecting NVS secrets, Wi-Fi/LTE credentials, and salted pattern hashes at rest) paired with **`BLE` proximity auto-unlock + `BMI270` (`U10`) IMU motion-hold + `3×3` Android-style touchscreen swipe pattern** (`TP1` on `DISP1`) with a 4-digit touch PIN fallback.
- **Direct 8-Bit DVP `5 MP` Flush Camera (`CAM1`, `J6`, `U18`, `U21`, `U27` — Zero `HX6538-A`):**
  - **`5 MP` `OV5640-FF` (`2592 × 1944` JPEG, `8.5 × 8.5 × 5.10 ± 0.20 mm` bare `24P` `0.5 mm` DVP flex, e.g. `FD5640 500W-V11` / `Adafruit 5839`)** seated in the `9.0 × 9.0 mm` top-left PCB through-cutout (`Z=2.70..7.80 mm` = **`+4.90 mm` inner-lid FLUSH margin** in `13.35 mm` `W1-ZS-290` shell!) and plugged into `B.Cu`-mounted **`J6` (`FPC-05F-24PH15`, `C2856821`, `840` stock, `1.50 mm` H, bottom-contact)** immediately south of `CAM1`.
  - **Camera Rail & Sequencing (`OV5640-FF` only; `CONFIG_OV2640_SUPPORT=n`):** `U21` is **`3.0 V` `RT9013-30GB(Z00)` (`C130823`, `5,075` stock, `500 mA` `SOT-23-5`)** feeding `+3V0_CAM` (`DOVDD` + `U25 Ch1` `R53/R54` `4.7 kΩ` SCCB PUs, keeping `3.28 V` `XCLK <= DOVDD + 0.3 V`) and `FB1` (`BLM15AG121SN1D`, `C85812`, `120 Ω @ 100 MHz`, `0.19 Ω` DCR -> `<10 mV` drop at `50 mA` peak `I_AVDD`, `CAM_AVDD_FLT = 2.93–2.99 V >= 2.60 V` min) + `C61` (`1 µF`) LC-filtered `CAM_AVDD_FLT` (`AVDD`), sequenced ahead of `U18` (`+3V3_CAM`) -> `U27` **`1.5 V` `RT9013-15GB` (`C22435115`, `2,045` stock, `500 mA`)** (`+1V5_CAM` `DVDD`; `OV2640` fallback disabled because `1.50 V > 1.32 V` `OV2640` max `DVDD`).
  - **Exact 24-pin Bottom-Contact `J6` (`FPC-05F-24PH15` `C2856821`, `k -> 25-k` remap mating `OV5640-FF` FPC pin `25-k`):** `J6.1=NC`, `2=NC`, `3=CAM_D2` (`GPIO12`), `4=CAM_D1` (`GPIO10`), `5=CAM_D3` (`GPIO33`), `6=CAM_D0` (`GPIO3`), `7=CAM_D4` (`GPIO34`), `8=CAM_PCLK` (`GPIO47`), `9=CAM_D5` (`GPIO35`), `10=GND`, `11=CAM_D6` (`GPIO36`), `12=CAM_XCLK` (`GPIO48`), `13=CAM_D7` (`GPIO46` + `10 kΩ` PD), `14=+3V0_CAM` (`DOVDD`), `15=+1V5_CAM` (`DVDD`), `16=CAM_HREF` (`GPIO44`), `17=CAM_PWDN` (`U26 P0.4` + `R58 10 kΩ` PD), `18=CAM_VSYNC` (`GPIO37`), `19=CAM_RST_N` (`U26 P0.5` + `R59 10 kΩ` PD), `20=I2C_SCL_CAM` (`U25 SC1`), `21=CAM_AVDD_FLT` (`FB1 120Ω@100MHz + C61 1µF`), `22=I2C_SDA_CAM` (`U25 SD1`), `23=GND`, `24=NC`, `MP=GND`.
  - **`I2C0` Back-Power Isolation:** `OV5640` `SCCB` (`0x3C`) sits behind **`U25` `Ch1` (`SD1/SC1`)** with `4.7 kΩ` pull-ups to switched **`+3V0_CAM`** so unpowered `CAM1` (`CAM_PWR_EN = 0`) never clamps `I2C0`.
- **Audio (`MK1`, `U32`, `U9`, `SPK1`, `Q1`):** **`MK1` `ICS-43434` (`C5656610`, `4,882` stock, `3.50×2.65×0.98 mm` DS-000069 U-pattern + annular `Pad 3` seal ring + `Ø0.80 mm` NPTH bottom port) sits in the top `F.Cu` acoustic border (`(15.50, 3.30 mm)`, `F.CrtYd Y=1.35..5.25` strictly inside `PCB_Y1=1.25`, `F.Fab 1.55..5.05 < 5.10` CG, port `@ (15.50, 2.59 mm)` completely outside `DISP1` OLED `Y>=6.50` & `SPK1` `Y>=3.22`)**, hardware-cut by `Q1` (`AO3401A`) + `R77` (`10 kΩ` bleed) via `SW3` Pin 2 (`LIVE`), with **`U32` (`TXU0102DCUR` `C5217871`, `I_off` 2-bit isolator, `VCCB=+3V3_AUDIO`)** blocking `I2S_BCLK`/`I2S_WS` when `MK1` is unpowered and `R51=100 kΩ` on `I2S_DIN` (`I2S0` clocks disabled at idle); `U9` `MAX98357AETE+T` (`C910544`, `F.Cu`) drives **`SPK1` `Dragonstate HDK-150808ZA-8P` (`C52164134`, `126` stock, opposite-end `±6.875 mm` spring pads)** top-center above `BT1`.
- **Sensors, Haptics & `U25` `I2C0` Isolation (`U10`, `U11`, `L_NFC1`, `U12`, `U25`, `U26`, `M1`):**
  - `U10`: **Bosch `BMI270`** (`C2836813`, `25,002` stock, `2.5 × 3.0 × 0.80 mm` on `F.Cu`, `I2C0` `0x68`, `Pin 10 OCSB=+3V3`, `INT1 -> GPIO13` WoM; firmware burst-loads full 8 KB Bosch config + Page-1 any-motion WoM).
  - **`U25` (`TCA9548ARGER`, `C555456`, `5,312` stock, `VQFN-24 4×4×0.80 mm` on `B.Cu`, `0x70`, `Pin 24 RESET#` on `U26 P1.0` w/ `R75 100 kΩ` PU) + `U12` + `M1`:** `U25` isolates **`U12` (`DRV2605LDGST` `C425927`, `0x5A`) on `Ch0` (`SD0/SC0`)**, **`CAM1` (`OV5640` `0x3C`) on `Ch1` (`SD1/SC1`, PUs to `+3V0_CAM`)**, and **`TP1` (`FT3168` `0x38` / `CST820` `0x15`) on `Ch2` (`SD2/SC2`, PUs to `+3V3_DISP`)**. `U12` drives PCBA reflow-soldered **`M1` (`KOTL Z3OC1T8219731`, `C2894731`, `3.0 V` SMD ERM bar, `3.4 × 4.4 × 11.1 mm`, `lra_mode=false`)**.
  - `U11` + `J_NFC1`/`J_NFC2` + `L_NFC1`: **`ST25DV04KC-JF6L3`** (`C5267457`, `3,641` stock, `WLCSP-10` exact DS13519 `J=0.200 mm, H=0.3464 mm` `Ø0.225 mm` NSMD on `F.Cu`, `I2C0` `0x53/0x57`, `C_TUN=28.5 pF`) + **`J_NFC1`/`J_NFC2` (`YIYUAN YTC1P-6030-01`, `C5221285`, `9.0 mm` free / `7.50 mm` working H SMT pogo pins at exact `2.50 mm` c-c pitch `(16.20/18.70, 39.88)`)** contacting **`L_NFC1` `Molex 1462360111`** (`C17350773`, `74` stock, `23.0 × 27.3 × 0.27 mm` `3.16 µH` ferrite-backed 13.56 MHz FPC coil on `BT1` rear, exposed `1.50 × 1.80 mm` pads) + `C97` (`15 pF` C0G) -> **`13.57 MHz` resonance**.
- **Edge Switches (`SW1–SW4`, `B.Cu` right PCB edge `X=36.35 mm`):** **`EVQP7C01P` (`C388883`, `11,875` stock, `rot=270°` actuator outward `+X` east, `2× Ø0.70 mm` NPTH bosses)** for `SW4 POWER` (`GPIO1` RTC wake, `10 kΩ` PU + `ESD_SW4` `PESD5V0S1BL`), `SW1 TALK` (`U26 P0.0`, `10 kΩ` PU), `SW2 SNAP` (`U26 P0.1`, `10 kΩ` PU), and **`SW3` `K3-1311S-F1` (`C2911497`, `876` stock, `±3.00/±1.50 mm` leads, `±5.30 mm` shell tabs, `2× Ø0.90 mm` NPTH bosses, `Pin 3 = COM = GND`)** 3-pos privacy slider (`Pin 1 LOCK -> U15 P1.4`, `Pin 2 LIVE -> Q1 gate`, `Pin 4 MIC-OFF -> U15 P1.5`, with `R37–R39 = 1.0 MΩ` low-leakage PUs).

---

## 6. Power Tree & Sleep Current Budget (`W1-ZS-290` `TY552325` `290 mAh` Tier 3 cell)

- `U5` **`BQ24074RGTR`** (`C54313`, `6,484` stock, `3×3×0.90 mm` on `F.Cu`): `R4 = 3.9 kΩ` (`I_CHG = 228 mA` `~0.79C <= 1C` safe fast-charge for `290 mAh` `TY552325` mated via `J_BT1` `HC-1.0-2PLT` `C2845370`), `R3 = 3.4 kΩ` (`I_LIM = 456 mA < 500 mA` USB 2.0 SDP), `EN1 = GND` & `EN2 = +VSYS` (`<= 5.5 V`, protected from `+VBUS > 7 V` transients), `R7 = 10 kΩ` `β=3380 K` NTC (`NCP15XH103F03RC` `C77131` + `TP_NTC1` pack-NTC pad), `CHG# -> U15 P0.3`, `PGOOD# -> U26 P0.7` (`100 kΩ` PU); `J1` protected by `ESD_USB1` (`USBLC6-2SC6`) + `ESD_CC1/ESD_CC2` (`PESD5V0S1BL` `C84374`).
- `U6` **`MAX17048G+T10`** (`C2682616`, `47,757` stock, `2×2×0.75 mm` on `F.Cu`, `I2C0` `0x36`).
- `U7` **`TPS63020DSJR`** (`C15483`, `17,314` stock, `3×4×1.00 mm`, **`B.Cu`**) + **`L1` `YSMC0320H-1R5MB`** (`C41405950`, `5,420` stock, `1.5 µH`, `6.5 A Isat`, `3.0×3.0×2.00 mm` `B.Cu`) -> `3.28 V` (`R10/R11 = 1.0M/180k`) always-on `+3V3` buck-boost (`25 µA` PSM `Iq`).
- `U8` **`TPS63020DSJR`** (`C15483`, **`B.Cu`**) + **`L2` `YSMC0320H-1R5MB`** (`C41405950`, `B.Cu`) -> dedicated **`3.83 V` modem buck-boost (`R12/R13 = 1.0M/150k`, `EN = U15 P0.4 MODEM_EN`, `0.1 µA` sleep)** -> `U13` **`TPS22965DSGR`** (`C122837`, `4 A` / `6 A` peak load switch, `VBIAS=MODEM_3V8_PRE` (`3.83 V == VIN`), **`C17 = 10 nF` `~18 ms` soft-start / `~100 mA` inrush**) -> **`CBULK1..5` (`5 × KEMET T520B107M010ATE070`, `C600583`, `100 µF 10 V 70 mΩ` polymer tantalum = `500 µF` / `14 mΩ` parallel, `2.6×` voltage margin, anode `+` silk, `2.10 mm` `B.Cu`)** -> `U3` `MODEM_VBAT` (`R40 = 100 kΩ` `+1V8_CELL` bleed = `18 µA`).
- **Deep sleep (`Pocket LOCK` / cellular & GNSS off, honest audited sum):** `U7` (`28 µA`) + `U12` (`~25 µA` `DRV2605L` software standby) + `U1` + `U_PSRAM1` (`~16 µA`) + `U29.6 VDD_BK` (`~10 µA` hot-start RTC/BBR) + `U5` (`6.5 µA`) + `U15` + `U26` (`4 µA`, 0 floating inputs) + `U10` (`3.5 µA` `BMI270` ULP any-motion) + `SW3` active `1.0 MΩ` PU (`3.3 µA`) + `U11` (`~3 µA` `ST25DV04KC`) + `U6` (`3 µA`) + `U25` (`2 µA`) + `U31` (`1 µA`) + shutdown rails (`< 2 µA`) = **`~107 µA`** (`~113 days` shelf on `290 mAh` `TY552325`; `~2–4 mA` LTE Cat-1 bis eDRX/PSM standby; **`~22 mA` active GNSS acquisition** when `U28` `+3V3_GNSS` is gated ON).

---

## 7. Conflict-Free `ESP32-S3FN8` GPIO & Dual-Expander (`U15` + `U26`) Map

### 7.1 Native GPIOs (`38` usable `3.3 V` GPIOs: `GPIO0–21` + `GPIO33–48`; `SPICS1` `GPIO26` & `GPIO27–32` wired to `U_PSRAM` + internal Flash)

| GPIO | Net | Peripheral | Dir | Wake / Strapping Note |
|---|---|---|---|---|
| `GPIO0` | `BOOT_PAD` | Recovery pad | In | Strapping (`Boot`): internal PU = `1` |
| `GPIO1` | `SW4_PWR_N` | `SW4` POWER | In | **Dedicated native RTC wake**, `10 kΩ` PU |
| `GPIO2` | `GNSS_MCU_RXD` | `UART2` RX <- `U29` `AT6558R-5N32` TXD (`22 Ω` `R65`) | In | Freed `FP1` pin; set Hi-Z when `+3V3_GNSS` off |
| `GPIO3` | `CAM_D0` | `J6` `OV5640` Y2 | In | JTAG strap (`1` floating / `OV5640` off at boot) |
| `GPIO4` | `OLED_D0` | `J4` Pin 5 `D0` (`SPI2`) | I/O | Dedicated `SPI2_HOST` (`1-wire cmd + 4-wire data`) |
| `GPIO5` | `OLED_D1` | `J4` Pin 7 `D1` (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO6` | `OLED_D2` | `J4` Pin 13 `D2` (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO7` | `OLED_D3` | `J4` Pin 15 `D3` (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO8` | `OLED_CS_N` | `J4` Pin 11 `CS` (`SPI2`) | Out | `10 kΩ` PU |
| `GPIO9` | `OLED_SCLK` | `J4` Pin 9 `SCL` (`SPI2`) | Out | Dedicated `SPI2_HOST` |
| `GPIO10` | `CAM_D1` | `J6` `OV5640` Y3 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO11` | `EXP_INT_N` | Wired-OR `U15 INT#` + `U26 INT#` | In | **RTC wake**, `10 kΩ` PU (open-drain INTs) |
| `GPIO12` | `CAM_D2` | `J6` `OV5640` Y4 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO13` | `IMU_INT1` | `U10` `BMI270` `INT1` | In | **RTC wake** (WoM) |
| `GPIO14` | `I2C_SCL` | Shared `I2C0` (`400 kHz`) | Out | `4.7 kΩ` PU (`U15 0x20`, `U26 0x21`, `U6 0x36`, `U11 0x53/57`, `U10 0x68`, `U25 0x70`) |
| `GPIO15` | `I2C_SDA` | Shared `I2C0` (`400 kHz`) | I/O | `4.7 kΩ` PU |
| `GPIO16` | `MODEM_TX` | `UART1` TX -> `U17` -> `U3` | Out | 2-wire `UART1` (`3.3 V` side) |
| `GPIO17` | `MODEM_RX` | `UART1` RX <- `U17` <- `U3` | In | 2-wire `UART1` (`3.3 V` side) |
| `GPIO18` | `GNSS_MCU_TXD` | `UART2` TX -> `U29` `AT6558R-5N32` RXD (`22 Ω` `R66`) | Out | Freed `FP1` pin; set Hi-Z when `+3V3_GNSS` off |
| `GPIO19` | `USB_D_N` | `J1` USB-C `D-` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO20` | `USB_D_P` | `J1` USB-C `D+` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO21` | `EMMC_CLK` | `U_EMMC` 1-bit `SDMMC` CLK | Out | `40 MHz` (`5 MB/s`) |
| `GPIO33` | `CAM_D3` | `J6` `OV5640` Y5 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO34` | `CAM_D4` | `J6` `OV5640` Y6 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO35` | `CAM_D5` | `J6` `OV5640` Y7 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO36` | `CAM_D6` | `J6` `OV5640` Y8 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO37` | `CAM_VSYNC` | `J6` `OV5640` VSYNC (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO38` | `EMMC_CMD` | `U_EMMC` 1-bit `SDMMC` CMD | I/O | `10 kΩ` PU |
| `GPIO39` | `EMMC_D0` | `U_EMMC` 1-bit `SDMMC` D0 | I/O | `10 kΩ` PU |
| `GPIO40` | `I2S_BCLK` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO41` | `I2S_WS` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO42` | `I2S_DIN` | `I2S0` <- `MK1` (`ICS-43434`) | In | `10 kΩ` PD |
| `GPIO43` | `I2S_DOUT` | `I2S0` -> `U9` (`MAX98357A`) | Out | Reclaimed `U0TXD` (USB-JTAG console used) |
| `GPIO44` | `CAM_HREF` | `J6` `OV5640` HREF (`LCD_CAM`) | In | Reclaimed `U0RXD` |
| `GPIO45` | `GPIO45_STRAP` | Spare strapping pin (`R56` `10 kΩ` PD) | Out | Strapping (`VDD_SPI = 3.3 V`): keep `10 kΩ` PD (`0`), never pull HIGH at boot |
| `GPIO46` | `CAM_D7` | `J6` `OV5640` Y9 (`LCD_CAM`) | In | Strapping (`Boot`): `10 kΩ` PD (`OV5640` off at boot -> `0`) |
| `GPIO47` | `CAM_PCLK` | `J6` `OV5640` PCLK (`LCD_CAM`) | In | `3.3 V` on `ESP32-S3FN8` |
| `GPIO48` | `CAM_XCLK` | `J6` `OV5640` XCLK (`LEDC 20 MHz`) | Out | `3.3 V` on `ESP32-S3FN8` |

*(SPI0/SPI1 PSRAM & Flash bus: `GPIO26/SPICS1` -> `U_PSRAM /CE` w/ `10 kΩ` PU to `VDD_SPI`; `GPIO27/SPIHD` -> `SIO3`; `GPIO28/SPIWP` -> `SIO2`; `GPIO29/SPICS0` -> internal `8 MB` Flash; `GPIO30/SPICLK` -> `SCLK`; `GPIO31/SPIQ` -> `SIO1`; `GPIO32/SPID` -> `SIO0`.)*

### 7.2 `U15` (`PCA9535AHF,128`, I2C `0x20`) & `U26` (`PCA9535AHF,128`, I2C `0x21`) Expander Maps

| Expander Pin | Net | Dir | Function | Safe Sleep State |
|---|---|---|---|---|
| `U15 P0.0` | `LCD_RST_N` | Out | `J4` Pin 1 `DO0180FMST08` `RST#` | `0` when `U24` off |
| `U15 P0.1` | `TP_RST_N` | Out | `J4` Pin 14 `FT3168`/`CST820` `TP RST#` | `0` when `U24` off |
| `U15 P0.2` | `CAM_PWR_EN` | Out | `U18`/`U21`/`U27` camera rails (`+3V0_CAM` + `CAM_AVDD_FLT` -> `+3V3_CAM` -> `+1V5_CAM`) | `0` (`100 kΩ` PD) |
| `U15 P0.3` | `CHG_STAT_N` | In | `U5` (`BQ24074`) `CHG#` | `100 kΩ` PU |
| `U15 P0.4` | `MODEM_EN` | Out | `U8` (`TPS63020`) `EN` + `U13` `ON` (`C17=10 nF` soft-start) | `0` (`100 kΩ` PD) |
| `U15 P0.5` | `DISP_PWR_EN` | Out | `U24` (`TPS22916`) `+3V3_DISP` (`VCI`, `VDDIO`, `TP_VDD`, `DSI_PWR_EN`, `IM1`) | `0` (`100 kΩ` PD -> `<0.5 µA`) |
| `U15 P0.6` | `MODEM_RST_CTL` | Out | `Q4` -> `U3 RESET_N` (`350 ms` pulse) | `0` (`100 kΩ` PD) |
| `U15 P0.7` | `GNSS_PWR_EN` | Out | `U28` (`TPS22916BYFPR`) `+3V3_GNSS` (`U29`/`U30`/`Y2`; `U29.6 VDD_BK` on `+3V3`) | `0` (`100 kΩ` `R64` PD -> `<1 µA`) |
| `U15 P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` `R49` PD) |
| `U15 P1.1` | `GNSS_1PPS` | In | `U29` `AT6558R-5N32` `1PPS` (`G1`) | `R69 100 kΩ` PD (0 sleep float) |
| `U15 P1.2` | `LCD_TE` | In | `J4` Pin 2 `DO0180FMST08` tearing-effect (`0x34 TEOFF` default) | `R70 100 kΩ` PD (0 sleep float) |
| `U15 P1.3` | `TP_INT_N` | In | `J4` Pin 12 `FT3168`/`CST820` `TP INT#` (`10 kΩ` `R61` PU to `+3V3_DISP`) | `EXP_INT_N` |
| `U15 P1.4` | `SW3_LOCK_N` | In | `SW3` Pin 1 (`LOCK`; `Pin 3 = COM = GND`) | `R37 1.0 MΩ` PU |
| `U15 P1.5` | `SW3_MICOFF_N` | In | `SW3` Pin 4 (`MIC-OFF`; `Pin 2 = LIVE -> Q1 + U32`) | `R39 1.0 MΩ` PU |
| `U15 P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U23`) | `R72 100 kΩ` PU to `+3V3` |
| `U15 P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U23`; polled LOW on `AT+QPOWD=1`) | `R71 100 kΩ` PD (0 sleep float) |
| **`U26 P0.0`** | `SW1_TALK_N` | In | `SW1` TALK button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.1`** | `SW2_SNAP_N` | In | `SW2` SNAP button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.2`** | `MODEM_PWRKEY_CTL` | Out | `Q3` -> `U3 PWRKEY` | `0` (`100 kΩ` PD) |
| **`U26 P0.3`** | `GNSS_RST_N` | Out | `U29` `AT6558R-5N32` `nRST` (`10 kΩ` `R67` PU to `+3V3_GNSS`) | `0` (`+3V3_GNSS` off) |
| **`U26 P0.4`** | `CAM_PWDN` | Out | `J6.17` `OV5640-FF` `PWDN` (`0=Norm, 1=Sleep`) | `0` (`R58 10 kΩ` PD) |
| **`U26 P0.5`** | `CAM_RST_N` | Out | `J6.19` `OV5640-FF` `RESET#` (`0=Reset, 1=Norm`) | `0` (`R59 10 kΩ` PD) |
| **`U26 P0.6`** | `RF_SW_GNSS` | Out | `U31` `BGS12P2L6E6327` `CTRL` (`0=LTE RF1`, `1=GNSS RF2`, cold-switched) | `0` (`R68 10 kΩ` PD + `C93 100 pF`) |
| **`U26 P0.7`** | `USB_PGOOD_N` | In | `U5` `BQ24074` Pin 7 `PGOOD#` (active-LOW USB `VBUS` good) | `100 kΩ` PU to `+3V3` |
| **`U26 P1.0`** | `I2C_MUX_RST_N` | Out | `U25` `TCA9548ARGER` Pin 24 `RESET#` (active-LOW stuck-bus recovery) | `1` at boot/sleep (`R75 100 kΩ` PU) |
| **`U26 P1.1..P1.7`** | `U26_SPARE_PD` | In | `7` conditioned spare expander pins (`0x21`) | `R76 100 kΩ` PD to `GND` (0 float) |

### 7.3 Complete `I2C0` Bus Address Map (`0` Conflicts)

| 7-bit Addr | Device | Bus Segment | Notes |
|---|---|---|---|
| `0x20` | `U15` (`PCA9535AHF,128` #1) | Direct `I2C0` | `A2=0, A1=0, A0=0`; `INT#` wired-OR to `GPIO11` |
| `0x21` | `U26` (`PCA9535AHF,128` #2) | Direct `I2C0` | `A2=0, A1=0, A0=1`; `INT#` wired-OR to `GPIO11` |
| `0x36` | `U6` (`MAX17048G+T10`) | Direct `I2C0` | Fuel gauge |
| `0x53` / `0x57` | `U11` (`ST25DV04KC`) | Direct `I2C0` | NFC user memory / system config |
| `0x68` | `U10` (`BMI270`) | Direct `I2C0` | 6-axis IMU (`SDO=GND`) |
| `0x70` | `U25` (`TCA9548ARGER`) | Direct `I2C0` | `A2=0, A1=0, A0=0`; all channels OFF at POR |
| `0x5A` (Mux Ch0) | `U12` (`DRV2605LDGST`) | `U25` `SD0/SC0` | Isolated from `I2C0` |
| `0x3C` (Mux Ch1) | `J6` (`OV5640-FF` `SCCB`; `OV2640` disabled) | `U25` `SD1/SC1` | `4.7 kΩ` `R53/R54` PUs to **`+3V0_CAM`**; isolated when `CAM_PWR_EN=0` |
| `0x38` / `0x15` (Mux Ch2) | `TP1` (`FT3168` `0x38` / `CST820` `0x15` on `J4`) | `U25` `SD2/SC2` | `4.7 kΩ` PUs to **`+3V3_DISP`**; auto-probed by firmware, isolated when `DISP_PWR_EN=0` |
