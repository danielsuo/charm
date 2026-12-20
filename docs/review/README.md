# Charm Rev A.1 — Human-Reviewable Electrical Pack

Generated directly from canonical KiCad 10 sources ([`hardware/kicad/charm.kicad_sch`](../../hardware/kicad/charm.kicad_sch) & [`hardware/kicad/charm.kicad_pcb`](../../hardware/kicad/charm.kicad_pcb)) via [`hardware/kicad/scripts/export_review_pack.py`](../../hardware/kicad/scripts/export_review_pack.py).

- **Board Outline & Stackup:** `35.10 × 52.50 × 1.00 mm` (`R = 1.00 mm` corners) 8-layer **`JLC08101H-3313`**, `ENIG-RoHS` (`2U"`), `$0` Epoxy POFV (IPC-4761 Type VII), `±10%` controlled impedance (`w_RF = 0.150 mm` `50 Ω` CPWG, `w = 0.100 / s = 0.150 mm` `90 Ω` In2.Cu USB diff), `0` ERC errors / `0` warnings ([`erc_report.json`](../../hardware/kicad/fab/erc_report.json)), `0` DRC violations / `0` unconnected ([`drc_report.json`](../../hardware/kicad/fab/drc_report.json)), `0` NFC parts.
- **Key Mechanical Features:** `9.00 × 9.00 mm` `CAM1` through-cutout `(2.05..11.05, 2.05..11.05)`, `J1` mid-mount USB-C notch `(24.87..34.13, 47.55..53.75)`, `MK1` `Ø0.80 mm` acoustic port `(12.62, 2.59)`, `SW1/SW2/SW4` `Ø0.70 mm` & `SW3` `Ø0.90 mm` alignment peg NPTHs, and `ANT2` (`W3008`) `2.4 GHz` all-layer keepout `(30.35..34.35, 1.25..5.50)`.

---

## Vector PDF Review Documents (Zoomable, Searchable Text)

| Document | Contents | File |
|---|---|---|
| **7-Sheet Hierarchical Schematic PDF** | Sheet 1 Root Architecture + `power_battery`, `mcu_storage`, `cellular_sim`, `display_audio_haptics`, `vision_sensors`, `gnss` (`0` NFC) | [**`charm_rev_a_schematic.pdf`**](charm_rev_a_schematic.pdf) |
| **8-Layer PCB Vector Plots (10-Page PDF)** | `F.Cu`, `In1.Cu`..`In6.Cu`, `B.Cu`, `F.Silkscreen`, `B.Silkscreen` (each with `Edge.Cuts` + actual drill shapes + title block) | [**`charm_rev_a_pcb_8layer_plots.pdf`**](charm_rev_a_pcb_8layer_plots.pdf) |
| **Top Assembly / Fab Drawing (PDF)** | `F.Fab` + `F.Silkscreen` + `F.Courtyard` + `Edge.Cuts` w/ sketched pads, pin-1 markers, refdes & DNP crossouts (`168` SMT placements) | [**`charm_rev_a_assembly_top.pdf`**](charm_rev_a_assembly_top.pdf) |
| **Bottom Assembly / Fab Drawing (PDF)** | Mirrored forward-reading `B.Fab` + `B.Silkscreen` + `B.Courtyard` + `Edge.Cuts` (`71` SMT placements, `M1` wire pads, 3P `J_BT1`, `SPK1` spring pads, `13` `TP_*` test pads) | [**`charm_rev_a_assembly_bottom.pdf`**](charm_rev_a_assembly_bottom.pdf) |

---

## High-Resolution Per-Layer & Assembly PNGs (Browser-Viewable)

### Assembly & Fab Drawings (`450 DPI`, Forward-Reading RefDes)

| Top Assembly (`F.Fab` + `F.Silkscreen`) | Bottom Assembly (`B.Fab` + `B.Silkscreen`, Mirrored) |
|---|---|
| [![Top Assembly](layers/09_top_assembly_fab.png)](layers/09_top_assembly_fab.png) | [![Bottom Assembly](layers/10_bottom_assembly_fab.png)](layers/10_bottom_assembly_fab.png) |

### Outer Copper Layers (`400 DPI`)

| Layer 1 — `F.Cu` (Top Copper + Silkscreen) | Layer 8 — `B.Cu` (Bottom Copper + Silkscreen, Mirrored) |
|---|---|
| [![F.Cu](layers/01_F_Cu_top_copper_silk.png)](layers/01_F_Cu_top_copper_silk.png) | [![B.Cu](layers/08_B_Cu_bottom_copper_silk.png)](layers/08_B_Cu_bottom_copper_silk.png) |

### Inner Copper Layers (`In1.Cu` – `In6.Cu`, `320–360 DPI`)

| Layer 2 — `In1.Cu` (Pure Monolithic GND) | Layer 3 — `In2.Cu` (PDN + Signal H) | Layer 4 — `In3.Cu` (PDN + Signal V) |
|---|---|---|
| [![In1.Cu](layers/02_In1_Cu_gnd_plane.png)](layers/02_In1_Cu_gnd_plane.png) | [![In2.Cu](layers/03_In2_Cu_pdn_signal_h.png)](layers/03_In2_Cu_pdn_signal_h.png) | [![In3.Cu](layers/04_In3_Cu_pdn_signal_v.png)](layers/04_In3_Cu_pdn_signal_v.png) |

| Layer 5 — `In4.Cu` (Signal & Power) | Layer 6 — `In5.Cu` (Signal & Power, F-01 Keepouts) | Layer 7 — `In6.Cu` (Pure Monolithic GND) |
|---|---|---|
| [![In4.Cu](layers/05_In4_Cu_signal_power.png)](layers/05_In4_Cu_signal_power.png) | [![In5.Cu](layers/06_In5_Cu_signal_power.png)](layers/06_In5_Cu_signal_power.png) | [![In6.Cu](layers/07_In6_Cu_gnd_plane.png)](layers/07_In6_Cu_gnd_plane.png) |

---

## Companion Docs
- [**Gate A Pin/Pad/Net & Live Quote Audit (`docs/GATE_A_AUDIT.md`)**](../GATE_A_AUDIT.md)
- [**Complete Bill of Materials (`docs/BOM.md`)**](../BOM.md) · [**US Shopping List v3 (`docs/SHOPPING_LIST.md`)**](../SHOPPING_LIST.md)
- [**1:1 Printable Dummy PCB & Dry-Fit `.3mf` / STLs (`hardware/enclosure/exports/`)**](../../hardware/enclosure/exports/)
