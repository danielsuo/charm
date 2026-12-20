# Charm Rev A.1 (Wave 3) — Enclosure Bill of Materials (`BOM-enclosure.md`)

- **Contract:** `charm-rev-a1-wave0-lock/v5` (`37.60 × 55.00 × 15.80 mm` core Bronto Pebble, `46.15 × 63.70 × 15.80 mm` incl. 4× `M1.6` heat-set bosses & west lanyard loop; **zero NFC**; dry indoor desktop/pocket shell, no IP54/55 seals).
- **Verified PCB Source:** `hardware/kicad/charm.kicad_pcb` + populated 245-solid `hardware/kicad/fab/charm-rev-a1.step` (`35.10 × 52.50 × 1.00 mm` 8L `JLC08101H-3313` ENIG+POFV, `R = 1.00 mm` corners, `rev-a1-wave2` @ `40c03435`).
- **Machine-Readable Companion:** [`BOM-enclosure.csv`](BOM-enclosure.csv) · [`cad/assembly_manifest.json`](cad/assembly_manifest.json).

## 1. Printed Enclosure Parts (`ENC-01..ENC-10`, 10 Watertight 2-Manifold STLs = `8.66 g` Neat ASA)

All structural and cosmetic parts are RF-transparent neat ASA (`0%` carbon fiber / `0%` metallic pigment, `ε_r ≈ 2.8`, `tan δ ≈ 0.008`, `ρ = 1.07 g/cm³`, HDT `~98 °C`) for Bambu Lab X1C + 4-slot AMS face-down printing, and meet all SLA/MJF DFM gates (`≥ 1.15 mm` side walls, `1.20 mm` rear wall, `≥ 0.80 mm` local pockets, `1.025 mm` boss annular walls) for JLCPCB 9000R / Imagine Black / Somos Ledo 6060 SLA resin and MJF PA12.

| ID | STL File | AMS Slot & Color | Qty | Volume (`mm³`) | Mass (`g`) | Unit Cost (`N=1` / `N=10` / `N=100` MJF) | Key DFM Role |
|---|---|---|---|---:|---:|---:|---|
| `ENC-01` | `01_front_shell_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `2,317.45` | `2.48` | `$0.15` / `$0.15` / `$1.95` | Front `2.5D` AMOLED bezel (`J4` @ `18.80, 13.67`), 7 PCB datum shelves (`Z = 3.95`), 4× `Ø4.40` shear dowels, 4× `M1.6` insert bosses, `MK1` `Ø1.0` L-duct |
| `ENC-02` | `02_rear_shell_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `5,617.44` | `6.01` | `$0.36` / `$0.36` / `$3.45` | Rear shell (`Z = 3.95..15.80`, `INNER_Z = 14.60`, `0` NFC), `40.10 mm` straight west `B2` pocket, `M1` `Ø8.30` cradle @ `(32.275, 23.50)`, `BT1` ribbed bay, `15×Ø1.20` `SPK1` grille (`21.6%` OAR), `J1` USB-C + `12.8×7.4` overmold relief, west lanyard lug |
| `ENC-03` | `03_rear_belly_inlay_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `30.92` | `0.03` | `$0.01` / `$0.01` / `$0.15` | `0.25 mm` flush face-down bronto belly inlay (`0.95 mm` solid ASA behind; disjoint from `B2` lip) |
| `ENC-04` | `04_rear_dorsal_spots_sienna.stl` | Slot 3 — Burnt Sienna `#A6481D` | 1 (5 spots) | `12.41` | `0.01` | `$0.01` / `$0.01` / `$0.15` | `5× 0.25 mm` flush face-down dorsal spots (`0.95 mm` solid ASA behind) |
| `ENC-05` | `05_cam_trim_ring_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `21.99` | `0.02` | `$0.01` / `$0.01` / `$0.18` | Flush rear `CAM1` trim ring @ `(6.55, 6.55)`; seats `HW-03` `Ø8.0×1.0` quartz disc |
| `ENC-06` | `06_cam_inner_baffle_black.stl` | Slot 4 — Obsidian Black `#18181C` | 1 | `57.37` | `0.06` | `$0.01` / `$0.01` / `$0.15` | Internal matte-black optical baffle (`Ø7.20` bore, `Z = 11.90..14.35`) |
| `ENC-07` | `07_btn_sw1_talk_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `12.81` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW1` Talk button (`Y = 9.50`, `0.80 mm` flange, `0.15 mm` slot clearance) |
| `ENC-08` | `08_btn_sw2_snap_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `11.47` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW2` Snap button (`Y = 15.60`, `0.80 mm` flange, `0.15 mm` slot clearance) |
| `ENC-09` | `09_btn_sw4_pwr_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `11.47` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW4` Power button (`Y = 21.70`, `0.80 mm` flange, `0.15 mm` slot clearance) |
| `ENC-10` | `10_slider_sw3_privacy_sienna.stl` | Slot 3 — Burnt Sienna `#A6481D` | 1 | `16.63` | `0.02` | `$0.01` / `$0.01` / `$0.12` | Captive `SW3` 3-pos Privacy slider (`Y = 30.85`, `±1.50 mm` stroke, `0.75/1.25 mm` fork on `X = [35.05, 36.55]`) |
| **Subtotal** | **10 STLs (`cad/stl/*.stl`)** | **4 AMS Slots (Neat ASA)** | **10** | **`8,109.96`** | **`8.66 g`** | **`$0.59` / `$0.59` / `$6.51`** | *JLCPCB 9000R + Imagine Black SLA set: ~$3.20 @ N=1, ~$2.40 @ N=10* |

