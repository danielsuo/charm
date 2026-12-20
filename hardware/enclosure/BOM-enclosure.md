# Charm Rev A.1 (Wave 3) — Enclosure Bill of Materials (`BOM-enclosure.md`)

- **Contract:** `charm-rev-a1-wave0-lock/v5` (`37.60 × 55.00 × 15.80 mm` core Bronto Pebble, `47.05 × 65.50 × 15.80 mm` incl. 4× `M1.6` heat-set bosses & SW lanyard lug; **zero NFC**; dry indoor desktop/pocket shell, no IP54/55 seals).
- **Verified PCB Source:** `hardware/kicad/charm.kicad_pcb` + populated 245-solid `hardware/kicad/fab/charm-rev-a1.step` (`35.10 × 52.50 × 1.00 mm` 8L `JLC08101H-3313` ENIG+POFV, `R = 1.00 mm` corners, `rev-a1-wave2` @ `40c03435`).
- **Machine-Readable Companion:** [`BOM-enclosure.csv`](BOM-enclosure.csv) · [`cad/assembly_manifest.json`](cad/assembly_manifest.json).

## 1. Printed Enclosure Parts (`ENC-01..ENC-10`, 10 Watertight 2-Manifold STLs = `9.23 g` Neat ASA)

All structural and cosmetic parts are RF-transparent neat ASA (`0%` carbon fiber / `0%` metallic pigment, `ε_r ≈ 2.8`, `tan δ ≈ 0.008`, `ρ = 1.07 g/cm³`, HDT `~98 °C`) for Bambu Lab X1C + 4-slot AMS face-down printing (build-plate-only snug supports under elevated exterior lugs; `0` internal cavity supports), and meet every SLA/MJF DFM gate (`1.15 mm` side & 45° corner walls [`0.823 mm` local PCB-Z corner relief], `1.20 mm` rear wall, `≥ 0.80 mm` across all local shelves/pockets/flanges/dowel sockets/L-duct floor, `1.005 mm` brass-insert boss walls, `1.55 mm` counterbore walls) for JLCPCB 9000R / Imagine Black / Somos Ledo 6060 SLA resin and MJF PA12.

| ID | STL File | AMS Slot & Color | Qty | Volume (`mm³`) | Mass (`g`) | Unit Cost (`N=1` / `N=10` / `N=100` MJF) | Key DFM Role |
|---|---|---|---|---:|---:|---:|---|
| `ENC-01` | `01_front_shell_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `2,392.52` | `2.54` | `$0.15` / `$0.15` / `$1.95` | Front `2.5D` AMOLED bezel (`-Z` `DISP1` seat `Z = 0..1.55`, `J4` @ `18.80, 13.67`), 7 bare-`F.Cu` datum shelves (`Z = 3.95`, `≥ 0.30 mm` pad clearance), 4× `Ø4.36` shear-dowel / `M1.6` insert bosses (`Z = 1.30..5.15`, `1.005 mm` wall, `1.15 mm` blind floor) |
| `ENC-02` | `02_rear_shell_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `6,085.27` | `6.51` | `$0.39` / `$0.39` / `$3.45` | Rear shell (`Z = 3.95..15.80`, `INNER_Z = 14.60`, `0` NFC), integral `CAM1` turret (`8.70²` cradle + `Ø8.70` baffle socket + `0.88 mm` `-Z` quartz shelf), support-free `MK1` `Ø1.0` `B.Cu` L-duct (`Z = 6.70`, `0.80 mm` floor), `40.10 mm` straight west `B2` pocket, `M1` `Ø8.30` cradle @ `(32.275, 23.50)`, `BT1` C-frame cradle, `15×Ø1.20` `SPK1` grille (`21.6%` OAR), `J1` USB-C (`Z = 4.93`) + `12.8×7.4` overmold relief, `0.87 mm` 360° dowel sockets, SW `Ø2.20` lanyard lug @ `(-1.60, 45.00)` |
| `ENC-03` | `03_rear_belly_inlay_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `30.92` | `0.03` | `$0.01` / `$0.01` / `$0.15` | `0.25 mm` flush face-down bronto belly inlay (`Z = 15.55..15.80`, `0.95 mm` solid ASA behind; `+0.70 mm` disjoint from `B2` lip) |
| `ENC-04` | `04_rear_dorsal_spots_sienna.stl` | Slot 3 — Burnt Sienna `#A6481D` | 1 (5 spots) | `12.41` | `0.01` | `$0.01` / `$0.01` / `$0.15` | `5× 0.25 mm` flush face-down dorsal spots (`Z = 15.55..15.80`, `0.95 mm` solid ASA behind) |
| `ENC-05` | `05_cam_trim_ring_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `18.66` | `0.02` | `$0.01` / `$0.01` / `$0.18` | Flush rear `CAM1` outer surround @ `(6.55, 6.55)` (`ID 8.24 / OD 9.88 × 0.80 mm`, `0.82 mm` radial wall, `Z = 15.00..15.80`, `1.10 mm` solid backing); allows unobstructed `+Z` top-in `HW-03` install on both co-printed X1C & SLA |
| `ENC-06` | `06_cam_inner_baffle_black.stl` | Slot 4 — Obsidian Black `#18181C` | 1 | `42.67` | `0.05` | `$0.01` / `$0.01` / `$0.15` | Internal matte-black optical baffle (`ID 6.80 / OD 8.50 × 2.09 mm`, `0.85 mm` wall, `Z = 11.75..13.84`), concentrically retained in `ENC-02` `Ø8.70` turret socket |
| `ENC-07` | `07_btn_sw1_talk_cream.stl` | Slot 2 — Apricot Cream `#F5CBA0` | 1 | `12.62` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW1` Talk button (`Y = 9.50`, `0.84 mm` flange above PCB, `0.59 mm` net `-X` stem stroke vs `0.32 mm` `EVQP7C01P` WC) |
| `ENC-08` | `08_btn_sw2_snap_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `11.82` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW2` Snap button (`Y = 15.60`, `0.84 mm` flange above PCB, `0.59 mm` net `-X` stem stroke vs `0.32 mm` WC) |
| `ENC-09` | `09_btn_sw4_pwr_terracotta.stl` | Slot 1 — Terracotta `#DE7036` | 1 | `11.02` | `0.01` | `$0.01` / `$0.01` / `$0.12` | Captive `SW4` Power button (`Y = 21.70`, `0.84 mm` flange above PCB, `0.59 mm` net `-X` stem stroke vs `0.32 mm` WC) |
| `ENC-10` | `10_slider_sw3_privacy_sienna.stl` | Slot 3 — Burnt Sienna `#A6481D` | 1 | `37.73` | `0.04` | `$0.01` / `$0.01` / `$0.12` | Captive full-shutter `SW3` 3-pos Privacy slider (`Y = 30.85`, `0.96 × 10.30 × 3.20 mm` keeper, `≥ 0.83 mm` walls, `100%` slot closure across `±1.50`/`±1.70 mm`, `0.79/1.29 mm` engagement on `X = [35.05, 36.55]`) |
| **Subtotal** | **10 STLs (`cad/stl/*.stl`)** | **4 AMS Slots (Neat ASA)** | **10** | **`8,718.65`** | **`9.23 g`** | **`$0.62` / `$0.62` / `$6.51`** | *JLCPCB 9000R + Imagine Black SLA set: ~$3.20 @ N=1, ~$2.40 @ N=10* |

