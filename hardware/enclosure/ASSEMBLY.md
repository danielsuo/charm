# Charm Rev A — Concept A (`Bronto Pebble`) Mechanical Assembly, DFM & Printing SOP

- **Target PCB:** Gate-A-GREEN `3e5bef3dd4c3659680793743b24144c301748ff5` — 8-Layer `JLC08101H-3313` (`1.00 mm` FR-4, `35.10 × 44.80 mm`, `W1-ZS-290` Zero-Solder)
- **Outer Envelope:** `37.60 × 47.30 × 14.20 mm` core (`41.20 × 50.50 × 14.20 mm` with crest & tail lanyard/screw lugs)
- **Environmental Scope:** Dry / indoor-pocketable consumer gadget (**NO IP54/55** gaskets, O-rings, ePTFE membranes, RTV, or USB-C plugs per `post-091515`).
- **CAD & Verification Proof:** **`0 / 1,318`** OpenCASCADE B-Rep solid interferences (`0.000000 mm³` overlap across shell-vs-internals, shell-vs-shell, harness-vs-all, and true `0° → 90°` swept quarter-cylinder `J8` Nano-SIM arc), **`10 / 10`** watertight STLs (`0` open edges), all 10 `.3mf` meshes verified flush at `Z = 0.00 ± 0.001 mm` on the PEI build plate, and all 5 flex/wire/coax bend radii verified above IPC-2223 / manufacturer minimums.

---

## 1. Z-Axis Stackup & Wall Thickness Verification (8L `1.00 mm` PCB + True `5.50 mm` `TY552325`)

Why **`14.20 mm`** outer Z?
Modeling **`TinyCircuits TY552325`** at its **full `5.50 mm` spec height** (plus `0.07 mm` 1-mil `3M 5413` Kapton + `0.15 mm` modeled `HW-08` stretch-release pull-tab + `0.27 mm` `L_NFC1` FPC) requires an internal cavity ceiling of **`INNER_Z = 13.05 mm`**. Adding **`1.15 mm`** solid neat ASA rear wall (`0.90 mm` solid remaining behind the `0.25 mm` flush color inlays) yields **`OUTER_Z = 14.20 mm`** (under the `14.50 mm` ergonomic ceiling) with **`0.000 mm³` collision** and exact **`J_NFC1/J_NFC2`** pogo compression:

| Layer / Component | Z Range (mm) | Thickness / Height (mm) | Mechanical / DFM Margin |
| :--- | :---: | :---: | :--- |
| `DISP1` `1.78"` 2.5D Cover Glass (`DO0180FMST08`, `33.6×41.2 mm`) | `0.00 .. 1.50` | `1.50` | Flush in `ENC-01` front bezel (`3M 467MP` perimeter PSA) |
| `DISP1` AMOLED + CTP Shield | `1.50 .. 2.52` | `1.02` | `0.01 mm` clearance to `F-05` spacer |
| **`HW-03` Gate A `F-05` Poron/Kapton Spacer** | `2.53 .. 2.68` | `0.15` | Cutouts for `J4` (`0.80 mm`) and `CAM1`; `0.02–0.12 mm` cushion over `0.90 mm` `F.Cu` ICs |
| `F.Cu` Tall ICs (`U29`, `U5`, `U23`, `U32`) / `J4` B2B | `2.70 .. 3.60` / `2.80 .. 3.60` | `0.90` / `0.80` | Zero contact with `DISP1` rear shield |
| **8-Layer `JLC08101H-3313` PCB (`charm_rev_a.step`)** | `3.60 .. 4.60` | `1.00` | Seated on `ENC-02` perimeter shelf + `ENC-01` snap bezel |
| `B.Cu` `U3` (`EG800Q-NA` LTE Modem) Shield | `4.60 .. 7.00` | `2.40` | Central thermal/mechanical datum |
| `HW-04` 1-mil `3M 5413` Kapton Dielectric Sheet | `7.01 .. 7.08` | `0.07` | Full electrical isolation over `U3` (`EG800Q-NA`) shield |
| **`HW-08` `3M 300LSE` Stretch-Release Pull-Tab** | `7.09 .. 7.24` | `0.15` | Explicitly modeled under `BT1` for tool-free rework |
| **`BT1` TinyCircuits `290 mAh` LiPo (`TY552325`)** | `7.25 .. 12.75` | **`5.50` (full spec)** | Clears `M1` East Bay (`X=26.8..31.4`), `B2` West Wall (`X=0.92..5.32`), and `L_NFC1` (`Z=12.78`) |
| **`L_NFC1` Molex `1462360111` NFC FPC (Inner Rear Lid)** | `12.78 .. 13.05` | `0.27` | Pre-bonded to `ENC-02` inner rear ceiling (`Z=13.05`), `+0.03 mm` clear of `BT1` |
| **`J_NFC1 / J_NFC2` Pogo Pins (`C5221285`, `2.50 mm` pitch)** | `4.60 .. 12.78` | **`8.18` compressed** | **`0.82 mm` stroke** (`9.00 mm` free -> `8.18 mm` mated; inside `6.00..9.00 mm` valid window!) |
| **`ENC-02` Rear Shell Solid Wall** | `13.05 .. 14.20` | **`1.15` solid** | **`0.90 mm` solid neat ASA** remaining behind `0.25 mm` flush belly & 5 dorsal spot inlays (`Z=13.95..14.20`) |

