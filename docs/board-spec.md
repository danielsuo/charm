# Charm Hardware Specification (`v6` — Option B Tier 3 Square AMOLED + Cat-1 bis)

_Canonical hardware specification (`v19` / `v6`, Dec 6, 2026) implementing Option B Tier 3: compact square QSPI AMOLED, single-antenna LTE Cat-1 bis (`EG800Q-NA`), L-shaped perimeter RF clearance, top-edge fingerprint strip (`FP1`), bottom mid-mount USB-C (`J1`), coplanar `[LiPo || PCB]` layout, and soldered `32 GB` eMMC (`U_EMMC`). (Option A `v5` portrait e-ink remains preserved on git branches `step2-spec-v5` and `step3-firmware`.)_

---

## 0. Executive Summary & Honest Envelope Delta

| Parameter | Option B Target | Verified Option B (`v6`) Result | Root Physical Driver |
|---|---|---|---|
| **Outer Envelope** | `~48–50 × 48–50 × ~5.2–5.8 mm` | **`54.0 × 54.0 × 6.10 mm`** *(or `5.80 mm` w/ stepped `0.30 mm` rear modem pocket + `1.25 mm` glass)* | `2.16"` `480×480` OLED glass OD is `43.30 × 43.30 mm`; adding a `6.70 mm` (`>= 5.0 mm` target) L-antenna RF keepout along Top + Right edges sets `50.0 × 50.0 mm` inner cavity (`54.0 mm` outer w/ `2.0 mm` wall). Z-floor is `1.40` (OLED) + `0.15` (shield) + `1.00` (front thin ICs, max `TPS63020DSJR`) + `0.60` (6L PCB) + `2.40` (`EG800Q-NA`) + `0.55` (rear wall) = **`6.10 mm`** (`5.80 mm` in battery bay). |
| **Display** | `~1.8–2.1"` QSPI/SPI AMOLED + on-cell touch | **`2.16"` `480 × 480` Square QSPI AMOLED** (`CO5300` + `CST9220` touch, `43.30 × 43.30 mm` OD, `38.99 × 38.99 mm` VA) | True 1:1 square active area; standard `24-pin 0.5 mm` ZIF FPC (`J4`, `C2797213` `1,570` stock). Verified on Waveshare `ESP32-S3-Touch-AMOLED-2.16-Schematic.pdf`: `J4` runs from **`VCC3V3` only** (Pins 11 & 15), removing external `ELVDD`/`ELVSS` PMIC, `UC8253`, and `U14` frontlight. **Sourcing flag:** bare panel is not a stocked LCSC SKU (vendor/harvest sourced). |
| **Compute** | `ESP32-S3-PICO-1-N8R8` (`7×7 mm`) | **`ESP32-S3-PICO-1-N8R8`** (`C7545129`, `754` stock, `7.0 × 7.0 × 0.90 mm`, `8 MB` Flash + `8 MB` Octal PSRAM) | Uses `muse-gadget-sdk` `partitions_muse_8mb.csv` (dual `3.875 MB` OTA); offline assets/clips move to `32 GB` soldered eMMC (`U_EMMC`). *(Swap note: `ESP32-S3FN8` `C2913196` + `W25Q128JVEIQ` `C2456297` restores `16 MB` `partitions_muse.csv` at `+48 mm²`.)* |
| **Cellular** | LTE Cat-1 bis (`10/5 Mbps`, 1 antenna) | **Quectel `EG800Q-NA`** (`EG800QNALC-N03-SNNSA`, `C20068931`, `158` stock, `17.7 × 15.8 × 2.40 mm`) | North America `LTE-FDD B2/B4/B5/B12/B13/B66`, `10 Mbps DL / 5 Mbps UL`, single antenna, `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep / `4.5 mA` idle, up to **`~2.0 A` peak TX burst**. *(Global multi-region bands require `24×24 mm` `A7670G`/`SIM7670G`, `+296 mm²` PCB penalty.)* |
| **Storage** | Soldered `eMMC` (`<= 1.0 mm`) preferred over `SD-NAND` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** (`C2803245`, `596` stock, `FBGA-153 11.5 × 13.0 × 0.80 mm`) | **Verified XY + Z + routing fit:** `149.5 mm²` at `0.80 mm` height fits cleanly on the front face of the `1,268.7 mm²` `0.6 mm` 6-layer PCB (`1-bit` SDMMC `CLK/CMD/D0`; outer-2-row BGA fanout without blind/buried vias). Fallback: `MKDV4GCL-ABB` (`4 Gbit / 512 MB` `LGA-8 6×8×0.8 mm`, `C7500178`, `3,556` stock). |
| **Top-Edge `FP1`** | Smallest capacitive `FP1` on **TOP edge** (`<= 6.8 mm` / `7.4 × 15.0 mm` budget) | **Flagged Delta + Bare-Strip Design:** `FPC1540`/`GF3208`-class SPI edge strip (`~3.8 × 13.0 × 1.1 mm`) via rear `J7` (`C2856815`) | **Honest geometric audit:** Every stocked off-the-shelf UART module (`Grow R502-A` `Ø 22.0×4.2`, `R558-S` `Ø 21.0×6.2`, `HLK-ZW101` `Ø 21.0×5.0`, `HLK-FPM383C` `20×20×5.0`) overflows a `<= 6.8 mm` vertical edge by **`+13.2 to +15.2 mm`**. Only a smartphone-class bare SPI strip (`~3.8 × 13.0 mm`) fits on the `6.1 mm` top edge; requires distributor/flex sourcing + host/companion matching, or upper-rear `R502-A` fallback (`J7_ALT`). |
| **Bottom Edge** | Mid-mount USB-C `J1` | **Hanbo `MC-109-C16-EP16`** (`C22374573`, `3,830` stock, `3.16 mm` body) | Sunk into a stepped bottom PCB notch (`1.40 + 0.15 + 3.16 + 0.55 = 5.26 mm <= 6.10 mm`). |
| **Speaker** | Ultra-thin `SPK1` | **Dragonstate `HDK-150806ZA-1P`** (`C19725765`, `46` stock, `15.0 × 8.0 × 2.5/2.9 mm`, `6 Ω`, `0.7 W`, `IP67` spring pads) | Fits inside PCB cutout (`5.10 mm` Z). Alt: `Same Sky CMS-150803-088S-X8` (`C20181964`, `8` stock, `15.0 × 8.0 × 3.0 mm`, `8 Ω`, `IPX8`). |

---

## 1. Mechanical Envelope, Coplanar XY Partitioning & Z-Stack Math

### 1.1 Outer Slab & Inner Cavity (`54.0 × 54.0 × 6.10 mm`)
- **Outer dimensions:** **`54.0 × 54.0 × 6.10 mm`** (`2.0 mm` CNC non-conductive FR4/G10 or PEEK/glass-filled nylon perimeter wall -> **`50.0 × 50.0 mm = 2,500.0 mm²`** inner cavity occupying `X = 2.0..52.0 mm`, `Y = 2.0..52.0 mm`).
- **Front face (`DISP1` alignment):** The `2.16"` `480×480` square AMOLED (`43.30 × 43.30 mm` outer glass + metallic cathode shield, `38.99 × 38.99 mm` active area) is **biased to the Bottom-Left** (`X = 2.0..45.3 mm`, `Y = 2.0..45.3 mm`). This leaves a contiguous **`6.70 mm` metal-free perimeter band** strictly outside `DISP1`'s shield along the **Top (`Y = 45.3..52.0 mm`)** and **Right (`X = 45.3..52.0 mm`)** edges (`+2.0 mm` non-conductive housing wall = `8.70 mm` to outer edge). *(Cosmetic cover glass may span symmetrically with non-conductive black-mask ink while keeping conductive ITO/display shield strictly inside `X <= 45.3, Y <= 45.3`.)*