## 2. Mechanical Fasteners, Optics, Adhesives & Acoustic Hardware (`HW-01..HW-08`)

| ID | Part | Spec | Vendor / SKU | Qty | Mass (`g`) | Unit Cost (`N=1` / `N=10` / `N=100`) |
|---|---|---|---|---:|---:|---:|
| `HW-01` | `M1.6 × 6.0 mm` Pan-Head Torx T5 Screw | 18-8/304 SS ISO 14583 (`Ø3.0` head, shank `Z = 2.75..8.75`, `2.40 mm = 1.50D` engagement; `S1(6.80,-2.05) S2(17.50,57.05) S3(19.60,-2.05) S4(39.65,41.20)`) | McMaster-Carr `92095A102` / Accu `SFE-M1.6-6-A2` | 4 | `0.36` | `$0.48` / `$0.28` / `$0.16` |
| `HW-02` | `M1.6 × 2.5 × OD2.5 mm` Brass Heat-Set Insert | C36000 knurled brass staked in `ENC-01` `Ø4.36` bosses (`Z = 2.65..5.15`, `1.005 mm` wall, `1.15 mm` blind floor `Z = 1.30..2.45`) | CNC Kitchen `M1.6×2.5` / McMaster-Carr `94459A110` | 4 | `0.28` | `$0.60` / `$0.40` / `$0.24` |
| `HW-03` | `CAM1` Rear Lens Window (`Ø8.0 × 1.0 mm`) | AR-coated fused quartz disc; top-in `+Z` install (`Z = 14.80..15.80`) onto `ENC-02` `0.88 mm` `-Z` shelf (`Z = 13.90..14.78`, `Ø7.00` clear bore) | Amazon `B0HCLZ74CK` / Edmund Optics | 1 | `0.11` | `$0.85` / `$0.60` / `$0.35` |
| `HW-04` | `U3` Shield Dielectric & `BT1` Front Barrier | `0.35 mm` Rogers Poron `4701-30` + 1-mil Kapton sheet w/ double-sided acrylic PSA (`25.2 × 36.6 mm`, `Z = 7.41..7.74`, UL94 V-0; seats `BT1` at `Z = 7.75..12.95/13.05`, `13.58` @ `+10%` EOL) | DigiKey / Rogers Poron `4701-30` + 3M Kapton | 1 | `0.18` | `$0.30` / `$0.18` / `$0.09` |
| `HW-05` | `BT1` Rear-Lid Swell Pad + West Cushion Strip | `0.30 mm` Poron `4701-30` rear-lid pad (`20.5 × 33.5 mm`, `Z = 14.28..14.58` on `INNER_Z = 14.60`) + `0.25 mm` west strip (`33.5 × 5.6 mm`, `X = 1.18..1.42`) | DigiKey / Rogers Poron `4701-30` | 1 | `0.08` | `$0.25` / `$0.14` / `$0.07` |
| `HW-06` | `MK1` `B.Cu` Coupler Ring + `SPK1` Gasket | `0.40 mm` Poron `MK1` `B.Cu` ring (`Ø2.70/Ø1.16`, `Z = 5.00..5.38`, south flat `Y = 3.50`) + `0.50 mm` `SPK1` open-window gasket (`14.6 × 7.6 mm`, `12.2 × 5.6` cutout, `Z = 7.66..8.15`) | Amazon `B0BRC2CX72` (Poron 4701-30) | 1 | `0.07` | `$0.22` / `$0.12` / `$0.06` |
| `HW-07` | `DISP1` Bezel PSA + `J4` & `CAM1` Cushions | 3M 467MP `0.05 mm` bezel (`Z = 1.50..1.55`) & `HW-03` PSA + `0.33 mm` `J4` Poron (`9.0 × 3.7`, `Z = 2.675..3.00`) + `6.35 mm` (`1/4"`) Poron `4701-30-15250` extra-soft `CAM1` back-preload pad (`7.7 × 7.7`, compressed to `5.92 mm` at `Z = 2.74..8.66` thru `9×9` PCB cutout) | Amazon `B007Y7CU6E` + Poron `4701-30-15250` | 1 | `0.22` | `$0.40` / `$0.24` / `$0.11` |
| `HW-08` | Braided Wrist / Bag Charm Cord *(optional)* | `Ø1.8 mm` braided nylon cord + clasp (`Ø2.20 mm` SW lanyard lug @ `(-1.60, 45.00)`, `Z = 4.40..11.40`, `≥ 1.50 mm` wall) | Amazon `B0GXWN8C3M` / `B0CMLSM2Q5` | 1 | `2.20` | `$0.75` / `$0.45` / `$0.25` |
| **HW Subtotal** | **Hardware excl. / incl. lanyard** | **0 NFC hardware, 0 IP54/55 O-rings, 0 blanket DISP1 spacer** | **All US stock** | **13 / 14** | **`1.30 g` / `3.50 g`** | **`$3.10` (`$3.85`) / `$1.96` (`$2.41`) / `$1.08` (`$1.33`)** |

