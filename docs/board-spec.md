# Flat Muse device — board spec v5 (ESP32-S3-N16R8 + FreeInk + Muse Gadget SDK)

_Derived from `docs/design-notes.md` (v15–v18). This is the buildable hardware specification that KiCad schematic capture, layout, PCBWay turnkey RFQ, and `firmware/` (`docs/firmware-architecture.md`) start from. Supersedes v4 in full._

**v5 changes (Dec 6, v18 — resolving all 12 Step-1/task-4111 P0–P2 blockers & aligning with `facebookincubator/muse-gadget-sdk`):**
1. **Display power & front-light fixed (§3):** Deleted `U2` (`TPS65185RGZR` — wrong IC class for `UC8253`), replaced with GoodDisplay's `DESPI-C02` / `GDEY037T03-FT21` discrete boost stage (`L_EPD`, `Q2`, `D1–D3`, `R_RESE`). Verified `FT21` has **3 FPCs** (`J2` 24-pin EPD, `J5` 6-pin Touch, **`J9`** 6-pin Frontlight `1×9` parallel LEDs at `2.8 V typ` / `2.8–3.3 V`, `<= 60 mA`). Replaced `U14` (`AL5809`, `>= 5.3 V` dropout) with a `3.3 V`-referenced **`LMV321IDBVR` + `AO3400A` low-dropout PWM constant-current sink** (`Q_FL`, `R_FL_SENSE`) fed from `VSYS`.
2. **Core compute & RF fixed (§2, §4):** Upgraded `U1` to **`ESP32-S3-WROOM-1U-N16R8`** (`16 MB` flash for `partitions_muse.csv` + `8 MB` octal PSRAM + U.FL, `19.2 × 18.0 × 3.2 mm`) + `ANT2` (`Taoglas FXP73.07.0100A`, `47 × 7 × 0.1 mm`). Replaced oversized `FXUB65` (`67 × 58 mm`) with **`ANT1` `Taoglas FXP14.07.0100A`** (`70 × 20 × 0.2 mm`, routed along the `99 mm` left inner sidewall/corner). Locked prototype carrier frame (§10) to **FR4/G10 or non-conductive PEEK/nylon (no aluminum near `U1`/`ANT1`/`ANT2`/`U11`)**.
3. **GPIO deficit solved (§4a, §9):** Replaced 14-pin DVP `OV5640` with **`U16` (`Himax WiseEye2 HX6538-A`) + `U19` (`W25Q16JVSSIQ`) + `CAM1` (`OV5647`/`OV5640` MIPI CSI-2 flex)** matching `muse-gadget-sdk`'s native `camera_sscma.c` (`12 MHz` SPI on shared `SPI2`) + **`U15` (`PCA9535PW,118` 16-bit I2C GPIO expander)** + **`SDSPI` on shared `SPI2`** (`reterminal_sticky` pattern). Result: **28 native GPIOs used + 2 USB + 1 spare**, zero strapping conflicts.
4. **3.4 mm packing & fingerprint fixed (§1, §4b, §5):** Partitioned the `53 × 92.99 mm` plane into **upper electronics bay (`53 × 49 mm`)** + **lower battery bay (`48 × 44 × 3.4 mm`, `~650–750 mAh` standard cell)**. Replaced `15.5 mm`-tall `R503` with **`FP1` Grow `R502-A`** (`Ø 22.0 × 4.2 mm` max including `SH1.0-6P` on `J7`, `2 µA` `3.3VT` standby, power-gated via `U15`/`Q5`/`Q6`), seated in a rear-wall pocket clear of `BT1` (`~6.4 mm` device thickness; bare FPC `<= 2.6 mm` option retains `~6.1 mm`).
5. **Power, level shifting & BOM sync fixed (§4, §5, §6, §7):** Replaced `U8` (`TPS62130` dropout below `3.8 V`) and OOS `U7` (`TPS62840DLCR`) with **`TPS63020DSJR` buck-boost** (`C15483`, 10.6k stock) + **`U13` (`TPS22965DSGR`, `4 A` load switch)** + **`CBULK` (`5 × 100 µF` `2.1 mm` tantalum `TAJB107K006RNJ`)** + **`U17` (`TXS0108EPWR` `1.8 V <-> 3.3 V` level translator for `SIM7080G`)**. Fixed `J5` RefDes collision (`J5`=Touch, `J6`=Camera, `J7`=FP1, **`J8`=nano-SIM**, **`J9`=Frontlight**). Swapped EOL/OOS parts (`MK1` -> active `SPH0690LM4H-1` with `ICS-43434` LCSC alt; `U12` -> stocked `DRV2605LDGST`).

## 1. Mechanical envelope & plane partition

