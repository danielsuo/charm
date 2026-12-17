# charm

A standalone, watch-sized Muse thin client (**`37.60 × 47.30 × 14.20 mm`** core; `41.20 × 50.50 × 14.20 mm` with crest & tail lugs) — talk to Muse over 4G LTE or Wi-Fi, read replies on a `1.78"` AMOLED, log standalone GPS, and snap `5 MP` flush photos with **zero phone tethering** and **zero user soldering**.

## Status — Rev A (`W1-ZS-290` 8-Layer + Concept A `Bronto Pebble`) Ready to Order

- **Quick Start — Order & Build:**
  - [**US Shopping List & JLCPCB Checkout Guide (`docs/SHOPPING_LIST.md`)**](docs/SHOPPING_LIST.md) — `3` core carts (JLCPCB + LCSC, TinyCircuits US, Amazon US FBA) + optional 4-slot ASA / JLC3DP print (`39` verified links, `85/85` LCSC SKUs live in stock).
  - [**Complete Bill of Materials (`docs/BOM.md`)**](docs/BOM.md) — browsable `81`-feeder SMT PCBA BOM + `3` loose LCSC modules + `4` off-board electronics + `20` Bucket 5 enclosure/mechanical items ([`hardware/bom.csv`](hardware/bom.csv)).
  - [**Bambu Lab X1C + 4-Slot AMS Print Plate (`.3mf`)**](hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) — `10/10` watertight STLs seated flush at `Z = 0.00 mm`, neat RF-safe ASA (`0%` CF/GF), `5.71 g` printed mass.
  - [**1:1 Dry-Fit Dummy PCB (`.3mf` + STLs, `hardware/enclosure/exports/`)**](hardware/enclosure/exports/) — [`charm_rev_a_dummy_pcb_x1c.3mf`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) (standalone X1C plate), [`charm_rev_a_dryfit_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_dryfit_x1c_ams.3mf) (combined Concept A shell + Dummy PCB), and [`charm_rev_a_dummy_pcb.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb.stl) (`35.10 × 44.80 × 1.00 mm`, `45` component envelopes, `0` B-Rep collisions) for caliper & physical dry-fit before ordering PCBA.
  - [**Human-Reviewable Electrical Pack (`docs/review/`)**](docs/review/README.md) — full 7-sheet [**Schematic PDF**](docs/review/charm_rev_a_schematic.pdf), 10-page [**8-Layer PCB Vector Plots PDF**](docs/review/charm_rev_a_pcb_8layer_plots.pdf), [**Top**](docs/review/charm_rev_a_assembly_top.pdf) & [**Bottom**](docs/review/charm_rev_a_assembly_bottom.pdf) Assembly/Fab PDFs, and `10` high-DPI per-layer PNGs.
  - [**8-Layer PCB Manufacturing Pack (`hardware/kicad/fab/`)**](hardware/kicad/fab/) — [`charm_rev_a_gerbers.zip`](hardware/kicad/fab/charm_rev_a_gerbers.zip), [`charm_jlcpcb_bom.csv`](hardware/kicad/fab/charm_jlcpcb_bom.csv), [`charm_jlcpcb_cpl.csv`](hardware/kicad/fab/charm_jlcpcb_cpl.csv), and [`charm_rev_a.step`](hardware/kicad/fab/charm_rev_a.step).
  - [**Pre-Order Electrical Audit & Sign-Off Checklist (`docs/PRE_ORDER_SIGNOFF_CHECKLIST.md`)**](docs/PRE_ORDER_SIGNOFF_CHECKLIST.md) — clean-room blind electrical, polarity, FPC/B2B, RF, and 60-part JLCPCB CPL rotation audit (**`HOLD`** pending 5 pre-order blockers `F-01`..`F-05`) + Phase 1 caliper dry-fit, Phase 2 JLCPCB 2D/3D viewer, and Phase 3 bench bring-up gates.
  - [**Assembly & Printing SOP (`hardware/enclosure/ASSEMBLY.md`)**](hardware/enclosure/ASSEMBLY.md) · [**Gate A Audit (`docs/GATE_A_AUDIT.md`)**](docs/GATE_A_AUDIT.md).