### 1.2 Exact Non-Overlapping Cavity XY Partitioning (`50.0 × 50.0 mm = 2,500.0 mm²`)
Unlike `v5`'s portrait upper-PCB / lower-battery split (`53 × 98 mm`), Option B uses a **coplanar `[BT1 || Windowed L-Shaped PCB]`** layer immediately behind `DISP1`'s `0.15 mm` Kapton/EMI barrier, with **every RF zone strictly outside `DISP1` (`0.0 mm` overlap)**:

| Cavity Zone | Exact Cavity Coordinates (`mm`) | Area (`mm²`) | Contents & RF/Mechanical Design Rules |
|---|---|---|---|
| **1. `ANT1` L-RF Keepout** | `X = 22.0..52.0, Y = 45.3..52.0` (`30.0×6.7`) + `X = 45.3..52.0, Y = 22.0..45.3` (`6.7×23.3`) | **`357.1 mm²`** | `ANT1` (`Ignion NN03-310`, `30.0 × 3.0 × 1.0 mm`) along Top-Right arm (`X = 22.0..52.0, Y = 48.0..51.0`). **`6.70 mm` clear of `DISP1` shield** (`>= 5.0 mm` target met; `0.0 mm` overlap). *Honest RF note: `6.70 mm` is narrower than Ignion's `12.0 mm` ideal EVB clearance -> expect `~1–2 dB` low-band (`698–960 MHz`) derating requiring VNA `π`-matching.* |
| **2. Top-Left `FP1` Pocket** | `X = 2.0..16.0, Y = 45.3..52.0` (`14.0×6.7`) | **`93.8 mm²`** | Top-edge bare SPI strip (`~3.8 × 13.0 × 1.1 mm`) seated in non-conductive top wall (`6.0 mm` lateral gap `X = 16.0..22.0` to `ANT1` left edge). |
| **3. `ANT2` Bottom-Right Keepout** | `X = 45.3..52.0, Y = 2.0..14.0` (`6.7×12.0`) | **`80.4 mm²`** | `ANT2` (`Johanson 2450AT42A100E`, `5.0 × 2.0 × 1.1 mm` w/ `5.0 × 8.0 mm` ground-free keepout) strictly outside `DISP1` shield (`X = 45.3`), **`8.0 mm`** clear of `ANT1` Right arm (`Y = 14.0..22.0`), **`>= 34 mm`** from `ANT1` Top-Right body, and **`>= 13.8 mm`** clear of `J1`. Feeds `U1` via `~6 mm` `50 Ω` CPWG. |
| **4. Coplanar Battery (`BT1`)** | `X = 2.0..22.0, Y = 7.0..42.0` (`20.0×35.0`) | **`700.0 mm²`** | `322035`-class `3.7 V ~420–450 mAh` pouch cell (`3.20 mm` tall + `0.40 mm` swell gap), bounded clear of `J1` bottom notch (`Y = 2.0..7.0`) and all RF zones. |
| **5. Main PCB (`0.60 mm` 6L FR4)** | Remaining inverted-L / notched cavity (`1,268.7 mm²`) | **`1,268.7 mm²`** | Double-sided assembly with **strict height segregation**: **Front <= `1.00 mm` ICs only**; **Rear tall parts (`1.10–2.40 mm`) + cutouts**. |
| **Total Inner Cavity** | `50.0 × 50.0 mm` | **`2,500.0 mm²`** | **`100.0%` accounted (`357.1 + 93.8 + 80.4 + 700.0 + 1,268.7 = 2,500.0 mm²`)**. |

