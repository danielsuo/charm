# charm

A standalone, watch-sized Muse thin client (**`38.00 × 55.40 × 14.00 mm`** core — Rev A.1c Slim Option B; `47.45 × 65.90 × 14.00 mm` across external `M1.6` heat-set bosses & SW lanyard lug) — talk to Muse over 4G LTE or Wi-Fi, read replies on a `1.78"` AMOLED, log standalone quad-GNSS, and snap `5 MP` flush photos with **zero phone tethering**.

## Status — Rev A.1b (8-Layer `JLC08101H-3313` + Slim Option B `Bronto Pebble`) Signed Off & Ready to Order

- **Quick Start — Order & Build:**
  - [**US Shopping List & JLCPCB Checkout Guide (`docs/SHOPPING_LIST.md`)**](docs/SHOPPING_LIST.md) — `3` core carts (JLCPCB + LCSC, Mouser/Newark + live-verified McMaster-Carr US hardware, Amazon US FBA incl. `EEMB LP402535-PCM`) + optional 4-slot ASA / JLC3DP print (`87/87` populated+loose LCSC SKUs live in stock, `0` NFC).
  - [**JLCPCB 8L Order Notes & Pre-Order Checkout Spec (`hardware/kicad/fab/JLCPCB_ORDER_NOTES.md`)**](hardware/kicad/fab/JLCPCB_ORDER_NOTES.md) — exact Standard Double-Sided PCBA settings (`0.10 mm` nano-coated stencil, SAC305 Type-4, BGA/DSBGA X-ray, Green LPI, no-wash / port-sealed `MK1`, `≥ 70×70 mm` panel rails), 59-part EasyEDA Pin-1 verification table, 2D Laplace PDN IR-drop, low-stock watch, and mandatory 30 s `J4` donor DMM chirality gate.
  - [**Complete Bill of Materials (`docs/BOM.md`)**](docs/BOM.md) — browsable `83`-feeder (`24` Basic + `59` Extended) `247`-placement SMT PCBA BOM + `4` loose LCSC parts (`SPK1`, non-reflow coin LRA `M1`, `B2`, `RT1`) + `4` off-board electronics + `18` enclosure/mechanical items ([`hardware/bom.csv`](hardware/bom.csv)).
  - [**Zero-Support Single-Plate 1:1 Fitment Kit Bambu Lab X1C `.3mf` (Single-Color AMS Slot 4, Textured PEI)**](hardware/enclosure/exports/charm_rev_a_all_in_one_x1c_ams.3mf) — **complete 1:1 Charm Rev A.1f dry-fit kit on Plate 1 (`13/13` zero-support watertight meshes = `ENC-01..ENC-11` incl. mating-face-down `ENC-11` bezel w/ `696.2 mm²` contact, `2.05 mm` W/E rails & `0` fragile pins + `2` mating `0.45 mm` split Dummy PCB halves `fcu_half` & `bcu_half`; `10` build items, `0` leftover parts, `Z = 0.000 mm`, `≥ 18.5 mm` XY spacing, `0.20 mm` Textured-PEI first layer + `0.12 mm` layers, `0.08 mm` EFC, single-color AMS Slot 4 with zero prime tower, zero supports, zero brim, zero skirt, zero raft)**; optional 4-color production enclosure plate: [`charm_bronto_pebble_x1c_ams.3mf`](hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) (`9.01 g`, zero supports) and [`charm_rev_a_dummy_pcb_x1c.3mf`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) (split dummy PCB halves + standalone `1.00 mm` `bare_shim`).
  - [**1:1 Zero-Support Dry-Fit Dummy PCB STLs & Single-Plate Fitment Kit (`hardware/enclosure/exports/`)**](hardware/enclosure/exports/) — [`charm_rev_a_all_in_one_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_all_in_one_x1c_ams.3mf) (100% zero-support single-color AMS Slot 4 1:1 fitment kit with 13 meshes / 10 items, mirrored as [`charm_rev_a_dryfit_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_dryfit_x1c_ams.3mf)), [`charm_rev_a_dummy_pcb_x1c.3mf`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) (standalone zero-support PCB gauge plate), and [`charm_rev_a_dummy_pcb_fcu_half.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_fcu_half.stl) + [`charm_rev_a_dummy_pcb_bcu_half.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_bcu_half.stl) (`35.10 × 52.50 × 0.90 mm` CAD / `0.88 mm` sliced when mated flat-to-flat — `+0.25 / +0.27 mm` Z & `≥ 0.27 mm` XY dry-fit clearance, `0.000 mm³` B-Rep collisions; standalone `bare_shim.stl` omitted from the all-in-one kit so it is never stacked as a 3rd layer) for caliper & physical dry-fit before ordering PCBA.
  - [**Human-Reviewable Electrical Pack (`docs/review/`)**](docs/review/README.md) — full 7-sheet [**Schematic PDF**](docs/review/charm_rev_a_schematic.pdf), 10-page [**8-Layer PCB Vector Plots PDF**](docs/review/charm_rev_a_pcb_8layer_plots.pdf), [**Top**](docs/review/charm_rev_a_assembly_top.pdf) & [**Bottom**](docs/review/charm_rev_a_assembly_bottom.pdf) Assembly/Fab PDFs, and `10` high-DPI per-layer PNGs.
  - [**8-Layer PCB Manufacturing Pack (`hardware/kicad/fab/`)**](hardware/kicad/fab/) — [`charm_rev_a_gerbers.zip`](hardware/kicad/fab/charm_rev_a_gerbers.zip), [`charm_jlcpcb_bom.csv`](hardware/kicad/fab/charm_jlcpcb_bom.csv), [`charm_jlcpcb_cpl.csv`](hardware/kicad/fab/charm_jlcpcb_cpl.csv), and [`charm-rev-a1.step`](hardware/kicad/fab/charm-rev-a1.step) (mirrored as [`charm_rev_a.step`](hardware/kicad/fab/charm_rev_a.step)).
  - [**Assembly & Printing SOP (`hardware/enclosure/ASSEMBLY.md`)**](hardware/enclosure/ASSEMBLY.md) · [**Board Spec (`docs/board-spec.md`)**](docs/board-spec.md) · *(Historical Rev A Archive: [`docs/PRE_ORDER_SIGNOFF_CHECKLIST.md`](docs/PRE_ORDER_SIGNOFF_CHECKLIST.md) · [`docs/GATE_A_AUDIT.md`](docs/GATE_A_AUDIT.md))*.
