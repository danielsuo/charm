# Flat Muse device — design notes

> **Historical Design Log:** Early architectural exploration log (`v1` flat layout through `Rev A`). For the current signed-off **Charm Rev A.1b** (`35.10 × 52.50 × 1.00 mm` 8L PCB, Slim Option B `320 mAh` `EEMB LP402535-PCM` + `R4=5.1 kΩ` `C25905`, `U34` `TXU0101DCKR` `C5217868`, `U35` `TXU0102DCUR` `C5217871`, `FB2` `BLM15AG121SN1D` `C85812`, `U8` local `C13` `1.21 mm`, parallel PDN vias, `Y3`/`XTAL_P_FLT` `F.Cu` reroute, **zero NFC**) specification, see [`docs/board-spec.md`](board-spec.md) and [`README.md`](../README.md).

_Started Sat Dec 5, 2026 (CIM expo day). Daniel's project: the smallest flat Muse client device — one layer thick, parts laid side by side, not stacked._

## Concept

A thin-client endpoint for Muse (Muse runs in the cloud; the device needs WiFi/cellular + HTTPS). Flat layout: every part sits in one layer, ~5–8 mm thick. Buttons ride on a rigid spreader plate over the battery (never press directly into the pouch cell).

**Decision (Dec 5): cellular included.** LTE-M makes it standalone — no phone/WiFi dependency.

## Parts list (v3, with cellular)

| Part | Spec | ~Price |
|---|---|---|
| Core board | Seeed XIAO ESP32-S3 Sense (ESP32-S3R8, camera OV3660/OV5640, mic, microSD slot, built-in LiPo charging) — seeedstudio.com/XIAO-ESP32S3-Sense-p-5639.html | $18.90 |
| Display | 1.28" round SPI LCD, 240×240 (GC9A01 module) — or 1.47" 172×320 module | ~$8–9 |
| Cellular modem | SIMCom SIM7080G (LTE-M / NB-IoT), ~18×16 mm, UART to the XIAO | ~$12–18 |
| eSIM | eUICC chip 5×6 mm + IoT data plan (1NCE / Hologram class) | plan ~$5/mo or prepaid |
| Cellular antenna | Flex PCB antenna along the top edge, ~35–40 mm, U.FL connector; keep clear of battery/display/hands | ~$4 |
| Battery | LiPo 603450, ~1,100 mAh, 6×34×50 mm (upsized from 600 mAh to feed the modem) | ~$8 |
| Fuel gauge | MAX17048 breakout (I2C) — real battery % | ~$5 |
| Buttons | 9-key field over the battery on a rigid plate: D-pad + TALK, SNAP, BACK, MENU. Capacitive (+~1 mm) or low-profile tact switches (+~2 mm, real click — preferred for TALK/SNAP) | ~$3 |
| Speaker | Micro speaker 15×11×3 mm + MAX98357A I2S amp (skip if phone is the audio hub) | ~$8 |
| Haptic | Coin vibration motor, 10 mm | ~$2 |
| IMU | 6-axis breakout — tap / raise-to-wake, enables hard sleep | ~$6 |
| NFC (optional) | ST25DV I2C tag — tap-to-provision WiFi credentials from a phone | ~$6 |
| Storage | microSD card — offline photo/audio buffer | ~$6 |

**Total ≈ $80–90 in parts.** Footprint ≈ 152 × 58 mm with cellular (was ~118 × 46 without).

## Key design facts established in discussion

- All ESP32-S3 boards share the same silicon (dual-core 240 MHz); pick packaging/features, not "power." C-series (e.g. ESP32-C5) is a step down; ESP32-P4 a step up; Linux boards (Pi Zero 2 W) are a different universe.
- ESP32-S3 is BLE-only — no Bluetooth Classic, so no A2DP audio to earbuds. Audio options: onboard speaker, or BLE to a phone that acts as the audio hub.
- Camera connects by ribbon/DVP to the chip, never over a radio.
- Layout rules: XIAO antenna end away from battery and speaker magnet; cellular antenna edge kept clear; modem↔XIAO over UART (XIAO stays the brain, modem is a pipe).
- Battery life with cellular depends on LTE-M PSM sleep discipline — a firmware job.
- Power: charger can live off-board (or magnetic pogo pins) to keep the device thin/sealed; fuel gauge stays on-board.

## Custom-board direction (Dec 5)

