# Flat Muse device — board spec v2 (e-ink, v15 design)

_Derived from design-notes.md (v15 adopted Dec 5, 2026). This is the document a KiCad design starts from: chip selections, interconnect, GPIO map, mechanical envelope, and milling dimensions for the fab quote. Supersedes v1 (the LCD design) in full._

## 1. Mechanical envelope

- Overall: **108 × 38 × 7.2 mm**, uniform thickness, portrait.
- Zones (top → bottom): antenna edge (~8 mm) → display-over-electronics zone (~50 mm) → battery zone (~50 mm) → base edge (USB-C, speaker port).
- Case walls 0.6 mm; front glass optically bonded to the touch panel.
- Thickness budget: battery zone = 5.0 mm cell + button field ~1.6 mm + walls = 7.2 mm (governs, v11). Electronics zone ≈ 6.4 mm; its ~0.8 mm of slack inside the prism is assigned to the speaker back cavity. Display zone stack target ≤ 5.5 mm.

## 2. Core compute

| Ref | Part | Notes |
|---|---|---|
| U1 | **ESP32-S3-WROOM-1-N8R8** | 8 MB flash + 8 MB octal PSRAM. PCB-antenna end must overhang the display's metal back or sit in the antenna keep-out; fallback U1 alt: WROOM-1U + flex antenna if RF testing fails. |
| Y1 | (in module) | — |
| J1 | USB-C receptacle, mid-mount | Native USB (D+/D− to module) for flashing/serial; CC1/CC2 5.1 kΩ pull-downs; also the charge input. |

## 3. Display & touch (e-ink)