### 1.3 Double-Sided PCB Occupancy Proof (`1,268.7 mm²` PCB)
- **Front (display-facing) surface (`<= 1.00 mm` max JEDEC height = `320.6 mm² / 1,268.7 mm²` = `25.3%`, leaving `74.7%` for 0402 passives, 6-layer BGA fanout, and RF trace routing):**
  - `U_EMMC` (`KLMBG2JETD-B041`, `11.5 × 13.0 × 0.80 mm`): `149.5 mm²`
  - `U1` (`ESP32-S3-PICO-1-N8R8`, `7.0 × 7.0 × 0.90 mm`): `49.0 mm²`
  - `U15` (`PCA9535AHF,128` `HWQFN-24`, `4.0 × 4.0 × 0.75 mm`): `16.0 mm²`
  - `U16` (`HX6538-A` WLCSP65, `2.3 × 5.6 × 0.60 mm`) + `U19` (`W25Q16JVUXIQ` USON-8, `2.0 × 3.0 × 0.60 mm`) + `Y2` (`3.2 × 2.5 × 0.80 mm`): `26.9 mm²`
  - `U7` + `U8` (`2 × TPS63020DSJR`, `3.0 × 4.0 × 1.00 mm`): `24.0 mm²`
  - `MK1` (`ICS-43434`, `3.5 × 2.65 × 0.98 mm`): `9.3 mm²`
  - `U5` (`BQ24074RGTR`, `3.0 × 3.0 × 0.90 mm`) + `U9` (`MAX98357AETE+T`, `3.0 × 3.0 × 0.80 mm`): `18.0 mm²`
  - `U10` (`BMI270`, `2.5 × 3.0 × 0.80 mm`) + `U23` (`TXU0102DCUR`, `2.0 × 3.1 × 0.90 mm`): `13.7 mm²`
  - `U6` (`MAX17048G+T10`, `2.0 × 2.0 × 0.80 mm`) + `U13` (`TPS22965DSGR`, `2.0 × 2.0 × 0.55 mm`): `8.0 mm²`
  - `U11` (`ST25DV04KC-JF6L3` `WLCSP-10`, `1.5 × 1.6 × 0.55 mm`): `2.4 mm²`
  - `U20` (`LP590718QDQNRQ1` `X2-SON-4`, `1.0 × 1.0 × 0.40 mm`): `1.0 mm²`
  - `U18` + `U24` (`2 × TPS22916BYFPR` `DSBGA-4`, `0.7 × 0.7 × 0.50 mm`): `1.0 mm²`
  - `Q3`, `Q4`, `Q6` (`3 × 2N7002KN` `DFN1006-3L`, `1.0 × 0.6 × 0.50 mm`): `1.8 mm²`
- **Rear-facing surface & cutouts (`<= 2.40 mm` SMT max = `1,180.2 mm² / 1,268.7 mm²` = `93.0%`, leaving `88.5 mm²` rear margin + `948.1 mm²` front passive/routing margin):**
  - `U3` (`EG800Q-NA`, `17.7 × 15.8 × 2.40 mm`): `280.0 mm²`
  - `J8` (`NANO SIM 7P H1.37`, `13.0 × 13.0 × 1.37 mm`): `169.0 mm²`
  - `SPK1` cutout (`15.0 × 8.0 mm` `HDK-150806ZA-1P`, `2.90 mm`): `120.0 mm²`
  - `M1` cutout (`Ø 10.0 mm` `VC1027`, `2.70 mm`): `79.0 mm²`
  - `CAM1` cutout (`8.5 × 8.5 mm` lens block, `4.00 mm`): `72.0 mm²`
  - `J1` bottom-center USB-C cutout (`9.0 × 7.0 mm` `MC-109-C16-EP16`, `3.16 mm`): `63.0 mm²`
  - `J4` OLED FPC (`24P 0.5 mm`, `15.0 × 4.0 × 2.00 mm`): `60.0 mm²`
  - `J6` CAM FPC (`22P 0.5 mm`, `14.0 × 4.0 × 2.00 mm`): `56.0 mm²`
  - `U25` (`TCA9548APWR` `TSSOP-24`, `7.8 × 6.4 × 1.20 mm` — isolates `U12` `0x5A` on `Ch0` & `TP1` `0x5A` on `Ch1`): `49.9 mm²`
  - `CBULK` (`5 × TAJB107K006RNJ`, `3.5 × 2.8 × 2.10 mm`): `49.0 mm²`
  - `SW1`, `SW2`, `SW4` (`3 × K2-1107ST-A4DW-06` PCB pad `4.0 × 3.0 mm` each, `1.40 mm` H): `36.0 mm²`
  - `SW3` (`K3-1311S-F1`, `9.7 × 2.7 × 1.40 mm`): `26.2 mm²`
  - `U17` (`TXU0204PWR` `TSSOP-14`, `4.4 × 5.0 × 1.20 mm`): `22.0 mm²`
  - `J7` (`FPC-05F-8PH15`, `6.0 × 3.0 × 1.50 mm`): `18.0 mm²`
  - `L1`, `L2` (`2 × YSMC0320H-1R5MB`, `3.0 × 3.0 × 2.00 mm`, `6.5 A Isat`): `18.0 mm²`
  - `U21`, `U22` (`RT9013-28GB`, `XC6206P152MR`, `2 × 3.0 × 2.9 × 1.45 mm`): `17.4 mm²`
  - `Q1`, `Q5` (`2 × AO3401A`, `2 × 3.0 × 2.9 × 1.12 mm`): `17.4 mm²`
  - `U12` (`DRV2605LDGST` `VSSOP-10`, `3.0 × 4.9 × 1.10 mm`): `14.7 mm²`
  - `ESD_USB` (`USBLC6-2SC6`, `3.0 × 2.8 × 1.45 mm`) + `ESD_SIM` (`ESDA6V1W5`, `2.1 × 2.0 × 1.10 mm`): `12.6 mm²`

