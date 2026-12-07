# Charm Option B Tier 3 (`v6`) — Live Manufacturing & Assembly Quote Package (`docs/quotes-v6.md`)

_Fetched live on **2026-12-06 21:34–21:44 PT (`2026-12-07T05:34–05:44Z`, JLCPCB `GMT+8 12/07/2026 13:38–13:43`)** for `docs/board-spec-v6-square.md` (`v19`) and `hardware/bom-v6-square.csv`. Machine-readable line-item ledger: [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv)._

> **Scope & Enclosure Note (`post-079069` / `post-079071`):** Bucket 4 (outer enclosure) is **dropped** because `@dsuo` is 3D-printing the `6.10 mm` zero-CNC outer slab in-house. Quotes below cover **Bucket 1 (Bare 6L PCB)**, **Bucket 2 (Double-Sided Automated SMT PCBA + Consigned ICs)**, and **Bucket 3 (User Final Assembly: 3 tool-free ZIF FPCs + 2-wire solder items + optional NFC coil & PCBWay box-build note)** across **`5`**, **`10`**, and **`25`** units.

> **KiCad Step 4 Sync Status:** All **38 active LCSC C-codes (`50` placed parts/board)** are live-queried from JLCPCB/LCSC. `@worker3`'s `~/src/charm-kicad/hardware/kicad/fab/bom_jlcpcb.csv` was not yet finalized at quote generation (`21:45 PT`); **8 standard 0402/0603 Basic passive lines (~50 parts/board, incl. `2× 4.7 kΩ` `0402` pull-ups on `U25` `SD1/SC1` per `task-4176` `70c6ddf`)** are explicitly modeled as `[Estimate_Pending_Step4_KiCad]` (`$12.24` Standard PCBA feeder loading + `$1.17–$4.13` parts) so total BOM uncertainty is `< $5` across the entire build.

---

## 0. Executive Summary — Total Landed Cost (`5` / `10` / `25` Units)

| Build Path | Qty `5` Total (`/unit`) | Qty `10` Total (`/unit`) | Qty `25` Total (`/unit`) | Key Tradeoff |
|---|---|---|---|---|
| **Path A (Recommended — Spec-Exact `0.60 mm` JLCPCB)** | **`$1,185.82` (`$237.16`)** | **`$1,953.76` (`$195.38`)** | **`$3,566.19` (`$142.65`)**\* | Hits `6.10 mm` Z-stack (`0.60 mm` 6L ENIG + FREE POFV + `70×70 mm` Standard PCBA rails + Bench Bucket 3). \*Q25 assumes `[Estimate — vendor RFQ needed]` `$20` bare OLED; harvesting `25× $44.79` Waveshare boards = `$4,185.94` (`$167.44/unit`). |
| **Path B (Pragmatic DFM Saver — `0.80 mm` JLCPCB)** | **`$1,148.62` (`$229.72`)** | **`$1,928.36` (`$192.84`)** | **`$3,566.19` (`$142.65`)** | `0.80 mm` unlocks JLCPCB's `$32`/`$47` 6L prototype special (`-$37.20` @ Q5, `-$25.40` @ Q10) & eliminates `0.60 mm` reflow warpage; adds `+0.20 mm` Z (`6.30 mm` or pocketed `6.00 mm`). |
| **Path C (Vendor Comparison — PCBWay `0.60 mm` VIP + Combo SMT)** | `$2,161.24` (`$432.25`) | `$2,971.74` (`$297.17`) | `$4,692.85` (`$187.71`) | Live PCBWay API: `0.60 mm` + `0.15 mm` hole + resin-VIP forces High-Spec `FactoryId=2` (`$637.01` PCB + `$631.66` SMT NRE @ Q5 — **3.6× higher fab+assembly NRE** than JLCPCB). |
| **Path A w/o Optional NFC Coil (`U11_COIL`)** | `$1,156.03` (`$231.21`) | `$1,923.47` (`$192.35`) | `$3,529.71` (`$141.19`) | Drops `$25–$26.90` 2L FPC NFC coil + `$4.79–$9.58` ferrite absorber (`U11` IC remains on PCB for later coil attach). |

### Cost Breakdown by Bucket (Path A — JLCPCB `0.60 mm` Spec-Exact)