- Overall finished envelope: **≈ 59.0 × 99.0 × 6.4 mm** (`6.1 mm` with `<= 2.6 mm` bare-FPC fingerprint variant), portrait, uniform slab.
- Architecture (v14/v18): **one ~3.4 mm finished plane** covers `53.0 × 92.99 mm` behind the `GDEY037T03-FT21` front laminate (`+ ~3 mm` CNC frame border per side = `59 × 99 mm`).
- **Two non-overlapping plane bays (`53.0 × 92.99 mm` inside frame):**
  - **Upper Electronics Bay (`53.0 × 49.0 mm` = `2,597 mm²`):** Holds `U1` (`19.2 × 18.0 mm`), `U3` (`17.6 × 15.7 mm`), `U16` (`8.0 × 12.0 mm` QFN88 or `2.3 × 5.6 mm` WLCSP65), `CAM1` (`8.5 × 8.5 mm` top-right corner lens through-cutout), `U15` (`7.8 × 6.4 mm`), `U17` (`6.5 × 4.4 mm`), `J4` (`14.5 × 14.7 mm`), `J8` (`~13 × 13 mm`), `SPK1` (`15 × 11 mm` acoustic cavity), `FP1` (`Ø 22.0 × 4.2 mm` rear-face upper-center disc, recessed into the rear wall pocket so it never shares XY with `BT1`), and `U5–U14, U18, U19, J2, J3, J5–J7, J9`.
  - **Lower Battery Bay (`48.0 × 44.0 × 3.4 mm` = `2,112 mm²` active bay, `0.4 mm` swell allowance):** Holds `BT1` (`~650–750 mAh` sheet LiPo, `344448`-class), with **`J1` USB-C** seated in a `1.6 mm`-thick step-milled bottom-edge PCB tongue/notch (`~9 × 7 mm`) centered at the bottom edge.
- **Z-stack budget:**
  - Battery zone: `2.125 mm` (`FT21`) + `0.2 mm` Kapton barrier + `3.4 mm` (`BT1` in bay + `0.4 mm` swell space into rear recess) + `0.6 mm` rear wall = **`6.3–6.4 mm`**.
  - Fingerprint pocket (upper-center electronics zone, no `BT1` underneath): `2.125 mm` (`FT21`) + `0.15 mm` Kapton + `4.2 mm` (`R502-A` protruding flush to rear wall outer plane) = **`~6.4 mm`** (drops to `~6.1 mm` if using a `<= 2.6 mm` bare-FPC module).
  - Plane floor is set by `U1` (`3.2 ± 0.15 mm`), `J1` mid-mount (`~3.26 mm`), and `BT1` (`3.4 mm`).

## 2. Core compute

| Ref | Part | Notes |
|---|---|---|
| `U1` | **ESP32-S3-WROOM-1U-N16R8** (`C3013946`) | **16 MB QSPI flash + 8 MB Octal PSRAM + U.FL**, `19.2 × 18.0 × 3.2 mm`. `16 MB` flash supports `muse-gadget-sdk` `partitions_muse.csv` (dual `4 MB` OTA + `apps` + `files` + `mg_queue`); `8 MB` (`partitions_muse_8mb.csv`) omits LittleFS/queue. Fallback: `ESP32-S3-WROOM-1-N16R8` (`C2913202`). |
| `ANT2` | **Taoglas `FXP73.07.0100A`** | `2.4 GHz` Wi-Fi/BLE flex PCB antenna (`47 × 7 × 0.1 mm`, `100 mm Ø1.13` coax, `I-PEX MHF I / U.FL`). Mounts along top inner non-metallic frame bezel (`>= 10 mm` from display metal back and `U3`/`ANT1`), plugged directly into `U1` U.FL. |
| `Y1` | *(inside `U1`)* | 40 MHz crystal inside `ESP32-S3-WROOM-1U-N16R8`. |
| `J1` | **Hanbo `MC-109-C16-EP16`** (`C22374573`) | USB-C 16-pin mid-mount receptacle (`D+/D-` -> `GPIO19/20` via `ESD_USB`, `CC1/CC2` `5.1 kΩ` pull-downs, `VBUS` -> `U5`). Bottom-edge notch uses a `1.6 mm` local PCB shelf/tongue step-milled from the `3.4 mm` carrier plane. |
| `ESD_USB` | **`USBLC6-2SC6`** (`C7519`) | USB 2.0 `D+/D-` & `VBUS` low-capacitance ESD protection (`SOT-23-6`). |

## 3. Display, touch & front light (e-ink)

Primary datasheet: GoodDisplay `GDEY037T03-FT21` Rev 1.0 (`2024/12/25`) & `ESP32-FTS02` Rev 1.0 (`2025/09/02`).

