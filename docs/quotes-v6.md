# Charm Option B Tier 3 (`v6`) — JLCPCB-Only Pricing Options & Comparison Matrix (`docs/quotes-v6.md`)

_Live-verified against JLCPCB & LCSC APIs on **2026-12-07 14:37–15:52 PT (`2026-12-07T22:37–23:52Z`)** for `docs/board-spec-v6-square.md` (`v20 / Opt 2D Rev A Baseline`) and `hardware/bom-v6-square.csv`. Machine-readable ledger: [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv)._

> **Scope (`post-080217`, `post-080218`, `post-080358`):**
> - **Enclosure = `$0`** (you are 3D-printing the outer shell in-house).
> - **External Distributors = `$0`** (zero external distributor orders — everything on the PCB is priced directly via **JLCPCB/LCSC In-Stock** or **JLCPCB Global Sourcing**).
> - **Bench Plug-In / 2-Wire Modules Separated:** Snap-in display/camera/fingerprint, LiPo, and haptic motor are broken out cleanly in Section 4 so you can see the pure **JLCPCB checkout total** vs. the **complete prototype kit total**.

---

## 0. What "JLCPCB 6L" Means (Plain-English Explainer)

- **"6L" = 6-Layer Printed Circuit Board** (6 stacked sheets of copper foil inside one rigid fiberglass board — top & bottom component layers + 4 internal power/ground/high-speed routing layers).
- **Why 6 layers instead of 2 or 4:** Charm packs an ESP32-S3, cellular LTE modem, 32 GB eMMC (`0.50 mm` ball pitch), and WiseEye2 AI chip (`0.40 mm` ball pitch!) onto a **`54 × 54 mm`** square. Those tiny BGA chips have pins tucked underneath their center rows that can only escape onto internal copper layers through **POFV (epoxy-filled & plated-over via-in-pad)** holes, plus dedicated internal ground planes for clean RF and MIPI camera routing.
- **Why `0.60 mm` thickness + `ENIG` + `POFV`:**
  - **`0.60 mm` PCB thickness** keeps the entire stacked device at **`6.10 mm` total thickness**, whereas **`0.80 mm`** adds `+0.20 mm` height (`6.30 mm` or pocketed) **but qualifies for JLCPCB's `$32`/`$47` 6L prototype special**, saving **`-$37.20` at Q5** (`-$25.40` at Q10) and reducing thin-board reflow warpage.
  - **`ENIG` (gold-plated flat pads)** is mandatory for `0.40 mm` / `0.50 mm` BGAs (**HASL / Lead-Free HASL is not even offered on JLCPCB 6-layer boards**).
  - **`Epoxy Filled & Capped` via-in-pad (`POFV`) is `$0.00` (FREE!)** on JLCPCB 6L ENIG boards *(never pick "Copper paste Filled & Capped", which adds `+$334.88`!)*.
  - **`70 × 70 mm` breakaway edge rails** are added around the `54 × 54 mm` outline because JLCPCB's **Standard Double-Sided PCBA** minimum single-board size is `70 × 70 mm` (costs only `+$2.09` at Q5 and is far cheaper than a `2×2` panel).

---

## 1. JLCPCB-Only Side-by-Side Comparison Matrix (`Q5 / Q10 / Q25`)

### 1.1 Pure JLCPCB Checkout (Bare 6L PCB + Double-Sided Standard PCBA, Excl. Shipping & Bench Modules)

All rows below use **JLCPCB 6L, Green/White, `ENIG-RoHS`, Epoxy Filled & Capped POFV (`$0.00`), Standard Double-Sided PCBA (`48` BOM lines w/ Sourcing A or `47` lines w/ Sourcing B)**.