## 3. Complete Rev A.1 Unit Enclosure Roll-Up & Total Device Mass Budget

- **Total Enclosure Cost (excl. optional `HW-08` lanyard):** **`$3.72`** (`N=1` in-house X1C ASA; **`$4.47`** incl. `HW-08`) · **`$6.30`** (`N=1` JLCPCB SLA) · **`$2.58`** (`N=10` X1C ASA) · **`$7.59`** (`N=100` commercial MJF PA12).
- **Total Assembled Device Mass (excl. optional `2.20 g` lanyard):** **`33.5 g`** (`9.23 g` printed ASA + `1.30 g` `HW-01..HW-07` + `8.8 g` `BT1` `DTP502535`/`PRT-13851` `400 mAh` + `5.8 g` `DISP1` `DO0180FMST08` + `6.2 g` populated 8L Wave 2 PCBA + `0.7 g` `SPK1` + `0.6 g` `M1` `LD0832AA-0099F` + `0.5 g` `CAM1` `OV5640-FF` + `0.3 g` `B2` `BW4GFNX39-15B1` + `RT1`/leads) — comfortably lightweight for wrist/bag-charm carry.

## 4. 4-Slot AMS RF-Safe Neat-ASA Filament Palette

| Slot | Color | Hex | Primary In-Stock SKU | Alternate In-Stock SKU | Print Settings |
|---:|---|---|---|---|---|
| 1 | Terracotta Orange | `#DE7036` | Polymaker PolyLite ASA Orange (`PM70838`) | West3D Ambrosia ASA Terracotta (`AMB1498`) | `260 °C` nozzle, `100 °C` bed, `50 °C` chamber, `0%` aux fan, `99.5%` XY shrink |
| 2 | Apricot Cream | `#F5CBA0` | West3D Ambrosia ASA Peach-Cream (`AMB3767SKI`) | Polymaker PolyLite ASA Natural (`PF01006`) | Same (`first_layer_filament_sequence = 2,1,3,4` light-before-dark) |
| 3 | Burnt Sienna | `#A6481D` | Bambu Lab ASA Red (`45102`) | Flashforge Burnt Titanium ASA | Same |
| 4 | Obsidian Black | `#18181C` | Bambu Lab ASA Black (`45101`) | Polymaker PolyLite ASA Black (`PF01001`) | Internal `ENC-06` `CAM1` optical baffle only (`0` black near `ANT2`/`B2`) |