## 2. Mechanical Fasteners, Optics, Adhesives & Acoustic Hardware (`HW-01..HW-08`)

| ID | Part | Spec | Vendor / SKU | Qty | Mass (`g`) | Unit Cost (`N=1` / `N=10` / `N=100`) |
|---|---|---|---|---:|---:|---:|
| `HW-01` | `M1.6 × 6.0 mm` Pan-Head Torx T5 Screw | 18-8/304 SS ISO 14583 (`Ø3.0` head, `2.40 mm = 1.50D` brass engagement) | McMaster-Carr `92095A102` / Accu `SFE-M1.6-6-A2` | 4 | `0.36` | `$0.48` / `$0.28` / `$0.16` |
| `HW-02` | `M1.6 × 2.5 × OD2.5 mm` Brass Heat-Set Insert | C36000 knurled brass (`1.025 mm` annular boss wall, `1.15 mm` blind floor) | CNC Kitchen `M1.6×2.5` / McMaster-Carr `94459A110` | 4 | `0.28` | `$0.60` / `$0.40` / `$0.24` |
| `HW-03` | `CAM1` Rear Lens Window (`Ø8.0 × 1.0 mm`) | AR-coated fused quartz / borosilicate disc (`Ø7.00 mm` clear aperture) | Amazon `B0HCLZ74CK` / Edmund Optics | 1 | `0.11` | `$0.85` / `$0.60` / `$0.35` |
| `HW-04` | `BT1` Rear-Lid Bonding Tape (3M 9473PC VHB) | `0.25 mm` 3M 9473PC VHB (`22.0 × 33.0 mm`, UL94 V-0; bonds `BT1` to `INNER_Z = 14.60`) | DigiKey `3M9473PC` / McMaster `76665A86` | 1 | `0.18` | `$0.30` / `$0.18` / `$0.09` |
| `HW-05` | `U3` Shield Dielectric & Swell Guard Pad | `0.50 mm` Rogers Poron `4701-30-20019` + 1-mil Kapton face (`15.4 × 17.2 mm`) | DigiKey / Rogers Poron `4701-30` | 1 | `0.08` | `$0.25` / `$0.14` / `$0.07` |
| `HW-06` | `MK1` + `SPK1` Poron Acoustic Foam Pads | `0.50 mm` Poron `MK1` ring (`Ø3.0/Ø1.1`) + `0.40 mm` `SPK1` backing pad (`14.2 × 7.2 mm`) | Amazon `B0BRC2CX72` (Poron 4701-30) | 1 | `0.07` | `$0.22` / `$0.12` / `$0.06` |
| `HW-07` | `DISP1` Bezel PSA + `J4` & `CAM1` Pads | 3M 467MP `0.05 mm` bezel frame + `0.30 mm` `J4` B2B Poron + `3.50 mm` `CAM1` front cushion | Amazon `B007Y7CU6E` + Poron 4701-30 | 1 | `0.19` | `$0.40` / `$0.24` / `$0.11` |
| `HW-08` | Braided Wrist / Bag Charm Cord *(optional)* | `Ø1.8 mm` braided nylon cord + clasp (`Ø2.40 mm` west lanyard loop @ `-1.60, 33.50`) | Amazon `B0GXWN8C3M` / `B0CMLSM2Q5` | 1 | `2.20` | `$0.75` / `$0.45` / `$0.25` |
| **HW Subtotal** | **Hardware excl. / incl. lanyard** | **0 NFC hardware, 0 IP54/55 O-rings, 0 blanket DISP1 spacer** | **All US stock** | **13 / 14** | **`1.27 g` / `3.47 g`** | **`$3.10` (`$3.85`) / `$1.96` (`$2.41`) / `$1.08` (`$1.33`)** |