| Ref | Part | Notes |
|---|---|---|
| `EPD1` | **GoodDisplay `GDEY037T03-FT21`** | `3.7"` `240×416` (`416×240` landscape in FreeInk `Uc8253MurphyDriver`) monochrome EPD + factory-laminated `FT6336U` touch + 9-LED front light (`53.0 × 92.99 × 2.125 mm`, `16.66 g`). **Has 3 FPC tails:** 24-pin EPD (`0.5 mm`), 6-pin Touch (`0.5 mm`), 6-pin Frontlight (`0.5 mm`). |
| `TP1` | **`FT6336U`** *(inside `EPD1`)* | I2C address `0x38`, `2.8–3.6 V` (`4.32 mA` active). Shares `I2C0` (`400 kHz`); `TP_INT_N` -> `GPIO6`; `TP_RST_N` -> `U15 P0.1`. |
| `J2` | **Hirose `FH12-24S-0.5SH(55)`** (`C202112`) | 24-pin `0.5 mm` flip-lock bottom-contact FPC for `EPD1` (`UC8253` SPI 4-wire via `BS1=GND`). |
| `J5` | **`AFC01-S06FCC-00`** (`C262262`) / `FH12-6S-0.5SH(55)` | 6-pin `0.5 mm` flip-lock bottom-contact FPC for `TP1` (`FT6336U`: `1=GND, 2=VDD, 3=RST, 4=INT, 5=SDA, 6=SCL`). |
| `J9` | **`AFC01-S06FCC-00`** (`C262262`) / `FH12-6S-0.5SH(55)` | 6-pin `0.5 mm` flip-lock FPC for `EPD1` Frontlight (`1,2=LED+; 3,4=NC; 5,6=LED-`; verify contact side & reverse-insertion note per `FT21` p.6). |
| `L_EPD` | **Sunlord `SWPA3015S100MT`** (`C45403`) | `10 µH`, `>= 1 A` shielded inductor (`3.0 × 3.0 × 1.5 mm`) for `UC8253` `DESPI-C02` boost stage (**replaces deleted `U2`**). |
| `Q2` | **`AO3400A`** (`C20917`) | `UC8253` boost switch NFET (`GDR` gate, `Si1308EDL` class, `SOT-23`). |
| `D1`, `D2`, `D3` | **`B5819W SL`** (`C8598`, `40 V / 1 A` Schottky) × 3 | `SOD-123` charge-pump / boost rectifiers (`MBR0530` `30 V / 0.5 A` drop-in compatible with higher margin). |
| `R_RESE` | **`0.47 Ω 1% 0603`** | Current-sense resistor on `UC8253` `RESE` (`DESPI-C02` / `FT21` p.35) + `1 MΩ` `GDR` PD + `2 × 4.7 µF/25 V` + `8 × 1 µF/25 V` `0603` X5R/X7R caps. |
| `U14` | **`LMV321IDBVR`** (`C7972`) | Frontlight constant-current op-amp (`SOT-23-5`, powered by `+3V3`; **replaces `AL5809`**). RC-filters `FL_PWM` (`GPIO21`, `25 kHz` LEDC, `100 kΩ` PD) to `0..0.124 V` reference. |
| `Q_FL` | **`AO3400A`** (`C20917`) | Frontlight low-side current-sink NFET (`SOT-23`). `J9 LED+` connects to `VSYS` (`3.5–4.4 V`); `J9 LED-` sinks through `Q_FL` + `R_FL_SENSE`. Zero battery-voltage brightness flicker, `< 150 mV` dropout across the `2.8–3.3 V` FT21 LED string. |
| `R_FL_SENSE` | **`2.2 Ω 1% 0603`** | Sets `I_LED_max = 0.124 V / 2.2 Ω = 56 mA <= 60 mA` rated max for `FT21` 9 parallel LEDs. |

## 4. Cellular

| Ref | Part | Notes |
|---|---|---|
| `U3` | **SIMCom `SIM7080G`** (`C2943992`) | LTE-M / NB-IoT (`LGA-88`, `17.6 × 15.7 × 2.3 mm`). Powered from `U8` (`3.8 V`) via `U13` (`TPS22965DSGR`) + `CBULK`. **Runs `1.8 V` digital I/O (`VDD_EXT`)** — never connect directly to `3.3 V` ESP32 GPIOs. |
| `U17` | **TI `TXS0108EPWR`** (`C17206`) | 8-bit `1.8 V <-> 3.3 V` auto-direction level translator (`TSSOP-20`). Translates `UART1 TX/RX/RTS/CTS`, `RI`, `STATUS`, `DTR`. `VCCA = U3 VDD_EXT (1.8 V)`, `VCCB = +3V3`, `OE` tied to `VDD_EXT` via `10 kΩ` pull-down so all pins go Hi-Z whenever `U3` is powered off (zero back-powering). |
| `Q3`, `Q4` | **`2N7002`** (`C8545`) × 2 | Open-drain low-side drivers for `SIM7080G` `PWRKEY` and `RESET`, driven by `U15 P0.5/P0.6` with `100 kΩ` gate pull-downs. |
| `J8` | **`NANO SIM XG6P H1.35`** (`C7529386`) / `JAE SF72S006VBDR2500` | Hinged / push-push nano-SIM socket (`1.35 mm` height). Primary SIM path for Rev A (`1NCE`/`Hologram`/`Soracom`). |
| `ESD_SIM` | **`ESDA6V1W5`** (`C48677`) | 5-line ESD protection array on `J8` (`SIM_CLK`, `SIM_DATA`, `SIM_RST`, `SIM_VDD`). |
| `U4` | **MFF2 eUICC (Optional / DNP in Rev A)** | `DFN-8 5×6 mm` footprint wired in parallel with `J8` (via `0 Ω` DNI jumpers) for future factory-provisioned carrier eSIM once provider is contracted. |
| `J3` | **Hirose `U.FL-R-SMT-1(10)`** (`C88373`) | Modem RF coaxial receptacle (`50 Ω` CPWG feed + `π`-match footprints). |
| `ANT1` | **Taoglas `FXP14.07.0100A`** | Wideband cellular flex (`70 × 20 × 0.2 mm`, `617–6000 MHz`, `100 mm Ø1.13` coax + `U.FL`, ground-plane independent). Adheres along the **99 mm left inner non-metallic sidewall/corner** (orthogonal to `ANT2`, `>= 10 mm` from `BT1` and metal display back). |

