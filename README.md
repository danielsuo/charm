# charm

A standalone, watch-sized Muse thin client (**`47.3 × 37.6 × 12.85 mm`**) — talk to Muse over 4G LTE or Wi-Fi, read replies on a `1.78"` AMOLED, log standalone GPS, and snap `5 MP` flush photos with zero phone tethering.

## Status — Rev A (`W1 + S2 - FP1 + G1`) Fab-Ready

- **Hardware & KiCad (`hardware/kicad/`):** Locked **`35.1 × 44.8 × 0.80 mm`** 6-layer ENIG PCB (`JLC06161H`) inside a **`37.6 × 47.3 × 12.85 mm`** flush pocket/wrist shell (`0` ERC errors, `0` DRC violations, `0` unconnected items, `207` SMT placements / `73` LCSC feeders / `1,083` solder joints, **`0` consignment parts**).
- **Firmware (`firmware/`):** Non-forking [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (`1ed2f5a`, ESP-IDF `v6.0.3`) integration with `5/5` ASan/UBSan host & spec-sync contract tests passing.
- **Turnkey Quotes (`docs/quotes-v6.md`):** Verified live JLCPCB + US bench module pricing from `Q5` (`$733.86` pure JLCPCB / `$1,071.77` complete kit) through `Q50` (`$83.51/ea` JLCPCB / `$143.10/ea` complete kit).
- *(Prior Option A `v5` portrait e-ink history remains preserved on git branches `step2-spec-v5` and `step3-firmware`.)*

---

## 3D & PCB Renders

| Front `1.78"` `2.5D` AMOLED Enclosure | Isometric Exploded Z-Stack (`12.85 mm` Flush) | Rear Cutaway (`CAM1` + `BT1` + `J8` Nano-SIM + `U3` + `SPK1` + `B2`) |
|---|---|---|
| ![Charm Rev A Front Display](hardware/kicad/renders/render_3d_front_display.png) | ![Charm Rev A Exploded Stack](hardware/kicad/renders/render_3d_exploded_iso.png) | ![Charm Rev A Rear Cutaway](hardware/kicad/renders/render_3d_back_flush_stack.png) |

| 6-Layer PCB Top (`F.Cu <= 0.90 mm`) | 6-Layer PCB Bottom (`B.Cu <= 2.40 mm`) |
|---|---|
| ![PCB 3D Top](hardware/kicad/renders/render_3d_pcb_top.png) | ![PCB 3D Bottom](hardware/kicad/renders/render_3d_pcb_bottom.png) |

<details>
<summary>2D Copper, Inner Planes & Assembly Drawings (click to expand)</summary>

| `F.Cu` Signal & `CAM1` Cutout | `B.Cu` Modem/Power/Buttons & `J1` Notch | Inner Planes (`In1`–`In4`) |
|---|---|---|
| ![2D F.Cu](hardware/kicad/renders/render_2d_f_cu.png) | ![2D B.Cu](hardware/kicad/renders/render_2d_b_cu.png) | ![2D Inner Layers](hardware/kicad/renders/render_2d_inner_layers.png) |

| Top Assembly (`F.Fab` / Silkscreen) | Bottom Assembly (`B.Fab` / Silkscreen) |
|---|---|
| ![2D Top Assembly](hardware/kicad/renders/render_2d_assembly_top.png) | ![2D Bottom Assembly](hardware/kicad/renders/render_2d_assembly_bottom.png) |

</details>

---

## Size & Capability vs. Apple Watch & Google Pixel Watch

Official smartwatch specs verified from [Apple Watch Compare](https://www.apple.com/watch/compare/), [Apple Watch Series 10/11](https://support.apple.com/en-us/121202), [Apple Watch Ultra](https://support.apple.com/en-us/111832), [Apple Watch SE](https://www.apple.com/apple-watch-se/specs/), and [Google Pixel Watch Specs](https://store.google.com/product/pixel_watch_4_specs?hl=en-US).

| Device | Case Dimensions (`H × W × D`) | Footprint (`XY` Box / Circle) | Bounding Volume | Case Weight (No Band) | Display | Battery | Cellular / GNSS / Camera |
|---|---|---|---|---|---|---|---|
| **Charm Rev A (`W1 + G1`)** | **`47.3 × 37.6 × 12.85 mm`** *(12.65 mm w/ 0.60 PCB; 11.85 mm w/ 402530)* | `1,778.5 mm²` rect | `~22.9 cm³` | *Prototype DIY shell* | `1.78"` `368 × 448` (`~977 mm²`) QSPI AMOLED | `350–400 mAh` (`502530`) | **Standalone** 4G LTE Cat-1 bis (4FF Nano-SIM) + GPS/BDS/GLONASS + Wi-Fi/BLE + **`5 MP` Flush Camera** |
| **Apple Watch Small (`42 mm` S10/S11)** *(SE 3 `40 mm`)* | `42.0 × 36.0 × 9.7 mm` *(S12: `42 × 37 × 9.7`; SE: `40 × 34 × 10.7`)* | `1,512 mm²` rect *(SE: `1,360 mm²`)* | `~14.7 cm³` *(SE: `~14.6 cm³`)* | `30.0–30.3 g` Alu GPS / `29.3–29.7 g` LTE *(SE: `26.3–26.4 g`)* | `374 × 446` (`970 mm²`) LTPO3 OLED *(SE: `324 × 394`)* | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Large (`46 mm` S10/S11)** *(SE 3 `44 mm`)* | `46.0 × 39.0 × 9.7 mm` *(S12: `46 × 40 × 9.7`; SE: `44 × 38 × 10.7`)* | `1,794 mm²` rect *(SE: `1,672 mm²`)* | `~17.4 cm³` *(SE: `~17.9 cm³`)* | `36.4–37.8 g` Alu GPS / `35.3–36.9 g` LTE *(SE: `32.9–33.0 g`)* | `416 × 496` (`1,196 mm²`) LTPO3 OLED *(SE: `368 × 448`, `977 mm²`)* | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Ultra (`49 mm` Ultra 2/3/4)** | `49.0 × 44.0 × 12.0 mm` | `2,156 mm²` rect | `~25.9 cm³` | `61.4–63.1 g` Titanium | `410 × 502` (`1,185 mm²`) / `422 × 514` (`1,245 mm²`) OLED | `36–50 h` rated | Phone-paired (iOS); LTE + dual-freq GPS; **no camera** |
| **Pixel Watch Small (`41 mm` PW4/PW5)** | `Ø 41.0 × 12.3 mm` round | `1,320 mm²` circle | `~16.2 cm³` | `31.0 g` | `320 ppi` Actua 360 LTPO AMOLED | `325 mAh` (`PW4`) / `332 mAh` (`PW5`) | Phone-paired (Android); optional LTE + GPS; **no camera** |
| **Pixel Watch Large (`45 mm` PW4/PW5)** | `Ø 45.0 × 12.3 mm` round | `1,590 mm²` circle | `~19.6 cm³` | `36.7 g` | `320 ppi` Actua 360 LTPO AMOLED | `455 mAh` (`PW4`) / `465 mAh` (`PW5`) | Phone-paired (Android); optional LTE + GPS; **no camera** |

**Key takeaway:** Charm Rev A (`47.3 × 37.6 × 12.85 mm`) is **`-1.7 mm` shorter and `-6.4 mm` narrower (`-17.5%` smaller footprint, `-11.6%` smaller bounding volume)** than an Apple Watch Ultra (`49 × 44 × 12.0 mm`), **`-1.4 mm` narrower** than an Apple Watch Large (`39–40 mm`), and within **`+0.55 mm`** of Pixel Watch's `12.3 mm` thickness — while matching the `44 mm` SE's `368 × 448` screen and adding a flush `5 MP` camera, `32 GB` eMMC, `4FF` Nano-SIM, and standalone `ESP32-S3` + Cat-1 bis LTE + GPS compute.

---

## Hardware Architecture (`Rev A + G1`)

- **3-Tier Stacked Mechanicals (`37.6 × 47.3 × 12.85 mm`):** `2.70 mm` Tier-1 display (`DO0180FMST08`) | `35.1 × 44.8 × 0.80 mm` 6-layer PCB (`F.Cu <= 0.90 mm`, `B.Cu <= 2.40 mm`, `9.0 × 9.0 mm` `CAM1` through-cutout, `J1` USB-C bottom-right notch) | `5.20 mm` Tier-3 `502530` battery bay (`0` PCB battery cutout).
- **Compute & Storage:** `ESP32-S3FN8` (`C2913196`, `8 MB` internal flash) + `APS6404L-3SQR-ZR` (`C3040877`, `8 MB` Quad PSRAM on `GPIO26..32`, freeing `38/38` `3.3 V` GPIOs) + Samsung `KLMBG2JETD-B041` (`C2803245`, `32 GB` eMMC 5.1 at `/sdcard` over `1-bit` SDMMC) + dual `PCA9535AHF,128` expanders (`U15 @ 0x20`, `U26 @ 0x21`) + `TCA9548ARGER` I2C mux (`U25 @ 0x70`).
- **Display & Touch:** Harvested Waveshare `DO0180FMST08` `1.78"` `368 × 448` QSPI AMOLED + `2.5D` cover glass + integrated `FT3168` (`0x38`) / `CST820` (`0x15`) touch on `CHIN-BAN GY071S034` 34-pin `0.40 mm` B2B (`C49451423`), power-gated via `U24` `TPS22916BYFPR`.
- **Camera (`CAM1`):** Flush `5 MP` `OV5640-FF` (`8.5 × 8.5 × 5.10 mm` inside `9.0 × 9.0 mm` PCB cutout, `+4.40 mm` inner-lid clearance) driven directly over 8-bit `LCD_CAM` DVP (`J6` `FPC-05F-24PH15`, `C2856821`) with `U21` (`2.8 V`) + `U27` (`1.5 V` `RT9013-15GB`, `C22435115`).
- **Cellular (`S2`), Standalone GNSS (`G1`) & Wi-Fi/BLE:** Quectel `EG800Q-NA` Cat-1 bis (`C20068931`, `10/5 Mbps`, `J8` `XUNPU SMN-305-ARP7` Nano-SIM `C720512`, `SN74AVC4T774RSVR` + `TXU0102DCUR` push-pull translators) + `AT6558R-5N32` multi-constellation GNSS (`C500608`, `Y2` `26 MHz` TCXO, `F1` `TA0757A` SAW, `U30` `MAX2659ELT+T` LNA) sharing `J3` `U.FL` (`B2` `Taoglas FXUB16.07.0150AQ`) via `U31` `Infineon BGS12P2L6E6327` RF SPDT (`>= 40 dB` isolation) + Johanson `2450AT42A100E` `2.4 GHz` ceramic antenna (`ANT2`).
- **Audio, Sensors, Power & Unlock:** `ICS-43434` I2S mic (`B.Cu` rear port) + `MAX98357A` amp + `HDK-150808ZA-8P` speaker (`SPK1` above `BT1`); `BMI270` IMU; `ST25DV04KC` NFC tag; `DRV2605L` + `C0820B006F` coin ERM (`M1`); `BQ24074` + `MAX17048G` + dual `TPS63020` + `TPS22965` (`MODEM_VBAT` w/ `5 × 100 µF`); `SW1–4` (`TALK`, `SNAP`, `POWER`, `SP3T` `LOCK / LIVE / MIC-OFF` cutting mic power via `Q1` in hardware) + `BLE + BMI270 + 3×3` swipe unlock (`0` `FP1`).

---

## Manufacturing Deliverables & Turnkey Quotes (`Q5`–`Q50`)

All JLCPCB fabrication outputs are committed in [`hardware/kicad/fab/`](hardware/kicad/fab/) and verified (`0` ERC, `0` DRC, `0` unconnected, `207/207` BOM/CPL match):
- `charm_rev_a_gerbers.zip` + `gerbers/` (6-layer `0.80 mm` `JLC06161H` ENIG, POFV epoxy-filled & capped)
- `charm_jlcpcb_bom.csv` (`73` instant LCSC feeders, `0` consignment parts) & `charm_jlcpcb_cpl.csv` (`207` placements)
- `charm_rev_a_dnp_assembly.csv` (`7` loose/DNP items) & `charm_rev_a.step`

| Package (`0.80 mm` JLCPCB Proto Special) | Qty `5` | Qty `10` | Qty `25` | Qty `50` | Notes |
|---|---|---|---|---|---|
| **Pure JLCPCB Checkout (`73` feeders / `207` parts / `1,083` joints)** | **`$733.86`** (`$146.77/ea`) | **`$1,156.04`** (`$115.60/ea`) | **`$2,428.60`** (`$97.14/ea`) | **`$4,175.69`** (`$83.51/ea`) | `0` consignment parts (`0.60 mm` alt: `$771.06 / $1,181.44 / $2,428.60 / $4,175.69`) |
| **JLCPCB Landed (`+ SPK1 + M1` loose LCSC + Express Ship est.)** | **`$776.82`** (`$155.36/ea`) | **`$1,210.80`** (`$121.08/ea`) | **`$2,525.50`** (`$101.02/ea`) | **`$4,327.41`** (`$86.55/ea`) | For `Q50`, sub `TCA9535RTWR` (`C129354`) for `U15+U26` (`-$10.89`) |
| **Complete Prototype Kit (`Landed + DISP1 + CAM1 + BT1 + B2`)** | **`$1,071.77`** (`$214.35/ea`) | **`$1,787.40`** (`$178.74/ea`) | **`$3,947.25`** (`$157.89/ea`) | **`$7,154.91`** (`$143.10/ea`) | Waveshare `1.8"` (`$27.99`), Ada `5673` (`$19.95`), Ada `4237` (`$5.95`), Taoglas `FXUB16` |

---

## Firmware Build & Verification (`firmware/`)

1. **Host C/C++ (`ASan`/`UBSan`) & Spec-Sync Contract Tests:**
   ```bash
   git submodule update --init --recursive
   cmake -S firmware/tests -B build-host
   cmake --build build-host -j
   ctest --test-dir build-host --output-on-failure -V
   ```
2. **ESP-IDF `v6.0.3` Target Build (`esp32s3`):**
   ```bash
   cd firmware
   idf.py set-target esp32s3
   idf.py build
   ```
   *(Automated on every push via [`.github/workflows/ci.yml`](.github/workflows/ci.yml) using `espressif/idf:v6.0.3`.)*

---

## Repo Layout

- [`docs/board-spec.md`](docs/board-spec.md) & [`docs/board-spec-v6-square.md`](docs/board-spec-v6-square.md) — locked Rev A (`W1 + S2 - FP1 + G1`) mechanical, electrical, pinout, and PCB specification (`37.6 × 47.3 × 12.85 mm`).
- [`docs/firmware-architecture.md`](docs/firmware-architecture.md) & [`docs/firmware-v6-delta.md`](docs/firmware-v6-delta.md) — non-forking `muse-gadget-sdk` integration, `board_charm_v6.h` pin contract, `partitions_charm.csv`, radio/GNSS arbitration, and `3×3` pattern + privacy lock.
- [`docs/quotes-v6.md`](docs/quotes-v6.md) & [`hardware/quotes-v6.csv`](hardware/quotes-v6.csv) — live JLCPCB + US bench module quotes (`Q5`–`Q50`) and historical architecture comparisons.
- [`docs/design-notes.md`](docs/design-notes.md) — architectural decision log (`v1` → `Rev A`).
- [`hardware/bom.csv`](hardware/bom.csv) & [`hardware/bom-v6-square.csv`](hardware/bom-v6-square.csv) — canonical Rev A BOM synced 1:1 with KiCad and `test_board_spec_sync.py`.
- [`hardware/kicad/`](hardware/kicad/) — parametric KiCad 10 schematics, 6-layer PCB, custom libraries, [`fab/`](hardware/kicad/fab/) outputs, and [`renders/`](hardware/kicad/renders/) PNGs.
- [`firmware/`](firmware/) — ESP-IDF `v6.0.3` components, `muse-gadget-sdk` submodule, and `tests/` suite.