### 1.4 Honest Zone-by-Zone Z-Stack Budget (`6.10 mm` slab)

| Stack Layer | Battery Zone (`BT1`) | Double-Sided PCB + `EG800Q-NA` Zone | Cutout Zones (`SPK1` / `M1` / `CAM1` / `J1`) |
|---|---|---|---|
| **Front Display (`DISP1`)** | `1.40 mm` | `1.40 mm` | `1.40 mm` |
| **Kapton / EMI Barrier** | `0.15 mm` | `0.15 mm` | `0.15 mm` |
| **Front-Side SMT / Cutout** | — | **`1.00 mm`** max (`TPS63020DSJR`; all `>1.0 mm` parts moved to rear or DFN/WLCSP/DSBGA) | *Cutout (`0 mm` PCB)* |
| **6-Layer FR4 Core** | — | `0.60 mm` | *Cutout (`0 mm` PCB)* |
| **Rear-Side Component / Cell** | `3.20 mm` (`BT1`) + `0.40 mm` (swell) | `2.40 mm` (`EG800Q-NA`) | `2.90 mm` (`SPK1`) / `2.70 mm` (`M1`) / `4.00 mm` (`CAM1`) / `3.16 mm` (`J1`) |
| **Rear Wall / Bezel** | `0.65 mm` (+`0.15 mm` ferrite where NFC coil sits) | `0.55 mm` | `0.65 mm` (`SPK1`/`M1`) / `0.55 mm` (`CAM1` flush ring) |
| **Zone Total** | **`5.80 mm`** (`5.95 mm` at NFC coil) | **`6.10 mm`** *(drops to `5.80 mm` w/ `0.30 mm` stepped rear pocket + `1.25 mm` glass)* | **`5.10 mm`** (`SPK1`), **`4.90 mm`** (`M1`), **`6.10 mm`** (`CAM1`), **`5.26 mm`** (`J1`) |

> **Honest engineering verdict on `<= 5.8 mm` target:** Moving `J7`, `L1`/`L2`, `U12`, `U17`, `U21`, `U22`, `U25`, `Q1`, `Q5`, `ESD_USB`, `ESD_SIM`, and `SW1–SW4` to the rear face and using `<= 0.75 mm` `HWQFN`/`WLCSP`/`DSBGA`/`X2-SON`/`DFN1006` front parts trims the slab from `6.20 mm` to **`6.10 mm`** (`+0.30 mm` over `5.80 mm`). Reaching `5.80 mm` requires a `0.30 mm` stepped rear enclosure pocket over `EG800Q-NA` and `<= 1.25 mm` front panel glass.

---

## 2. Core Compute, Memory & Soldered eMMC (`U1`, `U_EMMC`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U1` | **`ESP32-S3-PICO-1-N8R8`** | `C7545129` (`754` stock, `$7.59`) | `LGA-56 7.0 × 7.0 × 0.90 mm` SiP integrating `40 MHz` crystal, **`8 MB` QSPI Flash + `8 MB` Octal (OPI) PSRAM**, and RF matching. **Critical datasheet pin constraint:** On `-N8R8`, `SPICS1` and `GPIO33–GPIO37` connect the internal Octal PSRAM and **cannot be assigned** — leaving **`33` usable GPIOs** (`GPIO0–21`, `GPIO38–48`). Native `GPIO19/20` USB-Serial/JTAG handles console + flashing (reclaiming `GPIO43/44`). |
| `U_EMMC` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** | `C2803245` (`596` stock, `$30.41`) | `FBGA-153 11.5 × 13.0 × 0.80 mm` (`<= 1.0 mm`!). Configured for `3.3 V VCC` & `3.3 V VCCQ` (zero level shifter) in **1-bit SDMMC** mode (`EMMC_CLK` `GPIO21`, `EMMC_CMD` `GPIO38`, `EMMC_D0` `GPIO39` -> `5 MB/s` @ `40 MHz`), using only outer-2-row BGA balls for clean 6-layer `0.10/0.10 mm` fanout. *(16 GB alt: `KLMAG1JETD-B041` `C499919`, `734` stock, `$19.42`; ultra-compact fallback if reverting to 4-layer PCB: `MKDV4GCL-ABB` `C7500178` `4 Gbit / 512 MB` `LGA-8 6.0 × 8.0 × 0.80 mm`, `3,556` stock, `$14.36`.)* |
| `J1` | **Hanbo `MC-109-C16-EP16`** | `C22374573` (`3,830` stock) | Bottom-edge mid-mount 16-pin USB-C (`3.16 mm` height) in a stepped bottom PCB notch (`CC1/CC2` `5.1 kΩ` PD, `VBUS` -> `U5`, `D+/D-` -> `GPIO19/20`). |
| `ESD_USB` | **`USBLC6-2SC6`** | `C7519` (`18,855` stock) | USB `D+/D-` & `VBUS` ESD (`SOT-23-6L`). |

