# Flat Muse device — board spec v4 (e-ink, v15 design + v17 fingerprint)

_Derived from design-notes.md (v15 adopted Dec 5, 2026). This is the document a KiCad design starts from: chip selections, interconnect, GPIO map, mechanical envelope, and milling dimensions for the fab quote. Supersedes v2 in full._

**v4 changes (Dec 5, v17):** rear fingerprint disc added (§4b, FP1) — R503-class module on the back face, camera moved to a top corner, PIN retained as fallback. **v3 changes (Dec 5, from the BOM pass):** U3 ref-des collision fixed (front-light driver is now U14; modem keeps U3); new §4a camera section (CAM1 pinned); §1 and §10 reconciled to the v14/v15 milled-plane architecture (they still described the retired v9/v11 prism); antenna width constraint and USB-C notch adaptation noted.

## 1. Mechanical envelope

- Overall: **≈ 59 × 99 × 6 mm**, portrait, uniform slab.
- Architecture (v14): **one milled board is the whole device plane (~3.4 mm finished thickness).** All parts sit in pockets milled into the board, tops ~flush; the battery is a sheet cell of the same 3.4 mm in its own milled bay in the same board; the e-ink laminate (FT21, §3) covers the entire top face; the rear camera looks out the back through a board cutout (§4a).
- Plane floor is set jointly by the ESP32-S3 module (~3.1 mm) and the mid-mount USB-C receptacle (~3.26 mm) → plane ≈ 3.4 mm.
- Thickness budget: e-ink laminate ~2.125 + plane 3.4 + back wall 0.6 ≈ **6.1 mm** finished (compare: Xteink X3, a far simpler shipping device, is 5.1 mm finished including case).
- Footprint follows the panel: FT21 outline 53 × 92.99 mm + ~3 mm case margin per side.

## 2. Core compute

| Ref | Part | Notes |
|---|---|---|
| U1 | **ESP32-S3-WROOM-1-N8R8** | 8 MB flash + 8 MB octal PSRAM. PCB-antenna end must overhang the display's metal back or sit in the antenna keep-out; fallback U1 alt: WROOM-1U + flex antenna if RF testing fails. |
| Y1 | (in module) | — |
| J1 | USB-C receptacle, mid-mount, bottom edge | Native USB (D+/D− to module) for flashing/serial; CC1/CC2 5.1 kΩ pull-downs; also the charge input. **Adaptation needed:** mid-mount receptacles are drawn for 1.6 mm boards; our plane is ~3.4 mm, so the edge notch must be custom-milled to seat the connector with its opening flush to the device edge. |

## 3. Display & touch (e-ink)

