# Charm Option B Tier 3 — `1.78"` Stacked Watch (`W1` Final Rev A + `G1`) (`board-spec-v6-square.md`)

_Locked Final Rev A architectural specification (`v23 / 1.78" Stacked W1 + S2 - FP1 + G1 Standalone GPS`, Dec 8, 2026) implementing the **`1.78"` Stacked `W1` + `S2` + `G1`** architecture: **watch-sized `37.6 × 47.3 × 12.85 mm` 3-tier stacked slab (`Display | PCB | Battery`)** built on a **`35.1 × 44.8 mm` 6-layer `0.80 mm` ENIG PCB** (`1,455.6 mm²` net FR4, **zero `BT1` PCB cutout**, `9.0 × 9.0 mm` `CAM1` through-cutout, `J1` bottom-right USB-C notch), **`DO0180FMST08` (`1.78"` `368 × 448` AMOLED + `2.5D` cover glass + `FT3168`/`CST820` touch, `2.67 mm` / `2.70 mm` w/ foam)** harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock; `RP2350-Touch-AMOLED-1.8-EN` `$25.99` OOS)** mating **`CHIN-BAN GY071S034` (`C49451423`, `AXE534127` `C6863072` drop-in)**, **stacked `502530` (`350–400 mAh`) LiPo in Tier 3**, **100% FLUSH `5 MP` `OV5640-FF` DVP camera (`+4.40 mm` inner-lid margin)**, **`S2` internal hinged 4FF Nano-SIM (`J8` `XUNPU SMN-305-ARP7` `C720512`, `0` JLCPCB consignment parts)**, **`G1` standalone multi-constellation GNSS (`U29` `AT6558R-5N32` + `F1` `TA0757A` SAW + `U30` `MAX2659ELT+T` LNA + `Y2` `26 MHz` TCXO + `Y3` `32.768 kHz`) sharing `J3` `U.FL` (`B2` `Taoglas FXUB16.07.0150AQ`) via `U31` (`Infineon BGS12P2L6E6327` `C3312945`) RF SPDT**, **`0` `FP1`/`J7`/`ATECC608B` (`ESP32-S3` Secure Boot v2 + Flash Encryption + `BLE + BMI270 + 3×3` swipe unlock)**, **`ESP32-S3FN8` (`C2913196`) + `APS6404L` (`C3040877`) + `40 MHz` XTAL (`C20885029`)**, bottom mid-mount USB-C (`J1`), coin ERM `M1` in Tier-3 bay south of `BT1`, and soldered `32 GB` eMMC (`U_EMMC`)._

---

## 0. Executive Summary & Evolution History (`Opt B` -> `Opt 2D` -> `L1a-S1` -> `1.78" Stacked W1`)

### 0.1 Why `ESP32-S3` Stayed `ESP32-S3FN8` (`0` Delta from Option 2D)
- **Option B (`v6` initial):** Used `ESP32-S3-PICO-1-N8R8` (`C7545129`, `33` free GPIOs after internal Octal PSRAM locks `GPIO26` + `GPIO33..37`) because `U16` (`HX6538-A` WLCSP65) handled all `12` camera DVP lines.
- **Option 2D (`v20`):** Dropped `U16` (`HX6538-A`, zero LCSC stock) so the ESP32-S3 drives the `24-pin` DVP camera directly (`+12` `LCD_CAM` wires = **`38/38` GPIOs**). Switched `U1` to discrete **`ESP32-S3FN8` (`C2913196`) + `APS6404L-3SQR-ZR` (`C3040877`, `8 MB` Quad PSRAM) + `T201640MFBDE2X` (`C20885029`, `40 MHz`)**, freeing `GPIO33–37` at `3.3 V`.
- **`1.78"` Stacked `W1` (`v22`, current baseline):** **ZERO `ESP32-S3` hardware or pinout change from Option 2D!** Keeps all `38/38` GPIOs (`ESP32-S3FN8` + `APS6404L` + `40 MHz` XTAL). *(Note: `ESP32-S3-PICO-1-N8R8` has only `33` GPIOs and is `-5` pins short for `S1`, whereas `N8R2` has only `2 MB` PSRAM — too tight for `5 MP` JPEG + LVGL + TLS; `S3-PICO-1-N8R8` only fits the optional `+ RV1103G1` `S2` variant.)*

### 0.2 `1.78"` Stacked `W1` Summary Scorecard