## 4a. Camera (rear only)

| Ref | Part | Notes |
|---|---|---|
| `U16` | **Himax `HX6538-A` (WiseEye2)** | SPI-to-MIPI-CSI vision coprocessor (`WLCSP65 2.3 × 5.6 mm` or `QFN88 8.0 × 12.0 × 0.85 mm`), matching **`muse-gadget-sdk` `esp32/components/camera/camera_sscma.c`** (`12 MHz` SPI on shared `SPI2`, `CS = GPIO16`, `CAM_SYNC = U15 P1.2`, `CAM_RST = U15 P0.3`). Powered only during capture via `U18` (`CAM_PWR_EN = U15 P0.2`). *(Phase 0 bench uses off-the-shelf Seeed Grove Vision AI V2 over SPI; Rev A BOM flags `HX6538-A` as PCBWay turnkey/consigned.)* |
| `U19` | **Winbond `W25Q16JVSSIQ`** (`C131025`) | `16 Mbit` (`2 MB`) QSPI NOR flash (`SOIC-8`) storing `HX6538-A` SSCMA capture/vision firmware. |
| `CAM1` | **`OV5647` / `OV5640` MIPI CSI-2 fixed-focus flex module** | `8.5 × 8.5 mm` lens block sunk into a top-right board cutout looking out the back face (`<= 3.4 mm` total depth); `640×480` JPEG (`<= 150 KB`) for `CONFIG_MUSE_PHOTO_NOTES`. |
| `J6` | **`FH12-24S-0.5SH(55)`** (`C202112`) / 15-pin MIPI FPC | Dedicated camera connector (`RefDes J6`, resolving the `J5` collision). Pin-1 / contact side locked to chosen `CAM1` flex tail at schematic capture. |

## 4b. Fingerprint (rear, v17/v18)

| Ref | Part | Notes |
|---|---|---|
| `FP1` | **Grow `R502-A` ultra-slim capacitive module** | `Ø 19.3 mm` body / `Ø 22.0 mm` flange × **`4.2 mm` max height** (including `SH1.0-6P` rear connector; `R502-A` V1.3.1 manual p.7). Rear face, **upper-center** (inside the electronics bay — zero `BT1` overlap), seated in a rear-wall pocket. `UART2` (`GPIO47/48`, `57600` baud, `3.3 V TTL`). `3.3VT` (Pin 6) stays on `+3V3` (`~2 µA` finger-detect standby, `WAKEUP_N` Pin 5 -> `U15 P1.1` -> `EXP_INT_N`); main `VCC_3.3V` (Pin 1, `20 mA` active) is power-gated via `Q5`/`Q6` (`U15 P0.7` `FP_PWR_EN`, enforcing `>= 2 s` power-off-to-on rule). *(Optional bare-FPC `<= 2.6 mm` variant reduces device slab to `6.1 mm`.)* |
| `J7` | **JST `SM06B-SRSS-TB(LF)(SN)`** (`C160405`) | `SH1.0-6P` SMD right-angle mating receptacle for `FP1` pigtail (`1=VCC_3.3V, 2=GND, 3=TXD, 4=RXD, 5=WAKEUP, 6=3.3VT`). |

## 5. Power tree