---

## 3. Display & Touch (`DISP1`, `TP1`, `J4`, `U24`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `DISP1` | **Waveshare `2.16"` `480 × 480` Square QSPI AMOLED + `CST9220` Touch** | Turnkey (`~1.40 mm` stack; **vendor/harvest sourced**) | `43.30 × 43.30 mm` OD, `38.99 × 38.99 mm` VA (`222` PPI true 1:1 square), **`CO5300` QSPI display IC** + **`CST9220` capacitive touch IC** (I2C **`0x5A`** via `espressif/esp_lcd_touch_cst9220` or `waveshare/esp_lcd_touch_cst9217`). **Verified `VCC3V3`-only rail proof:** `waveshareteam/ESP32-S3-Touch-AMOLED-2.16` `ESP32-S3-Touch-AMOLED-2.16-Schematic.pdf` `J4` (24-pin `0.5 mm` FPC) supplies **`VCC3V3` only** on Pins 11 & 15 (`Pin 24 DSI_PWR_EN` `10 kΩ` PU to `VCC3V3`, decoupled w/ `2 × 10 µF + 2 × 100 nF`; zero `1.8 V` pin on `J4`), confirmed by `muse-gadget-sdk` `board_waveshare_s3_216.c` leaving all non-`VCC3V3`/`A3V3` `AXP2101` rails unconnected. **Sourcing flag:** bare panel is not a stocked LCSC SKU and must be ordered directly from Waveshare/display supplier (or harvested from the `ESP32-S3-Touch-AMOLED-2.16` board). |
| `J4` | **Kinghelm `KH-FG0.5-H2.0-24PIN`** | `C2797213` (`1,570` stock) | `24-pin 0.5 mm` bottom-contact right-angle ZIF FPC (`2.00 mm` tall, rear-mounted) matching Waveshare `2.16"` `J4` pinout (`GPIO4–9` QSPI, `U15 P0.0` `LCD_RST`, `U15 P0.1` `TP_RST`, `U15 P1.3` `TP_INT`, `U15 P0.5` `DISP_PWR_EN` -> `U24`). |
| `U24` | **`TPS22916BYFPR`** | `C2150095` (`11,620` stock) | Ultra-thin `DSBGA-4` (`0.7 × 0.7 × 0.50 mm`, `2 A` / `18 mΩ`) `3.3 V` load switch gating `DISP1` `VCC3V3` via `U15 P0.5` (`DISP_PWR_EN`, `< 0.5 µA` sleep). |

---

## 4. Cellular Cat-1 bis & L-Shaped Perimeter RF (`U3`, `ANT1`, `ANT2`, `J8`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U3` | **Quectel `EG800QNALC-N03-SNNSA` (`EG800Q-NA`)** | `C20068931` (`158` stock, `$15.18`) | `17.7 × 15.8 × 2.40 mm` LGA-109. North America **LTE Cat-1 bis** (`B2/B4/B5/B12/B13/B66`, **`10 Mbps DL / 5 Mbps UL`**, **single antenna**), `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep (`CFUN=0`) / `4.5 mA` idle, up to **`~2.0 A` TX burst**. `1.8 V` digital I/O domain (`VDD_EXT`). *(Multi-region global alternative: `A7670G` `C5846957` `57` stock or `SIM7670G-LNGV` `C45935408` `31` stock, `24 × 24 mm`, adds `+296 mm²` PCB penalty.)* |
| `U17` | **`TXU0204PWR`** | `C4363888` (`1,182` stock) | `4-bit` fixed-direction push-pull `1.8 V <-> 3.3 V` translator (`TSSOP-14`, `1.20 mm` max -> rear-mounted) for `UART1` (`TX/RX/RTS/CTS`). `OE` tied to `U3 VDD_EXT` w/ `10 kΩ` PD; enforces clean `GPIO45` boot strapping. |
| `U23` | **`TXU0102DCUR`** | `C5217871` (`1,413` stock) | `2-bit` push-pull `1.8 V -> 3.3 V` translator (`VSSOP-8`, `0.90 mm` -> front-mounted) for `MODEM_RI_N` & `MODEM_STATUS` (`OE` -> `U3 VDD_EXT` w/ `10 kΩ` PD). |
| `Q3`, `Q4` | **`2N7002KN`** | `C49009905` (`14,540` stock) | `DFN1006-3L` (`1.0 × 0.6 × 0.50 mm`) low-side drivers for `U3 PWRKEY` (`GPIO46`, `100 kΩ` PD) & `U3 RESET_N` (`U15 P0.6`). |
| `J8`, `ESD_SIM` | **`NANO SIM 7P H1.37`** (`C7529384`) + **`ESDA6V1W5`** (`C48677`) | `67,060` / `14,065` stock | Ultra-thin `1.37 mm` push-push nano-SIM socket (`13×13 mm`). `U4` (`MFF2` `DFN-8 5×6 mm`, DNP) remains reserved in parallel via `0 Ω` DNI straps. |
| `ANT1` | **Ignion `NN03-310` (`TRIO mXTEND`)** | DigiKey `1446-NN03-310-ND` / `C5182408` | `30.0 × 3.0 × 1.0 mm` SMD antenna at Top-Right (`X = 22.0..52.0, Y = 48.0..51.0`) inside the **`6.70 mm` L-shaped metal-free clearance (`357.1 mm²`)** along Top + Right edges (`0.0 mm` overlap with `DISP1` shield, `>= 6.0 mm` from `FP1` pocket, `>= 8.0 mm` from `ANT2` keepout, `>= 25 mm` from `J1`). Covers `698–960 / 1710–2690 MHz` via `50 Ω` CPWG + `π`-match + `J3` (`U.FL`, DNP). |
| `ANT2` | **Johanson `2450AT42A100E`** | `C2917719` (`1,391` stock) | `5.0 × 2.0 × 1.1 mm` `2.4 GHz` Wi-Fi/BLE ceramic antenna in the **Bottom-Right keepout (`X = 45.3..52.0, Y = 2.0..14.0`, `80.4 mm²`)** (`0.0 mm` overlap with `DISP1` shield, `>= 34 mm` from `ANT1` Top-Right feed, `>= 13.8 mm` from `J1`), fed from `U1 LNA_IN` via `~6 mm` `50 Ω` CPWG + `π`-match. |

