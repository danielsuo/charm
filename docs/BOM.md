# Charm Rev A.1 — Complete Bill of Materials (8-Layer `JLC08101H-3313` + Concept A `Bronto Pebble`)

_Frozen against Charm Rev A.1 Wave 0 Architecture, BOM & Stackup Lock (`charm-rev-a1-wave0-lock/v5`, `kn-039084` v5, `2026-12-19`). NFC removed completely per owner directive (`kn-039046` / `post-124775`: zero NFC ICs, pogos, coils, or I2C `0x53`/`0x57` hooks)._

### Canonical Machine-Readable Files
- **Master BOM:** [`hardware/bom.csv`](../hardware/bom.csv) (identical mirror: [`hardware/bom-v6-square.csv`](../hardware/bom-v6-square.csv)) — `97` lines / `257` BOM designators (`+ 18` PCB-only `FID1..4, FID6` [5 fiducials] & `13` `B.Cu` `Ø1.0 mm` `TP_*` bring-up pads = `275` schematic symbols, `0` ERC errors / `0` warnings).
- **Live JLCPCB + Vendor Quotes:** [`hardware/quotes-v6.csv`](../hardware/quotes-v6.csv) — all `87/87` populated + loose JLCPCB/LCSC SKUs (`90/90` incl. DNP-only footprints) verified live in stock (`stockCount > 0`), `0` consignment, `0` retired/zero-stock parts.
- **Wave Sequencing Note:** Wave 1 freezes schematics, custom symbols/footprints, BOM, firmware configs, and board-spec; Wave 2 re-routes `hardware/kicad/charm.kicad_pcb` + `fab/*` onto `35.10 × 52.50 × 1.00 mm` 8L `JLC08101H-3313`; Wave 3 rebuilds the `37.60 × 55.00 × 15.80 mm` enclosure CAD.

## BOM Summary & Reconciliation

| Category | Unique Lines | Designators | Notes |
|---|---:|---:|---|
| **1. JLCPCB Turnkey SMT PCBA** | `83` (`25` Basic + `1` Preferred + `57` Extended) | `239` | `0` consignment, `100%` live stock; includes `U33` `TXU0202DCUR` (`C5186957`), `ESD_USB1` `TPD2E2U06DRLR` (`C1972959`), `F1` `B39162B4327P810` (`C2650956`), `Y2` `T2016C-A5A9-26.00MHz` (`C7503005`), `Y3` `3131M-32.768DW08LLL` (`C48616912`), `ANT2` `W3008` (`C581402`), `J_BT1` `BM03B-ACHSS-GAN-ETF(LF)(SN)` (`C5118705`), `U18/24/28` `TPS22916CNYFPR` (`C2655476`), `U21` `TLV75728PDBVR` (`C2863639`), `U27` `TLV75515PDBVR` (`C2867152`), `R4` `C25890`, `R10/R11` `C1883577`/`C852576`, `R28/R29` `C25891`, `R_DAMP1..6`, `R_ISO1..3`, `R80..R82/R84/R85`, `C82` `C19666`, `C98/C99` |
| **2a. Loose LCSC Assembly Parts** | `4` | `4` | `SPK1` (`C52164134` spring-contact speaker), `M1` (`C2682305` `LD0832AA-0099F` non-reflow coin LRA, rear-lid PSA + 2× `B.Cu` `1.60×1.20 mm` wire pads), `B2` (`C496569` `BW4GFNX39-15B1` wideband LTE+GNSS U.FL FPC), `RT1` (`C5439719` `MF52B103F3950L100` `10 kΩ` pouch NTC on `J_BT1.2`↔`J_BT1.1`) |
| **2b. DNP Placeholders (`dnp=yes`)** | `6` | `10` | `C53/C54/C100/C101` (`C1552` RF VNA pi shunts), `C74/C75` (`C1555` `Y3` caps per `DS-AT6558-R` §9.5), `R7` (`C77131` 2-wire fallback NTC), `R67` (`C25744` open-drain `GNSS_RST_N`), `R83` (`C25741` `EG_STATUS` PU), `R_ISO4` (`C17168` `U1_VDD_SPI` bypass) |
| **3. Off-Board Bench Modules** | `4` | `4` | `DISP1` (`DO0180FMST08` `1.78"` `368×448` AMOLED + integrated `TP1` `FT3168`/`CST820`), `CAM1` (`OV5640-FF` `5 MP` DVP flex), `BT1` (`SparkFun PRT-13851` / `Data Power DTP502535` `400 mAh` LiPo + `JST ACHR-03V-S` + `SACH-003G-P0.2` 3P plug) |
| **PCB-Only (`exclude_from_bom`)** | `2` | `18` | `FID1..4, FID6` (5 optical fiducials) + `13` `B.Cu` `Ø1.0 mm` bring-up test pads (`TP_GND1/2`, `TP_EN1`, `TP_BOOT1`, `TP_U0TX1`, `TP_U0RX1`, `TP_MODEM_TX1/RX1`, `TP_3V3`, `TP_3V8`, `TP_VSYS1`, `TP_VBUS1`, `TP_VBAT1`) |
| **Total Schematic Netlist** | **`97` BOM + `2` PCB-only** | **`257` BOM (`275` total)** | **0 NFC parts · 0 retired SKUs · 0 ERC errors/warnings** |

## 1. JLCPCB Turnkey SMT PCBA BOM (`83` Feeders / `239` Placements)

