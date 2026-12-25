# Charm Rev A.1b (8-Layer `JLC08101H-3313` + Slim Option B `Bronto Pebble`) — Final US Shopping List & JLCPCB Checkout Guide

Live-verified **Sun Dec 20, 2026 PT** against Charm Rev A.1d Slim Option B (`247` SMT = `176` Top + `71` Bot / `83` LCSC SKUs; `38.00 × 55.40 × 14.00 mm` Slim Option B enclosure; `EEMB LP402535-PCM` `320/300 mAh` UL1642/62133-2 LiPo; live-verified McMaster-Carr fastener & foam SKUs), [Complete BOM](BOM.md) ([`hardware/bom.csv`](../hardware/bom.csv)), [`hardware/kicad/fab/JLCPCB_ORDER_NOTES.md`](../hardware/kicad/fab/JLCPCB_ORDER_NOTES.md), [`hardware/enclosure/BOM-enclosure.csv`](../hardware/enclosure/BOM-enclosure.csv), and [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv).

- **Board Spec:** 8-Layer **`JLC08101H-3313`**, **`1.00 mm`** FR-4, **`ENIG-RoHS` (`2U"`)**, **`$0` Epoxy POFV**, `0.20/0.35 mm` Type VII via-in-pad, `±10%` controlled impedance (`35.10 × 52.50 mm` PCB, `R = 1.00 mm` corners; `≥ 70 × 70 mm` breakaway stamp-hole PCBA rails with `3` Top / `3` Bot fiducials and routed overhang clearance for `J1` & `SW1..4`/`SW3`).
- **Rev A.1d Modular Assembly (NFC Dropped):** `BT1` (**`EEMB LP402535-PCM`** `320 mAh` nom / `300 mAh` min, `4.0/4.30/4.73 mm` EOL, UL1642 + IEC 62133-2 `MH20555` + pouch-taped `RT1` `C5439719` `10 kΩ` NTC spliced to a pre-crimped `28 AWG` `JST ACHR-03V-S` + `SACH-003G-P0.2` 3P pigtail) plugs into top-entry, side-feed `J_BT1` (`JST BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705` `1.20 mm` 3P `2.0 A`), `M1` (`LD0832AA-0099F` `C2682305` non-reflow coin LRA) mounts on `ENC-02` at `(32.275, 23.50)` via 3M 9448HK PSA + 2× `B.Cu` wire solder pads (`29.10, 23.00/25.50`), `SPK1` pre-sticks onto `ENC-02`'s `Z = 8.55 mm` chimney sealing land (`30%` Poron rim compression), and `B2` (`BW4GFNX39-15B1` `C496569`) snaps onto `J3` U.FL via `3` integral east-wall coax stowage guides (zero NFC ICs/pogos/coils).
- **Enclosure Spec (`Concept A — Slim Option B Bronto Pebble`):** **`38.00 × 55.40 × 14.00 mm` core** (**`-1.80 mm` slimmer** than Rev A.1 `15.80 mm` baseline; `47.45 × 65.90 × 14.00 mm` across external `4× M1.6` heat-set bosses & SW `Ø2.20 mm` lanyard lug), **`9.01 g`** neat ASA (`11/11` zero-support watertight STLs), dry indoor-pocketable consumer gadget (**zero** environmental sealing/waterproofing consumables; open `Ø0.80 mm` `MK1` and `15×Ø1.20 mm` `SPK1` acoustic ports).

---

## Executive Summary — Consolidate Into `3` Core Orders (`1` China Fab + `2` US Carts)

1. **Order 1 — JLCPCB + LCSC (China Fab, `1` Combined Shipment; optional JLC3DP enclosure print):**
   - **8L Bare PCB (`35.10 × 52.50 mm`, `JLC08101H-3313`, `1.00 mm` ENIG+POFV, `±10%` Imp, `≥ 70×70 mm` rails):** **`$157.43` @ Q5** live API (`$156.62` bare without rails; same `< 100 × 100 mm` JLCPCB tier).
   - **8L SMT Parts (`83` feeders [`24` Basic + `1` Preferred + `58` Extended per `quotes-v6.csv`], `247` populated placements [`176` Top + `71` Bot], `0` consignment):** **`$91.95/bd`** (`$459.75` @ Q5 in [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv); `87/87` populated+loose LCSC SKUs live in stock, `0` OOS).
   - **Realistic JLCPCB Turnkey PCBA Checkout (`Q5`):** **`~$884–$914` @ Q5** (`~$177–$183/bd`, accounting for Standard Double-Sided PCBA setup, extended feeder fees, BGA/DSBGA X-ray on `U_EMMC1` + `U18/24/28`, `0.10 mm` nano-coated stencil, and `≥ 70×70 mm` panel rails; published-schedule floor in [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv) is `$808.60` @ Q5, `$1,265.02` @ Q10, `$2,609.05` @ Q25).
   - **`+ 4` Loose LCSC Assembly Parts (`SPK1` spring speaker, `B2` U.FL FPC, `RT1` pouch NTC bead, and non-reflow hand-soldered `M1` coin LRA — shipped from LCSC):** **`$3.35`** (`1×`) / **`$16.73`** (`5×` Q5, `$3.35/bd`).