- **8-Layer PCB (`hardware/kicad/`):** Locked **`35.10 × 52.50 × 1.00 mm`** (`R = 1.00 mm` corners) 8-layer **`JLC08101H-3313`** `ENIG-RoHS` (`2U"`) + `$0` Epoxy POFV + `±10%` controlled impedance PCB with dual monolithic GND planes (`In1.Cu` & `In6.Cu`, `0.00 mm` non-GND), **`0` ERC errors**, **`0` DRC violations**, **`0` unconnected items**, **`83` SMT feeders (`24` Basic + `59` Extended) / `247` placements (`176` Top + `71` Bottom) / `0` consignment / `0` NFC** (Rev A.1b adds `U34` `TXU0101DCKR` on `MK1_SD_OUT`, `U35` `TXU0102DCUR` on `CAM_XCLK`/`CAM_RST_N`, `FB2` on `+3V3_GNSS`, `R4=5.1 kΩ` `C25905`, parallel PDN vias, local `C13` bypass, and `F.Cu`-only `Y3` routing).
- **Slim Option B Concept A Enclosure (`hardware/enclosure/`):** Parametric `build123d` B-Rep CAD (**`38.00 × 55.40 × 14.00 mm`** core, `-1.80 mm` slimmer than Rev A.1, **`9.01 g`** neat ASA, **100% zero-support FDM**, dry indoor-pocketable scope with `0` waterproofing consumables & `0` NFC, `0.270 mm` 360° PCB pocket/corner clearance), **`0 / 14,568` B-Rep collisions** (`0.000000 mm³` overlap against the real 253-solid Rev A.1c STEP, off-board harnesses, `4.73 mm` `+10%` EOL swelled `LP402535-PCM` with `+0.48 mm` nom / `+0.03 mm` linear-WC true EOL air-gap, `U34` `+0.210 mm` real B-Rep / `+0.010 mm` linear-WC front clearance, `SW1–4` stroke, `SW3` ±2.0 mm full-shutter travel with straight `+Z` split-line drop-in gate, integral inboard capture rail, and `ENC-01` closure tongue, `ENC-06` stepped flange, and `J8` SIM door), **`14/14` nom, RSS, & full linear WC Z-stacks PASS**, **`11 / 11` watertight STLs**, and Gate B automated checks passing (`firmware/tests/test_enclosure_gate_b.py`).
- **Firmware (`firmware/`):** Non-forking [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (`1ed2f5a`, ESP-IDF `v6.0.3`) integration with 4 ASan/UBSan/LSan host test suites (`-Wall -Wextra -Werror`), spec-sync + Gate B + Dummy PCB checks (`firmware/tests/`), and GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## Concept A (`Bronto Pebble` Slim Option B) Enclosure & Assembly Renders

| Studio 6-View Closed Enclosure (`38.00 × 55.40 × 14.00 mm` Core) | Exploded Assembly & All Internal Harnesses |
|---|---|
| ![Concept A Studio 6-View Closed](hardware/enclosure/renders/01_studio_6view_closed.png) | ![Concept A Exploded Assembly & Harnesses](hardware/enclosure/renders/02_exploded_assembly_and_harnesses.png) |

| Exact B-Rep 2D Cross-Sections & DFM Clearances | Bambu Lab X1C + 4-Slot AMS Print Plate (`.3mf`, All Parts `Z = 0.00 mm`) |
|---|---|
| ![Concept A 2D Cross-Sections & DFM](hardware/enclosure/renders/03_cross_sections_and_dfm_2d.png) | ![Bambu X1C 4-Slot AMS Plate Preview](hardware/enclosure/renders/04_bambu_x1c_ams_plate_preview.png) |

### All-in-One Single-Plate Bambu X1C AMS Print Map & 1:1 Dummy PCB Dry-Fit

![All-in-One Single-Plate Bambu X1C AMS Plate Preview](hardware/enclosure/renders/06_all_in_one_x1c_ams_plate_preview.png)

![Charm Rev A.1 1:1 Dummy PCB and Bambu X1C Dry-Fit Plate](hardware/enclosure/renders/05_dummy_pcb_and_dryfit_plate.png)

---

## 8-Layer PCB (`JLC08101H-3313`) & Stack Renders

| 8-Layer PCB 3D Top (`F.Cu <= 1.00 mm`) | 8-Layer PCB 3D Bottom (`B.Cu <= 2.40 mm`, 3P `J_BT1`, `M1` Wire Pads, `SPK1` Pads, `0` NFC) |
|---|---|
| ![PCB 3D Top](hardware/kicad/renders/render_3d_pcb_top.png) | ![PCB 3D Bottom](hardware/kicad/renders/render_3d_pcb_bottom.png) |

<details>
<summary>2D Copper, 8L Inner Planes (In1–In6), Assembly Drawings & Mechanical Stack Views (click to expand)</summary>

| `F.Cu` Signal & `CAM1` Cutout | `B.Cu` Modem/Power/Buttons & `J1` Notch | Inner Planes (`In1.Cu`–`In6.Cu` w/ Dual Pure GND) |
|---|---|---|
| ![2D F.Cu](hardware/kicad/renders/render_2d_f_cu.png) | ![2D B.Cu](hardware/kicad/renders/render_2d_b_cu.png) | ![2D Inner Layers](hardware/kicad/renders/render_2d_inner_layers.png) |

| Top Assembly (`F.Fab` / Silkscreen) | Bottom Assembly (`B.Fab` / Silkscreen) |
|---|---|
| ![2D Top Assembly](hardware/kicad/renders/render_2d_assembly_top.png) | ![2D Bottom Assembly](hardware/kicad/renders/render_2d_assembly_bottom.png) |

| Schematic Front Display Envelope | Isometric Z-Stack Concept | Rear Flush Module Layout |
|---|---|---|
| ![Front Display Stack](hardware/kicad/renders/render_3d_front_display.png) | ![Exploded Z-Stack](hardware/kicad/renders/render_3d_exploded_iso.png) | ![Rear Flush Stack](hardware/kicad/renders/render_3d_back_flush_stack.png) |

</details>

---

## Manufacturing & 3D-Print Assets

### 3D-Print & Enclosure CAD Pack (`hardware/enclosure/`)
- **Bambu Lab X1C + 4-Slot AMS Slicer Plate:** [`charm_bronto_pebble_x1c_ams.3mf`](hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) (`0.12 mm` Arachne, neat ASA `0%` CF/GF, `11/11` zero-support parts flush at `Z = 0.00 mm`, all AMS swaps complete in Layers 1–4).
- **STEP, GLB & Verification Manifest:** [`charm_bronto_pebble_assembly.step`](hardware/enclosure/cad/charm_bronto_pebble_assembly.step) · [`charm_bronto_pebble_dfm.step`](hardware/enclosure/cad/charm_bronto_pebble_dfm.step) · [`charm_bronto_pebble_assembly.glb`](hardware/enclosure/cad/charm_bronto_pebble_assembly.glb) · [`assembly_manifest.json`](hardware/enclosure/cad/assembly_manifest.json).
- **Enclosure Docs & Parametric Scripts:** [`ASSEMBLY.md`](hardware/enclosure/ASSEMBLY.md) · [`BOM-enclosure.md`](hardware/enclosure/BOM-enclosure.md) · [`BOM-enclosure.csv`](hardware/enclosure/BOM-enclosure.csv) · [`build_bronto_pebble.py`](hardware/enclosure/scripts/build_bronto_pebble.py) · [`export_3mf.py`](hardware/enclosure/scripts/export_3mf.py) · [`render_enclosure_views.py`](hardware/enclosure/scripts/render_enclosure_views.py).
- **All 11 Watertight STLs (`0` open edges, [`hardware/enclosure/cad/stl/`](hardware/enclosure/cad/stl/)):**
  - Slot 1 — Terracotta (`#DE7036`): [`01_front_shell_terracotta.stl`](hardware/enclosure/cad/stl/01_front_shell_terracotta.stl) · [`02_rear_shell_terracotta.stl`](hardware/enclosure/cad/stl/02_rear_shell_terracotta.stl) · [`08_btn_sw2_snap_terracotta.stl`](hardware/enclosure/cad/stl/08_btn_sw2_snap_terracotta.stl) · [`09_btn_sw4_pwr_terracotta.stl`](hardware/enclosure/cad/stl/09_btn_sw4_pwr_terracotta.stl) · [`11_front_bezel_frame_terracotta.stl`](hardware/enclosure/cad/stl/11_front_bezel_frame_terracotta.stl)
  - Slot 2 — Apricot Cream (`#F5CBA0`): [`03_rear_belly_inlay_cream.stl`](hardware/enclosure/cad/stl/03_rear_belly_inlay_cream.stl) · [`05_cam_trim_ring_cream.stl`](hardware/enclosure/cad/stl/05_cam_trim_ring_cream.stl) · [`07_btn_sw1_talk_cream.stl`](hardware/enclosure/cad/stl/07_btn_sw1_talk_cream.stl)
  - Slot 3 — Burnt Sienna (`#A6481D`): [`04_rear_dorsal_spots_sienna.stl`](hardware/enclosure/cad/stl/04_rear_dorsal_spots_sienna.stl) · [`10_slider_sw3_privacy_sienna.stl`](hardware/enclosure/cad/stl/10_slider_sw3_privacy_sienna.stl)
  - Slot 4 — Matte Black (`#1E1E22`): [`06_cam_inner_baffle_black.stl`](hardware/enclosure/cad/stl/06_cam_inner_baffle_black.stl)

### 1:1 Printable Dummy PCB & All-in-One Single-Plate Pack (`hardware/enclosure/exports/`)
- **Bambu Lab X1C `.3mf` Projects (All Meshes Watertight & Flush at `Z = 0.000 mm`, `0.20 mm` Textured-PEI First Layer + `0.12 mm` Layer Height):**
  - **Zero-Support Single-Color 1:1 Fitment Kit Plate (AMS Slot 4, Textured PEI, Recommended):** [`charm_rev_a_all_in_one_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_all_in_one_x1c_ams.3mf) *(identically mirrored at [`charm_rev_a_dryfit_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_dryfit_x1c_ams.3mf))* — all `13/13` 1:1 fitment-kit meshes (`ENC-01..ENC-11` incl. mating-face-down `ENC-11` w/ `696.2 mm²` contact & `2.05 mm` rails + `2` mating `0.45 mm` split Dummy PCB halves `fcu_half` & `bcu_half` = `10` build items; standalone `bare_shim` omitted so every piece assembles once with zero leftovers) on one `256 × 256 mm` X1C Plate 1 in **single-color AMS Slot 4** (`0.20 mm` first layer + `0.12 mm` layers, `0.08 mm` EFC, zero filament swaps, zero prime tower, zero supports, zero brim, zero skirt, zero raft, `≥ 18.5 mm` XY spacing).
  - **Standalone Zero-Support Split Dummy PCB Plate (Subset):** [`charm_rev_a_dummy_pcb_x1c.3mf`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) — `0.20 / 0.12 mm` Arachne, AMS Slot 4, zero supports/brim/skirt/prime-tower, includes flat `0.45 mm` `fcu_half` + flat `0.45 mm` `bcu_half` (mate flat-to-flat for populated 2-sided dry-fit) + standalone `1.00 mm` `bare_shim` (separate bare-board outline/drill gauge — never stack with `fcu_half + bcu_half`).