Daniel chose a custom PCB over the XIAO Sense dev board (the Sense's stacked camera board is ~15 mm thick at one end, breaking the flat premise):
- ESP32-S3-WROOM-1 module (N8R8) instead of the XIAO — keeps FCC modular certification, ~3 mm tall soldered flat.
- Camera = standalone OV3660/OV5640 sensor module on short flex, laid flat; mic becomes a board-level MEMS (3.5×2.65 mm).
- Capacitive buttons become free copper pads on the PCB; display stays a module on an FPC connector in the same plane.
- Cost trade: KiCad design work + JLCPCB/PCBWay assembled prototypes ~$50–80; per-unit parts drop to ~$35–45.

## Minimum size estimate (Dec 5)

Floor is set by the battery (~1,100 mAh, 34×50 mm, doubles as the button field) and the display (1.47" glass ≈ 24×42 mm with border). Everything else (~1,600 mm² of electronics) packs into the remaining band.
- **Landscape layout: ≈ 100 × 52 × 7 mm** (antenna along the long top edge; display left; electronics middle; battery+buttons right).
- Remote-style portrait layout: ≈ 125 × 40 × 7 mm — same area, worse antenna and two-handed use.
- Dropping cellular saves ~15 mm of length (≈ 85 × 48). A 1.14" display instead of 1.47" saves ~8 mm of height.
- Button set: D-pad (4) + Enter + Snap + Talk + Back + Menu/Power = 9, plus a hardware privacy slide switch that physically cuts the mic.

## v4 decisions (Dec 5)

- **Touch display: yes.** 1.47" rectangular 172×320 with capacitive touch (CST816-class controller) — for scrolling/reading/tapping. Decided at design time (changes the display FPC pinout; can't retrofit).
- **Device lock: yes** (Daniel confirmed he meant the security lock, not a pocket lock). 4-digit PIN entered on the D-pad; auto-lock after ~1 min idle; remote locate/wipe possible via the cellular link.
- **Buttons move partly to the edge:** TALK (hold-to-speak) and SNAP (shutter) as right-edge buttons, phone-style; 3-position edge slider (lock / live / mic-off) combines the pocket-hold and hardware mic-cut privacy switch; edge power key (long-press).
- Battery-top field shrinks to a D-pad + center Enter (5 keys) — its main remaining job is PIN entry and eyes-free menu navigation.

## v5 decisions (Dec 5)

- **Portrait orientation**, and the **display stacks over the battery** — the two biggest parts share one footprint. Result ≈ **105 × 38 mm** (~25% less area than landscape), at the cost of thickness growing to ~10 mm in the display zone (battery 6 mm + display module ~3 mm + case).
- Antenna becomes an L-shaped flex along the top edge (38 mm width is short for LTE-M; the corner wrap buys back length).
- The D-pad is dropped in this layout: touch covers navigation, PIN entry becomes an on-screen pad. Edge buttons remain: TALK, SNAP, lock/mic slider, power.
- Silver lining of the thicker zone: the electronics band can also be ~10 mm, giving the speaker a real acoustic cavity.

## v6 decisions (Dec 5)

- **Portrait, display over the ELECTRONICS instead of the battery.** Chips are ~3 mm tall, so the display+PCB stack is ~6.5 mm; the battery (6 mm) becomes the thickest element and sets a uniform **≈ 8 mm** case.
- Dimensions ≈ **108 × 38 × 8 mm ≈ 32,800 mm³** — beats landscape (36,400) and display-over-battery (39,900) on footprint, thickness, and volume simultaneously. (Lesson logged: stacking conserves volume; it only trades footprint for thickness. v5's "25% smaller" was footprint-only.)
- Caveats: module's antenna end must clear the display's metal back (or use the U.FL/external-antenna module variant); camera needs a window at the display-zone corner; speaker moves to the bottom edge firing down; battery's top face is free again for a few capacitive pads if wanted.

## v7 decisions (Dec 5)

- **Keep the ~1,100 mAh battery; apply all other thinning measures:**
  - Bare LCD panel (driver chip on the main PCB, panel bonded by flex tail) instead of a display module — saves ~1 mm.
  - Cavity PCB — tallest chips (ESP32-S3 module, modem) sit in routed pockets in the board plane — saves ~1–1.5 mm under the display.
  - Slim case — 0.6 mm walls, optically bonded front glass — saves ~0.5 mm.
- Result: the display/electronics stack drops to ~5–5.5 mm and stops being the constraint; the 6 mm cell + slim walls set the case at **≈ 7.2 mm uniform**. Dimensions ≈ **108 × 38 × 7.2 mm ≈ 29,500 mm³** — thinnest and lowest-volume version, with full battery retained.
- Cost acknowledged: bare-panel bonding + cavity board move fabrication from hobby-tier to real-product tier (higher fab cost, harder assembly/rework).

- Daniel (Dec 5): **design time is not a constraint** for this project — the bare-panel + cavity-board path stands as spec'd; don't re-offer the simpler module/stacked alternatives on effort grounds.
- Cost reality check (Dec 5): cavity board is a PCBWay-class custom quote (~3–5× board cost, ~$40–60 per small prototype run, pockets must be dimensioned in the design files) — not a JLCPCB checkbox. Bare panel = panel with chip-on-glass driver + flex tail (e.g. BuyDisplay, ~$4–6, cheaper than the module); the work is an FPC connector + backlight circuit on the main board.

## v8 decisions (Dec 5)

- **Single dual-sided board.** One PCB carries everything: front face under the display (low-profile parts, panel FPC), back face with the tall parts (ESP32 module, modem) sunk into milled pockets. Pockets may be milled from both faces; opposing pockets must be offset so ≥0.4 mm of board web remains between them.
- This resolves board-spec open item #2 (cavity assembly): the modules-on-the-back-face arrangement is now the design, not a fallback. One PCBA replaces board + interconnect assemblies; the PCB is the device's structural spine.
- Thickness unchanged: ≈ 7.2 mm, still governed by the 6 mm cell. Dual-sided milling buys simplicity and interconnect reliability, not thinness.
- Costs: two-sided machining in the custom quote (tighter registration), double-sided SMT (two reflow passes, standard upcharge), harder rework on a fully loaded board.

## v9 decisions (Dec 5)

- **Display drops into the board; all components on one side.** The PCB gets a milled recess (blind pocket, ~1.2 mm deep in a 2.0 mm board, 0.8 mm floor) on the front face; the bare panel sits in the tray, front nearly flush with the board surface. Every component goes on the back face — single-sided SMT, one reflow pass, cheaper and easier assembly than v8's dual-sided split. The panel FPC routes to the back through a slot at the pocket's edge.
- Electronics-zone stack: 0.6 glass + 2.0 board (display absorbed into it) + 3.2 module on the back + 0.6 back wall ≈ 6.4 mm — still under the battery zone's 7.2 mm, which continues to govern.
- Supersedes v8's "components on both faces" — the dual-sided milling survives only as the display tray + any back-face pockets.

## v10 decisions (Dec 5)

- **Enclosure: a plain rectangular prism.** Daniel's call: since the design uses the full plane (every zone's footprint is occupied — display tray, components, cell), there's no underused region for a stepped cell or stepped case to exploit. Uniform slab, no heroics. This retires the stepped-cell (option 3) and stepped-case ideas; the battery stays a standard rectangular pouch.
- Standing spec: ≈ 108 × 38 × 7.2 mm prism, 603450 ~1,100 mAh cell (the 503450 ~1,000 mAh / ~6.2 mm variant remains a noted no-custom-parts alternative, not adopted).

## v11 decisions (Dec 5)

- **Battery: option 1 adopted — 503450 cell (5 mm, ~1,000 mAh)**, same 34×50 footprint. Frees ~1 mm in the battery zone vs the 603450.
- **The freed thickness is spent on real buttons:** a tact-switch field (D-pad + Enter) on a rigid spreader plate over the cell — actual clicks instead of capacitive pads. Battery zone with buttons ≈ 7.2 mm, so the device stays a **108 × 38 × 7.2 mm prism** — same envelope as v10, but the millimeter bought buttons instead of thinness. Capacity settles at ~1,000 mAh.
- The electronics zone (6.4 mm) now has ~0.8 mm of internal slack inside the prism — assign it to the speaker's back cavity (better voice) rather than leaving it air.
- Two-cell explorations (split cells, electronics-over-cell) evaluated and set aside: no thickness win (stacking pays the cell thickness somewhere; zones have ≤0.8 mm slack), only ~+100 mAh or ~−0.5 mm at real complexity cost.

## v12 — alternate form factor explored (Dec 5): stacked, display-dictated

A second branch, not (yet) replacing the v11 prism: **stack everything under the display; footprint = the display's.** Layer order (back → front): main board → battery → display.
- 1.47" rectangle version: ≈ 46 × 28 × 15–16 mm @ 1,000 mAh (~12 mm @ ~600 mAh). Volume ≈ 33,000 mm³ — stacking concentrates volume, never reduces it.
- **2.0" square (320×320) is the branch's sweet spot:** glass ≈ 40×42 mm lets the cell spread to ~5.6 mm; total ≈ **46 × 44 × 12.7 mm**, the most volume-efficient package drawn, and square suits the content (viewfinder, replies, cards).
- **Camera: solved by the layer order.** The sensor mounts on the board's back face, lens sunk into a cutout milled in the board, looking out the case back — phone-style rear camera. The battery sits on the display side of the board, so it never intersects the camera's path. (Optional front camera: in the bezel strip beside the glass, at the cost of a small corner notch in the cell.)
- Standing question for Daniel: adopt the stacked-square as the direction, or keep it as an alternate next to the v11 prism (108 × 38 × 7.2 mm).

- **Camera decision (Dec 5): rear camera only.** No front camera in either branch — no bezel window, no battery notch. In the stacked branch it mounts on the board's back face, lens in a board cutout; in the prism branch it likewise faces out the back. Simpler case, simpler board, one less privacy surface.

## Power policy decisions (Dec 5)

- **E-ink analysis:** connectivity, not the display, sizes the battery (Daniel's guess, confirmed). Reachability (LTE-M eDRX listening) ≈ 15–70 mAh/day; photo upload ≈ 2–5 mAh each; WiFi always-on would be 20–40 mA average — never the standby link. An LCD costs ~30 mAh per hour of screen-on; e-ink ~0, plus it makes a mostly-asleep device still useful (shows last reply while the system sleeps). E-ink swap would allow ~750–800 mAh at equal runtime — a modest cut, not a small battery.
- **Radio policy (Daniel, Dec 5): cellular OFF unless out of WiFi.** WiFi is the home link; the modem rail is hard-powered-down via its load switch (already in the spec). Modem powers up only when WiFi has been absent ~2 min (hysteresis against flapping — each LTE-M registration costs ~1–2 mAh and 10–60 s of dead window), and stays until WiFi is stable again. Consequences: a ~30 s–2 min reachability gap when leaving the house; at home, standby cost is the ESP32's WiFi listen (~5–15 mA with DTIM/light sleep) — acceptable where a charger is near.

## v13 — convergence (Dec 5)

Daniel's synthesis: **stacked square + full-face e-ink.** With an e-ink panel the display costs ~zero power, so it can take the entire front face (edge-to-edge, minimal bezel) without a battery penalty — and the bigger face feeds back as more battery area, so the stack gets thinner as the screen grows. Combined with the cellular-off-on-WiFi policy and the e-ink system effect (device is useful while fully asleep), the cell settles at ~750–800 mAh.
- Converged stacked spec: ≈ **46 × 44 × ~10 mm**, full-face e-ink with touch, rear camera only, edge TALK/SNAP/slider/power, PIN lock.
- Character change, stated plainly: e-ink means slow refresh (replies, cards, photos: fine; scrolling/video: poor), grayscale (color e-ink exists but slower and muted), and a crude-but-workable viewfinder via fast partial refresh. In exchange: always-on face, sunlight-readable, standby measured in weeks at home.
- Open fork: does e-ink/full-face replace the LCD prism (v11) as THE direction, or stay the stacked branch's variant? Awaiting Daniel's call.

## v14 — converged architecture (Dec 5, Daniel's formulation)

**One milled board is the whole device plane.** Pockets milled into the board carry every part so tops sit ~flush; the battery is chosen at the *same thickness as that finished plane* and drops into its own milled bay in the same board; the e-ink panel goes over the entire top face. Rear camera in a board cutout, lens out the back.
- **The plane's thickness floor is set jointly by two parts that conveniently agree:** ESP32-S3 module ≈ 3.1 mm and a mid-mount USB-C receptacle ≈ 3.26 mm → plane ≈ 3.4 mm. 
- **USB-C: bottom edge**, mid-mount receptacle in an edge notch of the board (straddles the board, opening flush with the device edge) — charging + native USB data. It does not raise the thickness floor.
- Battery at plane thickness: ~3.4 mm sheet in its bay; at portrait areas ≈ 800–900 mAh. Radio policy (cellular off on WiFi) + e-ink make that sufficient.
- Total stack: e-ink laminate (~1.5–2.0) + plane (3.4) + back wall (0.6) ≈ **5.5–6.0 mm**, portrait; footprint follows the chosen panel (2.13" FT11 → ~40 mm wide remote; 4.26" FT01C → ~68 × 112 mm reader). Panel choice still open.
- This supersedes the v11 prism and v12/v13 stacked branches as the main line (they remain in the notes as explored alternatives).

## v14 sizing logic (Dec 5, Daniel's correction)

The dependency order is: **electronics layout area → display size → battery size.** The display is picked to *cover* the milled plane; the battery gets whatever plane area the electronics don't use, at the plane's 3.4 mm thickness.
- Electronics plane minimum ≈ 2,200–2,600 mm² (module 459 + modem 276 + speaker 165 + camera, chips, USB-C, routing, antenna keep-out at realistic ~60% utilization).
- **The 2.13" panel (29.2 × 59.2 = 1,728 mm²) is eliminated** — it cannot cover the electronics plane.
- 3.7" panel (53 × 93 = 4,929 mm²): battery bay ≈ 2,300 mm² × 3.4 mm ≈ 7.8 cm³ ≈ **~900 mAh** — the smallest viable panel.
- 4.26" FT01C (62.4 × 105.3 = 6,570 mm²): battery bay ≈ 4,100 mm² — more than needed; cap the cell ~1,200 mAh and give the surplus to speaker cavity / antenna clearance.
- Live choice is therefore 3.7" vs 4.26", decided by battery/antenna headroom, not by screen preference.

## v15 — ADOPTED (Dec 5, Daniel: "Great let's do it")

**The design is the v14 milled-plane architecture with the 3.7" e-ink panel.**
- Device ≈ **59 × 99 × 6 mm**, portrait. Panel: GoodDisplay GDEY037T03 (53 × 93 × 1.0 mm, 416×240, UC8253) + capacitive touch overlay (-T02). Battery ~900 mAh at the 3.4 mm plane thickness. USB-C bottom edge (mid-mount, edge notch). Rear camera only. Edge TALK/SNAP/slider/power. PIN lock. Radio policy: cellular hard-off on WiFi.
- **Calibration — Xteink X3 (shipping product):** 3.7" e-ink (480×800), **97.6 × 63.7 × 5.1 mm finished device including its case**, 58 g, ESP32-C3, 650 mAh, no touch/light/cellular/camera/speaker, pogo-pin charging (too thin for USB-C). Our ~6 mm is also finished-device math (laminate + plane + back wall), so the ~0.9 mm delta vs the X3 is the honest feature tax: USB-C's 3.26 mm plane floor, touch laminate, modem, camera, speaker.
- Open item: a factory front-light laminate for the 3.7" panel is unconfirmed (FT laminates confirmed for 2.13" -FT11 and the integrated 4.26" FT01C). If front light becomes a requirement, options are a custom light-guide laminate or moving to the 4.26" FT01C.
- The LCD branches (v9–v13) are closed; board-spec.md is being rewritten to this design.

## v15 correction — the 3.7" front-lit touch panel EXISTS (Dec 5)

Muse's "no factory front-light laminate for 3.7 inch" was wrong. **GDEY037T03-FT21** is GoodDisplay's factory-integrated touch + front-light version of our panel: outline 53 × 92.99 × **2.125 mm**, FT6336U touch controller (6-pin FPC), 9-LED front light, $16.91 in stock at buy-lcd.com. Front-light-only sibling: **GDEY037T03-FL21**, 1.65 mm thick, $13.24.
- Cost of lit + touch vs the plain panel: +1.125 mm of laminate → finished device ≈ 6.1 mm. Still ~6 mm.
- Adopted: **FT21** replaces the plain panel + separate -T02 overlay in board-spec v2. Bonus: it resolves the touch-controller unknown (FT6336U) and the bonding is factory-done.
- Board needs a front-light LED driver: constant-current, 9 LEDs in parallel at ~2.8 V, PWM dimming.

## v16 — spec v3 (Dec 5, BOM-pass fixes, no design change)

The BOM pass found defects in board-spec v2; fixed in board-spec v3:
- **U3 collision resolved:** front-light LED driver renumbered to **U14**; modem keeps U3.
- **Camera spec'd (§4a):** CAM1 = **OV5640 fixed-focus module**, 5 MP, DVP 8-bit + SCCB, 24-pin FPC, 8.5 × 8.5 mm lens block, lens sunk into a board cutout. DVP costs ~13 GPIOs (reserved early); SPI-camera fallback noted if GPIOs run short. BOM updated to match.
- **§1 and §10 reconciled to v14/v15** (they still described the retired v9/v11 prism). Prototype path recorded: flat PCBA + separate CNC carrier frame, pockets-in-PCB deferred until the design is proven.
- **Antenna constraint:** flex must fit the 59 mm device width — the stocked Taoglas FXUB65 (67 mm) doesn't fit; re-select at layout.
- **USB-C notch:** mid-mount receptacles assume a 1.6 mm board; the edge notch in our 3.4 mm plane is custom.

## v17 — rear fingerprint disc (Dec 5, Daniel approved)

Daniel raised dropping security entirely; the counter-discussion landed on ADDING a fingerprint sensor instead. Adopted:
- **Sensor:** R503-class self-contained capacitive fingerprint module (match-on-module, UART to the ESP32, LED ring). Rear face, **center, upper third** — where the index finger lands when the device is held; doubles as a tactile landmark on the back.
- **Placement knock-ons:** rear camera moves to a **top corner**; antenna stays along the bottom edge, clear of the disc's metal ring; the disc drops into a milled pocket in the frame like every other part (its thickness is absorbed by the pocket, not added to the device).
- **LED ring as status:** on a device whose face is a monochrome e-ink page, the ring is the "listening / working" indicator — a cheap slice of the official Charm's expressiveness.
- **PIN stays** as the fallback unlock.
- **Cost:** ~$10–15 (estimate; off-LCSC, Amazon/AliExpress/Waveshare class). BOM row FP1 added. Board-spec goes to v4 (§4b added, camera placement amended).

## v18 — spec v5 (Dec 6, Step-1 & Step-2 hardware/SDK convergence)

Resolved all hardware/BOM/RF/mechanical blockers identified during the engineering audit and review, aligning the board with `facebookincubator/muse-gadget-sdk` (`1ed2f5a`, Apache-2.0) and `Free-Ink/freeink-sdk`:
- **Display power & front light:** Deleted `U2` (`TPS65185RGZR` — wrong IC class for `UC8253`, only 8 pcs left), replaced with GoodDisplay's `DESPI-C02` / `FT21` p.35 discrete boost (`L_EPD` `SWPA3015S100MT`, `Q2` `AO3400A`, `D1–D3` `B5819W SL`, `R_RESE` `0.47 Ω`). Added missing 3rd FPC **`J9`** (`6-pin` `0.5 mm` Frontlight FPC) and replaced `U14` (`AL5809`, `>= 5.3 V` dropout) with a shutdown-capable `3.3 V`-referenced **`TLV9001SIDBVR` (`SHDN# = U15 P0.5 FL_EN`, `0.5 µA` shutdown, Hi-Z out + `100 kΩ` gate PD for zero `V_OS` glow) + `AO3400A` low-dropout PWM sink** fed from `VSYS` (`0..56 mA <= 60 mA` across the 9 parallel `2.8–3.3 V` LEDs).
- **Compute, RF & carrier:** Upgraded `U1` to **`ESP32-S3-WROOM-1-N16R8`** (`16 MB` flash for `partitions_muse.csv` + `8 MB` octal PSRAM + onboard PCB antenna, `18.0 × 25.5 × 3.1 mm`). Replaced oversized `FXUB65` (`67 × 58 mm`) with **`ANT1` `Ignion NN03-310`** (`30.0 × 3.0 × 1.0 mm` SMD LTE-M/NB-IoT mXTEND chip antenna, `<= 50 mm`). Extended portrait envelope by `+5 mm` (`59.0 × 104.0 × 6.8 mm`) so `ANT1` (top-left) and `U1` PCB antenna (top-right, `>= 25 mm` apart) sit in a dedicated **`5.0 mm` top RF clear band strictly above `EPD1`'s metal stiffener**. Locked prototype CNC carrier frame to **FR4/G10 or PEEK/glass-filled nylon** (never aluminum near `U1`/`ANT1`/`U11`).
- **GPIO deficit & SDK alignment:** Replaced 14-pin DVP `OV5640` with **`U16` (`Himax HX6538-A` WiseEye2) + `Y2` (`24 MHz` XTAL) + `U19` (`W25Q16JVSSIQ`) + `CAM1` (`OV5647`/`OV5640` 22-pin `0.5 mm` MIPI CSI-2 flex on `J6`)** matching `muse-gadget-sdk`'s native `camera_sscma.c` (`12 MHz` SPI on shared `SPI2`, `.reset = NULL` via RC power-up reset), added **`U15` (`PCA9535PW,118` only — removed unsafe `PCA9555PW` alt)**, moved microSD `J4` to **SDSPI on shared `SPI2`**, and placed `MODEM_PWRKEY_CTL` on `GPIO46` (`100 kΩ` PD) to give `CHG_STAT_N`, `FL_EN`, `MODEM_RI_N`, and `MODEM_STATUS` dedicated `U15` pins. Result: **`28` functional GPIOs + `2` USB + `3` debug/recovery pads (`33` routed)**, zero strapping conflicts.
- **Power tree, level shifting, privacy & BOM sync:** Replaced `U8` (`TPS62130`) and OOS `U7` (`TPS62840DLCR`) with **`TPS63020DSJR` buck-boosts** (`U8 EN` gated by `MODEM_EN` -> `0.1 µA` sleep) + **`U13` (`TPS22965DSGR` `4 A` switch, `VBIAS=+3V3`, `CT=1 nF`)** + **`CBULK` (`5 × TAJB107K006RNJ`)** + directional push-pull `Ioff` translators **`U17` (`TXU0204PWR`) & `U23` (`TXU0102DCUR`)** (`DTR` strapped to `GND`, zero divider loss on `GPIO45`). Fixed `SW3`/`Q1` privacy polarity (`LIVE` throw turns `Q1` ON; `MIC-OFF` and `LOCK` hardware-cut `MK1`), split `U18`/`U20`/`U21`/`U22` BOM rows, and fixed `J5` RefDes collision (`J5`=Touch, `J6`=Camera, `J7`=FP1, `J8`=nano-SIM, `J9`=Frontlight).
- **Double-sided XY+Z envelope & fingerprint:** Partitioned the `53.0 × 98.0 mm` cavity into **upper double-sided electronics bay (`53.0 × 54.0 mm` = `2,862 mm²`, `60.6%` major footprint occupancy)** + **lower battery bay (`48.0 × 44.0 × 3.4 mm`, `~650–750 mAh` standard cell)**, replaced `15.5 mm`-tall `R503` with **`FP1` Grow `R502-A`** (`Ø 22.0 × 4.2 mm` on `J7`, `2 µA` `3.3VT` standby, power-gated via `Q5`/`Q6`), and swapped `SPK1` to **`Same Sky CMS-15118C-SP`** (`15.0 × 11.0 × 3.0 mm`, fits inside `3.4 mm` plane). Finish envelope: **`59.0 × 104.0 × 6.8 mm`** (`~6.4 mm` with `<= 2.6 mm` bare-FPC fingerprint alt).

## v19 — Option B Tier 3 Square OLED + Cat-1 bis + L-Antenna (`board-spec-v6-square.md`, Dec 6)

Explored the parallel **Option B Tier 3** form factor (`~48–50 × 48–50 × ~5.2–5.8 mm` target) alongside Option A (`v5`), verifying every part against live LCSC/JLCPCB stock and primary datasheets:

- **True-square AMOLED (`2.16"` `480 × 480`, `CO5300` + `CST9220`):** Glass `OD = 43.30 × 43.30 × 1.40 mm` (`VA = 38.99 × 38.99 mm`), standard `24-pin 0.5 mm` ZIF FPC (`KH-FG0.5-H2.0-24PIN`, `C2797213` `1,570` stock) — beats `1.8"` `368×448` (`AXE534127` `C6863072` `0` stock). Waveshare `ESP32-S3-Touch-AMOLED-2.16-Schematic.pdf` (`J4`) proves `VCC3V3`-only supply (`CO5300` regulates internal rails on-module), removing external `ELVDD/ELVSS` PMIC, `UC8253 DESPI-C02` boost, and `U14` frontlight.
- **Honest square envelope (`54.0 × 54.0 × 6.10 mm`):** Adding a `6.70 mm` L-shaped RF clear zone around the `43.30 × 43.30 mm` OLED along Top + Right edges (`0.0 mm` shield overlap; `ANT2` placed in `6.7 × 12.0 mm` Bottom-Right clear zone `>= 34 mm` from `ANT1`) forces a `50.0 × 50.0 mm` cavity (`54.0 mm` outer). Coplanar `[BT1 20×35×3.2 mm (~420–450 mAh, 700 mm²) || 0.6 mm 6L double-sided PCB (1,268.7 mm²)]` keeps front parts `<= 1.00 mm` (`HWQFN`/`WLCSP`/`DSBGA`/`X2-SON`/`DFN1006`) and tall parts (`J7`, `L1`/`L2`, `U25`, `U17`, `U12`, `SW1–4`) on the rear (`92.0%`), hitting `5.80 mm` in the battery bay and **`6.10 mm`** in the PCB+`EG800Q-NA` (`2.40 mm`) zone (`5.80 mm` only with a stepped `0.30 mm` rear modem pocket + `1.25 mm` glass).
- **I2C0 `0x5A` Collision Isolation & `L1`/`L2` Inductors:** Added `U25` (`TCA9548APWR`, `C130026`, `14,124` stock, `I2C0 0x70`) to isolate `U12` (`DRV2605L` `0x5A` on `SD0/SC0`) from `TP1` (`CST9220` `0x5A` on `I2C0`), and itemized `L1`/`L2` (`YSMC0320H-1R5MB`, `C41405950`, `5,440` stock, `1.5 µH`, `6.5 A Isat`).
- **LTE Cat-1 bis (`EG800Q-NA`, `C20068931`, `158` stock, `17.7 × 15.8 × 2.40 mm`):** North America `B2/B4/B5/B12/B13/B66` (`10/5 Mbps`), single antenna (`Ignion NN03-310` in Top-Right `6.70 mm` L-clearance), `U8` (`TPS63020`) + `U13` (`TPS22965`) + `CBULK` (`500 µF`) for `~2.0 A` TX bursts.
- **Compute & soldered storage (`ESP32-S3-PICO-1-N8R8` + `32 GB eMMC`):** `ESP32-S3-PICO-1-N8R8` (`C7545129`, `7×7×0.9 mm`, `754` stock) leaves `33` free GPIOs (`GPIO33–37` internal OPI PSRAM); uses `partitions_muse_8mb.csv` while **`U_EMMC` (`KLMBG2JETD-B041`, `C2803245`, `32 GB`, `11.5 × 13.0 × 0.80 mm`, `596` stock)** replaces `J4` microSD on `1-bit` SDMMC (`GPIO21/38/39`), fitting cleanly on the front `<= 1.00 mm` PCB face.
- **Top-edge `FP1` delta:** No stocked off-the-shelf UART module (`R502-A` `Ø 22 mm`, `R558-S` `Ø 21 mm`, `FPM383C` `20×20 mm`) fits a `<= 6.8 mm` vertical edge (`+13.2 to +15.2 mm` overflow); `v6` specifies a `FPC1540`/`GF3208`-class bare SPI side-strip (`~3.8 × 13.0 × 1.1 mm` on `J7` `C2856815`) and flags its custom-flex/matcher sourcing delta vs rear `R502-A`.

### Option A (`v5` E-Ink Portrait) vs Option B (`v6` Square AMOLED) Side-by-Side

| Dimension | Option A (`v5`, `docs/board-spec.md`) | Option B Tier 3 (`v6`, `docs/board-spec-v6-square.md`) |
|---|---|---|
| **Envelope (`W × H × T`)** | `59.0 × 104.0 × 6.80 mm` (portrait) | `54.0 × 54.0 × 6.10 mm` (`5.80 mm` batt zone) |
| **Display & Touch** | `3.7"` `240×416` Frontlit E-Ink (`UC8253` + `FT6336U`) | `2.16"` `480×480` Square AMOLED (`CO5300` + `CST9220`) |
| **Compute & Flash** | `WROOM-1-N16R8` (`16 MB` Flash, `partitions_muse.csv`) | `PICO-1-N8R8` (`8 MB` Flash, `partitions_muse_8mb.csv`) |
| **Removable / Mass Storage** | `J4` microSD (`SDSPI`) | Soldered `32 GB` eMMC (`KLMBG2JETD-B041`, `1-bit` SDMMC) |
| **Cellular & Antenna** | `SIM7080G` LTE-M/NB-IoT + Top-Left `NN03-310` | `EG800Q-NA` Cat-1 bis (`10/5 Mbps`) + Top-Right `6.70 mm` L-zone `NN03-310` |
| **Battery & Standby** | `650–750 mAh` (`~78 µA` deep sleep, `~2–4 mA` eDRX) | `~420–450 mAh` (`~66 µA` deep sleep, `~2–4 mA` Cat-1 bis eDRX) |
| **Fingerprint (`FP1`)** | Upper-rear `Grow R502-A` (`Ø 22×4.2 mm`, turnkey UART) | Top-edge `FPC1540`-class SPI strip (`3.8×13×1.1 mm`, custom flex) |
| **Speaker (`SPK1`)** | `CMS-15118C-SP` (`15×11×3.0 mm`) | `HDK-150806ZA-1P` (`15×8×2.9 mm` IP67, `46` stock) |
| **Core Peripherals** | `HX6538`+`CAM1`, `ICS-43434`+`SW3`/`Q1`, `MAX98357A`, `LSM6DS3TR-C`, `DRV2605L`, `ST25DV04K` | Retained (`BMI270` `0.8 mm` IMU; `0.15 mm` ferrite behind `ST25DV04K` coil) |

## v20 — Option 2D (`0.80 mm` 100% Instant-LCSC `OV2640` Baseline, Dec 7)

Locked **`Option 2D`** as the Rev A build baseline in `docs/board-spec-v6-square.md`, `hardware/bom-v6-square.csv`, `docs/firmware-v6-delta.md`, `docs/quotes-v6.md`, and `hardware/quotes-v6.csv` — eliminating **100% of Global Sourcing lead-time (`U16` + `ANT1` `9–15 d`)** and **`0.40 mm` WLCSP65 assembly risk (`U16`)** while keeping full working hardware and cutting prototype cost:

- **Compute & Quad PSRAM (`ESP32-S3FN8` + `APS6404L-3SQR-ZR`):** Replaces `ESP32-S3-PICO-1-N8R8` (`C7545129`) with **`ESP32-S3FN8`** (`C2913196`, `2,147` stock, `$3.27`) + **`APS6404L-3SQR-ZR`** (`C3040877`, `816` stock, `$4.87`, `USON-8 2.0×3.0×0.55 mm`, **`8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM** on `SPICS1`/`GPIO27–32`) + **`Y1` `T201640MFBDE2X`** (`C20885029`, `40 MHz ±10 ppm`) + `2 × 20 pF` Basic `C1554` + `24 nH` `C74301` (`XTAL_P`) + `2.4 GHz` `CLC` match (`2 × 1.8 pF` `C1553`, `2.4 nH` `C22727`). Preserves `8 MB` Flash + `8 MB` PSRAM parity (`CONFIG_SPIRAM_MODE_QUAD=y`) while freeing **`GPIO33–37` at `3.3 V` (`38` GPIOs total)**.
- **Direct `OV2640` 24-Pin DVP Camera (`Zero HX6538-A`):** Drops `U16` (`HX6538-A`), `Y2`, `U19` (`W25Q16`), `U20` (`1.8 V`), and `U22` (`1.5 V`); adds **`J6` `FPC-05F-24PH15`** (`C2856821`, `844` stock, `1.50 mm` H, `SCH_ESP32-S3-EYE-MB V2.2` pinout) + **`U27` `XC6206P122MR`** (`C2827649`, `14,527` stock, `1.2 V` `DVDD`) + `+3V3_CAM` `DOVDD` + `U21` (`2.8 V` `AVDD`). `OV2640` `SCCB` (`0x30`) sits behind **`U25` `Ch1` (`SD1/SC1`)** with `4.7 kΩ` pull-ups to switched `+3V3_CAM` so unpowered `OV2640` never clamps `I2C0`.
- **Dual Expander & Conflict-Free `38`-GPIO Map:** Adds **`U26` (`PCA9535AHF,128` @ `0x21`, `C2669654`, `103` stock)** sharing `U15`'s feeder (`INT#` wired-OR to `GPIO11`), holding `SW1_TALK_N`, `SW2_SNAP_N`, `MODEM_PWRKEY_CTL`, `FP_CS_N`, `CAM_PWDN`, and `CAM_RST_N`. Dropping `UART1 RTS/CTS` (`2-wire` `TX/RX`) frees `GPIO18` & `GPIO45` for a **dedicated `SPI3_HOST`** (`GPIO2` `MOSI`, `GPIO18` `MISO`, `GPIO45` `SCLK` `10 kΩ` PD Mode 0) for `FP1`, while **`GPIO1` stays dedicated native RTC-wake `SW4_PWR_N`**.
- **Instant-Ship NA LTE Antenna (`J3` + `B2`) & `0.80 mm` 6L Special:** Populates **`J3` (`U.FL`, `C88373`)** for bench **`B2` `ZIISOR TX4G-FPC-4015`** (`C454896`, `517` stock, `$0.385`) inside the `6.70 mm` L-RF pocket (`NN03-310` kept DNP). On JLCPCB's `0.80 mm` 6L Prototype Special (`54.0 × 54.0 × 6.30 mm` modem zone / `5.80 mm` batt bay): **`$675.14` (`$135.03/ea`) @ Q5 | `$1,081.03` (`$108.10/ea`) @ Q10 | `$2,306.17` (`$92.25/ea`) @ Q25** pure JLCPCB (`-$70.27` @ Q5 vs `Opt 2A`); **`$1,084.85 / $1,798.86 / $3,290.09`** complete hardware kit (`-$77.39 / -$159.68 / -$354.58` vs `Opt 2A`).