| # | LCSC | Tier | MPN | Qty | Package | RefDes | Unit (Q5) | Description |
|---:|---|---|---|---:|---|---|---:|---|
| 1 | [`C2913196`](https://jlcpcb.com/partdetail/C2913196) | Ext | `ESP32-S3FN8` | 1 | `QFN-56-EP 7.0x7.0x0.85mm` | `U1` | $3.2360 | Main SoC: ESP32-S3, 8MB internal QSPI flash, 38 native 3.3V GPIOs (Secure Boot v2 + Flash Enc) |
| 2 | [`C3040877`](https://jlcpcb.com/partdetail/C3040877) | Ext | `APS6404L-3SQR-ZR` | 1 | `USON-8L 2.0x3.0x0.55mm` | `U_PSRAM1` | $4.8605 | 8MB (64 Mbit) 3.3V Quad SPI PSRAM on SPICS1 (GPIO26) + GPIO27-32 w/ 0.20x1.60mm center-paddle keepout |
| 3 | [`C74301`](https://jlcpcb.com/partdetail/C74301) | Ext | `SDCL1005C24NJTDF` | 1 | `0402` | `XTAL_L1` | $0.0061 | 24 nH 0402 harmonic filter inductor on U1 XTAL_P trace |
| 4 | [`C22374573`](https://jlcpcb.com/partdetail/C22374573) | Ext | `MC-109-C16-EP16` | 1 | `SMD mid-mount 16P (3.16mm H)` | `J1` | $0.2422 | USB-C receptacle, 16-pin, mid-mount (stepped SE PCB notch, charge + USB 2.0 FS; 1.10mm S1 slot pads) |
| 5 | [`C84374`](https://jlcpcb.com/partdetail/C84374) | Ext | `PESD5V0S1BL,315` | 4 | `SOD-882 (DFN1006-2)` | `ESD_CC1 ESD_CC2 ESD_SIM2 ESD_SW4` | $0.0333 | USB-C CC1/CC2 low-capacitance bidirectional 5.0V ESD protection diodes |
| 6 | [`C49451423`](https://jlcpcb.com/partdetail/C49451423) | Ext | `GY071S034` | 1 | `SMD 34P 0.4mm B2B (0.80mm mated H)` | `J4` | $0.1659 | AMOLED + Touch 34-pin 0.40mm pitch B2B socket (dual-source land pattern w/ Panasonic AXE534127 C6863072) |
| 7 | [`C20068931`](https://jlcpcb.com/partdetail/C20068931) | Ext | `EG800QNALC-N03-SNNSA` | 1 | `LGA-109 17.7x15.8x2.40mm` | `U3` | $15.0115 | LTE Cat-1 bis North America cellular modem (B2/B4/B5/B12/B13/B66, 1.8V I/O) |
| 8 | [`C779392`](https://jlcpcb.com/partdetail/C779392) | Ext | `SN74AVC4T774RSVR` | 1 | `UQFN-16 1.8x2.6x0.55mm` | `U17` | $0.5203 | 4-bit dual-supply 1.8V <-> 3.3V fixed-direction translator for EG800Q UART1 TX/RX |
| 9 | [`C5217871`](https://jlcpcb.com/partdetail/C5217871) | Ext | `TXU0102DCUR` | 2 | `VSSOP-8 2.3x2.0x0.90mm` | `U23 U32` | $0.7346 | 2-bit fixed-direction level translator / I_off isolator (U23 modem RI#/STATUS; U32 MK1 BCLK/WS) |
| 10 | [`C49009905`](https://jlcpcb.com/partdetail/C49009905) | Ext | `2N7002KN` | 2 | `DFN1006-3L 1.0x0.6x0.50mm` | `Q3 Q4` | $0.0218 | Open-drain low-side NFET drivers for EG800Q PWRKEY (Q3) and RESET_N (Q4) |
| 11 | [`C703691`](https://jlcpcb.com/partdetail/C703691) | Ext | `ESDALC6V1W5` | 1 | `SOT-353-5 (SC-70-5)` | `ESD_SIM1` | $0.1137 | Ultra-low-capacitance (6-10 pF) 5-line USIM ESD protection array for J8 |
| 12 | [`C720512`](https://jlcpcb.com/partdetail/C720512) | Ext | `SMN-305-ARP7` | 1 | `SMD 4FF Hinged 13.0x14.1x1.40mm` | `J8` | $0.2032 | S2 internal hinged 4FF Nano-SIM socket w/ normally-closed-to-GND card-detect switch |
| 13 | [`C88373`](https://jlcpcb.com/partdetail/C88373) | Ext | `U.FL-R-SMT-1(10)` | 1 | `SMD coax 2.6x2.6x1.25mm` | `J3` | $0.2072 | U.FL / I-PEX MHF1 RF receptacle for shared B2 wideband LTE+GNSS FPC antenna |
| 14 | [`C12669`](https://jlcpcb.com/partdetail/C12669) | Ext | `LQG15HS27NJ02D` | 1 | `0402` | `L5` | $0.0184 | 27 nH high-Q 0402 RF ESD shunt inductor at J3 U.FL port (LQG15HS27NJ02D) |
| 15 | [`C3312945`](https://jlcpcb.com/partdetail/C3312945) | Ext | `BGS12P2L6E6327` | 1 | `TSLP-6-4 0.70x1.10x0.31mm` | `U31` | $0.3699 | +38 dBm SPDT RF switch sharing J3/B2 between EG800Q LTE (RF1, CTRL=0) and GNSS (RF2, CTRL=1) |
| 16 | [`C28043`](https://jlcpcb.com/partdetail/C28043) | Ext | `MAX2659ELT+T` | 1 | `uDFN-6 1.5x1.0x0.55mm` | `U30` | $1.2908 | GNSS LNA (20.5 dB gain, 0.8 dB NF, +3V3_GNSS) |
| 17 | [`C500608`](https://jlcpcb.com/partdetail/C500608) | Ext | `AT6558R-5N32` | 1 | `QFN-40-EP 5.0x5.0x0.90mm` | `U29` | $0.7346 | G1 standalone multi-constellation GNSS SoC (GPS+BDS+GLONASS, UART2 GPIO2/18, 1PPS U15 P1.1) |
| 18 | [`C2803245`](https://jlcpcb.com/partdetail/C2803245) | Ext | `KLMBG2JETD-B041` | 1 | `FBGA-153 11.5x13.0x0.80mm` | `U_EMMC1` | $30.0737 | Soldered 32GB eMMC 5.1 flash (3.3V VCC/VCCQ, 1-bit SDMMC on GPIO21/38/39; full 153/153 NSMD ball array) |
| 19 | [`C2856821`](https://jlcpcb.com/partdetail/C2856821) | Ext | `FPC-05F-24PH15` | 1 | `SMD 24P 0.5mm ZIF (1.50mm H)` | `J6` | $0.1200 | Rear camera 24-pin 0.50mm bottom-contact ZIF FPC connector for OV5640-FF (CAM1, +2V8_CAM/+1V5_CAM) |
| 20 | [`C54313`](https://jlcpcb.com/partdetail/C54313) | Ext | `BQ24074RGTR` | 1 | `VQFN-16-EP 3.0x3.0x1.00mm max` | `U5` | $2.2577 | USB-C LiPo linear charger w/ DPPM (USB500 EN1=+VSYS/EN2=GND, 4.50V VIN-DPM, 270mA charge, CHG_CE + pouch RT1) |
| 21 | [`C2682616`](https://jlcpcb.com/partdetail/C2682616) | Ext | `MAX17048G+T10` | 1 | `TDFN-8-EP 2.0x2.0x0.75mm` | `U6` | $1.9108 | ModelGauge I2C 1S LiPo fuel gauge (I2C0 0x36) |
| 22 | [`C15483`](https://jlcpcb.com/partdetail/C15483) | Ext | `TPS63020DSJR` | 2 | `VSON-14-EP 3.0x4.0x1.00mm` | `U7 U8` | $0.8213 | 3A buck-boost converters: U7 (+3.174V always-on +3V3 via R_ISO1) and U8 (+3.833V gated MODEM_3V8_PRE) |
| 23 | [`C41405950`](https://jlcpcb.com/partdetail/C41405950) | Ext | `YSMC0320H-1R5MB` | 2 | `SMD 3.0x3.0x2.00mm` | `L1 L2` | $0.2304 | 1.5 uH shielded power inductors (6.5A Isat) for U7 and U8 TPS63020 |
| 24 | [`C122837`](https://jlcpcb.com/partdetail/C122837) | Ext | `TPS22965DSGR` | 1 | `WSON-8-EP 2.0x2.0x0.75mm` | `U13` | $0.3955 | 4A/6A controlled-slew load switch gating MODEM_VBAT from U8 (+3.83V) |
| 25 | [`C600583`](https://jlcpcb.com/partdetail/C600583) | Ext | `T520B107M010ATE070` | 5 | `EIA-3528-21 Case-B (2.10mm H)` | `CBULK1 CBULK2 CBULK3 CBULK4 CBULK5` | $0.3469 | 100 uF 10V 70 mOhm low-ESR polymer tantalum bulk capacitors on MODEM_VBAT (5x = 500 uF) |
| 26 | [`C5656610`](https://jlcpcb.com/partdetail/C5656610) | Ext | `ICS-43434` | 1 | `LGA-6 3.50x2.65x0.98mm` | `MK1` | $4.2486 | Bottom-port I2S MEMS microphone (hardware privacy-gated by SW3 + Q1 + U32) |
| 27 | [`C15127`](https://jlcpcb.com/partdetail/C15127) | Basic | `AO3401A` | 1 | `SOT-23 (1.10mm H)` | `Q1` | $0.0792 | P-channel MOSFET hardware privacy power switch for MK1 (+3V3_AUDIO) driven directly by SW3 Pin 2 |
| 28 | [`C910544`](https://jlcpcb.com/partdetail/C910544) | Ext | `MAX98357AETE+T` | 1 | `TQFN-16-EP 3.0x3.0x0.75mm` | `U9` | $1.2466 | 3.2W filterless Class-D I2S mono speaker amplifier (SD_MODE# on U15 P1.0, R49 100k PD) |
| 29 | [`C2669654`](https://jlcpcb.com/partdetail/C2669654) | Ext | `PCA9535AHF,128` | 2 | `HWQFN-24 4.0x4.0x0.75mm` | `U15 U26` | $1.2139 | Dual 16-bit I2C GPIO expanders w/ wired-OR INT#->GPIO9 (U15 @ 0x20, U26 @ 0x21 w/ P0.3 open-drain GNSS_RST_N & P1.1 CHG_CE) |
| 30 | [`C555456`](https://jlcpcb.com/partdetail/C555456) | Ext | `TCA9548ARGER` | 1 | `VQFN-24-EP 4.0x4.0x0.90mm` | `U25` | $1.3039 | 8-channel I2C bus switch (I2C0 0x70, RESET# on U26 P1.0; SD0/SC0=U12 0x5A, SD1/SC1=OV5640 0x3C on +2V8_CAM, SD2/SC2=TP1 0x38/0x15) |
| 31 | [`C2836813`](https://jlcpcb.com/partdetail/C2836813) | Ext | `BMI270` | 1 | `LGA-14 2.5x3.0x0.83mm` | `U10` | $2.3885 | Ultra-low-power 6-axis IMU + die temp sensor (I2C0 0x68, INT1->GPIO13; wrist wake + 43.0C CHG_CE thermal guard) |
| 32 | [`C425927`](https://jlcpcb.com/partdetail/C425927) | Ext | `DRV2605LDGST` | 1 | `VSSOP-10 3.0x3.0x1.10mm` | `U12` | $2.3444 | Closed-loop LRA/ERM haptic driver w/ licensed Immersion TouchSense ROM (U25 Ch0 0x5A, driving M1 LD0832AA-0099F LRA) |
| 33 | [`C388883`](https://jlcpcb.com/partdetail/C388883) | Ext | `EVQP7C01P` | 3 | `SMD 3.55x3.50x1.35mm side-push` | `SW1 SW2 SW4` | $0.1829 | Right-edge side-push tact switches: SW1 TALK (U26 P0.0), SW2 SNAP (U26 P0.1), SW4 POWER (GPIO1) |
| 34 | [`C2911497`](https://jlcpcb.com/partdetail/C2911497) | Ext | `K3-1311S-F1` | 1 | `SMD SP3T 9.70x2.70x1.40mm (L=2.0mm)` | `SW3` | $0.2458 | 3-position SP3T side-actuated privacy slide switch (Pin 3 COM=GND: LOCK / LIVE / MIC_OFF; fixed symmetric body) |
| 35 | [`C307331`](https://jlcpcb.com/partdetail/C307331) | Basic | `CL05B104KB54PNC` | 32 | `0402` | `C4 C7 C10 C19 C23 C24 C33 C34 C35 C36 C43 C44 C45 C46 C47 C49 C50 C51 C56 C57 C60 C62 C66 C70 C71 C88 C89 C90 C95 C96 C98 C99` | $0.0086 | 100 nF 16V X7R 0402 Basic local IC bypass capacitors (incl. C98/C99 on U33 TXU0202DCUR) |
| 36 | [`C25741`](https://jlcpcb.com/partdetail/C25741) | Basic | `0402WGF1003TCE` | 29 | `0402` | `R8 R9 R14 R15 R16 R37 R38 R39 R40 R41 R42 R49 R50 R51 R52 R64 R69 R70 R71 R72 R73 R74 R75 R76 R78 R79 R80 R82 R84` | $0.0010 | 100 kOhm +/-1% 0402 Basic pull-up/pull-down resistors (EN PDs, SW3 R37..39, GNSS R80, CHG_CE R82, MODEM_RX R84, conditioning) |
| 37 | [`C25744`](https://jlcpcb.com/partdetail/C25744) | Basic | `0402WGF1002TCE` | 22 | `0402` | `R19 R20 R21 R22 R23 R24 R26 R30 R31 R32 R47 R48 R55 R56 R57 R58 R59 R61 R62 R63 R68 R77` | $0.0010 | 10k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 38 | [`C52923`](https://jlcpcb.com/partdetail/C52923) | Basic | `CL05A105KA5NQNC` | 22 | `0402` | `C1 C20 C25 C26 C27 C28 C29 C30 C37 C38 C41 C48 C58 C59 C61 C72 C73 C83 C84 C85 C86 C87` | $0.0053 | 1uF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 39 | [`C96446`](https://jlcpcb.com/partdetail/C96446) | Basic | `CL10A106MA8NRNC` | 9 | `0603` | `C5 C6 C12 C13 C18 C21 C22 C32 C55` | $0.0282 | 10uF 0603 SMD Capacitor (Samsung Electro-Mechanics) |
| 40 | [`C25900`](https://jlcpcb.com/partdetail/C25900) | Basic | `0402WGF4701TCE` | 6 | `0402` | `R33 R34 R35 R36 R53 R54` | $0.0012 | 4.7 kOhm +/-1% 0402 Basic downstream I2C mux pull-up resistors (U25 Ch0 +3V3 R33/34, Ch1 +2V8_CAM R53/54, Ch2 +3V3_DISP R35/36) |
| 41 | [`C1546`](https://jlcpcb.com/partdetail/C1546) | Basic | `0402CG101J500NT` | 6 | `0402` | `C52 C76 C77 C79 C92 C93` | $0.0016 | 100pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 42 | [`C25092`](https://jlcpcb.com/partdetail/C25092) | Basic | `0402WGF220JTCE` | 3 | `0402` | `R44 R45 R46` | $0.0010 | 22 Ohm +/-5% 0402 Basic series damping resistors on J8 USIM DATA/CLK/RST lines (R44, R45, R46) |
| 43 | [`C26083`](https://jlcpcb.com/partdetail/C26083) | Basic | `0402WGF1004TCE` | 1 | `0402` | `R12` | $0.0010 | 1.0 MOhm +/-1% 0402 Basic upper feedback resistor for U8 +3.83V modem TPS63020DSJR (R12) |
| 44 | [`C19666`](https://jlcpcb.com/partdetail/C19666) | Basic | `CL10A475KO8NNNC` | 5 | `0603` | `C2 C3 C42 C81 C82` | $0.0138 | 4.7 uF 16V X5R 0603 Basic decoupling caps (U5 C2/C3, U_EMMC1 C42, U29 GNSS C81 VCORE & upgraded C82 +3V3_GNSS DX_IN) |
| 45 | [`C45783`](https://jlcpcb.com/partdetail/C45783) | Basic | `CL21A226MAQNNNE` | 4 | `0805` | `C8 C9 C14 C15` | $0.0923 | 22uF 0805 SMD Capacitor (Samsung Electro-Mechanics) |
| 46 | [`C15195`](https://jlcpcb.com/partdetail/C15195) | Basic | `CL05B103KB5NNNC` | 2 | `0402` | `C17 C94` | $0.0038 | 10nF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 47 | [`C1547`](https://jlcpcb.com/partdetail/C1547) | Basic | `0402CG120J500NT` | 2 | `0402` | `C68 C69` | $0.0019 | 12pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 48 | [`C25905`](https://jlcpcb.com/partdetail/C25905) | Basic | `0402WGF5101TCE` | 2 | `0402` | `R1 R2` | $0.0008 | 5.1k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 49 | [`C32949`](https://jlcpcb.com/partdetail/C32949) | Basic | `CL05C100JB5NNNC` | 2 | `0402` | `C11 C16` | $0.0057 | 10pF 0402 SMD Capacitor (Samsung Electro-Mechanics) |
| 50 | [`C1523`](https://jlcpcb.com/partdetail/C1523) | Basic | `0402B102K500NT` | 1 | `0402` | `C91` | $0.0017 | 1nF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 51 | [`C1553`](https://jlcpcb.com/partdetail/C1553) | Ext | `0402CG1R8C500NT` | 2 | `0402` | `C39 C40` | $0.0026 | 1.8 pF +/-0.25pF 50V C0G 0402 shunt caps for ESP32-S3FN8 U1.1 LNA_IN lumped CLC harmonic pi-filter |
| 52 | [`C22727`](https://jlcpcb.com/partdetail/C22727) | Ext | `SDCL1005C2N4STDF` | 1 | `0402` | `L3` | $0.0061 | 2.4 nH +/-0.3nH 0402 series RF inductor for ESP32-S3FN8 U1.1 LNA_IN lumped CLC harmonic pi-filter |
| 53 | [`C17168`](https://jlcpcb.com/partdetail/C17168) | Basic | `0402WGF0000TCE` | 2 | `0402` | `L4 R85` | $0.0012 | 0 Ohm 0402 Basic RF pi-match series jumpers: L4 U3 LTE RF_ANT, R85 ANT2 W3008 2.4 GHz feed |
| 54 | [`C85812`](https://jlcpcb.com/partdetail/C85812) | Ext | `BLM15AG121SN1D` | 1 | `0402` | `FB1` | $0.0077 | 120 Ohm @ 100 MHz 0402 ferrite bead (0.19 Ohm DCR 550mA) for OV5640 AVDD LC filter (CAM_AVDD_FLT) |
| 55 | [`C25755`](https://jlcpcb.com/partdetail/C25755) | Ext | `0402WGF1503TCE` | 1 | `0402` | `R13` | $0.0011 | 150k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 56 | [`C25794`](https://jlcpcb.com/partdetail/C25794) | Basic | `0402WGF5102TCE` | 1 | `0402` | `R6` | $0.0011 | 51k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 57 | [`C4109`](https://jlcpcb.com/partdetail/C4109) | Basic | `0402WGF2001TCE` | 1 | `0402` | `R5` | $0.0019 | 2.0k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 58 | [`C4940`](https://jlcpcb.com/partdetail/C4940) | Ext | `0402WGF3401TCE` | 1 | `0402` | `R3` | $0.0012 | 3.4k 0402 SMD Resistor (UNI-ROYAL(Uniroyal Elec)) |
| 59 | [`C60425`](https://jlcpcb.com/partdetail/C60425) | Ext | `0402B333K160NT` | 1 | `0402` | `C80` | $0.0055 | 33nF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 60 | [`C668465`](https://jlcpcb.com/partdetail/C668465) | Ext | `LQW15AN6N2B80D` | 1 | `0402` | `L8` | $0.0877 | 6.2nH 0402 SMD Inductor (Murata Electronics) |
| 61 | [`C7420784`](https://jlcpcb.com/partdetail/C7420784) | Ext | `S201640M9PF10PPM` | 1 | `SMD2016-4P` | `Y1` | $0.1087 | S201640M9PF10PPM SMD2016-4P SMD Passive (SST) |
| 62 | [`C75274`](https://jlcpcb.com/partdetail/C75274) | Ext | `0402CG471J500NT` | 1 | `0402` | `C78` | $0.0054 | 470pF 0402 SMD Capacitor (FH (Guangdong Fenghua Advanced Tech)) |
| 63 | [`C82919`](https://jlcpcb.com/partdetail/C82919) | Ext | `LQW15AN6N8G00D` | 1 | `0402` | `L7` | $0.0571 | 6.8nH 0402 SMD Inductor (Murata Electronics) |
| 64 | [`C98327`](https://jlcpcb.com/partdetail/C98327) | Ext | `MPL1608S2R2MHT` | 1 | `0603` | `L9` | $0.0655 | 2.2uH 0603 SMD Inductor (Sunlord) |
| 65 | [`C581402`](https://jlcpcb.com/partdetail/C581402) | Ext | `W3008` | 1 | `SMD 1206 3.20x1.60x1.10mm (3-pad)` | `ANT2` | $0.8988 | 2.4 GHz Wi-Fi/BLE 3-pad ceramic chip antenna (PulseLarsen W3008, 4.00x4.25mm 8L keepout, 0.40mm edge setback) |
| 66 | [`C1972959`](https://jlcpcb.com/partdetail/C1972959) | Ext | `TPD2E2U06DRLR` | 1 | `SOT-5X3 (DRL-5) 1.60x1.20x0.60mm` | `ESD_USB1` | $0.3350 | VBUS-free 2-channel low-capacitance (1.5 pF) USB 2.0 FS D+/D- ESD protection TVS (0.00V unplugged VBUS back-feed) |
| 67 | [`C2650956`](https://jlcpcb.com/partdetail/C2650956) | Ext | `B39162B4327P810` | 1 | `SAW-5P (CSSP5) 1.40x1.10x0.45mm` | `F1` | $1.1023 | Quad-constellation (GPS L1/Galileo E1/BeiDou B1I/GLONASS G1) 50-Ohm GNSS SAW filter (>=39-44 dB LTE/Wi-Fi rejection) |
| 68 | [`C5118705`](https://jlcpcb.com/partdetail/C5118705) | Ext | `BM03B-ACHSS-GAN-ETF(LF)(SN)` | 1 | `SMD 3P 1.20mm (1.40mm mated H)` | `J_BT1` | $0.3895 | 3-pin 1.20mm pitch 2.0A vertical SMD battery + pouch-NTC header (mates JST ACHR-03V-S + SACH-003G-P0.2) |
| 69 | [`C25890`](https://jlcpcb.com/partdetail/C25890) | Basic | `0402WGF3301TCE` | 1 | `0402` | `R4` | $0.0010 | 3.3 kOhm +/-1% 0402 Basic fast-charge current programming resistor (R4 on U5.16 BQ_ISET -> 270mA typ / 298mA max) |
| 70 | [`C1883577`](https://jlcpcb.com/partdetail/C1883577) | Ext | `RE0402BRE071ML` | 1 | `0402` | `R10` | $0.0274 | 1.0 MOhm +/-0.1% 25ppm/C 0402 precision upper feedback resistor for U7 +3V3 TPS63020DSJR (R10) |
| 71 | [`C852576`](https://jlcpcb.com/partdetail/C852576) | Ext | `RT0402BRD07187KL` | 1 | `0402` | `R11` | $0.0266 | 187 kOhm +/-0.1% 25ppm/C 0402 precision lower feedback resistor for U7 +3V3 TPS63020DSJR (R11) |
| 72 | [`C25891`](https://jlcpcb.com/partdetail/C25891) | Ext | `0402WGF3601TCE` | 2 | `0402` | `R28 R29` | $0.0012 | 3.6 kOhm +/-1% 0402 root I2C0 pull-up resistors (R28 I2C_SCL, R29 I2C_SDA; 400 kHz Fast-Mode t_r=248ns < 300ns) |
| 73 | [`C25792`](https://jlcpcb.com/partdetail/C25792) | Basic | `0402WGF4702TCE` | 1 | `0402` | `R81` | $0.0017 | 47 kOhm +/-1% 0402 Basic passive discharge bleed resistor on no-QOD +3V3_GNSS rail (R81) |
| 74 | [`C25118`](https://jlcpcb.com/partdetail/C25118) | Pref | `0402WGF470JTCE` | 1 | `0402` | `R_DAMP1` | $0.0012 | 47 Ohm +/-5% 0402 Preferred series clock damping resistor on CAM_XCLK (R_DAMP1 <=2.0mm from U1.36) |
| 75 | [`C25105`](https://jlcpcb.com/partdetail/C25105) | Basic | `0402WGF330JTCE` | 5 | `0402` | `R_DAMP2 R_DAMP3 R_DAMP4 R_DAMP5 R_DAMP6` | $0.0009 | 33 Ohm +/-5% 0402 Basic series clock damping resistors (OLED_SCLK, EMMC_CLK, I2S_BCLK, MIC_BCLK, CAM_PCLK) |
| 76 | [`C21189`](https://jlcpcb.com/partdetail/C21189) | Basic | `0603WAF0000T5E` | 1 | `0603` | `R_ISO1` | $0.0020 | 0 Ohm 0603 Basic +3V3 rail isolation jumper (R_ISO1 between U7 +3V3_REG and +3V3; 1A rated / 2A overload, <50mOhm) |
| 77 | [`C17477`](https://jlcpcb.com/partdetail/C17477) | Basic | `0805W8F0000T5E` | 2 | `0805` | `R_ISO2 R_ISO3` | $0.0026 | 0 Ohm 0805 Basic parallel +VSYS->U8 isolation jumpers (R_ISO2||R_ISO3 +VSYS->VSYS_U8; 4A rated / 10A overload, <25mOhm WC, 0mV post-FB drop) |
| 78 | [`C2655476`](https://jlcpcb.com/partdetail/C2655476) | Ext | `TPS22916CNYFPR` | 3 | `DSBGA-4 0.78x0.78x0.50mm (0.40mm pitch)` | `U18 U24 U28` | $0.6822 | Slow-slew (3.2 mV/us) no-QOD 2A high-side load switches for +3V3_CAM (U18), +3V3_DISP (U24), +3V3_GNSS (U28) |
| 79 | [`C2863639`](https://jlcpcb.com/partdetail/C2863639) | Ext | `TLV75728PDBVR` | 1 | `SOT-23-5 (DBV)` | `U21` | $0.2518 | Camera 2.80V +/-1% 1A low-dropout (<=98 mV @ 150mA) LDO for OV5640 DOVDD + FB1-filtered AVDD (+2V8_CAM) |
| 80 | [`C2867152`](https://jlcpcb.com/partdetail/C2867152) | Ext | `TLV75515PDBVR` | 1 | `SOT-23-5 (DBV)` | `U27` | $0.2469 | Camera 1.50V +/-1% 500mA low-dropout LDO for OV5640 core DVDD (+1V5_CAM, sequenced from +3V3_CAM) |
| 81 | [`C5186957`](https://jlcpcb.com/partdetail/C5186957) | Ext | `TXU0202DCUR` | 1 | `VSSOP-8 (DCU) 2.30x2.00x0.90mm` | `U33` | $0.7962 | 2-bit opposing-direction dual-supply UART isolator w/ I_off for G1 GNSS UART2 (+3V3 <-> +3V3_GNSS) |
| 82 | [`C7503005`](https://jlcpcb.com/partdetail/C7503005) | Ext | `T2016C-A5A9-26.00MHz` | 1 | `SMD2016-4P 2.05x1.65x0.70mm` | `Y2` | $0.5520 | 26.000 MHz +/-0.5 ppm (-40 to +85C) wide-supply (1.70-3.63V) clipped-sine GNSS TCXO for U29 |
| 83 | [`C48616912`](https://jlcpcb.com/partdetail/C48616912) | Ext | `3131M-32.768DW08LLL` | 1 | `SMD3215-2P 3.20x1.50x0.90mm` | `Y3` | $0.3159 | 32.768 kHz CL=8 pF +/-20 ppm (ESR <=70 kOhm) RTC crystal for U29 AT6558R-5N32 hot-start RTC |

## 2. Loose LCSC Assembly Parts (`4` SKUs) & DNP Placeholders (`6` Rows / `10` Refs)

| Type | LCSC | MPN | Qty | RefDes | Package | Description & Rev A.1 Assembly Note |
|---|---|---|---:|---|---|---|
| Loose | [`C52164134`](https://jlcpcb.com/partdetail/C52164134) | `HDK-150808ZA-8P` | 1 | `SPK1` | `15.0x8.0x2.50mm spring-pad` | Assembly-only micro speaker 8 Ohm 0.8W (spring-contact pads on B.Cu top-center above BT1) — Live JLCPCB/LCSC loose assembly part (stk=126, $1.5160 @1+; 0 SMT feeder; kn-039084 v5). Excluded from SMT CPL; spring-finger mate to B.Cu pads. |
| Loose | [`C2682305`](https://jlcpcb.com/partdetail/C2682305) | `LD0832AA-0099F` | 1 | `M1` | `Coin LRA D8.0x3.25mm (3.70mm w/ foam) + AWG32 leads` | Assembly-only sealed Z-axis coin LRA 1.8Vrms 235Hz (rear-lid 3M 9448HK PSA, hand-solder leads to B.Cu M1 pads) — Live JLCPCB/LCSC loose non-reflow part (stk=761, $1.1576 @1+; slim alt LD0825BC-0169F C5632412; kn-039084 v5 s2.1, closes P0-DFA-03). Excluded from SMT CPL (non-reflow storage <=70C; rear-lid PSA + hand-solder to 2x 1.60x1.20mm B.Cu wire pads); driven by U12 DRV2605L closed-loop LRA mode. |
| Loose | [`C5439719`](https://jlcpcb.com/partdetail/C5439719) | `MF52B103F3950L100` | 1 | `RT1` | `Epoxy bead <=1.8x5.0mm + insulated leads` | Assembly-only 10 kOhm +/-1% B=3950K pouch-contact NTC thermistor bead (Kapton-taped to BT1 south PCM shoulder -> J_BT1.2) — Live JLCPCB/LCSC loose assembly part (stk=5,048, $0.0813 @1+; US film alt Semitec 103JT-025; kn-039084 v5 s1.5, closes PWR-P2-02/ME-17). Wired J_BT1.2 (BQ_TS) to J_BT1.1 (GND) in ACHR-03V-S harness; hardware T_COLD~3.2C, T_HOT~47.2C + FW 43.0C CHG_CE ceiling. |
| Loose | [`C496569`](https://jlcpcb.com/partdetail/C496569) | `BW4GFNX39-15B1` | 1 | `B2` | `FPC 39.6x14.5x0.20mm + IPX1` | Off-board compact wideband 4G LTE + GNSS adhesive FPC antenna w/ 120mm RG1.13 + IPEX-1/U.FL -> J3 — Live JLCPCB/LCSC loose assembly part (stk=3,276, $0.5878 @1+; 0 SMT feeder; kn-039084 v5 s3.3, closes P1-RF-07/ME-08/ME-10). West-wall L-recess Y=[11.60..51.70] (0mm CAM1 occlusion); 824-2700MHz 24-56% eff + GNSS L1 VSWR~2.0 (B12/B13 fallback). |
| DNP | [`C1552`](https://jlcpcb.com/partdetail/C1552) | `0402CG1R5C500NT` | 4 | `C53 C54 C100 C101` | `0402` | DNP 1.5 pF +/-0.25pF 50V C0G 0402 RF pi-match VNA tuning shunt placeholders: C53/54 U3 LTE, C100/101 ANT2 W3008 |
| DNP | [`C1555`](https://jlcpcb.com/partdetail/C1555) | `0402CG220J500NT` | 2 | `C74 C75` | `0402` | DNP 22 pF 50V C0G 0402 external load-cap placeholders on Y3 32.768 kHz GNSS RTC crystal (C74/C75) |
| DNP | [`C77131`](https://jlcpcb.com/partdetail/C77131) | `NCP15XH103F03RC` | 1 | `R7` | `0402` | DNP 10 kOhm B=3380K 0402 onboard fallback NTC thermistor on U5.1 BQ_TS (R7) |
| DNP | [`C25744`](https://jlcpcb.com/partdetail/C25744) | `0402WGF1002TCE` | 1 | `R67` | `0402` | DNP 10 kOhm +/-1% 0402 GNSS_RST_N external pull-up placeholder to +3V3_GNSS (R67) |
| DNP | [`C25741`](https://jlcpcb.com/partdetail/C25741) | `0402WGF1003TCE` | 1 | `R83` | `0402` | DNP 100 kOhm +/-1% 0402 EG800Q-NA EG_STATUS pull-up placeholder to +1V8_CELL (R83) |
| DNP | [`C17168`](https://jlcpcb.com/partdetail/C17168) | `0402WGF0000TCE` | 1 | `R_ISO4` | `0402` | DNP 0 Ohm 0402 +3V3 -> U1_VDD_SPI direct bypass jumper placeholder for U_PSRAM1 (R_ISO4) |

## 3. Off-Board Electronics Modules (`DISP1`, `TP1`, `CAM1`, `BT1`)

| RefDes | Qty | Module / MPN | Package / Interface | Description | US Vendor & Alternates |
|---|---:|---|---|---|---|
| `DISP1` | 1 | Waveshare `DO0180FMST08` (`ESP32-S3-Touch-AMOLED-1.8` harvest) | `33.60×41.20×2.67 mm` (34P `0.4 mm` B2B `AXE634124`) | `1.78"` `368×448` QSPI AMOLED + `2.5D` cover glass + integrated CapTouch (mates dual-compatible `J4` `C49451423`/`C6863072`; run 30s DMM `J4_CHIRALITY` check before Wave 2 fab) | [Amazon US `B0DSVK5576`](https://www.amazon.com/dp/B0DSVK5576) · [Waveshare Direct](https://www.waveshare.com/esp32-s3-touch-amoled-1.8.htm) |
| `TP1` | 1 | `FT3168` / `CST820` (integrated in `DISP1`) | Module-integrated (on 34P B2B) | Capacitive touch controller integrated inside `DISP1` (`FT3168` `0x38` V1 / `CST820` `0x15` V2 on `U25 Ch2`) | Integrated inside `DISP1` (`$0` extra) |
| `CAM1` | 1 | `OV5640-FF` 24P `0.5 mm` DVP Flex (`Adafruit 5673`) | `8.5×8.5×5.10 mm` + 24P `0.5 mm` FPC | Rear 24-pin `0.5 mm` `5 MP` FF DVP camera flex (bottom-contact `J6` `C2856821` `k->25-k`; Rev A.1 `2.80 V` `AVDD+DOVDD` via `U21` `TLV75728PDBVR` + `1.50 V` `DVDD` via `U27` `TLV75515PDBVR`) | [Adafruit `5673`](https://www.adafruit.com/product/5673) · [Amazon US `B0GJHXR8GJ`](https://www.amazon.com/dp/B0GJHXR8GJ) |
| `BT1` | 1 | `SparkFun PRT-13851` / `Data Power DTP502535` `3.7 V` `400 mAh` PCM LiPo | Pouch `5.2×25.5×37.0 mm` max + `JST ACHR-03V-S` 3P plug (`25 mm` 28 AWG) | Stacked Tier-3 `3.7 V` `400 mAh` LiPo w/ `DW01+`/`8205` PCM + pouch-taped `RT1` (`C5439719` `10 kΩ` NTC) mating `J_BT1` (`BM03B-ACHSS-GAN-ETF(LF)(SN)` `C5118705`: `Pin 1 = GND Black (-)`, `Pin 2 = BQ_TS (RT1 NTC)`, `Pin 3 = +VBAT Red (+)`); charged at `270 mA` typ / `298 mA` max (`≤ 0.75C`, `USB500` + `U26 P1.1 CHG_CE` `43°C` guard) | [Mouser `474-PRT-13851`](https://www.mouser.com/ProductDetail/SparkFun/PRT-13851) (`stk=295`, `$8.17`) · Alt-1 `Renata ICP582930PR-01` `450 mAh` (IEC 62133-2, DigiKey `966-ICP582930PR-01-ND`) · Alt-2 `Adafruit 1578` `500 mAh` |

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
| `HW-04` | Thermal_Spacer | BT1 Under-Cell Dielectric Sheet | 1 | 0.07 mm (1-mil) Kapton PI film (25.5 x 37.0 mm) over U3 EG800Q-NA shield | Amazon B006ZFNB2I (1 in x 36 yd) / 3M 5413 B007Y7I9BE | 0.06 |
| `HW-05` | Foam_Retention | CAM1 Front Support Cushion | 1 | 4.88 mm compliant foam block (7.9 x 7.9 x 4.88 mm) behind DISP1 shield | Amazon B0BFQZ6HBL (5 mm high-density EVA) / Rogers Poron | 0.11 |
| `HW-06` | Acoustic_Foam | SPK1 Rear Acoustic Backing Pad | 1 | 0.45 mm Poron foam pad (14.2 x 7.2 x 0.45 mm) behind SPK1 | Amazon B0BRC2CX72 (DUROCK 0.5 mm Poron 120 pcs) | 0.05 |
| `HW-07` | Adhesive | DISP1 Perimeter Bonding Tape | 1 | 3M 467MP 2 mil double-sided PSA perimeter frame (1.2 mm wide) | Amazon B007Y7CU6E (3M 467MP 4 in x 5 yd) | 0.08 |
| `HW-08` | Adhesive | BT1 Reworkable Pull-Tab Battery Adhesive | 1 | Stretch-release battery adhesive strip (10 x 22 x 0.15 mm) | Amazon B0CWQM6SL7 (10 pcs stretch-release) | 0.06 |
| `HW-09` | Lanyard | Braided Wrist / Bag Charm Cord | 1 | Ø1.8 mm nylon charm lanyard + clasp (fits Ø2.2 mm tail lanyard bore) | Amazon B0GXWN8C3M (10 pcs) / SURPHY B0CMLSM2Q5 | 2.20 |