| Ref | Part | Notes |
|---|---|---|
| `BT1` | **LiPo pouch cell `~650–750 mAh`, `3.4 × 44 × 48 mm` (`344448`-class)** | Hand-installed into lower milled battery bay (`48 × 44 × 3.4 mm` + `0.4 mm` swell gap) with `JST SH/PH` or solder pads. Realistic energy: `~2.4–2.8 Wh`. |
| `U5` | **TI `BQ24074RGTR`** (`C54313`) | USB-C LiPo charger with dynamic power-path (`VSYS = 3.5–4.4 V`), `500 mA` charge current (`R_ISET`), `CHG#` -> `U15 P1.7`. |
| `U6` | **Maxim `MAX17048G+T10`** (`C2682616`) | I2C ModelGauge fuel gauge (`0x36` on `I2C0`). |
| `U7` | **TI `TPS63020DSJR`** (`C15483`) | Always-on **`3.3 V` buck-boost** (`1.8–5.5 V` Vin, `<= 3 A`, `25 µA` PSM Iq) from `U5 VSYS`. Holds `3.3 V` cleanly across the entire `3.0–4.2 V` battery curve. *(Note: `TPS62840YBGR` `60 nA` buck optional if multi-week idle shelf-life is prioritized over `< 3.4 V` dropout.)* |
| `U8` | **TI `TPS63020DSJR`** (`C15483`) | Dedicated **`3.8 V` buck-boost** (`1.8–5.5 V` Vin -> `3.8 V`, up to `3 A`) from `U5 VSYS`. Eliminates `TPS62130` dropout below `3.8 V` LiPo voltage. |
| `U13` | **TI `TPS22965DSGR`** (`C122837`) | `4 A` (`6 A` peak) ultra-low-`Ron` load switch gating `U8 -> U3 VBAT` (`ON = U15 P0.4 MODEM_EN` with `100 kΩ` pull-down). Hard `0 µA` modem cutoff while Wi-Fi associated or sleeping. |
| `CBULK` | **`5 × TAJB107K006RNJ`** (`C16133`) | `5 × 100 µF 6.3 V` Case B (`2.1 mm` tall) low-ESR tantalum bank (`500 µF` total) at `U3 VBAT` (`2.1 mm` height fits cleanly inside `3.4 mm` plane) + `1 µF / 100 nF / 33 pF` RF decoupling. |
| `U18` | **TI `TPS22918DBVR`** (`C131941`) + camera LDOs (`AP2112K` / `RT9193`) | Camera subsystem rail gate (`CAM_PWR_EN = U15 P0.2`) supplying `3.3 V`, `2.8 V`, `1.8 V`, `1.2 V` to `U16` (`HX6538-A`) and `CAM1` only during capture (`0 µA` in idle/sleep). |
| `Q1`, `Q5` | **`AO3401A`** (`C15127`) × 2 | `Q1` = hardware privacy P-FET cutting `MK1` `VDD` when `SW3 = MIC-OFF` (`100%` hardware-enforced). `Q5` = high-side P-FET gating `FP1` Pin 1 `VCC_3.3V`. |
| `Q6` | **`2N7002`** (`C8545`) | Low-side N-FET inverter driving `Q5` gate from `U15 P0.7` (`FP_PWR_EN`, `100 kΩ` PD). |

## 6. Audio

| Ref | Part | Notes |
|---|---|---|
| `MK1` | **Knowles `SPH0690LM4H-1`** *(active I2S successor; LCSC `ICS-43434` `C5656610` 5.8k stock alt for prototypes)* | Bottom-port I2S MEMS mic (`3.5 × 2.65 × 0.98 mm`), ported through case gasket near top edge. Powered via `Q1` (hardware privacy cut). |
| `U9` | **ADI `MAX98357AETE+T`** (`C910544`) | I2S Class-D mono amp (`3 W / 4 Ω`, `1.5 W / 8 Ω`), shares `I2S0` `BCLK/WS` with `MK1`; `SD_MODE#` gated via `U15 P1.0` (`AMP_SD_N`). |
| `SPK1` | **PUI Audio `AS01508MS-SC11-WP-R`** (`15×11×3.5 mm, 8 Ω`) | Spring-contact micro speaker seated in sealed acoustic corner pocket in the frame/rear wall. |

## 7. Sensors, feedback, expander & storage

| Ref | Part | Notes |
|---|---|---|
| `U15` | **NXP `PCA9535PW,118`** (`C255606`) *(alt: `PCA9555PW,118` `C128392`)* | 16-bit I2C GPIO expander (`0x20` on `I2C0`, `TSSOP-24`), `INT#` -> `GPIO4` (`EXP_INT_N`). Offloads all 16 slow control/status/wake lines (`EPD_RST`, `TP_RST`, `CAM_PWR/RST/SYNC`, `MODEM_EN/PWRKEY/RST/RI/STATUS`, `FP_PWR_EN/WAKEUP`, `AMP_SD`, `SD_CD`, `SW3_0/1`). |
| `U10` | **ST `LSM6DS3TR-C`** (`C967633`) | 6-axis IMU (`0x6A` on `I2C0`); `INT1` -> `GPIO5` (`RTC_GPIO5`) for raise/tap wake. |
| `U11` | **ST `ST25DV04K-IER6T3`** (`C2654816`) | NFC Type 5 tag (`0x53/0x57` on `I2C0`) + PCB/flex loop coil along battery-zone perimeter (outside metal battery shield). |
| `U12` | **TI `DRV2605LDGST`** (`C425927`) *(alt: `DRV2605LTDGSRQ1` `C2150588`)* | Haptic driver (`0x5A` on `I2C0`). |
| `M1` | **Vybronics `VC1027` / `LCM1027`** (`10 × 2.7 mm` ERM) | Coin vibration motor seated in milled pocket, driven by `U12`. |
| `J4` | **Korean Hroparts `TF-01C`** (`C22464497`) | Push-push microSD socket (`14.5 × 14.7 × 1.88 mm`) with card-detect (`SD_CD_N` -> `U15 P1.3`). Wired in **SDSPI mode on shared `SPI2`** (`CS = GPIO15`), matching `muse-gadget-sdk`'s `board_reterminal_sticky.c`. |