| Ref | Part | Notes |
|---|---|---|
| EPD1 | **GoodDisplay GDEY037T03-FT21** — 3.7″ e-paper with factory-integrated capacitive touch + front light, 416×240, UC8253 driver COG, outline 53 × 92.99 × 2.125 mm, 24-pin FPC 0.5 mm | SPI + BUSY line. Partial refresh 0.2–0.3 s. Covers the whole front face. |
| TP1 | Touch is inside EPD1: **FT6336U** controller, 6-pin FPC | I2C + INT line. |
| U14 | Front-light LED driver — constant-current sink/boost for the FT21's 9 parallel LEDs (~2.8 V rail, ≤60 mA), PWM dimming from GPIO | The light guide is in the panel; the driver is ours. (v3: was U3 — collided with the modem.) |
| J2 | FPC connector, 24-pin 0.5 mm, flip-lock | For EPD1; separate small FPC connector for TP1. |
| U2 | EPD power stage — **TPS65185** PMIC (or GoodDisplay's reference boost design) | E-paper needs ±15 V / VGH/VGL rails — this replaces the LCD backlight driver entirely. Lives in a board pocket like everything else. |
| — | Front light | **In EPD1** (FT21 variant, adopted Dec 5) — 9-LED light guide, factory-bonded. Driver = U14. |

## 4. Cellular

| Ref | Part | Notes |
|---|---|---|
| U3 | **SIMCom SIM7080G** | LTE-M / NB-IoT. UART to U1 with RTS/CTS; PWRKEY and RESET under GPIO control; STATUS line to GPIO. |
| U4 | eUICC, MFF2 (5×6 mm) | Provider-issued (1NCE / Hologram class). SIM interface direct to U3. |
| J3 | U.FL/I-PEX MHF1 on modem RF out | To flex antenna. |
| ANT1 | LTE-M flex PCB antenna, L-shaped, top edge + corner wrap | Keep-out: no battery metal, no display back, no ground pour beneath; ≥ 5 mm from case edge metal. **Width constraint (BOM pass):** the flex must fit inside the 59 mm device width — the commonly stocked Taoglas FXUB65 (67 mm wide) does NOT fit. Antenna is re-selected at layout. |

## 4a. Camera (rear only)

| Ref | Part | Notes |
|---|---|---|
| CAM1 | **OmniVision OV5640 fixed-focus camera module** — 5 MP (2592×1944), DVP 8-bit parallel + SCCB control, 24-pin 0.5 mm FPC tail, 8.5 × 8.5 mm lens block | Rear camera only (v13 decision). Sensor mounts on the board's back face **at a top corner** (v17: the back-face center belongs to the fingerprint disc, §4b); the lens sinks into a board cutout and looks out the case back — the cutout costs board footprint, not a stack layer. Fixed focus (no VCM/AF — thinner, fewer failure modes); concrete example: CamThink OV5640 fixed-focus module (~$15, 120°/8 cm). Exact module is a layout-time pick: FPC tail length, contact side, and pin-1 must match J5. |
| J5 | FPC camera connector, 24-pin 0.5 mm, flip-lock (FH12-24S class) | Bottom-contact per the chosen module's tail. |
| — | Camera rails | OV5640 needs AVDD 2.8 V, core 1.5 V, IO 1.8 V — derived from the §5 power tree at schematic pass (small LDOs or the TPS65185's spare rails; do not run the sensor from the noisy modem rail). Camera power-gated in deep sleep (PWDN + rail switch). |

**GPIO cost:** DVP 8-bit is the GPIO hog of this design — D0–D7 (8) + PCLK + VSYNC + HSYNC + XCLK (24 MHz out) + RESET + PWDN ≈ 13 GPIOs; SCCB rides the shared I2C bus. ESP32-S3 has the headroom, but the layout must reserve these pins early and they may not be shared with the e-paper SPI or modem UART. If GPIOs run short at layout, the fallback is a QVGA SPI camera (e.g., HM01B0) — a worse camera, not a redesign.

## 4b. Fingerprint (rear, v17)

| Ref | Part | Notes |
|---|---|---|
| FP1 | **R503-class capacitive fingerprint module** — self-contained match-on-module, UART interface, LED ring, ~22 mm disc | Rear face, **center, upper third** (index-finger landing zone; tactile landmark). Sits in a milled pocket in the frame; thickness absorbed by the pocket. Templates stored on-module; the ESP32 receives match/no-match only. LED ring doubles as the device status indicator (listening / working). Keep the disc's metal ring clear of the antenna edge (bottom). PIN remains the fallback unlock. Off-LCSC part (~$10–15 class). |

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
| Camera (CAM1) | DVP D0–D7 + PCLK + VSYNC + HSYNC + XCLK (24 MHz) + RESET + PWDN; SCCB on shared I2C | ~13 GPIOs, reserved early (§4a). PWDN gates sensor power in deep sleep. |
| microSD | SDMMC 1-bit (CLK, CMD, D0) | |
| Buttons | SW1, SW2, SW4 → RTC GPIOs (ext1 wake) | SW3 positions → 2 GPIOs (encoded). |
| USB | Native USB D+/D− | Serial/JTAG for development. |

## 10. PCB & milling spec (for the fab quote)

**Architecture (v14): one milled board is the device plane.** The board is ~3.4 mm finished; every part sits in a pocket milled into it so part tops sit ~flush with the plane surface; the battery bay is through-milled (or blind-milled to a thin floor) to take the 3.4 mm sheet cell; the camera cutout (§4a) goes clean through; the USB-C edge notch (§2) is milled to seat the mid-mount receptacle. The e-ink laminate bonds over the whole top face. The PCB is circuit + chassis + battery tray.

- 4-layer (or 6-layer if routing demands it at layout), pockets depth-controlled to ±0.1 mm; pocket floors solder-mask-free where parts seat.
- **Prototype path (recommended):** PCBWay builds a *flat* populated PCB (standard PCBA, no pocket milling in the PCB itself) and the milled plane is a separate CNC carrier frame (FR4 or aluminum) the board drops into, with pockets in the frame and board cutouts letting parts sink into them. Same finished geometry; the PCBA stays a commodity job and the frame is a dumb CNC part. Pockets-in-PCB is the later, proven-design optimization.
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
3. ~~U3 ref-des collision~~ — resolved in v3: front-light driver is U14; modem keeps U3.
4. ~~Camera missing from the spec~~ — resolved in v3: §4a pins CAM1 (OV5640). Remaining: exact module pick at layout (tail/contact match to J5).
5. Fab confirmation on the milled-plane process: pocket depths, the battery bay (through-milled?), and registration tolerances for the quote. Prototype path: flat PCBA + CNC carrier frame (§10).
6. WROOM-1 vs 1U after a first RF sanity check of the antenna keep-out (the plane is crowded; the modem and module antennas both need clear edges).
7. Antenna re-selection at layout: flex must fit the 59 mm device width (§4).
8. USB-C edge-notch geometry for a 3.4 mm plane (§2).
9. eSIM provider + plan selection (coverage on AT&T/T-Mobile LTE-M in the US).
10. Thin cell sourcing at 3.4 mm / ~900 mAh in the bay's footprint — standard pouch or a Grepow-class custom cut.