2. **Order 2 — Mouser / Newark US + McMaster-Carr US — `JST ACH` `28 AWG` Harness & Live-Verified Fasteners/Foam:**
   - **`JST ACHR-03V-S`** 3P `1.20 mm` housing (Mouser **`306-ACHR-03V-S`**: `$0.13` Q1 / `$0.65` Q5) + **`3× JST SACH-003G-P0.2`** `28–30 AWG` contacts (Newark **`34P1512`**: `$0.36` Q1 / `$1.79` Q5) = **`$0.49/bd`** (`$2.44` @ Q5).
   - **McMaster-Carr US (live-verified `2026-12-20`):** **`HW-01` `92000A004`** (`M1.6 × 6.0 mm` 18-8 SS Pan Head Phillips No. 0, `$17.21/100`), **`HW-02` `92120A150`** (`M1.6 × 3.0 mm` brass heat-set inserts, max hole `Ø2.20 mm`, `$24.10/100`), and **`HW-07` `86375K151`** (`3/16"` `4.76 mm` extra-soft polyurethane `CAM1` cushion, `$15.62`) — **`$56.93`** shared pack total (covers `25+` builds; amortized `$3.37/build` excl. lanyard; `BT1` uses `0.00 mm` Z-foam + lateral-only `HW-05` strip cut from Amazon `B0BRC2CX72`!).
3. **Order 3 — Amazon US (`amazon.com` — `1` Consolidated Prime FBA Cart incl. Slim Option B `BT1`):**
   - **`BT1` (`EEMB LP402535-PCM` `320 mAh` nom / `300 mAh` min UL1642+62133-2 LiPo):** **`B08215N9R8`** 1-pk **`$8.99`** (`Q1`) or **`B08HD1N273`** 4-pk **`$24.99`** (`$6.25/cell`; `Q5` = 4-pk + 1-pk = `$33.98` or 2× 4-pk = `$49.98`) — **supersedes `PRT-13851` / `DTP502535`!**
   - **`DISP1` + `TP1`** (Waveshare `1.78"` AMOLED donor `B0DSVK5576`, **`$39.99` primary US FBA**) + **`CAM1`** (`OV5640-FF` `69°` low-profile `B0GJHXR8GJ`, `$9.99`) + **`HW-03/04/06/07`** (`Ø8.0×1.0 mm` quartz, 1-mil Kapton, `0.5 mm` Poron pads, `3M 467MP`, optional `HW-08` lanyard & `J8` Nano-SIM): **`$106.83` core** (`$116.22` w/ lanyard + SIM) for `1` build, or **`$331.74` core** (`$341.13` w/ lanyard + SIM) for `5` builds.
4. **Optional Order 4 — Home 3D Printing (`4`-Slot Bambu X1C + AMS Neat ASA, `0%` CF/GF RF-Safe — ONLY if not printing at JLC3DP):**
   - **West3D (Oregon, US — Free US Shipping on Ambrosia ASA):** **`$91.96`** list (**`$87.36`** w/ 5% 4-spool discount) — all 4 earth-clay Dinobot colors in stock!
   - **Polymaker US (Free US Shipping over `$49`):** **`$105.96`** — all 4 Made-in-USA ASA spools in stock (`PF01007`, `PF01006`, `PF01032`, `PF01001`).

---

## 1. Order 1 — JLCPCB 8-Layer PCBA + `4` Loose LCSC Assembly Parts (`SPK1`, `M1`, `B2`, `RT1`; NFC Dropped)