- **8-Layer Zero-Solder PCB (`hardware/kicad/`):** Locked **`35.10 × 44.80 × 1.00 mm`** 8-layer **`JLC08101H-3313`** `ENIG-RoHS` + `$0` Epoxy POFV + `±10%` controlled impedance PCB with dual monolithic GND planes (`In1.Cu` & `In6.Cu`, `0.00 mm` non-GND), **`0` ERC errors**, **`0` DRC violations**, **`0` unconnected items**, **`81` SMT feeders (`23` Basic + `58` Extended) / `234` placements (`177` Top + `57` Bottom) / `1,155` joints / `0` consignment parts**.
- **Concept A Enclosure (`hardware/enclosure/`):** Parametric `build123d` B-Rep CAD (`37.60 × 47.30 × 14.20 mm` core, dry indoor-pocketable scope with `0` waterproofing consumables), **`0 / 1,318` B-Rep collisions** (`0.000 mm³` overlap including `J8` 90° SIM door sweep), **`10 / 10` watertight STLs**, and `5/5` Gate B automated checks passing (`firmware/tests/test_enclosure_gate_b.py`).
- **Firmware (`firmware/`):** Non-forking [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (`1ed2f5a`, ESP-IDF `v6.0.3`) integration with ASan/UBSan host tests, spec-sync checks (`firmware/tests/test_board_spec_sync.py`), and GitHub Actions CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)).

---

## Concept A (`Bronto Pebble`) Enclosure & Assembly Renders

| Studio 6-View Closed Enclosure (`37.60 × 47.30 × 14.20 mm` Core) | Exploded Assembly & All 11 Internal Harnesses |
|---|---|
| ![Concept A Studio 6-View Closed](hardware/enclosure/renders/01_studio_6view_closed.png) | ![Concept A Exploded Assembly & Harnesses](hardware/enclosure/renders/02_exploded_assembly_and_harnesses.png) |

| Exact B-Rep 2D Cross-Sections & DFM Clearances | Bambu Lab X1C + 4-Slot AMS Print Plate (`.3mf`, All Parts `Z = 0.00 mm`) |
|---|---|
| ![Concept A 2D Cross-Sections & DFM](hardware/enclosure/renders/03_cross_sections_and_dfm_2d.png) | ![Bambu X1C 4-Slot AMS Plate Preview](hardware/enclosure/renders/04_bambu_x1c_ams_plate_preview.png) |

### 1:1 Printable Dummy PCB & Concept A Dry-Fit Verification

![Charm Rev A 1:1 Dummy PCB and Bambu X1C Dry-Fit Plate](hardware/enclosure/renders/05_dummy_pcb_and_dryfit_plate.png)

---

## 8-Layer PCB (`JLC08101H-3313`) & Stack Renders

| 8-Layer PCB 3D Top (`F.Cu <= 0.90 mm`) | 8-Layer PCB 3D Bottom (`B.Cu <= 2.40 mm`, Zero-Solder `M1`, `J_BT1`, `J_NFC1/2`) |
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
- **Bambu Lab X1C + 4-Slot AMS Slicer Plate:** [`charm_bronto_pebble_x1c_ams.3mf`](hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) (`0.12 mm` Arachne, neat ASA `0%` CF/GF, `10/10` parts flush at `Z = 0.00 mm`, all AMS swaps complete in Layers 1–4).
- **STEP, GLB & Verification Manifest:** [`charm_bronto_pebble_assembly.step`](hardware/enclosure/cad/charm_bronto_pebble_assembly.step) · [`charm_bronto_pebble_dfm.step`](hardware/enclosure/cad/charm_bronto_pebble_dfm.step) · [`charm_bronto_pebble_assembly.glb`](hardware/enclosure/cad/charm_bronto_pebble_assembly.glb) · [`assembly_manifest.json`](hardware/enclosure/cad/assembly_manifest.json).
- **Enclosure Docs & Parametric Scripts:** [`ASSEMBLY.md`](hardware/enclosure/ASSEMBLY.md) · [`BOM-enclosure.md`](hardware/enclosure/BOM-enclosure.md) · [`BOM-enclosure.csv`](hardware/enclosure/BOM-enclosure.csv) · [`build_bronto_pebble.py`](hardware/enclosure/scripts/build_bronto_pebble.py) · [`export_3mf.py`](hardware/enclosure/scripts/export_3mf.py) · [`render_enclosure_views.py`](hardware/enclosure/scripts/render_enclosure_views.py).
- **All 10 Watertight STLs (`0` open edges, [`hardware/enclosure/cad/stl/`](hardware/enclosure/cad/stl/)):**
  - Slot 1 — Terracotta (`#DE7036`): [`01_front_shell_terracotta.stl`](hardware/enclosure/cad/stl/01_front_shell_terracotta.stl) · [`02_rear_shell_terracotta.stl`](hardware/enclosure/cad/stl/02_rear_shell_terracotta.stl) · [`08_btn_sw2_snap_terracotta.stl`](hardware/enclosure/cad/stl/08_btn_sw2_snap_terracotta.stl) · [`09_btn_sw4_pwr_terracotta.stl`](hardware/enclosure/cad/stl/09_btn_sw4_pwr_terracotta.stl)
  - Slot 2 — Apricot Cream (`#F5CBA0`): [`03_rear_belly_inlay_cream.stl`](hardware/enclosure/cad/stl/03_rear_belly_inlay_cream.stl) · [`05_cam_trim_ring_cream.stl`](hardware/enclosure/cad/stl/05_cam_trim_ring_cream.stl) · [`07_btn_sw1_talk_cream.stl`](hardware/enclosure/cad/stl/07_btn_sw1_talk_cream.stl)
  - Slot 3 — Burnt Sienna (`#A6481D`): [`04_rear_dorsal_spots_sienna.stl`](hardware/enclosure/cad/stl/04_rear_dorsal_spots_sienna.stl) · [`10_slider_sw3_privacy_sienna.stl`](hardware/enclosure/cad/stl/10_slider_sw3_privacy_sienna.stl)
  - Slot 4 — Matte Black (`#1E1E22`): [`06_cam_inner_baffle_black.stl`](hardware/enclosure/cad/stl/06_cam_inner_baffle_black.stl)