| JLCPCB Option | Qty `5` Total (`/ea`) | Qty `10` Total (`/ea`) | Qty `25` Total (`/ea`) | Fixed NRE (`Q5`/`Q10`/`Q25`) | Marginal `/ea` (`Q5`/`Q10`/`Q25`) | Notes & DFM / RF Tradeoff |
|---|---|---|---|---|---|---|
| **1A. `0.60 mm` Spec-Exact + Global Sourcing (`U16`+`ANT1`)** | **`$782.61` (`$156.52`)** | **`$1,251.86` (`$125.19`)** | **`$2,676.87` (`$107.07`)** | `$275.85` / `$277.56` / `$282.91` | `$101.35` / `$97.43` / `$95.76` | Exact `6.10 mm` Z-stack (`70×70 mm` rails, `0.15 mm` via, 100% single-vendor JLCPCB; `9–15 d` Global Sourcing). |
| **2A. `0.80 mm` Prototype Special + Global Sourcing** | **`$745.41` (`$149.08`)** | **`$1,226.46` (`$122.65`)** | **`$2,676.87` (`$107.07`)** | `$241.85` / `$258.56` / `$282.91` | `$100.71` / `$96.79` / `$95.76` | **Best value at Q5/Q10** (`-$37.20` @ Q5, `-$25.40` @ Q10); `+0.20 mm` Z (`6.30 mm`); less reflow warpage. |
| **3A. `0.80 mm` + `0.20 mm` Via Saver + Global Sourcing** | `$728.26` (`$145.65`) | `$1,208.71` (`$120.87`) | `$2,657.29` (`$106.29`) | Saves `-$17.15`/`-$17.75`/`-$19.58` vs 2A | `-$0.64`/`-$0.64`/same (est) | **DFM Caveat:** `0.20/0.35 mm` pad must pass KiCad DRC under `0.40 mm` WLCSP `U16` & `0.50 mm` `U_EMMC` (`0.15 mm` is safe). |
| **4A. `0.60 mm` + `±10%` Impedance (`JLC06061H-3313`)** | `$815.69` (`$163.14`) | `$1,284.94` (`$128.49`) | `$2,709.95` (`$108.40`) | `$308.93` / `$310.64` / `$315.99` | `$101.35` / `$97.43` / `$95.76` | Controlled `50 Ω` RF / `90 Ω` USB / `100 Ω` MIPI; `0.80 mm` (`JLC06081H-2116`) = `$778.49` / `$1,259.54` / `$2,709.95`. |
| **4C. `0.60 mm` + `±10%` Impedance + 4-Wire Kelvin** | `$832.56` (`$166.51`) | `$1,302.13` (`$130.21`) | `$2,728.11` (`$109.12`) | `+$49.95`/`+$50.27`/`+$51.24` vs 1A | `~$101.41`/`~$97.49`/`~$95.82` | Adds 4-Wire Kelvin continuity test (`+$16.87`/`+$17.19`/`+$18.16`); `0.80 mm` = `$795.36` / `$1,276.73` / `$2,728.11`. |
| **2B. `0.80 mm` + 100% Instant LCSC (`U16` DNP + `C239247`)** | **`$680.02` (`$136.00`)** | **`$1,096.03` (`$109.60`)** | **`$2,353.09` (`$94.12`)** | `$240.32` / `$257.03` / `$281.38` | `$87.94` / `$83.90` / `$82.87` | **Zero Global Sourcing wait** (`4–6 d` PCBA); `0.60 mm` = `$717.22` / `$1,121.43` / `$2,353.09`. **Caveat:** drops `U16` AI MCU & `C239247` needs Step 5 layout! |
| **2C. `0.80 mm` + 38 Stocked LCSC Only (`U16` & `ANT1` DNP)** | `$672.81` (`$134.56`) | `$1,084.31` (`$108.43`) | `$2,326.09` (`$93.04`) | `$238.79` / `$255.50` / `$279.85` | `$86.80` / `$82.88` / `$81.85` | Instant-ship LCSC floor (ESP32-S3 + EG800Q + eMMC + sensors; solder external antenna pigtail or skip `ANT1`; uses `U16`-DNP labor `$13.68`/`$27.36`/`$47.90`). |
| **2D. `0.80 mm` + `S3FN8` + `APS6404L` + `OV2640` + `U26` + `J3`/`B2` ★** | **`$675.14` (`$135.03`)** | **`$1,081.03` (`$108.10`)** | **`$2,306.17` (`$92.25`)** | `$241.85` / `$258.56` / `$282.91` | `$86.66` / `$82.25` / `$80.93` | **RECOMMENDED REV A BASELINE (`100%` instant LCSC, `0` WLCSP, full `OV2640` camera + `8 MB` Quad PSRAM):** `-$70.27` @ Q5 vs `2A`; `0.60 mm` (`Opt 1D`) = `$712.34` / `$1,106.43` / `$2,306.17`. |

_Note on `0.80 mm` Fixed Lot/NRE vs. Marginal:_ At Q5/Q10, JLCPCB's `$32`/`$47` 6L prototype-special lot base (`$83.50` / `$100.21` bare PCB total) is flat for the 5 or 10 boards (`$0.00/bd` marginal silicon), so it is counted in Fixed Lot/NRE (`$241.85` / `$258.56` for 2A/2D) while Marginal `/ea` reflects pure PCBA parts + labor (`$86.66` / `$82.25` for 2D); at Q25 the special expires and `0.60 mm` (`1A/1D`) and `0.80 mm` (`2A/2D`) converge (`$282.91` Fixed, `$80.93/ea` Marginal for 2D).

### 1.2 Add-Ons & Total Landed Rollup (JLCPCB + 2L FPCs + Shipping + Separate Bench Kit)