- **Individual Watertight STLs & Verification Manifest (`0.000000 mm³` B-Rep Collisions):**
  - [`charm_rev_a_dummy_pcb_fcu_half.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_fcu_half.stl) — 100% zero-support flat-printed `0.45 mm` `F.Cu` split half (all `F.Cu` ICs + lower `J1` half + 3× `Ø1.92 mm` `1.75 mm`-filament alignment holes; `0.00 mm²` overhang, `1,750.3 mm²` flat bed contact).
  - [`charm_rev_a_dummy_pcb_bcu_half.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_bcu_half.stl) — 100% zero-support flat-printed `0.45 mm` `B.Cu` split half (all `B.Cu` components + upper `J1` half + `44°` self-supporting switch stems + recessed `SPK1` pads + open `MK1` port + 3× `Ø1.92 mm` alignment holes; `1,754.0 mm²` bed contact; press flat-to-flat with `fcu_half` for `0.90 mm` CAD / `0.88 mm` sliced 2-sided PCBA = `+0.25 / +0.27 mm` Z & `≥ 0.27 mm` XY clearance!).
  - [`charm_rev_a_dummy_pcb_bare_shim.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_bare_shim.stl) — standalone 100% support-free `1.00 mm` bare board outline, `CAM1` cutout, `J1` notch, and 13-drill gauge (`1,696.7 mm²` bed contact; omitted from all-in-one kit — never stack with `fcu_half + bcu_half`).
  - [`charm_rev_a_dummy_pcb.step`](hardware/enclosure/exports/charm_rev_a_dummy_pcb.step) · [`dummy_pcb_manifest.json`](hardware/enclosure/exports/dummy_pcb_manifest.json) · [`build_dummy_pcb.py`](hardware/enclosure/scripts/build_dummy_pcb.py) · [`render_dummy_pcb_views.py`](hardware/enclosure/scripts/render_dummy_pcb_views.py).

### 8-Layer PCB Fabrication & Electrical Review Pack (`hardware/kicad/fab/` & `docs/review/`)
- **Human-Reviewable Schematic & 8-Layer PCB Plots ([`docs/review/README.md`](docs/review/README.md)):** [`charm_rev_a_schematic.pdf`](docs/review/charm_rev_a_schematic.pdf) (all `7` sheets) · [`charm_rev_a_pcb_8layer_plots.pdf`](docs/review/charm_rev_a_pcb_8layer_plots.pdf) (`F.Cu`, `In1`–`In6.Cu`, `B.Cu`, `F`/`B.Silkscreen`) · [`charm_rev_a_assembly_top.pdf`](docs/review/charm_rev_a_assembly_top.pdf) · [`charm_rev_a_assembly_bottom.pdf`](docs/review/charm_rev_a_assembly_bottom.pdf) · `10` high-DPI PNGs in [`docs/review/layers/`](docs/review/layers/) · [`export_review_pack.py`](hardware/kicad/scripts/export_review_pack.py).
- **Gerbers & Drill Files (8L `JLC08101H-3313`, `1.00 mm`, ENIG `2U"`, `$0` Epoxy POFV, `±10%` Impedance):** [`charm_rev_a_gerbers.zip`](hardware/kicad/fab/charm_rev_a_gerbers.zip) + raw files in [`hardware/kicad/fab/gerbers/`](hardware/kicad/fab/gerbers/) (`20` Gerber/drill/job files).
- **JLCPCB Turnkey PCBA Files:** [`charm_jlcpcb_bom.csv`](hardware/kicad/fab/charm_jlcpcb_bom.csv) (`83` feeders [`25B+2Pref+56E`], `0` consignment) · [`charm_jlcpcb_cpl.csv`](hardware/kicad/fab/charm_jlcpcb_cpl.csv) (`239` placements [`168` Top + `71` Bot] — 57/57 polarized/keyed Pin-1 rotations verified in [`JLCPCB_ORDER_NOTES.md`](hardware/kicad/fab/JLCPCB_ORDER_NOTES.md)) · [`charm_rev_a_dnp_assembly.csv`](hardware/kicad/fab/charm_rev_a_dnp_assembly.csv).
- **3D PCB STEP & Verification Reports:** [`charm-rev-a1.step`](hardware/kicad/fab/charm-rev-a1.step) (identical mirror [`charm_rev_a.step`](hardware/kicad/fab/charm_rev_a.step)) · [`erc_report.json`](hardware/kicad/fab/erc_report.json) (`0` errors / `0` warnings) · [`drc_report.json`](hardware/kicad/fab/drc_report.json) (`0` violations).
- **KiCad 10 Sources:** [`charm.kicad_pro`](hardware/kicad/charm.kicad_pro) · [`charm.kicad_sch`](hardware/kicad/charm.kicad_sch) (+ 6 hierarchical sheets in [`sheets/`](hardware/kicad/sheets/)) · [`charm.kicad_pcb`](hardware/kicad/charm.kicad_pcb) · [`libs/`](hardware/kicad/libs/).

---

## BOM, Shopping List & Budget Rollup (`1`-Build Bring-Up vs. `Q5` Batch)

Full vendor carts, verified URLs, and step-by-step JLCPCB checkout settings: [**`docs/SHOPPING_LIST.md`**](docs/SHOPPING_LIST.md) · Full itemized BOM: [**`docs/BOM.md`**](docs/BOM.md) · Machine-readable quote ledger: [`hardware/quotes-v6.csv`](hardware/quotes-v6.csv) *(historical Rev A matrix: [`docs/quotes-v6.md`](docs/quotes-v6.md))*.

| Order / Cart | Vendor | Pricing Basis (`Dec 20, 2026`) | `1`-Build Bring-Up *(MOQ 5 PCBs)* | `Q5` Complete (`5` Builds) |
|---|---|---|---:|---:|
| **Order 1A — JLCPCB 8L PCB + SMT PCBA** *(w/ `≥70×70` rails, `0.10 mm` stencil, X-ray)* | JLCPCB (China) | Live bare PCB **`$157.43`** + live SMT parts **`$459.75`** (`$91.95/bd`) + realistic double-sided Standard PCBA fees (schedule floor `$808.60`) | **`~$884–$914`** *(Q5 turnkey)* | **`~$884–$914`** (`~$177–$183/bd`) |
| **Order 1B — `4` Loose LCSC Assembly Parts** (`SPK1`, `M1`, `B2`, `RT1`; `0` NFC) | LCSC (China) | Live LCSC retail (`4/4` in stock) | `$16.73` *(5× sets w/ spares; `$3.35` for 1×)* | **`$16.73`** (`$3.35/bd`) |
| **Order 2 — 3P `JST ACH` Harness** (`ACHR-03V-S` + `3× SACH-003G-P0.2`) | Mouser / Newark (US) | Live US stock (`2/2` in stock) | `$0.49` | **`$2.44`** (`$0.49/bd`) |
| **Order 3 — `BT1` (`LP402535-PCM`), Display, Camera & Live-Verified McMaster Mech Kit** | Amazon US (FBA) + McMaster-Carr | Live US stock (`92000A004`, `92120A150`, `86375K151`) | `$173.15` *(`$116.22` Amazon + `$56.93` McMaster)* | **`$398.06`** *(`$341.13` Amazon + `$56.93` shared packs)* |
| **All-In Electronics + Mechanical Hardware** *(excl. shipping & 3DP spools)* | `3` Core Carts | Live + realistic JLCPCB checkout est. | **`~$1,075–$1,105`** *(incl. 4 spare PCBAs + 25+ build HW)* | **`~$1,301–$1,331` (`~$260–$266/unit`)** |
| **Optional Order 4 — Home 3DP 4-Slot Neat ASA** (or JLC3DP SLA / MJF PA12) | West3D / Polymaker US | Free US shipping (`4/4` in stock) | `+$87.36` (West3D) / `+$105.96` (Polymaker) | `+$87.36` / `+$105.96` |

---

## Size & Capability vs. Apple Watch & Google Pixel Watch

Official smartwatch specs from [Apple Watch Compare](https://www.apple.com/watch/compare/), [Apple Watch Series 10/11](https://support.apple.com/en-us/121202), [Apple Watch Ultra](https://support.apple.com/en-us/111832), [Apple Watch SE](https://www.apple.com/apple-watch-se/specs/), and [Google Pixel Watch Specs](https://store.google.com/product/pixel_watch_4_specs?hl=en-US).

| Device | Case Dimensions (`H × W × D`) | Footprint (`XY` Box / Circle) | Bounding Volume | Display | Battery | Cellular / GNSS / Camera |
|---|---|---|---|---|---|---|
| **Charm Rev A.1d (`Bronto Pebble` Slim B)** | **`55.40 × 38.00 × 14.00 mm` core** *(`65.90 × 47.45 × 14.00 mm` w/ lugs)* | `2,105.2 mm²` core rect | `~29.5 cm³` core | `1.78"` `368 × 448` (`~977 mm²`) QSPI AMOLED | `320 mAh` (`EEMB LP402535-PCM`, UL1642/62133-2, 3P `JST ACH` + `RT1`) | **Standalone** 4G LTE Cat-1 bis (`4FF` Nano-SIM) + Quad-GNSS + Wi-Fi/BLE + **`5 MP` Flush Camera** |
| **Apple Watch Small (`42 mm` S10/S11)** *(SE 3 `40 mm`)* | `42.0 × 36.0 × 9.7 mm` *(SE: `40 × 34 × 10.7`)* | `1,512 mm²` rect | `~14.7 cm³` | `374 × 446` (`970 mm²`) LTPO3 OLED | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Large (`46 mm` S10/S11)** *(SE 3 `44 mm`)* | `46.0 × 39.0 × 9.7 mm` *(SE: `44 × 38 × 10.7`)* | `1,794 mm²` rect | `~17.4 cm³` | `416 × 496` (`1,196 mm²`) LTPO3 OLED | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Ultra (`49 mm` Ultra 2/3/4)** | `49.0 × 44.0 × 12.0 mm` | `2,156 mm²` rect | `~25.9 cm³` | `410 × 502` / `422 × 514` OLED | `36–50 h` rated | Phone-paired (iOS); LTE + dual-freq GPS; **no camera** |
| **Pixel Watch Small (`41 mm` PW4/PW5)** | `Ø 41.0 × 12.3 mm` round | `1,320 mm²` circle | `~16.2 cm³` | `320 ppi` Actua 360 LTPO AMOLED | `325–332 mAh` | Phone-paired (Android); optional LTE + GPS; **no camera** |
| **Pixel Watch Large (`45 mm` PW4/PW5)** | `Ø 45.0 × 12.3 mm` round | `1,590 mm²` circle | `~19.6 cm³` | `320 ppi` Actua 360 LTPO AMOLED | `455–465 mAh` | Phone-paired (Android); optional LTE + GPS; **no camera** |

**Key takeaway:** Charm Rev A.1d Slim Option B's **`55.40 × 38.00 × 14.00 mm`** core (`-1.80 mm` slimmer than Rev A.1) is narrower than a `46 mm` Apple Watch (`38.0` vs. `39.0 mm`) and smaller in XY footprint (`2,105` vs. `2,156 mm²`) than an Apple Watch Ultra while packing a UL1642/62133-2 `320 mAh` `EEMB LP402535-PCM` pouch cell (`+0.496 mm` nom / `+0.046 mm` WC true EOL swell air-gap), a `1.78"` `368 × 448` AMOLED, a flush `5 MP` camera, `32 GB` eMMC, hinged `4FF` Nano-SIM, closed-loop LRA haptics, and standalone `ESP32-S3` + Cat-1 bis LTE + quad-GNSS compute in a **`31.4 g`** 3D-printed shell.

---

## Hardware Architecture (Rev A.1d — 8-Layer `JLC08101H-3313`, Slim Option B, Zero NFC)

- **3-Tier Stacked Mechanicals (`38.00 × 55.40 × 14.00 mm` core):** `2.67 mm` Tier-1 display (`DO0180FMST08` w/ rear film, `0.05 mm` `HW-07` bezel PSA on `≥ 0.85 mm` ledges) | `35.10 × 52.50 × 1.00 mm` 8-layer `JLC08101H-3313` PCB (`PCB_Z_F = 4.17 mm` giving `+0.210 mm` real B-Rep / `+0.010 mm` linear-WC clearance for `U34` `SOT-363`, `0.270 mm` 360° PCB pocket/corner clearance, `1.15 mm` Z-seat span `Z = [4.16, 5.31]` clearing `1.00/1.05/1.10 mm` PCBs, `B.Cu <= 2.44 mm`, `9.0 × 9.0 mm` `CAM1` through-cutout, `J1` USB-C bottom-right notch, `13` `B.Cu` `Ø1.0 mm` bring-up test pads) | Tier-3 `EEMB LP402535-PCM` `320/300 mAh` battery bay (`HW-04` `0.114 mm` `1-mil` Kapton + `2-mil` 3M `467MP` transfer PSA, `0.00 mm` Z-foam + `HW-05` `2× 0.50 mm` lateral west Poron strip [`30–37%` compression] + `HW-05b` `3× 0.50 mm` south overhang pad, `+0.496 mm` nom / `+0.046 mm` WC true air-gap above `4.73 mm` `+10%` EOL swell, `1.05 mm` solid neat ASA rear wall, **zero NFC**).
- **Modular Assembly Interconnects:** Loose non-reflow coin LRA `M1` (`LD0832AA-0099F`, `C2682305`) mounts via 3M PSA in `ENC-02` east cradle `(32.275, 23.50)` with 2× `B.Cu` wire solder pads; `BT1` (`EEMB LP402535-PCM` `320 mAh` + pouch-taped `RT1` `C5439719` `10 kΩ` NTC on a `28 AWG` 3P `JST ACH` pigtail) plugs into top-entry, side-feed `J_BT1` (`JST BM03B-ACHSS-GAN-ETF(LF)(SN)`, `C5118705`); `SPK1` (`HDK-150808ZA-8P`, `C52164134`) pre-sticks to `ENC-02`'s `0.80 mm` `Z = 8.55 mm` chimney sealing land (`30%` Poron compression) to seat on `B.Cu` spring pads; `B2` (`BW4GFNX39-15B1`, `C496569`) snaps onto `J3` U.FL via `3` integral east-wall coax stowage guides (`R_min = 6.15 mm`).
- **Compute & Storage:** `ESP32-S3FN8` (`C2913196`, `8 MB` internal flash) + `APS6404L-3SQR-ZR` (`C3040877`, `8 MB` Quad PSRAM on `GPIO26..32`, `CONFIG_SPIRAM_XIP_FROM_PSRAM=n`, freeing `38/38` `+3V3` GPIOs) + Samsung `KLMBG2JETD-B041` (`C2803245`, `32 GB` eMMC 5.1 at `/sdcard` over `1-bit` SDMMC with JEDEC `CMD5` sleep) + dual `PCA9535AHF,128` expanders (`U15 @ 0x20`, `U26 @ 0x21`) + `TCA9548ARGER` I2C mux (`U25 @ 0x70`).
- **Display & Touch:** Harvested Waveshare `DO0180FMST08` `1.78"` `368 × 448` QSPI AMOLED + `2.5D` cover glass + integrated `FT3168` (`0x38`) / `CST820` (`0x15`) touch on dual-source `CHIN-BAN GY071S034` / `AXE534127` 34-pin `0.40 mm` B2B (`C49451423`, `IM[2:0]=010` QSPI, `TP_VDD` on `+3V3_DISP`), power-gated via `U24` `TPS22916CNYFPR` (`C2655476`).
- **Camera (`CAM1`):** Flush `5 MP` `OV5640-FF` (`8.5 × 8.5 × 5.10 mm` inside `9.0 × 9.0 mm` PCB cutout) driven over 8-bit `LCD_CAM` DVP (`J6` bottom-contact `FPC-05F-24PH15`, `C2856821`, `k -> 25-k` remap) with sequenced TI `U21` (`2.80 V ±1%` `TLV75728PDBVR`, `C2863639` + `FB1` LC-filtered `AVDD`) + `U27` (`1.50 V ±1%` `TLV75515PDBVR`, `C2867152`) + `U35` `TXU0102DCUR` (`C5217871`, `3.3 V -> 2.80 V` `I_off` translator on `CAM_XCLK`/`CAM_RST_N`) behind `U18` `TPS22916CNYFPR`.
- **Cellular (`S2`), Standalone Quad-GNSS (`G1`) & Wi-Fi/BLE:** Quectel `EG800Q-NA` Cat-1 bis (`C20068931`, `10/5 Mbps`, `J8` `XUNPU SMN-305-ARP7` Nano-SIM `C720512` w/ active-LOW `AT+QSIMDET=1,0` + `ESDALC6V1W5` `C703691`, `SN74AVC4T774RSVR` + `TXU0102DCUR` translators) + `AT6558R-5N32` quad-constellation GNSS (`C500608`, `U33` `TXU0202DCUR` `I_off` UART2 isolator, `FB2` `C85812` on `+3V3_GNSS`, `Y2` `T2016C-A5A9-26.00MHz` `±0.5 ppm` TCXO, `Y3` `3131M-32.768DW08LLL` `8 pF` `F.Cu`-only, `F1` `B39162B4327P810` SAW, `U30` `MAX2659ELT+T` LNA, `VDD_BK=+3V3` hot-start) sharing `J3` `U.FL` (`B2` wideband LTE+GNSS FPC) via cold-switched `U31` `Infineon BGS12P2L6E6327` RF SPDT (`>= 40 dB` isolation, `L5` `27 nH` ESD shunt) + Pulse `W3008` `2.4 GHz` ceramic antenna (`ANT2`, `C581402`).
- **Audio, Sensors, Power & Unlock:** `ICS-43434` I2S mic (`F.Cu` bottom-port at `12.62, 3.30`, `U32` `TXU0102DCUR` clock isolation + `U34` `TXU0101DCKR` `MK1_SD_OUT` `I_off` isolation) + `MAX98357A` amp + `HDK-150808ZA-8P` speaker; `BMI270` IMU (motion-hold + die temperature for thermal/cold-pack gates); `DRV2605LDGST` (`C425927`) closed-loop LRA + `M1` `LD0832AA-0099F`; `BQ24074` (`USB500` `450–500 mA` + `4.50 V` `VIN-DPM`, `R4=5.1 kΩ` `C25905` `174.5 mA` typ / `193.1 mA` max `0.644C` min-cap charge, `RT1` pouch NTC + FW `CHG_CE` `43°C`/`40°C` inhibit) + `MAX17048G` + dual `TPS63020` (`+3V3 = 3.174 V`, `MODEM_3V8_PRE = 3.833 V`, parallel PDN vias + local `C13` bypass) + `TPS22965` (`MODEM_VBAT` w/ `5 × 100 µF 10 V T520` polymer `CBULK1..5`); `SW1–4` (`TALK`, `SNAP`, `POWER`, `SP3T` `K3-1311S-F1` `LOCK / LIVE / MIC-OFF` cutting mic power via `Q1` in hardware) + `BLE + BMI270 + 3×3` swipe unlock.

---

## Firmware Build & Verification (`firmware/`)

1. **Host C/C++ (`ASan`/`UBSan`), Spec-Sync & Gate B Enclosure Contract Tests:**
   ```bash
   git submodule update --init --recursive
   cmake -S firmware/tests -B build-host
   cmake --build build-host -j
   ctest --test-dir build-host --output-on-failure -V
   python3 firmware/tests/test_board_spec_sync.py
   python3 firmware/tests/test_enclosure_gate_b.py
   python3 firmware/tests/test_dummy_pcb_and_review_pack.py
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

- [`docs/SHOPPING_LIST.md`](docs/SHOPPING_LIST.md) — final live-verified Rev A.1 US Shopping List (3 core carts + optional ASA/JLC3DP) & JLCPCB checkout guide.
- [`docs/BOM.md`](docs/BOM.md) — complete browsable Rev A.1 electronics (`83` SMT + `4` loose LCSC SKUs + `4` off-board, `0` NFC) & mechanical BOM.
- [`hardware/kicad/fab/JLCPCB_ORDER_NOTES.md`](hardware/kicad/fab/JLCPCB_ORDER_NOTES.md) — Rev A.1 8L stackup, `F-01` checkout controls, 57-part EasyEDA CPL table, 2D Laplace PDN IR-drop, low-stock watch & bring-up checklist.
- [`docs/review/`](docs/review/README.md) — human-reviewable 7-sheet Schematic PDF, 10-page 8-layer PCB vector PDF, Top/Bottom Assembly/Fab PDFs, and `10` high-DPI per-layer PNGs.
- [`docs/board-spec.md`](docs/board-spec.md) & [`docs/board-spec-v6-square.md`](docs/board-spec-v6-square.md) — locked Rev A.1 mechanical, electrical, pinout, and 8L PCB specification.
- [`docs/firmware-architecture.md`](docs/firmware-architecture.md) — non-forking `muse-gadget-sdk` integration, `board_charm_v6.h` pin contract, `partitions_charm.csv`, radio/GNSS arbitration, and `3×3` pattern + privacy lock *(historical v5→Rev A delta: [`docs/firmware-v6-delta.md`](docs/firmware-v6-delta.md))*.
- [`hardware/quotes-v6.csv`](hardware/quotes-v6.csv) — live JLCPCB + US bench module quotes (`Q5`–`Q25`) *(historical Rev A comparison matrix: [`docs/quotes-v6.md`](docs/quotes-v6.md))*.
- [`docs/design-notes.md`](docs/design-notes.md) — historical architectural decision log (`v1` → `Rev A`).
- [`hardware/bom.csv`](hardware/bom.csv) & [`hardware/bom-v6-square.csv`](hardware/bom-v6-square.csv) — canonical Rev A.1 electronics BOM synced 1:1 with KiCad and `test_board_spec_sync.py`.
- [`hardware/enclosure/`](hardware/enclosure/) — Concept A (`Bronto Pebble`) `build123d` CAD sources, Bambu X1C `.3mf`, `10` watertight STLs, STEP/GLB exports, `5` studio/DFM/dry-fit renders, [`ASSEMBLY.md`](hardware/enclosure/ASSEMBLY.md), and [`BOM-enclosure.md`](hardware/enclosure/BOM-enclosure.md).
- [`hardware/kicad/`](hardware/kicad/) — parametric KiCad 10 schematics, 8-layer PCB, custom libraries, [`fab/`](hardware/kicad/fab/) outputs (Gerbers, BOM, CPL, STEP, DRC/ERC JSON), and [`renders/`](hardware/kicad/renders/) PNGs.
- [`firmware/`](firmware/) — ESP-IDF `v6.0.3` components, `muse-gadget-sdk` submodule, and `tests/` suite.


