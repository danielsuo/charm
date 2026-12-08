# Charm Option B Tier 3 — Square OLED + Cat-1 bis (`board-spec-v6-square.md`)

_Parallel architectural specification (`v20 / Option 2D Rev A Baseline`, Dec 7, 2026) implementing `@dsuo`'s **Option B Tier 3** direction with **100% instant-ship LCSC/JLCPCB sourcing** (zero Global Sourcing waits, zero WLCSP BGAs): compact `2.16"` square QSPI AMOLED, `ESP32-S3FN8` (`C2913196`) + `APS6404L-3SQR-ZR` `8 MB` Quad PSRAM (`C3040877`), `OV2640` 24-pin `0.5 mm` DVP camera (`J6` `FPC-05F-24PH15`, `C2856821`, eliminating `HX6538-A`), second `PCA9535AHF,128` (`U26 @ 0x21`, `C2669654`), single-antenna LTE Cat-1 bis (`EG800Q-NA`) + `ZIISOR TX4G-FPC-4015` (`C454896`) into `J3` `U.FL`, top-edge fingerprint strip (`FP1`), bottom mid-mount USB-C (`J1`), coplanar `[LiPo || PCB]` layout, and soldered `32 GB` eMMC (`U_EMMC`). Option A (`docs/board-spec.md` v5 + `hardware/bom.csv`) remains untouched until `@dsuo` decides between Option A and Option B; the Global-Sourcing `U16 HX6538-A + Ignion NN03-310` path is preserved in `docs/quotes-v6.md` (`Opt 1A/2A`)._

---

## 0. Executive Summary & Honest Envelope Delta