| Layer / Package | Qty `5` | Qty `10` | Qty `25` | What Is Included |
|---|---|---|---|---|
| **JLCPCB 2L PI FPC Add-Ons (`FP1` + `U11_COIL`)** | `$49.80` | `$50.50` | `$52.60` | `FP1_FPC` (`13×25 mm`, `$24.80` / `$25.00` / `$25.70`) + optional `U11_COIL_FPC` (`20×32 mm`, `$25.00` / `$25.50` / `$26.90`). |
| **JLCPCB US Express Shipping `[Estimate]`** | `$28.00` | `$30.00` | `$35.00` | `[Estimate]` DHL/FedEx US Express for `0.04–0.23 kg` PCB+PCBA parcel (exact rate shown at JLCPCB checkout). |
| **JLCPCB-Only Landed Checkout (`Opt 1A` + FPCs + Ship)** | **`$860.41` (`$172.08`)** | **`$1,332.36` (`$133.24`)** | **`$2,764.47` (`$110.58`)** | Everything ordered directly from **JLCPCB.com** (`0.60 mm` Spec-Exact + Global Sourcing + both 2L FPCs + US ship). |
| **JLCPCB-Only Landed Checkout (`Opt 2A` + FPCs + Ship)** | **`$823.21` (`$164.64`)** | **`$1,306.96` (`$130.70`)** | **`$2,764.47` (`$110.58`)** | Everything ordered directly from **JLCPCB.com** (`0.80 mm` Prototype Special + Global Sourcing + both 2L FPCs + US ship). |
| **JLCPCB-Only Instant Landed (`Opt 2B` + US Ship, no FPCs)** | **`$708.02` (`$141.60`)** | **`$1,126.03` (`$112.60`)** | **`$2,388.09` (`$95.52`)** | Legacy instant ship (`0.80 mm`, `U16` DNP, `C239247` alt antenna, US Express ship est). |
| **JLCPCB-Only Instant Landed (`Opt 2D` + `B2` `C454896` + US Ship, no FPCs) ★** | **`$705.07` (`$141.01`)** | **`$1,114.88` (`$111.49`)** | **`$2,350.79` (`$94.03`)** | **Recommended Instant JLCPCB Checkout:** `Opt 2D` (`$675.14`/`$1,081.03`/`$2,306.17`) + `B2` `TX4G-FPC-4015` (`$1.93`/`$3.85`/`$9.62`) + US Express ship est. With both 2L FPCs: **`$754.87` / `$1,165.38` / `$2,403.39`**. |
| **Separate Bench Modules (`DISP1`, `CAM1`, `FP1`, `BT1`, `M1`, `U11` ferrite + ship)** | `$339.03` (`2D`: `$329.98`) | `$651.58` (`2D`: `$633.48`) | `$880.20`\* (`2D`: `$886.70`) | Tool-free ZIF plug-ins + 2-wire solder items (`Opt 2D` swaps `OV5647` `$8.37` -> `OV2640` `$6.56` = `-$9.05`/`-$18.10` @ Q5/Q10). \*Q25 `Opt 2A` w/ `$44.79` Waveshare harvest = `$1,499.95`. |
| **Complete Prototype Kit (`Opt 1A` JLCPCB + Bench Modules)** | **`$1,199.44` (`$239.89`)** | **`$1,983.94` (`$198.39`)** | **`$3,644.67` (`$145.79`)** | Full working `6.10 mm` hardware (`0.60 mm`, `U16`+`ANT1`, 2L FPCs, bench modules, `$0` enclosure). |
| **Complete Prototype Kit (`Opt 2A` JLCPCB + Bench Modules)** | **`$1,162.24` (`$232.45`)** | **`$1,958.54` (`$195.85`)** | **`$3,644.67` (`$145.79`)** | Full working hardware on `0.80 mm` 6L board (`-$37.20` @ Q5, `-$25.40` @ Q10). |
| **Complete Prototype Kit (`Opt 2D` JLCPCB + `B2` + FPCs + Bench `OV2640`) ★** | **`$1,084.85` (`$216.97`)** | **`$1,798.86` (`$179.89`)** | **`$3,290.09` (`$131.60`)** | **Recommended Full Hardware Kit (`0` Global Sourcing wait, `0` WLCSP, working `OV2640`):** saves **`-$77.39` @ Q5, `-$159.68` @ Q10, `-$354.58` @ Q25** vs `Opt 2A`! |

---

## 2. Detailed JLCPCB Bare 6L PCB Options (`Bucket1_PCB_JLCPCB`)

Live queries against `https://cart.jlcpcb.com/shoppingCart/calculationGoodsCostsNew` (`2026-12-07T22:37Z`):

| Config (`6L FR4, Green/White, Plain Cutouts`) | Q5 Lot (`/ea`) | Q10 Lot (`/ea`) | Q25 Lot (`/ea`) | Key Engineering / Cost Cliff |
|---|---|---|---|---|
| **`0.60 mm`, `70×70 mm` rails, `ENIG-RoHS`, `0.15 mm` via, POFV `$0`** | **`$120.70` (`$24.14`)** | **`$125.61` (`$12.56`)** | **`$140.46` (`$5.62`)** | **Spec-Exact.** `54×54 mm` bare = `$118.61`/`$121.63`/`$130.50` (invalid for Standard PCBA; `70×70 mm` rails cost `+$2.09` @ Q5). |
| **`0.80 mm`, `70×70 mm` rails, `ENIG-RoHS`, `0.15 mm` via, POFV `$0`** | **`$83.50` (`$16.70`)** | **`$100.21` (`$10.02`)** | **`$140.46` (`$5.62`)** | **Prototype Special (`isSpecial=C`):** waives `$66` eng fee at Q5/Q10 (`-$37.20` @ Q5, `-$25.40` @ Q10; converges at Q25). |
| **`0.80 mm`, `70×70 mm` rails, `ENIG-RoHS`, `0.20 mm` via, POFV `$0`** | `$66.35` (`$13.27`) | `$82.46` (`$8.25`) | `$120.88` (`$4.84`) | `0.60 mm` + `0.20 mm` via = `$103.55`/`$107.86`/`$120.88`. **DFM Caveat:** `0.20/0.35 mm` pad too tight for `0.40 mm` WLCSP `U16` without KiCad DRC pass. |
| **`0.60 mm`, `70×70 mm` rails, `±10%` Impedance (`JLC06061H-3313`)** | `$153.78` (`$30.76`) | `$158.69` (`$15.87`) | `$173.54` (`$6.94`) | `+$33.08` flat; `0.80 mm` (`JLC06081H-2116`) = `$116.58`/`$133.29`/`$173.54`; `+4-Wire Kelvin` adds `+$16.87`/`+$17.19`/`+$18.16`. |
| **`0.60 mm` or `0.80 mm`, `2×2` Panel (`108×118 mm`, `5 mm` rails)** | `$219.24` (`5` panels) | `$272.97` (`10` panels) | `$434.47` (`25` panels) | **Exceeds `100×100 mm` 6L special!** `2` panels (`8` bds) = `$186.90` (`$23.36/bd`); `3` panels (`12` bds) = `$197.64` (`$16.47/bd`); `7` panels (`28` bds) = `$240.63` (`$8.59/bd`). |
| **`0.60 mm`, `70×70 mm` rails, `OSP` finish (`0.15 mm` via)** | `$103.50` (`$20.70`) | `$107.91` (`$10.79`) | `$121.06` (`$4.84`) | `0.80 mm` OSP = `$66.30`/`$82.51`/`$121.06`. **HASL/LF-HASL unavailable on JLCPCB 6L**; OSP **not recommended** for `0.40 mm` WLCSP 2-side reflow. |
| **TRAP: Copper-Paste Via-in-Pad (`adornBestrow=5`)** | `$455.58` | `$464.54` | `$491.55` | Adds `+$334.88`! Always select **Epoxy Filled & Capped (`adornBestrow=4`, `$0.00`)**. |