## 8. Buttons & switches (edge)

| Ref | Control | Notes |
|---|---|---|
| `SW1` | **TALK** — side-actuated tact (`K2-1107ST-A4DW-06` `C118141`) | Right edge; `GPIO1` (`RTC_GPIO1`, external `10 kΩ` PU). Hold-to-speak + `ext1` wake + Muse Link button confirm. |
| `SW2` | **SNAP** — side-actuated tact (`K2-1107ST-A4DW-06` `C118141`) | Right edge; `GPIO2` (`RTC_GPIO2`, external `10 kΩ` PU). Instant shutter capture (`CONFIG_MUSE_PHOTO_NOTES`) + wake. |
| `SW3` | **Privacy slider** — 3-position SP3T (`K3-1311S-F1` `C2911497`) | Right edge; `LOCK` (`U15 P1.4`), `LIVE`, `MIC-OFF` (`U15 P1.5` + directly drives `Q1` gate in hardware to cut `MK1` power). |
| `SW4` | **POWER** — side-actuated tact (`K2-1107ST-A4DW-06` `C118141`) | Right edge; `GPIO3` (`RTC_GPIO3`, external `10 kΩ` PU — also ensures deterministic `GPIO3` strapping `= 1`). Short-press wake/sleep, long-press power toggle. |

## 9. Complete conflict-free GPIO & expander map

### 9.1 Native `ESP32-S3-WROOM-1U-N16R8` GPIOs (31 usable non-USB + 2 USB)

| GPIO | Net | Peripheral | Dir | RTC Wake | Strapping / Boot Note |
|---|---|---|---|---|---|
| `GPIO0` | `BOOT_PAD` | Recovery test pad (unpopulated SW) | In | Yes | Strapping (Boot): internal PU = `1` (SPI Boot) |
| `GPIO1` | `SW1_TALK_N` | `SW1` TALK button | In | **Yes** | Ext `10 kΩ` PU to `+3V3` |
| `GPIO2` | `SW2_SNAP_N` | `SW2` SNAP button | In | **Yes** | Ext `10 kΩ` PU to `+3V3` |
| `GPIO3` | `SW4_PWR_N` | `SW4` POWER button | In | **Yes** | Strapping (JTAG): ext `10 kΩ` PU keeps `= 1` at boot |
| `GPIO4` | `EXP_INT_N` | `U15` (`PCA9535PW`) `INT#` | In | **Yes** | Ext `10 kΩ` PU; aggregates `FP_WAKEUP_N`, `SW3`, `MODEM_RI_N`, `CAM_SYNC`, `SD_CD_N`, `CHG_STAT_N` |
| `GPIO5` | `IMU_INT1` | `U10` (`LSM6DS3TR-C`) `INT1` | In | **Yes** | Wake-on-motion |
| `GPIO6` | `TP_INT_N` | `TP1` (`FT6336U`) `INT#` | In | **Yes** | Ext `10 kΩ` PU to `+3V3` |
| `GPIO7` | `I2C_SDA` | Shared `I2C0` (`400 kHz`) | I/O | Yes | Ext `4.7 kΩ` PU (`TP1 0x38`, `U6 0x36`, `U10 0x6A`, `U11 0x53/57`, `U12 0x5A`, `U15 0x20`) |
| `GPIO8` | `I2C_SCL` | Shared `I2C0` (`400 kHz`) | Out | Yes | Ext `4.7 kΩ` PU |
| `GPIO9` | `EPD_BUSY` | `EPD1` (`UC8253`) `BUSY#` | In | Yes | Active LOW while panel busy |
| `GPIO10` | `EPD_CS_N` | `SPI2` CS0 -> `EPD1` `CS#` | Out | Yes | Ext `10 kΩ` PU |
| `GPIO11` | `SPI2_MOSI` | Shared `SPI2` (`EPD1` + `J4` SD + `U16` Cam) | Out | Yes | `SPI2_HOST` (`FSPI`) |
| `GPIO12` | `SPI2_SCLK` | Shared `SPI2` (`EPD1` + `J4` SD + `U16` Cam) | Out | Yes | `SPI2_HOST` (`FSPI`) |
| `GPIO13` | `SPI2_MISO` | Shared `SPI2` (`J4` SD + `U16` Cam) | In | Yes | `EPD1` is write-only (`MISO` ignored when `EPD_CS_N=0`) |
| `GPIO14` | `EPD_DC` | `EPD1` `D/C#` | Out | Yes | Command (`0`) / Data (`1`) |
| `GPIO15` | `SD_CS_N` | `SPI2` CS1 -> `J4` microSD `CS#` | Out | Yes | Ext `10 kΩ` PU (SDSPI `20 MHz`) |
| `GPIO16` | `CAM_CS_N` | `SPI2` CS2 -> `U16` `HX6538-A` `SPIS_CS` | Out | Yes | Ext `10 kΩ` PU (SSCMA `12 MHz`) |
| `GPIO17` | `MODEM_TX` | `UART1` TX -> `U17` -> `U3` `RXD` | Out | Yes | `3.3 V` side of `TXS0108EPWR` (`OE = U3 VDD_EXT`) |
| `GPIO18` | `MODEM_RX` | `UART1` RX <- `U17` <- `U3` `TXD` | In | Yes | `3.3 V` side of `TXS0108EPWR` |
| `GPIO19` | `USB_D_N` | `J1` USB-C `D-` | USB | — | Dedicated USB-Serial/JTAG + OTG |
| `GPIO20` | `USB_D_P` | `J1` USB-C `D+` | USB | — | Dedicated USB-Serial/JTAG + OTG |
| `GPIO21` | `FL_PWM` | `U14` Frontlight LEDC PWM (`25 kHz`) | Out | Yes | Ext `100 kΩ` PD keeps LEDs OFF during reset/sleep |
| `GPIO35–37` | *(Internal)* | Octal PSRAM inside `WROOM-1U-N16R8` | — | — | **Not exposed / never assign** |
| `GPIO38` | `I2S_BCLK` | `I2S0` bit clock (`MK1` + `U9`) | Out | No | Shared full-duplex I2S0 clock |
| `GPIO39` | `I2S_WS` | `I2S0` word select (`MK1` + `U9`) | Out | No | Shared full-duplex I2S0 WS |
| `GPIO40` | `I2S_DIN` | `I2S0` data in <- `MK1` | In | No | `10 kΩ` PD when `Q1` cuts `MK1` |
| `GPIO41` | `I2S_DOUT` | `I2S0` data out -> `U9` | Out | No | `MAX98357A` `DIN` |
| `GPIO42` | `MODEM_RTS` | `UART1` RTS -> `U17` -> `U3` `CTS` | Out | No | Hardware flow control for `esp_modem` PPPoS |
| `GPIO43` | `UART0_TX` | Debug test pad `TP_UART0_TX` | Out | No | Kept free for ROM/UART0 console debug |
| `GPIO44` | `UART0_RX` | Debug test pad `TP_UART0_RX` | In | No | Kept free for ROM/UART0 console debug |
| `GPIO45` | `MODEM_CTS` | `UART1` CTS <- `U17` <- `U3` `RTS` | In | No | Strapping (`VDD_SPI`): ext `10 kΩ` PD enforces `0` (`3.3 V` flash) while `U17` is Hi-Z at boot |
| `GPIO46` | *(Spare / NC)* | Unconnected | — | No | Strapping (Boot/ROM): internal weak PD = `0` |
| `GPIO47` | `FP_TX` | `UART2` TX -> `J7` (`R502-A` `RXD`) | Out | No | `3.3 V` GPIO on `N16R8` (`0 V` driven when `FP_PWR_EN=0` to prevent back-power) |
| `GPIO48` | `FP_RX` | `UART2` RX <- `J7` (`R502-A` `TXD`) | In | No | `3.3 V` GPIO on `N16R8` |

