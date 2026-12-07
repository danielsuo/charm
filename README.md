# charm

A flat, standalone Muse client device — a cloud thin client you can hold:
talk to Muse, read replies, snap a photo, from a ~6 mm slab that lives
in a pocket for days.

## Status

Design converged Dec 6, 2026 (`v18` / `board-spec.md` v5). Hardware spec, conflict-free GPIO/expander map, BOM, and `muse-gadget-sdk` firmware architecture are locked; KiCad schematic capture and Phase 0 bench bring-up are next. Not yet fabricated.

## The device

- **≈ 59.0 × 104.0 × 6.8 mm** (`6.4 mm` with bare-FPC fingerprint option), portrait, ~75–85 g
- **Partitioned double-sided cavity:** Upper double-sided electronics bay (`53 × 54 mm`) + lower battery bay (`48 × 44 × 3.4 mm`) + `5.0 mm` top RF clear band above `EPD1`, `0.8 mm` 4-layer PCBA seated in a **non-conductive CNC carrier frame** (FR4/G10 or PEEK/glass-filled nylon — no aluminum near RF) covered by the full-face e-ink laminate.
- **Display:** GoodDisplay `GDEY037T03-FT21` — 3.7″ e-paper (`240×416` / `416×240` landscape, `UC8253` + `DESPI-C02` discrete boost), factory-integrated `FT6336U` touch (`J5`) + 9-LED front light (`J9`, `TLV9001S` shutdown-capable op-amp + `AO3400A` low-dropout sink).
- **Brain:** `ESP32-S3-WROOM-1-N16R8` (`16 MB` QSPI flash + `8 MB` octal PSRAM + onboard PCB antenna), running `facebookincubator/muse-gadget-sdk` (ESP-IDF `v6.0.3`, non-forking `project.cmake`) + `Free-Ink/freeink-sdk`, plus `PCA9535PW` I2C GPIO expander (`U15`).
- **Radios:** Wi-Fi primary; `SIMCom SIM7080G` LTE-M/NB-IoT (`TXU0204`/`TXU0102` push-pull `Ioff` translators + `TPS22965` `4 A` switch + gated `U8` + `Ignion NN03-310` `30×3×1 mm` chip antenna + `J8` nano-SIM) — cellular is hard-OFF while Wi-Fi is associated.
- **Camera:** Rear-only `OV5647`/`OV5640` 22-pin `0.5 mm` MIPI CSI-2 module bridged via Himax `HX6538-A` (`WiseEye2` over shared `SPI2`, matching `camera_sscma.c`), sunk into a top-right board cutout.
- **Unlock & Privacy:** Rear upper-center `Grow R502-A` capacitive fingerprint (`4.2 mm` pocket, `2 µA` standby) + 4-digit touch PIN fallback (`muse_passcode_core.c`); edge TALK, SNAP, POWER buttons + 3-position privacy slider (`LOCK / LIVE / MIC-OFF` — `Q1` cuts mic power in hardware in both `MIC-OFF` and `LOCK`).
- **Battery:** `~650–750 mAh` standard LiPo (`344448`-class) in the lower `3.4 mm` bay; USB-C mid-mount (`J1`) in a bottom-edge `1.6 mm` shelf/notch; `BQ24074` + `TPS63020` buck-boosts (`3.3 V` & gated `3.8 V`).
- **Audio:** Bottom-port I2S MEMS mic + `MAX98357A` amp + `Same Sky CMS-15118C-SP` (`15.0×11.0×3.0 mm`) speaker (no Bluetooth audio — ESP32-S3 has no A2DP; see design notes).

## Repo layout

- `docs/design-notes.md` — the decision log (`v1` → `v18`), with reasoning and closed alternatives.
- `docs/board-spec.md` — the buildable v5 spec: chip selections, `28+2+3`-pin GPIO + `U15` expander map, power tree, mechanical XY+Z bays, and PCB/carrier spec. **This is what KiCad schematic capture starts from.**
- `docs/firmware-architecture.md` — `ESP-IDF v6.0.3` / non-forking `muse-gadget-sdk` `project.cmake` / `Free-Ink` HAL, `board_charm.h` pin header contract, partition table, bus arbitration, radio hysteresis, and privacy/fingerprint state machines.
- `hardware/bom.csv` — verified Rev A bill of materials synced 1:1 with `docs/board-spec.md` v5.
- `hardware/` — KiCad project (schematics, layout) — *to come*
- `firmware/` — ESP-IDF firmware — *to come*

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