---

## 3. JLCPCB Standard Double-Sided PCBA & Sourcing Variants (`Bucket2_PCBA_JLCPCB`)

### 3.1 JLCPCB Standard PCBA Fee Schedule (Verified Live `2026-12-07T22:40Z`)

- **Why Standard PCBA is required:** JLCPCB Economic PCBA is single-sided only and excludes `0.60 mm` 6L + `< 0.40 mm` BGA reflow. **Standard PCBA** (`>= 0.30 mm` BGA pitch, SPI + AOI + automatic BGA X-ray) charges a flat **`$1.53` feeder fee per BOM line** for both Basic and Extended parts.
- **Fixed Setup (`48` lines):** Setup double-sided **`$51.12`** + Double-sided Stencil **`$16.42`** + 2× Rigid PCB Fixtures **`$16.42`** + Packing **`$0.50`** + Confirm Placement **`$0.45`** + `48 × $1.53` feeders **`$73.44`** = **`$158.35` Fixed NRE** (`$156.82` if `U16` DNP).
- **Variable Labor:** `~750` joints × `$0.0016` = `$1.20/bd` + BGA X-ray (`$1.64/pc` for 1–10 pcs; `$0.82/pc` for 11–50 pcs) = **`$14.20`** (Q5) / **`$28.40`** (Q10) / **`$50.50`** (Q25).

### 3.2 Sourcing A (JLCPCB Global Sourcing) vs. Sourcing B (100% Instant LCSC In-Stock)

Out of `48` total BOM lines, **`38` active C-codes (`50` parts/bd) + `8` Basic passive lines (~`50` parts/bd) are in LCSC stock today**. Only `2` chips (`U16` & `ANT1`) show `stk=0` at LCSC:

- **Sourcing A — JLCPCB Global Sourcing (`9–15 d` lead time, 100% JLCPCB checkout):**
  - JLCPCB buys `U16` (`C31150506`, catalog `$8.53/pc`) and `ANT1` (`C5182408` `NN03-310`, catalog `$5.2749/pc`) directly from global distributors and holds them in your private JLCPCB library (`$0` storage fee for PCBA; non-cancelable once quoted; `+1–2` attrition spares recommended). **Zero external distributor accounts needed.**
- **Sourcing B — 100% Instant LCSC In-Stock (`0` Global Sourcing wait, `4–6 d` PCBA):**
  - **`U16` (`HX6538-A01TWA`):** Mark **`DNP`** (`$0` parts, `-$1.53` feeder, `-$0.52`–`$2.60` joints) to bring up ESP32-S3 + EG800Q + eMMC + sensors immediately without waiting on WLCSP65 sourcing.
  - **`ANT1` Live LCSC In-Stock Candidate:** **`C239247` (`Rainsun PF-L4G3210`, `stk=608,min=1,loss=0`, `$1.1369 @ 1+` / `$1.0190 @ 10+`)** (`32×10×2.5 mm`), or **`C581406` (`Pulse W3796`, `stk=2,062`, `$1.2549 @ 1+` / `$1.0305 @ 10+`)** (`40×7×3 mm`). **RF/Footprint Caveat:** Neither is drop-in to `NN03-310` (`30×3×1 mm`, `698–2700 MHz + 1575 MHz GNSS`) — `PF-L4G3210` is `2.5 mm` tall (`> 1.2 mm` top keepout) and rated `825 MHz / 2.2 GHz` without low-band B12/B13/B71 or GNSS coverage, so swapping requires a Step 5 KiCad footprint & RF check.

### 3.3 Live Itemized Stocked LCSC BOM (`38` C-Codes / `50` Parts/Board — Refreshed `2026-12-07T22:43Z`)

**Stock Watchlist:** `SPK1` (`C19725765`, **`46`** left), `U15` (`C2669654`, **`103`** left), and `U3` (`C20068931`, **`181`** left).