### 9.2 `U15` (`PCA9535PW,118`, I2C `0x20`) 16-bit expander map

| Pin | Net | Dir | Function | Reset / Sleep Safe State |
|---|---|---|---|---|
| `P0.0` | `EPD_RST_N` | Out | `EPD1` `RES#` | `1` idle (`0` while EPD unpowered) |
| `P0.1` | `TP_RST_N` | Out | `TP1` `RST#` | `1` active (`0` in sleep) |
| `P0.2` | `CAM_PWR_EN` | Out | `U18` camera rail gate | `0` (`100 kΩ` PD -> OFF) |
| `P0.3` | `CAM_RST_N` | Out | `U16` `HX6538-A` `RST#` | `0` while camera OFF |
| `P0.4` | `MODEM_EN` | Out | `U13` (`TPS22965`) `ON` | `0` (`100 kΩ` PD -> hard OFF) |
| `P0.5` | `MODEM_PWRKEY_CTL` | Out | `Q3` (`2N7002`) -> `U3` `PWRKEY` | `0` (`100 kΩ` PD) |
| `P0.6` | `MODEM_RST_CTL` | Out | `Q4` (`2N7002`) -> `U3` `RESET` | `0` (`100 kΩ` PD) |
| `P0.7` | `FP_PWR_EN` | Out | `Q5`/`Q6` -> `J7` Pin 1 `VCC_3.3V` | `0` (`100 kΩ` PD -> OFF; `3.3VT` stays at `2 µA`) |
| `P1.0` | `AMP_SD_N` | Out | `U9` `MAX98357A` `SD_MODE#` | `0` (`100 kΩ` PD -> shutdown) |
| `P1.1` | `FP_WAKEUP_N` | In | `J7` Pin 5 `WAKEUP` (`2 µA` finger detect) | Ext `100 kΩ` PU; asserts `EXP_INT_N` |
| `P1.2` | `CAM_SYNC` | In | `U16` `HX6538-A` `GPIO_INT` (SSCMA data ready) | Input (`has_data()`) |
| `P1.3` | `SD_CD_N` | In | `J4` microSD card-detect | Ext `100 kΩ` PU |
| `P1.4` | `SW3_LOCK_N` | In | `SW3` pos 1 (`LOCK`) | Ext `100 kΩ` PU |
| `P1.5` | `SW3_MICOFF_N` | In | `SW3` pos 3 (`MIC-OFF`, also gates `Q1`) | Ext `100 kΩ` PU |
| `P1.6` | `MODEM_RI_N` | In | `U3` `RI` (via `U17`) | Asserts `EXP_INT_N` on eDRX wake |
| `P1.7` | `MODEM_STATUS` | In | `U3` `STATUS` (via `U17`) / `U5` `CHG#` | Reads modem boot state (`0`/`1`) |