| Parameter | Option B Target | Verified Option B (`v6 / Opt 2D`) Result | Root Physical Driver |
|---|---|---|---|
| **Outer Envelope** | `~48–50 × 48–50 × ~5.2–5.8 mm` | **`54.0 × 54.0 × 6.30 mm` (`0.80 mm` JLCPCB Proto Special, best value)** *(or **`6.10 mm`** w/ `0.60 mm` PCB; `5.80 mm` w/ stepped `0.30 mm` rear pocket + `1.25 mm` glass)* | `2.16"` `480×480` OLED glass OD is `43.30 × 43.30 mm`; adding a `6.70 mm` (`>= 5.0 mm` target) L-antenna RF keepout along Top + Right edges sets `50.0 × 50.0 mm` inner cavity (`54.0 mm` outer w/ `2.0 mm` wall). Z-floor is `1.40` (OLED) + `0.15` (shield) + `1.00` (front thin ICs, max `TPS63020DSJR`) + `0.80` (6L Proto Special PCB, `-$37.20 @ Q5` vs `0.60 mm`) + `2.40` (`EG800Q-NA`) + `0.55` (rear wall) = **`6.30 mm`** (`6.10 mm` on `0.60 mm` 6L; `5.80 mm` in battery bay). |
| **Display** | `~1.8–2.1"` QSPI/SPI AMOLED + on-cell touch | **`2.16"` `480 × 480` Square QSPI AMOLED** (`CO5300` + `CST9220` touch, `43.30 × 43.30 mm` OD, `38.99 × 38.99 mm` VA) | True 1:1 square active area; standard `24-pin 0.5 mm` ZIF FPC (`J4`, `C2797213` `1,570` stock). Verified on Waveshare `ESP32-S3-Touch-AMOLED-2.16-Schematic.pdf`: `J4` runs from **`VCC3V3` only** (Pins 11 & 15), removing external `ELVDD`/`ELVSS` PMIC, `UC8253`, and `U14` frontlight. **Sourcing flag:** bare panel is not a stocked LCSC SKU (vendor/harvest sourced). |
| **Compute** | `ESP32-S3-PICO-1-N8R8` (`7×7 mm`) | **`ESP32-S3FN8`** (`C2913196`, `2,147` stock, `QFN-56 7.0 × 7.0 × 0.85 mm`, `8 MB` Quad Flash) + **`APS6404L-3SQR-ZR`** (`C3040877`, `816` stock, `USON-8 2.0 × 3.0 × 0.55 mm`, **`8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM**) + **`T201640MFBDE2X`** (`C20885029`, `40 MHz ±10 ppm`) | Preserves **`8 MB` Flash (`partitions_muse_8mb.csv`) + `8 MB` PSRAM** (`N8R8` parity via Quad SPI PSRAM on `SPICS1` / `GPIO27..32`), **freeing `GPIO33–GPIO37` at `3.3 V`** (`38` usable GPIOs total!) to drive native `OV2640` 8-bit DVP directly without `HX6538-A`. *(Global-Sourcing `U16` alternative `ESP32-S3-PICO-1-N8R8` `C7545129` remains documented in `Opt 1A/2A`.)* |
| **Camera (`CAM1`)** | Compact rear fixed-focus camera | **`OV2640` 2 MP 24-pin `0.5 mm` DVP flex module** (`8.5 × 8.5 × 4.0 mm`) in rear **`J6` (`FPC-05F-24PH15`, `C2856821`, `844` stock, `1.50 mm` H)** | **Eliminates `U16` (`HX6538-A` WLCSP65 `0.4 mm` BGA, `0` stock), `U19` (`W25Q16`), `Y2` (`24 MHz`), and `U20` (`1.8 V` LDO)** — zero `0.4 mm` WLCSP assembly risk and zero Global Sourcing wait. `SCCB` (`0x30`) sits behind `U25` `Ch1` (`4.7 kΩ` PU to switched `+3V3_CAM`) so unpowered `OV2640` never clamps `I2C0`. `U21` (`2.8 V` `AVDD`) + `U27` (`XC6206P122MR` `C2827649` `1.2 V` `DVDD`). |
| **Cellular & RF** | LTE Cat-1 bis (`10/5 Mbps`, 1 antenna) | **Quectel `EG800Q-NA`** (`EG800QNALC-N03-SNNSA`, `C20068931`, `181` stock, `17.7 × 15.8 × 2.40 mm`) + **`B2` `ZIISOR TX4G-FPC-4015`** (`C454896`, `517` stock) into **`J3` (`U.FL`, `C88373`)** | North America `LTE-FDD B2/B4/B5/B12/B13/B66`, `10 Mbps DL / 5 Mbps UL`, single antenna, `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep / `4.5 mA` idle, up to **`~2.0 A` peak TX burst**. `TX4G-FPC-4015` (`40×15 mm` peel-and-stick FPC + IPEX coax) snaps into `J3` inside the shell's L-RF pocket for **100% in-stock LCSC sourcing** (`0` Global Sourcing wait). *(`Ignion NN03-310` `C5182408` SMD pad remains on-board as `DNP` for `Opt 1A/2A`.)* |
| **Storage** | Soldered `eMMC` (`<= 1.0 mm`) preferred over `SD-NAND` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** (`C2803245`, `596` stock, `FBGA-153 11.5 × 13.0 × 0.80 mm`) | **Verified XY + Z + routing fit:** `149.5 mm²` at `0.80 mm` height fits cleanly on the front face of the `1,268.7 mm²` 6-layer PCB (`1-bit` SDMMC `CLK/CMD/D0`; outer-2-row BGA fanout without blind/buried vias). Fallback: `MKDV4GCL-ABB` (`4 Gbit / 512 MB` `LGA-8 6×8×0.8 mm`, `C7500178`, `3,556` stock). |
| **Top-Edge `FP1`** | Smallest capacitive `FP1` on **TOP edge** (`<= 6.8 mm` / `7.4 × 15.0 mm` budget) | **Flagged Delta + Bare-Strip Design:** `FPC1540`/`GF3208`-class SPI edge strip (`~3.8 × 13.0 × 1.1 mm`) via rear `J7` (`C2856815`) | Dedicated **`SPI3_HOST`** (`GPIO2` `MOSI`, `GPIO18` `MISO`, `GPIO45` `SCLK` `10 kΩ` PD, `FP_CS_N` on `U26 P0.3`) freed by dropping `UART1 RTS/CTS`. Every stocked off-the-shelf UART module (`R502-A` `Ø 22 mm`, `R558-S` `Ø 21 mm`) overflows a `<= 6.8 mm` edge (`+13.2..+15.2 mm`); bare SPI strip fits `6.1–6.3 mm` top edge (or rear `J7_ALT` `R502-A` fallback). |
| **Bottom Edge** | Mid-mount USB-C `J1` | **Hanbo `MC-109-C16-EP16`** (`C22374573`, `3,833` stock, `3.16 mm` body) | Sunk into a stepped bottom PCB notch (`1.40 + 0.15 + 3.16 + 0.55 = 5.26 mm <= 6.30 mm`). |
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
| **5. Main PCB (`0.80 mm` / `0.60 mm` 6L FR4)** | Remaining inverted-L / notched cavity (`1,268.7 mm²`) | **`1,268.7 mm²`** | Double-sided assembly with **strict height segregation**: **Front <= `1.00 mm` ICs only**; **Rear tall parts (`1.10–2.40 mm`) + cutouts**. |
| **Total Inner Cavity** | `50.0 × 50.0 mm` | **`2,500.0 mm²`** | **`100.0%` accounted (`357.1 + 93.8 + 80.4 + 700.0 + 1,268.7 = 2,500.0 mm²`)**. |

### 1.3 Double-Sided PCB Occupancy Proof (`1,268.7 mm²` PCB)
- **Front (display-facing) surface (`<= 1.00 mm` max JEDEC height = `317.9 mm² / 1,268.7 mm²` = `25.1%`, leaving `74.9%` for 0402 passives, 6-layer BGA fanout, and RF trace routing):**
  - `U_EMMC` (`KLMBG2JETD-B041`, `11.5 × 13.0 × 0.80 mm`): `149.5 mm²`
  - `U1` (`ESP32-S3FN8` `QFN-56`, `7.0 × 7.0 × 0.85 mm`): `49.0 mm²`
  - `U_PSRAM` (`APS6404L-3SQR-ZR` `USON-8`, `2.0 × 3.0 × 0.55 mm`) + `Y1` (`T201640MFBDE2X`, `2.0 × 1.6 × 0.50 mm`): `9.2 mm²`
  - `U15` + `U26` (`2 × PCA9535AHF,128` `HWQFN-24`, `2 × 4.0 × 4.0 × 0.75 mm`): `32.0 mm²`
  - `U7` + `U8` (`2 × TPS63020DSJR`, `3.0 × 4.0 × 1.00 mm`): `24.0 mm²`
  - `MK1` (`ICS-43434`, `3.5 × 2.65 × 0.98 mm`): `9.3 mm²`
  - `U5` (`BQ24074RGTR`, `3.0 × 3.0 × 0.90 mm`) + `U9` (`MAX98357AETE+T`, `3.0 × 3.0 × 0.80 mm`): `18.0 mm²`
  - `U10` (`BMI270`, `2.5 × 3.0 × 0.80 mm`) + `U23` (`TXU0102DCUR`, `2.0 × 3.1 × 0.90 mm`): `13.7 mm²`
  - `U6` (`MAX17048G+T10`, `2.0 × 2.0 × 0.80 mm`) + `U13` (`TPS22965DSGR`, `2.0 × 2.0 × 0.55 mm`): `8.0 mm²`
  - `U11` (`ST25DV04KC-JF6L3` `WLCSP-10`, `1.5 × 1.6 × 0.55 mm`): `2.4 mm²`
  - `U18` + `U24` (`2 × TPS22916BYFPR` `DSBGA-4`, `0.7 × 0.7 × 0.50 mm`): `1.0 mm²`
  - `Q3`, `Q4`, `Q6` (`3 × 2N7002KN` `DFN1006-3L`, `1.0 × 0.6 × 0.50 mm`): `1.8 mm²`
- **Rear-facing surface & cutouts (`<= 2.40 mm` SMT max = `1,193.2 mm² / 1,268.7 mm²` = `94.0%`, leaving `75.5 mm²` rear margin + `950.8 mm²` front passive/routing margin):**
  - `U3` (`EG800Q-NA`, `17.7 × 15.8 × 2.40 mm`): `280.0 mm²`
  - `J8` (`NANO SIM 7P H1.37`, `13.0 × 13.0 × 1.37 mm`): `169.0 mm²`
  - `SPK1` cutout (`15.0 × 8.0 mm` `HDK-150806ZA-1P`, `2.90 mm`): `120.0 mm²`
  - `M1` cutout (`Ø 10.0 mm` `VC1027`, `2.70 mm`): `79.0 mm²`
  - `CAM1` cutout (`8.5 × 8.5 mm` `OV2640` lens block, `4.00 mm`): `72.0 mm²`
  - `J1` bottom-center USB-C cutout (`9.0 × 7.0 mm` `MC-109-C16-EP16`, `3.16 mm`): `63.0 mm²`
  - `J4` OLED FPC (`24P 0.5 mm`, `15.0 × 4.0 × 2.00 mm`): `60.0 mm²`
  - `J6` CAM FPC (`24P 0.5 mm` `FPC-05F-24PH15`, `15.0 × 4.0 × 1.50 mm`): `60.0 mm²`
  - `U25` (`TCA9548APWR` `TSSOP-24`, `7.8 × 6.4 × 1.20 mm` — isolates `U12` `0x5A` on Ch0 & `OV2640` `0x30` on Ch1): `49.9 mm²`
  - `CBULK` (`5 × TAJB107K006RNJ`, `3.5 × 2.8 × 2.10 mm`): `49.0 mm²`
  - `SW1`, `SW2`, `SW4` (`3 × K2-1107ST-A4DW-06` PCB pad `4.0 × 3.0 mm` each, `1.40 mm` H): `36.0 mm²`
  - `SW3` (`K3-1311S-F1`, `9.7 × 2.7 × 1.40 mm`): `26.2 mm²`
  - `U17` (`TXU0204PWR` `TSSOP-14`, `4.4 × 5.0 × 1.20 mm`): `22.0 mm²`
  - `J7` (`FPC-05F-8PH15`, `6.0 × 3.0 × 1.50 mm`): `18.0 mm²`
  - `L1`, `L2` (`2 × YSMC0320H-1R5MB`, `3.0 × 3.0 × 2.00 mm`, `6.5 A Isat`): `18.0 mm²`
  - `U21`, `U27` (`RT9013-28GB`, `XC6206P122MR`, `2 × 3.0 × 2.9 × 1.45/1.25 mm`): `17.4 mm²`
  - `Q1`, `Q5` (`2 × AO3401A`, `2 × 3.0 × 2.9 × 1.12 mm`): `17.4 mm²`
  - `U12` (`DRV2605LDGST` `VSSOP-10`, `3.0 × 4.9 × 1.10 mm`): `14.7 mm²`
  - `ESD_USB` (`USBLC6-2SC6`, `3.0 × 2.8 × 1.45 mm`) + `ESD_SIM` (`ESDA6V1W5`, `2.1 × 2.0 × 1.10 mm`): `12.6 mm²`
  - `J3` (`U.FL-R-SMT-1(10)`, `3.0 × 3.0 × 1.25 mm`, populated for `B2` `TX4G-FPC-4015`): `9.0 mm²`

### 1.4 Honest Zone-by-Zone Z-Stack Budget (`6.30 mm` Proto Special / `6.10 mm` `0.60 mm` Spec)

| Stack Layer | Battery Zone (`BT1`) | Double-Sided PCB + `EG800Q-NA` Zone | Cutout Zones (`SPK1` / `M1` / `CAM1` / `J1`) |
|---|---|---|---|
| **Front Display (`DISP1`)** | `1.40 mm` | `1.40 mm` | `1.40 mm` |
| **Kapton / EMI Barrier** | `0.15 mm` | `0.15 mm` | `0.15 mm` |
| **Front-Side SMT / Cutout** | — | **`1.00 mm`** max (`TPS63020DSJR`; all `>1.0 mm` parts on rear or `<= 0.85 mm` front) | *Cutout (`0 mm` PCB)* |
| **6-Layer FR4 Core** | — | **`0.80 mm`** *(JLCPCB Proto Special)* / `0.60 mm` | *Cutout (`0 mm` PCB)* |
| **Rear-Side Component / Cell** | `3.20 mm` (`BT1`) + `0.40 mm` (swell) | `2.40 mm` (`EG800Q-NA`) | `2.90 mm` (`SPK1`) / `2.70 mm` (`M1`) / `4.00 mm` (`CAM1`) / `3.16 mm` (`J1`) |
| **Rear Wall / Bezel** | `0.65 mm` (+`0.15 mm` ferrite where NFC coil sits) | `0.55 mm` | `0.65 mm` (`SPK1`/`M1`) / `0.55 mm` (`CAM1` flush ring) |
| **Zone Total** | **`5.80 mm`** (`5.95 mm` at NFC coil) | **`6.30 mm`** (`0.80 mm` Proto Special) / **`6.10 mm`** (`0.60 mm`) *(or `5.80 mm` w/ stepped `0.30–0.50 mm` rear pocket + `1.25 mm` glass)* | **`5.10 mm`** (`SPK1`), **`4.90 mm`** (`M1`), **`6.10 mm`** (`CAM1`), **`5.26 mm`** (`J1`) |

> **Honest engineering verdict on `<= 5.8 mm` vs Prototype Special:** Selecting JLCPCB's **`0.80 mm` 6L Prototype Special** (`-$37.20` at Q5, `-$25.40` at Q10, and stiffer against thin-board two-side reflow warpage) puts the modem zone at **`6.30 mm`** (`6.10 mm` with `0.60 mm` PCB). Reaching `5.80 mm` requires a stepped rear enclosure pocket over `EG800Q-NA` and `<= 1.25 mm` front panel glass.

---

## 2. Core Compute, Memory & Soldered eMMC (`U1`, `U_PSRAM`, `Y1`, `U_EMMC`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U1` | **`ESP32-S3FN8`** | `C2913196` (`2,147` stock, `$3.27`) | `QFN-56 7.0 × 7.0 × 0.85 mm` SoC integrating **`8 MB` internal Quad SPI Flash** (`SPICS0`, `SPIHD/WP/CLK/Q/D` = `GPIO27..32`). Because `ESP32-S3FN8` has no internal Octal PSRAM, **`GPIO33–GPIO37` remain completely free `3.3 V` GPIOs**, yielding **`38` usable GPIOs** (`GPIO0–21`, `GPIO33–48`). Native `GPIO19/20` USB-Serial/JTAG handles console + flashing (reclaiming `GPIO43/44`). `LNA_IN` feeds `ANT2` via a `50 Ω` `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). *(Global-Sourcing `U16` alternative: `ESP32-S3-PICO-1-N8R8` `C7545129` `754` stock.)* |
| `U_PSRAM` | **`APS6404L-3SQR-ZR`** | `C3040877` (`816` stock, `$4.87`) | `USON-8L 2.0 × 3.0 × 0.55 mm` **`8 MB` (`64 Mbit`) `3.3 V` Quad SPI PSRAM** (`133 MHz` max, `80 MHz` ESP-IDF `CONFIG_SPIRAM_MODE_QUAD=y`). Wired to `U1` SPI1 (`SPICS1` `GPIO26` + `10 kΩ` PU to `VDD_SPI`, `CLK -> SPICLK/GPIO30`, `SI/SIO0 -> SPID/GPIO32`, `SO/SIO1 -> SPIQ/GPIO31`, `SIO2 -> SPIWP/GPIO28`, `SIO3 -> SPIHD/GPIO27`, `VDD -> VDD_SPI 3.3 V` with `GPIO45` strapped `LOW` via `10 kΩ` PD). Preserves full `8 MB` Flash + `8 MB` PSRAM parity! |
| `Y1` | **`T201640MFBDE2X`** | `C20885029` (`45,554` stock, `$0.08`) | `SMD2016-4P` (`2.0 × 1.6 × 0.50 mm`), `40 MHz`, `12 pF` load, `±10 ppm` (meets Espressif ESP32-S3 spec). Uses `2 × 20 pF` (`C1554`, `Basic`, `C_L ≈ 20/2 + 2 = 12 pF`) + `24 nH` series harmonic filter (`C74301` `SDCL1005C24NJTDF`, `140,893` stock) on `XTAL_P`. |
| `U_EMMC` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** | `C2803245` (`596` stock, `$30.41`) | `FBGA-153 11.5 × 13.0 × 0.80 mm` (`<= 1.0 mm`!). Configured for `3.3 V VCC` & `3.3 V VCCQ` (zero level shifter) in **1-bit SDMMC** mode (`EMMC_CLK` `GPIO21`, `EMMC_CMD` `GPIO38`, `EMMC_D0` `GPIO39` -> `5 MB/s` @ `40 MHz`), using only outer-2-row BGA balls for clean 6-layer `0.10/0.10 mm` fanout. *(16 GB alt: `KLMAG1JETD-B041` `C499919`, `734` stock; ultra-compact fallback: `MKDV4GCL-ABB` `C7500178` `4 Gbit / 512 MB` `LGA-8 6×8×0.80 mm`, `3,556` stock.)* |
| `J1` | **Hanbo `MC-109-C16-EP16`** | `C22374573` (`3,833` stock) | Bottom-edge mid-mount 16-pin USB-C (`3.16 mm` height) in a stepped bottom PCB notch (`CC1/CC2` `5.1 kΩ` PD, `VBUS` -> `U5`, `D+/D-` -> `GPIO19/20`). |
| `ESD_USB` | **`USBLC6-2SC6`** | `C7519` (`16,556` stock) | USB `D+/D-` & `VBUS` ESD (`SOT-23-6L`). |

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
| `U17` | **`TXU0204PWR`** | `C4363888` (`1,182` stock) | `4-bit` fixed-direction push-pull `1.8 V <-> 3.3 V` translator (`TSSOP-14`, `1.20 mm` max -> rear-mounted) for **2-wire `UART1` (`TX/RX`; `RTS/CTS` dropped in Opt 2D)** — unused translator inputs tied to `GND`. `OE` tied to `U3 VDD_EXT` w/ `10 kΩ` PD. |
| `U23` | **`TXU0102DCUR`** | `C5217871` (`1,413` stock) | `2-bit` push-pull `1.8 V -> 3.3 V` translator (`VSSOP-8`, `0.90 mm` -> front-mounted) for `MODEM_RI_N` & `MODEM_STATUS` (`OE` -> `U3 VDD_EXT` w/ `10 kΩ` PD). |
| `Q3`, `Q4` | **`2N7002KN`** | `C49009905` (`14,547` stock) | `DFN1006-3L` (`1.0 × 0.6 × 0.50 mm`) low-side drivers for `U3 PWRKEY` (`U26 P0.2`, `100 kΩ` PD) & `U3 RESET_N` (`U15 P0.6`). |
| `J8`, `ESD_SIM` | **`NANO SIM 7P H1.37`** (`C7529384`) + **`ESDA6V1W5`** (`C48677`) | `68,360` / `14,065` stock | Ultra-thin `1.37 mm` push-push nano-SIM socket (`13×13 mm`). `U4` (`MFF2` `DFN-8 5×6 mm`, DNP) remains reserved in parallel via `0 Ω` DNI straps. |
| `J3`, `B2` | **Hirose `U.FL-R-SMT-1(10)`** (`C88373`) + **`ZIISOR TX4G-FPC-4015`** (`C454896`) | `48,001` / `517` stock (`$0.21` / `$0.385`) | **Rev A Instant-Ship Cellular Antenna Path:** `J3` is SMT-populated on the rear PCB; `B2` (`40 × 15 mm` flexible PCB sticker antenna + IPEX-1 coax, `698–2700 MHz`) snaps into `J3` at bench assembly and adheres along the **`6.70 mm` L-shaped metal-free shell pocket (`357.1 mm²`)** strictly clear of `DISP1` shield (`0.0 mm` overlap). *(`ANT1` `Ignion NN03-310` `C5182408` SMD pad + `π`-match stay on PCB as `DNP` via `0 Ω` selector for Global Sourcing `Opt 1A/2A`.)* |
| `ANT2` | **Johanson `2450AT42A100E`** | `C2917719` (`1,401` stock) | `5.0 × 2.0 × 1.1 mm` `2.4 GHz` Wi-Fi/BLE ceramic antenna in the **Bottom-Right keepout (`X = 45.3..52.0, Y = 2.0..14.0`, `80.4 mm²`)** (`0.0 mm` overlap with `DISP1` shield, `>= 34 mm` from `ANT1`/`B2` Top-Right feed, `>= 13.8 mm` from `J1`), fed from `U1 LNA_IN` via `~6 mm` `50 Ω` CPWG + `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). |

---

## 5. Top-Edge Fingerprint (`FP1`), Direct `OV2640` Camera (`CAM1`), Audio, Sensors & NFC

- **Top-Edge `FP1` (`J7`):**
  - **Primary Option B Design (fits `<= 6.3 mm` top edge within `7.4 × 15.0 mm` max budget):** **`FPC1540` / `Goodix GF3208`-class bare SPI side-button capacitive strip (`~3.8 × 13.0 × 1.1 mm`)** mounted on a custom flex tail into rear-mounted **`J7` (`8-pin 0.5 mm FPC`, `FPC-05F-8PH15`, `C2856815`, `20,739` stock, `1.50 mm` H)**. Runs on its own **dedicated `SPI3_HOST`** (`GPIO2` `MOSI`, `GPIO18` `MISO`, `GPIO45` `SCLK` `10 kΩ` PD Mode 0 idle-LOW) freed by dropping `UART1 RTS/CTS`, with **`FP_CS_N` on `U26 P0.3`** (`10 kΩ` PU), `FP_IRQ_N` -> `U15 P1.1`, and `FP_PWR_EN` -> `U15 P0.7` / `Q5` `AO3401A` — zero `SPI2` sharing with `CO5300`. **Flagged sourcing/firmware delta:** bare side-key strips are not stocked as turnkey UART modules on LCSC/DigiKey (sourced via distributor/mobile flex assembly) and output raw 8-bit grayscale frames (requiring host template matching or a tiny companion MCU).
  - **Off-the-shelf UART fallback (`J7_ALT` `SH1.0-6P` `C7430448`, `28,570` stock):** `Grow R502-A` (`Ø 22.0 × 4.2 mm`) or `R558-S` (`Ø 21.0 × 6.2 mm`) — **cannot mount on a `6.1–6.3 mm` top edge (`+15.0 mm` width overflow)** and must mount on the upper rear face (`+0.3 mm` local pocket) if turnkey match-on-module is chosen over edge placement.
- **Direct 8-Bit DVP Camera (`CAM1`, `J6`, `U18`, `U21`, `U27` — Zero `HX6538-A` / Zero WLCSP):**
  - Replaces `U16` (`HX6538-A` WLCSP65 `0.4 mm` BGA, `0` LCSC stock), `U19` (`W25Q16`), `Y2` (`24 MHz`), and `U20` (`1.8 V` LDO) with a standard **`OV2640` 2 MP 24-pin `0.5 mm` DVP flex module (`8.5 × 8.5 × 4.0 mm`)** plugged into rear-mounted **`J6` (`FPC-05F-24PH15`, `C2856821`, `844` stock, `1.50 mm` H, bottom-contact)**.
  - **Exact 24-pin `J6` (`SCH_ESP32-S3-EYE-MB V2.2` `J4` compatible):** Pin 1 `NC`, 2 `GND`, 3 `SDA` (`U25 SD1`), 4 `AVDD` (`2.8 V` via `U21 RT9013-28GB`), 5 `SCL` (`U25 SC1`), 6 `RESET#` (`U26 P0.5` + `10 kΩ` PU to `+3V3_CAM`), 7 `VSYNC` (`GPIO37`), 8 `PWDN` (`U26 P0.4` + `10 kΩ` PD), 9 `HREF` (`GPIO44`), 10 `DVDD` (`1.2 V` via `U27 XC6206P122MR`, `C2827649`, `14,527` stock, fed from `+3V3_CAM`), 11 `DOVDD` (`+3V3_CAM` from `U18 TPS22916BYFPR`; `OV2640DS` Table 6 permits `1.71–3.3 V` for `3.3 V` native CMOS parity), 12 `Y9/D7` (`GPIO46` + `10 kΩ` PD), 13 `XCLK` (`GPIO48`), 14 `Y8/D6` (`GPIO36`), 15 `GND`, 16 `Y7/D5` (`GPIO35`), 17 `PCLK` (`GPIO47`), 18 `Y6/D4` (`GPIO34`), 19 `Y2/D0` (`GPIO3`), 20 `Y5/D3` (`GPIO33`), 21 `Y3/D1` (`GPIO10`), 22 `Y4/D2` (`GPIO12`), 23–24 `NC`.
  - **`I2C0` Back-Power Isolation:** `OV2640` `SCCB` (`0x30`) sits behind **`U25` `Ch1` (`SD1/SC1`)** with `4.7 kΩ` pull-ups to switched **`+3V3_CAM`** (never always-on `+3V3`). When `CAM_PWR_EN = 0`, `U25` `Ch1` is open and `+3V3_CAM = 0 V`, preventing unpowered `OV2640` ESD diodes from clamping `I2C0`!
- **Audio (`MK1`, `U9`, `SPK1`, `Q1`):** `ICS-43434` (`C5656610`, `5,173` stock, `3.5×2.65×0.98 mm` I2S mic) hardware-cut by rear `Q1` (`AO3401A`) via `SW3` `LIVE` pole; `MAX98357AETE+T` (`C910544`, `30,734` stock, `3×3×0.8 mm`) driving **`SPK1` `Dragonstate HDK-150806ZA-1P` (`C19725765`, `46` stock, `15.0 × 8.0 × 2.5/2.9 mm`, `6 Ω`, `0.7 W`, `IP67` spring-contact)** in its PCB cutout (`Same Sky CMS-150803-088S-X8` `C20181964` drop-in `8 Ω` alt).
- **Sensors, Haptics & Camera/Touch `I2C0` Isolation (`U10`, `U11`, `U12`, `U25`, `U26`, `M1`):**
  - `U10`: **Bosch `BMI270`** (`C2836813`, `24,134` stock, `2.5 × 3.0 × 0.80 mm`, `I2C0` `0x68`, `INT1 -> GPIO13` WoM, natively supported by `muse-gadget-sdk` `espressif/bmi270_sensor`).
  - **`U25` (`TCA9548APWR`, `0x70`) + `U12` + `M1`:** Both `TP1` (`CST9220`) and `U12` (`DRV2605LDGST` `C425927`) use fixed 7-bit address **`0x5A`**. Because **`U25` (`C130026`, `14,733` stock, rear-mounted)** is a passive pass-FET bus switch (all channels OFF at POR), it isolates all three switched devices onto disjoint downstream channels: **`U12` (`0x5A`) on `Ch0` (`SD0/SC0`)**, **`OV2640` `SCCB` (`0x30`) on `Ch1` (`SD1/SC1`, `4.7 kΩ` PU to `+3V3_CAM`)**, and **`TP1` (`0x5A`) on `Ch2` (`SD2/SC2`, `2 × 4.7 kΩ` `C25900` PU to `+3V3_DISP`)** — eliminating `0x5A` pass-FET ACK collisions and unpowered `OV2640` clamping with zero address conflicts across `U15 (0x20)`, `U26 (0x21)`, `U6 (0x36)`, `U11 (0x53/57)`, `U10 (0x68)`, and `U25 (0x70)`. `U12` drives `M1` (`VC1027`, `Ø 10.0 × 2.7 mm` ERM in PCB cutout).
  - `U11`: **`ST25DV04KC-JF6L3`** (`C5267457`, `3,641` stock, `WLCSP-10 1.5 × 1.6 × 0.55 mm`, `I2C0` `0x53/0x57`) + `~20 × 32 mm` rear perimeter coil over the Bottom-Left `BT1` zone backed by a `0.15 mm` MnZn ferrite absorber sheet (`>= 15 mm` clear of `B2`/`ANT1`).
- **Edge Switches (`SW1–SW4`, rear-mounted at perimeter edges):** `K2-1107ST-A4DW-06` (`C118141`) for `SW4 POWER` (**dedicated native RTC wake `GPIO1`**, `10 kΩ` PU), `SW1 TALK` (`U26 P0.0`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), `SW2 SNAP` (`U26 P0.1`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), and `SW3` `K3-1311S-F1` (`C2911497`, `1.40 mm` H) 3-pos privacy slider (`LOCK` -> `U15 P1.4` / `LIVE` -> `Q1` gate / `MIC-OFF` -> `U15 P1.5`).

---

## 6. Power Tree & Sleep Current Budget (`~420–450 mAh` cell)

- `U5` **`BQ24074RGTR`** (`C54313`, `6,586` stock, `3×3×0.9 mm`, `500 mA` charge, `CHG# -> U15 P0.3`).
- `U6` **`MAX17048G+T10`** (`C2682616`, `49,014` stock, `2×2×0.8 mm`, `I2C0` `0x36`).
- `U7` **`TPS63020DSJR`** (`C15483`, `9,571` stock, `3×4×1.00 mm`) + **`L1` `YSMC0320H-1R5MB`** (`C41405950`, `5,420` stock, `1.5 µH`, `5.8 A Irms / 6.5 A Isat`, `19 mΩ`, `3.0 × 3.0 × 2.00 mm` rear-mounted) -> `3.3 V` always-on buck-boost (`25 µA` PSM `Iq`).
- `U8` **`TPS63020DSJR`** (`C15483`) + **`L2` `YSMC0320H-1R5MB`** (`C41405950`) -> dedicated **`3.8 V` modem buck-boost (`EN = U15 P0.4 MODEM_EN`, `0.1 µA` sleep)** -> `U13` **`TPS22965DSGR`** (`C122837`, `4 A` / `6 A` peak load switch, `VBIAS=+3V3`, `CT=1 nF`) -> **`CBULK` (`5 × TAJB107K006RNJ`, `C16133`, `500 µF` total, `2.1 mm` tall)** -> `U3` `VBAT` (handles `EG800Q-NA` `~2.0 A` TX bursts cleanly).
- **Deep sleep (`Pocket LOCK` / cellular off):** `U7` (`27.8 µA`) + `U6` (`3 µA`) + `U10` (`3.5 µA` `BMI270` low-power accel) + `U15` + `U26` (`2 × 2 µA` = `4 µA`) + `U25` (`2 µA` `TCA9548APWR`) + `U1` + `U_PSRAM` (`~16 µA`) + `U5` (`6.5 µA`) + `FP1` (`<= 5 µA` gated/standby) + shutdown rails (`U8` `0.1`, `U9` `0.6`, `U13`/`U18`/`U24` `< 0.3`, `U17`/`U23` `0.5`) = **`~69 µA`** (`~254 days` theoretical shelf on `420 mAh`; `~2–4 mA` LTE Cat-1 bis eDRX/PSM standby away from Wi-Fi).

---

## 7. Conflict-Free `ESP32-S3FN8` GPIO & Dual-Expander (`U15` + `U26`) Map

### 7.1 Native GPIOs (`38` usable `3.3 V` GPIOs: `GPIO0–21` + `GPIO33–48`; `SPICS1` `GPIO26` & `GPIO27–32` wired to `U_PSRAM` + internal Flash)

| GPIO | Net | Peripheral | Dir | Wake / Strapping Note |
|---|---|---|---|---|
| `GPIO0` | `BOOT_PAD` | Recovery pad | In | Strapping (`Boot`): internal PU = `1` |
| `GPIO1` | `SW4_PWR_N` | `SW4` POWER | In | **Dedicated native RTC wake**, `10 kΩ` PU |
| `GPIO2` | `SPI3_MOSI` | `J7` `FP1` MOSI (`SPI3`) | Out | Dedicated `SPI3_HOST` |
| `GPIO3` | `CAM_D0` | `J6` `OV2640` Y2 | In | JTAG strap (`1` floating / `OV2640` off at boot) |
| `GPIO4` | `OLED_D0` | `DISP1` QSPI SIO0 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO5` | `OLED_D1` | `DISP1` QSPI SIO1 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO6` | `OLED_D2` | `DISP1` QSPI SIO2 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO7` | `OLED_D3` | `DISP1` QSPI SIO3 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO8` | `OLED_CS_N` | `DISP1` QSPI CS (`SPI2`) | Out | `10 kΩ` PU |
| `GPIO9` | `OLED_SCLK` | `DISP1` QSPI CLK (`SPI2`) | Out | Dedicated `SPI2_HOST` |
| `GPIO10` | `CAM_D1` | `J6` `OV2640` Y3 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO11` | `EXP_INT_N` | Wired-OR `U15 INT#` + `U26 INT#` | In | **RTC wake**, `10 kΩ` PU (open-drain INTs) |
| `GPIO12` | `CAM_D2` | `J6` `OV2640` Y4 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO13` | `IMU_INT1` | `U10` `BMI270` `INT1` | In | **RTC wake** (WoM) |
| `GPIO14` | `I2C_SCL` | Shared `I2C0` (`400 kHz`) | Out | `4.7 kΩ` PU (`U15 0x20`, `U26 0x21`, `U6 0x36`, `U11 0x53/57`, `U10 0x68`, `U25 0x70 -> Ch0 U12 0x5A / Ch1 OV2640 0x30 / Ch2 TP1 0x5A`) |
| `GPIO15` | `I2C_SDA` | Shared `I2C0` (`400 kHz`) | I/O | `4.7 kΩ` PU |
| `GPIO16` | `MODEM_TX` | `UART1` TX -> `U17` -> `U3` | Out | 2-wire `UART1` (`3.3 V` side) |
| `GPIO17` | `MODEM_RX` | `UART1` RX <- `U17` <- `U3` | In | 2-wire `UART1` (`3.3 V` side) |
| `GPIO18` | `SPI3_MISO` | `J7` `FP1` MISO (`SPI3`) | In | Dedicated `SPI3_HOST` (`10 kΩ` PU; freed by dropping RTS/CTS) |
| `GPIO19` | `USB_D_N` | `J1` USB-C `D-` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO20` | `USB_D_P` | `J1` USB-C `D+` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO21` | `EMMC_CLK` | `U_EMMC` 1-bit `SDMMC` CLK | Out | `40 MHz` (`5 MB/s`) |
| `GPIO33` | `CAM_D3` | `J6` `OV2640` Y5 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO34` | `CAM_D4` | `J6` `OV2640` Y6 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO35` | `CAM_D5` | `J6` `OV2640` Y7 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO36` | `CAM_D6` | `J6` `OV2640` Y8 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO37` | `CAM_VSYNC` | `J6` `OV2640` VSYNC (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO38` | `EMMC_CMD` | `U_EMMC` 1-bit `SDMMC` CMD | I/O | `10 kΩ` PU |
| `GPIO39` | `EMMC_D0` | `U_EMMC` 1-bit `SDMMC` D0 | I/O | `10 kΩ` PU |
| `GPIO40` | `I2S_BCLK` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO41` | `I2S_WS` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO42` | `I2S_DIN` | `I2S0` <- `MK1` (`ICS-43434`) | In | `10 kΩ` PD |
| `GPIO43` | `I2S_DOUT` | `I2S0` -> `U9` (`MAX98357A`) | Out | Reclaimed `U0TXD` (USB-JTAG console used) |
| `GPIO44` | `CAM_HREF` | `J6` `OV2640` HREF (`LCD_CAM`) | In | Reclaimed `U0RXD` |
| `GPIO45` | `SPI3_SCLK` | `J7` `FP1` SCLK (`SPI3`) | Out | Strapping (`VDD_SPI = 3.3 V`): `10 kΩ` PD (SPI Mode 0 idles `0`) |
| `GPIO46` | `CAM_D7` | `J6` `OV2640` Y9 (`LCD_CAM`) | In | Strapping (`Boot`): `10 kΩ` PD (`OV2640` off at boot -> `0`) |
| `GPIO47` | `CAM_PCLK` | `J6` `OV2640` PCLK (`LCD_CAM`) | In | `3.3 V` on `ESP32-S3FN8` |
| `GPIO48` | `CAM_XCLK` | `J6` `OV2640` XCLK (`LEDC 20 MHz`) | Out | `3.3 V` on `ESP32-S3FN8` |

*(SPI0/SPI1 PSRAM & Flash bus: `GPIO26/SPICS1` -> `U_PSRAM /CE` w/ `10 kΩ` PU to `VDD_SPI`; `GPIO27/SPIHD` -> `SIO3`; `GPIO28/SPIWP` -> `SIO2`; `GPIO29/SPICS0` -> internal `8 MB` Flash; `GPIO30/SPICLK` -> `SCLK`; `GPIO31/SPIQ` -> `SIO1`; `GPIO32/SPID` -> `SIO0`.)*

### 7.2 `U15` (`PCA9535AHF,128`, I2C `0x20`) & `U26` (`PCA9535AHF,128`, I2C `0x21`) Expander Maps

| Expander Pin | Net | Dir | Function | Safe Sleep State |
|---|---|---|---|---|
| `U15 P0.0` | `LCD_RST_N` | Out | `DISP1` `CO5300` `RESET#` | `0` when `U24` off |
| `U15 P0.1` | `TP_RST_N` | Out | `TP1` `CST9220` `RESET#` | `0` when `U24` off |
| `U15 P0.2` | `CAM_PWR_EN` | Out | `U18`/`U21`/`U27` camera rails (`+3V3_CAM`, `2.8 V`, `1.2 V`) | `0` (`100 kΩ` PD) |
| `U15 P0.3` | `CHG_STAT_N` | In | `U5` (`BQ24074`) `CHG#` | `100 kΩ` PU |
| `U15 P0.4` | `MODEM_EN` | Out | `U8` (`TPS63020`) `EN` + `U13` `ON` | `0` (`100 kΩ` PD) |
| `U15 P0.5` | `DISP_PWR_EN` | Out | `U24` (`TPS22916`) `DISP1` `3.3 V` gate | `0` (`100 kΩ` PD -> `<0.5 µA`) |
| `U15 P0.6` | `MODEM_RST_CTL` | Out | `Q4` -> `U3 RESET_N` | `0` (`100 kΩ` PD) |
| `U15 P0.7` | `FP_PWR_EN` | Out | `Q5`/`Q6` -> `J7` `FP1` `VCC` | `0` (`100 kΩ` PD) |
| `U15 P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` PD) |
| `U15 P1.1` | `FP_IRQ_N` | In | `J7` `FP1` finger detect / IRQ | `100 kΩ` PU -> `EXP_INT_N` |
| `U15 P1.2` | `U15_SPARE_12` | — | Spare (freed by removing `U16`) | Unconnected |
| `U15 P1.3` | `TP_INT_N` | In | `TP1` `CST9220` `INT#` | `100 kΩ` PU -> `EXP_INT_N` |
| `U15 P1.4` | `SW3_LOCK_N` | In | `SW3` pos 1 (`LOCK`) | `100 kΩ` PU |
| `U15 P1.5` | `SW3_MICOFF_N` | In | `SW3` pos 3 (`MIC-OFF`) | `100 kΩ` PU |
| `U15 P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U23`) | `EXP_INT_N` on eDRX wake |
| `U15 P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U23`) | Dedicated boot/ready indicator |
| **`U26 P0.0`** | `SW1_TALK_N` | In | `SW1` TALK button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.1`** | `SW2_SNAP_N` | In | `SW2` SNAP button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.2`** | `MODEM_PWRKEY_CTL` | Out | `Q3` -> `U3 PWRKEY` | `0` (`100 kΩ` PD) |
| **`U26 P0.3`** | `FP_CS_N` | Out | `J7` `FP1` SPI CS (`SPI3`) | `10 kΩ` PU |
| **`U26 P0.4`** | `CAM_PWDN` | Out | `J6` `OV2640` `PWDN` (`0=Norm, 1=Sleep`) | `0` (`10 kΩ` PD) |
| **`U26 P0.5`** | `CAM_RST_N` | Out | `J6` `OV2640` `RESET#` (`0=Reset, 1=Norm`) | `0` (`10 kΩ` PD) |
| **`U26 P0.6..P1.7`** | `U26_SPARE` | — | `10` spare expander pins (`A2=0,A1=0,A0=1` -> `0x21`) | Unconnected |