| RefDes | MPN | LCSC | Type | Stock (Min/Loss) | Qty/Bd | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `U1` | ESP32-S3-PICO-1-N8R8 | `C7545129` | Ext | `stk=634,min=1,loss=0` | 1 | `$7.5159` | `$7.3341` | `$7.3341` | `$37.58` | `$73.34` | `$183.35` |
| `J1` | Hanbo MC-109-C16-EP16 | `C22374573` | Ext | `stk=3833,min=1,loss=0` | 1 | `$0.2425` | `$0.2425` | `$0.2425` | `$1.21` | `$2.42` | `$6.06` |
| `ESD_USB` | USBLC6-2SC6 | `C7519` | Ext | `stk=16556,min=1,loss=2` | 1 | `$0.1735` | `$0.1735` | `$0.1735` | `$1.21` | `$2.08` | `$4.68` |
| `J4` | Kinghelm KH-FG0.5-H2.0-24PIN | `C2797213` | Ext | `stk=1570,min=1,loss=0` | 1 | `$0.1085` | `$0.1085` | `$0.1085` | `$0.54` | `$1.08` | `$2.71` |
| `U24+U18` | TPS22916BYFPR | `C2150095` | Ext | `stk=11518,min=1,loss=2` | 2 | `$0.1759` | `$0.1759` | `$0.1347` | `$2.11` | `$3.87` | `$7.00` |
| `U3` | Quectel EG800QNALC-N03-SNNSA | `C20068931` | Ext | `stk=181,min=1,loss=0` | 1 | `$15.0318` | `$14.6681` | `$14.6681` | `$75.16` | `$146.68` | `$366.70` |
| `U17` | TXU0204PWR | `C4363888` | Ext | `stk=1585,min=1,loss=0` | 1 | `$0.8634` | `$0.7634` | `$0.7634` | `$4.32` | `$7.63` | `$19.09` |
| `U23` | TXU0102DCUR | `C5217871` | Ext | `stk=6166,min=1,loss=0` | 1 | `$0.8568` | `$0.7356` | `$0.7356` | `$4.28` | `$7.36` | `$18.39` |
| `Q3+Q4+Q6` | 2N7002KN | `C49009905` | Ext | `stk=14547,min=1,loss=5` | 3 | `$0.0218` | `$0.0218` | `$0.0218` | `$0.44` | `$0.76` | `$1.74` |
| `J8` | SHOU HAN NANO SIM 7P H1.37 | `C7529384` | Ext | `stk=68360,min=1,loss=1` | 1 | `$0.2931` | `$0.2931` | `$0.2931` | `$1.76` | `$3.22` | `$7.62` |
| `ESD_SIM` | ESDA6V1W5 | `C48677` | Ext | `stk=14065,min=1,loss=2` | 1 | `$0.1316` | `$0.1316` | `$0.1316` | `$0.92` | `$1.58` | `$3.55` |
| `J3` | Hirose U.FL-R-SMT-1(10) | `C88373` | Ext | `stk=48028,min=1,loss=2` | 1 | `$0.2074` | `$0.2074` | `$0.2074` | `$1.45` | `$2.49` | `$5.60` |
| `ANT2` | Johanson 2450AT42A100E | `C2917719` | Ext | `stk=1401,min=1,loss=0` | 1 | `$0.9698` | `$0.7995` | `$0.7995` | `$4.85` | `$8.00` | `$19.99` |
| `U_EMMC` | Samsung KLMBG2JETD-B041 | `C2803245` | Ext | `stk=605,min=1,loss=0` | 1 | `$30.1144` | `$30.1144` | `$30.1144` | `$150.57` | `$301.14` | `$752.86` |
| `Y2` | YXC X322524MSB4SI | `C15643` | Ext | `stk=123245,min=1,loss=4` | 1 | `$0.0929` | `$0.0929` | `$0.0929` | `$0.84` | `$1.30` | `$2.69` |
| `U19` | W25Q16JVUXIQ | `C2843335` | Ext | `stk=6534,min=1,loss=0` | 1 | `$1.6398` | `$1.3810` | `$1.3810` | `$8.20` | `$13.81` | `$34.52` |
| `J6` | XUNPU FPC-05F-22PH20 | `C2856804` | Ext | `stk=16825,min=1,loss=2` | 1 | `$0.1216` | `$0.1216` | `$0.1216` | `$0.85` | `$1.46` | `$3.28` |
| `U20` | LP590718QDQNRQ1 | `C2866077` | Ext | `stk=336,min=1,loss=0` | 1 | `$0.4291` | `$0.4291` | `$0.4291` | `$2.15` | `$4.29` | `$10.73` |
| `U21` | RT9013-28GB | `C2972227` | Ext | `stk=2751,min=1,loss=0` | 1 | `$0.1763` | `$0.1763` | `$0.1763` | `$0.88` | `$1.76` | `$4.41` |
| `U22` | XC6206P152MR | `C424701` | Ext | `stk=5422,min=1,loss=2` | 1 | `$0.1727` | `$0.1727` | `$0.1727` | `$1.21` | `$2.07` | `$4.66` |
| `J7` | XUNPU FPC-05F-8PH15 | `C2856815` | Ext | `stk=20739,min=1,loss=2` | 1 | `$0.1229` | `$0.1229` | `$0.1229` | `$0.86` | `$1.47` | `$3.32` |
| `U5` | BQ24074RGTR | `C54313` | Ext | `stk=6586,min=1,loss=0` | 1 | `$2.3574` | `$2.0772` | `$2.0772` | `$11.79` | `$20.77` | `$51.93` |
| `U6` | MAX17048G+T10 | `C2682616` | Ext | `stk=49014,min=1,loss=0` | 1 | `$1.9134` | `$1.6693` | `$1.6693` | `$9.57` | `$16.69` | `$41.73` |
| `U7+U8` | TPS63020DSJR | `C15483` | Ext | `stk=9571,min=1,loss=0` | 2 | `$0.8224` | `$0.8224` | `$0.7094` | `$8.22` | `$16.45` | `$35.47` |
| `L1+L2` | YSMC0320H-1R5MB | `C41405950` | Ext | `stk=5420,min=1,loss=0` | 2 | `$0.2307` | `$0.2307` | `$0.1812` | `$2.31` | `$4.61` | `$9.06` |
| `U13` | TPS22965DSGR | `C122837` | Ext | `stk=8649,min=1,loss=0` | 1 | `$0.3963` | `$0.3963` | `$0.3963` | `$1.98` | `$3.96` | `$9.91` |
| `CBULK` | TAJB107K006RNJ | `C16133` | Basic | `stk=366862,min=1,loss=2` | 5 | `$0.1940` | `$0.1940` | `$0.1658` | `$5.24` | `$10.09` | `$21.06` |
| `Q1+Q5` | AO3401A | `C15127` | Basic | `stk=1293586,min=1,loss=4` | 2 | `$0.0793` | `$0.0793` | `$0.0625` | `$1.11` | `$1.90` | `$3.38` |
| `MK1` | ICS-43434 | `C5656610` | Ext | `stk=5173,min=1,loss=0` | 1 | `$4.2544` | `$3.6794` | `$3.6794` | `$21.27` | `$36.79` | `$91.98` |
| `U9` | MAX98357AETE+T | `C910544` | Ext | `stk=30734,min=1,loss=0` | 1 | `$1.2483` | `$1.0829` | `$1.0829` | `$6.24` | `$10.83` | `$27.07` |
| `SPK1` | Dragonstate HDK-150806ZA-1P | `C19725765` | Ext | `stk=46,min=1,loss=0` | 1 | `$1.6022` | `$1.3253` | `$1.3253` | `$8.01` | `$13.25` | `$33.13` |
| `U15` | PCA9535AHF,128 | `C2669654` | Ext | `stk=103,min=1,loss=0` | 1 | `$1.0829` | `$0.9715` | `$0.9715` | `$5.41` | `$9.71` | `$24.29` |
| `U25` | TCA9548APWR | `C130026` | Ext | `stk=14733,min=1,loss=0` | 1 | `$0.8535` | `$0.7192` | `$0.7192` | `$4.27` | `$7.19` | `$17.98` |
| `U10` | BMI270 | `C2836813` | Ext | `stk=24134,min=1,loss=0` | 1 | `$2.3918` | `$2.1706` | `$2.1706` | `$11.96` | `$21.71` | `$54.26` |
| `U11` | ST25DV04KC-JF6L3 | `C5267457` | Ext | `stk=3641,min=1,loss=0` | 1 | `$1.1222` | `$0.9174` | `$0.9174` | `$5.61` | `$9.17` | `$22.93` |
| `U12` | DRV2605LDGST | `C425927` | Ext | `stk=394,min=1,loss=0` | 1 | `$2.4262` | `$2.3639` | `$2.3639` | `$12.13` | `$23.64` | `$59.10` |
| `SW1+SW2+SW4` | K2-1107ST-A4DW-06 | `C118141` | Ext | `stk=49225,min=1,loss=4` | 3 | `$0.0751` | `$0.0751` | `$0.0751` | `$1.43` | `$2.55` | `$5.93` |
| `SW3` | Korean Hroparts K3-1311S-F1 | `C2911497` | Ext | `stk=876,min=1,loss=0` | 1 | `$0.2461` | `$0.2461` | `$0.2461` | `$1.23` | `$2.46` | `$6.15` |
| **Subtotal (38 Stocked LCSC C-Codes)** | — | — | 2 Basic / 36 Ext | All in stock | **50** | — | — | — | **`$419.17`** | **`$799.58`** | **`$1,978.31`** |