| Bucket | Qty `5` | Qty `10` | Qty `25` | Fixed NRE / Setup (Included in Row) | Source Basis |
|---|---|---|---|---|---|
| **1. Bare 6L PCB (`0.60 mm` ENIG POFV, `70×70 mm` rails)** | `$120.70` (`$24.14/bd`) | `$125.61` (`$12.56/bd`) | `$140.46` (`$5.62/bd`) | 6L PCB NRE (`$117.50`/`$119.21`/`$124.56`: Eng `$66.00` + ENIG `$17.20–$19.40` + `0.15 mm` via `$34.30–$39.16`) + `$3.20`/`$6.40`/`$15.90` board silicon | Live JLCPCB API |
| **2A. Stocked LCSC BOM (`38` C-codes / `50` parts/bd)** | `$418.92` (`$83.78/bd`) | `$799.15` (`$79.91/bd`) | `$1,977.20` (`$79.09/bd`) | Includes MOQ & feeder attrition (`$3.99` @ Q5) | Live JLCPCB Parts API |
| **2B. Basic 0402/0603 Passives (`8` lines, ~50 parts/bd)** | `$1.17` | `$1.87` | `$4.13` | Pending `bom_jlcpcb.csv`; incl. `+2× 4.7 kΩ` `U25` `SD1/SC1` pull-ups (`task-4176`, `$0` extra feeder) | `[Estimate_Pending_Step4_KiCad]` |
| **2C. Consigned / Global-Source ICs (`U16` + `ANT1`)** | `$58.65` | `$115.30` | `$275.75` | `U16` JLCPCB catalog (`$8.53`, `stk=0`) vs live Seeed harvest (`$15.99`); `ANT1` cut-tape `[Estimate — vendor RFQ needed]` (`$2.50–$3.20`) | Live Catalog (`stk=0`) + `[Estimate — vendor RFQ needed]` |
| **2D. JLCPCB Standard Double-Sided PCBA NRE & Labor** | `$172.55` | `$186.75` | `$208.85` | Setup `$51.12` + Stencil `$16.42` + 48 feeders `$73.44` + 2× Fixture `$16.42` + Pack/Conf `$0.95` = **`$158.35`** NRE + `$14.20`/`$28.40`/`$50.50` joints/X-ray | Live JLCPCB Price Schedule |
| **3A. User Bench Plug-In (3× Tool-Free ZIF FPCs)** | `$325.60` | `$626.60` | `$833.20` | Includes `$24.80`/`$25.00`/`$25.70` JLCPCB 2L FPC NRE for `FP1`; `FP1` sensor & Q25 bare OLED marked `[Estimate]` | Live Vendor + JLCPCB FPC API |
| **3B. User Bench Solder (2-Wire `BT1`, `M1` + Opt `U11_COIL`)** | `$53.23` | `$63.48` | `$84.60` | Discrete whole packs/sheets (`BT1` `1`/`1`/`3`×10-pk; `M1` Q25 `3`×10-pk; `U11` `1`/`1`/`2` ferrite sheets) + `$25.00`/`$25.50`/`$26.90` 2L FPC | Live Vendor + JLCPCB FPC API |
| **Logistics (US Express DHL + Disti Shipping)** | `$35.00` | `$35.00` | `$42.00` | PCBWay live DHL US `$26.55` benchmark + `~$8.45–$15.45` US disti freight | Live PCBWay CalcShip + Est |
| **GRAND TOTAL (Path A, Landed)** | **`$1,185.82` (`$237.16/ea`)** | **`$1,953.76` (`$195.38/ea`)** | **`$3,566.19` (`$142.65/ea`)** | **PCBA/FPC/Ship NRE = `$243.15` (Q5) / `$243.85` (Q10) / `$252.95` (Q25); Incl. 6L PCB NRE = `$360.65` / `$363.06` / `$377.51`; True Marginal/unit = `$165.03` / `$159.07` / `$127.55`** | Verified CSV Rollup |

---

## 1. Bucket 1 — Bare 6-Layer PCB Fabrication (`54 × 54 mm`, ENIG, Via-in-Pad)

Live queries against `https://cart.jlcpcb.com/shoppingCart/calculationGoodsCostsNew` and `https://www.pcbway.com/Quote/GetDeliveryDays/` (`2026-12-07T05:36–05:43Z`) uncovered **three critical DFM & cost cliffs**:

1. **JLCPCB 6L Standard PCBA Minimum Board Size (`70 × 70 mm`):** Per `https://jlcpcb.com/capabilities/pcb-assembly-capabilities`, JLCPCB **Standard PCBA** (mandatory for double-sided reflow and `<= 0.40 mm` pitch BGAs) requires a minimum single-board size of **`70 × 70 mm`** (vs. `54 × 54 mm` bare outline). Adding **8 mm breakaway edge rails** (`70 × 70 mm` single-up w/ tooling holes + fiducials) satisfies Standard PCBA for only **`+$2.09` at 5 pcs** (`$120.70` vs. `$118.61` bare `54 × 54 mm`), far cheaper than a `2 × 2` panel (`$130.26` per 5 panels).
2. **JLCPCB POFV (Epoxy Filled & Capped Via-in-Pad) is `$0.00` on 6L ENIG:** On JLCPCB 6-layer ENIG boards, selecting `Via Covering = Epoxy Filled & Capped` (`adornBestrow=4`) incurs **`$0.00` surcharge** (`viaCoveringMoney = 0.00`), cleanly supporting via-in-pad on `U_EMMC` (`0.50 mm` FBGA-153) and `U16` (`0.40 mm` WLCSP-65). *(Caution: `Copper paste Filled & Capped` `adornBestrow=5` adds `+$333.24` — do not select copper fill.)*
3. **`0.60 mm` vs. `0.80 mm` Prototype Special & PCBWay Cliff:** On JLCPCB, `0.60 mm` thickness loses the `$32`/`$47` 6L prototype special (`$120.70` vs. `$83.50` at 5 pcs) and increases thin-board double-sided reflow warpage risk (mitigated by Standard PCBA rigid fixtures). On **PCBWay**, `0.15 mm` drills or `0.60 mm` thickness routes to `FactoryId=2` (`$466.62` + `$170.39` resin VIP = **`$637.01`** for 5 pcs), whereas `0.80 mm` + `0.20 mm` plugged is `$204.47`.

| Config (`6L FR4, ENIG 1u", Green/White, Plain Cutouts`) | Vendor | Q5 Lot (`/ea`) | Q10 Lot (`/ea`) | Q25 Lot (`/ea`) | Lead Time | Notes |
|---|---|---|---|---|---|---|
| `0.60 mm`, `70×70 mm` rails, `0.15 mm` via, **POFV `$0`** (`adornBestrow=4`) | **JLCPCB** | **`$120.70`** (`$24.14`) | **`$125.61`** (`$12.56`) | **`$140.46`** (`$5.62`) | 7–8 d | **Recommended (Spec-Exact)**; `54×54` bare = `$118.61`/`$121.63`/`$130.50` |
| `0.80 mm`, `70×70 mm` rails, `0.15 mm` via, **POFV `$0`** (`adornBestrow=4`) | **JLCPCB** | **`$83.50`** (`$16.70`) | **`$100.21`** (`$10.02`) | **`$140.46`** (`$5.62`) | 7–8 d | **Pragmatic DFM Saver** (`-$37.20` @ Q5; `0.20 mm` via saves another `$16.90` if fanout allows) |
| `0.80 mm`, `54×54 mm` bare, `0.15 mm` via, **Impedance `±10%`** | **JLCPCB** | `$115.79` (`$23.16`) | — | — | 7–8 d | `IM_TR ±10%` adds `$33.08`; `4-Wire Kelvin Test` adds `$16.73` |
| `0.60 mm`, `54×54 mm`, `0.15 mm` via, `4/4 mil`, **Resin VIP** | **PCBWay** | `$637.01` (`$127.40`) | `$649.24` (`$64.92`) | `$685.58` (`$27.42`) | 10–11 d | `FactoryId=2` high-spec cliff (`$466.62` + `$170.39` VIP); `0.80 mm` + `0.20 mm` plugged = `$204.47` |

---

## 2. Bucket 2 — Automated Double-Sided SMT PCBA (JLCPCB Standard vs. PCBWay)

### 2.1 JLCPCB Standard PCBA Eligibility & Fee Schedule (`Oct 22, 2026` Live Rules)