---

## 2. Harness, Ribbon, Coax, Fastener & RF Clearance Verification (11 Harnesses + 4× M1.4)

| Harness / Interface | Spec Minimum | Modeled 3D B-Rep Value | Routing & Clearance Summary |
| :--- | :---: | :---: | :--- |
| `DISP1` 34P FPC -> `J4` (`F.Cu 14.90, 19.80`) | $R_{\min} \ge 0.50\text{ mm}$ | **$45.23\text{ mm}$** | Gentle S-curve inside `Z=2.53..2.81`; framed by `F-05` Poron spacer |
| `CAM1` `OV5640-FF` 24P FPC -> `J6` (`B.Cu 4.15, 19.95`) | $R_{\min} \ge 0.50\text{ mm}$ | **$0.57\text{ mm}$** | Exits `CAM1` south (`Z=6.84..6.99`) cleanly into `J6` ZIF; zero pinch under `BT1` |
| `BT1` `TY552325` JST-SH Red / Black (`Ø0.76 mm`) -> `J_BT1` (`B.Cu 17.45, 43.47 rot=180`) | $R_{\min} \ge 2.28\text{ mm}$ ($3\times\text{OD}$) | **$2.40\text{ mm}$ / $2.64\text{ mm}$** | Exits `BT1` south-center (`Y=37.05`), arcs gently into north-facing `J_BT1` (`C2845370`) |
| **`B2` `BW4GFNX39-15B1` `RG1.13` Coax (`Ø1.13 mm`) -> `J3` (`B.Cu 30.00, 9.12`)** | $R_{\min} \ge 5.00\text{ mm}$ | **$5.27\text{ mm}$** (`58.1 mm` len) | Exits `B2` SW feed (`2.10, 41.20`), runs south channel (`Y=38.15`), climbs wide-open East Bay (`X=32.2, Z=10.55` above `M1` & west of radial ears `X>=33.65`), enters `J3` U.FL **strictly south of `ANT2` (`Y >= 8.73` vs `ANT2 Y <= 6.40`)** |
| `J_NFC1/J_NFC2` (`16.20/18.70, 39.88`) -> `L_NFC1` | `6.00..9.00 mm` gap, `2.50 mm` pitch | **`8.18 mm` gap (`0.82 mm` stroke), `2.50 mm` pitch** | Self-aligns on clamshell closure; zero soldering |
| **`J8` Nano-SIM True `0° → 90°` Swept Arc** (`XUNPU SMN-305-ARP7` `C720512`, south hinge `Y=45.35`, `R=13.80 mm`) | Full quarter-cylinder sweep clear of `ESD_SIM1` (`5.20, 30.00`) & neighbors | **`0.000 mm³` swept collision** | Checked across all 10 neighboring `B.Cu` parts (`ESD_SIM1`, `J6`, `C_BULK1/2`, `U3`, `L1`, `J_BT1`, `J_NFC1/2`, `M1`) |
| **`HW-01A` Axial Fasteners (`2× M1.4 × 6.0 mm`)** | `>= 1.80 mm` engagement, `0` breakthrough | **Exact `6.00 mm` shank, `2.20 mm` engagement** | Crest `(6.80,-0.55)` seat `Z=8.20` + Tail `(-0.35,40.30)` seat `Z=8.40` |
| **`HW-01B` Radial East Locks (`2× M1.4 × 3.0 mm`)** | `>= 1.80 mm` engagement, `0` coax breach, 45° printable ear | **Exact `3.00 mm` shank, `2.55 mm` engagement** | `Y=12.68/38.20, Z=10.55`, `0.20 mm` blind bottom wall, `0.80 mm` clear of `RG1.13` coax |
| `ANT2` 2.4 GHz Chip Antenna Keepout (`X=28.35..36.35, Y=1.25..6.40`) | `0` metal, `0` copper, `0` CF | **PASS (0 metal / 0 CF)** | Neat ASA (`ε_r ~ 3.0`); nearest `M1.4` screw is `>12 mm` away |
| `B2` LTE+GNSS West Wall (`X=0.00..0.90, Y=11.30..45.10`) | `>= 0.90 mm` neat polymer | **`0.90 mm` neat ASA** | Entire `B2` radiator stays inside deep rear cup (`Z >= 3.70 > SPLIT_Z 3.60`), zero seam split across radiator |
| `MK1` Acoustic Port (`12.62, 3.30` -> port `12.62, 2.59`) | Open north port aligned to `(12.62, 3.30)` | **PASS (`Ø1.20 mm` open)** | Directly aligned with Gate A `F-06` `MK1` coord; clears `C57` (`14.40, 2.50`) |