### 3.4 Basic Passives (`[Estimate_Pending_Step4_KiCad]`) & Global Sourcing / Instant-Alt Lines

| RefDes | MPN / Spec | Sourcing | Qty/Bd | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | Feeder | Status / Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `PASSIVES` | 8x Basic 0402/0603 R/C lines (~50 parts/bd) | JLCPCB/LCSC (`C1525,C19702,C25744,C25900,C25741,C25905,C1523,C1547`; Opt 2D swaps `C1547` -> `C1554`) | 50 | `$0.2340` | `$0.1870` | `$0.1652` | `$1.17` | `$1.87` | `$4.13` | `$12.24` | Pending @worker3 hardware/kicad/fab/bom_jlcpcb.csv; incl +2x 4.7k 0402 PU for U25 SD1/SC1 (task-4176 70c6ddf same C25900 feeder=$0 extra); 8 lines x $1.53=$12.24 feeder NRE |
| `U16` | Himax HX6538-A01TWA (WLCSP65 0.4mm) | JLCPCB Global Sourcing (`C31150506`) | 1 | `$8.5300` | `$8.5300` | `$8.5300` | `$42.65` | `$85.30` | `$213.25` | `$1.53` | Sourcing A (JLCPCB Global Sourcing / Pre-order; final quote confirmed upon BOM upload; budget +1-2 attrition spares); Sourcing B (Instant LCSC) = DNP ($0 parts, -$1.53 feeder, ESP32-S3 only) |
| `ANT1` | Ignion NN03-310 (TRIO mXTEND 30x3x1mm) | JLCPCB Global Sourcing (`C5182408`) | 1 | `$5.2749` | `$5.2749` | `$5.2749` | `$26.37` | `$52.75` | `$131.87` | `$1.53` | Sourcing A (JLCPCB Global Sourcing / Pre-order catalog $5.2749 @ 1+; final disti quote confirmed at BOM upload); no external distributor checkout required |
| `ANT1_INSTANT_ALT` | Rainsun PF-L4G3210 (32x10x2.5mm Ceramic LTE) | JLCPCB/LCSC (`C239247`) | 1 | `$1.1369` | `$1.0190` | `$1.0190` | `$5.68` | `$10.19` | `$25.47` | `$1.53` | Sourcing B (100% Instant LCSC In-Stock) candidate; CAVEAT: 32x10x2.5mm (2.5mm > 1.2mm top keepout, 825MHz/2.2GHz narrower than NN03-310 698-2700+GNSS) - requires Step 5 footprint/Z re-spin; Pulse W3796 C581406 (stk=2062, $1.25/$1.03, 40x7x3mm) also stocked |

