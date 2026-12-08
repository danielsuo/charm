# Charm Option B Tier 3 — Square OLED + Cat-1 bis (`board-spec.md`)

_Rev A manufacturing-locked architectural specification (`v22 / Option 2D + W1 + S2 - FP1 + G1`, Dec 8, 2026) implementing `@dsuo`'s **Option B Tier 3 + G1 Standalone GPS** direction with **100% instant-ship LCSC/JLCPCB PCB sourcing** (zero Global Sourcing waits, zero WLCSP BGAs): `1.78"` `368×448` QSPI AMOLED (`DO0180FMST08`, `SH8601+FT3168` V1 / `CO5300+CST820` V2) stacked over a `502530` `380 mAh` LiPo cell (`BT1`), `ESP32-S3FN8` (`C2913196`) + `APS6404L-3SQR-ZR` `8 MB` Quad PSRAM (`C3040877`), `OV5640-FF` / `OV2640` 24-pin `0.5 mm` DVP camera (`J6` `FPC-05F-24PH15`, `C2856821`, eliminating `HX6538-A`), dual `PCA9535AHF,128` (`U15 @ 0x20`, `U26 @ 0x21`, `C2669654`), single-antenna LTE Cat-1 bis (`EG800Q-NA`) + **`G1` Standalone GNSS (`U29 AT6558R-5N32`, `Y2 26 MHz TCXO`, `F1 TA0757A SAW`, `U30 MAX2659ELT+T LNA`, `U28 TPS22916BYFPR` `+3V3_GNSS`) sharing `J3` `U.FL` (`B2 Taoglas FXUB16.07.0150AQ` wideband `LTE+GNSS` FPC / `C454896` fallback) via `U31 Infineon BGS12P2L6E6327` RF SPDT (`C3312945`)**, `XUNPU SMN-305-ARP7` (`C720512`) nano-SIM w/ `USIM_DET` (`R52` -> `U3 Pin 79`) + `SMF05CT1G` (`C126996`), bottom mid-mount USB-C (`J1`), coin ERM `M1` (`C0820B006F` `C2894728`), and soldered `32 GB` eMMC (`U_EMMC`) — with top-edge `FP1`/`SPI3` and `U4 MFF2` removed (`-FP1`)._

---

## 0. Executive Summary & Honest Envelope Delta