| Parameter | Prior `L1a-S1` (`1.93"` Cutout) | Locked **`1.78"` Stacked `W1` Final Rev A (`+S2 -FP1 +G1`)** | Root Physical Driver |
|---|---|---|---|
| **Outer Envelope** | `40.5 × 51.0 × 8.01 mm` (`38.0 × 48.5 mm` PCB w/ `BT1` cutout) | **`37.6 × 47.3 × 12.85 mm`** (`0.80 mm` 6L PCB **`35.1 × 44.8 mm`**, **`12.65 mm`** w/ `0.60 mm`; **`11.85 / 11.65 mm`** w/ `402530`) | Watch-sized XY (`-1.4 mm` narrower than Apple Watch `46 mm` `39.0 × 46.0 mm`); stacking `BT1` in Tier 3 eliminates the `BT1` PCB cutout (`1,455.6 mm²` net FR4), doubles battery capacity (`350–400 mAh`), and keeps `OV5640-FF` **100% flush (`+4.40 mm` margin)**. |
| **Display & Touch (`DISP1`)** | `CFAL368448A0-0193DW` (`1.933"`, `19P` ZIF `C2889269`) | **`DO0180FMST08`** (`1.78"` `368×448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch, `33.60 × 41.20 × 2.55 mm` / `2.70 mm` w/ foam) harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock; `RP2350` `$25.99` OOS)** | Mates **`CHIN-BAN GY071S034` (`C49451423`, `18,355` stk @ `$0.166`, `0.77/0.80 mm` mated H)** (`AXE534127` `C6863072` drop-in); **Pins `30 & 32` strictly `NC`**, `GND` ONLY on `3, 4, 21, 27, 28, 33, 35..38`. |
| **Compute (`U1` + `U_PSRAM`)** | `ESP32-S3FN8` + `APS6404L` + `40 MHz` | **Unchanged (`0` ESP32-S3 delta)**; `ESP32-S3` Secure Boot v2 + Flash Enc (`0` `ATECC608B`) | `38/38` native `3.3 V` GPIOs + `8 MB` Flash + `8 MB` Quad PSRAM (`CONFIG_SPIRAM_MODE_QUAD=y`). |
| **Camera (`CAM1`)** | `OV5640-FF` `5 MP` (`8.5×8.5×5.10 mm`) | **`OV5640-FF` `5 MP` (`2592×1944` JPEG, `8.5 × 8.5 × 5.10 mm` 24P DVP)** in `9.0 × 9.0 mm` TL PCB cutout — **100% FLUSH (`+4.40 mm` inner-lid margin)** | Upgraded `U27` `1.2 V -> 1.5 V` (`RT9013-15GB` `C22435115`, `500 mA`) + moved `J6` Pin 11 `DOVDD` & `U25 Ch1` PUs (`0x3C`) to **`+2V8_CAM`**. |
| **Cellular & SIM (`U3`, `J8`, `U17`, `U31`)** | `EG800Q-NA` + `U4` `MFF2` (`DNP`) + `J3`/`B2` | **`EG800Q-NA` (`C20068931`) + `J8` `XUNPU SMN-305-ARP7` (`C720512`, `0` `U4`, `0` consignment) + `U17` `SN74AVC4T774RSVR` (`C779392` `F.Cu`) + `U31` `BGS12P2L6E6327` (`C3312945`) + `J3` `U.FL` -> `B2` `Taoglas FXUB16.07.0150AQ`** | `J8` hinged 4FF nano-SIM (`B.Cu` `1.40 mm` H) wires `S/W -> U3.79 USIM_DET` (`100 kΩ` `R52` PU to `+1V8_CELL`); `FXUB16` (`617–6000 MHz`, `0.24 mm` thick) covers both LTE Cat-1 bis and `1575.42 MHz` GNSS cleanly via `U31` SPDT (`40–54 dB` isolation). |
| **Standalone GPS (`G1`) & Unlock (`-FP1`)** | `FP1` `J7` SPI3 strip; `0` GPS | **`U29` `AT6558R-5N32` (`C500608`) + `F1` `TA0757A` (`C498204`) + `U30` `MAX2659ELT+T` (`C28043`) + `Y2` `26 MHz` TCXO (`C135223`) + `Y3` `32.768 kHz` (`C32346`) + `U28` `TPS22916BYFPR` (`C2150095`)**; **`FP1` removed (`BLE + BMI270 + 3×3` swipe unlock)** | `GPIO2/18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3` reclaimed from `FP1` + `U26 P0.6` (`RF_SW_GNSS`); `0.00 mm` outer shell growth, `<1 µA` GNSS sleep. |
| **Battery (`BT1`) & Variants** | `501525` (`~150–180 mAh` in PCB cutout) | **`502530` (`350–400 mAh`, `5.20 × 25.5 × 32.0 mm`)** in Tier 3 behind `0.20 mm` Kapton/air barrier | **Alts:** `402530` (`300 mAh` -> **`11.85 / 11.65 mm`** total Z) or **`W3` (`38.6 × 47.3 mm` outer / `36.1 × 44.8 mm` PCB)** for US-stocked **SparkFun `PRT-13851` `502535` `400 mAh` UL1642 (`$7.98`)**. |
| **Placement (`F.Cu` vs `B.Cu`)** | `U7/U8/MK1` on `F.Cu` (`<= 1.00 mm`) | **`214/214` KiCad footprints placed (`F.Cu=156 <= 0.90 mm`, `B.Cu=58 <= 2.40 mm`); `M1` relocated to Tier-3 bay south of `BT1` (`B.Cu`); `SPK1` top-center above `BT1`** | `SPK1 ∩ BT1 = 0.00 mm²`, `M1 ∩ BT1 = 0.00 mm²`; **`207` SMT populated (`73` feeders / `1,083` joints) + `2` DNP (`C53/C54`) + `5` PCB/Assembly pads**. |

---

## 1. Mechanical Envelope, Cutout XY Partitioning & Z-Stack Math

### 1.1 Outer Watch Envelope & Alternatives (`W1`, `W2`, `W3`)
- **`W1` (Locked Primary):** **`37.6 × 47.3 × 12.85 mm`** (`0.80 mm` JLCPCB Proto Special 6L PCB; **`12.65 mm`** w/ `0.60 mm` 6L) using a **`35.1 × 44.8 mm`** PCB (`1.25 mm` non-conductive perimeter wall) and **`502530`** (`350–400 mAh`). With **`402530`** (`300 mAh`), total Z drops to **`11.85 mm` (`0.80 mm` PCB) / `11.65 mm` (`0.60 mm` PCB)**. (`-1.4 mm` narrower than Apple Watch `46 mm` `39.0 × 46.0 × 9.7 mm`, `-2.15 to -2.35 mm` thinner than Waveshare `1.8"` `15.0 mm` case.)
- **`W3` (US-Stocked UL1642 Battery Variant):** **`38.6 × 47.3 × 12.85 mm`** (`36.1 × 44.8 mm` PCB, `1,500.4 mm²` net FR4) widens XY by `+1.0 mm` to seat **SparkFun `PRT-13851` `502535` (`400 mAh` UL1642, `5.20 × 25.00 × 35.30 mm`)** horizontally in Tier 3 (`Z >= 2.60 mm` behind `B.Cu`, clearing `1.40 mm` `SW1..4` bodies).
- **`W2` (Reference `46 mm` Watch Height):** `37.6 × 46.0 × 11.85 mm` (`502530`) requires a custom `<= 40.0 mm` cover lens (Waveshare's harvested `41.20 mm` `2.5D` cover glass overhangs `46.0 mm` by `-0.25 mm` unless keeping `46.8–47.3 mm`).

### 1.2 Exact `W1` PCB Cutouts, Keepouts & `0`-Overlap Placement (`35.1 × 44.8 mm`)
*Coordinates verified `0`-overlap & `0`-OOB (`183/183` placed in `S1`, `202/202` in `S2`) via `kicad-python` footprint clearance check:*

| Zone / Cutout / Bay | Exact Coordinates (`mm`, `0,0` = Outer Top-Left; PCB `1.25..36.35, 1.25..46.05`) | Area / Span | Contents & Placement Rules |
|---|---|---|---|
| **1. `DISP1` (`DO0180FMST08`)** | CG: `(2.00, 5.10) .. (35.60, 46.30)` / Shield: `(3.50, 6.50) .. (34.11, 44.90)` | `33.60 × 41.20` / `30.61 × 38.40` | `1.50 mm` `2.5D` CG + `1.02 mm` OLED/CTP shield + `0.15 mm` rear foam (`2.70 mm` max Tier 1); bottom-biased to leave **`5.15 mm`** top RF clear band. |
| **2. `CAM1` (`OV5640-FF`) Cutout** | `(2.05, 2.05) .. (11.05, 11.05)` (`9.0 × 9.0 mm` TL PCB cutout, `R >= 0.8 mm`) | `81.00 mm²` | Through-cutout holding `OV5640-FF` (`8.5 × 8.5 × 5.10 mm`) seated on a `~2.5–4.0 mm` Poron spacer behind `DISP1`; `J6` sits immediately south on `B.Cu`. |
| **3. `J1` USB-C Bottom Notch** | `(26.30, 39.40) .. (35.28, 46.05)` (`8.98 × 6.65 mm` BR PCB notch) | `~36 mm²` PCB notch | Mid-mount `MC-109-C16-EP16` (`3.16 mm` body) sunk in bottom-right PCB notch (`Z <= 2.60 mm` behind `B.Cu`). |
| **4. `ANT2` Top-Right Keepout** | `(28.35, 1.25) .. (36.35, 6.40)` (`8.00 × 5.15 mm`) | `41.20 mm²` | Ground-free 6L keepout for `2450AT42A100E` (`C2917719`). **`OLED_shield ∩ ANT2 = 0.00 mm²`**, **`BT1 ∩ ANT2 = 0.00 mm²`**, **`SPK1 ∩ ANT2 = 0.00 mm²`**. |
| **5. `SPK1` Top-Center Pocket** | `(12.27, 2.57) .. (27.83, 11.13)` (`B.Cu`, strictly above `BT1`) | `~133.2 mm²` | `HDK-150808ZA-8P` (`C52164134`, `15.0 × 8.0 × 2.50 mm` / `3.00 mm` w/ sponge) pressure-mounted onto `B.Cu` pads; **`SPK1 ∩ BT1 = 0.00 mm²`**, **`0.00 mm`** added to `BT1` stack Z. |
| **6. `BT1` (`502530`) Tier 3 Bay** | `(1.65, 12.05) .. (33.65, 37.55)` (`Z = 7.00 .. 12.20 mm` behind `0.20 mm` barrier) | `32.0 × 25.5 × 5.20 mm` | Stacked behind `B.Cu` (`U3` `2.40 mm` max) with **zero PCB cutout**; clears `CAM1`, `ANT2`, `SPK1`, `M1` (south bay), and `J1` (`0.00 mm²` overlap). |
| **7. Rigid `6L` PCB (`F.Cu` / `B.Cu`)** | `35.1 × 44.8 mm` (`1,455.6 mm²` net FR4 after `CAM1` + `J1` cutouts) | **`214` footprints (`F.Cu: 156`, `B.Cu: 58`)** | **`F.Cu` (`<= 0.90 mm`):** `J4` (`GY071S034` `0.80 mm` mated), `U1` (`ESP32-S3FN8` `0.85 mm`), `U_EMMC` (`0.80 mm`), `U_PSRAM` (`0.55 mm`), `Y1` (`0.50 mm`), `U5` (`0.90 mm`), `U6` (`0.75 mm`), `U9` (`0.80 mm`), `U10` (`0.80 mm`), `U11` (`0.55 mm`), `U13` (`0.55 mm`), `U15`/`U26` (`0.75 mm`), `U17` (`SN74AVC4T774RSVR` `0.55 mm`), `U18`/`U24`/`U28` (`0.50 mm`), `U23` (`0.90 mm`), `U29` (`AT6558R-5N32` `0.90 mm`), `U30` (`MAX2659ELT+T` `0.55 mm`), `F1` (`TA0757A` `0.60 mm`), `Y2` (`0.70 mm`), `Y3` (`0.90 mm`), `Q3`/`Q4` (`0.50 mm`). **`B.Cu` (`<= 2.40 mm` under `BT1`):** `U3` (`EG800Q-NA` `2.40 mm`), `CBULK1..5` (`2.10 mm`), `L1`/`L2` (`2.00 mm`), `M1` (`C0820B006F` `2.00 mm` in Tier-3 bay south of `BT1`), `J6` (`1.50 mm`), `U21` (`1.45 mm`), `U27` (`1.45 mm`), `J8` (`XUNPU SMN-305-ARP7` `1.40 mm`), `SW3` (`1.40 mm`), `SW1`/`SW2`/`SW4` (`1.35 mm`), `J3` (`1.25 mm`), `Q1` (`1.12 mm`), `U12` (`1.10 mm`), `U25` (`1.00 mm`), `U7`/`U8` (`1.00 mm`), `MK1` (`0.98 mm` w/ rear acoustic port), `U31` (`BGS12P2L6E6327` `0.31 mm`), `SPK1` (`2.50/3.00 mm` above `BT1`). |

### 1.3 Verified Zone-by-Zone Z-Stack Budget (`12.85 mm` Total `W1`, Flush `5 MP`)

| Stack Layer | Battery + PCB Zone (`502530`) | `CAM1` (`OV5640-FF` Through-Cutout) | `SPK1` (Top-Center Above `BT1`) | `J1` USB-C Notch |
|---|---|---|---|---|
| **Tier 1 — Front Display (`DISP1`)** | `2.70 mm` (`1.50` CG + `1.02` OLED + `0.15` foam) | `2.70 mm` (`DISP1` front face) | `2.70 mm` | `2.70 mm` |
| **Tier 2a — `F.Cu` Thin Side** | **`0.90 mm` max** (`U1`, `J4` mated `0.80`, `U5`, `U23`, `U_EMMC`) | *Cutout (`0 mm` PCB)* | `0.90 mm` | *Notched* |
| **Tier 2b — 6-Layer FR4 Core** | **`0.80 mm`** *(JLCPCB Proto Special; `0.60 mm` alt)* | *Cutout (`0 mm` PCB)* | **`0.80 mm`** | *Notched (`0 mm`)* |
| **Tier 2c — `B.Cu` Tall Side** | **`2.40 mm` max** (`U3` `EG800Q-NA`; `U7/U8` `1.00`; `MK1` `0.98`) | **`5.10 mm`** (`OV5640-FF` in `Z=2.70..7.80 mm`) | **`3.00 mm`** (`2.50` body + `0.50` sponge -> `Z=7.40 mm`) | **`3.16 mm`** (`Z <= 6.76 mm`) |
| **Tier 3 — Barrier + `BT1` (`502530`)** | `0.20 mm` Kapton/air + **`5.20 mm`** (`502530`) | *Air / clear behind rear lid* | *Clear above `BT1`* | *Clear* |
| **Rear Housing Lid** | `0.65 mm` (`inner face @ 12.20 mm`) | `0.65 mm` (flush optical window) | `0.65 mm` (speaker vents) | `0.65 mm` |
| **Zone Total (`12.85 mm` Env)** | **`12.85 mm`** (`12.65 mm` w/ `0.60 mm` PCB; `11.85 mm` w/ `402530`) | **`7.80 mm` stack -> `+4.40 mm` inner-lid FLUSH margin!** | **`8.05 mm` (`7.40 mm` internal) -> `+4.80 mm` spare** | **`+5.44 mm` spare** |

---

## 2. Core Compute, Memory & Soldered eMMC (`U1`, `U_PSRAM`, `Y1`, `U_EMMC`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U1` | **`ESP32-S3FN8`** | `C2913196` (`2,137` stock, `$3.30`) | `QFN-56 7.0 × 7.0 × 0.85 mm` SoC integrating **`8 MB` internal Quad SPI Flash** (`SPICS0`, `SPIHD/WP/CLK/Q/D` = `GPIO27..32`). Because `ESP32-S3FN8` has no internal Octal PSRAM, **`GPIO33–GPIO37` remain completely free `3.3 V` GPIOs**, yielding **`38` usable GPIOs** (`GPIO0–21`, `GPIO33–48`). Native `GPIO19/20` USB-Serial/JTAG handles console + flashing (reclaiming `GPIO43/44`). `LNA_IN` feeds `ANT2` via a `50 Ω` `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). *(Zero delta from Opt 2D.)* |
| `U_PSRAM` | **`APS6404L-3SQR-ZR`** | `C3040877` (`816` stock, `$4.91`) | `USON-8L 2.0 × 3.0 × 0.55 mm` **`8 MB` (`64 Mbit`) `3.3 V` Quad SPI PSRAM** (`133 MHz` max, `80 MHz` ESP-IDF `CONFIG_SPIRAM_MODE_QUAD=y`). Wired to `U1` SPI1 (`SPICS1` `GPIO26` + `10 kΩ` PU to `VDD_SPI`, `CLK -> SPICLK/GPIO30`, `SI/SIO0 -> SPID/GPIO32`, `SO/SIO1 -> SPIQ/GPIO31`, `SIO2 -> SPIWP/GPIO28`, `SIO3 -> SPIHD/GPIO27`, `VDD -> VDD_SPI 3.3 V` with `GPIO45` strapped `LOW` via `10 kΩ` PD). Preserves full `8 MB` Flash + `8 MB` PSRAM parity! |
| `Y1` | **`T201640MFBDE2X`** | `C20885029` (`45,495` stock, `$0.085`) | `SMD2016-4P` (`2.0 × 1.6 × 0.50 mm`), `40 MHz`, `12 pF` load, `±10 ppm` (meets Espressif ESP32-S3 spec). Uses `2 × 20 pF` (`C1554`, `Basic`, `C_L ≈ 20/2 + 2 = 12 pF`) + `24 nH` series harmonic filter (`C74301` `SDCL1005C24NJTDF`, `141,033` `jlcsearch` stock) on `XTAL_P`. |
| `U_EMMC` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** | `C2803245` (`586` stock, `$30.41`) | `FBGA-153 11.5 × 13.0 × 0.80 mm` (`<= 1.0 mm`!). Configured for `3.3 V VCC` & `3.3 V VCCQ` (zero level shifter) in **1-bit SDMMC** mode (`EMMC_CLK` `GPIO21`, `EMMC_CMD` `GPIO38`, `EMMC_D0` `GPIO39` -> `5 MB/s` @ `40 MHz`), using only outer-2-row BGA balls for clean 6-layer `0.10/0.10 mm` fanout. *(16 GB alt: `KLMAG1JETD-B041` `C499919`; SD-NAND fallback: `MKDV4GCL-ABB` `C7500178`.)* |
| `J1` | **Hanbo `MC-109-C16-EP16`** | `C22374573` (`3,830` stock) | Bottom-edge mid-mount 16-pin USB-C (`3.16 mm` height) in stepped bottom-right PCB notch (`CC1/CC2` `5.1 kΩ` PD, `VBUS` -> `U5`, `D+/D-` -> `GPIO19/20`). |
| `ESD_USB` | **`USBLC6-2SC6`** | `C7519` (`12,365` stock) | USB `D+/D-` & `VBUS` ESD (`SOT-23-6L`). |

---

## 3. Display & Touch (`DISP1`, `TP1`, `J4`, `U24`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `DISP1` | **Waveshare `1.78"` `DO0180FMST08` (`368 × 448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch)** | Harvested from **Waveshare `ESP32-S3-Touch-AMOLED-1.8` (`$27.99` in stock)** (`RP2350-Touch-AMOLED-1.8-EN` `$25.99` OOS; US Prime `B0DSVK5576` `$39.99`) | `33.60 × 41.20 × 1.50 mm` `2.5D` CG + `30.61 × 38.40 × 1.02 mm` cell + `0.15 mm` rear foam = `2.67 mm` (`2.70 mm` Z-budget); `SH8601` (`x_gap=0`) + `FT3168` (`0x38`) on V1, or `CO5300AF-05` (`x_gap=16`) + `CST820` (`0x15`) on rev `2026-11-24+` / C6-1.8. **Single `3.3 V` supply** (`Pin 24 VCI` + `Pin 26 VDDIO` -> `U24` `+3V3_DISP`). |
| `J4` | **`CHIN-BAN GY071S034`** (`34P 0.40 mm` B2B socket, **`0.77 mm` / `0.80 mm` mated H**, `F.Cu`) | **`C49451423` (`18,355` stock, `$0.1660`)** *(exact drop-in: Panasonic `AXE534127` `C6863072` `244` stk @ `$3.3306`)* | Mates `DO0180FMST08` `AXE534124` plug. **Exact 34P + 4-shield pinout (`SPEC-DO0180FMST08` + `ws_s3`/`ws_rp` schematics):** `1=LCD_RST_N` (`U15 P0.0`), `2=LCD_TE` (`U15 P1.2`), `3=GND`, `4=GND`, `5=OLED_D0` (`GPIO4`), `6=NC`, `7=OLED_D1` (`GPIO5`), `8=TP_SCL` (`U25 SC2`), `9=OLED_SCLK` (`GPIO9`), `10=TP_SDA` (`U25 SD2`), `11=OLED_CS_N` (`GPIO8`, `10 kΩ` PU), `12=TP_INT_N` (`U15 P1.3`, `10 kΩ` `R61` PU to `+3V3_DISP`), `13=OLED_D2` (`GPIO6`), `14=TP_RST_N` (`U15 P0.1`), `15=OLED_D3` (`GPIO7`), `16=NC`, `17=OLED_IM1` (`10 kΩ` `R62` PU to `+3V3_DISP`), `18=NC`, `19=OLED_IM0` (`10 kΩ` `R63` PU to `+3V3_DISP`), `20=NC`, `21=GND`, `22=DSI_PWR_EN` (`10 kΩ` `R48` PU to `+3V3_DISP`), `23=NC`, `24=VCI` (`+3V3_DISP`), `25=NC`, `26=VDDIO` (`+3V3_DISP`), `27=GND`, `28=GND`, `29=NC`, **`30=NC`**, `31=NC`, **`32=NC`**, `33=GND`, `34=NC`, `35..38=GND` (4 shield tabs). **CRITICAL:** Pins `30 & 32` strictly `NC` (`GND` ONLY on `3, 4, 21, 27, 28, 33, 35..38`). |
| `U24` | **`TPS22916BYFPR`** | `C2150095` (`11,490` stock) | Ultra-thin `DSBGA-4` (`0.7 × 0.7 × 0.50 mm`, `2 A` / `18 mΩ`) `3.3 V` load switch gating `DISP1` (`VCI`, `VDDIO`, `DSI_PWR_EN`, `IM1:0`, `TP_INT_N`) + `U25 Ch2` `R35/R36` `4.7 kΩ` pull-ups via `U15 P0.5` (`DISP_PWR_EN`, `< 0.5 µA` sleep). |

---

## 4. Cellular Cat-1 bis, `S2` Hinged Nano-SIM (`J8`), Shared `U31` RF Switch & `G1` Standalone GNSS

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U3` | **Quectel `EG800QNALC-N03-SNNSA` (`EG800Q-NA`)** | `C20068931` (`181` stock, `$15.03`) | `17.7 × 15.8 × 2.40 mm` LGA-109 (`B.Cu`, governs `<= 2.40 mm` under `BT1`). North America **LTE Cat-1 bis** (`B2/B4/B5/B12/B13/B66`, **`10 Mbps DL / 5 Mbps UL`**, **single antenna**), `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep (`CFUN=0`) / `4.5 mA` idle, up to **`~2.0 A` TX burst**. `1.8 V` digital I/O domain (`VDD_EXT`). `Pin 79 USIM_DET` -> `J8 S/W`. |
| `U17` | **`SN74AVC4T774RSVR`** | `C779392` (`111,341` stock, `$0.521`) | `4-bit` dual-supply `1.8 V <-> 3.3 V` translator (`UQFN-16`, `1.8 × 2.6 × 0.55 mm` -> `F.Cu <= 0.90 mm`) for **2-wire `UART1` (`TX/RX`; `RTS/CTS` dropped)** — `OE#=GND`, `DIR1=+1V8_CELL`, `DIR2=GND`, unused Ch3/Ch4 inputs grounded. |
| `U23` | **`TXU0102DCUR`** | `C5217871` (`6,142` stock, `$0.856`) | `2-bit` push-pull `1.8 V -> 3.3 V` translator (`VSSOP-8`, `0.90 mm` -> `F.Cu`) for `MODEM_RI_N` & `MODEM_STATUS`. |
| `Q3`, `Q4` | **`2N7002KN`** | `C49009905` (`14,547` stock, `$0.0218`) | `DFN1006-3L` (`1.0 × 0.6 × 0.50 mm`, `F.Cu`) low-side drivers for `U3 PWRKEY` (`U26 P0.2`, `100 kΩ` PD) & `U3 RESET_N` (`U15 P0.6`). |
| `J8`, `ESD_SIM` | **`XUNPU SMN-305-ARP7`** (`C720512`, `B.Cu 1.40 mm`) + **`ESDA6V1W5`** (`C48677`, `B.Cu`) | `41,837` / `7,688` stock (`$0.203` / `$0.132`) | **`S2` internal hinged 4FF Nano-SIM socket (`13.0 × 14.1 × 1.40 mm`, `0` JLCPCB consignment parts)** replacing `U4` `MFF2` eSIM. `J8 S/W` wires to `U3 Pin 79 USIM_DET` w/ `R52` (`100 kΩ` PU to `+1V8_CELL`), `22 Ω` series `R44–R46`, `10 kΩ` `R47` PU, `100 nF` `C51`, and `ESDA6V1W5` ESD protection. |
| `J3`, `B2` | **Hirose `U.FL-R-SMT-1(10)`** (`C88373`) + **`Taoglas FXUB16.07.0150AQ`** | `J3`: `47,480` stock (`$0.207`); `B2`: Newark `73` stk (`~$2.70 USD`) / IBS `100` stk (`$3.45` @ 100) | `J3` is SMT-populated on `B.Cu` feeding `U31 RFIN` via `C76` (`100 pF`). Primary **`FXUB16.07.0150AQ`** (`617–6000 MHz` wideband LTE+GNSS FPC, `90.4 × 15.0 × 0.24 mm`, `150 mm` I-PEX MHF1 coax) folds along the non-conductive inner left sidewall + rear lip (`0.00 mm` outer shell growth, covering LTE B2/B4/B5/B12/B13/B66 + `1575.42 MHz` GNSS). *(LCSC LTE-only fallback: `ZIISOR TX4G-FPC-4015` `C454896`, `512` stk, `$0.385`.)* |
| `U31` | **Infineon `BGS12P2L6E6327` RF SPDT** | `C3312945` (`3,968` stock, `$0.370`) | `TSLP-6-4` (`0.70 × 1.10 × 0.31 mm`, `B.Cu`), `+37 dBm` RF switch sharing `J3`/`B2` between **`RF1` (`U3` LTE via `C52 33pF` + `L4 0R`, boot default `CTRL=0` via `R68 10k` PD)** and **`RF2` (`G1` GNSS via `C77 100pF`, `CTRL=1` from `U26 P0.6 RF_SW_GNSS`)**. `40–54 dB` isolation clamps `+23 dBm` LTE TX down to `-17 dBm` at `F1` (`+15 dBm` max). |
| `U28` | **`TPS22916BYFPR`** (`+3V3_GNSS` gate) | `C2150095` (`11,443` stock, `$0.1758`) | `DSBGA-4` (`0.50 mm` H, `F.Cu`), driven by `U15 P0.7 GNSS_PWR_EN` (`100 kΩ` `R64` PD) -> `<1 µA` GNSS off current. |
| `F1`, `U30` | **`TST TA0757A` SAW** (`C498204`) + **`MAX2659ELT+T` LNA** (`C28043`) | `2,181` / `13,987` stock (`$0.244` / `$1.292`) | `1575.42 MHz` SAW (`>40 dB` LTE rejection, `F.Cu 0.60 mm`) -> `C78 470pF` + `L7 6.8nH` -> `MAX2659ELT+T` (`20.5 dB` gain, `0.8 dB NF`, `F.Cu 0.55 mm`, `C80 33nF`) -> `C79 100pF` + `L8 6.2nH` -> `U29.40 RF_IN`. |
| `U29`, `Y2`, `Y3` | **`AT6558R-5N32`** (`C500608`) + **`1XXD26000MAA`** (`C135223`) + **`Q13FC13500004`** (`C32346`) | `5,479` / `15,241` / `466,254` stock (`$0.735` / `$0.586` / `$0.148`) | Multi-constellation `GPS + BeiDou + GLONASS` SoC (`QFN-40 5.0 × 5.0 × 0.90 mm`, `F.Cu`), `26 MHz` TCXO (`C91 1nF`), `32.768 kHz` RTC crystal (`2× 22pF C74/C75`), internal core buck (`L9 2.2µH` + `C81 4.7µF`). Wired to **`UART2` (`GPIO2 RXD`, `GPIO18 TXD` via `22 Ω` `R65/R66`)**, **`U15 P1.1` (`1PPS`)**, and **`U26 P0.3` (`RST_N`, `10 kΩ` `R67` PU to `+3V3_GNSS`)**. |
| `ANT2` | **Johanson `2450AT42A100E`** | `C2917719` (`1,376` stock, `$0.969`) | `5.0 × 2.0 × 1.1 mm` `2.4 GHz` Wi-Fi/BLE ceramic antenna in the **Top-Right keepout (`X=28.35..36.35, Y=1.25..6.40`, `8.00 × 5.15 mm`)** (`0.00 mm²` overlap with `DISP1` shield, `BT1`, or `SPK1`), fed from `U1 LNA_IN` via `50 Ω` CPWG + `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). |

---

## 5. Unlock & Hardware Security (`-FP1`), Flush `5 MP` `OV5640-FF` Camera (`CAM1`), Audio, Sensors & NFC

- **Unlock & Hardware Security (`0` `FP1`, `0` `ATECC608B`):**
  - Top-edge `FP1` / `J7` / `Q5` / `Q6` / `SPI3_HOST` and external `ATECC608B` are **removed** in Final Rev A (`GPIO2`/`GPIO18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3` now drive **`G1` `AT6558R-5N32` GNSS**; `GPIO45` retains its `10 kΩ` `R56` PD strapping resistor).
  - Device security relies on **`ESP32-S3FN8` hardware Secure Boot v2 + Flash Encryption** (protecting NVS secrets, Wi-Fi/LTE credentials, and salted pattern hashes at rest) paired with **`BLE` proximity auto-unlock + `BMI270` (`U10`) IMU motion-hold + `3×3` Android-style touchscreen swipe pattern** (`TP1` on `DISP1`) with a 4-digit touch PIN fallback.
- **Direct 8-Bit DVP `5 MP` Flush Camera (`CAM1`, `J6`, `U18`, `U21`, `U27` — Zero `HX6538-A`):**
  - **`5 MP` `OV5640-FF` (`2592 × 1944` JPEG, `8.5 × 8.5 × 5.10 ± 0.20 mm` bare `24P` `0.5 mm` DVP flex, e.g. `FD5640 500W-V11` / `Adafruit 5839`)** seated in the `9.0 × 9.0 mm` top-left PCB through-cutout (`Z=2.70..7.80 mm` = **`+4.40 mm` inner-lid FLUSH margin** in `12.85 mm` `W1` shell!) and plugged into `B.Cu`-mounted **`J6` (`FPC-05F-24PH15`, `C2856821`, `840` stock, `1.50 mm` H, bottom-contact)** immediately south of `CAM1`.
  - **Camera Rail Upgrade (`OV5640-FF`):** `U27` is **`1.5 V` `RT9013-15GB` (`C22435115`, `2,045` stock, `$0.0765`, `500 mA` `SOT-23-5`)** for `OV5640` `DVDD`, and **`J6` Pin 11 (`DOVDD`) + `U25 Ch1` `4.7 kΩ` SCCB pull-ups tie to `+2V8_CAM`** (`U21 RT9013-28GB`) because `OV5640` `DOVDD` max is `3.0 V`. *(Note: `OV2640` `0x30` fallback remains electrical/pinout-compatible on `J6` and `U25 Ch1`.)*
  - **Exact 24-pin `J6` (`SCH_ESP32-S3-EYE-MB V2.2` `J4` compatible):** Pin 1 `NC`, 2 `GND`, 3 `SDA` (`U25 SD1`), 4 `AVDD` (`+2V8_CAM`), 5 `SCL` (`U25 SC1`), 6 `RESET#` (`U26 P0.5` + `10 kΩ` PU to `+2V8_CAM`), 7 `VSYNC` (`GPIO37`), 8 `PWDN` (`U26 P0.4` + `10 kΩ` PD), 9 `HREF` (`GPIO44`), 10 `DVDD` (`+1V5_CAM` via `U27`), 11 `DOVDD` (`+2V8_CAM` via `U21`), 12 `Y9/D7` (`GPIO46` + `10 kΩ` PD), 13 `XCLK` (`GPIO48`), 14 `Y8/D6` (`GPIO36`), 15 `GND`, 16 `Y7/D5` (`GPIO35`), 17 `PCLK` (`GPIO47`), 18 `Y6/D4` (`GPIO34`), 19 `Y2/D0` (`GPIO3`), 20 `Y5/D3` (`GPIO33`), 21 `Y3/D1` (`GPIO10`), 22 `Y4/D2` (`GPIO12`), 23–24 `NC`.
  - **`I2C0` Back-Power Isolation:** `OV5640` `SCCB` (`0x3C`, or `OV2640` `0x30`) sits behind **`U25` `Ch1` (`SD1/SC1`)** with `4.7 kΩ` pull-ups to switched **`+2V8_CAM`** so unpowered `CAM1` (`CAM_PWR_EN = 0`) never clamps `I2C0`!
- **Audio (`MK1`, `U9`, `SPK1`, `Q1`):** **`MK1` `ICS-43434` (`C5656610`, `5,113` stock, `3.5×2.65×0.98 mm` I2S mic) sits on `B.Cu` (rear acoustic port, keeping `F.Cu <= 0.90 mm`)**, hardware-cut by `B.Cu` `Q1` (`AO3401A`) via `SW3` `LIVE` pole; `MAX98357AETE+T` (`C910544`, `30,636` stock, `3×3×0.8 mm` on `F.Cu`) driving **`SPK1` `Dragonstate HDK-150808ZA-8P` (`C52164134`, `126` stock, `$1.5349`, `15.0 × 8.0 × 2.5 mm` body + `0.5 mm` sponge, `8 Ω`, `0.8 W`, spring-contact)** pressure-mounted against `B.Cu` pads **top-center above `BT1`** (`0.00 mm²` overlap with `BT1`/`CAM1`/`ANT2`).
- **Sensors, Haptics & `U25` `I2C0` Isolation (`U10`, `U11`, `U12`, `U25`, `U26`, `M1`):**
  - `U10`: **Bosch `BMI270`** (`C2836813`, `23,146` stock, `2.5 × 3.0 × 0.80 mm` on `F.Cu`, `I2C0` `0x68`, `INT1 -> GPIO13` WoM).
  - **`U25` (`TCA9548ARGER`, `C555456`, `5,319` stock, `VQFN-24 4×4×1.00 mm` on `B.Cu`, `0x70`) + `U12` + `M1`:** `U25` isolates **`U12` (`DRV2605LDGST` `C425927`, `373` stock, `0x5A`) on `Ch0` (`SD0/SC0`)**, **`CAM1` (`OV5640` `0x3C` / `OV2640` `0x30`) on `Ch1` (`SD1/SC1`, PUs to `+2V8_CAM`)**, and **`TP1` (`FT3168` `0x38` / `CST820` `0x15`) on `Ch2` (`SD2/SC2`, `4.7 kΩ` PUs to `U24` `+3V3_DISP`)** so neither `CAM1` nor `DISP1`/touch can clamp `I2C0` when power-gated! `U12` (`B.Cu`, `1.10 mm`) drives **`M1` (`C0820B006F`, `C2894728`, `947` stock, `8.5 × 8.5 × 2.00 mm` `3 V` 2-wire coin ERM, bench-soldered to `B.Cu` pads)**.
  - `U11`: **`ST25DV04KC-JF6L3`** (`C5267457`, `3,641` stock, `WLCSP-10 1.5 × 1.6 × 0.55 mm` on `F.Cu`, `I2C0` `0x53/0x57`) + `~20 × 32 mm` rear perimeter coil over the `BT1` pocket backed by a `0.15 mm` MnZn ferrite absorber sheet.
- **Edge Switches (`SW1–SW4`, `B.Cu` flush at `X=36.35 mm` right PCB edge):** **`EVQP7C01P` (`C388883`, `4,895` stock, `3.55 × 3.5 × 1.35 mm` true side-push)** for `SW4 POWER` (`GPIO1` dedicated RTC wake, `10 kΩ` PU), `SW1 TALK` (`U26 P0.0`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), `SW2 SNAP` (`U26 P0.1`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), and `SW3` `K3-1311S-F1` (`C2911497`, `875` stock, `1.40 mm` H) 3-pos privacy slider (`LOCK` -> `U15 P1.4` / `LIVE` -> `Q1` gate / `MIC-OFF` -> `U15 P1.5`).

---

## 6. Power Tree & Sleep Current Budget (`502530` `350–400 mAh` Tier 3 cell)

- `U5` **`BQ24074RGTR`** (`C54313`, `6,454` stock, `3×3×0.90 mm` on `F.Cu`, `500 mA` charge, `CHG# -> U15 P0.3`).
- `U6` **`MAX17048G+T10`** (`C2682616`, `48,376` stock, `2×2×0.75 mm` on `F.Cu`, `I2C0` `0x36`).
- `U7` **`TPS63020DSJR`** (`C15483`, `8,169` stock, `3×4×1.00 mm`, **`B.Cu`** to keep `F.Cu <= 0.90 mm`) + **`L1` `YSMC0320H-1R5MB`** (`C41405950`, `5,420` stock, `1.5 µH`, `5.8 A Irms / 6.5 A Isat`, `19 mΩ`, `3.0 × 3.0 × 2.00 mm` `B.Cu`) -> `3.3 V` always-on buck-boost (`25 µA` PSM `Iq`).
- `U8` **`TPS63020DSJR`** (`C15483`, **`B.Cu`**) + **`L2` `YSMC0320H-1R5MB`** (`C41405950`, `B.Cu`) -> dedicated **`3.8 V` modem buck-boost (`EN = U15 P0.4 MODEM_EN`, `0.1 µA` sleep)** -> `U13` **`TPS22965DSGR`** (`C122837`, `4 A` / `6 A` peak load switch on `F.Cu`, `VBIAS=+3V3`, `CT=1 nF`) -> **`CBULK` (`5 × TAJB107K006RNJ`, `C16133`, `500 µF` total, `2.10 mm` `B.Cu`)** -> `U3` `VBAT` (handles `EG800Q-NA` `~2.0 A` TX bursts cleanly).
- **Deep sleep (`Pocket LOCK` / cellular & GNSS off):** `U7` (`27.8 µA`) + `U6` (`3 µA`) + `U10` (`3.5 µA` `BMI270` low-power accel) + `U15` + `U26` (`2 × 2 µA` = `4 µA`) + `U25` (`2 µA` `TCA9548ARGER`) + `U1` + `U_PSRAM` (`~16 µA`) + `U5` (`6.5 µA`) + `U31` (`1 µA` `BGS12P2L6E6327` `RF1` idle) + shutdown rails (`U8` `0.1`, `U9` `0.6`, `U13`/`U18`/`U24`/`U28` `< 0.4`, `U17`/`U23` `0.5`) = **`~66 µA`** (`~240 days` theoretical shelf on `380 mAh` `502530`; `~2–4 mA` LTE Cat-1 bis eDRX/PSM standby away from Wi-Fi; **`~22 mA` active GNSS acquisition** when `U28` `+3V3_GNSS` is gated ON).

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
| `U15 P0.2` | `CAM_PWR_EN` | Out | `U18`/`U21`/`U27` camera rails (`+3V3_CAM`, `+2V8_CAM`, `+1V5_CAM`) | `0` (`100 kΩ` PD) |
| `U15 P0.3` | `CHG_STAT_N` | In | `U5` (`BQ24074`) `CHG#` | `100 kΩ` PU |
| `U15 P0.4` | `MODEM_EN` | Out | `U8` (`TPS63020`) `EN` + `U13` `ON` | `0` (`100 kΩ` PD) |
| `U15 P0.5` | `DISP_PWR_EN` | Out | `U24` (`TPS22916`) `DISP1` (`VCI`, `VDDIO`, `DSI_PWR_EN`, `IM1:0`) | `0` (`100 kΩ` PD -> `<0.5 µA`) |
| `U15 P0.6` | `MODEM_RST_CTL` | Out | `Q4` -> `U3 RESET_N` | `0` (`100 kΩ` PD) |
| `U15 P0.7` | `GNSS_PWR_EN` | Out | `U28` (`TPS22916BYFPR`) `+3V3_GNSS` (`U29`/`U30`/`Y2`) | `0` (`100 kΩ` `R64` PD -> `<1 µA`) |
| `U15 P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` PD) |
| `U15 P1.1` | `GNSS_1PPS` | In | `U29` `AT6558R-5N32` `1PPS` (`G1`) | Hi-Z / input when `+3V3_GNSS` off |
| `U15 P1.2` | `LCD_TE` | In | `J4` Pin 2 `DO0180FMST08` tearing-effect sync | Default input |
| `U15 P1.3` | `TP_INT_N` | In | `J4` Pin 12 `FT3168`/`CST820` `TP INT#` (`10 kΩ` `R61` PU to `+3V3_DISP`) | `EXP_INT_N` |
| `U15 P1.4` | `SW3_LOCK_N` | In | `SW3` pos 1 (`LOCK`) | `100 kΩ` PU |
| `U15 P1.5` | `SW3_MICOFF_N` | In | `SW3` pos 3 (`MIC-OFF`) | `100 kΩ` PU |
| `U15 P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U23`) | `EXP_INT_N` on eDRX wake |
| `U15 P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U23`) | Dedicated boot/ready indicator |
| **`U26 P0.0`** | `SW1_TALK_N` | In | `SW1` TALK button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.1`** | `SW2_SNAP_N` | In | `SW2` SNAP button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.2`** | `MODEM_PWRKEY_CTL` | Out | `Q3` -> `U3 PWRKEY` | `0` (`100 kΩ` PD) |
| **`U26 P0.3`** | `GNSS_RST_N` | Out | `U29` `AT6558R-5N32` `nRST` (`10 kΩ` `R67` PU to `+3V3_GNSS`) | `0` (`+3V3_GNSS` off) |
| **`U26 P0.4`** | `CAM_PWDN` | Out | `J6` `OV5640` `PWDN` (`0=Norm, 1=Sleep`) | `0` (`10 kΩ` PD) |
| **`U26 P0.5`** | `CAM_RST_N` | Out | `J6` `OV5640` `RESET#` (`0=Reset, 1=Norm`) | `0` (`10 kΩ` PD) |
| **`U26 P0.6`** | `RF_SW_GNSS` | Out | `U31` `BGS12P2L6E6327` `CTRL` (`0=LTE RF1`, `1=GNSS RF2`) | `0` (`10 kΩ` `R68` PD -> LTE default) |
| **`U26 P0.7..P1.7`** | `U26_SPARE` | — | `9` spare expander pins (`A2=0,A1=0,A0=1` -> `0x21`) | Unconnected |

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
| `0x3C` (Mux Ch1) | `J6` (`OV5640` `SCCB`; `OV2640` `0x30`) | `U25` `SD1/SC1` | `4.7 kΩ` PUs to **`+2V8_CAM`**; isolated when `CAM_PWR_EN=0` |
| `0x38` / `0x15` (Mux Ch2) | `TP1` (`FT3168` `0x38` / `CST820` `0x15` on `J4`) | `U25` `SD2/SC2` | `4.7 kΩ` PUs to **`+3V3_DISP`**; auto-probed by firmware, isolated when `DISP_PWR_EN=0` |