## 3. Complete Rev A.1 Unit Enclosure Roll-Up & Total Device Mass Budget

- **Total Enclosure Cost (excl. optional `HW-08` lanyard):** **`$3.69`** (`N=1` in-house X1C ASA) · **`$6.30`** (`N=1` JLCPCB SLA) · **`$2.55`** (`N=10` X1C ASA) · **`$7.59`** (`N=100` commercial MJF PA12).
- **Total Assembled Device Mass (excl. optional `2.20 g` lanyard):** **`32.8 g`** (`8.66 g` printed ASA + `1.27 g` `HW-01..HW-07` + `8.8 g` `BT1` `DTP502535`/`PRT-13851` `400 mAh` + `5.8 g` `DISP1` `DO0180FMST08` + `6.2 g` populated 8L Wave 2 PCBA + `0.7 g` `SPK1` + `0.6 g` `M1` `LD0832AA-0099F` + `0.5 g` `CAM1` `OV5640-FF` + `0.3 g` `B2` `BW4GFNX39-15B1` + `RT1`/leads) — comfortably lightweight for wrist/bag-charm carry.

## 4. 4-Slot AMS RF-Safe Neat-ASA Filament Palette

| Slot | Color | Hex | Primary In-Stock SKU | Alternate In-Stock SKU | Print Settings |
|---:|---|---|---|---|---|
| 1 | Terracotta Orange | `#DE7036` | Polymaker PolyLite ASA Orange (`PM70838`) | West3D Ambrosia ASA Terracotta (`AMB1498`) | `260 °C` nozzle, `100 °C` bed, `50 °C` chamber, `0%` aux fan, `99.5%` XY shrink |
| 2 | Apricot Cream | `#F5CBA0` | West3D Ambrosia ASA Peach-Cream (`AMB3767SKI`) | Polymaker PolyLite ASA Natural (`PF01006`) | Same (`first_layer_filament_sequence = 2,1,3,4` light-before-dark) |
| 3 | Burnt Sienna | `#A6481D` | Bambu Lab ASA Red (`45102`) | Flashforge Burnt Titanium ASA | Same |
| 4 | Obsidian Black | `#18181C` | Bambu Lab ASA Black (`45101`) | Polymaker PolyLite ASA Black (`PF01001`) | Internal `ENC-06` `CAM1` optical baffle only (`0` black near `ANT2`/`B2`) |