| Parameter | Option B Target | Verified Option B (`v6 / Opt 2D Rev A`) Result | Root Physical Driver |
|---|---|---|---|
| **Outer Envelope** | `~48–50 × 48–50 × ~5.2–5.8 mm` | **`54.0 × 54.0 × 6.30 mm` (`0.80 mm` JLCPCB Proto Special, best value)** *(or **`6.10 mm`** w/ `0.60 mm` PCB)* | `1.78"` `368×448` OLED (`DO0180FMST08`, `32.04 × 39.96 mm` OD) stacks over `502530` `380 mAh` LiPo inside the `50.0 × 50.0 mm` inner cavity (`54.0 mm` outer w/ `2.0 mm` wall), leaving a `>= 6.70 mm` L-antenna RF keepout along Top + Right edges. Z-floor is `1.40` (OLED) + `0.15` (shield) + `1.00` (front thin ICs, max `TPS63020DSJR`) + `0.80` (6L Proto Special PCB, `-$37.20 @ Q5` vs `0.60 mm`) + `2.40` (`EG800Q-NA`) + `0.55` (rear wall) = **`6.30 mm`** (`6.10 mm` on `0.60 mm` 6L). |
| **Display (`W1`)** | `~1.8"` QSPI AMOLED + on-cell touch | **`1.78"` `368 × 448` QSPI AMOLED** (`DO0180FMST08`: `SH8601 + FT3168 0x38` V1 or `CO5300 + CST820 0x15` V2, `32.04 × 39.96 × 1.40 mm` OD) | `W1` portrait AMOLED module on `24-pin 0.5 mm` bottom-contact ZIF FPC (`J4`, `KH-FG0.5-H2.0-24PIN`, `C2797213`), running from **`VCC3V3` only** (`U24 TPS22916BYFPR` `C2150095`, `< 0.5 µA` sleep). **Sourcing flag:** bare panel is vendor sourced (not an LCSC SMT SKU). |
| **Compute** | `ESP32-S3-PICO-1-N8R8` (`7×7 mm`) | **`ESP32-S3FN8`** (`C2913196`, `2,147` stock, `QFN-56 7.0 × 7.0 × 0.85 mm`, `8 MB` Quad Flash) + **`APS6404L-3SQR-ZR`** (`C3040877`, `816` stock, `USON-8 2.0 × 3.0 × 0.55 mm`, **`8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM**) + **`T201640MFBDE2X`** (`C20885029`, `40 MHz ±10 ppm`) | Preserves **`8 MB` Flash (`partitions_muse_8mb.csv`) + `8 MB` PSRAM** (`N8R8` parity via Quad SPI PSRAM on `SPICS1` `GPIO26` / `GPIO27..32`), **freeing `GPIO33–GPIO37` at `3.3 V`** (`38` usable GPIOs total!) to drive native `OV5640-FF` / `OV2640` 8-bit DVP directly without `HX6538-A`. |
| **Camera (`CAM1`)** | Compact rear fixed-focus camera | **`OV5640-FF` (`5 MP`) / `OV2640` 24-pin `0.5 mm` DVP flex module** (`8.5 × 8.5 × 4.0 mm`) in rear **`J6` (`FPC-05F-24PH15`, `C2856821`, `844` stock, `1.50 mm` H)** | Eliminates `U16` (`HX6538-A` WLCSP65 `0.4 mm` BGA, `0` stock), `U19` (`W25Q16`), `Y2` (`24 MHz`), and `U20` (`1.8 V` LDO). `SCCB` (`0x3C` `OV5640` / `0x30` `OV2640`) sits behind `U25` `Ch1` (`4.7 kΩ` PU to switched `+3V3_CAM`) so unpowered `CAM1` never clamps `I2C0`. `U21` (`2.8 V` `AVDD`) + `U27` (`XC6206P152MR` / `XC6206P122MR` `C2827649` `1.5 V / 1.2 V` `DVDD`). |
| **Cellular & RF (`S2`)** | LTE Cat-1 bis (`10/5 Mbps`, 1 antenna) | **Quectel `EG800Q-NA`** (`EG800QNALC-N03-SNNSA`, `C20068931`, `158` stock, `17.7 × 15.8 × 2.40 mm`) + **`U31` `BGS12P2L6E6327`** (`C3312945`) + **`B2` `Taoglas FXUB16.07.0150AQ`** into **`J3` (`U.FL`, `C88373`)** | North America `LTE-FDD B2/B4/B5/B12/B13/B66`, `10 Mbps DL / 5 Mbps UL`, single antenna, `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep / `4.5 mA` idle, up to **`~2.0 A` peak TX burst**. `J8` (`XUNPU SMN-305-ARP7`, `C720512`) wires `USIM_DET` (`R52` `100 kΩ` PU to `+1V8_CELL` -> **`U3 Pin 79`**), `R53–R55` `22 Ω` series, and `D_SIM_TVS` (`SMF05CT1G`, `C126996`); `U4` `MFF2` removed. `U31` RF SPDT shares `J3` (`FXUB16.07.0150AQ` primary / `TX4G-FPC-4015` `C454896` fallback) between LTE (`RF1`, boot default) and GNSS (`RF2`, `40–54 dB` isolation). |
| **Standalone GPS (`G1`)** | Multi-constellation GNSS (`0.00 mm` shell growth) | **`U29` `AT6558R-5N32`** (`C500608`, `5.0 × 5.0 × 0.90 mm`) + **`Y2` `1XXD26000MAA`** (`C135223`) + **`F1` `TA0757A`** (`C498204`) + **`U30` `MAX2659ELT+T`** (`C28043`) + **`U28` `TPS22916BYFPR`** (`C2150095`) | Power-gated (`+3V3_GNSS` on `U15 P0.7`, `< 1 µA` standby), `UART2` on freed `FP1` pins `GPIO2` (`GNSS_RXD`) / `GPIO18` (`GNSS_TXD`), `U15 P1.1` (`1PPS`), `U26 P0.3` (`RST_N`), `U26 P0.6` (`RF_SW_GNSS`). `U31` isolates `F1` (`+15 dBm` max) to `-17 dBm` during `+23 dBm` LTE TX. |
| **Storage** | Soldered `eMMC` (`<= 1.0 mm`) preferred over `SD-NAND` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** (`C2803245`, `596` stock, `FBGA-153 11.5 × 13.0 × 0.80 mm`) | `149.5 mm²` at `0.80 mm` height fits cleanly on the front face of the 6-layer PCB (`1-bit` SDMMC `CLK/CMD/D0` on `GPIO21/38/39`; outer-2-row BGA fanout without blind/buried vias). |
| **Fingerprint (`-FP1`)** | Dropped in Rev A (`W1 + S2 - FP1`) | **Removed (`-FP1`)** | Top-edge `FP1` / `J7` / `Q5` / `Q6` / `SPI3` removed in Rev A; freed pins (`GPIO2/18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3`) reassigned to `G1` GNSS while keeping `GPIO45` `R56` `10 kΩ` PD strap intact. |
| **Bottom Edge** | Mid-mount USB-C `J1` | **Hanbo `MC-109-C16-EP16`** (`C22374573`, `3,833` stock, `3.16 mm` body) | Sunk into a stepped bottom PCB notch (`1.40 + 0.15 + 3.16 + 0.55 = 5.26 mm <= 6.30 mm`). |
| **Speaker** | Ultra-thin `SPK1` | **Dragonstate `HDK-150806ZA-1P`** (`C19725765`, `46` stock, `15.0 × 8.0 × 2.5/2.9 mm`, `6 Ω`, `0.7 W`, `IP67` spring pads) | Fits inside PCB cutout (`5.10 mm` Z). Alt: `Same Sky CMS-150803-088S-X8` (`C20181964`, `8` stock, `15.0 × 8.0 × 3.0 mm`, `8 Ω`, `IPX8`). |

---

## 1. Mechanical Envelope, XY Partitioning & Z-Stack Math

### 1.1 Outer Slab & Inner Cavity (`54.0 × 54.0 × 6.30 mm`)
- **Outer dimensions:** **`54.0 × 54.0 × 6.30 mm`** (`2.0 mm` CNC non-conductive FR4/G10 or PEEK/glass-filled nylon perimeter wall -> **`50.0 × 50.0 mm = 2,500.0 mm²`** inner cavity occupying `X = 2.0..52.0 mm`, `Y = 2.0..52.0 mm`).
- **Front face (`DISP1` `W1` alignment):** The `1.78"` `368×448` AMOLED (`DO0180FMST08`, `32.04 × 39.96 × 1.40 mm` OD) is **biased to the Bottom-Left** (`X = 2.0..34.04 mm`, `Y = 2.0..41.96 mm`), leaving generous RF keepout room along the Top (`Y = 41.96..52.0 mm`) and Right (`X = 34.04..52.0 mm`) edges (`0.0 mm` metal overlap with `B2`/`ANT2`).

### 1.2 Exact Non-Overlapping Cavity XY Partitioning (`50.0 × 50.0 mm = 2,500.0 mm²`)
With `W1` (`32.04 × 39.96 mm`) + stacked `BT1` (`502530` `30.0 × 25.0 × 5.0 mm` LiPo under `DISP1`) and `-FP1`, the main 6L PCB and RF zones have clean separation:

| Cavity Zone | Exact Cavity Coordinates (`mm`) | Area (`mm²`) | Contents & RF/Mechanical Design Rules |
|---|---|---|---|
| **1. `B2` / `ANT1` L-RF Keepout** | Top & Upper-Right metal-free pocket (`>= 6.70 mm` clear of `DISP1` shield) | **`357.1 mm²`** | `B2` (`ZIISOR TX4G-FPC-4015`, `40.0 × 15.0 mm` FPC sticker + IPEX-1 coax into `J3` `U.FL`, `698–2700 MHz`) with `0.0 mm` overlap over `DISP1` shield. |
| **2. `ANT2` Bottom-Right Keepout** | `X = 45.3..52.0, Y = 2.0..14.0` (`6.7×12.0`) | **`80.4 mm²`** | `ANT2` (`Johanson 2450AT42A100E`, `5.0 × 2.0 × 1.1 mm` w/ `5.0 × 8.0 mm` ground-free keepout) strictly outside `DISP1` shield (`0.0 mm` overlap), **`>= 34 mm`** from `B2` feed, and **`>= 13.8 mm`** clear of `J1`. Feeds `U1` via `~6 mm` `50 Ω` CPWG. |
| **3. Stacked Battery (`BT1`)** | `30.0 × 25.0 × 5.0 mm` under `DISP1` (`502530` `380 mAh`) | **`750.0 mm²`** | Stacked behind `DISP1` (`X = 2.0..32.0, Y = 7.0..32.0`), bounded clear of `J1` bottom notch (`Y = 2.0..7.0`) and all RF zones. |
| **4. Main PCB (`0.80 mm` / `0.60 mm` 6L FR4)** | Remaining notched cavity (`~1,312.5 mm²`) | **`1,312.5 mm²`** | Double-sided assembly with **strict height segregation**: **Front <= `1.00 mm` ICs only**; **Rear tall parts (`1.10–2.40 mm`) + cutouts**. |
| **Total Inner Cavity** | `50.0 × 50.0 mm` | **`2,500.0 mm²`** | **`100.0%` accounted**. |

### 1.3 Double-Sided PCB Occupancy Proof
- **Front (display-facing) surface (`<= 1.00 mm` max JEDEC height):**
  - `U_EMMC` (`KLMBG2JETD-B041`, `11.5 × 13.0 × 0.80 mm`): `149.5 mm²`
  - `U1` (`ESP32-S3FN8` `QFN-56`, `7.0 × 7.0 × 0.85 mm`): `49.0 mm²`
  - `U_PSRAM` (`APS6404L-3SQR-ZR` `USON-8`, `2.0 × 3.0 × 0.55 mm`) + `Y1` (`T201640MFBDE2X`, `2.0 × 1.6 × 0.50 mm`): `9.2 mm²`
  - `U15` + `U26` (`2 × PCA9535AHF,128` `HWQFN-24`, `2 × 4.0 × 4.0 × 0.75 mm`): `32.0 mm²`
  - `U7` + `U8` (`2 × TPS63020DSJR`, `3.0 × 4.0 × 1.00 mm`): `24.0 mm²`
  - `MK1` (`ICS-43434`, `3.5 × 2.65 × 0.98 mm`): `9.3 mm²`
  - `U5` (`BQ24074RGTR`, `3.0 × 3.0 × 0.90 mm`) + `U9` (`MAX98357AETE+T`, `3.0 × 3.0 × 0.80 mm`): `18.0 mm²`
  - `U10` (`BMI270`, `2.5 × 3.0 × 0.80 mm`) + `U23` (`TXU0102DCTR`, `2.0 × 3.1 × 0.90 mm`): `13.7 mm²`
  - `U17` (`SN74AVC4T774RSVR` `UQFN-16`, `1.8 × 2.6 × 0.55 mm`): `4.7 mm²`
  - `U6` (`MAX17048G+T10`, `2.0 × 2.0 × 0.80 mm`) + `U13` (`TPS22965DSGR`, `2.0 × 2.0 × 0.55 mm`): `8.0 mm²`
  - `U11` (`ST25DV04KC-JF6L3` `WLCSP-10`, `1.5 × 1.6 × 0.55 mm`): `2.4 mm²`
  - `U18` + `U24` (`2 × TPS22916BYFPR` `DSBGA-4`, `0.7 × 0.7 × 0.50 mm`): `1.0 mm²`
  - `Q3`, `Q4` (`2 × 2N7002KN` `DFN1006-3L`, `1.0 × 0.6 × 0.50 mm`): `1.2 mm²`
- **Rear-facing surface & cutouts (`<= 2.40 mm` SMT max):**
  - `U3` (`EG800Q-NA`, `17.7 × 15.8 × 2.40 mm`): `280.0 mm²`
  - `J8` (`XUNPU SMN-305-ARP7`, `13.0 × 14.1 × 1.40 mm`): `183.3 mm²`
  - `SPK1` cutout (`15.0 × 8.0 mm` `HDK-150806ZA-1P`, `2.90 mm`): `120.0 mm²`
  - `M1` (`C0820B006F` `Ø 8.0 × 2.00 mm` adhesive ERM + `3.5 × 2.0 mm` B.Cu solder pads): `50.3 mm²`
  - `CAM1` cutout (`8.5 × 8.5 mm` `OV5640-FF` / `OV2640` lens block, `4.00 mm`): `72.0 mm²`
  - `J1` bottom-center USB-C cutout (`9.0 × 7.0 mm` `MC-109-C16-EP16`, `3.16 mm`): `63.0 mm²`
  - `J4` OLED FPC (`24P 0.5 mm`, `15.0 × 4.0 × 2.00 mm`): `60.0 mm²`
  - `J6` CAM FPC (`24P 0.5 mm` `FPC-05F-24PH15`, `15.0 × 4.0 × 1.50 mm`): `60.0 mm²`
  - `U25` (`TCA9548APWR` `TSSOP-24`, `7.8 × 6.4 × 1.20 mm` — isolates `U12` `0x5A` on Ch0, `CAM1` on Ch1, `TP1` on Ch2): `49.9 mm²`
  - `CBULK` (`5 × TAJB107K006RNJ`, `3.5 × 2.8 × 2.10 mm`): `49.0 mm²`
  - `SW1`, `SW2`, `SW4` (`3 × K2-1107ST-A4DW-06` PCB pad `4.0 × 3.0 mm` each, `1.40 mm` H): `36.0 mm²`
  - `SW3` (`K3-1311S-F1`, `9.7 × 2.7 × 1.40 mm`): `26.2 mm²`
  - `L1`, `L2` (`2 × YSMC0320H-1R5MB`, `3.0 × 3.0 × 2.00 mm`, `6.5 A Isat`): `18.0 mm²`
  - `U21`, `U27` (`RT9013-28GB`, `XC6206P152MR` / `XC6206P122MR`, `2 × 3.0 × 2.9 × 1.45/1.25 mm`): `17.4 mm²`
  - `Q1` (`AO3401A`, `3.0 × 2.9 × 1.12 mm`): `8.7 mm²`
  - `U12` (`DRV2605LDGST` `VSSOP-10`, `3.0 × 4.9 × 1.10 mm`): `14.7 mm²`
  - `ESD_USB` (`USBLC6-2SC6`, `3.0 × 2.8 × 1.45 mm`) + `D_SIM_TVS` (`SMF05CT1G`, `2.1 × 2.0 × 1.10 mm`): `12.6 mm²`
  - `J3` (`U.FL-R-SMT-1(10)`, `3.0 × 3.0 × 1.25 mm`, populated for `B2` `FXUB16.07.0150AQ` / `TX4G-FPC-4015` fallback): `9.0 mm²`

### 1.4 Honest Zone-by-Zone Z-Stack Budget (`6.30 mm` Proto Special / `6.10 mm` `0.60 mm` Spec)

| Stack Layer | Battery Zone (`BT1` under `DISP1`) | Double-Sided PCB + `EG800Q-NA` Zone | Cutout Zones (`SPK1` / `CAM1` / `J1`) |
|---|---|---|---|
| **Front Display (`DISP1`)** | `1.40 mm` | `1.40 mm` | `1.40 mm` |
| **Kapton / EMI Barrier** | `0.15 mm` | `0.15 mm` | `0.15 mm` |
| **Front-Side SMT / Cutout** | — | **`1.00 mm`** max (`TPS63020DSJR`; all `>1.0 mm` parts on rear or `<= 0.85 mm` front) | *Cutout (`0 mm` PCB)* |
| **6-Layer FR4 Core** | — | **`0.80 mm`** *(JLCPCB Proto Special)* / `0.60 mm` | *Cutout (`0 mm` PCB)* |
| **Rear-Side Component / Cell** | `5.00 mm` (`502530` `380 mAh` cell in rear housing pocket) | `2.40 mm` (`EG800Q-NA`) | `2.90 mm` (`SPK1`) / `4.00 mm` (`CAM1`) / `3.16 mm` (`J1`) |
| **Rear Wall / Bezel** | `0.55 mm` | `0.55 mm` | `0.65 mm` (`SPK1`) / `0.55 mm` (`CAM1` flush ring) |
| **Zone Total** | `7.10 mm` (stepped rear cell pocket) or `5.80 mm` w/ `3.20 mm` cell | **`6.30 mm`** (`0.80 mm` Proto Special) / **`6.10 mm`** (`0.60 mm`) | **`5.10 mm`** (`SPK1`), **`6.10 mm`** (`CAM1`), **`5.26 mm`** (`J1`) |

> **Honest engineering verdict on `<= 5.8 mm` vs Prototype Special:** Selecting JLCPCB's **`0.80 mm` 6L Prototype Special** (`-$37.20` at Q5, `-$25.40` at Q10, and stiffer against thin-board two-side reflow warpage) puts the modem zone at **`6.30 mm`** (`6.10 mm` with `0.60 mm` PCB). Reaching `5.80 mm` requires a stepped rear enclosure pocket over `EG800Q-NA` and `<= 1.25 mm` front panel glass.

---

## 2. Core Compute, Memory & Soldered eMMC (`U1`, `U_PSRAM`, `Y1`, `U_EMMC`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U1` | **`ESP32-S3FN8`** | `C2913196` (`2,147` stock, `$3.27`) | `QFN-56 7.0 × 7.0 × 0.85 mm` SoC integrating **`8 MB` internal Quad SPI Flash** (`SPICS0`, `SPIHD/WP/CLK/Q/D` = `GPIO27..32`). Because `ESP32-S3FN8` has no internal Octal PSRAM, **`GPIO33–GPIO37` remain completely free `3.3 V` GPIOs**, yielding **`38` usable GPIOs** (`GPIO0–21`, `GPIO33–48`). Native `GPIO19/20` USB-Serial/JTAG handles console + flashing (reclaiming `GPIO43/44`). `LNA_IN` feeds `ANT2` via a `50 Ω` `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). |
| `U_PSRAM` | **`APS6404L-3SQR-ZR`** | `C3040877` (`816` stock, `$4.87`) | `USON-8L 2.0 × 3.0 × 0.55 mm` **`8 MB` (`64 Mbit`) `3.3 V` Quad SPI PSRAM** (`133 MHz` max, `80 MHz` ESP-IDF `CONFIG_SPIRAM_MODE_QUAD=y`). Wired to `U1` SPI1 (`SPICS1` `GPIO26` + `10 kΩ` PU to `VDD_SPI`, `CLK -> SPICLK/GPIO30`, `SI/SIO0 -> SPID/GPIO32`, `SO/SIO1 -> SPIQ/GPIO31`, `SIO2 -> SPIWP/GPIO28`, `SIO3 -> SPIHD/GPIO27`, `VDD -> VDD_SPI 3.3 V` with `GPIO45` strapped `LOW` via `R56` `10 kΩ` PD). Preserves full `8 MB` Flash + `8 MB` PSRAM parity! |
| `Y1` | **`T201640MFBDE2X`** | `C20885029` (`45,554` stock, `$0.08`) | `SMD2016-4P` (`2.0 × 1.6 × 0.50 mm`), `40 MHz`, `12 pF` load, `±10 ppm` (meets Espressif ESP32-S3 spec). Uses `2 × 20 pF` (`C1554`, `Basic`, `C_L ≈ 20/2 + 2 = 12 pF`) + `24 nH` series harmonic filter (`C74301` `SDCL1005C24NJTDF`, `140,893` stock) on `XTAL_P`. |
| `U_EMMC` | **Samsung `KLMBG2JETD-B041` (`32 GB` eMMC 5.1)** | `C2803245` (`596` stock, `$30.41`) | `FBGA-153 11.5 × 13.0 × 0.80 mm` (`<= 1.0 mm`!). Configured for `3.3 V VCC` & `3.3 V VCCQ` (zero level shifter) in **1-bit SDMMC** mode (`EMMC_CLK` `GPIO21`, `EMMC_CMD` `GPIO38`, `EMMC_D0` `GPIO39` -> `5 MB/s` @ `40 MHz`), using only outer-2-row BGA balls for clean 6-layer `0.10/0.10 mm` fanout. *(16 GB alt: `KLMAG1JETD-B041` `C499919`, `734` stock; ultra-compact fallback: `MKDV4GCL-ABB` `C7500178` `4 Gbit / 512 MB` `LGA-8 6×8×0.80 mm`, `3,556` stock.)* |
| `J1` | **Hanbo `MC-109-C16-EP16`** | `C22374573` (`3,833` stock) | Bottom-edge mid-mount 16-pin USB-C (`3.16 mm` height) in a stepped bottom PCB notch (`CC1/CC2` `5.1 kΩ` PD, `VBUS` -> `U5`, `D+/D-` -> `GPIO19/20`). |
| `ESD_USB` | **`USBLC6-2SC6`** | `C7519` (`16,556` stock) | USB `D+/D-` & `VBUS` ESD (`SOT-23-6L`). |

---

## 3. Display & Touch (`DISP1`, `TP1`, `J4`, `U24`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `DISP1` | **`DO0180FMST08` `1.78"` `368 × 448` QSPI AMOLED** | Turnkey (`~1.40 mm` stack; **vendor sourced**) | `32.04 × 39.96 × 1.40 mm` OD, **`SH8601 + FT3168` (`0x38`)** V1 or **`CO5300 + CST820` (`0x15`)** V2 capacitive touch. Runs on **`VCC3V3` only** (`24-pin 0.5 mm` FPC `J4`), removing external `ELVDD`/`ELVSS` PMIC. **Sourcing flag:** bare panel is vendor sourced (not an LCSC SKU). |
| `J4` | **Kinghelm `KH-FG0.5-H2.0-24PIN`** | `C2797213` (`1,570` stock) | `24-pin 0.5 mm` bottom-contact right-angle ZIF FPC (`2.00 mm` tall, rear-mounted) matching `DO0180FMST08` `J4` pinout (`GPIO4–9` QSPI, `U15 P0.0` `LCD_RST_N`, `U15 P0.1` `TP_RST_N`, `U15 P1.3` `TP_INT_N`, `U15 P0.5` `DISP_PWR_EN` -> `U24`). |
| `U24` | **`TPS22916BYFPR`** | `C2150095` (`11,620` stock) | Ultra-thin `DSBGA-4` (`0.7 × 0.7 × 0.50 mm`, `2 A` / `18 mΩ`) `3.3 V` load switch gating `DISP1` `VCC3V3` via `U15 P0.5` (`DISP_PWR_EN`, `< 0.5 µA` sleep). |

---

## 4. Cellular Cat-1 bis, `G1` Standalone GNSS & L-Shaped Perimeter RF (`U3`, `U28..U31`, `F1`, `Y2/Y3`, `B2`, `ANT2`, `J8`)

| Ref | Part | LCSC / Stock | Notes |
|---|---|---|---|
| `U3` | **Quectel `EG800QNALC-N03-SNNSA` (`EG800Q-NA`)** | `C20068931` (`158` stock, `$15.18`) | `17.7 × 15.8 × 2.40 mm` LGA-109. North America **LTE Cat-1 bis** (`B2/B4/B5/B12/B13/B66`, **`10 Mbps DL / 5 Mbps UL`**, **single antenna**), `3.3–4.3 V (typ 3.8 V)`, `50 µA` off / `0.06 mA` sleep (`CFUN=0`) / `4.5 mA` idle, up to **`~2.0 A` TX burst**. `1.8 V` digital I/O domain (`VDD_EXT`). |
| `U17` | **`SN74AVC4T774RSVR`** | `C779392` (in stock) | `4-bit` fixed-direction push-pull `1.8 V <-> 3.3 V` translator (`UQFN-16`, `1.8 × 2.6 × 0.55 mm`, front-mounted) for **2-wire `UART1` (`TX/RX`)**. `VCCA=+1V8_CELL`, `VCCB=+3V3`, `OE#=GND`; `DIR1=+1V8_CELL` (`TX->RX`), `DIR2=GND` (`RX<-TX`), unused channels tied `GND`. |
| `U23` | **`TXU0102DCTR`** | `C5217871` (`1,413` stock) | `2-bit` push-pull `1.8 V -> 3.3 V` translator (`VSSOP-8`, `0.90 mm` -> front-mounted) for `MODEM_RI_N` & `MODEM_STATUS` (`OE` -> `U3 VDD_EXT` w/ `10 kΩ` PD). |
| `Q3`, `Q4` | **`2N7002KN`** | `C49009905` (`14,547` stock) | `DFN1006-3L` (`1.0 × 0.6 × 0.50 mm`) low-side drivers for `U3 PWRKEY` (`U26 P0.2`, `100 kΩ` PD) & `U3 RESET_N` (`U15 P0.6`). |
| `J8`, `D_SIM_TVS` | **`XUNPU SMN-305-ARP7`** (`C720512`) + **`SMF05CT1G`** (`C126996`) | LCSC in stock | `S2 Rev A` internal hinged nano-SIM socket (`13.0 × 14.1 × 1.40 mm`, rear-mounted) with **`USIM_DET`** switch (`R52` `100 kΩ` PU to `+1V8_CELL` -> **`U3 Pin 79`**), `R53–R55` `22 Ω` series, `C_SIM1` `100 nF` + `C_SIM2` `22 pF`, and `SMF05CT1G` ESD array. (`U4` `MFF2` removed.) |
| `J3`, `B2` | **Hirose `U.FL-R-SMT-1(10)`** (`C88373`) + **`Taoglas FXUB16.07.0150AQ`** | `48,001` LCSC / Mouser `73` (`~$2.75`) | **Rev A + G1 Wideband LTE+GNSS Antenna Path:** `J3` is SMT-populated on the rear PCB; `B2` (`90.4 × 15.0 × 0.24 mm` wideband `617–6000 MHz` FPC + `150 mm` I-PEX MHF1 coax) snaps into `J3` and folds along the left+rear inner shell (`0.0 mm` overlap over `DISP1` shield; LCSC zero-wrap fallback `ZIISOR TX4G-FPC-4015` `C454896`). |
| `U31` | **Infineon `BGS12P2L6E6327`** RF SPDT | `C3312945` (`3,830` stock, `$0.37`) | `XFDFN-6 0.70 × 1.10 × 0.31 mm`, `+37 dBm` max RF power, `0.20–0.25 dB` IL, `40–54 dB` `RF1↔RF2` isolation (`CTRL` = `U26 P0.6` `RF_SW_GNSS` + `R68` `10 kΩ` PD + `C93` `1 nF`). `J3 -> C76 100 pF -> U31.5 RFIN`; `U31.3 RF1 (CTRL=0) -> C52 33 pF -> L4 0R -> U3.35`; `U31.1 RF2 (CTRL=1) -> C77 100 pF -> F1` (`-17 dBm` max leakage at `+23 dBm` LTE TX). |
| `U28` | **`TPS22916BYFPR`** | `C2150095` (`11,620` stock) | `DSBGA-4` (`0.7 × 0.7 × 0.50 mm`) load switch gating `+3V3_GNSS` (`U15 P0.7` `GNSS_PWR_EN` + `R64` `100 kΩ` PD -> `< 1 µA` standby). |
| `U29`, `Y2`, `Y3` | **`AT6558R-5N32`** (`C500608`) + **`1XXD26000MAA`** (`C135223`) + **`Q13FC13500004`** (`C32346`) | `5,479` / `15,159` / `314.8k` stock | `5.0 × 5.0 × 0.90 mm` QFN-40 multi-constellation GNSS (`GPS+BDS+GLONASS`) + `26 MHz` TCXO + `32.768 kHz` RTC crystal (`UART2` `GPIO2`/`GPIO18` via `22 Ω` `R65/R66`, `1PPS` `U15 P1.1`, `RST_N` `U26 P0.3` w/ `R67` `10 kΩ` PU to `+3V3_GNSS`). |
| `F1`, `U30` | **`TA0757A`** (`C498204`) + **`MAX2659ELT+T`** (`C28043`) | `2,180` / `13,987` stock | `1575.42 MHz` SAW (`+15 dBm` max, behind `U31 RF2`) -> `C78 470 pF` + `L7 6.8 nH` -> `MAX2659ELT+T` LNA (`+20.5 dB` gain) -> `C79 100 pF` + `L8 6.2 nH` -> `U29.40 RF_IN`. |
| `ANT2` | **Johanson `2450AT42A100E`** | `C2917719` (`1,401` stock) | `5.0 × 2.0 × 1.1 mm` `2.4 GHz` Wi-Fi/BLE ceramic antenna in the **Bottom-Right keepout (`X = 45.3..52.0, Y = 2.0..14.0`, `80.4 mm²`)** (`0.0 mm` overlap with `DISP1` shield, `>= 34 mm` from `B2` feed, `>= 13.8 mm` from `J1`), fed from `U1 LNA_IN` via `~6 mm` `50 Ω` CPWG + `CLC` match (`2 × 1.8 pF` `C1553` + `2.4 nH` `C22727`). |

---

## 5. Direct `OV5640-FF` / `OV2640` Camera (`CAM1`), Audio, Sensors & NFC (`-FP1`)

- **Fingerprint (`-FP1`) & Standalone GNSS (`+G1`):** Top-edge `FP1` / `J7` / `Q5` / `Q6` / `SPI3_HOST` removed in Rev A; freed pins (`GPIO2/18`, `U15 P0.7`, `U15 P1.1`, `U26 P0.3`) now drive the **`G1` `AT6558R-5N32` GNSS subsystem** (`+ U26 P0.6` for `U31` RF SPDT), keeping `GPIO45` `R56` `10 kΩ` PD strap intact.
- **Direct 8-Bit DVP Camera (`CAM1`, `J6`, `U18`, `U21`, `U27` — Zero `HX6538-A` / Zero WLCSP):**
  - Replaces `U16` (`HX6538-A` WLCSP65 `0.4 mm` BGA, `0` LCSC stock), `U19` (`W25Q16`), `Y2` (`24 MHz`), and `U20` (`1.8 V` LDO) with a standard **`OV5640-FF` (`5 MP`) / `OV2640` 24-pin `0.5 mm` DVP flex module (`8.5 × 8.5 × 4.0 mm`)** plugged into rear-mounted **`J6` (`FPC-05F-24PH15`, `C2856821`, `844` stock, `1.50 mm` H, bottom-contact)**.
  - **Exact 24-pin `J6` (`SCH_ESP32-S3-EYE-MB V2.2` `J4` compatible):** Pin 1 `NC`, 2 `GND`, 3 `SDA` (`U25 SD1`), 4 `AVDD` (`2.8 V` via `U21 RT9013-28GB`), 5 `SCL` (`U25 SC1`), 6 `RESET#` (`U26 P0.5` + `10 kΩ` PU to `+3V3_CAM`), 7 `VSYNC` (`GPIO37`), 8 `PWDN` (`U26 P0.4` + `10 kΩ` PD), 9 `HREF` (`GPIO44`), 10 `DVDD` (`1.5 V` for `OV5640-FF` / `1.2 V` for `OV2640` via `U27 XC6206P152MR` / `XC6206P122MR`, `C2827649`, fed from `+3V3_CAM`), 11 `DOVDD` (`+3V3_CAM` from `U18 TPS22916BYFPR`), 12 `Y9/D7` (`GPIO46` + `10 kΩ` PD), 13 `XCLK` (`GPIO48`), 14 `Y8/D6` (`GPIO36`), 15 `GND`, 16 `Y7/D5` (`GPIO35`), 17 `PCLK` (`GPIO47`), 18 `Y6/D4` (`GPIO34`), 19 `Y2/D0` (`GPIO3`), 20 `Y5/D3` (`GPIO33`), 21 `Y3/D1` (`GPIO10`), 22 `Y4/D2` (`GPIO12`), 23–24 `NC`.
  - **`I2C0` Back-Power Isolation:** `CAM1` `SCCB` (`0x3C` `OV5640-FF` / `0x30` `OV2640`) sits behind **`U25` `Ch1` (`SD1/SC1`)** with `4.7 kΩ` pull-ups to switched **`+3V3_CAM`** (never always-on `+3V3`). When `CAM_PWR_EN = 0`, `U25` `Ch1` is open and `+3V3_CAM = 0 V`, preventing unpowered camera ESD diodes from clamping `I2C0`.
- **Audio (`MK1`, `U9`, `SPK1`, `Q1`):** `ICS-43434` (`C5656610`, `5,812` stock, `3.5×2.65×0.98 mm` I2S mic) hardware-cut by rear `Q1` (`AO3401A`) via `SW3` `LIVE` pole; `MAX98357AETE+T` (`C910544`, `31,730` stock, `3×3×0.8 mm`) driving **`SPK1` `Dragonstate HDK-150806ZA-1P` (`C19725765`, `46` stock, `15.0 × 8.0 × 2.5/2.9 mm`, `6 Ω`, `0.7 W`, `IP67` spring-contact)** in its PCB cutout (`Same Sky CMS-150803-088S-X8` `C20181964` drop-in `8 Ω` alt).
- **Sensors, Haptics & Camera/Touch `I2C0` Isolation (`U10`, `U11`, `U12`, `U25`, `U26`, `M1`):**
  - `U10`: **Bosch `BMI270`** (`C2836813`, `24,134` stock, `2.5 × 3.0 × 0.80 mm`, `I2C0` `0x68`, `INT1 -> GPIO13` WoM, drives motion-hold auto-lock & wake).
  - **`U25` (`TCA9548APWR`, `0x70`) + `U12` + `M1`:** Because **`U25` (`C130026`, `14,733` stock, rear-mounted)** is a passive pass-FET bus switch (all channels OFF at POR), it isolates all three switched devices onto disjoint downstream channels: **`U12` (`0x5A` `DRV2605LDGST` `C425927`) on `Ch0` (`SD0/SC0`)**, **`CAM1` `SCCB` (`0x3C` / `0x30`) on `Ch1` (`SD1/SC1`, `4.7 kΩ` PU to `+3V3_CAM`)**, and **`TP1` (`FT3168 0x38` / `CST820 0x15`) on `Ch2` (`SD2/SC2`, `2 × 4.7 kΩ` `C25900` PU to `+3V3_DISP`)** — eliminating `0x5A` pass-FET ACK collisions and unpowered camera clamping with zero address conflicts across `U15 (0x20)`, `U26 (0x21)`, `U6 (0x36)`, `U11 (0x53/57)`, `U10 (0x68)`, and `U25 (0x70)`. `U12` drives `M1` (`C0820B006F`, `C2894728`, `8.0 × 2.0 mm` adhesive coin ERM).
  - `U11`: **`ST25DV04KC-JF6L3`** (`C5267457`, `3,641` stock, `WLCSP-10 1.5 × 1.6 × 0.55 mm`, `I2C0` `0x53/0x57`) + `~20 × 32 mm` rear perimeter coil over the Bottom-Left `BT1` zone backed by a `0.15 mm` MnZn ferrite absorber sheet (`>= 15 mm` clear of `B2`).
- **Edge Switches (`SW1–SW4`, rear-mounted at perimeter edges):** `K2-1107ST-A4DW-06` (`C118141`) for `SW4 POWER` (**dedicated native RTC wake `GPIO1`**, `10 kΩ` PU), `SW1 TALK` (`U26 P0.0`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), `SW2 SNAP` (`U26 P0.1`, `10 kΩ` PU -> `U26 INT# -> GPIO11` wake), and `SW3` `K3-1311S-F1` (`C2911497`, `1.40 mm` H) 3-pos privacy slider (`LOCK` -> `U15 P1.4` / `LIVE` -> `Q1` gate / `MIC-OFF` -> `U15 P1.5`).

---

## 6. Power Tree & Sleep Current Budget (`~420–450 mAh` cell)

- `U5` **`BQ24074RGTR`** (`C54313`, `6,586` stock, `3×3×0.9 mm`, `500 mA` charge, `CHG# -> U15 P0.3`).
- `U6` **`MAX17048G+T10`** (`C2682616`, `49,014` stock, `2×2×0.8 mm`, `I2C0` `0x36`).
- `U7` **`TPS63020DSJR`** (`C15483`, `9,571` stock, `3×4×1.00 mm`) + **`L1` `YSMC0320H-1R5MB`** (`C41405950`, `5,420` stock, `1.5 µH`, `5.8 A Irms / 6.5 A Isat`, `19 mΩ`, `3.0 × 3.0 × 2.00 mm` rear-mounted) -> `3.3 V` always-on buck-boost (`25 µA` PSM `Iq`).
- `U8` **`TPS63020DSJR`** (`C15483`) + **`L2` `YSMC0320H-1R5MB`** (`C41405950`) -> dedicated **`3.8 V` modem buck-boost (`EN = U15 P0.4 MODEM_EN`, `0.1 µA` sleep)** -> `U13` **`TPS22965DSGR`** (`C122837`, `4 A` / `6 A` peak load switch, `VBIAS=+3V3`, `CT=1 nF`) -> **`CBULK` (`5 × TAJB107K006RNJ`, `C16133`, `500 µF` total, `2.1 mm` tall)** -> `U3` `VBAT` (handles `EG800Q-NA` `~2.0 A` TX bursts cleanly).
- **Deep sleep (`Pocket LOCK` / cellular off):** `U7` (`27.8 µA`) + `U6` (`3 µA`) + `U10` (`3.5 µA` `BMI270` low-power accel) + `U15` + `U26` (`2 × 2 µA` = `4 µA`) + `U25` (`2 µA` `TCA9548APWR`) + `U1` + `U_PSRAM` (`~16 µA`) + `U5` (`6.5 µA`) + shutdown rails (`U8` `0.1`, `U9` `0.6`, `U13`/`U18`/`U24` `< 0.3`, `U17`/`U23` `0.5`) = **`~64 µA`** (`~247 days` theoretical shelf on `380 mAh`; `~2–4 mA` LTE Cat-1 bis eDRX/PSM standby away from Wi-Fi).

---

## 7. Conflict-Free `ESP32-S3FN8` GPIO & Dual-Expander (`U15` + `U26`) Map

### 7.1 Native GPIOs (`38` usable `3.3 V` GPIOs: `GPIO0–21` + `GPIO33–48`; `SPICS1` `GPIO26` & `GPIO27–32` wired to `U_PSRAM` + internal Flash)

| GPIO | Net | Peripheral | Dir | Wake / Strapping Note |
|---|---|---|---|---|
| `GPIO0` | `BOOT_PAD` | Recovery pad | In | Strapping (`Boot`): internal PU = `1` |
| `GPIO1` | `SW4_PWR_N` | `SW4` POWER | In | **Dedicated native RTC wake**, `10 kΩ` PU |
| `GPIO2` | `GNSS_RXD` | `UART2` RX <- `U29` `AT6558R-5N32` TXD (`22 Ω` `R65`) | In | Freed `FP1` pin; set Hi-Z when `+3V3_GNSS` off |
| `GPIO3` | `CAM_D0` | `J6` `CAM1` Y2 | In | JTAG strap (`1` floating / `CAM1` off at boot) |
| `GPIO4` | `OLED_D0` | `DISP1` QSPI SIO0 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO5` | `OLED_D1` | `DISP1` QSPI SIO1 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO6` | `OLED_D2` | `DISP1` QSPI SIO2 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO7` | `OLED_D3` | `DISP1` QSPI SIO3 (`SPI2`) | I/O | Dedicated `SPI2_HOST` |
| `GPIO8` | `OLED_CS_N` | `DISP1` QSPI CS (`SPI2`) | Out | `10 kΩ` PU |
| `GPIO9` | `OLED_SCLK` | `DISP1` QSPI CLK (`SPI2`) | Out | Dedicated `SPI2_HOST` |
| `GPIO10` | `CAM_D1` | `J6` `CAM1` Y3 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO11` | `EXP_INT_N` | Wired-OR `U15 INT#` + `U26 INT#` | In | **RTC wake**, `10 kΩ` PU (open-drain INTs) |
| `GPIO12` | `CAM_D2` | `J6` `CAM1` Y4 (`LCD_CAM`) | In | DVP 8-bit data |
| `GPIO13` | `IMU_INT1` | `U10` `BMI270` `INT1` | In | **RTC wake** (WoM) |
| `GPIO14` | `I2C_SCL` | Shared `I2C0` (`400 kHz`) | Out | `4.7 kΩ` PU (`U15 0x20`, `U26 0x21`, `U6 0x36`, `U11 0x53/57`, `U10 0x68`, `U25 0x70 -> Ch0 U12 0x5A / Ch1 CAM1 0x3C|0x30 / Ch2 TP1 0x38|0x15`) |
| `GPIO15` | `I2C_SDA` | Shared `I2C0` (`400 kHz`) | I/O | `4.7 kΩ` PU |
| `GPIO16` | `MODEM_TX` | `UART1` TX -> `U17` -> `U3` | Out | 2-wire `UART1` (`3.3 V` side) |
| `GPIO17` | `MODEM_RX` | `UART1` RX <- `U17` <- `U3` | In | 2-wire `UART1` (`3.3 V` side) |
| `GPIO18` | `GNSS_TXD` | `UART2` TX -> `U29` `AT6558R-5N32` RXD (`22 Ω` `R66`) | Out | Freed `FP1` pin; set Hi-Z when `+3V3_GNSS` off |
| `GPIO19` | `USB_D_N` | `J1` USB-C `D-` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO20` | `USB_D_P` | `J1` USB-C `D+` | USB | Native USB-Serial/JTAG + OTG |
| `GPIO21` | `EMMC_CLK` | `U_EMMC` 1-bit `SDMMC` CLK | Out | `40 MHz` (`5 MB/s`) |
| `GPIO33` | `CAM_D3` | `J6` `CAM1` Y5 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO34` | `CAM_D4` | `J6` `CAM1` Y6 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO35` | `CAM_D5` | `J6` `CAM1` Y7 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO36` | `CAM_D6` | `J6` `CAM1` Y8 (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO37` | `CAM_VSYNC` | `J6` `CAM1` VSYNC (`LCD_CAM`) | In | Freed by Quad PSRAM (`3.3 V`) |
| `GPIO38` | `EMMC_CMD` | `U_EMMC` 1-bit `SDMMC` CMD | I/O | `10 kΩ` PU |
| `GPIO39` | `EMMC_D0` | `U_EMMC` 1-bit `SDMMC` D0 | I/O | `10 kΩ` PU |
| `GPIO40` | `I2S_BCLK` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO41` | `I2S_WS` | `I2S0` (`MK1` + `U9`) | Out | Full-duplex `I2S0` |
| `GPIO42` | `I2S_DIN` | `I2S0` <- `MK1` (`ICS-43434`) | In | `10 kΩ` PD |
| `GPIO43` | `I2S_DOUT` | `I2S0` -> `U9` (`MAX98357A`) | Out | Reclaimed `U0TXD` (USB-JTAG console used) |
| `GPIO44` | `CAM_HREF` | `J6` `CAM1` HREF (`LCD_CAM`) | In | Reclaimed `U0RXD` |
| `GPIO45` | `SPARE_GPIO45` | Spare (`-FP1`) | — | Strapping (`VDD_SPI = 3.3 V`): `R56` `10 kΩ` PD |
| `GPIO46` | `CAM_D7` | `J6` `CAM1` Y9 (`LCD_CAM`) | In | Strapping (`Boot`): `10 kΩ` PD (`CAM1` off at boot -> `0`) |
| `GPIO47` | `CAM_PCLK` | `J6` `CAM1` PCLK (`LCD_CAM`) | In | `3.3 V` on `ESP32-S3FN8` |
| `GPIO48` | `CAM_XCLK` | `J6` `CAM1` XCLK (`LEDC 20 MHz`) | Out | `3.3 V` on `ESP32-S3FN8` |

*(SPI0/SPI1 PSRAM & Flash bus: `GPIO26/SPICS1` -> `U_PSRAM /CE` w/ `10 kΩ` PU to `VDD_SPI`; `GPIO27/SPIHD` -> `SIO3`; `GPIO28/SPIWP` -> `SIO2`; `GPIO29/SPICS0` -> internal `8 MB` Flash; `GPIO30/SPICLK` -> `SCLK`; `GPIO31/SPIQ` -> `SIO1`; `GPIO32/SPID` -> `SIO0`.)*

### 7.2 `U15` (`PCA9535AHF,128`, I2C `0x20`) & `U26` (`PCA9535AHF,128`, I2C `0x21`) Expander Maps

| Expander Pin | Net | Dir | Function | Safe Sleep State |
|---|---|---|---|---|
| `U15 P0.0` | `LCD_RST_N` | Out | `DISP1` `SH8601`/`CO5300` `RESET#` | `0` when `U24` off |
| `U15 P0.1` | `TP_RST_N` | Out | `TP1` `FT3168`/`CST820` `RESET#` | `0` when `U24` off |
| `U15 P0.2` | `CAM_PWR_EN` | Out | `U18`/`U21`/`U27` camera rails (`+3V3_CAM`, `2.8 V`, `1.5/1.2 V`) | `0` (`100 kΩ` PD) |
| `U15 P0.3` | `CHG_STAT_N` | In | `U5` (`BQ24074`) `CHG#` | `100 kΩ` PU |
| `U15 P0.4` | `MODEM_EN` | Out | `U8` (`TPS63020`) `EN` + `U13` `ON` | `0` (`100 kΩ` PD) |
| `U15 P0.5` | `DISP_PWR_EN` | Out | `U24` (`TPS22916`) `DISP1` `3.3 V` gate | `0` (`100 kΩ` PD -> `<0.5 µA`) |
| `U15 P0.6` | `MODEM_RST_CTL` | Out | `Q4` -> `U3 RESET_N` | `0` (`100 kΩ` PD) |
| `U15 P0.7` | `GNSS_PWR_EN` | Out | `U28` (`TPS22916BYFPR`) `+3V3_GNSS` gate (`G1`) | `0` (`100 kΩ` `R64` PD -> `<1 µA`) |
| `U15 P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` PD) |
| `U15 P1.1` | `GNSS_1PPS` | In | `U29` `AT6558R-5N32` `1PPS` (`G1`) | Floating/Hi-Z when `+3V3_GNSS` off |
| `U15 P1.2` | `LCD_TE` | In | `DISP1` `DO0180FMST08` `LCD_TE` (`J4` Pin 2) | Tearing-effect sync |
| `U15 P1.3` | `TP_INT_N` | In | `TP1` `FT3168`/`CST820` `INT#` | `100 kΩ` PU -> `EXP_INT_N` |
| `U15 P1.4` | `SW3_LOCK_N` | In | `SW3` pos 1 (`LOCK`) | `100 kΩ` PU |
| `U15 P1.5` | `SW3_MICOFF_N` | In | `SW3` pos 3 (`MIC-OFF`) | `100 kΩ` PU |
| `U15 P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U23`) | `EXP_INT_N` on eDRX wake |
| `U15 P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U23`) | Dedicated boot/ready indicator |
| **`U26 P0.0`** | `SW1_TALK_N` | In | `SW1` TALK button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.1`** | `SW2_SNAP_N` | In | `SW2` SNAP button | `10 kΩ` PU -> `U26 INT# -> EXP_INT_N` |
| **`U26 P0.2`** | `MODEM_PWRKEY_CTL` | Out | `Q3` -> `U3 PWRKEY` | `0` (`100 kΩ` PD) |
| **`U26 P0.3`** | `GNSS_RST_N` | Out | `U29` `AT6558R-5N32` `nRST` (`10 kΩ` `R67` PU to `+3V3_GNSS`) | `0` (`+3V3_GNSS` off) |
| **`U26 P0.4`** | `CAM_PWDN` | Out | `J6` `CAM1` `PWDN` (`0=Norm, 1=Sleep`) | `0` (`10 kΩ` PD) |
| **`U26 P0.5`** | `CAM_RST_N` | Out | `J6` `CAM1` `RESET#` (`0=Reset, 1=Norm`) | `0` (`10 kΩ` PD) |
| **`U26 P0.6`** | `RF_SW_GNSS` | Out | `U31` `BGS12P2L6E6327` `CTRL` (`0=LTE RF1, 1=GNSS RF2`) | `0` (`10 kΩ` `R68` PD -> `LTE RF1`) |
| **`U26 P0.7..P1.7`** | `U26_SPARE` | — | `9` spare expander pins (`A2=0,A1=0,A0=1` -> `0x21`) | Unconnected |