### 1.1 Exact JLCPCB Checkout Parameters ([`hardware/kicad/fab/`](../hardware/kicad/fab/))
Upload [`charm_rev_a_gerbers.zip`](../hardware/kicad/fab/charm_rev_a_gerbers.zip), [`charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv), and [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv) at https://cart.jlcpcb.com/quote with these exact settings:

| Parameter | Required Checkout Setting | Live Receipt / Engineering Reason |
|---|---|---|
| **Layers / Stackup** | **8 Layers** — **`JLC08101H-3313`** (`1.00 mm`) | Monolithic `In1.Cu` + `In6.Cu` GND planes; **`99.4 µm` (`0.0994 mm`) `3313` outer prepreg** (`ε_r = 4.05`: `50 Ω` CPWG = **`0.150 mm`**, `90 Ω` In2.Cu USB diff = **`0.100 / 0.150 mm`**) |
| **Board Size / Rails** | `35.10 × 52.50 mm` (`R = 1.00 mm` corners) w/ **Panel by JLCPCB (`≥ 70 × 70 mm` breakaway stamp-hole rails)** | Required for JLCPCB Standard Double-Sided PCBA; include **3 Top + 3 Bot optical fiducials** on rails and **routed overhang clearance** at south `J1` (`+0.16 mm`) & east `SW1..4`/`SW3` (`+0.20..+0.27 mm`); Remove Order Number = **Yes** |
| **Surface Finish / Mask** | **`ENIG-RoHS` (`2U"` gold)** + **Green LPI Solder Mask** | Flat pads for `0.40 mm` `DSBGA-4` (`U18/U24/U28`) & `0.50 mm` `FBGA-153` (`U_EMMC1`); Green LPI has tightest JLCPCB mask-dam capability (avoid Matte Black/White) |
| **Via Covering (POFV)** | **`Epoxy Filled & Capped` (`$0.00` FREE)** | IPC-4761 Type VII `0.20/0.35 mm` via-in-pad. **Never** pick Copper-Paste Filled (`+$334.88` trap!) |
| **Min Via / Impedance** | **`0.20 mm` hole (`0.35 mm` pad)** + **`±10%` Impedance Control** | Included in live **`$156.62` / `$157.43`** Q5 bare PCB quote (`ENIG` + `0.20 mm` via + `±10%` impedance + `$0` POFV) |
| **PCBA Tier / Reflow / Stencil (`F-01`)** | **Standard PCBA — Both Sides (Top 1st / Bot 2nd)** · **`0.10 mm` nano-coated stencil** (or `0.12→0.08 mm` Top step-down) · **SAC305 Type-4** · **Mandatory X-ray** (`U_EMMC1`, `U18/24/28`) · **No-wash / Kapton-seal `MK1` port** | `83` SMT feeders (`24` Basic + `1` Preferred + `58` Extended), **`247` placements** (`176` Top + `71` Bot; Rev A.1b adds `U34`/`U35`/`FB2`/`C102..105`/`R86` & `R4=5.1 kΩ` `C25905`), `0` consignment; `10` DNP (`C53/C54/C100/C101/C74/C75/R7/R67/R83/R_ISO4`); see [`JLCPCB_ORDER_NOTES.md`](../hardware/kicad/fab/JLCPCB_ORDER_NOTES.md) §5.1 |
| **MANDATORY Pre-Payment Gate (`NEW-HW-02`)** | **30 s DMM `J4` Chirality Check + Confirm Parts Placement = Yes** | Run the 30 s DMM `J4` CCW chirality + `J4.23/25/29/31` Hi-Z check on physical harvested `DISP1` (`B0DSVK5576`) and verify EasyEDA-normalized `charm_jlcpcb_cpl.csv` (all 57 polarized/keyed parts + `J1`/`J3`/`J6`/`SW3` centroid offsets) in JLCPCB's 3D viewer before payment |

### 1.2 Live-Verified Bare PCB & LCSC SMT Parts vs. Realistic Turnkey PCBA Checkout
Because JLCPCB's unauthenticated quote API returns `smtPriceInfo: null` until BOM/CPL upload, **live-verified hard costs**, **published-schedule floor** ([`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv)), and **realistic Q5 checkout total** are reported separately:

| Cost Component | Status | Q5 (`5` bds) | Q10 (`10` bds) | Q25 (`25` bds) | Q50 (`50` bds) |
|---|---|---:|---:|---:|---:|
| **8L Bare PCB** (`35.10×52.50 mm`, `JLC08101H-3313`, `1.00 mm` ENIG+POFV+Imp10%; `<100×100 mm` tier) | **Live API (`Dec 15`)** | `$156.62` | `$187.01` | `$223.70` | `$232.07` |
| **8L Bare PCB w/ `≥70×70 mm` Breakaway Rails** *(required for PCBA, `+$0.81` @ Q5)* | **Live API (`Dec 15`)** | **`$157.43`** | *(~$188 est)* | *(~$225 est)* | *(~$233 est)* |
| **LCSC SMT Parts (`247` placements across `83` feeders [`24B+1Pref+58E`], `83/83` in stock)** | **Live LCSC (`quotes-v6.csv`)** | **`$459.75`** (`$91.95/bd`) | `$870.50` (`$87.05/bd`) | `$2,143.50` (`$85.74/bd`) | — |
| **Published-Schedule Floor (`quotes-v6.csv`) / Realistic Web Checkout** *(realistic Q5 includes double-sided Standard PCBA setup, extended feeders, BGA/DSBGA X-ray, `0.10 mm` nano-coated stencil & rails)* | **Realistic Q5 Est.** | **`~$884–$914`** *(schedule floor `$808.60`)* | **`~$1,341–$1,371`** *(floor `$1,265.02`)* | **`~$2,685–$2,715`** *(floor `$2,609.05`)* | — |

- **Live LCSC Stock Audit (`87/87` populated+loose SKUs [`90/90` incl. DNP-only] in stock, `0` OOS — `2026-12-20`):**
  - `87 / 87` populated+loose JLCPCB/LCSC SKUs verified live in stock (`M1` loose `LD0832AA-0099F` `C2682305` `761` stk; `J_BT1` `BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705` `4,947` stk; `RT1` `C5439719` `5,048` stk; NFC removed).
  - **Live Low-Stock Watchlist (`F-03`, audited Dec 20, 2026):**
    1. `U15`/`U26` `PCA9535AHF,128` (`C2669654`, `2/bd` SMT): **`87` in stock** — order promptly or substitute pin-for-pin drop-in `TCA9535RTWR` (**`C129354`**, **`>5,000` in stock**).
    2. `SPK1` `HDK-150808ZA-8P` (`C52164134`, `1/bd` loose LCSC): **`126` in stock** — co-order Q5 + spares immediately.
    3. `U3` `EG800QNALC-N03-SNNSA` (`C20068931`, `1/bd` SMT): **`159` in stock** — pre-reserve Q5 at checkout.

### 1.3 `4` Loose LCSC Assembly Parts (Live LCSC Stock — `2026-12-20`; NFC Removed in Rev A.1)
Ordered loose from LCSC (`0` SMT feeder fee; co-order optional loose `JST ACHR-03V-S` + `SACH-003G-P0.2` leads & Murata `LQG15HS` `C77106/C77107/C86061/C86064` VNA kit):

| RefDes | Part / MPN | LCSC SKU | Live Stock (`Dec 20`) | Unit Price (`1+`) | Q1 · Q5 Ext | Mechanical Interface & Notes | Direct Verified Links |
|---|---|---|---:|---:|---:|---|---|
| **`SPK1`** | Dragonstate `HDK-150808ZA-8P` (`15×8×2.5 mm`, `8 Ω 0.8 W`) | **`C52164134`** | **`126`** | `$1.5160` | `$1.52` · **`$7.58`** | Seats onto `B.Cu` spring pads (`19.30, 7.55`); preloaded by `HW-06` `0.45 mm` Poron pad | [LCSC](https://www.lcsc.com/product-detail/C52164134.html) · [JLCPCB](https://jlcpcb.com/partdetail/C52164134) |
| **`M1`** | LEADER `LD0832AA-0099F` (`Ø8.0×3.25 mm`, `1.8 Vrms` `235 Hz` Coin LRA) | **`C2682305`** | **`761`** | `$1.1576` | `$1.16` · **`$5.79`** | **NON-REFLOW** (storage `≤ 70°C`, excluded from SMT CPL); mounts via 3M 9448HK PSA on `ENC-02` east bay (`32.275, 23.50`), 32 AWG leads hand-soldered to 2× `B.Cu` `1.60×1.20 mm` wire pads (`29.10, 23.00/25.50`; `U12` closed-loop LRA) | [LCSC](https://www.lcsc.com/product-detail/C2682305.html) · [JLCPCB](https://jlcpcb.com/partdetail/C2682305) |
| **`B2`** | Bat Wireless `BW4GFNX39-15B1` (`39.6×14.5×0.20 mm`, `120 mm` `RG1.13` + IPEX-1) | **`C496569`** | **`3,217`** | `$0.5906` | `$0.59` · **`$2.95`** | Sticks to west inner wall (`Y = 11.60..51.70`, clear of `CAM1`); snaps onto `J3` U.FL (`≥ 824 MHz` preferred LTE bands + quad-GNSS via `F1` `C2650956`) | [LCSC](https://www.lcsc.com/product-detail/C496569.html) · [JLCPCB](https://jlcpcb.com/partdetail/C496569) |
| **`RT1`** | SURGING `MF52B103F3950L100` (`10 kΩ ±1%`, `B = 3950 K` Pouch NTC Bead) | **`C5439719`** | **`5,048`** | `$0.0813` | `$0.08` · **`$0.41`** | Kapton-taped to `BT1` south PCM shoulder (`J_BT1` `Pin 2 = BQ_TS` ↔ `Pin 1 = GND`; onboard `R7` `C77131` DNP) | [LCSC](https://www.lcsc.com/product-detail/C5439719.html) · [JLCPCB](https://jlcpcb.com/partdetail/C5439719) |
| **Subtotal** | **All `4` Loose LCSC Parts** | — | **4/4 In Stock** | **`$3.35 / bd`** | **`$3.35`** · **`$16.73`** | NFC deleted per `kn-039046` (`-$3.643/bd` total NFC BOM saved per `kn-039084` v5) | — |

---

## 2. Order 2 — Mouser / Newark US — `JST ACH` 3-Pin Mating Harness (`BT1` Moves to Amazon US §3.1)

| RefDes | Product & Exact Spec | Live SKU | Live Stock (`Dec 20`) | Unit Price (`Q1` · `Q5`) | Rev A.1b Fit & Polarity Verification | Verified URL |
|---|---|---|---:|---:|---|---|
| **`J_BT1` Housing** | **JST `ACHR-03V-S`** `1.20 mm` 3-Circuit Socket Housing (`1/bd`) | **Mouser `306-ACHR-03V-S`** *(Newark `2,500` @ `$0.102 @100`; Verical `19,299`)* | **`2,548` in stock US** *(Mouser)* | **`$0.13`** · **`$0.65`** | Mates `J_BT1` `BM03B-ACHSS-GAN-ETF(LF)(SN)` (`C5118705`, `1.40 mm` mated height, `2.0 A` AC/DC w/ 28 AWG). | https://www.mouser.com/ProductDetail/JST-Commercial/ACHR-03V-S |
| **`J_BT1` Contacts / Pigtail** | **JST `SACH-003G-P0.2`** Gold-Flash Crimp Socket Contact, `AWG #30–#28` (`Ø0.50–0.63 mm` ins., `3/bd`) — *or pre-crimped `28 AWG` `JST ACH` pigtail leads* | **Newark `34P1512`** *(Verical `76,743`; `$0.119/ea` @1)* | **`19,036` in stock US** *(Newark)* | **`$0.36`** (`3×`) · **`$1.79`** (`15×`) | **Crimp gauge note (`P2-MECH-04`):** `EEMB LP402535-PCM` ships with a JST-PH2 plug on `26–28 AWG` leads. Crimp `28 AWG` wire (or order pre-crimped `28 AWG` `JST ACH` pigtails from DigiKey) for `Pin 1` (`BT1 -` + `RT1` return), `Pin 2` (`RT1` `BQ_TS`), `Pin 3` (`BT1 +`), and stagger-solder/heat-shrink splice to shortened `BT1` leads in the south bay; order `20×` (`$2.38`) for spares. | https://www.newark.com/jst-japan-solderless-terminals/sach-003g-p0-2/contact-socket-30-28awg-crimp/dp/34P1512 |
| **Subtotal** | **3P `JST ACH` Mating Harness** | — | **2/2 In Stock US** | **`$0.49`** · **`$2.44`** | `$0.49` housing + 3× contacts per unit (`BT1` `LP402535-PCM` in Amazon US Order 3A below) | — |

---

## 3. Order 3 — Amazon US (`amazon.com`) + McMaster-Carr US (`BT1`, Display, Camera & Live-Verified Rev A.1b Mechanical Kit `HW-01..HW-08`)

> **Rev A.1d Hardware Guardrail (`F-02`):** Rev A.1d Slim Option B (`38.00 × 55.40 × 14.00 mm`) uses **`BT1` EEMB `LP402535-PCM`** (`320/300 mAh`, `4.0/4.30/4.73 mm` EOL, UL1642+62133-2), **`4×` McMaster `92000A004` (`M1.6 × 6.0 mm` Pan-Head Phillips No. 0)**, **`4×` McMaster `92120A150` (`M1.6 × 3.0 mm` brass heat-set inserts, max hole `Ø2.20 mm`)**, **`HW-04` `0.114 mm` (`1-mil` `0.064 mm` polyimide `B006ZFNB2I` + `2-mil` `0.050 mm` 3M `467MP` transfer PSA `B007Y7CU6E`, `0.00 mm` Z-foam above `BT1`)**, **`HW-05`/`HW-06` Amazon `B0BRC2CX72` (`0.50 mm` Poron sheet for `1×` `MK1`, `2×` stacked `SPK1`, `2×` stacked lateral `BT1` west strip, & `3×` stacked `HW-05b` south overhang pad)**, and **`HW-07` McMaster `86375K151` (`3/16"` extra-soft `CAM1` cushion)** — synced 1:1 with [`hardware/enclosure/BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md). **Do NOT order superseded `PRT-13851`, `M1.4` screws, `86375K161` rear Z-foam, or `5 mm` EVA foam!**

### 3.1 Amazon US Prime FBA Cart (`BT1`, `DISP1`, `CAM1`, `HW-03`, `HW-04` Kapton, `HW-06`, `HW-07` 467MP, Optional `HW-08` & SIM)

| Ref / ID | Part & Exact Spec | ASIN / SKU | Live Stock & US Fulfillment | Live Price | Qty Needed (`Q1` · `Q5`) | Engineering Fit & Verified Alternatives | Verified URL |
|---|---|---|---|---:|---:|---|---|
| **`BT1`** | **EEMB `LP402535-PCM` `3.7 V 320 mAh` nom / `300 mAh` min UL 1642 + IEC 62133-2 (`MH20555`) PCM LiPo (`4.0/4.30 × 25.5 × 37.0 mm` max, `4.73 mm` `+10%` EOL, `2C` cont)** | **`B08HD1N273`** *(4-pk `$24.99` = `$6.25/ea`)* / **`B08215N9R8`** *(1-pk `$8.99`)* | **In Stock** (`Ships from Amazon`, EEMB Direct US FBA) | **`$8.99`** *(1-pk)* / **`$24.99`** *(4-pk)* | `1` (`$8.99`) · `5` (`$33.98`: 4-pk + 1-pk) | **Slim Option B Tier-3 LiPo** (`-1.80 mm` thinner enclosure!). Re-terminate factory JST-PH2 onto `JST ACHR-03V-S` (`Pin 1 = GND BLK`, `Pin 2 = BQ_TS RT1 C5439719`, `Pin 3 = +VBAT RED`); DMM-verify polarity! Charged at **`174.5 mA` typ / `193.1 mA` max** (`0.644C` min-cap via `R4 = 5.1 kΩ` `C25905`) by `U5` `BQ24074` + `43.0 °C` FW guard. | https://www.amazon.com/dp/B08HD1N273 |
| **`DISP1` + `TP1`** | **Waveshare `ESP32-S3-Touch-AMOLED-1.8`** (`DO0180FMST08` `1.78"` `368×448` QSPI AMOLED + `2.5D` CG + `FT3168`/`CST820` touch, `34P` `0.4 mm` B2B) | **`B0DSVK5576`** | **Primary In Stock** (`Ships from Amazon`, `Sold by waveshare` US FBA) | **`$39.99`** | `1` (`$39.99`) · `5` (`$199.95`) | Unlatch `34P` B2B from Waveshare carrier & mate directly to Charm `J4` (`C49451423` primary / `C6863072` alt) after the 30 s DMM chirality check. **[Waveshare Direct](https://www.waveshare.com/esp32-s3-touch-amoled-1.8.htm) (`$27.99`) is currently Backordered — use Amazon US FBA `B0DSVK5576` as primary.** *Donor alt:* Waveshare `ESP32-C6-Touch-AMOLED-1.8` [`B0GCMKW68L`](https://www.amazon.com/dp/B0GCMKW68L) (`$41.99` FBA). | https://www.amazon.com/dp/B0DSVK5576 |
| **`CAM1`** | **MusRock `OV5640-FF` `69°` 5MP `24-pin` DVP Camera Module (ESP32/STM32)** | **`B0GJHXR8GJ`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$9.99`** | `1` (`$9.99`) · `5` (`$49.95`) | Low-profile `69°` fixed-focus barrel fits the `8.5 × 8.5 × 5.10 mm` flush Slim B CAD envelope back-preloaded by `HW-07` `4.76 mm` (`3/16"`) extra-soft foam (`Z=2.74..6.91`, `5.2×5.2 mm`, `12.4%` compression); mates bottom-contact `J6` (`C2856821`, `k -> 25-k`, gentle oblique Z-pleat for `+3.95 mm` `ΔX`). **Pinout-verified US alt (`120°`):** [Adafruit `5673`](https://www.adafruit.com/product/5673) (`$19.95`, NYC US; 24/24 pins `.sch`-verified). *2-pack Amazon `120°` alt:* [`B0HHMDFNDL`](https://www.amazon.com/dp/B0HHMDFNDL) (`$22.79` FBA). | https://www.amazon.com/dp/B0GJHXR8GJ |
| **`HW-03`** | **Doklevsli Fused Quartz Optical Disc `Ø8.0 mm × 1.0 mm` (5 pcs)** | **`B0HCLZ74CK`** | **In Stock** *(ships 4–5 days)* | **`$10.94`** | `1` pack *(covers `5` builds)* | Top-in `+Z` install (`Z=13.00..14.00`) onto `ENC-02`'s solid `0.83 mm` `-Z` shelf (`Z=12.15..12.98`, `Ø7.00` bore) inside flush `ENC-05` cream ring; bond perimeter with `HW-07` `3M 467MP`. | https://www.amazon.com/dp/B0HCLZ74CK |
| **`HW-04` (Kapton)** | **Tapes Master `1" × 36 yd` `1-Mil` Polyimide (`Kapton`) Tape (`2.5 mil = 0.064 mm` w/ silicone adh)** | **`B006ZFNB2I`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$11.95`** | `1` roll *(covers `50+` builds)* | Apply `1-mil` Kapton (`0.064 mm`) + `2-mil` **3M `467MP`** transfer PSA (`0.050 mm`, `B007Y7CU6E` below; **`0.114 mm`** total `< 0.160 mm` WC, `Z=7.62..7.734`) over `U3` shield as `HW-04` dielectric/thermal barrier & pouch anchor for `LP402535-PCM`, plus `BT1` south pull-tab (`J8` SIM access), `RT1` pouch taping, and `B2` coax S-loop tack. *Genuine 3M alt:* [`3M 5413` `B007Y7I9BE`](https://www.amazon.com/dp/B007Y7I9BE). | https://www.amazon.com/dp/B006ZFNB2I |
| **`HW-05` / `HW-06`** | **DUROCK `0.5 mm` Poron Foam Switch Pads (`120 pcs`, `~15 × 16 mm` each)** | **`B0BRC2CX72`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$8.98`** | `1` pack *(covers `100+` builds)* | Single `0.50 mm` Poron pack serves all 4 locations: **`2×` stacked (`1.00 mm`)** for `SPK1` open-window gasket (`14.6 × 7.6 mm`, `12.2 × 5.6` cutout, **`30.0%` compression** to `0.70 mm` on `Z=8.55` land), **`1×` (`0.50 mm`)** for `MK1` `B.Cu` coupler ring (**`24.0%` compression** to `0.38 mm` on `Z=5.55` L-boss), **`2×` stacked (`1.00 mm`)** for `HW-05` **lateral** `BT1` west anti-rattle strip (`33.5 × 3.8 mm`, cut as 2–3 butt-joined segments from `~15 × 16 mm` pads or continuous `0.50 mm` sheet, `X=0.95..1.58`, **`37%` nom / `30%` WC** compression), and **`3×` stacked (`1.50 mm`)** for `HW-05b` south overhang support pad under `HW-04` over `J8` (`10.0 × 8.5 mm`, `32.7%` compression; `0.00 mm` Z-foam above `BT1`!). | https://www.amazon.com/dp/B0BRC2CX72 |
| **`HW-07` (467MP PSA)** | **`3M 467MP` Clear `2-Mil` (`0.05 mm`) Adhesive Transfer Tape (`4" × 5 yd` Roll)** | **`B007Y7CU6E`** | **In Stock** (`Ships from Amazon`, US FBA) | **`$15.99`** | `1` roll *(covers `50+` builds)* | `ENC-01` reinforced `≥ 0.85 mm` `DISP1` bezel PSA (`Z=1.50..1.55`) + `HW-04` `BT1` front pouch anchor (`0.050 mm` transfer PSA on `1-mil` Kapton) + `HW-03` quartz window ring + `HW-06` PSA lamination. | https://www.amazon.com/dp/B007Y7CU6E |
| **`HW-08`** *(Opt.)* | **BIJIKUS `10 pcs` Nylon Phone Charm Lanyard Straps (`Ø1.8 mm`)** | **`B0GXWN8C3M`** | **In Stock** (`Ships from Amazon`, US FBA) | `$4.39` | `1` pack *(optional)* | Loops cleanly through SW-hip `Ø2.20 mm` lanyard eyelet `@ (-1.80, 45.00)` (`≥ 1.50 mm` ASA wall). *Braided wrist strap alt:* [SURPHY 2-pack `B0CMLSM2Q5`](https://www.amazon.com/dp/B0CMLSM2Q5) (`$9.99` FBA). | https://www.amazon.com/dp/B0GXWN8C3M |
| **`J8` Test SIM** *(Opt.)* | **EIOTCLUB USA 4G/5G IoT Data-Only SIM (Triple-Cut incl. `4FF` Nano-SIM)** | **`B096X8471C`** | **In Stock** (`Ships from Amazon`, US FBA) | `$5.00` | `1` card *(optional)* | Tests `J8` hinged Nano-SIM + `U3` `EG800Q-NA` LTE Cat-1 bis bring-up. *5 GB / 30-day preloaded alt:* [`B09LYLJD2Q`](https://www.amazon.com/dp/B09LYLJD2Q) (`$10.00` FBA). | https://www.amazon.com/dp/B096X8471C |

### 3.2 McMaster-Carr US — Live-Verified Rev A.1b Slim B Fasteners (`HW-01`, `HW-02`) & Polyurethane Foam (`HW-07`)

Every McMaster-Carr SKU and price below was verified live on `mcmaster.com` on `2026-12-20`.

| Ref / ID | Exact Rev A.1b Spec (Synced w/ `BOM-enclosure.md`) | Live-Verified McMaster-Carr SKU & Price | Qty / Build | Bench Notes |
|---|---|---|---:|---|
| **`HW-01`** | **`M1.6 × 0.35 × 6.0 mm` Pan-Head Phillips Screw** (18-8 SS, No. 0 drive, `Ø3.20 × 1.40 mm` head, shank `Z=3.20..9.20`, `3.00 mm = 1.88D` engagement + `0.60 mm` bottoming margin) | **McMaster-Carr [`92000A004`](https://www.mcmaster.com/92000A004/)** (`$17.21` / 100) · *Black-oxide alt:* `95836A202` (`$17.63` / 50) · *Hex-socket alt:* `91292A263` (`$15.56` / 100) | `4` | Drives into `S1..S4` (`0.10–0.12 N·m` X-pattern) after Guided Parallel `-Z` Clam-Close. |
| **`HW-02`** | **`M1.6 × 0.35 × 3.0 mm` Standard-Profile Brass Heat-Set Insert** (max hole `Ø2.20 mm` / 44 Ga., staked in `ENC-01` `Ø2.18 mm` pilot bore `Z=2.60..6.30`, insert `Z=3.20..6.20`, `1.09 mm` wall) | **McMaster-Carr [`92120A150`](https://www.mcmaster.com/92120A150/)** (`$24.10` / 100) | `4` | Stake flush to `Z = 6.20 mm` (preserves `0.60 mm` bottom relief + `1.15 mm` blind floor `Z=1.45..2.60`); chase threads with an `M1.6` bottoming tap post-stake. |
| **`HW-07` `CAM1` Cushion** | **`3/16"` (`4.76 mm`) Extra-Soft Resilient Polyurethane Foam Sheet** (`12"×12"`, `15 lb/ft³`, `6 psi`, UL 94 HBF, `CAM1` back-preload block) | **McMaster-Carr [`86375K151`](https://www.mcmaster.com/86375K151/)** (`$15.62` / 12"×12" sheet) | `1` sheet | Cut **`5.2 × 5.2 mm`** (`27.0 mm²`) block; compresses **`12.4%`** to `4.17 mm` (`Z=2.74..6.91`) through `9×9 mm` PCB cutout to seat `CAM1` into `ENC-02` turret (gentle preload distributed onto `DISP1` rear steel backplate). |

**Order 3 Subtotals:**
- **Amazon US Cart (`1`-Build Core incl. `BT1` 1-pk):** **`$106.83`** (**`$116.22`** w/ optional `HW-08` lanyard + `J8` Nano-SIM); **`5`-Build Batch (incl. `BT1` 4-pk + 1-pk):** **`$331.74`** (**`$341.13`** w/ lanyard + SIM).
- **McMaster-Carr US (`HW-01`, `HW-02`, `HW-07`):** **`$56.93`** total for shared packs/sheets (covers `25+` builds; amortized unit hardware cost is **`$3.37/build`** excl. lanyard per [`BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md)).

---

## 4. Optional Order 4 — Enclosure Fabrication (`Concept A: Slim Option B Bronto Pebble`, Neat RF-Safe Polymers)

**RF Safety Hard Rule:** Use **100% neat, unfilled ASA (`0%` CF, `0%` GF)** or **neat MJF PA12** — **never** CF/GF filaments over `ANT2` (`2.4 GHz`) or `B2` (`698–2690 MHz`). Print directly from the Bambu X1C 4-slot AMS `.3mf` plates:
- **Dry-Fit & Dummy PCB Plates (`hardware/enclosure/exports/`):** [`charm_rev_a_all_in_one_x1c_ams.3mf`](../hardware/enclosure/exports/charm_rev_a_all_in_one_x1c_ams.3mf) / [`charm_rev_a_dryfit_x1c_ams.3mf`](../hardware/enclosure/exports/charm_rev_a_dryfit_x1c_ams.3mf) (1:1 fitment kit: `11` Concept A shell meshes + `2` broad-face-flat `Z = 0` `0.45 + 0.45 mm` split Dummy PCB halves = `13` meshes / `10` build items, `0.20 mm` first layer, single-color AMS Slot 4; standalone `1.00 mm` `bare_shim` excluded so every printed piece assembles once) and [`charm_rev_a_dummy_pcb_x1c.3mf`](../hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) (all `3` Dummy PCB gauges incl. standalone `bare_shim`, `1,750 / 1,754 / 1,758 mm²` bed contact).
- **Standalone 4-Slot AMS Shell Plate:** [`hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf`](../hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) (`11/11` watertight 2-manifold STLs, all flush at `Z = 0.000 mm`, `0.12 mm` first layer, `0.24 mm` 2-layer inlays, **`9.01 g`** printed neat ASA + prime tower; **100% zero-support**, no brim, no skirt, no raft).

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
Skip home 3DP spools entirely and upload the 11 STLs in [`hardware/enclosure/cad/stl/`](../hardware/enclosure/cad/stl/) (`11` watertight STLs, `8,432.76 mm³`, `~8.52 g` PA12 / `9.01 g` ASA) at https://jlc3dp.com/ in **MJF PA12** (neat nylon-12, `~175 °C` HDT, RF-safe; `~$7.59/set` @ N=100 per [`BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md)) or **9000R / Somos Ledo 6060 + Imagine Black SLA** (`~$6.47/set` @ N=1; finalize exact price on JLC3DP upload).

---

## 5. Total Budget Rollup (`1`-Build Bring-Up vs. `Q5` Prototype Batch)

| Cart / Order | Vendor Location | Pricing Basis | `1`-Build Bring-Up *(JLCPCB MOQ = `5` PCBs)* | `Q5` Complete (`5` Builds) |
|---|---|---|---:|---:|
| **Order 1A: JLCPCB 8L PCB + SMT PCBA** *(w/ `≥70×70` rails, `0.10 mm` stencil, X-ray)* | China (Fab) | Live bare PCB **`$157.43`** + Live SMT parts **`$459.75`** (`$91.95/bd`) + realistic double-sided Standard PCBA fees (schedule floor `$808.60` in [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv)) | **`~$884–$914`** *(Q5 turnkey; floor `$808.60`)* | **`~$884–$914`** (`~$177–$183/bd`) |
| **Order 1B: `4` Loose LCSC Assembly Parts** (`SPK1`, `M1`, `B2`, `RT1`; NFC dropped) | China (LCSC) | Live LCSC retail (`Dec 20`) | `$16.73` *(5× sets w/ spares; `$3.35` for 1×)* | **`$16.73`** (`$3.35/bd`) |
| **Order 2: Mouser + Newark 3P `JST ACH` Harness** (`306-ACHR-03V-S` + `3×` `34P1512`) | **US (Mouser / Newark)** | Live US stock (`Dec 20`) | `$0.49` | **`$2.44`** (`$0.49/bd`) |
| **Order 3A: Amazon US** (`BT1` `LP402535-PCM` + `DISP1` FBA + `CAM1` + `HW-03/04/06/07` + opt. `HW-08` & SIM) | **US (Prime FBA)** | Live store (all In Stock; Waveshare Direct backordered) | `$116.22` *(`$106.83` core)* | **`$341.13`** *(`$331.74` core)* |
| **Order 3B: McMaster-Carr US** (`92000A004` + `92120A150` + `86375K151`) | **US (McMaster-Carr)** | Live-verified pack/sheet minimums (covers `25+` builds) | `$56.93` *(amortized `$3.37/build`)* | **`$56.93`** *(shared packs)* |
| **All-In Electronics + Mechanical Hardware** *(excl. shipping & 3DP spools)* | — | Live + realistic JLCPCB checkout est. | **`~$1,075–$1,105`** *(incl. 4 spare PCBAs + 4 spare loose sets + 25+ build HW packs)* | **`~$1,301–$1,331` (`~$260–$266/unit`)** |
| **Optional Order 4: Home 3DP 4-Slot Neat ASA** (`West3D` / `Polymaker US`) | **US (Free Ship)** | Live store (4/4 In Stock) | `+$87.36` (`West3D` 5% off) / `+$105.96` (`Polymaker`) | `+$87.36` / `+$105.96` |

> **Verification Transparency Note:** Live-verified hard JLCPCB + LCSC floor before JLCPCB's web-checkout PCBA setup/feeder/stencil/X-ray/labor fee is **`$633.91`** @ Q5 w/ `70×70` rails (`$157.43` rails bare PCB + `$459.75` [`$91.95/bd`] SMT parts + `$16.73` loose LCSC); [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv) records the `$808.60` published-schedule floor, while realistic web checkout for Standard Double-Sided PCBA with `58` Extended feeders, `0.10 mm` nano-coated stencil, BGA/DSBGA X-ray, and `≥ 70×70 mm` panel rails is **`~$884–$914`** @ Q5 (confirmed to the penny upon uploading [`charm_rev_a_gerbers.zip`](../hardware/kicad/fab/charm_rev_a_gerbers.zip), [`charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv), and [`charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv)).