---

## 3. Bambu Lab X1C + 4-Slot AMS Slicing Recipe (`cad/charm_bronto_pebble_x1c_ams.3mf`)

Load `hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf` directly into Bambu Studio (`0.4 mm` hardened steel nozzle, Textured or Smooth High-Temp PEI plate):
1. **Chamber & Bed Soak (Critical for Neat ASA):** Preheat bed to **`100 °C`** for `15–20 min` with doors closed until chamber reaches **`~48–52 °C`**. Disable Auxiliary Part Cooling Fan (`0%`) during printing.
2. **Slicer Settings (Pre-Encoded in `.3mf`):**
   - Layer height: **`0.12 mm`** Fine (`0.20 mm` first layer)
   - Wall generator: **`Arachne`** (`3` wall loops, `5` top/bottom shells, `15%` Gyroid infill)
   - Dimensional compensation: **Filament shrinkage `99.5%`** (`+0.5%` XY scale for neat ASA), Elephant-foot compensation `0.12 mm`, XY hole compensation `+0.05 mm`
   - Multi-color face-down efficiency: `ENC-02` + `ENC-03` + `ENC-04` (`5` flush spots) + `ENC-05` are grouped **face-down flush at `Z = 0.00 mm`**, and `ENC-07..10` buttons/slider are rotated `-90°` around Y so their wide captive flange prints **flat on `Z = 0.00 mm`**. **100% of AMS color swaps complete in Layers 1–4** (`~10` swaps total -> `< 6 g` flush waste!).
   - First-layer filament order: **Light-before-dark (`Slot 2 Cream -> Slot 1 Terracotta -> Slot 3 Sienna -> Slot 4 Black`)**; flush-into-infill **`OFF`**; dark-to-light flush **`>= 600 mm³`**.
3. **Cooldown & Safety:** Keep chamber doors closed until bed cools below **`45 °C`** (prevents `0.15 mm` snap-lip warping). Run X1C activated carbon filter + room exhaust for ASA styrene VOCs.

---

## 4. Step-by-Step Zero-Solder Hand Assembly (12 Steps, `~8 min`)