---

## 5. Top-Edge Fingerprint (`FP1`), Camera (`U16`/`CAM1`), Audio, Sensors & NFC

- **Top-Edge `FP1` (`J7`):**
  - **Primary Option B Design (fits `<= 6.1 mm` top edge within `7.4 × 15.0 mm` max budget):** **`FPC1540` / `Goodix GF3208`-class bare SPI side-button capacitive strip (`~3.8 × 13.0 × 1.1 mm`)** mounted on a custom flex tail into rear-mounted **`J7` (`8-pin 0.5 mm FPC`, `FPC-05F-8PH15`, `C2856815`, `20,745` stock, `1.50 mm` H)** on shared `SPI3` (`SPI3_MOSI/MISO/SCLK` + `FP_CS_N` + `FP_IRQ_N` -> `U15 P1.1` + `FP_PWR_EN` -> `U15 P0.7` / `Q5` `AO3401A`). **Flagged sourcing/firmware delta:** bare side-key strips are not stocked as turnkey UART modules on LCSC/DigiKey (sourced via distributor/mobile flex assembly) and output raw 8-bit grayscale frames (requiring host template matching or a tiny companion MCU).
  - **Off-the-shelf UART fallback (`J7_ALT` `SH1.0-6P` `C7430448`, `28,570` stock):** `Grow R502-A` (`Ø 22.0 × 4.2 mm`) or `R558-S` (`Ø 21.0 × 6.2 mm`) — **cannot mount on a `6.1 mm` top edge (`+15.0 mm` width overflow)** and must mount on the upper rear face (`+0.3 mm` local pocket) if turnkey match-on-module is chosen over edge placement.
- **Camera (`U16`, `U19`, `Y2`, `CAM1`, `J6`, `U18/U20/U21/U22`):** Unchanged functional `muse-gadget-sdk` `camera_sscma.c` pipeline (`HX6538-A` WLCSP65 `2.3×5.6×0.6 mm` + `Y2` `X322524MSB4SI` `C15643` + `OV5647` 22-pin `0.5 mm` MIPI CSI-2 flex in rear `J6` `C2856804`), with **`U18` (`TPS22916BYFPR` `0.50 mm`), `U19` (`W25Q16JVUXIQ` `0.60 mm`), and `U20` (`LP590718QDQNRQ1` `0.40 mm` `1.8 V`)** on the front face and `U21`/`U22` (`2.8 V`/`1.5 V` `SOT-23` LDOs, `1.45 mm`) on the rear face. Driven on **`SPI3_HOST`** at `12 MHz` (`GPIO44/47/48`, `CAM_CS_N = GPIO10`, `CAM_SYNC = U15 P1.2`).
- **Audio (`MK1`, `U9`, `SPK1`, `Q1`):** `ICS-43434` (`C5656610`, `5,812` stock, `3.5×2.65×0.98 mm` I2S mic) hardware-cut by rear `Q1` (`AO3401A`) via `SW3` `LIVE` pole; `MAX98357AETE+T` (`C910544`, `31,730` stock, `3×3×0.8 mm`) driving **`SPK1` `Dragonstate HDK-150806ZA-1P` (`C19725765`, `46` stock, `15.0 × 8.0 × 2.5/2.9 mm`, `6 Ω`, `0.7 W`, `IP67` spring-contact)** in its PCB cutout (`Same Sky CMS-150803-088S-X8` `C20181964` drop-in `8 Ω` alt).
- **Sensors, Haptics (`I2C0` Collision-Free via `U25`) & NFC (`U10`, `U11`, `U12`, `U25`, `M1`):**
  - `U10`: **Bosch `BMI270`** (`C2836813`, `23,205` stock, `2.5 × 3.0 × 0.80 mm`, `I2C0` `0x68`, `INT1 -> GPIO13` WoM, natively supported by `muse-gadget-sdk` `espressif/bmi270_sensor`).
  - **`U25` + `U12` + `M1` (Disjoint-channel isolation for `0x5A` `CST9220` vs `DRV2605L`):** Both `TP1` (`CST9220`) and `U12` (`DRV2605LDGST` `C425927`) use fixed 7-bit address **`0x5A`**. Because **`U25` (`TCA9548APWR`, `C130026`, `14,124` stock, `I2C0` `0x70`, rear-mounted)** is a bidirectional pass-FET bus switch (not an address translator), `U12` sits on **Channel 0 (`SD0/SC0`, `0x01`)** and `TP1` sits on **Channel 1 (`SD1/SC1`, `0x02`)** (both channels disabled at POR, each downstream channel pulled up with `4.7 kΩ` to `VCC3V3`). Firmware activates only one channel at a time under the shared `I2C0` bus mutex (`s_i2c0.lock`), preventing simultaneous `0x5A` ACK collision with zero extra ESP32-S3 GPIOs. `U12` drives `M1` (`VC1027`, `Ø 10.0 × 2.7 mm` ERM in PCB cutout).
  - `U11`: **`ST25DV04KC-JF6L3`** (`C5267457`, `3,641` stock, `WLCSP-10 1.5 × 1.6 × 0.55 mm`, `I2C0` `0x53/0x57`) + `~20 × 32 mm` rear perimeter coil over the Bottom-Left `BT1` zone backed by a `0.15 mm` MnZn ferrite absorber sheet (`>= 15 mm` clear of `ANT1`).