### 7.3 Complete `I2C0` Bus Address Map (`0` Conflicts)

| 7-bit Addr | Device | Bus Segment | Notes |
|---|---|---|---|
| `0x20` | `U15` (`PCA9535AHF,128` #1) | Direct `I2C0` | `A2=0, A1=0, A0=0`; `INT#` wired-OR to `GPIO11` |
| `0x21` | `U26` (`PCA9535AHF,128` #2) | Direct `I2C0` | `A2=0, A1=0, A0=1`; `INT#` wired-OR to `GPIO11` |
| `0x36` | `U6` (`MAX17048G+T10`) | Direct `I2C0` | Fuel gauge |
| `0x53` / `0x57` | `U11` (`ST25DV04KC`) | Direct `I2C0` | NFC user memory / system config |
| `0x68` | `U10` (`BMI270`) | Direct `I2C0` | 6-axis IMU (`SDO=GND`) |
| `0x70` | `U25` (`TCA9548APWR`) | Direct `I2C0` | `A2=0, A1=0, A0=0`; all channels OFF at POR |
| `0x5A` (Mux Ch0) | `U12` (`DRV2605LDGST`) | `U25` `SD0/SC0` | `4.7 kΩ` PU to `+3V3`; isolated on Ch0 |
| `0x3C` / `0x30` (Mux Ch1) | `J6` (`OV5640-FF` / `OV2640` `SCCB`) | `U25` `SD1/SC1` | `4.7 kΩ` PU to `+3V3_CAM`; isolated when `CAM_PWR_EN=0` |
| `0x38` / `0x15` (Mux Ch2) | `TP1` (`FT3168` V1 / `CST820` V2) | `U25` `SD2/SC2` | `2 × 4.7 kΩ` (`C25900`) PU to `+3V3_DISP`; isolated on Ch2 |