## 10. PCB, carrier frame & RF spec

- **Prototype path (Rev A):** Standard 4-layer populated flat PCB (`1.0–1.2 mm` thick, impedance-controlled `50 Ω` CPWG for `U3 -> J3` and `90 Ω` diff for `USB D+/D-`), with PCB cutouts for `BT1` (`48 × 44 mm` bay), `CAM1` (`8.5 × 8.5 mm` lens), and `FP1` (`Ø 22 mm` pocket), mated into a **CNC-machined FR4 / G10 or PEEK/glass-filled nylon carrier frame** (`3.4 mm` plane thickness; **strictly non-conductive — NO aluminum** near `U1`, `ANT1`, `ANT2`, or `U11` NFC).
- **USB-C notch:** Bottom edge of PCB extends as a local `1.6 mm`-thick tongue (or `1.0–1.2 mm` PCB with stepped carrier pocket) so `J1` sits flush at the bottom edge of the `6.4 mm` slab.
- **RF keep-outs:** No ground pour beneath `ANT1` (`FXP14` along left inner non-metallic sidewall), `ANT2` (`FXP73` along top inner non-metallic bezel), or `U11` NFC loop coil. Maintain `>= 10 mm` clearance from `BT1` pouch and `EPD1` rear steel stiffener to both antennas.

## 11. Power & battery budget (`650–750 mAh` cell)

| Operating State | Active Rails / Peripherals | Avg Draw | Notes / Duty |
|---|---|---|---|
| **Deep sleep (Wi-Fi / pocket LOCK)** | `U7` (`25 µA`) + `U6` (`3 µA`) + `U10` WoM (`~20 µA`) + `U15` (`2 µA`) + `FP1 3.3VT` (`2 µA`) + ESP32 deep sleep (`~15 µA`) | **~70–90 µA** | `> 300 days` theoretical shelf; `U13/U18/U9/U14` hard-OFF (`0 µA`) |
| **Wi-Fi standby (DTIM3 light sleep)** | ESP32-S3 Wi-Fi associated + `TP1` (`4.3 mA` only on touch wake; `< 50 µA` sleep) + `U7` | **~6–12 mA** | ~2.5–4 days on `700 mAh` if always associated; drops to `< 1 mA` with deep-sleep + wake-on-button/raise |
| **LTE-M eDRX standby (away from Wi-Fi)** | `U8 + U13 + U3` in PSM/eDRX (`~1–3 mA` avg) + ESP32 light/deep sleep | **~2–4 mA** | `U3` hard-OFF on Wi-Fi; `2 min` absent hysteresis to wake, `5 min` stable Wi-Fi to shut off |
| **Voice turn (TALK + STT + TTS)** | ESP32 Wi-Fi TX / LTE-M TX (`120–450 mA` bursts) + `MK1` (`0.6 mA`) + `U9` speaker (`150–350 mA`) + `FL` (`0–56 mA`) | **~250–500 mA** | `1–2 mAh` per 15 s turn |
| **Photo note (`SNAP` + JPEG upload)** | `U16` + `CAM1` (`~120 mA` for `~0.6 s`) + `EPD1` partial refresh (`~15 mA` for `0.3 s`) + upload | **~2–4 mAh / shot** | `U18` powers camera down immediately after capture |

## 12. Remaining bring-up checks (Phase 0 / Rev A schematic)

1. Confirm `J9` (`6-pin` frontlight FPC) and `J5` (`6-pin` touch FPC) contact side (top vs bottom) on physical `GDEY037T03-FT21` sample (`ESP32-FTS02.pdf` §3.3/§3.4 notes reverse-orientation insertion on adapter boards).
2. Confirm `J6` (`CAM1` MIPI CSI-2) pin-1 / lane polarity against the selected `OV5647`/`OV5640` flex tail before layout.
3. Verify `J7` (`R502-A` `SH1.0-6P` cable) pin-1 polarity on sample hardware (Grow manuals warn wire colors are non-standard).
4. Validate `SIM7080G` carrier compatibility (`1NCE` / `Hologram` / `Soracom` nano-SIM) on Phase 0 dev kit before freezing `U4` MFF2 footprint.
5. Run ESP32-S3 + `FT21` + `DESPI-C02` + `Grove Vision AI V2` (`HX6538`) + `SIM7080G` breakout bench bring-up in parallel with Rev A KiCad capture.
