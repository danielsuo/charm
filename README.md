# charm

A flat, standalone Muse client device — a cloud thin client you can hold:
talk to Muse, read replies, snap a photo, from a ~6 mm slab that lives
in a pocket for days.

## Status

Option B Tier 3 (`v6` / `v19`, Square AMOLED) promoted to canonical Dec 6, 2026. Hardware spec, conflict-free 33-GPIO `ESP32-S3-PICO-1-N8R8` + `PCA9535AHF,128` expander map, `U25 TCA9548APWR` mux isolation, BOM, and `muse-gadget-sdk` Step 3b firmware are aligned; KiCad layout (`step4`) and Phase 0 bench bring-up are next. *(Option A `v5` portrait e-ink remains preserved on git branches `step2-spec-v5` and `step3-firmware`.)*

## The device

- **≈ 54.0 × 54.0 × 6.10 mm** (`5.80 mm` in the battery bay), true square pocket slab (`50.0 × 50.0 mm` inner cavity in a non-conductive CNC carrier frame).
- **Coplanar `[BT1 || L-Shaped 6L PCB]` cavity:** `20.0 × 35.0 mm` battery bay + `1,268.7 mm²` `0.60 mm` 6-layer double-sided PCB + contiguous `6.70 mm` Top/Right L-shaped RF clear zone strictly outside the display shield.
- **Display:** `2.16"` `480 × 480` true-square QSPI AMOLED (`CO5300` + integrated `CST9220` capacitive touch on `24-pin 0.5 mm` ZIF FPC `J4`), `VCC3V3`-only supply gated via `U24` (`TPS22916BYFPR`).
- **Brain:** `ESP32-S3-PICO-1-N8R8` (`8 MB` QSPI flash + `8 MB` octal PSRAM, `partitions_muse_8mb.csv`, `GPIO33–37` reserved for PSRAM), running `facebookincubator/muse-gadget-sdk` (ESP-IDF `v6.0.3`, non-forking `project.cmake`, `esp_lcd_co5300`, `esp_lcd_touch_cst9217`, `esp_lvgl_adapter`, `muse_lcd_bands_register`), plus `U15` `PCA9535AHF,128` (`0x20`) and `U25` `TCA9548APWR` (`0x70`) mux isolating `U12 DRV2605L` (`0x5A`) from `TP1 CST9220` (`0x5A`).
- **Storage:** Soldered `32 GB` eMMC 5.1 (`Samsung KLMBG2JETD-B041`, `1-bit` SDMMC on `GPIO21/38/39` @ `40 MHz`, mounted at `/sdcard`).
- **Radios:** Wi-Fi primary (`2.4 GHz` ceramic `ANT2` `2450AT42A100E`); North America LTE Cat-1 bis `Quectel EG800Q-NA` (`10/5 Mbps`, `TXU0204`/`TXU0102` push-pull `Ioff` translators + `TPS22965` `4 A` switch + gated `U8` `TPS63020` + `Ignion NN03-310` `30×3×1 mm` chip antenna + `J8` nano-SIM) — cellular is hard-OFF while Wi-Fi is associated.
- **Camera:** Rear-only `OV5647`/`OV5640` 22-pin `0.5 mm` MIPI CSI-2 module bridged via Himax `HX6538-A` (`WiseEye2` over shared `SPI3_HOST` with `FP1`, matching `camera_sscma.c`).
- **Unlock & Privacy:** Top-edge bare SPI fingerprint strip (`FPC1540`/`GF3208`-class on shared `SPI3_HOST`, `J7`) + 4-digit touch PIN fallback (`muse_passcode_core.c`); edge TALK, SNAP, POWER buttons + 3-position privacy slider (`LOCK / LIVE / MIC-OFF` — `Q1` cuts mic power in hardware in both `MIC-OFF` and `LOCK`).
- **Battery:** `~420–450 mAh` LiPo (`322035`-class, `3.20 mm` tall) in the coplanar bay; USB-C mid-mount (`J1`, Hanbo `MC-109-C16-EP16`) in a bottom-edge stepped notch; `BQ24074` + `TPS63020` buck-boosts (`3.3 V` & gated `3.8 V`) + `MAX17048G` (`0x36`).
- **Audio & Sensors:** Bottom-port I2S MEMS mic (`ICS-43434`) + `MAX98357A` amp + `Dragonstate HDK-150806ZA-1P` (`15.0×8.0×2.9 mm` IP67) speaker; `BMI270` (`0x68`) 6-axis IMU; `ST25DV04KC` (`0x53/0x57`) NFC tag; `DRV2605L` (`0x5A` behind `U25` Ch0) ERM haptics.

## Repo layout

- `docs/design-notes.md` — the decision log (`v1` → `v19`), with reasoning and closed alternatives.
- `docs/board-spec.md` — the canonical `v6` (Option B Tier 3) spec: chip selections, 33-GPIO `PICO-1-N8R8` + `U15` expander map, `U25` mux, power tree, coplanar XY+Z bays, and PCB/carrier spec.
- `docs/firmware-architecture.md` — `ESP-IDF v6.0.3` / non-forking `muse-gadget-sdk` `project.cmake` / `CO5300`+`CST9220` AMOLED HAL, `board_charm_v6.h` pin contract, `partitions_muse_8mb.csv` + `32 GB` eMMC `/sdcard`, `SPI3` & `I2C0/TCA9548A` arbitration, `EG800Q-NA` radio hysteresis, and privacy/fingerprint state machines.
- `hardware/bom.csv` — verified Rev A bill of materials synced 1:1 with `docs/board-spec.md` (`v6`).
- `hardware/` — KiCad project (schematics, layout) — *to come*
- `firmware/` — ESP-IDF firmware + ASan/UBSan host tests (`test_board_drivers`, `test_subsystems`, `test_auth_and_product`, `test_sdk_contracts`, `test_board_spec_sync`)

## Production plan

1. Schematic + layout in KiCad from `docs/board-spec.md`.
2. Design package: Gerbers/ODB++, BOM, pick-and-place file, assembly
   drawings — committed here.
3. **PCBWay turnkey quote**: PCB fabrication + component sourcing +
   assembly + CNC carrier frame/case, everything they can do in-house.
   Where a specified part isn't in their standard stock, substitutions are
   acceptable **only after review** — every proposed swap gets reported
   before the quote is approved.
4. Hand assembly target after PCBA: plug in panel FPCs + battery, drop
   board into frame, four screws (~2 minutes, no soldering).
