# Charm Rev A.1 (8-Layer `JLC08101H-3313` + Concept A `Bronto Pebble`) — Final US Shopping List & JLCPCB Checkout Guide

Live-verified **Fri Dec 18, 2026 PT (`2026-12-19Z`)** against Charm Rev A.1 Wave 0 Architecture, BOM & Stackup Lock (`charm-rev-a1-wave0-lock/v5`, `kn-039084` v5), [Complete BOM](BOM.md) ([`hardware/bom.csv`](../hardware/bom.csv)), and [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv) (Wave 2 regenerates `hardware/kicad/fab/*` onto the `35.10 × 52.50 mm` PCB; Wave 3 updates [`hardware/enclosure/BOM-enclosure.csv`](../hardware/enclosure/BOM-enclosure.csv) & STLs).

- **Board Spec:** 8-Layer **`JLC08101H-3313`**, **`1.00 mm`** FR-4, **`ENIG-RoHS`**, **`$0` Epoxy POFV**, `0.20/0.35 mm` Type VII via-in-pad, `±10%` controlled impedance (`35.10 × 52.50 mm` PCB; `70 × 70 mm` breakaway PCBA rails recommended).
- **Rev A.1 Modular Assembly (`kn-039084` v5, NFC Dropped):** `BT1` (`PRT-13851` `400 mAh` + pouch-taped `RT1` `C5439719` `10 kΩ` NTC on `JST ACHR-03V-S` + `SACH-003G-P0.2` 3P `28 AWG` harness) plugs into top-entry, side-feed `J_BT1` (`JST BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705` `1.20 mm` 3P `2.0 A`), `M1` (`LD0832AA-0099F` `C2682305` non-reflow coin LRA) mounts on `ENC-02` at `(32.275, 23.50)` via 3M 9448HK PSA + 2× `B.Cu` wire solder pads (`29.10, 23.00/25.50`), `SPK1` seats on `B.Cu` spring pads, and `B2` (`BW4GFNX39-15B1` `C496569`) snaps onto `J3` U.FL (zero NFC ICs/pogos/coils).
- **Enclosure Spec (`Concept A — Bronto Pebble`):** **`37.60 × 55.00 × 15.80 mm` core** *(overall outer span w/ crest, `S2` south tail boss @ `Y = 55.55 mm` & lanyard lug finalized in Wave 3 CAD rebuild)*, dry indoor-pocketable consumer gadget (**zero** environmental sealing/waterproofing consumables; open acoustic ports for `MK1` and `SPK1`).

---

## Executive Summary — Consolidate Into `3` Core Orders (`1` China Fab + `2` US Carts)