| Ref | Part | Notes |
|---|---|---|
| EPD1 | **GoodDisplay GDEY037T03-FT21** — 3.7″ e-paper with factory-integrated capacitive touch + front light, 416×240, UC8253 driver COG, outline 53 × 92.99 × 2.125 mm, 24-pin FPC 0.5 mm | SPI + BUSY line. Partial refresh 0.2–0.3 s. Covers the whole front face. |
| TP1 | Touch is inside EPD1: **FT6336U** controller, 6-pin FPC | I2C + INT line. |
| U3 | Front-light LED driver — constant-current sink/boost for the FT21's 9 parallel LEDs (~2.8 V rail, ≤60 mA), PWM dimming from GPIO | The light guide is in the panel; the driver is ours. |
| J2 | FPC connector, 24-pin 0.5 mm, flip-lock | For EPD1; separate small FPC connector for TP1. |
| U2 | EPD power stage — **TPS65185** PMIC (or GoodDisplay's reference boost design) | E-paper needs ±15 V / VGH/VGL rails — this replaces the LCD backlight driver entirely. Lives in a board pocket like everything else. |
| — | Front light | **In EPD1** (FT21 variant, adopted Dec 5) — 9-LED light guide, factory-bonded. Driver = U3. |

## 4. Cellular

| Ref | Part | Notes |
|---|---|---|
| U3 | **SIMCom SIM7080G** | LTE-M / NB-IoT. UART to U1 with RTS/CTS; PWRKEY and RESET under GPIO control; STATUS line to GPIO. |
| U4 | eUICC, MFF2 (5×6 mm) | Provider-issued (1NCE / Hologram class). SIM interface direct to U3. |
| J3 | U.FL/I-PEX MHF1 on modem RF out | To flex antenna. |
| ANT1 | LTE-M flex PCB antenna, L-shaped, top edge + corner wrap | Keep-out: no battery metal, no display back, no ground pour beneath; ≥ 5 mm from case edge metal. |

## 5. Power

| Ref | Part | Notes |
|---|---|---|
| BT1 | LiPo sheet cell **~3.4 mm thick, ~900 mAh** (custom-cut pouch at plane thickness, ~44 × 80 mm class) | Drops into the milled battery bay in the main board, flush with the component plane. Swelling gap 0.4 mm. |
| U5 | Charger + power-path — **BQ24074** (or equiv.) | USB-C input; power-path so the device runs while charging. Charge current ~500 mA. |
| U6 | Fuel gauge — **MAX17048** | I2C; ALRT line optional. |
| U7 | 3.3 V rail — TPS62840 buck (or high-PSRR LDO if noise demands) | Feeds U1, sensors, audio. |
| U8 | Modem rail — dedicated buck, 3.8 V, ≥ 1.5 A peak | LTE-M transmit bursts; ≥ 470 µF low-ESR bulk cap at U3 VBAT. Modem rail gated by a load switch so the modem can be hard-powered-off in deep sleep. |
| Q1 | Load switch / FET on mic rail | Driven by the privacy slider's mic-off position — hardware mic disconnect, not firmware. |

## 6. Audio

| Ref | Part | Notes |
|---|---|---|
| MK1 | MEMS mic — **ICS-43434** (I2S) | Ported through a case gasket hole near the top edge; powered via Q1 (privacy cut). |
| U9 | I2S amp — **MAX98357A** | Shares the I2S bus with MK1. |
| SPK1 | Micro speaker 15×11×3 mm, 8 Ω | Bottom edge, fires down/out the base; sealed back cavity in the case. |

## 7. Sensors, feedback, storage

| Ref | Part | Notes |
|---|---|---|
| U10 | IMU — **LSM6DS3TR-C** | I2C; INT1 → RTC-capable GPIO for tap/raise wake from deep sleep. |
| U11 | NFC — **ST25DV04K** | I2C + RF; coil drawn as PCB loop or flex coil around the battery zone. Tap-to-provision. |
| U12 | Haptic driver — **DRV2605L** | I2C; drives M1. |
| M1 | Coin vibration motor, 10 mm ERM | Battery-zone corner. |
| J4 | microSD slot (push-push, side entry) | SDMMC 1-bit mode to save GPIOs; offline photo/audio buffer. |

## 8. Buttons & switches (edge)

| Ref | Control | Notes |
|---|---|---|
| SW1 | TALK — tact switch, right edge | Hold-to-speak. On an RTC GPIO: wakes from deep sleep. |
| SW2 | SNAP — tact switch, right edge | Camera shutter. RTC GPIO. |
| SW3 | 3-position slide switch, right edge | LOCK / LIVE / MIC-OFF. MIC-OFF position also drives Q1 (hardware). LOCK position gates SW1/SW2 in firmware and forces PIN on next wake. |
| SW4 | POWER — tact switch, right edge | Long-press power toggle; short-press wake. RTC GPIO. |
| — | No battery-top button field in v15 | The e-ink laminate covers the whole face. Navigation is touch; the D-pad was cut with the LCD design. PIN entry is on-screen. |

## 9. GPIO map (ESP32-S3, draft)

| Function | Bus/Pins | Notes |
|---|---|---|
| E-paper SPI | MOSI, SCK, CS, D/C, RST, **BUSY** | SPI2 host; BUSY is a real GPIO input, not optional. TPS65185 on I2C or GPIO power-good sequencing per its datasheet. |
| Touch + gauge + IMU + NFC + haptic | I2C (SDA/SCL) + INT lines (touch INT, IMU INT1) | One shared bus, 400 kHz. |
| Audio | I2S (BCLK, WS, DIN from mic, DOUT to amp) | One I2S port, full-duplex config. |
| Modem | UART2 TX/RX + RTS/CTS; PWRKEY, RESET, STATUS GPIOs | 115200 default, autobaud up for firmware updates. |
| microSD | SDMMC 1-bit (CLK, CMD, D0) | |
| Buttons | SW1, SW2, SW4 → RTC GPIOs (ext1 wake) | SW3 positions → 2 GPIOs (encoded). |
| USB | Native USB D+/D− | Serial/JTAG for development. |

## 10. PCB & cavity spec (for the fab quote)

**Architecture (v9, Dec 5): single board, display in a tray, all components on the back face.** The front face carries a milled blind pocket (~1.2 mm deep in a 2.0 mm board, 0.8 mm floor) that the bare display panel drops into, its front nearly flush with the board surface; the panel FPC routes through a slot at the pocket edge to the back face. Every component (U1, U3, all ICs) solders to the back face only — single-sided SMT, one reflow pass. Back-face pockets under U1/U3 remain optional (thickness is battery-governed; they're for case fit, not survival). The PCB is the structural spine and the display tray: battery and case mount to it.

- 4-layer, 1.2 mm finished thickness (thinner base board helps the cavity math).
- **Cavity 1 (under U1):** 26.5 × 19.5 mm, depth 1.0 mm, floor ≥ 0.4 mm... note: on a 1.2 mm board a 1.0 mm pocket leaves 0.2 mm — too thin. **Use a 1.6 mm board with 1.0 mm pockets (0.6 mm floor)** and accept +0.4 mm board, recovered by the pocket depth. Final stack to be confirmed in CAD.
- **Cavity 2 (under U3):** 19 × 17 mm, depth 1.0 mm, same floor rule.
- Pocket tolerance ±0.1 mm; pockets get solder-mask-free floors with the module soldered to pads on the pocket floor (modules sit *in* the board, castellated edges to floor pads — confirm assembly method with the fab; alternative: modules on the back face, display on the front face, pockets only as clearance).
- RF keep-outs per §2/§4; no ground pour under ANT1 or the WROOM antenna end.

## 11. Firmware obligations created by this hardware

- LTE-M PSM/eDRX discipline — standby life is a firmware deliverable, not a parts property.
- Radio policy: **cellular hard-off while WiFi is associated** (modem rail load switch). Modem wakes only after WiFi has been absent ~2 min; returns to off once WiFi is stable ~5 min. Hysteresis is mandatory — each registration costs ~1–2 mAh and 10–60 s of unreachability.
- Deep-sleep state machine: wake sources = SW1/SW2/SW4, IMU INT, touch INT (when armed), modem STATUS (incoming event).
- Device lock: 4+ digit PIN on the touch pad; auto-lock ~60 s; remote locate/wipe over the cellular link; keys in ESP32 flash encryption + secure boot (enable both at bring-up, not later).
- Privacy: when SW3 = MIC-OFF, Q1 cuts mic power in hardware; firmware must not be able to override.
- Offline queue: photos/audio buffer to microSD, sync on link recovery.

## 12. Open items for the design pass

1. ~~Confirm the touch overlay's controller~~ — resolved by the FT21: FT6336U, 6-pin FPC. Remaining: confirm FT21 pinout from its datasheet before schematic capture.
2. ~~Front light for the 3.7″ panel~~ — resolved: FT21 integrates it (§3).
3. Fab confirmation on the milled-plane process: pocket depths, the battery bay (through-milled?), and registration tolerances for the quote.
4. WROOM-1 vs 1U after a first RF sanity check of the antenna keep-out (the plane is crowded; the modem and module antennas both need clear edges).
5. eSIM provider + plan selection (coverage on AT&T/T-Mobile LTE-M in the US).
6. Thin cell sourcing at 3.4 mm / ~900 mAh in the bay's footprint — standard pouch or a Grepow-class custom cut.