### 1:1 Printable Dummy PCB & Dry-Fit Pack (`hardware/enclosure/exports/`)
- **Bambu Lab X1C `.3mf` Projects (All Meshes Watertight & Flush at `Z = 0.000 mm`):**
  - **Standalone Dummy PCB Plate:** [`charm_rev_a_dummy_pcb_x1c.3mf`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_x1c.3mf) — `0.12 mm` Arachne, single-spool PLA/PETG/ASA, includes full 2-sided populated Dummy PCB + support-free `B.Cu`-up dry-fit PCB + `1.00 mm` bare shim.
  - **Combined Concept A + Dummy PCB Dry-Fit Plate (4-Slot AMS):** [`charm_rev_a_dryfit_x1c_ams.3mf`](hardware/enclosure/exports/charm_rev_a_dryfit_x1c_ams.3mf) — all `10` Concept A shell parts + all `3` Dummy PCB gauges (`13` watertight meshes) on one `256 × 256 mm` X1C bed.
- **Individual Watertight STLs & Verification Manifest (`0` B-Rep Collisions vs. `14` Shell Solids & `15` Off-Board Modules):**
  - [`charm_rev_a_dummy_pcb.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb.stl) — full 2-sided 1:1 Dummy PCB (`35.10 × 44.80 × 1.00 mm` substrate + `45` component/connector envelopes derived directly from `charm.kicad_pcb` & `charm_rev_a.step`; recessed `SPK1` pad seats and open `MK1` acoustic port so real off-board parts drop straight in).
  - [`charm_rev_a_dummy_pcb_bcu_flat.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_bcu_flat.stl) — 100% support-free flat-`F.Cu` rear-cavity / USB-C / switch / battery / pogo dry-fit PCB.
  - [`charm_rev_a_dummy_pcb_bare_shim.stl`](hardware/enclosure/exports/charm_rev_a_dummy_pcb_bare_shim.stl) — 100% support-free `1.00 mm` outline, `CAM1` cutout, `J1` notch, and NPTH hole gauge.
  - [`charm_rev_a_dummy_pcb.step`](hardware/enclosure/exports/charm_rev_a_dummy_pcb.step) · [`dummy_pcb_manifest.json`](hardware/enclosure/exports/dummy_pcb_manifest.json) · [`build_dummy_pcb.py`](hardware/enclosure/scripts/build_dummy_pcb.py) · [`render_dummy_pcb_views.py`](hardware/enclosure/scripts/render_dummy_pcb_views.py).

