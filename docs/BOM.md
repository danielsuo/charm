# Charm Rev A — Complete Bill of Materials (`W1-ZS-290` 8-Layer + Concept A `Bronto Pebble`)

Complete, browsable electronics and mechanical BOM for **Charm Rev A** (`JLC08101H-3313` 8-layer `1.00 mm` ENIG+POFV PCB + Concept A `Bronto Pebble` enclosure, **zero hand-soldered user joints**). For consolidated US ordering carts, live prices, and step-by-step JLCPCB checkout parameters, see [**`docs/SHOPPING_LIST.md`**](SHOPPING_LIST.md).

### Canonical Machine-Readable Files
- **Master Electronics BOM (`89` lines / `243` refs):** [`hardware/bom.csv`](../hardware/bom.csv)
- **JLCPCB Turnkey SMT BOM (`81` feeders / `234` placements):** [`hardware/kicad/fab/charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv)
- **JLCPCB Pick-and-Place CPL (`234` placements: `177` Top + `57` Bottom):** [`hardware/kicad/fab/charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv)
- **DNP / Excluded / PCB-Only Reference Table:** [`hardware/kicad/fab/charm_rev_a_dnp_assembly.csv`](../hardware/kicad/fab/charm_rev_a_dnp_assembly.csv)
- **Bucket 5 Enclosure & Mechanical BOM (`20` lines):** [`hardware/enclosure/BOM-enclosure.csv`](../hardware/enclosure/BOM-enclosure.csv) · [`hardware/enclosure/BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md)
- **Turnkey Quote Matrix & Gate A Audit:** [`docs/quotes-v6.md`](quotes-v6.md) · [`docs/GATE_A_AUDIT.md`](GATE_A_AUDIT.md)

---

## BOM Summary & Reconciliation

| Bucket | Line Items | Total Qty / Unit | Sourcing Channel | Notes |
|---|---:|---:|---|---|
| **1. JLCPCB SMT PCBA (`charm_jlcpcb_bom.csv`)** | `81` feeders (`23` Basic + `58` Extended) | `234` placements (`177` Top + `57` Bottom) | **JLCPCB Turnkey (LCSC)** | `0` consignment; `81/81` live in stock (`$90.83/bd` Q1 LCSC sum) |
| **2. Loose LCSC Zero-Solder Modules** | `3` SKUs (`SPK1`, `L_NFC1`, `B2`) | `3` pcs | **LCSC Retail** | Spring-pad / pogo / U.FL snap-in; `3/3` in stock (`$3.67/bd`) |
| **3. DNP RF Tuning Placeholders** | `1` SKU (`C53`, `C54` — `C1552`) | `2` pads (DNP) | **Do Not Populate** | Reserved for post-enclosure LTE VNA tuning (`85/85` total LCSC SKUs in stock) |
| **4. Off-Board Electronics Modules** | `4` items (`DISP1`, `TP1`, `CAM1`, `BT1`) | `3` physical modules (`TP1` integrated in `DISP1`) | **TinyCircuits US + Amazon US** | Zero-solder B2B / ZIF / JST-SH plug-in |
| **5A. 3D-Printed Enclosure Parts (`ENC-01..10`)** | `10` watertight STLs (`14` solids) | `1` print set (`5.71 g` ASA / `5.40 g` PA12) | **Bambu X1C + 4-Slot AMS / JLC3DP** | Neat ASA (`0%` CF/GF) or MJF PA12; [`charm_bronto_pebble_x1c_ams.3mf`](../hardware/enclosure/cad/charm_bronto_pebble_x1c_ams.3mf) |
| **5B. Non-Printed Mechanical Hardware (`HW-01A..09`)** | `10` items (`9` core + `1` opt. lanyard) | `12` pcs/unit | **Amazon US FBA / McMaster-Carr** | Screws, quartz window, Kapton, Poron/EVA foams, 3M 467MP, battery pull-tab (`0` waterproofing consumables) |

> **Stock Watchlist (verified Dec 15, 2026):** `83 / 85` LCSC SKUs have `>= 100` pcs in stock. `U15`/`U26` `PCA9535AHF,128` (`C2669654`, `2/bd`) had `99` in stock (safe through Q49; for Q50+, use drop-in `TCA9535RTWR` [`C129354`](https://www.lcsc.com/product-detail/C129354.html)). Loose `L_NFC1` `Molex 1462360111` (`C17350773`, `1/bd`) had `39` in stock (`+3,260` on LCSC 9–14d backorder).

---

## 1. JLCPCB Turnkey SMT PCBA BOM (`81` Feeders / `234` Placements)

Upload [`hardware/kicad/fab/charm_jlcpcb_bom.csv`](../hardware/kicad/fab/charm_jlcpcb_bom.csv) and [`hardware/kicad/fab/charm_jlcpcb_cpl.csv`](../hardware/kicad/fab/charm_jlcpcb_cpl.csv) directly to JLCPCB Standard Double-Sided PCBA. **Mandatory checkout check (`F-03`):** verify component Pin-1 rotations in JLCPCB's 2D/3D placement preview before payment.

| # | RefDes | Qty | MPN | Package | LCSC | Description |
|---:|---|---:|---|---|---|---|
| 1 | `U1` | 1 | `ESP32-S3FN8` | QFN-56-EP 7.0x7.0x0.85mm | [`C2913196`](https://www.lcsc.com/product-detail/C2913196.html) | Main SoC: ESP32-S3, 8MB internal QSPI flash, 38 native 3.3V GPIOs (Secure Boot v2 + Flash Enc) |
| 2 | `U_PSRAM1` | 1 | `APS6404L-3SQR-ZR` | USON-8L 2.0x3.0x0.55mm | [`C3040877`](https://www.lcsc.com/product-detail/C3040877.html) | 8MB (64 Mbit) 3.3V Quad SPI PSRAM on SPICS1 (GPIO26) + GPIO27-32 |
| 3 | `XTAL_L1` | 1 | `SDCL1005C24NJTDF` | 0402 | [`C74301`](https://www.lcsc.com/product-detail/C74301.html) | 24 nH 0402 harmonic filter inductor on U1 XTAL_P trace |
| 4 | `C39 C40` | 2 | `0402CG1R8C500NT` | 0402 | [`C1553`](https://www.lcsc.com/product-detail/C1553.html) | 1.8 pF 50V C0G 0402 shunt caps for U1 LNA_IN CLC RF match |
| 5 | `L3` | 1 | `SDCL1005C2N4STDF` | 0402 | [`C22727`](https://www.lcsc.com/product-detail/C22727.html) | 2.4 nH 0402 series inductor for U1 LNA_IN CLC RF match |
| 6 | `ANT2` | 1 | `2450AT42A100E` | SMD 5.0x2.0x1.10mm | [`C2917719`](https://www.lcsc.com/product-detail/C2917719.html) | Compact 2.4 GHz Wi-Fi/BLE ceramic chip antenna in Top-Right 8.00x5.15mm keepout |
| 7 | `J1` | 1 | `MC-109-C16-EP16` | SMD mid-mount 16P (3.16mm H) | [`C22374573`](https://www.lcsc.com/product-detail/C22374573.html) | USB-C receptacle, 16-pin, mid-mount (bottom-right stepped PCB notch, charge + USB 2.0) |
| 8 | `ESD_USB1` | 1 | `USBLC6-2SC6` | SOT-23-6L | [`C7519`](https://www.lcsc.com/product-detail/C7519.html) | USB 2.0 D+/D- & VBUS low-capacitance ESD protection array |
| 9 | `ESD_CC1 ESD_CC2 ESD_SIM2 ESD_SW4` | 4 | `PESD5V0S1BL,315` | SOD-882 (DFN1006-2) | [`C84374`](https://www.lcsc.com/product-detail/C84374.html) | USB-C CC1/CC2 low-capacitance bidirectional 5.0V ESD protection diodes |
| 10 | `J4` | 1 | `GY071S034` | SMD 34P 0.4mm B2B (0.80mm mated H) | [`C49451423`](https://www.lcsc.com/product-detail/C49451423.html) | AMOLED + Touch 34-pin 0.40mm pitch B2B socket mating DISP1 AXE534124 plug |
| 11 | `U18 U24 U28` | 3 | `TPS22916BYFPR` | DSBGA-4 0.7x0.7x0.50mm (0.40mm pitch) | [`C2150095`](https://www.lcsc.com/product-detail/C2150095.html) | High-side 3.3V load switches for +3V3_CAM (U18), +3V3_DISP (U24), +3V3_GNSS (U28) |
| 12 | `U3` | 1 | `EG800QNALC-N03-SNNSA` | LGA-109 17.7x15.8x2.40mm | [`C20068931`](https://www.lcsc.com/product-detail/C20068931.html) | LTE Cat-1 bis North America cellular modem (B2/B4/B5/B12/B13/B66, 1.8V I/O) |
| 13 | `U17` | 1 | `SN74AVC4T774RSVR` | UQFN-16 1.8x2.6x0.55mm | [`C779392`](https://www.lcsc.com/product-detail/C779392.html) | 4-bit dual-supply 1.8V <-> 3.3V fixed-direction translator for EG800Q UART1 TX/RX |
| 14 | `U23 U32` | 2 | `TXU0102DCUR` | VSSOP-8 2.3x2.0x0.90mm | [`C5217871`](https://www.lcsc.com/product-detail/C5217871.html) | 2-bit fixed-direction level translator / I_off isolator (U23 modem RI#/STATUS; U32 MK1 BCLK/WS) |
| 15 | `Q3 Q4` | 2 | `2N7002KN` | DFN1006-3L 1.0x0.6x0.50mm | [`C49009905`](https://www.lcsc.com/product-detail/C49009905.html) | Open-drain low-side NFET drivers for EG800Q PWRKEY (Q3) and RESET_N (Q4) |
| 16 | `ESD_SIM1` | 1 | `ESDALC6V1W5` | SOT-353-5 (SC-70-5) | [`C703691`](https://www.lcsc.com/product-detail/C703691.html) | Ultra-low-capacitance (6-10 pF) 5-line USIM ESD protection array for J8 |
| 17 | `J8` | 1 | `SMN-305-ARP7` | SMD 4FF Hinged 13.0x14.1x1.40mm | [`C720512`](https://www.lcsc.com/product-detail/C720512.html) | S2 internal hinged 4FF Nano-SIM socket w/ normally-closed-to-GND card-detect switch |
| 18 | `J3` | 1 | `U.FL-R-SMT-1(10)` | SMD coax 2.6x2.6x1.25mm | [`C88373`](https://www.lcsc.com/product-detail/C88373.html) | U.FL / I-PEX MHF1 RF receptacle for shared B2 wideband LTE+GNSS FPC antenna |
| 19 | `L5` | 1 | `LQG15HS27NJ02D` | 0402 | [`C12669`](https://www.lcsc.com/product-detail/C12669.html) | 27 nH high-Q 0402 RF ESD shunt inductor at J3 U.FL port (LQG15HS27NJ02D) |
| 20 | `U31` | 1 | `BGS12P2L6E6327` | TSLP-6-4 0.70x1.10x0.31mm | [`C3312945`](https://www.lcsc.com/product-detail/C3312945.html) | +38 dBm SPDT RF switch sharing J3/B2 between EG800Q LTE (RF1, CTRL=0) and GNSS (RF2, CTRL=1) |
| 21 | `F1` | 1 | `TA0757A` | SAW-5P 1.4x1.1x0.60mm | [`C498204`](https://www.lcsc.com/product-detail/C498204.html) | 1575.42 MHz GNSS SAW bandpass filter (>40 dB LTE rejection) |
| 22 | `U30` | 1 | `MAX2659ELT+T` | uDFN-6 1.5x1.0x0.55mm | [`C28043`](https://www.lcsc.com/product-detail/C28043.html) | GNSS LNA (20.5 dB gain, 0.8 dB NF, +3V3_GNSS) |
| 23 | `U29` | 1 | `AT6558R-5N32` | QFN-40-EP 5.0x5.0x0.90mm | [`C500608`](https://www.lcsc.com/product-detail/C500608.html) | G1 standalone multi-constellation GNSS SoC (GPS+BDS+GLONASS, UART2 GPIO2/18, 1PPS U15 P1.1) |
| 24 | `Y2` | 1 | `1T026000VX` | SMD2016-4P 2.0x1.6x0.70mm | [`C47018482`](https://www.lcsc.com/product-detail/C47018482.html) | 26.000 MHz +/-0.5 ppm wide-supply (1.8-3.3V +/-5%) clipped-sine TCXO for U29 GNSS |
| 25 | `Y3` | 1 | `Q13FC13500004` | SMD3215-2P 3.2x1.5x0.90mm | [`C32346`](https://www.lcsc.com/product-detail/C32346.html) | 32.768 kHz RTC crystal for U29 AT6558R-5N32 hot-start RTC |
| 26 | `U_EMMC1` | 1 | `KLMBG2JETD-B041` | FBGA-153 11.5x13.0x0.80mm | [`C2803245`](https://www.lcsc.com/product-detail/C2803245.html) | Soldered 32GB eMMC 5.1 flash (3.3V VCC/VCCQ, 1-bit SDMMC on GPIO21/38/39) |
| 27 | `J6` | 1 | `FPC-05F-24PH15` | SMD 24P 0.5mm ZIF (1.50mm H) | [`C2856821`](https://www.lcsc.com/product-detail/C2856821.html) | Rear camera 24-pin 0.50mm bottom-contact ZIF FPC connector for OV5640-FF (CAM1) |
| 28 | `U21` | 1 | `RT9013-30GB(Z00)` | SOT-23-5 (1.15mm H) | [`C130823`](https://www.lcsc.com/product-detail/C130823.html) | Camera 3.0V 500mA LDO (OV5640 DOVDD + FB1/C61 LC-filtered AVDD + U25 Ch1 SCCB PUs) |
| 29 | `U27` | 1 | `RT9013-15GB` | SOT-23-5 (1.15mm H) | [`C22435115`](https://www.lcsc.com/product-detail/C22435115.html) | Camera 1.5V 500mA LDO (OV5640 core DVDD, sequenced from +3V3_CAM after U21 +3V0_CAM) |
| 30 | `U5` | 1 | `BQ24074RGTR` | VQFN-16-EP 3.0x3.0x0.90mm | [`C54313`](https://www.lcsc.com/product-detail/C54313.html) | USB-C LiPo linear charger w/ Dynamic Power-Path Management (228mA ~0.79C charge, 456mA ILIM) |
| 31 | `R7` | 1 | `NCP15XH103F03RC` | 0402 | [`C77131`](https://www.lcsc.com/product-detail/C77131.html) | 10 kOhm +/-1% B=3380K 0402 NTC thermistor on U5 BQ24074 TS pin (board thermal protection) |
| 32 | `U6` | 1 | `MAX17048G+T10` | TDFN-8-EP 2.0x2.0x0.75mm | [`C2682616`](https://www.lcsc.com/product-detail/C2682616.html) | ModelGauge I2C 1S LiPo fuel gauge (I2C0 0x36) |
| 33 | `U7 U8` | 2 | `TPS63020DSJR` | VSON-14-EP 3.0x4.0x1.00mm | [`C15483`](https://www.lcsc.com/product-detail/C15483.html) | 3A buck-boost converters: U7 (+3.28V always-on +3V3) and U8 (+3.83V gated MODEM_3V8_PRE) |
| 34 | `L1 L2` | 2 | `YSMC0320H-1R5MB` | SMD 3.0x3.0x2.00mm | [`C41405950`](https://www.lcsc.com/product-detail/C41405950.html) | 1.5 uH shielded power inductors (6.5A Isat) for U7 and U8 TPS63020 |
| 35 | `U13` | 1 | `TPS22965DSGR` | WSON-8-EP 2.0x2.0x0.75mm | [`C122837`](https://www.lcsc.com/product-detail/C122837.html) | 4A/6A controlled-slew load switch gating MODEM_VBAT from U8 (+3.83V) |
| 36 | `CBULK1 CBULK2 CBULK3 CBULK4 CBULK5` | 5 | `T520B107M010ATE070` | EIA-3528-21 Case-B (2.10mm H) | [`C600583`](https://www.lcsc.com/product-detail/C600583.html) | 100 uF 10V 70 mOhm low-ESR polymer tantalum bulk capacitors on MODEM_VBAT (5x = 500 uF) |
| 37 | `MK1` | 1 | `ICS-43434` | LGA-6 3.50x2.65x0.98mm | [`C5656610`](https://www.lcsc.com/product-detail/C5656610.html) | Bottom-port I2S MEMS microphone (hardware privacy-gated by SW3 + Q1 + U32) |
| 38 | `Q1` | 1 | `AO3401A` | SOT-23 (1.10mm H) | [`C15127`](https://www.lcsc.com/product-detail/C15127.html) | P-channel MOSFET hardware privacy power switch for MK1 (+3V3_AUDIO) driven directly by SW3 Pin 2 |
| 39 | `U9` | 1 | `MAX98357AETE+T` | TQFN-16-EP 3.0x3.0x0.75mm | [`C910544`](https://www.lcsc.com/product-detail/C910544.html) | 3.2W filterless Class-D I2S mono speaker amplifier (SD_MODE# on U15 P1.0, R49 100k PD) |
| 40 | `U15 U26` | 2 | `PCA9535AHF,128` | HWQFN-24-EP 4.0x4.0x0.75mm | [`C2669654`](https://www.lcsc.com/product-detail/C2669654.html) | 16-bit I2C GPIO expanders U15 (0x20) and U26 (0x21), wired-OR INT# -> GPIO11 (RTC wake) |
| 41 | `U25` | 1 | `TCA9548ARGER` | VQFN-24-EP 4.0x4.0x0.80mm | [`C555456`](https://www.lcsc.com/product-detail/C555456.html) | 8-channel I2C switch/mux (I2C0 0x70: Ch0 SD0/SC0=U12 0x5A, Ch1 SD1/SC1=OV5640 0x3C, Ch2 SD2/SC2=FT3168 0x38/CST820 0x15) |
| 42 | `U10` | 1 | `BMI270` | LGA-14 2.5x3.0x0.80mm | [`C2836813`](https://www.lcsc.com/product-detail/C2836813.html) | Ultra-low-power 6-axis IMU (I2C0 0x68, INT1 -> GPIO13 RTC wake + motion-hold unlock) |
| 43 | `U11` | 1 | `ST25DV04KC-JF6L3` | WLCSP-10 1.5x1.6x0.55mm | [`C5267457`](https://www.lcsc.com/product-detail/C5267457.html) | NFC Forum Type 5 dynamic tag IC (I2C0 0x53/0x57, C_TUN=28.5 pF) |
| 44 | `U12` | 1 | `DRV2605LDGST` | VSSOP-10 3.0x3.0x1.10mm | [`C425927`](https://www.lcsc.com/product-detail/C425927.html) | I2C haptic driver for JLCPCB-SMT ERM M1 (0x5A behind U25 Ch0, EN=+3V3) |
| 45 | `SW1 SW2 SW4` | 3 | `EVQP7C01P` | SMD 3.55x3.50x1.35mm side-push | [`C388883`](https://www.lcsc.com/product-detail/C388883.html) | Right-edge side-push tact switches: SW1 TALK (U26 P0.0), SW2 SNAP (U26 P0.1), SW4 POWER (GPIO1) |
| 46 | `SW3` | 1 | `K3-1311S-F1` | SMD 9.7x2.7x1.40mm RA | [`C2911497`](https://www.lcsc.com/product-detail/C2911497.html) | Right-edge 3-position SP3T privacy slide switch (Pin 3=COM=GND; 1=LOCK, 2=LIVE->Q1, 4=MIC-OFF) |
| 47 | `C4 C7 C10 C19 C23 C24 C33 C34 C35 C36 C43 C44 C45 C46 C47 C49 C50 C51 C56 C57 C60 C62 C66 C67 C70 C71 C88 C89 C90 C95 C96` | 31 | `CL05B104KB54PNC` | 0402 | [`C307331`](https://www.lcsc.com/product-detail/C307331.html) | 100nF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 48 | `R8 R9 R14 R15 R16 R40 R41 R42 R49 R50 R51 R52 R64 R69 R70 R71 R72 R73 R74 R75 R76 R78 R79` | 23 | `0402WGF1003TCE` | 0402 | [`C25741`](https://www.lcsc.com/product-detail/C25741.html) | 100k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 49 | `R19 R20 R21 R22 R23 R24 R26 R30 R31 R32 R47 R48 R55 R56 R57 R58 R59 R61 R62 R63 R67 R68 R77` | 23 | `0402WGF1002TCE` | 0402 | [`C25744`](https://www.lcsc.com/product-detail/C25744.html) | 10k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 50 | `C1 C20 C25 C26 C27 C28 C29 C30 C37 C38 C41 C48 C58 C59 C61 C72 C73 C82 C83 C84 C85 C86 C87` | 23 | `CL05A105KA5NQNC` | 0402 | [`C52923`](https://www.lcsc.com/product-detail/C52923.html) | 1uF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 51 | `C5 C6 C12 C13 C18 C21 C22 C32 C55` | 9 | `CL10A106MA8NRNC` | 0603 | [`C96446`](https://www.lcsc.com/product-detail/C96446.html) | 10uF 0603 SMD Capacitor (Samsung Electro-Mechanics) |
| 52 | `R28 R29 R33 R34 R35 R36 R53 R54` | 8 | `0402WGF4701TCE` | 0402 | [`C25900`](https://www.lcsc.com/product-detail/C25900.html) | 4.7k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 53 | `C52 C76 C77 C79 C92 C93` | 6 | `0402CG101J500NT` | 0402 | [`C1546`](https://www.lcsc.com/product-detail/C1546.html) | 100pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 54 | `R44 R45 R46 R65 R66` | 5 | `0402WGF220JTCE` | 0402 | [`C25092`](https://www.lcsc.com/product-detail/C25092.html) | 22R 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 55 | `R10 R12 R37 R38 R39` | 5 | `0402WGF1004TCE` | 0402 | [`C26083`](https://www.lcsc.com/product-detail/C26083.html) | 1.0M 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 56 | `C2 C3 C42 C81` | 4 | `CL10A475KO8NNNC` | 0603 | [`C19666`](https://www.lcsc.com/product-detail/C19666.html) | 4.7uF 0603 SMD Capacitor (Samsung Electro-Mechanics) |
| 57 | `C8 C9 C14 C15` | 4 | `CL21A226MAQNNNE` | 0805 | [`C45783`](https://www.lcsc.com/product-detail/C45783.html) | 22uF 0805 SMD Capacitor (Samsung Electro-Mechanics) |
| 58 | `C17 C94` | 2 | `CL05B103KB5NNNC` | 0402 | [`C15195`](https://www.lcsc.com/product-detail/C15195.html) | 10nF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 59 | `C68 C69` | 2 | `0402CG120J500NT` | 0402 | [`C1547`](https://www.lcsc.com/product-detail/C1547.html) | 12pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 60 | `C74 C75` | 2 | `0402CG220J500NT` | 0402 | [`C1555`](https://www.lcsc.com/product-detail/C1555.html) | 22pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 61 | `R1 R2` | 2 | `0402WGF5101TCE` | 0402 | [`C25905`](https://www.lcsc.com/product-detail/C25905.html) | 5.1k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 62 | `C11 C16` | 2 | `CL05C100JB5NNNC` | 0402 | [`C32949`](https://www.lcsc.com/product-detail/C32949.html) | 10pF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 63 | `C91` | 1 | `0402B102K500NT` | 0402 | [`C1523`](https://www.lcsc.com/product-detail/C1523.html) | 1nF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 64 | `C97` | 1 | `0402CG150J500NT` | 0402 | [`C1548`](https://www.lcsc.com/product-detail/C1548.html) | 15pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 65 | `L4` | 1 | `0402WGF0000TCE` | 0402 | [`C17168`](https://www.lcsc.com/product-detail/C17168.html) | 0R 0402 SMD Inductor (UNI-ROYAL(Uniroyal Elec)) |
| 66 | `FB1` | 1 | `BLM15AG121SN1D` | 0402 | [`C85812`](https://www.lcsc.com/product-detail/C85812.html) | 120 Ohm @ 100 MHz 0402 ferrite bead (0.19 Ohm DCR 550mA) for OV5640 AVDD LC filter (CAM_AVDD_FLT) |
| 67 | `R13` | 1 | `0402WGF1503TCE` | 0402 | [`C25755`](https://www.lcsc.com/product-detail/C25755.html) | 150k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 68 | `R11` | 1 | `0402WGF1803TCE` | 0402 | [`C25760`](https://www.lcsc.com/product-detail/C25760.html) | 180k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 69 | `R6` | 1 | `0402WGF5102TCE` | 0402 | [`C25794`](https://www.lcsc.com/product-detail/C25794.html) | 51k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 70 | `R5` | 1 | `0402WGF2001TCE` | 0402 | [`C4109`](https://www.lcsc.com/product-detail/C4109.html) | 2.0k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 71 | `R3` | 1 | `0402WGF3401TCE` | 0402 | [`C4940`](https://www.lcsc.com/product-detail/C4940.html) | 3.4k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 72 | `R4` | 1 | `0402WGF3901TCE` | 0402 | [`C51721`](https://www.lcsc.com/product-detail/C51721.html) | 3.9k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 73 | `C80` | 1 | `0402B333K160NT` | 0402 | [`C60425`](https://www.lcsc.com/product-detail/C60425.html) | 33nF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 74 | `L8` | 1 | `LQW15AN6N2B80D` | 0402 | [`C668465`](https://www.lcsc.com/product-detail/C668465.html) | 6.2nH 0402 SMD Inductor (Murata Electronics) |
| 75 | `Y1` | 1 | `S201640M9PF10PPM` | SMD2016-4P | [`C7420784`](https://www.lcsc.com/product-detail/C7420784.html) | S201640M9PF10PPM SMD2016-4P SMD Passive (SST) |
| 76 | `C78` | 1 | `0402CG471J500NT` | 0402 | [`C75274`](https://www.lcsc.com/product-detail/C75274.html) | 470pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 77 | `L7` | 1 | `LQW15AN6N8G00D` | 0402 | [`C82919`](https://www.lcsc.com/product-detail/C82919.html) | 6.8nH 0402 SMD Inductor (Murata Electronics) |
| 78 | `L9` | 1 | `MPL1608S2R2MHT` | 0603 | [`C98327`](https://www.lcsc.com/product-detail/C98327.html) | 2.2uH 0603 SMD Inductor (Sunlord) |
| 79 | `J_BT1` | 1 | `HC-1.0-2PLT` | SMD 4.30x3.15x4.40mm vertical | [`C2845370`](https://www.lcsc.com/product-detail/C2845370.html) | Vertical JST-SH 1.0mm 2P SMD LiPo battery header (JST Pin 1=GND Black `-` west X=16.950, Pin 2=+VBAT Red `+` east X=17.950 on B.Cu rot=180 matching TinyCircuits ASR00007) |
| 80 | `M1` | 1 | `Z3OC1T8219731` | SMD 11.0x4.6x3.60mm ERM | [`C2894731`](https://www.lcsc.com/product-detail/C2894731.html) | JLCPCB-SMT reflowable cylindrical ERM vibration motor (11.0x4.6x3.60mm, east B.Cu bay +1.65mm E of BT1) |
| 81 | `J_NFC1 J_NFC2` | 2 | `YTC1P-6030-01` | SMD D2.0x7.50mm working-H pogo | [`C5221285`](https://www.lcsc.com/product-detail/C5221285.html) | Vertical SMD pogo spring contacts (2x at 2.50mm pitch, 9.0mm free / 7.50mm working H, 100gf) for rear-lid L_NFC1 |

---

## 2. Loose LCSC Zero-Solder Modules (`3` SKUs) & DNP Placeholders (`1` SKU)

| Type | RefDes | Qty | MPN | Package | LCSC | Description & Interface |
|---|---|---:|---|---|---|---|
| **Loose LCSC** | `SPK1` | 1 | `HDK-150808ZA-8P` | 15.0x8.0x2.50mm spring-pad | [`C52164134`](https://www.lcsc.com/product-detail/C52164134.html) | Assembly-only micro speaker 8 Ohm 0.8W (spring-contact pads on B.Cu top-center above BT1) |
| **Loose LCSC** | `L_NFC1` | 1 | `1462360111` | FPC+Ferrite 23.0x27.3x0.27mm | [`C17350773`](https://www.lcsc.com/product-detail/C17350773.html) | Assembly-only ferrite-backed 13.56 MHz NFC FPC antenna (3.16 uH, 3M 9077 adhesive on inner rear lid, blind-mates J_NFC1/J_NFC2) |
| **Loose LCSC** | `B2` | 1 | `BW4GFNX39-15B1` | FPC 39.6x14.5x0.20mm + IPX1 | [`C496569`](https://www.lcsc.com/product-detail/C496569.html) | Off-board compact wideband 4G LTE + GNSS adhesive FPC antenna w/ 120mm RG1.13 + IPEX-1/U.FL -> J3 |
| **DNP** | `C53 C54` | 2 | `0402CG1R5C500NT` | 0402 | [`C1552`](https://www.lcsc.com/product-detail/C1552.html) | DNP 1.5 pF 50V C0G 0402 LTE RF pi-match shunt placeholders on U3 RF_ANT |

*(PCB-only fiducials `FID1..4, FID6` and test pads `TP_BOOT1, TP_NTC1` are tracked in [`charm_rev_a_dnp_assembly.csv`](../hardware/kicad/fab/charm_rev_a_dnp_assembly.csv).)*

---

## 3. Off-Board Electronics Modules (`DISP1`, `TP1`, `CAM1`, `BT1`)

| RefDes | Qty | Module / MPN | Package / Interface | Description | US Vendor Link |
|---|---:|---|---|---|---|
| `DISP1` | 1 | Waveshare DO0180FMST08 (ESP32-S3-Touch-AMOLED-1.8 harvest) | Module 33.60x41.20x2.55mm (34P 0.4mm B2B AXE534124) | 1.78in 368x448 QSPI AMOLED + 2.5D cover glass + integrated CapTouch (single 3.3V, 2.55-2.70mm Tier 1) | [Amazon US `B0DSVK5576`](https://www.amazon.com/dp/B0DSVK5576) · [Waveshare Direct](https://www.waveshare.com/esp32-s3-touch-amoled-1.8.htm) |
| `TP1` | 1 | FT3168 / CST820 (integrated in DISP1) | Module-integrated (on 34P B2B) | Capacitive touch controller integrated inside DISP1 (FT3168 0x38 / CST820 0x15 on U25 Ch2) | Integrated inside `DISP1` (`$0` extra) |
| `CAM1` | 1 | OV5640-FF 24P 0.5mm DVP Flex (Adafruit 5673 / FD5640-24P) | Module 8.5x8.5x5.10mm + 24P 0.5mm FPC | Rear 24-pin 0.5mm 5MP FF DVP camera flex module (8.5x8.5x5.10mm flush in 9.0x9.0mm TL PCB cutout) | [Amazon US `B0GJHXR8GJ`](https://www.amazon.com/dp/B0GJHXR8GJ) · [Adafruit `5673` alt](https://www.adafruit.com/product/5673) |
| `BT1` | 1 | TY552325 3.7V 290mAh PCM LiPo w/ JST-SH (TinyCircuits ASR00035) | Pouch 5.2x23.0x25.0mm (max 5.5x23.0x25.0mm) | Stacked Tier-3 3.7V 290 mAh LiPo pouch w/ PCM + factory JST-SH 1.0mm 2P plug (TinyCircuits ASR00035 / TY552325, 0.20mm Kapton barrier) | [TinyCircuits `ASR00007`](https://tinycircuits.com/products/lithium-ion-polymer-battery-3-7v-290mah) *(live SKU; replaces legacy `ASR00035`)* |

---

## 4. Bucket 5 — Enclosure Printed Parts & Mechanical Hardware (`Concept A: Bronto Pebble`)

Full DFM, CIE $L^*a^*b^*$ filament palette, and unit economics: [`hardware/enclosure/BOM-enclosure.md`](../hardware/enclosure/BOM-enclosure.md) · [`hardware/enclosure/BOM-enclosure.csv`](../hardware/enclosure/BOM-enclosure.csv) · [`hardware/enclosure/ASSEMBLY.md`](../hardware/enclosure/ASSEMBLY.md).

| ID | Category | Part | Qty | Material / Spec | AMS Slot / US Vendor SKU | Mass (g) |
|---|---|---|---:|---|---|---:|
| `ENC-01` | Printed_Shell | 01_front_shell_terracotta | 1 | Neat ASA (0% CF, RF-safe) Terracotta #DE7036 (or MJF PA12) | AMS Slot 1 (West3D Ambrosia AMB1498 / Polymaker PF01007) | 1.48 |
| `ENC-02` | Printed_Shell | 02_rear_shell_terracotta | 1 | Neat ASA (0% CF, RF-safe) Terracotta #DE7036 (or MJF PA12) | AMS Slot 1 (West3D Ambrosia AMB1498 / Polymaker PF01007) | 4.11 |
| `ENC-03` | Printed_Inlay | 03_rear_belly_inlay_cream | 1 | Neat ASA Apricot Cream #F5CBA0 (0.25 mm flush inlay) | AMS Slot 2 (West3D Ambrosia AMB3767SKI / Polymaker PF01006) | 0.03 |
| `ENC-04` | Printed_Inlay | 04_rear_dorsal_spots_sienna | 1 | Neat ASA Burnt Sienna #A6481D (5x 0.25 mm flush dorsal spots) | AMS Slot 3 (West3D Ambrosia AMB5532MIL / Polymaker PF01032) | 0.01 |
| `ENC-05` | Printed_Trim | 05_cam_trim_ring_cream | 1 | Neat ASA Apricot Cream #F5CBA0 (CAM1 outer ring w/ stepped window rebate) | AMS Slot 2 (West3D Ambrosia AMB3767SKI / Polymaker PF01006) | 0.03 |
| `ENC-06` | Printed_Optics | 06_cam_inner_baffle_black | 1 | Neat ASA Matte Black #1E1E22 (anti-glare lens hood) | AMS Slot 4 (West3D Ambrosia AMB1492 / Polymaker PF01001) | 0.01 |
| `ENC-07` | Printed_Control | 07_btn_sw1_talk_cream | 1 | Neat ASA Apricot Cream #F5CBA0 (captive Talk key) | AMS Slot 2 (West3D Ambrosia AMB3767SKI / Polymaker PF01006) | 0.01 |
| `ENC-08` | Printed_Control | 08_btn_sw2_snap_terracotta | 1 | Neat ASA Terracotta #DE7036 (captive Snap key) | AMS Slot 1 (West3D Ambrosia AMB1498 / Polymaker PF01007) | 0.01 |
| `ENC-09` | Printed_Control | 09_btn_sw4_pwr_terracotta | 1 | Neat ASA Terracotta #DE7036 (captive Power key) | AMS Slot 1 (West3D Ambrosia AMB1498 / Polymaker PF01007) | 0.01 |
| `ENC-10` | Printed_Control | 10_slider_sw3_privacy_sienna | 1 | Neat ASA Burnt Sienna #A6481D (captive Privacy slider) | AMS Slot 3 (West3D Ambrosia AMB5532MIL / Polymaker PF01032) | 0.01 |
| `HW-01A` | Fastener | M1.4 x 6.0 mm Pan-Head Axial Screw | 2 | 18-8/304 Stainless Steel thread-forming (IP3/T3, Ø2.35 mm head) or DIN 7985 PH00 | McMaster-Carr 96817A787 / Amazon B0G6Y1DBM4 | 0.16 |
| `HW-01B` | Fastener | M1.4 x 3.0 mm Pan-Head Radial Screw | 2 | 18-8/304 Stainless Steel thread-forming (IP3/T3, Ø2.35 mm head) or DIN 7985 PH00 | McMaster-Carr 96817A780 / Amazon B0G6Y1DBM4 | 0.10 |
| `HW-02` | Optics | CAM1 Rear Lens Window (Ø8.0 x 1.0 mm) | 1 | Fused quartz / borosilicate optical disc Ø8.0 x 1.00 mm | Amazon B0HCLZ74CK (5 pcs) / Edmund Optics | 0.12 |
| `HW-03` | Thermal_Spacer | Gate A F-05 DISP1 Back Insulating Spacer | 1 | 0.15 mm Rogers Poron 4701-30 / 2-layer 1-mil Kapton frame (29.6 x 37.4 mm w/ J4 & CAM1 cutouts) | Amazon B006ZFNB2I (2x 1-mil) / 3M 5413 B007Y7I9BE | 0.15 |
| `HW-04` | Thermal_Spacer | BT1 Under-Cell Dielectric Sheet | 1 | 0.07 mm (1-mil) Kapton PI film (23.0 x 25.0 mm) over U3 EG800Q-NA shield | Amazon B006ZFNB2I (1 in x 36 yd) / 3M 5413 B007Y7I9BE | 0.06 |
| `HW-05` | Foam_Retention | CAM1 Front Support Cushion | 1 | 4.88 mm compliant foam block (7.9 x 7.9 x 4.88 mm) behind DISP1 shield | Amazon B0BFQZ6HBL (5 mm high-density EVA) / Rogers Poron | 0.11 |
| `HW-06` | Acoustic_Foam | SPK1 Rear Acoustic Backing Pad | 1 | 0.45 mm Poron foam pad (14.2 x 7.2 x 0.45 mm) behind SPK1 | Amazon B0BRC2CX72 (DUROCK 0.5 mm Poron 120 pcs) | 0.05 |
| `HW-07` | Adhesive | DISP1 Perimeter Bonding Tape | 1 | 3M 467MP 2 mil double-sided PSA perimeter frame (1.2 mm wide) | Amazon B007Y7CU6E (3M 467MP 4 in x 5 yd) | 0.08 |
| `HW-08` | Adhesive | BT1 Reworkable Pull-Tab Battery Adhesive | 1 | Stretch-release battery adhesive strip (10 x 22 x 0.15 mm) | Amazon B0CWQM6SL7 (10 pcs stretch-release) | 0.06 |
| `HW-09` | Lanyard | Braided Wrist / Bag Charm Cord | 1 | Ø1.8 mm nylon charm lanyard + clasp (fits Ø2.2 mm tail lanyard bore) | Amazon B0GXWN8C3M (10 pcs) / SURPHY B0CMLSM2Q5 | 2.20 |