- **Edge Switches (`SW1–SW4`, rear-mounted at perimeter edges):** `K2-1107ST-A4DW-06` (`C118141`) for `TALK` (`GPIO1`), `SNAP` (`GPIO2`), `POWER` (`GPIO3` strapping PU), and `SW3` `K3-1311S-F1` (`C2911497`, `1.40 mm` H) 3-pos privacy slider (`LOCK` / `LIVE` -> `Q1` gate / `MIC-OFF`).

---

## 6. Power Tree & Sleep Current Budget (`~420–450 mAh` cell)

- `U5` **`BQ24074RGTR`** (`C54313`, `6,353` stock, `3×3×0.9 mm`, `500 mA` charge, `CHG# -> U15 P0.3`).
- `U6` **`MAX17048G+T10`** (`C2682616`, `48,904` stock, `2×2×0.8 mm`, `I2C0` `0x36`).
- `U7` **`TPS63020DSJR`** (`C15483`, `10,598` stock, `3×4×1.00 mm`) + **`L1` `YSMC0320H-1R5MB`** (`C41405950`, `5,440` stock, `1.5 µH`, `5.8 A Irms / 6.5 A Isat`, `19 mΩ`, `3.0 × 3.0 × 2.00 mm` rear-mounted) -> `3.3 V` always-on buck-boost (`25 µA` PSM `Iq`).
- `U8` **`TPS63020DSJR`** (`C15483`) + **`L2` `YSMC0320H-1R5MB`** (`C41405950`) -> dedicated **`3.8 V` modem buck-boost (`EN = U15 P0.4 MODEM_EN`, `0.1 µA` sleep)** -> `U13` **`TPS22965DSGR`** (`C122837`, `4 A` / `6 A` peak load switch, `VBIAS=+3V3`, `CT=1 nF`) -> **`CBULK` (`5 × TAJB107K006RNJ`, `C16133`, `500 µF` total, `2.1 mm` tall)** -> `U3` `VBAT` (handles `EG800Q-NA` `~2.0 A` TX bursts cleanly).
- **Deep sleep (`Pocket LOCK` / cellular off):** `U7` (`27.8 µA`) + `U6` (`3 µA`) + `U10` (`3.5 µA` `BMI270` low-power accel) + `U15` (`2 µA`) + `U25` (`2 µA` `TCA9548APWR`) + `U1` (`15 µA`) + `U5` (`6.5 µA`) + `FP1` (`<= 5 µA` gated/standby) + shutdown rails (`U8` `0.1`, `U9` `0.6`, `U13`/`U18`/`U24` `< 0.3`, `U17`/`U23` `0.5`) = **`~66 µA`** (`~265 days` theoretical shelf on `420 mAh`; `~2–4 mA` LTE Cat-1 bis eDRX/PSM standby away from Wi-Fi).

---

## 7. Conflict-Free `ESP32-S3-PICO-1-N8R8` GPIO & `U15` Expander Map

### 7.1 Native GPIOs (`33` usable: `GPIO0–21` + `GPIO38–48`; `GPIO33–37` & `SPICS1` reserved for Octal PSRAM)