1. **Prep Rear Shell (`ENC-02`):** Inspect all 4 co-printed rear colors (`ENC-02/03/04/05`, including all 5 flush dorsal spots). Press-fit matte-black `ENC-06` camera baffle into `ENC-05`, drop `HW-02` (`Ø7.96 × 1.00 mm` quartz disc) into the outer stepped rebate (`Z=13.20..14.20`), and adhere `L_NFC1` (`Molex 1462360111`) flat against the inner rear ceiling (`Z = 13.05 mm`) aligned to its registration ribs (`Y = 14.20..41.50`).
2. **Bond `B2` Antenna:** Peel 3M backing on `BW4GFNX39-15B1` (`B2`) and press smoothly onto the west inner wall of `ENC-02` (`Y = 11.30..45.10, Z = 3.70..13.03`) with the `RG1.13` coax exit at the lower-west corner (`Y = 41.20`).
3. **Load Captive Controls (`ENC-07..10`):** Drop `ENC-07` (Cream `SW1` Talk), `ENC-08` (`SW2` Snap), `ENC-09` (`SW4` Power), and `ENC-10` (Sienna `SW3` Privacy slider for `K3-1311S-F1`) from the inside into the East-wall slots of `ENC-02`. Confirm free `0.15 mm` sliding fit.
4. **Insert Nano-SIM (If Provisioning Now):** Flip `J8` hinged Nano-SIM lid (`0° → 90°` open — full quarter-cylinder arc verified clear of `ESD_SIM1` at `(5.20, 30.00)`), seat Nano-SIM, and latch `J8` closed.
5. **Attach `CAM1` (`OV5640-FF`) to PCB:** Seat `CAM1` 24P FPC into `J6` ZIF (`B.Cu 4.15, 19.95`) and lock the actuator bar. Stick `HW-05` (`4.88 mm` Poron block) onto the front of `CAM1` (`Z = 2.75..7.63`).
6. **Attach `DISP1` (`DO0180FMST08`, `1.78"`) to Front Bezel (`ENC-01`) & PCB:** Apply `HW-07` (`3M 467MP` perimeter PSA) to `ENC-01` front recess and press `DISP1` 2.5D cover glass (`33.6×41.2 mm`) flush. Apply **`HW-03` (`0.15 mm` Gate A `F-05` Poron/Kapton spacer)** to the back of `DISP1` shield (`Z = 2.53..2.68`), aligned around the `J4` cutout. Mate `DISP1` 34P FPC into `J4` (`F.Cu 14.90, 19.80`).
7. **Prep `SPK1` & `BT1` Isolation:** Seat `SPK1` (`C52164134`) onto its `B.Cu` spring pads (`19.30, 7.55`) with `HW-06` (`0.45 mm` Poron pad) on its back. Stick `HW-04` (`0.07 mm` 1-mil `3M 5413` Kapton sheet) over the `U3` (`EG800Q-NA`) modem shield (`Z = 7.00`).
8. **Route `B2` Coax & Mate `J3`:** Route the `58.1 mm` `RG1.13` coax along the south channel (`Y = 38.15`, north of `J_NFC1/2`), up the East Bay (`X = 32.2`, above `M1` & west of radial ears), and snap the IPEX plug squarely onto `J3` (`B.Cu 30.00, 9.12`). Verify `R >= 5.27 mm` smooth curves and zero intrusion into `ANT2` (`Y <= 6.40`).
9. **Mount & Plug `BT1` (`TY552325` `290 mAh`, `5.50 mm`):** Apply `HW-08` (`0.15 mm`) stretch-release pull-tab onto `HW-04` Kapton, seat `BT1` flat (`X = 3.50..26.50, Y = 12.05..37.05, Z = 7.25..12.75`), and plug the 2-pin `JST-SH` plug straight into north-facing `J_BT1` (`C2845370`, `17.45, 43.47 rot=180`).
10. **Seat PCB + Front Sub-Assembly into `ENC-02`:** Lower the `ENC-01 + DISP1 + PCB` sub-assembly straight along `-Z` into `ENC-02`, guiding `J1` USB-C into its south bezel opening (`X = 29.50`), `CAM1` barrel into `ENC-06` baffle, and `SW3` (`K3-1311S-F1`) post into `ENC-10` privacy slider.
11. **Snap Closure & Pogo Preload:** Press perimeter evenly until all **4 perimeter snap hooks** click seated (`0.15 mm` slip lip). `J_NFC1/J_NFC2` pogos automatically compress `0.82 mm` (`9.00 -> 8.18 mm`) onto `L_NFC1` pads.
12. **Fasten `2× M1.4 × 6.0 mm` Axial (`HW-01A`) + `2× M1.4 × 3.0 mm` Radial (`HW-01B`) Screws:** Drive `2× HW-01A` into the crest & tail axial counterbores (`2.20 mm` engagement) and `2× HW-01B` into the east radial side-lock counterbores (`2.55 mm` engagement, blind bottom wall — **never swap `6.0 mm` screws into the radial side-locks!**) to **`0.06–0.08 N·m`** finger-snug. Verify tactile click on `SW1/SW2/SW4`, smooth throw on `SW3`, clean USB-C cable insertion (`J1`), and clear `CAM1` / `MK1` / `SPK1` openings.

### Service / SIM-Swap Rework (`< 2 min`, Zero Solder)
Remove `2× HW-01A` (`6.0 mm`) + `2× HW-01B` (`3.0 mm`) screws -> gently pry snap-lip at the south USB-C seam with a plastic spudger -> unplug `J_BT1` -> lift `BT1` (or pull `HW-08` tab) -> flip `J8` Nano-SIM door open `0° → 90°` -> swap SIM -> reclose!