### 8-Layer PCB Fabrication & Electrical Review Pack (`hardware/kicad/fab/` & `docs/review/`)
- **Human-Reviewable Schematic & 8-Layer PCB Plots ([`docs/review/README.md`](docs/review/README.md)):** [`charm_rev_a_schematic.pdf`](docs/review/charm_rev_a_schematic.pdf) (all `7` sheets) · [`charm_rev_a_pcb_8layer_plots.pdf`](docs/review/charm_rev_a_pcb_8layer_plots.pdf) (`F.Cu`, `In1`–`In6.Cu`, `B.Cu`, `F`/`B.Silkscreen`) · [`charm_rev_a_assembly_top.pdf`](docs/review/charm_rev_a_assembly_top.pdf) · [`charm_rev_a_assembly_bottom.pdf`](docs/review/charm_rev_a_assembly_bottom.pdf) · `10` high-DPI PNGs in [`docs/review/layers/`](docs/review/layers/) · [`export_review_pack.py`](hardware/kicad/scripts/export_review_pack.py).
- **Gerbers & Drill Files (8L `JLC08101H-3313`, `1.00 mm`, ENIG, `$0` Epoxy POFV, `±10%` Impedance):** [`charm_rev_a_gerbers.zip`](hardware/kicad/fab/charm_rev_a_gerbers.zip) + raw files in [`hardware/kicad/fab/gerbers/`](hardware/kicad/fab/gerbers/) (`20` Gerber/drill/job files).
- **JLCPCB Turnkey PCBA Files:** [`charm_jlcpcb_bom.csv`](hardware/kicad/fab/charm_jlcpcb_bom.csv) (`81` feeders, `0` consignment) · [`charm_jlcpcb_cpl.csv`](hardware/kicad/fab/charm_jlcpcb_cpl.csv) (`234` placements — verify Pin-1 rotations in JLCPCB 2D/3D preview per [`docs/GATE_A_AUDIT.md`](docs/GATE_A_AUDIT.md) `F-03`) · [`charm_rev_a_dnp_assembly.csv`](hardware/kicad/fab/charm_rev_a_dnp_assembly.csv).
- **3D PCB STEP & Verification Reports:** [`charm_rev_a.step`](hardware/kicad/fab/charm_rev_a.step) · [`erc_report.json`](hardware/kicad/fab/erc_report.json) (`0` errors / `0` warnings) · [`drc_report.json`](hardware/kicad/fab/drc_report.json) (`0` violations).
- **KiCad 10 Sources:** [`charm.kicad_pro`](hardware/kicad/charm.kicad_pro) · [`charm.kicad_sch`](hardware/kicad/charm.kicad_sch) (+ 6 hierarchical sheets in [`sheets/`](hardware/kicad/sheets/)) · [`charm.kicad_pcb`](hardware/kicad/charm.kicad_pcb) · [`libs/`](hardware/kicad/libs/).

---

## BOM, Shopping List & Budget Rollup (`1`-Build Bring-Up vs. `Q5` Batch)

Full vendor carts, 39 live-verified URLs, and step-by-step JLCPCB checkout settings: [**`docs/SHOPPING_LIST.md`**](docs/SHOPPING_LIST.md) · Full itemized BOM: [**`docs/BOM.md`**](docs/BOM.md) · Historical quote matrix: [**`docs/quotes-v6.md`**](docs/quotes-v6.md) ([`hardware/quotes-v6.csv`](hardware/quotes-v6.csv)).

| Order / Cart | Vendor | Pricing Basis (`Dec 15, 2026`) | `1`-Build Bring-Up *(MOQ 5 PCBs)* | `Q5` Complete (`5` Builds) |
|---|---|---|---:|---:|
| **Order 1A — JLCPCB 8L PCB + SMT PCBA** *(w/ `70×70` rails)* | JLCPCB (China) | Live bare PCB **`$157.43`** + live Q1 SMT parts **`$90.83/bd`** + published PCBA schedule | `$802.27` *(est. turnkey Q5)* | **`$802.27`** (`$160.45/bd`) |
| **Order 1B — `3` Loose LCSC Zero-Solder Modules** (`SPK1`, `L_NFC1`, `B2`) | LCSC (China) | Live LCSC retail (`3/3` in stock) | `$18.37` *(5× sets w/ spares; `$3.67` for 1×)* | **`$18.37`** (`$3.67/bd`) |
| **Order 2 — `BT1` Battery** (`TY552325` `290 mAh` w/ `JST-SH`, `ASR00007`) | TinyCircuits (US) | Live store (`331` in stock) | `$5.95` | **`$29.75`** (`$5.95/bd`) |
| **Order 3 — Display, Camera & Bucket 5 Mech Kit** (`DISP1`, `CAM1`, `HW-01..09`, SIM) | Amazon US (FBA) | Live store (all in stock) | `$133.40` *(`$124.01` core)* | **`$333.32`** *(`$323.93` core)* |
| **All-In Electronics + Mechanical Hardware** *(excl. shipping & 3DP spools)* | `3` Core Carts | Live + JLCPCB schedule est. | **`$959.99`** *(incl. 4 spare PCBAs)* | **`$1,183.71` (`$236.74/unit`)** |
| **Optional Order 4 — Home 3DP 4-Slot Neat ASA** (or JLC3DP MJF PA12) | West3D / Polymaker US | Free US shipping (`4/4` in stock) | `+$87.36` (West3D) / `+$105.96` (Polymaker) | `+$87.36` / `+$105.96` |