1. **Order 1 — JLCPCB + LCSC (China Fab, `1` Combined Shipment; optional JLC3DP enclosure print):**
   - **8L Bare PCB (`35.10 × 52.50 mm`, `JLC08101H-3313`, `1.00 mm` ENIG+POFV, `±10%` Imp, `70×70 mm` rails):** **`$157.43` @ Q5** live API (`$156.62` bare without rails; same `< 100 × 100 mm` JLCPCB tier).
   - **8L SMT Parts (`83` feeders [`25` Basic + `1` Preferred `C25118` + `57` Extended], `239` populated placements, `0` consignment):** **`$90.61/bd`** (`$453.04` @ Q5 in [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv); `87/87` populated+loose LCSC SKUs [`90/90` incl. DNP-only] live in stock, `0` OOS).
   - **Estimated JLCPCB Turnkey PCBA Checkout ([`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv), published schedule incl. `$173.65` NRE + `$17.44` labor; finalized at web checkout upon Wave 2 BOM+CPL upload):** **`$801.56` @ Q5 (`$160.31/bd`)** w/ `70×70` rails (**`$800.75` / `$160.15/bd`** bare; `$1,254.20` @ Q10; `$2,579.95` @ Q25).
   - **`+ 4` Loose LCSC Assembly Parts (`SPK1` spring speaker, `B2` U.FL FPC, `RT1` pouch NTC bead, and non-reflow hand-soldered `M1` coin LRA — shipped from LCSC):** **`$3.35`** (`1×`) / **`$16.73`** (`5×` Q5, `$3.35/bd`).
2. **Order 2 — Mouser US (+ Newark US for `SACH` Crimp Contacts) — `BT1` `400 mAh` LiPo & `JST ACH` 3P Harness:**
   - **`BT1`** (SparkFun `PRT-13851` / Data Power `DTP502535` `3.7 V 400 mAh` PCM LiPo, Mouser **`474-PRT-13851`**, `295` in stock US: `$8.17` Q1 / `$40.85` Q5) + **`JST ACHR-03V-S`** 3P `1.20 mm` housing (Mouser **`306-ACHR-03V-S`**, `2,548` stk: `$0.13` Q1 / `$0.65` Q5) + **`3× JST SACH-003G-P0.2`** `28–30 AWG` crimp contacts (Newark **`34P1512`**, `19,036` stk: `$0.36` Q1 / `$1.79` Q5 [`$2.38` for 20× w/ spares]): **`$8.66`** (`Q1`) / **`$43.29`** (`Q5`, `$8.66/bd`).
3. **Order 3 — Amazon US (`amazon.com` — `1` Consolidated Prime FBA Cart):**
   - **`DISP1` + `TP1`** (Waveshare `1.78"` AMOLED donor `B0DSVK5576`, `$39.99`) + **`CAM1`** (`OV5640-FF` `69°` low-profile `B0GJHXR8GJ`, `$9.99`) + **Complete Bucket 5 Mechanical Kit** (`HW-01A/B` `M1.4×6.0` & `M1.4×3.0` 304 SS screws, `HW-02` quartz window, `HW-03/04` 1-mil Kapton, `HW-05` 5 mm foam, `HW-06` 0.5 mm Poron, `HW-07` `3M 467MP`, `HW-08` stretch-release battery strips, optional `HW-09` charm lanyard & `J8` 4FF Nano-SIM): **`$124.01` core** (`$133.40` w/ lanyard + SIM) for `1` build, or **`$323.93` core** (`$333.32` w/ lanyard + SIM) for `5` builds.
4. **Optional Order 4 — Home 3D Printing (`4`-Slot Bambu X1C + AMS Neat ASA, `0%` CF/GF RF-Safe — ONLY if not printing at JLC3DP):**
   - **West3D (Oregon, US — Free US Shipping on Ambrosia ASA):** **`$91.96`** list (**`$87.36`** w/ 5% 4-spool discount) — all 4 earth-clay Dinobot colors in stock!
   - **Polymaker US (Free US Shipping over `$49`):** **`$105.96`** — all 4 Made-in-USA ASA spools in stock (`PF01007`, `PF01006`, `PF01032`, `PF01001`).

---

## 1. Order 1 — JLCPCB 8-Layer PCBA + `4` Loose LCSC Assembly Parts (`SPK1`, `M1`, `B2`, `RT1`; NFC Dropped)

### 1.1 Exact JLCPCB Checkout Parameters ([`hardware/kicad/fab/`](../hardware/kicad/fab/))
Upload [`charm_rev_a_gerbers.zip`](../hardware/kicad/fab/charm_rev_a_gerbers.zip), [`charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv), and [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv) at https://cart.jlcpcb.com/quote with these exact settings:

| Parameter | Required Checkout Setting | Live Receipt / Engineering Reason |
|---|---|---|
| **Layers / Stackup** | **8 Layers** — **`JLC08101H-3313`** (`1.00 mm`) | Monolithic `In1.Cu` + `In6.Cu` GND planes; `78.4 µm` outer prepreg (`50 Ω` CPWG = `0.115 mm`, `90 Ω` USB = `0.115/0.105 mm`) |
| **Board Size / Rails** | `35.10 × 52.50 mm` w/ **`70 × 70 mm` breakaway edge rails** | Required for JLCPCB Standard Double-Sided PCBA minimum size (`+$0.81` @ Q5: **`$157.43`** vs `$156.62` bare) |
| **Surface Finish** | **`ENIG-RoHS`** (`1U"` gold) | Flat pads required for `0.40 mm` `DSBGA-4` (`U18/U24/U28`) & `0.50 mm` `FBGA-153` (`U_EMMC1`) |
| **Via Covering (POFV)** | **`Epoxy Filled & Capped` (`$0.00` FREE)** | IPC-4761 Type VII `0.20/0.35 mm` via-in-pad. **Never** pick Copper-Paste Filled (`+$334.88` trap!) |
| **Min Via / Impedance** | **`0.20 mm` hole (`0.35 mm` pad)** + **`±10%` Impedance Control** | Included in live **`$156.62` / `$157.43`** Q5 quote (`ENIG` + `0.20 mm` via + `±10%` impedance + `$0` POFV) |
| **PCBA Type / Sides** | **Standard PCBA — Both Sides (Top + Bottom)** | `83` SMT feeders (`25` Basic + `1` Preferred `C25118` + `57` Extended), `239` placements, `0` consignment; `10` DNP (`C53/C54/C100/C101/C74/C75/R7/R67/R83/R_ISO4`) |
| **MANDATORY Gate (`F-02` + `F-05`/`F-11`)** | **Hold Until Wave 2/3 & Verify 3D CPL Preview + `J4_CHIRALITY` Before Payment** | Run the 30 s DMM `J4_CHIRALITY` check on harvested `DISP1` (`AXE634124`) and verify Wave 2 EasyEDA-normalized `charm_jlcpcb_cpl.csv` in JLCPCB's 3D viewer before payment across all polarized/multi-pin SMT parts (`Y2` `C7503005`, `Y3` `C48616912`, `F1` `C2650956`, `ANT2` `C581402`, `ESD_USB1` `C1972959`, `U33` `C5186957`, `U18/24/28` `C2655476`, `U21` `C2863639`, `U27` `C2867152`, `CBULK1..5`, `J1`, `J3`, `J4`, `J6`, `J8`, `J_BT1` `C5118705`, `SW3`, ICs; non-reflow `M1` is excluded from SMT CPL and hand-soldered post-reflow) |

### 1.2 Live-Verified Bare PCB & LCSC SMT Parts vs. Published-Schedule PCBA Estimate
Because JLCPCB's unauthenticated quote API returns `smtPriceInfo: null` until BOM/CPL upload, **live-verified hard costs** and **published-schedule PCBA assembly fees** are reported separately ([`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv)):

| Cost Component | Status | Q5 (`5` bds) | Q10 (`10` bds) | Q25 (`25` bds) | Q50 (`50` bds) |
|---|---|---:|---:|---:|---:|
| **8L Bare PCB** (`35.10×52.50 mm`, `JLC08101H-3313`, `1.00 mm` ENIG+POFV+Imp10%; `<100×100 mm` tier) | **Live API (`Dec 15`)** | `$156.62` | `$187.01` | `$223.70` | `$232.07` |
| **8L Bare PCB w/ `70×70 mm` Breakaway Rails** *(recommended for PCBA, `+$0.81` @ Q5)* | **Live API (`Dec 15`)** | **`$157.43`** | *(~$188 est)* | *(~$225 est)* | *(~$233 est)* |
| **LCSC SMT Parts (`239` placements across `83` feeders [`25B+1Pref+57E`], `83/83` in stock)** | **Live LCSC (`quotes-v6.csv`)** | **`$453.04`** (`$90.61/bd`) | `$858.66` (`$85.87/bd`) | `$2,115.90` (`$84.64/bd`) | — |
| **Published-Schedule JLCPCB Turnkey PCBA Total** *(incl. `$173.65` setup/feeders/stencil NRE + `$17.44`/`$34.88`/`$66.70` placement & BGA X-ray labor; finalized at web checkout)* | **Schedule Est. (`quotes-v6.csv`)** | **`$800.75`** bare / **`$801.56`** w/ rails (`$160.31/bd`) | **`$1,254.20`** (`$125.42/bd`) | **`$2,579.95`** (`$103.20/bd`) | — |

- **Live LCSC Stock Audit (`87/87` populated+loose SKUs [`90/90` incl. DNP-only] in stock, `0` OOS — `2026-12-19`):**
  - `87 / 87` populated+loose JLCPCB/LCSC SKUs verified live in stock (`M1` loose `LD0832AA-0099F` `C2682305` `761` stk; `J_BT1` `BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705` `4,947` stk; `RT1` `C5439719` `5,048` stk; `U3` `EG800Q-NA` `C20068931` `253` stk; NFC removed).
  - **Stock Watchlist (`< 100` pcs):**
    1. `U15`/`U26` `PCA9535AHF,128` (`C2669654`, `2/bd` SMT): **`99` in stock** — safe through **Q49** (`10` pcs Q5 / `50` pcs Q25); for **Q50+**, substitute drop-in `TCA9535RTWR` (**`C129354`**, **`5,526` in stock**).

### 1.3 `4` Loose LCSC Assembly Parts (Live LCSC Stock — `2026-12-19`; NFC Removed in Rev A.1)
Ordered loose from LCSC (`0` SMT feeder fee; co-order optional loose `JST ACHR-03V-S` + `SACH-003G-P0.2` leads & Murata `LQG15HS` `C77106/C77107/C86061/C86064` VNA kit):

| RefDes | Part / MPN | LCSC SKU | Live Stock (`Dec 19`) | Unit Price (`1+`) | Q1 · Q5 Ext | Mechanical Interface & Notes | Direct Verified Links |
|---|---|---|---:|---:|---:|---|---|
| **`SPK1`** | Dragonstate `HDK-150808ZA-8P` (`15×8×2.5 mm`, `8 Ω 0.8 W`) | **`C52164134`** | **`111`** | `$1.5160` | `$1.52` · **`$7.58`** | Seats onto `B.Cu` spring pads (`19.30, 7.55`); preloaded by `HW-06` `0.45 mm` Poron pad | [LCSC](https://www.lcsc.com/product-detail/C52164134.html) · [JLCPCB](https://jlcpcb.com/partdetail/C52164134) |
| **`M1`** | LEADER `LD0832AA-0099F` (`Ø8.0×3.25 mm`, `1.8 Vrms` `235 Hz` Coin LRA) | **`C2682305`** | **`761`** | `$1.1576` | `$1.16` · **`$5.79`** | **NON-REFLOW** (storage `≤ 70°C`, excluded from SMT CPL); mounts via 3M 9448HK PSA on `ENC-02` east bay (`32.275, 23.50`), 32 AWG leads hand-soldered to 2× `B.Cu` `1.60×1.20 mm` wire pads (`29.10, 23.00/25.50`; `U12` closed-loop LRA) | [LCSC](https://www.lcsc.com/product-detail/C2682305.html) · [JLCPCB](https://jlcpcb.com/partdetail/C2682305) |
| **`B2`** | Bat Wireless `BW4GFNX39-15B1` (`39.6×14.5×0.20 mm`, `120 mm` `RG1.13` + IPEX-1) | **`C496569`** | **`3,217`** | `$0.5906` | `$0.59` · **`$2.95`** | Sticks to west inner wall (`Y = 11.60..51.70`, clear of `CAM1`); snaps onto `J3` U.FL (`≥ 824 MHz` preferred LTE bands + quad-GNSS via `F1` `C2650956`) | [LCSC](https://www.lcsc.com/product-detail/C496569.html) · [JLCPCB](https://jlcpcb.com/partdetail/C496569) |
| **`RT1`** | SURGING `MF52B103F3950L100` (`10 kΩ ±1%`, `B = 3950 K` Pouch NTC Bead) | **`C5439719`** | **`5,048`** | `$0.0813` | `$0.08` · **`$0.41`** | Kapton-taped to `BT1` south PCM shoulder (`J_BT1` `Pin 2 = BQ_TS` ↔ `Pin 1 = GND`; onboard `R7` `C77131` DNP) | [LCSC](https://www.lcsc.com/product-detail/C5439719.html) · [JLCPCB](https://jlcpcb.com/partdetail/C5439719) |
| **Subtotal** | **All `4` Loose LCSC Parts** | — | **4/4 In Stock** | **`$3.35 / bd`** | **`$3.35`** · **`$16.73`** | NFC deleted per `kn-039046` (`-$3.643/bd` total NFC BOM saved per `kn-039084` v5) | — |

---

## 2. Order 2 — Mouser US (+ Newark US) — `BT1` `400 mAh` LiPo & `JST ACH` 3-Pin Mating Harness

| RefDes | Product & Exact Spec | Live SKU | Live Stock (`Dec 19`) | Unit Price (`Q1` · `Q5`) | Rev A.1 Fit & Polarity Verification | Verified URL |
|---|---|---|---:|---:|---|---|
| **`BT1`** | **SparkFun `PRT-13851` / Data Power `DTP502535` `3.7 V 400 mAh` PCM LiPo (`5.2 × 25.5 × 37.0 mm` max, `DW01+`/`8205`)** | **`474-PRT-13851`** *(Alt-1: Renata `ICP582930PR-01` `450 mAh` IEC 62133-2, DigiKey `966-ICP582930PR-01-ND`; Alt-2: Adafruit `1578` `500 mAh`)* | **`295` in stock US** *(Mouser)* | **`$8.17`** · **`$40.85`** | Mates top-entry, side-feed `J_BT1` (`JST BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705`, `1.20 mm` 3P, `2.0 A` @ 28 AWG, `1.40 mm` H): **JST `Pin 1 = GND Black (-)`, `Pin 2 = BQ_TS (RT1 C5439719 10k NTC)`, `Pin 3 = +VBAT Red (+)`** — always DMM-confirm polarity before terminating `25 mm` 28 AWG harness. Charged at `270 mA` typ / `298 mA` max (`0.67C`/`0.75C`, `USB500` `450–500 mA` + `4.50 V` `VIN-DPM`) by `U5` `BQ24074` with `RT1` pouch NTC + firmware `U26 P1.1 CHG_CE` `43.0°C` inhibit (`40.0°C` resume). | https://www.mouser.com/ProductDetail/SparkFun/PRT-13851 |
| **`J_BT1` Housing** | **JST `ACHR-03V-S`** `1.20 mm` 3-Circuit Socket Housing (`1/bd`) | **Mouser `306-ACHR-03V-S`** *(Newark `2,500` @ `$0.102 @100`; Verical `19,299`)* | **`2,548` in stock US** *(Mouser)* | **`$0.13`** · **`$0.65`** | Mates `J_BT1` `BM03B-ACHSS-GAN-ETF(LF)(SN)` (`C5118705`, `1.40 mm` mated height, `2.0 A` AC/DC w/ 28 AWG). | https://www.mouser.com/ProductDetail/JST-Commercial/ACHR-03V-S |
| **`J_BT1` Contacts** | **JST `SACH-003G-P0.2`** Gold-Flash Crimp Socket Contact, `AWG #30–#28` (`Ø0.50–0.63 mm` ins., `3/bd`) | **Newark `34P1512`** *(Verical `76,743`; `$0.119/ea` @1)* | **`19,036` in stock US** *(Newark)* | **`$0.36`** (`3×`) · **`$1.79`** (`15×`) | Crimp `Pin 1` (`BT1 -` + `RT1` return), `Pin 2` (`RT1` `BQ_TS`), `Pin 3` (`BT1 +` `25 mm` 28 AWG); order `20×` (`$2.38`) for crimp spares. | https://www.newark.com/jst-japan-solderless-terminals/sach-003g-p0-2/contact-socket-30-28awg-crimp/dp/34P1512 |
| **Subtotal** | **`BT1` + 3P `JST ACH` Mating Harness** | — | **3/3 In Stock US** | **`$8.66`** · **`$43.29`** | `$8.17` cell + `$0.49` housing/contacts per unit | — |

---

## 3. Order 3 — Amazon US (`amazon.com` — Consolidated Display + Camera + Bucket 5 Mechanical Hardware + SIM)

Consolidates `DISP1`, `CAM1`, and **100% of Concept A `Bronto Pebble` Bucket 5 non-printed hardware** (zero waterproofing consumables!) into a single US checkout:

| Ref / ID | Part & Exact Spec | ASIN / SKU | Live Stock & US Fulfillment (`Dec 15`) | Live Price | Qty Needed (`Q1` · `Q5`) | Engineering Fit & Verified Alternatives | Verified URL |
|---|---|---|---|---:|---:|---|---|
| **`DISP1` + `TP1`** | **Waveshare `ESP32-S3-Touch-AMOLED-1.8`** (`DO0180FMST08` `1.78"` `368×448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch, `34P` `0.4 mm` B2B) | **`B0DSVK5576`** | **In Stock** (`Ships from Amazon`, `Sold by waveshare` US FBA) | **`$39.99`** | `1` (`$39.99`) · `5` (`$199.95`) | Unlatch `34P` B2B from Waveshare carrier & mate directly to Charm `J4` (`C49451423` primary / `C6863072` alt). **China direct savings (`-$12/ea`):** [Waveshare Direct](https://www.waveshare.com/esp32-s3-touch-amoled-1.8.htm) **`$27.99`** (no battery, In Stock). *Donor alt:* Waveshare `ESP32-C6-Touch-AMOLED-1.8` [`B0GCMKW68L`](https://www.amazon.com/dp/B0GCMKW68L) (`$41.99` FBA) uses the same `368×448` display if `B0DSVK5576` ever sells out. | https://www.amazon.com/dp/B0DSVK5576 |
| **`CAM1`** | **MusRock `OV5640-FF` `69°` 5MP `24-pin` DVP Camera Module (ESP32/STM32)** | **`B0GJHXR8GJ`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$9.99`** | `1` (`$9.99`) · `5` (`$49.95`) | Low-profile `69°` fixed-focus barrel fits the `8.5 × 8.5 × 5.10 mm` flush CAD envelope (`Z=7.65..12.75`) w/ full `4.88 mm` `HW-05` Poron cushion; mates bottom-contact `J6` (`C2856821`, `k -> 25-k`). **Pinout-verified US alt (`120°`):** [Adafruit `5673`](https://www.adafruit.com/product/5673) (`$19.95`, **`66` in stock**, NYC US; **24/24 pins Eagle `.sch`-verified** — unlatch from breakout ZIF; total CAD pocket from `DISP1` rear `Z=2.75` to `HW-02` glass `Z=13.20` is `10.45 mm`, so trim `HW-05` foam if barrel exceeds `5.10 mm`). *2-pack Amazon `120°` low-distortion alt:* [`B0HHMDFNDL`](https://www.amazon.com/dp/B0HHMDFNDL) (`$22.79` FBA). | https://www.amazon.com/dp/B0GJHXR8GJ |
| **`HW-01A` + `HW-01B`** | **530-pc `304` Stainless Steel Metric Micro Pan-Head Screws (`M1.4 × 3 / 4 / 5 / 6 / 8 mm`)** | **`B0G6Y1DBM4`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$7.99`** | `1` kit *(covers `10+` builds)* | Provides both **`HW-01A` (`2× M1.4 × 6.0 mm` axial)** and **`HW-01B` (`2× M1.4 × 3.0 mm` radial)** in 304 SS. **Preferred plastic thread-forming US alt (McMaster-Carr):** `18-8` SS Torx Plus `IP3`/`T3` Rounded Head for Plastic (`Ø2.35 mm` head, pack of 25) — **`HW-01A` `M1.4×6.0 mm` [`96817A787`](https://www.mcmaster.com/96817A787/) (`$11.24`)** + **`HW-01B` `M1.4×3.0 mm` [`96817A780`](https://www.mcmaster.com/96817A780/) (`$10.42`)** = `$21.66`. **Never drive `6.0 mm` screws into the radial side-locks!** | https://www.amazon.com/dp/B0G6Y1DBM4 |
| **`HW-02`** | **Doklevsli Fused Quartz Optical Disc `Ø8.0 mm × 1.0 mm` (5 pcs)** | **`B0HCLZ74CK`** | **In Stock** *(ships 4–5 days)* | **`$10.94`** | `1` pack *(covers `5` builds)* | Drops into `ENC-05` stepped rebate (`Z=13.20..14.20`) over `ENC-06` black baffle; tack perimeter with `HW-07` (`3M 467MP`). | https://www.amazon.com/dp/B0HCLZ74CK |
| **`HW-03` (`F-05`) + `HW-04`** | **Tapes Master `1" × 36 yd` `1-Mil` Polyimide (`Kapton`) Tape (`2.5 mil = 0.064 mm` total w/ silicone adh)** | **`B006ZFNB2I`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$11.95`** | `1` roll *(covers `50+` builds)* | **1 layer** = `0.064 mm` (`~0.07 mm`) seamless `25.4 mm`-wide **`HW-04`** dielectric over `U3` (`EG800Q-NA`) shield (`23×25 mm`). **2 layers** laminated around `J4` = `~0.14–0.15 mm` **`HW-03` (`F-05` spacer)** behind `DISP1` shield (`Z=2.53..2.68`). *Genuine 3M spec alt:* [`3M 5413` `1"×36yd` `B007Y7I9BE`](https://www.amazon.com/dp/B007Y7I9BE) (`$54.00`). | https://www.amazon.com/dp/B006ZFNB2I |
| **`HW-05`** | **AMZQNART `5 mm` Black High-Density EVA Foam Sheet (`16 × 59 in`)** | **`B0BFQZ6HBL`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$11.99`** | `1` roll *(covers `100+` builds)* | Cut `7.9 × 7.9 mm` block (`5.0 -> 4.88 mm` mild preload at `Z=2.75..7.63`) gently seating `CAM1` into `ENC-06` baffle without loading `J6` FPC. | https://www.amazon.com/dp/B0BFQZ6HBL |
| **`HW-06`** | **DUROCK `0.5 mm` Poron Foam Switch Pads (`120 pcs`)** | **`B0BRC2CX72`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$8.98`** | `1` pack *(covers `100+` builds)* | Genuine `0.5 mm` Poron foam; trim `1` pad to `14.2 × 7.2 mm` (`0.45 mm` compressed preload at `Z=7.25..7.70`) behind `SPK1`. *Alt:* [RUNJRX `0.5 mm` Poron `B09FDZPVTW`](https://www.amazon.com/dp/B09FDZPVTW) (`$9.99` FBA). | https://www.amazon.com/dp/B0BRC2CX72 |
| **`HW-07`** | **`3M 467MP` Clear `2-Mil` Adhesive Transfer Tape (`4" × 5 yd` Roll)** | **`B007Y7CU6E`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$15.99`** | `1` roll *(covers `50+` builds)* | `4"` width cleanly cuts single-piece `1.2 mm`-wide perimeter frames for `1.78"` `DISP1` (`33.6 × 41.2 mm`) in `ENC-01` bezel + `HW-02` window ring. | https://www.amazon.com/dp/B007Y7CU6E |
| **`HW-08`** | **MECCANIXITY Stretch-Release Battery Adhesive Pull-Tab Strips (`10 pcs`)** | **`B0CWQM6SL7`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$6.19`** | `1` pack *(covers `10` builds)* | Trim to `10 × 22 mm` (`0.15 mm` modeled at `Z=7.09..7.24`) between `HW-04` Kapton and `BT1` (`5.50 mm` `DTP502535`) for tool-free battery swap. | https://www.amazon.com/dp/B0CWQM6SL7 |
| **`HW-09`** *(Opt.)* | **BIJIKUS `10 pcs` Nylon Phone Charm Lanyard Straps** | **`B0GXWN8C3M`** | **In Stock** (`Ships from Amazon`, US FBA) | `$4.39` | `1` pack *(optional)* | Loops cleanly through tail hip `Ø2.2 mm` lanyard bore `(-1.75, 43.30)`. *Braided wrist strap alt:* [SURPHY 2-pack `B0CMLSM2Q5`](https://www.amazon.com/dp/B0CMLSM2Q5) (`$9.99` FBA). | https://www.amazon.com/dp/B0GXWN8C3M |
| **`J8` Test SIM** *(Opt.)* | **EIOTCLUB USA 4G/5G IoT Data-Only SIM (Triple-Cut incl. `4FF` Nano-SIM)** | **`B096X8471C`** | **In Stock** (`Ships from Amazon`, US FBA) | `$5.00` | `1` card *(optional)* | Tests `J8` hinged Nano-SIM + `U3` `EG800Q-NA` LTE Cat-1 bis bring-up. *5 GB / 30-day preloaded alt:* [`B09LYLJD2Q`](https://www.amazon.com/dp/B09LYLJD2Q) (`$10.00` FBA). | https://www.amazon.com/dp/B096X8471C |

**Amazon US Cart Subtotal:**
- **`1`-Build Core (`1× DISP1` + `1× CAM1` + Full Bucket 5 Mechanical Kit):** **`$124.01`** (**`$133.40`** with optional lanyard + Nano-SIM).
- **`5`-Build Batch (`5× DISP1` + `5× CAM1` + Shared Bucket 5 Mechanical Kit):** **`$323.93`** (**`$333.32`** with optional lanyard + Nano-SIM).
- *(Subtract **`-$12.00/unit`** if ordering `DISP1` from Waveshare Direct at `$27.99`; add **`+$9.96/unit`** if swapping `CAM1` to Adafruit `5673` at `$19.95`.)*

---

## 4. Optional Order 4 — Enclosure Fabrication (`Concept A: Bronto Pebble`, Neat RF-Safe Polymers)

**RF Safety Hard Rule:** Use **100% neat, unfilled ASA (`0%` CF, `0%` GF)** or **neat MJF PA12** — **never** CF/GF filaments over `ANT2` (`2.4 GHz`) or `B2` (`698–2690 MHz`). Print directly from [`hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf`](../hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) (`10/10` watertight STLs, all flush at `Z = 0.00 mm`, `~5.71 g` printed ASA + `< 6 g` prime tower).

### Option 4A — West3D (Oregon, US — Best Dinobot Earth-Clay Match, Free US Ship on Ambrosia ASA)
All `4` neat ASA spools verified **In Stock** (`Dec 15, 2026 PT`) at **`$22.99`** each — **`$91.96`** list (**`$87.36`** with West3D's `Buy 4+ spools → Save 5%` cart discount!):

| AMS Slot | Concept A Role & Parts | Target Hex | Live SKU & Color | Live Stock & Price | Direct Verified Variant URL |
| :---: |---|---|---|---:|---|
| **1** | **Terracotta Primary** (`ENC-01/02/08/09`) | `#DE7036` | **`AMB1498`** — Ambrosia ASA `KB-3D Orange` (1 kg) | **In Stock** · `$22.99` | https://west3d.com/products/ambrosia-asa-filament-of-the-gods-1kg-bambu-friendly-cardboard-spools-premium-3d-printing-filament?variant=44425275637972 |
| **2** | **Apricot Cream Accent** (`ENC-03/05/07`) | `#F5CBA0` | **`AMB3767SKI`** — Ambrosia ASA `Skin (Light)` (1 kg) | **In Stock** · `$22.99` | https://west3d.com/products/ambrosia-asa-filament-of-the-gods-1kg-bambu-friendly-cardboard-spools-premium-3d-printing-filament?variant=47159814553812 |
| **3** | **Burnt Sienna Detail** (`ENC-04` 5× spots, `ENC-10`) | `#A6481D` | **`AMB5532MIL`** — Ambrosia ASA `Milk Chocolate Brown` (1 kg) | **In Stock** · `$22.99` | https://west3d.com/products/ambrosia-asa-filament-of-the-gods-1kg-bambu-friendly-cardboard-spools-premium-3d-printing-filament?variant=67651409051860 |
| **4** | **Matte Black Optics** (`ENC-06` lens baffle) | `#1E1E22` | **`AMB1492`** — Ambrosia ASA `Black` (1 kg) | **In Stock** · `$22.99` | https://west3d.com/products/ambrosia-asa-filament-of-the-gods-1kg-bambu-friendly-cardboard-spools-premium-3d-printing-filament?variant=44020687274196 |

### Option 4B — Polymaker US (Single-Cart Made-in-USA Neat ASA, Free US Ship > `$49`, **`$105.96`**)
All `4` neat ASA spools verified **In Stock** (`Dec 15, 2026 PT`, `~100 °C` HDT; note Bambu Lab US ASA Black `45101` is currently **Out of Stock** and Bambu does not carry Orange/Sienna ASA):

| AMS Slot | Concept A Role | Live SKU & Color | Store Hex | Live Stock & Price | Direct Verified Variant URL |
| :---: |---|---|---|---:|---|
| **1** | **Terracotta Primary** | **`PF01007`** — Polymaker ASA `Orange` (1 kg) | `#F37716` | **In Stock** · `$26.99` | https://us.polymaker.com/products/asa?variant=39597309231161 |
| **2** | **Apricot Cream Accent** | **`PF01006`** — Polymaker ASA `Natural` (1 kg) | `#DFD3C3` | **In Stock** · `$26.99` | https://us.polymaker.com/products/asa?variant=39574343090233 |
| **3** | **Burnt Sienna Detail** | **`PF01032`** — Polymaker ASA `Army Brown` (1 kg) | `#624234` | **In Stock** · `$26.99` | https://us.polymaker.com/products/asa?variant=40627010109497 |
| **4** | **Matte Black Optics** | **`PF01001`** — Polymaker ASA `Black` (1 kg) | `#17161A` | **In Stock** · `$24.99` | https://us.polymaker.com/products/asa?variant=39574343254073 |

### Option 4C — Outsourced Industrial Print (`JLC3DP` — Add Inside Order 1, `0` Extra Vendors)
Skip home 3DP spools entirely and upload the 10 STLs in [`hardware/enclosure/cad/stl/`](../hardware/enclosure/cad/stl/) (`10` watertight STLs, `5.40 g` PA12) at https://jlc3dp.com/ in **MJF PA12** (neat nylon-12, `~175 °C` HDT, RF-safe; `~$11.50/set` pilot estimate per [`BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md)) or **8001/9000R Tough SLA** (finalize exact price on JLC3DP upload).

---

## 5. Total Budget Rollup (`1`-Build Bring-Up vs. `Q5` Prototype Batch)

| Cart / Order | Vendor Location | Pricing Basis | `1`-Build Bring-Up *(JLCPCB MOQ = `5` PCBs)* | `Q5` Complete (`5` Builds) |
|---|---|---|---:|---:|
| **Order 1A: JLCPCB 8L PCB + SMT PCBA** *(w/ `70×70` rails)* | China (Fab) | Live bare PCB **`$157.43`** (`$156.62` bare) + Live SMT parts **`$453.04`** (`$90.61/bd`) + published-schedule `$173.65` NRE + `$17.44` labor ([`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv): `$800.75` bare / `$801.56` w/ rails; finalized at checkout) | `$801.56` *(est. turnkey Q5; `$800.75` bare)* | **`$801.56`** (`$160.31/bd`; `$800.75` bare) |
| **Order 1B: `4` Loose LCSC Assembly Parts** (`SPK1`, `M1`, `B2`, `RT1`; NFC dropped) | China (LCSC) | Live LCSC retail (`Dec 19`) | `$16.73` *(5× sets w/ spares; `$3.35` for 1×)* | **`$16.73`** (`$3.35/bd`) |
| **Order 2: Mouser + Newark `BT1` + 3P `JST ACH` Harness** (`474-PRT-13851` + `306-ACHR-03V-S` + `3×` `34P1512`) | **US (Mouser / Newark)** | Live US stock (`Dec 19`: `295` / `2,548` / `19,036` stk) | `$8.66` *(`$8.17` `BT1` + `$0.49` plug/contacts)* | **`$43.29`** (`$8.66/bd`: `$40.85` + `$2.44`) |
| **Order 3: Amazon US** (`DISP1` + `CAM1` + Bucket 5 Mech Kit + Lanyard + SIM) | **US (Prime FBA)** | Live store (`Dec 15`, all In Stock) | `$133.40` *(`$124.01` core)* | **`$333.32`** *(`$323.93` core)* |
| **All-In Electronics + Mechanical Hardware** *(excl. shipping & 3DP spools)* | — | Live + JLCPCB schedule est. | **`$960.35`** *(`$959.54` bare; incl. 4 spare PCBAs + 4 spare loose sets)* | **`$1,194.90` (`$238.98/unit`)** *(`$1,110.03` / `$222.01/u` direct-vendor electronics in `quotes-v6.csv`, excl. `$2.44` `JST ACH` harness)* |
| **Optional Order 4: Home 3DP 4-Slot Neat ASA** (`West3D` / `Polymaker US`) | **US (Free Ship)** | Live store (`Dec 15`, 4/4 In Stock) | `+$87.36` (`West3D` 5% off) / `+$105.96` (`Polymaker`) | `+$87.36` / `+$105.96` |

> **Verification Transparency Note:** Live-verified hard JLCPCB + LCSC floor before JLCPCB's web-checkout PCBA setup/feeder/labor fee is **`$627.20`** @ Q5 w/ `70×70` rails (`$157.43` rails bare PCB + `$453.04` [`$90.61/bd`] SMT parts + `$16.73` loose LCSC; `$626.39` bare); the **`$801.56`** (`$800.75` bare) turnkey estimate adds JLCPCB's published Standard Double-Sided PCBA schedule (`$173.65` setup/feeders/stencil NRE + `$17.44` placement/X-ray labor = `$191.09` per [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv); Q10 = `$1,254.20`, Q25 = `$2,579.95`) and will be confirmed to the exact penny on JLCPCB web checkout after Wave 2 regenerates [`charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv) + [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv).