- **Why Standard PCBA is mandatory:** JLCPCB Economic PCBA supports **single-sided placement only**, **`0.8–1.6 mm` only**, **HASL only on 0.8 mm**, and **`>= 0.40 mm` BGA pitch**. Charm `v6` requires **double-sided (`TB`) reflow**, **ENIG + POFV**, and **`0.40 mm` WLCSP (`U16`)** -> **Standard PCBA** (`>= 0.30 mm` BGA pitch, SPI + AOI + automatic BGA X-ray).
- **Feeder loading rule:** Under **Standard PCBA**, JLCPCB charges a flat **`$1.53` per unique BOM line** for **both Basic and Extended** components (unlike Economic PCBA's `$3.07` Extended fee).
- **Fixed + Variable Labor (`5` / `10` / `25` pcs):** Setup double-sided **`$51.12`** + Double-sided Stencil **`$16.42`** + Rigid PCB Fixtures (2× `$8.21` for 1–29 pcs, recommended for `0.60 mm` double-sided reflow) **`$16.42`** + Packing & Confirm Placement **`$0.95`** + Feeder Loading (`38 active + 8 passive + 2 consigned = 48 lines × $1.53`) **`$73.44`** = **`$158.35` Fixed NRE**. Per-board labor (`~750` joints × `$0.0016` = `$1.20/bd` + BGA X-ray `$1.64/bd` for 1–10 pcs or `$0.82/bd` for 11–50 pcs) = **`$14.20`** (Q5) / **`$28.40`** (Q10) / **`$50.50`** (Q25).
- **PCBWay Turnkey/Combo Comparison (`GetDeliveryDays/` live):** `5–6 days` double-sided assembly (`42` lines, `2` BGAs, `700` pads, X-ray) quotes **`$631.66`** (Q5) / **`$681.10`** (Q10) / **`$790.39`** (Q25) excluding BOM parts — **`3.7×` higher** than JLCPCB's `$172.55` / `$186.75` / `$208.85` NRE+labor.

### 2.2 Live Itemized Stocked LCSC BOM (`38` Unique C-Codes / `50` Parts per Board)

All `38` stocked C-codes in `hardware/bom-v6-square.csv` were verified live in JLCPCB/LCSC stock at `2026-12-07T05:34Z`. **Watchlist items:** `SPK1` (`C19725765`, **`46` in stock**; alt `C20181964` has `8` in stock) and `U3` (`C20068931`, **`181` in stock**).

| RefDes | MPN | LCSC | Type | Stock (Min/Loss) | Qty/Bd | `@Q5` | `@Q10` | `@Q25` | Ext Q5 (Billed) | Ext Q10 (Billed) | Ext Q25 (Billed) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `U1` | ESP32-S3-PICO-1-N8R8 | `C7545129` | Ext | `stk=754,min=1,loss=0` | 1 | `$7.5159` | `$7.3341` | `$7.3341` | `$37.58` | `$73.34` | `$183.35` |
| `J1` | Hanbo MC-109-C16-EP16 | `C22374573` | Ext | `stk=3833,min=2,loss=0` | 1 | `$0.2425` | `$0.2425` | `$0.2425` | `$1.21` | `$2.42` | `$6.06` |
| `ESD_USB` | USBLC6-2SC6 | `C7519` | Ext | `stk=23536,min=5,loss=2` | 1 | `$0.1735` | `$0.1735` | `$0.1735` | `$1.21` | `$2.08` | `$4.68` |
| `J4` | Kinghelm KH-FG0.5-H2.0-24PIN | `C2797213` | Ext | `stk=1570,min=1,loss=0` | 1 | `$0.1085` | `$0.1085` | `$0.1085` | `$0.54` | `$1.08` | `$2.71` |
| `U24+U18` | TPS22916BYFPR | `C2150095` | Ext | `stk=11626,min=5,loss=2` | 2 | `$0.1759` | `$0.1759` | `$0.1347` | `$2.11` | `$3.87` | `$7.00` |
| `U3` | Quectel EG800QNALC-N03-SNNSA | `C20068931` | Ext | `stk=181,min=1,loss=0` | 1 | `$15.0318` | `$14.6681` | `$14.6681` | `$75.16` | `$146.68` | `$366.70` |
| `U17` | TXU0204PWR | `C4363888` | Ext | `stk=1617,min=2,loss=0` | 1 | `$0.8634` | `$0.7634` | `$0.7634` | `$4.32` | `$7.63` | `$19.09` |
| `U23` | TXU0102DCUR | `C5217871` | Ext | `stk=6977,min=1,loss=0` | 1 | `$0.8568` | `$0.7356` | `$0.7356` | `$4.28` | `$7.36` | `$18.39` |
| `Q3+Q4+Q6` | 2N7002KN | `C49009905` | Ext | `stk=14547,min=10,loss=5` | 3 | `$0.0218` | `$0.0218` | `$0.0218` | `$0.44` | `$0.76` | `$1.74` |
| `J8` | SHOU HAN NANO SIM 7P H1.37 | `C7529384` | Ext | `stk=68909,min=1,loss=1` | 1 | `$0.2931` | `$0.2931` | `$0.2931` | `$1.76` | `$3.22` | `$7.62` |
| `ESD_SIM` | ESDA6V1W5 | `C48677` | Ext | `stk=14068,min=5,loss=2` | 1 | `$0.1316` | `$0.1316` | `$0.1316` | `$0.92` | `$1.58` | `$3.55` |
| `J3` | Hirose U.FL-R-SMT-1(10) | `C88373` | Ext | `stk=49646,min=5,loss=2` | 1 | `$0.2074` | `$0.2074` | `$0.2074` | `$1.45` | `$2.49` | `$5.60` |
| `ANT2` | Johanson 2450AT42A100E | `C2917719` | Ext | `stk=1401,min=1,loss=0` | 1 | `$0.9698` | `$0.7995` | `$0.7995` | `$4.85` | `$8.00` | `$19.99` |
| `U_EMMC` | Samsung KLMBG2JETD-B041 | `C2803245` | Ext | `stk=606,min=1,loss=0` | 1 | `$30.1144` | `$30.1144` | `$30.1144` | `$150.57` | `$301.14` | `$752.86` |
| `Y2` | YXC X322524MSB4SI | `C15643` | Ext | `stk=123473,min=5,loss=4` | 1 | `$0.0929` | `$0.0929` | `$0.0929` | `$0.84` | `$1.30` | `$2.69` |
| `U19` | W25Q16JVUXIQ | `C2843335` | Ext | `stk=7883,min=2,loss=0` | 1 | `$1.6398` | `$1.3810` | `$1.3810` | `$8.20` | `$13.81` | `$34.52` |
| `J6` | XUNPU FPC-05F-22PH20 | `C2856804` | Ext | `stk=16921,min=1,loss=2` | 1 | `$0.1216` | `$0.1216` | `$0.1216` | `$0.85` | `$1.46` | `$3.28` |
| `U20` | LP590718QDQNRQ1 | `C2866077` | Ext | `stk=336,min=5,loss=0` | 1 | `$0.4291` | `$0.4291` | `$0.4291` | `$2.15` | `$4.29` | `$10.73` |
| `U21` | RT9013-28GB | `C2972227` | Ext | `stk=2691,min=5,loss=0` | 1 | `$0.1763` | `$0.1763` | `$0.1763` | `$0.88` | `$1.76` | `$4.41` |
| `U22` | XC6206P152MR | `C424701` | Ext | `stk=5434,min=5,loss=2` | 1 | `$0.1727` | `$0.1727` | `$0.1727` | `$1.21` | `$2.07` | `$4.66` |
| `J7` | XUNPU FPC-05F-8PH15 | `C2856815` | Ext | `stk=20746,min=5,loss=2` | 1 | `$0.1229` | `$0.1229` | `$0.1229` | `$0.86` | `$1.47` | `$3.32` |
| `U5` | BQ24074RGTR | `C54313` | Ext | `stk=6650,min=1,loss=0` | 1 | `$2.3574` | `$2.0772` | `$2.0772` | `$11.79` | `$20.77` | `$51.93` |
| `U6` | MAX17048G+T10 | `C2682616` | Ext | `stk=49423,min=1,loss=0` | 1 | `$1.9134` | `$1.6693` | `$1.6693` | `$9.57` | `$16.69` | `$41.73` |
| `U7+U8` | TPS63020DSJR | `C15483` | Ext | `stk=10600,min=1,loss=0` | 2 | `$0.8224` | `$0.8224` | `$0.7094` | `$8.22` | `$16.45` | `$35.47` |
| `L1+L2` | YSMC0320H-1R5MB | `C41405950` | Ext | `stk=5440,min=5,loss=0` | 2 | `$0.2307` | `$0.2307` | `$0.1812` | `$2.31` | `$4.61` | `$9.06` |
| `U13` | TPS22965DSGR | `C122837` | Ext | `stk=8891,min=1,loss=0` | 1 | `$0.3965` | `$0.3965` | `$0.3965` | `$1.98` | `$3.97` | `$9.91` |
| `CBULK` | TAJB107K006RNJ | `C16133` | Basic | `stk=368861,min=5,loss=2` | 5 | `$0.1940` | `$0.1940` | `$0.1658` | `$5.24` | `$10.09` | `$21.06` |
| `Q1+Q5` | AO3401A | `C15127` | Basic | `stk=1308156,min=5,loss=4` | 2 | `$0.0793` | `$0.0793` | `$0.0625` | `$1.11` | `$1.90` | `$3.38` |
| `MK1` | ICS-43434 | `C5656610` | Ext | `stk=5812,min=1,loss=0` | 1 | `$4.2544` | `$3.6794` | `$3.6794` | `$21.27` | `$36.79` | `$91.98` |
| `U9` | MAX98357AETE+T | `C910544` | Ext | `stk=31735,min=1,loss=0` | 1 | `$1.2483` | `$1.0829` | `$1.0829` | `$6.24` | `$10.83` | `$27.07` |
| `SPK1` | Dragonstate HDK-150806ZA-1P | `C19725765` | Ext | `stk=46,min=1,loss=0` | 1 | `$1.6022` | `$1.3253` | `$1.3253` | `$8.01` | `$13.25` | `$33.13` |
| `U15` | PCA9535AHF,128 | `C2669654` | Ext | `stk=1807,min=1,loss=0` | 1 | `$1.0321` | `$0.9272` | `$0.9272` | `$5.16` | `$9.27` | `$23.18` |
| `U25` | TCA9548APWR | `C130026` | Ext | `stk=14794,min=1,loss=0` | 1 | `$0.8535` | `$0.7192` | `$0.7192` | `$4.27` | `$7.19` | `$17.98` |
| `U10` | BMI270 | `C2836813` | Ext | `stk=24224,min=1,loss=0` | 1 | `$2.3918` | `$2.1706` | `$2.1706` | `$11.96` | `$21.71` | `$54.26` |
| `U11` | ST25DV04KC-JF6L3 | `C5267457` | Ext | `stk=3641,min=1,loss=0` | 1 | `$1.1222` | `$0.9174` | `$0.9174` | `$5.61` | `$9.17` | `$22.93` |
| `U12` | DRV2605LDGST | `C425927` | Ext | `stk=474,min=1,loss=0` | 1 | `$2.4262` | `$2.3639` | `$2.3639` | `$12.13` | `$23.64` | `$59.10` |
| `SW1+SW2+SW4` | K2-1107ST-A4DW-06 | `C118141` | Ext | `stk=50365,min=5,loss=4` | 3 | `$0.0751` | `$0.0751` | `$0.0751` | `$1.43` | `$2.55` | `$5.93` |
| `SW3` | Korean Hroparts K3-1311S-F1 | `C2911497` | Ext | `stk=881,min=5,loss=0` | 1 | `$0.2461` | `$0.2461` | `$0.2461` | `$1.23` | `$2.46` | `$6.15` |
| **Subtotal (38 Active LCSC C-Codes)** | — | — | 2 Basic / 36 Ext | All in stock | **50** | — | — | — | **`$418.92`** | **`$799.15`** | **`$1977.20`** |

### 2.3 Passives (`[Pending Step 4 KiCad]`) & Consigned / Global-Source Reflow Parts (`U16`, `ANT1`)

| RefDes | MPN / Spec | Sourcing Path | Qty/Bd | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | Feeder NRE | Status / Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `PASSIVES` | 8x Basic 0402/0603 R/C lines (~50 parts/bd) | JLCPCB/LCSC (`C1525,C19702,C25744,C25900,C25741,C25905,C1523,C1547`) | 50 | `$0.2332` | `$0.1870` | `$0.1650` | `$1.17` | `$1.87` | `$4.13` | `$12.24` | Pending @worker3 `hardware/kicad/fab/bom_jlcpcb.csv`; incl +2x 4.7k 0402 PU for U25 SD1/SC1 (`task-4176` `70c6ddf`, same C25900 feeder=`$0` extra); 8 lines x $1.53=$12.24 feeder NRE |
| `U16` | Himax HX6538-A01TWA (WLCSP65 0.4mm) | JLCPCB Global Source / Seeed (`C31150506`) | 1 | `$8.5300` | `$8.5300` | `$8.5300` | `$42.65` | `$85.30` | `$213.25` | `$1.53` | 0 stock at LCSC ($8.53 catalog); alt harvest/vendor Seeed Grove Vision AI V2 ($15.99 InStock); consign w/ spares for 0.4mm WLCSP reflow |
| `ANT1` | Ignion NN03-310 (TRIO mXTEND) | Richardson RFPD / DigiKey / LCSC (`C5182408 / 1446-NN03-310-ND`) | 1 | `$3.2000` | `$3.0000` | `$2.5000` | `$16.00` | `$30.00` | `$62.50` | `$1.53` | `[Estimate — vendor RFQ needed]` DigiKey cut-tape est ~$2.50-$3.20/pc; live LCSC C5182408=$5.27 (0 stk) & Richardson 43k stk=$1.38 @ 3k reel / NN03-310BULK qty-1 RFQ |

> **Consignment Action for `U16` & `ANT1`:**
> - **`U16` (`HX6538-A01TWA`, `WLCSP65 0.4 mm`):** Cataloged on JLCPCB as `C31150506` (`$8.53/pc`, `stk=0`) — place a **JLCPCB Global Sourcing / Pre-order** request (1–3 wks) or consign bare cut-tape with `+2–3` attrition spares. *(Fallback if bare WLCSP65 lead time slips: harvest chips from Seeed `Grove Vision AI V2` at `$15.99/pc` InStock, `+$7.46/unit`.)*
> - **`ANT1` (`Ignion NN03-310`):** `[Estimate — vendor RFQ needed]` (`$3.20 / $3.00 / $2.50` cut-tape estimate). `C5182408` is `0` stock at LCSC (`$5.27`), while **`43,000+` are in stock at Richardson RFPD** (`$1.38/pc` @ 3k reel; `NN03-310BULK` qty-1 RFQ) and **`7,465` at Chip 1 Exchange** via FindChips. Request a DigiKey (`1446-NN03-310-ND`) / Richardson cut-tape quote and consign to JLCPCB, or use JLCPCB Global Sourcing.

---

## 3. Bucket 3 — User Final Assembly (Tool-Free ZIF Plug-In + 2-Wire Solder) & Box-Build Option

All items below are **excluded from automated SMT reflow** and installed cleanly at `@dsuo`'s bench into the self-printed `6.10 mm` shell:

### 3.1 Tool-Free ZIF FPC Plug-Ins (`3` Items: `J4`, `J6`, `J7`)

| RefDes (Conn) | Module / Spec | Vendor & SKU | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | FPC NRE | Sourcing & Fit Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| `DISP1` | Waveshare 2.16in 480x480 AMOLED (ESP32-S3-Touch-AMOLED-2.16 harvest) | Waveshare / AliExpress (`ESP32-S3-Touch-AMOLED-2.16`) | `$44.79` | `$44.79` | `$20.00` | `$223.95` | `$447.90` | `$500.00` | `$0.00`/`$0.00`/`$0.00` | Tool-free ZIF J4; Q5/Q10 harvest from $44.79 Waveshare board (AliExpress live); Q25 modeled w/ [Estimate — vendor RFQ needed ~$20 bare panel] (harvest=$1,119.75) |
| `CAM1` | OV5647 5MP 22-pin 0.5mm MIPI CSI-2 Flex (8.5x8.5x4.0mm) | AliExpress / Pimoroni (`OV5647-22P / CAM004`) | `$8.37` | `$8.37` | `$6.30` | `$41.85` | `$83.70` | `$157.50` | `$0.00`/`$0.00`/`$0.00` | Tool-free ZIF J6; regular non-promo AliExpress $6.30-$8.37/pc; Pimoroni CAM004 stocked US/UK alternative at $16.00/pc |
| `FP1` | FPC1540/GF3208-class SPI side strip + 8P 0.5mm custom FPC | Vendor RFQ + JLCPCB FPC (`FPC1540-class + JLCPCB-2L-PI`) | `$7.00` | `$7.00` | `$6.00` | `$35.00` | `$70.00` | `$150.00` | `$24.80`/`$25.00`/`$25.70` | Tool-free ZIF J7; NRE = live JLCPCB 2L PI ENIG FPC 13x25mm ($24.80/$25.00/$25.70); unit=[Estimate — vendor RFQ needed ~$6-$7 bare SPI die]; R502-A alt=$30.97 |

### 3.2 Two-Wire Bench Solder Items (`BT1`, `M1` + Optional `U11_COIL`)

| RefDes | Item / Spec | Vendor & SKU | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | FPC NRE | Fit & Sourcing Notes |
|---|---|---|---|---|---|---|---|---|---|---|
| `BT1` | 302035 / 322035 3.7V ~400-450mAh LiPo (<=3.20mm thick) | AliExpress / Battery Vendor (`302035-3.7V`) | `$2.74` | `$1.37` | `$1.64` | `$13.69` | `$13.69` | `$41.07` | `$0.00`/`$0.00`/`$0.00` | 2-wire solder to B+/B-; discrete 10-pack MOQ ($13.69/10): 1 pack @ Q5/Q10 ($13.69), 3 packs @ Q25 ($41.07, 5 spares); do NOT use Adafruit 4236 (5.2mm thick > 3.20mm bay) |
| `M1` | VC1027 / 1027 10x2.7mm 3V Coin ERM Vibration Motor | Adafruit / AliExpress (`Adafruit-1201 / 1027`) | `$1.95` | `$1.95` | `$0.28` | `$9.75` | `$19.50` | `$7.05` | `$0.00`/`$0.00`/`$0.00` | 2-wire solder to U12 OUT+/OUT-; Q5/Q10 Adafruit 1201 $1.95/pc stocked US (exact 10x2.7mm); Q25 discrete 3x 10-packs AliExpress ($2.35/10=$7.05, 5 spares) |
| `U11_COIL` | 13.56MHz 20x32mm NFC FPC Coil + 0.15mm MnZn Ferrite Sheet | JLCPCB FPC + AliExpress (`JLCPCB-2L-PI + Ferrite`) | `$0.96` | `$0.48` | `$0.38` | `$4.79` | `$4.79` | `$9.58` | `$25.00`/`$25.50`/`$26.90` | Optional NFC tag antenna; JLCPCB 2L PI FPC coil NRE=$25.00/$25.50/$26.90 + discrete 0.15mm ferrite sheet ($4.79/sheet: 1 sheet @ Q5/Q10, 2 sheets @ Q25); sticker alt=$0.44/pc |

### 3.3 Optional PCBWay Box-Build Turnkey Note

- **Bench Assembly (Default, `$0` labor):** Plugging `DISP1`/`CAM1`/`FP1` into ZIF connectors `J4`/`J6`/`J7` and soldering `BT1` (2 wires) + `M1` (2 wires) takes ~5–10 min/unit on `@dsuo`'s bench before dropping into the 3D-printed `6.10 mm` shell.
- **PCBWay Box-Build Option (`BoxBuildAssembly=Yes`):** PCBWay supports mechanical module kitting, ZIF seating, 2-wire solder, and basic flash/smoke test via manual engineering quote (`[Estimate — vendor RFQ needed: ~$12–$25/unit assembly labor + ~$50–$100 fixture/SOP NRE at 10–25 pcs]`, plus customer-consigned `DISP1`/`BT1` shipping and LiPo IATA UN3481 dangerous-goods freight surcharge if shipped pre-installed). **Recommendation:** Keep LiPo + display + camera final assembly at `@dsuo`'s bench for `5–25` prototypes to avoid UN3481 LiPo air-freight restrictions and `$500+` vendor markup.

---

## 4. BOM Cost-Down Levers & Sensitivity

| Lever | Per-Unit Impact | Lot Impact (`5` / `10` / `25`) | Engineering Tradeoff |
|---|---|---|---|
| **Use `0.80 mm` 6L PCB (Path B)** | `-$7.44` @ Q5 / `-$2.54` @ Q10 | **`-$37.20`** / **`-$25.40`** / `$0.00` | Unlocks JLCPCB `$32`/`$47` 6L special & improves double-sided reflow flatness; `+0.20 mm` Z unless pocketed. |
| **Use `16 GB` eMMC (`C499919`) instead of `32 GB`** | `-$10.89` @ Q5 / `-$12.88` @ Q10–25 | `-$54.43` / `-$128.81` / `-$322.02` | `KLMAG1JETD-B041` (`838` stock, `$19.23` @ 1+, `$17.23` @ 10+); identical `FBGA-153` footprint. |
| **Source bare `2.16"` AMOLED glass for Q5/Q10** | `~-$24.79` | `~-$123.95` / `~-$247.90` | Requires direct Waveshare/OEM glass RFQ (`~$20/pc`) instead of `$44.79` dev-board harvest. |
| **Omit optional `U11` external NFC coil (`U11_COIL`)** | `-$0.96`–`-$0.38` (+FPC NRE) | `-$29.79` / `-$30.29` / `-$36.48` | Saves `$25–$26.90` JLCPCB 2L FPC + `$4.79–$9.58` ferrite sheets; `U11` IC (`$1.12`) stays on PCB for future retrofit. |
| **Use stocked `R503`/`R502-A` instead of custom `FP1` flex** | `+$12.95`–`+$23.97` | `+$39.95` @ Q5 (no FPC NRE) | Eliminates custom FPC design + RFQ wait, but forces upper-rear mounting (`Ø 21–22 mm` cannot fit `6.1 mm` top edge). |

---

## 5. Re-Sync Hook & Verification Receipt

1. **Step 4 KiCad Sync:** Once `hardware/kicad/fab/bom_jlcpcb.csv` is generated, replace the 8-line `PASSIVES` placeholder row in `hardware/quotes-v6.csv` with the exact passive C-codes, quantities, and JLCPCB feeder count (`$1.53/line` under Standard PCBA) and re-sum `Bucket2_PCBA` (`Ext_Q*` + `NRE_or_Setup_Q*`) across `docs/quotes-v6.md`.
2. **Order-Ready Pre-Flight Checklist:**
   - Export `70 × 70 mm` panelized single-board Gerbers (with `8 mm` breakaway rails, `1.0 mm` fiducials, `3.2 mm` tooling holes) and select **JLCPCB 6L, `0.60 mm` (or `0.80 mm`), ENIG, `Via Covering = Epoxy Filled & Capped` (`adornBestrow=4`), `0.15/0.25 mm` min via, Standard Double-Sided PCBA**.
   - Submit JLCPCB Global Sourcing / Consignment order for `U16` (`C31150506`) and `ANT1` (`C5182408` / DigiKey `1446-NN03-310-ND`) before PCB release so parts are kitted in warehouse (`1–3 wks`).
   - Verify `302035` LiPo cell thickness **`<= 3.20 mm`** before soldering (`BT1`).