---

## Size & Capability vs. Apple Watch & Google Pixel Watch

Official smartwatch specs from [Apple Watch Compare](https://www.apple.com/watch/compare/), [Apple Watch Series 10/11](https://support.apple.com/en-us/121202), [Apple Watch Ultra](https://support.apple.com/en-us/111832), [Apple Watch SE](https://www.apple.com/apple-watch-se/specs/), and [Google Pixel Watch Specs](https://store.google.com/product/pixel_watch_4_specs?hl=en-US).

| Device | Case Dimensions (`H × W × D`) | Footprint (`XY` Box / Circle) | Bounding Volume | Display | Battery | Cellular / GNSS / Camera |
|---|---|---|---|---|---|---|
| **Charm Rev A (`Bronto Pebble`)** | **`47.30 × 37.60 × 14.20 mm` core** *(`50.50 × 41.20 × 14.20 mm` w/ lugs)* | `1,778.5 mm²` core rect | `~25.3 cm³` core | `1.78"` `368 × 448` (`~977 mm²`) QSPI AMOLED | `290 mAh` (`TY552325`, JST-SH) | **Standalone** 4G LTE Cat-1 bis (`4FF` Nano-SIM) + GPS/BDS/GLONASS + Wi-Fi/BLE + **`5 MP` Flush Camera** |
| **Apple Watch Small (`42 mm` S10/S11)** *(SE 3 `40 mm`)* | `42.0 × 36.0 × 9.7 mm` *(SE: `40 × 34 × 10.7`)* | `1,512 mm²` rect | `~14.7 cm³` | `374 × 446` (`970 mm²`) LTPO3 OLED | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Large (`46 mm` S10/S11)** *(SE 3 `44 mm`)* | `46.0 × 39.0 × 9.7 mm` *(SE: `44 × 38 × 10.7`)* | `1,794 mm²` rect | `~17.4 cm³` | `416 × 496` (`1,196 mm²`) LTPO3 OLED | `18–24 h` rated | Phone-paired (iOS); optional LTE + GPS; **no camera** |
| **Apple Watch Ultra (`49 mm` Ultra 2/3/4)** | `49.0 × 44.0 × 12.0 mm` | `2,156 mm²` rect | `~25.9 cm³` | `410 × 502` / `422 × 514` OLED | `36–50 h` rated | Phone-paired (iOS); LTE + dual-freq GPS; **no camera** |
| **Pixel Watch Small (`41 mm` PW4/PW5)** | `Ø 41.0 × 12.3 mm` round | `1,320 mm²` circle | `~16.2 cm³` | `320 ppi` Actua 360 LTPO AMOLED | `325–332 mAh` | Phone-paired (Android); optional LTE + GPS; **no camera** |
| **Pixel Watch Large (`45 mm` PW4/PW5)** | `Ø 45.0 × 12.3 mm` round | `1,590 mm²` circle | `~19.6 cm³` | `320 ppi` Actua 360 LTPO AMOLED | `455–465 mAh` | Phone-paired (Android); optional LTE + GPS; **no camera** |

**Key takeaway:** Charm Rev A's `47.30 × 37.60 × 14.20 mm` core has a **`-17.5%` smaller XY footprint and smaller bounding volume (`25.3 cm³` vs. `25.9 cm³`)** than an Apple Watch Ultra while matching the `44 mm` SE's `368 × 448` AMOLED and adding a flush `5 MP` camera, `32 GB` eMMC, hinged `4FF` Nano-SIM, and standalone `ESP32-S3` + Cat-1 bis LTE + GNSS compute in a zero-solder 3D-printed shell.

---

## Hardware Architecture (`W1-ZS-290` 8-Layer Zero-Solder)

- **3-Tier Stacked Mechanicals (`37.60 × 47.30 × 14.20 mm` core):** `2.52 mm` Tier-1 display (`DO0180FMST08`) + `0.15 mm` `HW-03` `F-05` spacer | `35.10 × 44.80 × 1.00 mm` 8-layer `JLC08101H-3313` PCB (`F.Cu <= 0.90 mm`, `B.Cu <= 2.40 mm`, `9.0 × 9.0 mm` `CAM1` through-cutout, `J1` USB-C bottom-right notch) | `5.50 mm` Tier-3 `TY552325` battery bay (`HW-04` Kapton + `HW-08` stretch-release tab) + `0.27 mm` `L_NFC1` on inner rear ceiling (`1.15 mm` solid neat ASA rear wall).
- **Zero-Solder Interconnects (`0` User Solder Joints):** SMT `M1` linear/coin ERM (`KOTL Z3OC1T8219731`, `C2894731`) on east `B.Cu` bay; `BT1` factory `JST-SH 1.0 mm` plugs into `J_BT1` (`HCTL HC-1.0-2PLT`, `C2845370`); `L_NFC1` (`Molex 1462360111`, `C17350773`) blind-mates `J_NFC1/J_NFC2` pogos (`YTC1P-6030-01`, `C5221285`, `2.50 mm` pitch, `8.18 mm` gap / `0.82 mm` stroke); `SPK1` (`HDK-150808ZA-8P`, `C52164134`) seats on `B.Cu` spring pads; `B2` (`BW4GFNX39-15B1`, `C496569`) snaps onto `J3` U.FL (`58.2 mm` routed coax, `R_min = 5.04 mm`).
- **Compute & Storage:** `ESP32-S3FN8` (`C2913196`, `8 MB` internal flash) + `APS6404L-3SQR-ZR` (`C3040877`, `8 MB` Quad PSRAM on `GPIO26..32`, freeing `38/38` `3.3 V` GPIOs) + Samsung `KLMBG2JETD-B041` (`C2803245`, `32 GB` eMMC 5.1 at `/sdcard` over `1-bit` SDMMC) + dual `PCA9535AHF,128` expanders (`U15 @ 0x20`, `U26 @ 0x21`) + `TCA9548ARGER` I2C mux (`U25 @ 0x70`).
- **Display & Touch:** Harvested Waveshare `DO0180FMST08` `1.78"` `368 × 448` QSPI AMOLED + `2.5D` cover glass + integrated `FT3168` (`0x38`) / `CST820` (`0x15`) touch on `CHIN-BAN GY071S034` 34-pin `0.40 mm` B2B (`C49451423`, `IM0` strapped `LOW` for QSPI, `TP_VDD` wired to `+3V3_DISP`), power-gated via `U24` `TPS22916BYFPR`.
- **Camera (`CAM1`):** Flush `5 MP` `OV5640-FF` (`8.5 × 8.5 × 5.10 mm` inside `9.0 × 9.0 mm` PCB cutout) driven directly over 8-bit `LCD_CAM` DVP (`J6` bottom-contact `FPC-05F-24PH15`, `C2856821`, `k -> 25-k` remap) with sequenced `U21` (`3.0 V` `RT9013-30GB`, `C130823` + `FB1` LC-filtered `AVDD`) + `U27` (`1.5 V` `RT9013-15GB`, `C22435115`).
- **Cellular (`S2`), Standalone GNSS (`G1`) & Wi-Fi/BLE:** Quectel `EG800Q-NA` Cat-1 bis (`C20068931`, `10/5 Mbps`, `J8` `XUNPU SMN-305-ARP7` Nano-SIM `C720512` w/ active-LOW `AT+QSIMDET=1,0` + `ESDALC6V1W5` `C703691`, `SN74AVC4T774RSVR` + `TXU0102DCUR` translators) + `AT6558R-5N32` multi-constellation GNSS (`C500608`, `Y2` `1T026000VX` `C47018482` `26 MHz` TCXO, `F1` `TA0757A` SAW, `U30` `MAX2659ELT+T` LNA, `VDD_BK=+3V3` hot-start) sharing `J3` `U.FL` (`B2` wideband LTE+GNSS FPC) via cold-switched `U31` `Infineon BGS12P2L6E6327` RF SPDT (`>= 40 dB` isolation, `L5` `27 nH` ESD shunt) + Johanson `2450AT42A100E` `2.4 GHz` ceramic antenna (`ANT2`).
- **Audio, Sensors, Power & Unlock:** `ICS-43434` I2S mic (`F.Cu` top port at `12.62, 3.30`, `C57` bypass `1.95 mm` away, `U32` `TXU0102DCUR` clock isolation) + `MAX98357A` amp + `HDK-150808ZA-8P` speaker; `BMI270` IMU; `ST25DV04KC` NFC tag + `L_NFC1` flex coil; `DRV2605L` + SMT `M1` ERM; `BQ24074` (`228 mA` `~0.79C`, `456 mA` `I_LIM`, `R7` NTC + `TP_NTC1`) + `MAX17048G` + dual `TPS63020` + `TPS22965` (`MODEM_VBAT` w/ `5 × 100 µF 10 V T520` polymer `CBULK1..5`); `SW1–4` (`TALK`, `SNAP`, `POWER`, `SP3T` `K3-1311S-F1` `LOCK / LIVE / MIC-OFF` cutting mic power via `Q1` in hardware) + `BLE + BMI270 + 3×3` swipe unlock.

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

- [`docs/SHOPPING_LIST.md`](docs/SHOPPING_LIST.md) — final live-verified US Shopping List v3 (3 core carts + optional ASA/JLC3DP) & JLCPCB checkout guide.
- [`docs/BOM.md`](docs/BOM.md) — complete browsable electronics (`85` LCSC SKUs + `4` off-board) & Bucket 5 mechanical BOM.
- [`docs/GATE_A_AUDIT.md`](docs/GATE_A_AUDIT.md) — exhaustive Gate A pin/pad/edge/net, primary datasheet, and live 8L JLCPCB/LCSC audit + `3e5bef3` resolution receipts.
- [`docs/review/`](docs/review/README.md) — human-reviewable 7-sheet Schematic PDF, 10-page 8-layer PCB vector PDF, Top/Bottom Assembly/Fab PDFs, and `10` high-DPI per-layer PNGs.
- [`docs/board-spec.md`](docs/board-spec.md) & [`docs/board-spec-v6-square.md`](docs/board-spec-v6-square.md) — locked Rev A (`W1-ZS-290`) mechanical, electrical, pinout, and 8L PCB specification.
- [`docs/firmware-architecture.md`](docs/firmware-architecture.md) & [`docs/firmware-v6-delta.md`](docs/firmware-v6-delta.md) — non-forking `muse-gadget-sdk` integration, `board_charm_v6.h` pin contract, `partitions_charm.csv`, radio/GNSS arbitration, and `3×3` pattern + privacy lock.
- [`docs/quotes-v6.md`](docs/quotes-v6.md) & [`hardware/quotes-v6.csv`](hardware/quotes-v6.csv) — live JLCPCB + US bench module quotes (`Q5`–`Q50`) and historical architecture comparisons.
- [`docs/design-notes.md`](docs/design-notes.md) — architectural decision log (`v1` → `Rev A`).
- [`hardware/bom.csv`](hardware/bom.csv) & [`hardware/bom-v6-square.csv`](hardware/bom-v6-square.csv) — canonical Rev A electronics BOM synced 1:1 with KiCad and `test_board_spec_sync.py`.
- [`hardware/enclosure/`](hardware/enclosure/) — Concept A (`Bronto Pebble`) `build123d` CAD sources, Bambu X1C `.3mf`, `10` watertight STLs, STEP/GLB exports, `4` studio/DFM renders, [`ASSEMBLY.md`](hardware/enclosure/ASSEMBLY.md), and [`BOM-enclosure.md`](hardware/enclosure/BOM-enclosure.md).
- [`hardware/kicad/`](hardware/kicad/) — parametric KiCad 10 schematics, 8-layer PCB, custom libraries, [`fab/`](hardware/kicad/fab/) outputs (Gerbers, BOM, CPL, STEP, DRC/ERC JSON), and [`renders/`](hardware/kicad/renders/) PNGs.
- [`firmware/`](firmware/) — ESP-IDF `v6.0.3` components, `muse-gadget-sdk` submodule, and `tests/` suite.