### 7.3 Complete `I2C0` Bus Address Map (`0` Conflicts)

| 7-bit Addr | Device | Bus Segment | Notes |
|---|---|---|---|
| `0x20` | `U15` (`PCA9535AHF,128` #1) | Direct `I2C0` | `A2=0, A1=0, A0=0`; `INT#` wired-OR to `GPIO11` |
| `0x21` | `U26` (`PCA9535AHF,128` #2) | Direct `I2C0` | `A2=0, A1=0, A0=1`; `INT#` wired-OR to `GPIO11` |
| `0x36` | `U6` (`MAX17048G+T10`) | Direct `I2C0` | Fuel gauge |
| `0x53` / `0x57` | `U11` (`ST25DV04KC`) | Direct `I2C0` | NFC user memory / system config |
| `0x68` | `U10` (`BMI270`) | Direct `I2C0` | 6-axis IMU (`SDO=GND`) |
| `0x70` | `U25` (`TCA9548APWR`) | Direct `I2C0` | `A2=0, A1=0, A0=0`; all channels OFF at POR |
| `0x5A` (Mux Ch0) | `U12` (`DRV2605LDGST`) | `U25` `SD0/SC0` | `4.7 kΩ` PU to `+3V3`; isolated from `TP1` `0x5A` |
| `0x30` (Mux Ch1) | `J6` (`OV2640` `SCCB`) | `U25` `SD1/SC1` | `4.7 kΩ` PU to `+3V3_CAM`; isolated when `CAM_PWR_EN=0` |
| `0x5A` (Mux Ch2) | `TP1` (`CST9220`) | `U25` `SD2/SC2` | `2 × 4.7 kΩ` (`C25900`) PU to `+3V3_DISP`; isolated from `U12` `0x5A` |