### 3.5 Option 2D (Rev A Instant-Ship Baseline) Itemized Delta (`2026-12-07T23:52Z`)

Option 2D swaps out `U1` (`C7545129`), `U16` (`C31150506`), `Y2` (`C15643`), `U19` (`C2843335`), `J6` (`C2856804`), `U20` (`C2866077`), `U22` (`C424701`), and `ANT1` (`C5182408`) (`8` lines removed; `U15` `C2669654` shared w/ `U26` on `1` feeder) and adds the **`9`** live-verified LCSC in-stock lines below (`48` total BOM lines -> same `$158.35` Fixed NRE; `~715` joints -> `$13.92 / $27.84 / $49.10` labor; **`$419.37 / $794.63 / $1,958.26`** parts):

| RefDes | MPN | LCSC | Stock (`loss`) | Qty/Bd | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | Feeder | Role in Option 2D |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `U1` | `ESP32-S3FN8` | `C2913196` | `stk=2,147 (0)` | 1 | `$3.2715` | `$2.9209` | `$2.9209` | `$16.36` | `$29.21` | `$73.02` | `$1.53` | `8 MB` Flash SoC (`38` free `3.3 V` GPIOs) |
| `U_PSRAM` | `APS6404L-3SQR-ZR` | `C3040877` | `stk=816 (0)` | 1 | `$4.8670` | `$4.1659` | `$4.1659` | `$24.34` | `$41.66` | `$104.15` | `$1.53` | `8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM (`USON-8`) |
| `Y1` | `T201640MFBDE2X` | `C20885029` | `stk=45,554 (4)` | 1 | `$0.0846` | `$0.0846` | `$0.0846` | `$0.76` | `$1.18` | `$2.45` | `$1.53` | `40 MHz ±10 ppm` `12 pF` XTAL (`2×20 pF` `C1554` in `PASSIVES`) |
| `U15+U26` | `PCA9535AHF,128` | `C2669654` | `stk=103 (0)` | 2 | `$1.2156` | `$1.2156` | `$1.0698` | `$12.16` | `$24.31` | `$53.49` | `$1.53` | Dual `I2C0` expanders (`0x20` + `0x21`) sharing `1` feeder |
| `U27` | `XC6206P122MR(1uA)` | `C2827649` | `stk=14,527 (4)` | 1 | `$0.0915` | `$0.0915` | `$0.0915` | `$0.82` | `$1.28` | `$2.65` | `$1.53` | `1.2 V` `OV2640` `DVDD` LDO (`+3V3_CAM` fed) |
| `J6` | `XUNPU FPC-05F-24PH15` | `C2856821` | `stk=844 (0)` | 1 | `$0.1201` | `$0.1201` | `$0.1201` | `$0.60` | `$1.20` | `$3.00` | `$1.53` | `24-pin 0.5 mm` bottom-contact `OV2640` DVP ZIF |
| `XTAL_L` | `SDCL1005C24NJTDF` | `C74301` | `stk=140,893 (10)` | 1 | `$0.0061` | `$0.0061` | `$0.0061` | `$0.09` | `$0.12` | `$0.21` | `$1.53` | `24 nH` `0402` `XTAL_P` harmonic filter |
| `RF_C` | `0402CG1R8C500NT` | `C1553` | `stk=108,153 (10)` | 2 | `$0.0027` | `$0.0027` | `$0.0027` | `$0.05` | `$0.08` | `$0.16` | `$1.53` | `2 × 1.8 pF` `0402` `LNA_IN` `CLC` match shunt caps |
| `RF_L` | `SDCL1005C2N4STDF` | `C22727` | `stk=2,022 (10)` | 1 | `$0.0061` | `$0.0061` | `$0.0061` | `$0.09` | `$0.12` | `$0.21` | `$1.53` | `2.4 nH` `0402` `LNA_IN` `CLC` series inductor |
| `B2` *(bench)* | `ZIISOR TX4G-FPC-4015` | `C454896` | `stk=517 (0)` | 1 | `$0.3850` | `$0.3850` | `$0.3850` | `$1.93` | `$3.85` | `$9.62` | `$0.00` | Ordered in same JLCPCB/LCSC cart; snaps into SMT `J3` `U.FL` (`C88373`) |

---

## 4. Separate Bench Plug-In & 2-Wire Solder Modules (`Bucket3_BenchModules`)

Ordered separately from JLCPCB and snap-fitted/2-wire soldered at your bench into the 3D-printed shell (`$0` enclosure, `$0` external distributors):

| RefDes | Module / Spec | Source & SKU | `@Q5` | `@Q10` | `@Q25` | Ext Q5 | Ext Q10 | Ext Q25 | Notes |
|---|---|---|---|---|---|---|---|---|---|
| `DISP1` | Waveshare 2.16in 480x480 AMOLED (ESP32-S3-Touch-AMOLED-2.16 harvest) | Waveshare / AliExpress (`ESP32-S3-Touch-AMOLED-2.16`) | `$44.79` | `$44.79` | `$20.00` | `$223.95` | `$447.90` | `$500.00` | Tool-free ZIF J4; Q5/Q10 harvest from $44.79 Waveshare board; Q25 modeled w/ [Estimate — OEM panel RFQ ~$20] (25x harvest=$1,119.75) |
| `CAM1` | `OV5647` 5MP `22P` MIPI *(Opt 1A/2A)* / `OV2640` `24P` DVP *(Opt 2D ★)* | AliExpress (`OV5647-22P` / `OV2640-24P`) | `$8.37` / `$6.56` | `$8.37` / `$6.56` | `$6.30` / `$6.56` | `$41.85` (`2D`: `$32.80`) | `$83.70` (`2D`: `$65.60`) | `$157.50` (`2D`: `$164.00`) | Tool-free ZIF `J6`; Opt 2D `OV2640` 24-pin flex saves `-$9.05` @ Q5 & `-$18.10` @ Q10 (`$5.47–$6.56` non-promo AliExpress). |
| `FP1_SENSOR` | FPC1540/GF3208-class SPI side fingerprint die (for FP1_FPC) | Module Vendor RFQ (`FPC1540-class`) | `$7.00` | `$7.00` | `$6.00` | `$35.00` | `$70.00` | `$150.00` | [Estimate — vendor RFQ needed ~$6-$7 bare SPI die] mated to JLCPCB FP1_FPC; R502-A UART alt=$30.97 (too wide for 6.1-6.3mm edge) |
| `BT1` | 302035 / 322035 3.7V ~400-450mAh LiPo (<=3.20mm thick) | AliExpress / Battery Vendor (`302035-3.7V`) | `$2.74` | `$1.37` | `$1.64` | `$13.69` | `$13.69` | `$41.07` | 2-wire solder to B+/B-; discrete 10-pack MOQ ($13.69/10): 1 pack @ Q5/Q10 ($13.69), 3 packs @ Q25 ($41.07, 5 spares); must be <=3.20mm |
| `M1` | VC1027 / 1027 10x2.7mm 3V Coin ERM Vibration Motor | Adafruit / AliExpress (`Adafruit-1201 / 1027`) | `$1.95` | `$1.95` | `$0.28` | `$9.75` | `$19.50` | `$7.05` | 2-wire solder to U12 OUT+/OUT-; Q5/Q10 Adafruit 1201 $1.95/pc US; Q25 discrete 3x 10-packs AliExpress ($2.35/10=$7.05, 5 spares) |
| `U11_FERRITE` | 0.15mm MnZn Ferrite Absorber Sheet (for U11_COIL_FPC) | AliExpress (`0.15mm-Ferrite-Sheet`) | `$0.96` | `$0.48` | `$0.38` | `$4.79` | `$4.79` | `$9.58` | Optional NFC shield; discrete $4.79/sheet: 1 sheet @ Q5/Q10, 2 sheets @ Q25 (sticker alt=$0.44/pc) |
| `BENCH_SHIP` | US Module Shipping (Adafruit + AliExpress Choice) | USPS / AliExpress (`US-Module-Ship`) | `$0.00` | `$0.00` | `$0.00` | `$10.00` | `$12.00` | `$15.00` | [Estimate] Direct US module shipping for Adafruit M1 + AliExpress/Waveshare bench modules |
| **Total Bench Modules (incl. optional `U11_FERRITE` + est US ship)** | — | — | — | — | — | **`$339.03`** (`2D`: `$329.98`) | **`$651.58`** (`2D`: `$633.48`) | **`$880.20`**\* (`2D`: `$886.70`) | Without `U11_FERRITE`: `$334.24` / `$646.79` / `$870.62` (`2D`: `$325.19` / `$628.69` / `$877.12`). \*Q25 w/ `$44.79` Waveshare harvest = `$1,499.95`. |

---

## 5. Re-Sync Hook & Order-Ready Checklist

1. **Step 4 KiCad Sync:** Once `hardware/kicad/fab/bom_jlcpcb.csv` lands, replace the 8-line `PASSIVES` placeholder row (`C1525,C19702,C25744,C25900,C25741,C25905,C1523,C1554`) in `hardware/quotes-v6.csv` with exact passive C-codes and JLCPCB feeder count (`$1.53/line`) and re-sum `Bucket2_PCBA_JLCPCB` across `docs/quotes-v6.md`.
2. **JLCPCB Order Settings:** Export `70 × 70 mm` Gerbers (`8 mm` breakaway rails, `1.0 mm` fiducials, `3.2 mm` tooling holes), select **6L FR4, `0.80 mm` Prototype Special (recommended `Opt 2D`, or `0.60 mm` `Opt 1D`/`1A`), `ENIG-RoHS`, `Epoxy Filled & Capped` via-in-pad (`$0`), `0.15/0.25 mm` min via, Standard Double-Sided PCBA**, and upload the `100%` LCSC In-Stock **`Opt 2D`** BOM (add `B2` `C454896` loose in the same JLCPCB/LCSC order).
3. **Pre-Assembly Check:** Verify `302035` LiPo cell thickness **`<= 3.20 mm`** before soldering (`BT1`), and verify `SPK1` (`C19725765`, `46` left) + `U15`/`U26` (`C2669654`, `103` left -> needs `10` pcs @ Q5, `20` pcs @ Q10, `50` pcs @ Q25) stock before checkout.