| GPIO | Net | Peripheral | Dir | Wake / Strapping Note |
|---|---|---|---|---|
| `GPIO0` | `BOOT_PAD` | Recovery pad | In | Strapping (`Boot`): internal PU = `1` |
| `GPIO1` | `SW1_TALK_N` | `SW1` TALK | In | **RTC wake**, `10 kΩ` PU |
| `GPIO2` | `SW2_SNAP_N` | `SW2` SNAP | In | **RTC wake**, `10 kΩ` PU |
| `GPIO3` | `SW4_PWR_N` | `SW4` POWER | In | **RTC wake**, `10 kΩ` PU (JTAG strap = `1`) |
| `GPIO4` | `OLED_D0` | `DISP1` QSPI SIO0 (`SPI2`) | I/O | `SPI2_HOST` |
| `GPIO5` | `OLED_D1` | `DISP1` QSPI SIO1 (`SPI2`) | I/O | `SPI2_HOST` |
| `GPIO6` | `OLED_D2` | `DISP1` QSPI SIO2 (`SPI2`) | I/O | `SPI2_HOST` |
| `GPIO7` | `OLED_D3` | `DISP1` QSPI SIO3 (`SPI2`) | I/O | `SPI2_HOST` |
| `GPIO8` | `OLED_CS_N` | `DISP1` QSPI CS (`SPI2`) | Out | `10 kΩ` PU |
| `GPIO9` | `OLED_SCLK` | `DISP1` QSPI CLK (`SPI2`) | Out | `SPI2_HOST` |
| `GPIO10` | `CAM_CS_N` | `U16` `HX6538-A` CS (`SPI3`) | Out | `10 kΩ` PU |
| `GPIO11` | `EXP_INT_N` | `U15` `PCA9535AHF` `INT#` | In | **RTC wake**, `10 kΩ` PU |
| `GPIO12` | `FP_CS_N` | `J7` `FP1` SPI CS (`SPI3`) | Out | `10 kΩ` PU *(or `UART2 TX` w/ `R502-A` alt)* |
| `GPIO13` | `IMU_INT1` | `U10` `BMI270` `INT1` | In | **RTC wake** (WoM) |
| `GPIO14` | `I2C_SCL` | Shared `I2C0` (`400 kHz`) | Out | `4.7 kΩ` PU (`U6 0x36`, `U10 0x68`, `U11 0x53/57`, `U15 0x20`, `U25 0x70` -> `Ch0 U12 0x5A`, `Ch1 TP1 0x5A` w/ `4.7 kΩ` PU/ch) |
| `GPIO15` | `I2C_SDA` | Shared `I2C0` (`400 kHz`) | I/O | `4.7 kΩ` PU |
| `GPIO16` | `MODEM_TX` | `UART1` TX -> `U17` -> `U3` | Out | `3.3 V` side |
| `GPIO17` | `MODEM_RX` | `UART1` RX <- `U17` <- `U3` | In | `3.3 V` side |
| `GPIO18` | `MODEM_RTS` | `UART1` RTS -> `U17` -> `U3` | Out | HW flow control |
| `GPIO19` | `USB_D_N` | `J1` USB-C `D-` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO20` | `USB_D_P` | `J1` USB-C `D+` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO21` | `EMMC_CLK` | `U_EMMC` 1-bit `SDMMC` CLK | Out | `40 MHz` (`5 MB/s`) |
| `GPIO38` | `EMMC_CMD` | `U_EMMC` 1-bit `SDMMC` CMD | I/O | `10 kΩ` PU |
| `GPIO39` | `EMMC_D0` | `U_EMMC` 1-bit `SDMMC` D0 | I/O | `10 kΩ` PU |
| `GPIO40` | `I2S_BCLK` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO41` | `I2S_WS` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO42` | `I2S_DIN` | `I2S0` <- `MK1` (`ICS-43434`) | In | `10 kΩ` PD |
| `GPIO43` | `I2S_DOUT` | `I2S0` -> `U9` (`MAX98357A`) | Out | Reclaimed `U0TXD` (USB-JTAG console used) |
| `GPIO44` | `SPI3_MOSI` | Shared `SPI3` (`U16` + `FP1`) | Out | Reclaimed `U0RXD` *(or `UART2 RX` w/ `R502-A` alt)* |
| `GPIO45` | `MODEM_CTS` | `UART1` CTS <- `U17` <- `U3` | In | Strapping (`VDD_SPI`): `10 kΩ` PD (`TXU0204` drives clean `3.3 V`) |
| `GPIO46` | `MODEM_PWRKEY_CTL` | `Q3` -> `U3 PWRKEY` | Out | Strapping (`Boot`): `100 kΩ` PD |
| `GPIO47` | `SPI3_MISO` | Shared `SPI3` (`U16` + `FP1`) | In | `10 kΩ` PU |
| `GPIO48` | `SPI3_SCLK` | Shared `SPI3` (`U16` + `FP1`) | Out | Shared `SPI3_HOST` |

### 7.2 `U15` (`PCA9535AHF,128`, I2C `0x20`) 16-bit Expander Map

| Pin | Net | Dir | Function | Safe Sleep State |
|---|---|---|---|---|
| `P0.0` | `LCD_RST_N` | Out | `DISP1` `CO5300` `RESET#` | `0` when `U24` off |
| `P0.1` | `TP_RST_N` | Out | `TP1` `CST9220` `RESET#` | `0` when `U24` off |
| `P0.2` | `CAM_PWR_EN` | Out | `U18`/`U20`/`U21` camera rails | `0` (`100 kΩ` PD) |
| `P0.3` | `CHG_STAT_N` | In | `U5` (`BQ24074`) `CHG#` | `100 kΩ` PU |
| `P0.4` | `MODEM_EN` | Out | `U8` (`TPS63020`) `EN` + `U13` `ON` | `0` (`100 kΩ` PD) |
| `P0.5` | `DISP_PWR_EN` | Out | `U24` (`TPS22916`) `DISP1` `3.3 V` gate | `0` (`100 kΩ` PD -> `<0.5 µA`) |
| `P0.6` | `MODEM_RST_CTL` | Out | `Q4` -> `U3 RESET_N` | `0` (`100 kΩ` PD) |
| `P0.7` | `FP_PWR_EN` | Out | `Q5`/`Q6` -> `J7` `FP1` `VCC` | `0` (`100 kΩ` PD) |
| `P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` PD) |
| `P1.1` | `FP_IRQ_N` | In | `J7` `FP1` finger detect / IRQ | `100 kΩ` PU -> `EXP_INT_N` |
| `P1.2` | `CAM_SYNC` | In | `U16` `HX6538-A` `GPIO_INT` | Input |
| `P1.3` | `TP_INT_N` | In | `TP1` `CST9220` `INT#` | `100 kΩ` PU -> `EXP_INT_N` |
| `P1.4` | `SW3_LOCK_N` | In | `SW3` pos 1 (`LOCK`) | `100 kΩ` PU |
| `P1.5` | `SW3_MICOFF_N` | In | `SW3` pos 3 (`MIC-OFF`) | `100 kΩ` PU |
| `P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U23`) | `EXP_INT_N` on eDRX wake |
| `P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U23`) | Dedicated boot/ready indicator |
