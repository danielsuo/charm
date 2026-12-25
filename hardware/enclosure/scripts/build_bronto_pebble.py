#!/usr/bin/env python3
"""Build parametric OpenCASCADE B-Rep CAD for Charm Rev A.1c (Bronto Pebble — Slim Option B).

Authoritative contract: charm-rev-a1b-slim-b/v6 + Rev A.1c 8L PCB (main @ f44ca05).
  - Outer pebble core: EXACT 38.00 x 55.40 x 14.00 mm (X=[-0.20, 37.80], Y=[-0.20, 55.20],
    CORNER_R = 2.80 mm, REAR_WALL = 1.05 mm, INNER_Z = 12.95 mm, SPLIT_Z = PCB_Z_F = 4.17 mm,
    PCB_Z_B = 5.17 mm; front PCB_Z_F - DISP_SE_TOUCH_FPC.z2 = 1.350 mm gives +0.210 mm real B-Rep
    clearance to U34 SOT-363 and +0.160 mm col_B6 3-sigma RSS / +0.010 mm WC incl. 0.05+/-0.03 solder!).
  - Rev A.1c 8L JLC08101H-3313 PCB: 35.10 x 52.50 x 1.00 mm (X=[1.25, 36.35], Y=[1.25, 53.75],
    R = 1.00 mm corners), dropped into 0.270 mm/side + 0.270 mm 4-corner-relief pocket (1.18 mm
    straight / 1.035 mm 45-deg walls), clamped on 7 bare-perimeter rigid front datum shelves
    (Z=4.16) + 5 rear hold-downs (Z=5.19, ME-09; nw_north X=[14.35, 15.55] clears U12 by 0.35 mm).
  - Real 253-solid populated Rev A.1c PCB STEP (hardware/kicad/fab/charm-rev-a1.step) imported
    directly for fail-closed OpenCASCADE B-Rep boolean interference verification (0.000 mm^3).
  - ZERO NFC geometry (U11, J_NFC1, J_NFC2, L_NFC1 completely eliminated — closes ME-03).
  - Closes all Rev A mechanical audit findings (ME-01..ME-19) AND Rev A.1c Physical Audit P1/P2/P3 fixes:
      * P1-1 / ME-01: PCB pocket 0.270 mm/side + 0.270 mm at all 4 corners (R=1.27 concentric w/ PCB
        R=1.00), J1 through-port clears STEP J1_usbc by >=0.250 mm on all faces (0 thin blind wall),
        nw_north pulled to X<=15.55 (+0.350 mm clear of U12 body).
      * P2-3 / P2-M5: J1 USB-C (MC-109-C16-EP16) true J1_Z_CENTER = 5.15 mm (Z=[3.57, 6.73]) +
        12.80 x 7.30 x 0.50 mm USB-C overmold relief (floor Y=54.70 -> 0.550 mm standoff to
        C22374573 datasheet mouth Y=54.150, 0.850 mm main wall & 0.680 mm local PCB-Z flank wall;
        0.785 mm to shorter gen_3dmodels.py STEP box Y=53.915).
      * P2-4 / ME-02: SW3 (K3-1311S-F1 @ B.Cu (33.70, 30.85)) female-slotted captive ENC-10 slider cap
        with >=0.95 mm nub flanks, +/-2.00 mm track, +0.32/-Z & +0.70/+Z positive capture lips,
        +/-0.180 mm inner-track & +/-0.150 mm outer-slot Z clearance on BOTH -Z and +Z, integral
        support-free ENC-02 inboard guide rail (0.140 mm capture gap), and zero-force straight +Z
        split-line drop-in gate on ENC-02 closed positively by mating ENC-01 closure tongue.
      * P2-1 / ME-04 / Slim B: BT1 (EEMB LP402535-PCM 320 mAh nom / 300 mAh min, UL 1642 & UL/IEC
        62133-2 MH20555, 4.00 nom / 4.30 max / 4.73 mm EOL +10%, 25.5 x 36.0/37.0 mm) anchored to U3
        shield via HW-04 (0.13 mm Kapton + 3M 9448HK PSA) with 0.00 mm Z-foam above BT1 (+0.480 nom /
        +0.275 RSS / +0.030 mm linear WC free-air swell gap at 4.73 mm EOL!) + HW-05 2x0.50 mm stacked
        (=1.00 mm, 2-3 butt-joined B0BRC2CX72 segments) lateral west Poron strip (30.0-37.0% real
        B-Rep lateral compression!) + HW-05b 3x0.50 mm stacked (=1.50 mm) south overhang support pad
        under HW-04 over J8 (32.7% compressed in 1.01 mm void, 0.00 mm Z-stack penalty, lifts with BT1)
        + M1 (LD0832AA-0099F D8.0x3.25 mm coin LRA, 3.70 mm w/ PSA+foam) in raised D8.30 mm ID rear-lid
        cradle at (32.275, 23.50).
      * P2-2 / ME-05: DISP1 (DO0180FMST08) flush 1.55 mm CG+PSA seat, >=0.85 mm front bezel ledges,
        PCB_Z_F=4.17 mm gives +0.210 mm real B-Rep gap to U34 & +0.160 RSS / +0.010 WC on col_B6 w/ solder.
      * ME-06 / P3-2: CAM1 (OV5640-FF @ (6.55, 6.55)) flush behind HW-03 quartz at Z=[13.00..14.00] +
        ENC-06 stepped square-to-round positive retention flange + turret raised to Z>=8.00 (+0.15 mm
        clear of SPK1 Z=7.85, fixing P3-2) + 5.2x5.2 mm HW-07 4.76 mm Poron cushion (12.4% deflection).
      * ME-07/ME-08: 4x M1.6x6.0 mm 18-8 SS Phillips No. 0 pan-head screws (McMaster 92000A004) into
        M1.6x3.0xOD2.5 mm brass heat-set inserts (McMaster 92120A150) with 1.090 mm pilot boss wall
        (0.93 mm post-stake), 3.00 mm (1.88D) engagement, 0.60 mm bottoming margin, 1.15 mm floor.
      * ME-10: B2 (BW4GFNX39-15B1 C496569 39.6x14.5x0.20 mm) in straight unbent 40.10 mm west-wall +
        rear-lid lip recess (0.93 mm west wall, 0.83 mm rear wall, disjoint from CAM1 & belly inlay) +
        dedicated east/SE coax stowage channel with 3x integral guide clips.
      * ME-11/ME-12 / P3-8: SPK1 (HDK-150808ZA-8P @ (19.30, 7.55)) acoustic chimney at Z=8.55 mm
        (0.70 mm compressed = 30.0% on 2x 0.50 mm stacked = 1.00 mm B0BRC2CX72 Poron, 0.80 mm land) +
        15x D1.20 mm grille holes; MK1 (ICS-43434 @ (12.62, 3.30), port (12.62, 2.59)) sealed D0.80 mm
        north-wall L-tunnel + 1x 0.50 mm B0BRC2CX72 Poron coupler ring (D2.70/D0.84, south flat Y=3.48
        giving 0.47 mm south web, 24.0% compressed into 0.38 mm gap Z=[5.17..5.55]).
      * ME-13..ME-19: 0.24 mm (2x0.12 mm layer) flush cosmetic inlays (>=0.81 mm rear backing),
        captive SW1/2/4 caps, >=1.50 mm lanyard wall, 4x shear dowels, J_BT1+RT1 bay, J8 90-deg swing.

Outputs:
  - cad/stl/*.stl (10 watertight 2-manifold printable parts)
  - cad/charm_bronto_pebble_dfm.step (multi-solid printable enclosure STEP)
  - cad/charm_bronto_pebble_assembly.step (full assembly incl. real charm-rev-a1.step + internals)
  - cad/charm_bronto_pebble_assembly.glb (colored 3D assembly mesh)
  - cad/assembly_manifest.json (complete dimensions, real STEP collision audit, Z-stackup, DFM)
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import re
import sys

import build123d as bd
import numpy as np
import trimesh

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
ENC_DIR = SCRIPT_DIR.parent
REPO_DIR = ENC_DIR.parents[1]
KICAD_PCB_PATH = REPO_DIR / "hardware" / "kicad" / "charm.kicad_pcb"
PCB_STEP_PATH = REPO_DIR / "hardware" / "kicad" / "fab" / "charm-rev-a1.step"
CAD_DIR = ENC_DIR / "cad"
STL_DIR = CAD_DIR / "stl"
STL_DIR.mkdir(parents=True, exist_ok=True)

WAVE2_BASE_COMMIT = "f44ca05"
CONTRACT_SCHEMA = "charm-rev-a1b-slim-b/v6"

# ---------------------------------------------------------------------------
# 1. Frozen Rev A.1c Slim Option B Envelope & Z-Stackup Constants (mm)
# ---------------------------------------------------------------------------
CORE_X1, CORE_Y1 = -0.20, -0.20
CORE_X2, CORE_Y2 = 37.80, 55.20
CORE_W = round(CORE_X2 - CORE_X1, 4)      # 38.00 mm (+0.20 mm/side symmetric for >=0.25 mm PCB pocket & >=1.00 mm walls)
CORE_H = round(CORE_Y2 - CORE_Y1, 4)      # 55.40 mm (+0.20 mm/side symmetric)
OUTER_Z = 14.00
INNER_Z = 12.95
REAR_WALL = round(OUTER_Z - INNER_Z, 4)   # 1.05 mm solid (>=1.00 mm; 0.81 mm behind 0.24 mm inlays, 0.83 mm behind B2)
INLAY_DEPTH = 0.24                        # Exact 2 x 0.12 mm FDM layers (leaves 0.81 mm backing)
SPLIT_Z = 4.17                            # Front bezel [0.00..4.17] / Rear cup [4.17..14.00]
CORNER_R = 2.80

CAV_X1, CAV_Y1, CAV_X2, CAV_Y2 = 0.98, 0.98, 36.62, 54.02  # 1.18 mm structural walls; 0.270 mm/side PCB clearance!
CAV_MAIN_Y2 = 53.85        # Above/below PCB-Z, keeps 0.850 mm solid wall behind J1 overmold relief (Y=54.70)!
CAV_CORNER_R = 1.62        # Concentric w/ CORNER_R=2.80 -> exact 1.180 mm 45-deg main corner wall!
CAV_PCB_CORNER_R = 1.27    # Concentric w/ PCB R=1.00 @ (2.25,2.25) -> 0.270 mm corner clear & 1.035 mm 45-deg wall!

PCB_Z_F = 4.17         # F.Mask / F.Cu nominal front datum (4.17 - 2.82 = 1.350 mm -> 0.210 mm real B-Rep clear to U34 & col_B6 +0.010 WC incl. solder!)
PCB_Z_B = 5.17         # B.Mask / B.Cu nominal rear datum (1.0000 mm 8L JLC08101H-3313; rear_budget=7.78 -> col_A4 +0.480 nom/+0.275 RSS/+0.030 WC!)
PCB_Z_MID = 0.5 * (PCB_Z_F + PCB_Z_B)     # 4.670 mm
PCB_CORNER_R = 1.00

# DISP1 Waveshare DO0180FMST08 primary B-Rep envelopes
DISP_CG = (2.00, 5.10, 35.60, 46.30, 0.00, 1.50)
DISP_SHIELD = (3.49, 6.73, 34.10, 44.75, 1.50, 2.52)
DISP_REAR_FILM = (5.00, 10.91, 32.60, 45.12, 2.52, 2.67)
DISP_SE_TOUCH_FPC = (25.44, 30.82, 32.16, 44.95, 2.67, 2.82)
DISP_EAST_FPC_BOSS = (21.10, 18.10, 30.87, 30.82, 2.67, 3.67)
DISP_EAST_FPC_KEEPOUT = (20.60, 17.60, 31.37, 31.32)
DISP_SE_FT3168_BOSS = (26.00, 35.60, 31.00, 40.60, 2.67, 3.42)
DISP_SE_FT3168_KEEPOUT = (25.50, 35.10, 31.50, 41.10)

# J1 Hanbo MC-109-C16-EP16 (C22374573) primary datasheet datum: 1.60 mm sunken below B.Cu (5.17),
# 1.56 mm above B.Cu -> Z = [3.57, 6.73], center Z = 5.15 mm (closes ME-01 + P2-3 + P2-M5 + Rev A.1d +/-0.15 mm WC shift).
J1_SHELL_W = 8.94
J1_SHELL_H = 3.16
J1_SHELL_L = 6.50
J1_Z_CENTER = 5.15
J1_Z_SPAN = (round(PCB_Z_B - 1.60, 3), round(PCB_Z_B + 1.56, 3))  # (3.57, 6.73)
J1_APERTURE_WH = (9.64, 3.86)  # +0.350 mm/side nom; >= +0.100 mm clear even under WC 9.04x3.36 J1 + +/-0.15 mm PCB/shell shift!
J1_OVERMOLD_WH = (12.80, 7.30)  # Z=[1.500..8.800]: clears bulky 12.60x7.20 overmold [1.55..8.75] w/ 0.00 mm ENC-11 sliver nick!
J1_OVERMOLD_DEPTH = 0.50   # Y=[54.70, 55.20]: 0.850 mm main wall (0.680 mm local PCB-Z flank wall) & 0.550 mm standoff to C22374573 mouth (54.150)!

# East-edge switches (SW1/SW2/SW4 EVQP7C01P, SW3 K3-1311S-F1)
SW_TACT_Z = 5.86           # Rev A.1c STEP stem Z=[5.44, 6.29] (center 5.865)
SW3_Z = 5.89               # Rev A.1c STEP knob Z=[5.39, 6.39] (center 5.890)
SW3_TRAVEL_NOM = 1.50
SW3_TRAVEL_WC = 1.70

# ANT2 PulseLarsen W3008 8L copper keepout & RF metal-fastener standoff
ANT2_KEEPOUT = (30.35, 1.25, 34.35, 5.50)
ANT2_METAL_MIN_CLEAR_MM = 8.00
B2_METAL_MIN_CLEAR_MM = 5.00

# B2 BW4GFNX39-15B1 (C496569, 39.6 x 14.5 x 0.20 mm) straight unbent west-wall + lid-lip recess
# Slim B (INNER_Z=12.95): vertical leg Z=[4.25..13.15] (8.90 mm) + rear-lid lip X=[0.95..6.55] (5.60 mm) = 14.50 mm unfolded!
B2_WEST_RECESS = (0.73, 11.60, 0.98, 51.70, SPLIT_Z, INNER_Z)            # 0.93 mm >= 0.90 mm west wall behind B2; open cleanly to SPLIT_Z (0 foil sliver!)
B2_LID_LIP_RECESS = (0.73, 11.60, 6.70, 51.70, INNER_Z, INNER_Z + 0.22)  # 0.83 mm >= 0.80 mm rear wall floor

# BT1 EEMB LP402535-PCM (320 mAh nom / 300 mAh min, UL 1642 & UL/IEC 62133-2 MH20555 + UN38.3):
#   4.00 mm nom / 4.30 mm max fresh / 4.40 mm EOL +10% nom / 4.73 mm EOL +10% max; W_max=25.5, L_max=36.0 (37.0 w/ PCM)
#   Anchored flat to U3 shield via HW-04 (0.114 mm = 1-mil 0.064 mm Kapton B006ZFNB2I + 2-mil 0.050 mm 3M 467MP B007Y7CU6E)
#   with 0.00 mm Z-foam above BT1!
#   P2-1: HW-05 2x0.50 mm stacked (=1.00 mm) B0BRC2CX72 west strip in 0.63-0.70 mm gap -> 30.0-37.0% real lateral compression,
#   plus HW-05b 3x0.50 mm stacked (=1.50 mm) south overhang support pad under HW-04 over J8 (32.7% in 1.01 mm void)!
BT1_BAY_INNER_XY = (0.98, 12.55, 27.15, 50.05)   # B2 east=0.95..rib east=27.15 (26.20 mm span); 0.80 mm C-frame ribs
BT1_RIB_WALL = 0.80
HW04_THICKNESS_MM = 0.114                        # 0.064 mm 1-mil Kapton (B006ZFNB2I) + 0.050 mm 3M 467MP (B007Y7CU6E) < 0.160 WC
BT1_Z_FLOOR = 7.75                               # U3 7.61 + HW-04 0.114 mm Kapton+3M 467MP UL94 V-0 barrier (+0.026 mm B-Rep eps)
BT1_BOX_LP402535_NOM = (1.58, 12.80, 27.08, 49.80, BT1_Z_FLOOR, BT1_Z_FLOOR + 4.00)     # 25.5x37.0x4.00 nom
BT1_BOX_LP402535_MAX = (1.58, 12.80, 27.08, 49.80, BT1_Z_FLOOR, BT1_Z_FLOOR + 4.30)     # 25.5x37.0x4.30 fresh max
BT1_BOX_LP402535_EOL_NOM = (1.58, 12.80, 27.08, 49.80, BT1_Z_FLOOR, BT1_Z_FLOOR + 4.40) # +10% EOL nom (4.40)
BT1_BOX_LP402535_EOL_MAX = (1.58, 12.80, 27.08, 49.80, BT1_Z_FLOOR, BT1_Z_FLOOR + 4.73) # +10% EOL max (4.73 -> Z=12.48, +0.47 mm to INNER_Z=12.95!)

# M1 LEADER LD0832AA-0099F (C2682305, D8.0 x 3.25 mm can, 3.70 mm w/ PSA+foam, 270 deg UV tab)
M1_CRADLE_XY = (32.275, 23.50)
M1_CRADLE_ID = 8.30
M1_CRADLE_Z = (11.55, INNER_Z)
M1_BODY_Z = (9.25, INNER_Z - 0.02)
M1_UV_TAB_DEG = 270

# 4x M1.6x6.0 mm 18-8 SS Pan Head Phillips (No. 0) screws (McMaster 92000A004, HD=3.20, HH=1.40) +
# M1.6x3.0 mm brass heat-set inserts (McMaster 92120A150, max hole D2.20 mm -> pilot D2.18 mm):
#   - 1.090 mm pilot annular wall (0.93 mm post-stake around OD2.50), 0.870 mm outer / 0.900 mm inner 360-deg dowel wall
#   - 1.40 mm counterbore outer/inner wall (D3.60 mm cbore clears 3.20 mm head + No. 0 Phillips driver)
#   - 1.15 mm solid blind front floor (2.60 - 1.45), 0.60 mm blind bottoming margin (3.20 - 2.60 >= 0.50 mm!)
#   - 3.00 mm (1.88D) full brass thread engagement (6.20 - 3.20 >= 3.00 mm!), >=9.95 mm to ANT2, >=10.3 mm to B2.
FASTENER_SPECS = [
    ("m16_s1_nw_crest",   6.80,  -2.25),
    ("m16_s2_s_tail",    17.50,  57.25),
    ("m16_s3_n_dorsal",  19.60,  -2.25),
    ("m16_s4_e_flank",   39.85,  41.20),
]
M16_BOSS_OUTER_R = 3.20   # Concentric half-width -> 3.20 - 2.33 = 0.87 mm (>=0.80) 360-deg dowel wall
M16_TAB_R = 2.18          # D4.36 mm ENC-01 boss column -> 1.090 mm pilot / 0.930 mm post-stake wall
M16_SOCK_R = 2.33         # +0.15 mm radial slip in ENC-02 (4x precision shear/alignment dowels; >=0.87 mm wall)
M16_INSERT_BORE_R = 1.09  # D2.18 mm (44 Ga., <= 2.20 mm max) pilot bore for McMaster 92120A150 M1.6x3.0 brass insert
M16_INSERT_OD_R = 1.25    # OD 2.50 mm nominal brass insert outer radius (for RF clearance math)
M16_CLEAR_R = 0.925       # D1.85 mm screw clearance bore in ENC-02
M16_CBORE_R = 1.80        # D3.60 mm pan-head counterbore (+0.20 mm radial over D3.20 head; 1.40 mm wall >= 1.00 mm)
M16_BOSS_Z = (1.55, 14.00)  # Flush to ENC-01 Z=1.55 bed plane & ENC-02 Z=14.00 bed plane (0.00 mm^2 boss overhang!)
M16_TAB_Z_TOP = 6.20      # Tall dowel column housing full 3.00 mm brass insert (Z=[3.20, 6.20])
M16_BORE_Z_BOT = 2.60     # 1.05 mm solid blind front floor (2.60 - 1.55); 0.60 mm bottoming margin to Z=3.20!
M16_INSERT_Z = (3.20, 6.20)  # 3.00 mm brass insert length (McMaster 92120A150)
M16_CBORE_Z = 9.20        # Shank Z=[3.20, 9.20] = 6.00 mm -> 3.00 mm (1.88D) full brass thread engagement!
M16_SHANK_LEN = 6.00
M16_HEAD_R = 1.60         # McMaster 92000A004 HD = 3.20 mm max
M16_HEAD_H = 1.40         # McMaster 92000A004 HH = 1.40 mm max (Z=[9.22, 10.62], recessed 3.38 mm below 14.00)

# Bare-perimeter rigid PCB datum shelves (fail-closed >=0.25 mm clear of ALL live charm.kicad_pcb pads
# AND >=0.25 mm clear of nearby F.Cu/B.Cu component bodies incl. U12 @ X=15.90; closes ME-09 + P1-1)
PCB_SHELF_MIN_PAD_CLEAR_MM = 0.25
FRONT_PCB_DATUM_SHELVES = [
    ("nw_north", 14.35,  0.95, 15.55,  1.75, 1.65),
    ("ne_north", 34.75,  0.95, 36.05,  2.00, 1.65),
    ("w_upper",   0.95, 17.00,  2.05, 20.50, 1.65),
    ("w_lower",   0.95, 35.00,  2.05, 38.50, 1.65),
    ("e_lower",  35.60, 38.20, 36.65, 43.75, 1.65),
    ("sw_south",  0.95, 52.10,  2.20, 54.05, 1.55),
    ("s_mid",    14.20, 52.50, 15.30, 54.05, 1.55),
]
REAR_PCB_HOLDDOWNS = [
    ("nw_north", 14.35,  0.95, 15.55,  1.75),
    ("ne_north", 34.75,  0.95, 36.05,  2.00),
    ("e_lower",  35.60, 38.20, 36.65, 43.75),
    ("sw_south",  0.95, 52.10,  2.20, 54.05),
    ("s_mid",    14.28, 52.50, 15.30, 54.05),  # 1.02 mm solid X; 0.300 mm >= 0.25 mm clear of J8 SIM tray east edge X=13.98!
]

# Rear cosmetic belly inlay (clipped X=[7.80, 14.20], +1.10 mm disjoint from Slim B B2 lip X<=6.70)
BELLY_CLIP_XY = (7.80, 16.50, 14.20, 46.50)
DORSAL_SPOTS = [
    (28.80, 21.80, 2.30, 1.75, -24.0),
    (24.00, 26.80, 1.55, 1.25,  14.0),
    (30.40, 32.00, 2.65, 2.05,  18.0),
    (25.20, 38.60, 1.95, 1.50, -18.0),
    (31.20, 43.20, 1.35, 1.10,   8.0),
]

# Rear SPK1 15-hole (3x5) post-fuse acoustic micro-grille: D1.20 mm, 2.05x2.00 mm pitch (>=0.80 mm web)
SPK1_GRILLE_HOLE_R = 0.60
SPK1_GRILLE_DX = (-4.10, -2.05, 0.00, 2.05, 4.10)
SPK1_GRILLE_DY = (-2.00, 0.00, 2.00)

# MK1 sealed north-wall L-tunnel parameters (P1-M1 + P3-8: D0.80 mm CAD bore -> targets D0.63-0.75 mm printed bore on
# 0.4 mm FDM nozzle, 1:1 aligned to D0.80 mm PCB NPTH @ (12.62, 2.59)).
# Boss extends Z=[5.55, INNER_Z] (prints support-free from rear lid!) w/ 0.85 mm solid floor [5.55..6.40].
MK1_DUCT_R = 0.40
MK1_DUCT_Z = 6.80

# Colors (RGBA 0..255) for GLB and renders
PALETTE = {
    "terracotta": (222, 112, 54, 255),
    "cream":      (245, 203, 160, 255),
    "sienna":     (166, 72, 29, 255),
    "obsidian":   (24, 24, 28, 255),
    "pcb_green":  (34, 98, 68, 255),
    "ic_dark":    (46, 48, 54, 255),
    "shield":     (178, 184, 192, 255),
    "brass":      (212, 172, 64, 255),
    "copper_fpc": (205, 125, 42, 255),
    "lipo_foil":  (192, 196, 206, 255),
    "coax_grey":  (72, 76, 86, 255),
    "wire_red":   (208, 42, 42, 255),
    "wire_blk":   (30, 32, 36, 255),
    "wire_yel":   (224, 186, 38, 255),
    "poron":      (62, 66, 74, 255),
    "kapton":     (224, 152, 36, 200),
    "glass":      (180, 210, 225, 120),
    "sim_swing":  (80, 185, 220, 110),
    "steel":      (190, 195, 205, 255),
}


# ---------------------------------------------------------------------------
# 2. Live charm.kicad_pcb Single-Source-of-Truth Parser & Real STEP Loader
# ---------------------------------------------------------------------------
def load_kicad_pcb_datums(pcb_path: pathlib.Path = KICAD_PCB_PATH) -> dict:
    """Parse exact board outline, stackup, NPTHs, and footprint datums live from charm.kicad_pcb."""
    txt = pcb_path.read_text()

    # Forbidden NFC artifacts (ME-03 guard)
    forbidden_nfc_refs = {"U11", "J_NFC1", "J_NFC2", "L_NFC1", "C67", "C97"}
    found_nfc = []

    footprints: dict[str, dict] = {}
    all_pads: list[dict] = []
    m1_pads: list[tuple[float, float]] = []
    mk1_port_xy: tuple[float, float] | None = None
    pad_re = re.compile(
        r'\(pad "([^"]*)" (\w+) \w+\s*\n\s*\(at ([0-9.\-]+) ([0-9.\-]+)(?: ([0-9.\-]+))?\)\s*\n\s*\(size ([0-9.]+) ([0-9.]+)\).*?\(layers ([^)]+)\)',
        re.S,
    )

    for blk in txt.split("\n\t(footprint ")[1:]:
        rm = re.search(r'\(property "Reference" "([^"]+)"', blk)
        am = re.search(r'\n\t\t\(at ([0-9.\-]+) ([0-9.\-]+)(?: ([0-9.\-]+))?\)', blk)
        lm = re.search(r'\n\t\t\(layer "([^"]+)"\)', blk)
        if not (rm and am and lm):
            continue
        ref = rm.group(1)
        x, y = float(am.group(1)), float(am.group(2))
        rot = float(am.group(3)) if am.group(3) else 0.0
        layer = lm.group(1)
        fp_name = blk.splitlines()[0].strip().strip('"')
        if ref in forbidden_nfc_refs or "NFC" in ref.upper():
            found_nfc.append(ref)
        footprints[ref] = {"x": x, "y": y, "rot": rot, "layer": layer, "footprint": fp_name}

        # Parse every live copper/thru-hole pad AABB in board coordinates (closes R1 P1-4 pad-clearance gate)
        # Note: in KiCad 8/9, footprint-local +X/+Y with `layer "B.Cu"` and `(at x y rot)` maps via
        # `pcbnew` as: rad = radians(rot); gx = x + px*cos(rad) + py*sin(rad); gy = y - px*sin(rad) + py*cos(rad)
        # (KiCad already flips local Y in B.Cu footprint definitions), and pad angle `pa` is global board-space!
        rad_fp = math.radians(rot)
        ca_fp, sa_fp = math.cos(rad_fp), math.sin(rad_fp)
        for pblk in blk.split("\n\t\t(pad ")[1:]:
            pblk = "(pad " + pblk.split("\n\t\t)", 1)[0] + ")"
            pm = pad_re.search(pblk)
            if not pm:
                continue
            pnum, ptype = pm.group(1), pm.group(2)
            px, py = float(pm.group(3)), float(pm.group(4))
            pa = float(pm.group(5)) if pm.group(5) else 0.0
            sx, sy = float(pm.group(6)), float(pm.group(7))
            lstr = pm.group(8)
            has_f = ('"F.Cu"' in lstr) or ('"*.Cu"' in lstr)
            has_b = ('"B.Cu"' in lstr) or ('"*.Cu"' in lstr)
            if not (has_f or has_b):
                continue
            gx = x + px * ca_fp + py * sa_fp
            gy = y - px * sa_fp + py * ca_fp
            pr = math.radians(pa)
            cpa, spa = abs(math.cos(pr)), abs(math.sin(pr))
            hx = 0.5 * (sx * cpa + sy * spa)
            hy = 0.5 * (sx * spa + sy * cpa)
            all_pads.append({
                "id": f"{ref}.{pnum}",
                "ref": ref,
                "ptype": ptype,
                "has_f": has_f,
                "has_b": has_b,
                "bbox": (round(gx - hx, 4), round(gy - hy, 4), round(gx + hx, 4), round(gy + hy, 4)),
            })

        if ref == "M1":
            for pm in re.finditer(r'\(pad "([12])" smd \w+\s+\(at ([0-9.\-]+) ([0-9.\-]+)', blk):
                # KiCad stores global board-space pad rotation but local (px, py) in footprint frame:
                # for rot=180 on B.Cu (X mirrored + 180 deg): gx = x + px, gy = y - py
                px, py = float(pm.group(2)), float(pm.group(3))
                rad = math.radians(rot)
                ca, sa = math.cos(rad), math.sin(rad)
                mx = -px
                gx = round(x + mx * ca + py * sa, 3)
                gy = round(y - mx * sa + py * ca, 3)
                m1_pads.append((int(pm.group(1)), gx, gy))
            m1_pads.sort()

        if ref == "MK1":
            pm = re.search(r'\(pad "" np_thru_hole circle\s+\(at ([0-9.\-]+) ([0-9.\-]+)', blk)
            if pm:
                px, py = float(pm.group(1)), float(pm.group(2))
                rad = math.radians(rot)
                ca, sa = math.cos(rad), math.sin(rad)
                gx = round(x + px * ca + py * sa, 3)
                gy = round(y - px * sa + py * ca, 3)
                mk1_port_xy = (gx, gy)

    if found_nfc:
        raise RuntimeError(f"Forbidden NFC footprints present in {pcb_path}: {found_nfc}")
    if re.search(r'\(net \d+ "NFC_', txt):
        raise RuntimeError(f"Forbidden NFC_* nets present in {pcb_path}")

    # Stackup thickness sum (exact 1.0000 mm 8L JLC08101H-3313)
    sm = re.search(r"\(stackup\b.*?\n\t\t\)", txt, re.S)
    if not sm:
        raise RuntimeError("Missing (stackup ...) in charm.kicad_pcb")
    stackup_mm = round(sum(float(v) for v in re.findall(r"\(thickness\s+([0-9.]+)\)", sm.group(0))), 4)

    # Edge.Cuts bounding box + CAM1 internal cutout + J1 SE notch (per top-level gr_* block)
    ec_pts: list[tuple[float, float]] = []
    for gm in re.finditer(r"\n\t\(gr_(?:line|arc|rect)\b.*?\n\t\)", txt, re.S):
        gblk = gm.group(0)
        if '(layer "Edge.Cuts")' not in gblk:
            continue
        for tag in ("start", "mid", "end"):
            cm = re.search(rf"\({tag} ([0-9.\-]+) ([0-9.\-]+)\)", gblk)
            if cm:
                ec_pts.append((float(cm.group(1)), float(cm.group(2))))
    if not ec_pts:
        raise RuntimeError("Failed to parse Edge.Cuts from charm.kicad_pcb")

    xs = [p[0] for p in ec_pts]
    ys = [p[1] for p in ec_pts]
    pcb_bbox = (round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3))

    # CAM1 cutout rectangle on Edge.Cuts (upper-left [2.05..11.05, 2.05..11.05])
    cam_pts = [(x, y) for (x, y) in ec_pts if 1.8 < x < 11.5 and 1.8 < y < 11.5]
    cam_cutout = (
        round(min(p[0] for p in cam_pts), 3),
        round(min(p[1] for p in cam_pts), 3),
        round(max(p[0] for p in cam_pts), 3),
        round(max(p[1] for p in cam_pts), 3),
    )
    cam_center = (
        round(0.5 * (cam_cutout[0] + cam_cutout[2]), 3),
        round(0.5 * (cam_cutout[1] + cam_cutout[3]), 3),
    )

    # J1 south-east mid-mount notch on Edge.Cuts
    j1_pts = [(x, y) for (x, y) in ec_pts if 24.0 < x < 35.0 and 46.5 < y < 53.6]
    j1_notch = (
        round(min(p[0] for p in j1_pts), 3),
        round(min(p[1] for p in j1_pts), 3),
        round(max(p[0] for p in j1_pts), 3),
        pcb_bbox[3],
    )

    # Fallback MK1 port from board-level NPTH if not matched above
    if mk1_port_xy is None:
        mk1 = footprints["MK1"]
        mk1_port_xy = (round(mk1["x"], 3), round(mk1["y"] - 0.71, 3))

    return {
        "pcb_path": str(pcb_path.relative_to(REPO_DIR)),
        "pcb_sha256": hashlib.sha256(pcb_path.read_bytes()).hexdigest(),
        "pcb_bbox_xy": pcb_bbox,
        "pcb_size_mm": [
            round(pcb_bbox[2] - pcb_bbox[0], 3),
            round(pcb_bbox[3] - pcb_bbox[1], 3),
            stackup_mm,
        ],
        "pcb_corner_r_mm": PCB_CORNER_R,
        "cam1_cutout_xy": cam_cutout,
        "cam1_center_xy": cam_center,
        "j1_notch_xy": j1_notch,
        "mk1_port_xy": mk1_port_xy,
        "m1_wire_pads_xy": [(gx, gy) for (_, gx, gy) in m1_pads],
        "footprints": footprints,
        "all_pads": all_pads,
        "nfc_footprint_count": 0,
        "nfc_net_count": 0,
    }


def load_wave2_pcb_step(step_path: pathlib.Path = PCB_STEP_PATH) -> dict:
    """Import real 253-solid Rev A.1b STEP and transform into enclosure frame (F.Mask=4.00, B.Mask=5.00)."""
    raw_bytes = step_path.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    comp = bd.import_step(str(step_path))
    raw_solids = list(comp.solids())
    if len(raw_solids) < 240:
        raise RuntimeError(f"Expected >=240 solids in {step_path.name}, got {len(raw_solids)}")

    # Identify PCB substrate (largest volume solid) and compute exact stackup midpoint shift
    pcb_idx = max(range(len(raw_solids)), key=lambda i: raw_solids[i].volume)
    raw_pb = raw_solids[pcb_idx].bounding_box()
    raw_z_mid = 0.5 * (raw_pb.min.Z + raw_pb.max.Z)  # +0.4550 mm for [0.000, 0.910] core
    # rotate(Axis.X, 180) maps (x, y, z) -> (x, -y, -z); Rev A.1b STEP uses Y-up (-y_kicad),
    # so rotate(X, 180) restores +y_kicad and flips +Z (F.Cu) to -Z (front glass), then +z_shift
    # aligns PCB midpoint to PCB_Z_MID = 4.670 mm (exact F.Mask=4.1700, B.Mask=5.1700).
    z_shift = round(PCB_Z_MID + raw_z_mid, 4)

    loc = bd.Location((0.0, 0.0, z_shift))
    transformed: list[tuple[int, bd.Solid, bd.BoundBox]] = []
    for idx, s in enumerate(raw_solids):
        ts = s.rotate(bd.Axis.X, 180.0).move(loc)
        transformed.append((idx, ts, ts.bounding_box()))

    _, pcb_solid, pcb_bb = transformed[pcb_idx]
    comp_solids = [(i, s, b) for (i, s, b) in transformed if i != pcb_idx]
    fcu_solids = [(i, s, b) for (i, s, b) in comp_solids if b.min.Z < PCB_Z_F]
    bcu_solids = [(i, s, b) for (i, s, b) in comp_solids if b.max.Z > PCB_Z_B]

    # Locate key actuator/connector solids directly in the imported STEP
    def _find_box(pred, desc: str) -> dict:
        matches = [(i, b) for (i, _, b) in comp_solids if pred(b)]
        if not matches:
            raise RuntimeError(f"Could not locate {desc} in {step_path.name}")
        # Pick tightest/expected match
        i, b = matches[0]
        return {
            "solid_index": i,
            "x": [round(b.min.X, 3), round(b.max.X, 3)],
            "y": [round(b.min.Y, 3), round(b.max.Y, 3)],
            "z": [round(b.min.Z, 3), round(b.max.Z, 3)],
        }

    key_step_bboxes = {
        "pcb_substrate": {
            "solid_index": pcb_idx,
            "x": [round(pcb_bb.min.X, 3), round(pcb_bb.max.X, 3)],
            "y": [round(pcb_bb.min.Y, 3), round(pcb_bb.max.Y, 3)],
            "z": [round(pcb_bb.min.Z, 3), round(pcb_bb.max.Z, 3)],
            "volume_mm3": round(float(pcb_solid.volume), 2),
        },
        "SW3_knob": _find_box(lambda b: b.max.X > 36.40 and 29.5 < b.min.Y < 31.0, "SW3 knob"),
        "SW3_body": _find_box(lambda b: b.size.Y > 9.5 and b.min.X > 31.5 and b.max.Z > 6.0, "SW3 body"),
        "SW1_stem": _find_box(lambda b: b.max.X > 36.40 and 8.0 < b.min.Y < 9.5, "SW1 stem"),
        "SW2_stem": _find_box(lambda b: b.max.X > 36.40 and 14.0 < b.min.Y < 15.5, "SW2 stem"),
        "SW4_stem": _find_box(lambda b: b.max.X > 36.40 and 20.0 < b.min.Y < 21.5, "SW4 stem"),
        "J1_usbc":  _find_box(lambda b: b.max.Y > 53.5 and b.min.X > 24.0, "J1 USB-C"),
        "J4_b2b":   _find_box(lambda b: b.min.Z < 3.5 and b.size.X > 8.5 and 11.5 < b.min.Y < 13.0, "J4 B2B"),
        "J6_cam":   _find_box(lambda b: b.max.Z > 6.0 and b.size.X > 14.0 and 12.0 < b.min.Y < 13.5, "J6 ZIF"),
        "J8_sim":   _find_box(lambda b: b.max.Z > 6.0 and b.size.Y > 12.5 and b.min.X < 3.5, "J8 Nano-SIM"),
        "J_BT1":    _find_box(lambda b: b.max.Z > 6.0 and 15.5 < b.min.X < 17.0 and b.min.Y > 48.0, "J_BT1"),
        "J3_ufl":   _find_box(lambda b: b.max.Z > 6.0 and 28.5 < b.min.X < 29.5 and 7.5 < b.min.Y < 8.5, "J3 U.FL"),
        "U3_modem": _find_box(lambda b: b.max.Z > 7.2 and b.size.X > 15.0 and b.size.Y > 17.0, "U3 EG800Q"),
        "U5_chg":   _find_box(lambda b: b.min.Z < 3.5 and 14.5 < b.min.X < 15.5 and 44.5 < b.min.Y < 45.5, "U5 BQ24074"),
        "ANT2":     _find_box(lambda b: b.min.Z < 3.5 and 30.5 < b.min.X < 31.0 and b.min.Y < 2.0, "ANT2 W3008"),
        "MK1_mic":  _find_box(lambda b: b.min.Z < 3.5 and 11.0 < b.min.X < 11.6 and b.min.Y < 2.0, "MK1 ICS-43434"),
        "U34_iso":  _find_box(lambda b: b.min.Z < 3.5 and 29.0 < b.min.X < 29.8 and 32.4 < b.min.Y < 33.2, "U34 SOT-363"),
        "U12_lra":  _find_box(lambda b: b.min.Z < 3.5 and 15.7 < b.min.X < 16.2 and 1.5 < b.min.Y < 2.0, "U12 DRV2605L"),
    }

    return {
        "step_path": str(step_path.relative_to(REPO_DIR)),
        "step_sha256": sha256,
        "z_shift_mm": z_shift,
        "transform": f"rotate(Axis.X, 180.0) then translate((0, 0, {z_shift}))",
        "total_solids": len(transformed),
        "component_solids_count": len(comp_solids),
        "fcu_solids_count": len(fcu_solids),
        "bcu_solids_count": len(bcu_solids),
        "fcu_min_z_mm": round(min(b.min.Z for (_, _, b) in fcu_solids), 3),
        "bcu_max_z_mm": round(max(b.max.Z for (_, _, b) in bcu_solids), 3),
        "pcb_idx": pcb_idx,
        "pcb_solid": pcb_solid,
        "pcb_bb": pcb_bb,
        "all_solids": transformed,
        "comp_solids": comp_solids,
        "fcu_solids": fcu_solids,
        "bcu_solids": bcu_solids,
        "key_step_bboxes": key_step_bboxes,
    }


# ---------------------------------------------------------------------------
# 3. Fail-Closed Geometric & Boolean Helpers (Closes ME-04, ME-11, ME-12, ME-19)
# ---------------------------------------------------------------------------
def single_solid(shape, label: str) -> bd.Solid:
    """Assert `shape` contains strictly 1 connected valid solid (never drops disconnected islands)."""
    sols = list(shape.solids())
    if len(sols) != 1:
        vols = [round(float(s.volume), 4) for s in sols]
        raise RuntimeError(f"Topology failure on '{label}': expected 1 solid, got {len(sols)} (vols={vols})")
    sol = sols[0]
    if not sol.is_valid or float(sol.volume) <= 0.0:
        raise RuntimeError(f"Invalid/empty solid on '{label}' (vol={sol.volume})")
    return sol


def fuse_connected(base: bd.Solid, feat: bd.Solid, label: str, min_gain_mm3: float = 0.05) -> bd.Solid:
    """Fuse `feat` into `base`, asserting 1 connected solid and positive volume gain (no silent drop)."""
    v0 = float(base.volume)
    fused = single_solid(base.fuse(feat), f"fuse:{label}")
    gain = float(fused.volume) - v0
    if gain < min_gain_mm3:
        raise RuntimeError(f"Feature '{label}' added only {gain:.4f} mm^3 (< {min_gain_mm3}); check overlap")
    return fused


def cut_clean(base: bd.Solid, cutter: bd.Solid, label: str, require_cut: bool = False) -> bd.Solid:
    """Subtract `cutter` from `base`, asserting 1 connected solid and optional material removal."""
    v0 = float(base.volume)
    res = single_solid(base - cutter, f"cut:{label}")
    if require_cut and (v0 - float(res.volume)) < 1e-3:
        raise RuntimeError(f"Cut '{label}' removed 0 mm^3 from base")
    return res


def box_at(x1: float, y1: float, z1: float, x2: float, y2: float, z2: float) -> bd.Solid:
    assert x2 > x1 and y2 > y1 and z2 > z1, f"Degenerate box: {(x1,y1,z1,x2,y2,z2)}"
    return bd.Solid.make_box(x2 - x1, y2 - y1, z2 - z1).move(bd.Location((x1, y1, z1)))


def rounded_rect_prism(x1: float, y1: float, x2: float, y2: float, r: float, z1: float, z2: float) -> bd.Solid:
    w, h = x2 - x1, y2 - y1
    cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY.offset(z1)):
            with bd.Locations((cx, cy)):
                bd.RectangleRounded(w, h, r)
        bd.extrude(amount=z2 - z1)
    return single_solid(bp.part, "rounded_rect_prism")


def rounded_rect_prism_fdm(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    r: float,
    z1: float,
    z2: float,
    bot_chamfer: bool = True,
    top_chamfer: bool = True,
    dx: float = 0.80,
    dz: float = 0.85,
    shoulder_r: float = 0.45,
    bot_dx: float | None = None,
    bot_dz: float | None = None,
    bot_shoulder_r: float | None = None,
) -> bd.Solid:
    """FDM-native pebble prism: <=43.3-deg (dx/dz < 1) bottom/top chamfers blended into vertical walls
    with a tangential shoulder fillet so every bed-facing surface has strictly <45-deg overhang (0.00 mm^2)."""
    w, h = x2 - x1, y2 - y1
    cx, cy = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
    bdx = dx if bot_dx is None else bot_dx
    bdz = dz if bot_dz is None else bot_dz
    bsr = shoulder_r if bot_shoulder_r is None else bot_shoulder_r
    with bd.BuildPart() as bp:
        if bot_chamfer:
            with bd.BuildSketch(bd.Plane.XY.offset(z1)):
                with bd.Locations((cx, cy)):
                    bd.RectangleRounded(w - 2.0 * bdx, h - 2.0 * bdx, max(0.20, r - bdx))
            with bd.BuildSketch(bd.Plane.XY.offset(z1 + bdz)):
                with bd.Locations((cx, cy)):
                    bd.RectangleRounded(w, h, r)
            bd.loft(ruled=True)
        z_mid1 = z1 + bdz if bot_chamfer else z1
        z_mid2 = z2 - dz if top_chamfer else z2
        with bd.BuildSketch(bd.Plane.XY.offset(z_mid1)):
            with bd.Locations((cx, cy)):
                bd.RectangleRounded(w, h, r)
        bd.extrude(amount=z_mid2 - z_mid1)
        if top_chamfer:
            with bd.BuildSketch(bd.Plane.XY.offset(z_mid2)):
                with bd.Locations((cx, cy)):
                    bd.RectangleRounded(w, h, r)
            with bd.BuildSketch(bd.Plane.XY.offset(z2)):
                with bd.Locations((cx, cy)):
                    bd.RectangleRounded(w - 2.0 * dx, h - 2.0 * dx, max(0.20, r - dx))
            bd.loft(ruled=True)
    sol = single_solid(bp.part, "rounded_rect_prism_fdm")
    if bot_chamfer and bsr > 0.0:
        bot_edges = [e for e in sol.edges() if abs(e.center().Z - (z1 + bdz)) < 0.02]
        if bot_edges:
            sol = single_solid(sol.fillet(bsr, bot_edges), "rounded_rect_prism_fdm_bot_fillet")
    if top_chamfer and shoulder_r > 0.0:
        top_edges = [e for e in sol.edges() if abs(e.center().Z - (z2 - dz)) < 0.02]
        if top_edges:
            sol = single_solid(sol.fillet(shoulder_r, top_edges), "rounded_rect_prism_fdm_top_fillet")
    return sol


def cone_z(cx: float, cy: float, r1: float, r2: float, z1: float, z2: float) -> bd.Solid:
    """Frustum / cone along +Z from (r1 @ z1) to (r2 @ z2) for 44-deg self-supporting counterbores & seats."""
    return bd.Solid.make_cone(r1, r2, z2 - z1).move(bd.Location((cx, cy, z1)))


def wedge_x_roof_z(x1: float, x2: float, y1: float, y2: float, z_bot: float, z_top: float) -> bd.Solid:
    """Triangular prism extruded along Y whose sloped hypotenuse runs from (x1, z_bot) to (x2, z_top),
    creating a 43.5-deg self-supporting roof over an east-wall pocket when printed Z_max-down."""
    with bd.BuildPart() as bp:
        # Right-handed basis: x_dir=(1,0,0), z_dir=(0,-1,0) => y_dir = z x x = (0,0,+1)!
        pl = bd.Plane(origin=(0.0, y2, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
        with bd.BuildSketch(pl):
            bd.Polygon([(x1, z_bot), (x2, z_top), (x1, z_top)], align=None)
        bd.extrude(amount=y2 - y1)
    return single_solid(bp.part, "wedge_x_roof_z")


def cyl_z(cx: float, cy: float, r: float, z1: float, z2: float) -> bd.Solid:
    return bd.Solid.make_cylinder(r, z2 - z1).move(bd.Location((cx, cy, z1)))


def cyl_y(cx: float, y1: float, y2: float, cz: float, r: float) -> bd.Solid:
    return bd.Solid.make_cylinder(
        r, y2 - y1, bd.Plane(origin=(cx, y1, cz), z_dir=(0, 1, 0))
    )


def stadium_prism_y(cx: float, y1: float, y2: float, cz: float, width: float, height: float) -> bd.Solid:
    """Horizontal stadium extruded along +Y from y1 to y2."""
    with bd.BuildPart() as bp:
        pl = bd.Plane(origin=(cx, y1, cz), x_dir=(1, 0, 0), z_dir=(0, 1, 0))
        with bd.BuildSketch(pl):
            bd.SlotOverall(width, height)
        bd.extrude(amount=y2 - y1)
    return single_solid(bp.part, "stadium_prism_y")


def stadium_prism_x(x1: float, x2: float, cy: float, cz: float, length_y: float, height_z: float) -> bd.Solid:
    """Side stadium extruded along +X from x1 to x2."""
    with bd.BuildPart() as bp:
        pl = bd.Plane(origin=(x1, cy, cz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        with bd.BuildSketch(pl):
            bd.SlotOverall(length_y, height_z)
        bd.extrude(amount=x2 - x1)
    return single_solid(bp.part, "stadium_prism_x")


def rounded_rect_prism_x(
    x1: float, x2: float, cy: float, cz: float, length_y: float, height_z: float, r: float
) -> bd.Solid:
    """Side rounded rectangle extruded along +X from x1 to x2."""
    with bd.BuildPart() as bp:
        pl = bd.Plane(origin=(x1, cy, cz), x_dir=(0, 1, 0), z_dir=(1, 0, 0))
        with bd.BuildSketch(pl):
            bd.RectangleRounded(length_y, height_z, r)
        bd.extrude(amount=x2 - x1)
    return single_solid(bp.part, "rounded_rect_prism_x")


def oval_prism_z(cx: float, cy: float, rx: float, ry: float, angle_deg: float, z1: float, z2: float) -> bd.Solid:
    with bd.BuildPart() as bp:
        with bd.BuildSketch(bd.Plane.XY.offset(z1)):
            with bd.Locations((cx, cy)):
                bd.Ellipse(rx, ry, rotation=angle_deg)
        bd.extrude(amount=z2 - z1)
    return single_solid(bp.part, "oval_prism_z")


_TUBE_CENTERLINES: dict[int, tuple[np.ndarray, float]] = {}


def _record_centerline(sol: bd.Solid, wire: bd.Wire, bound_r: float, n: int = 400) -> bd.Solid:
    pts = np.array([[p.X, p.Y, p.Z] for p in [wire.position_at(i / n) for i in range(n + 1)]], dtype=np.float64)
    # Add half max chord step so every point on the swept solid is strictly within `eff_r` of a sample point
    max_step = float(np.linalg.norm(np.diff(pts, axis=0), axis=1).max())
    _TUBE_CENTERLINES[id(sol)] = (pts, bound_r + 0.5 * max_step + 0.05)
    return sol


def sweep_tube(points: list[tuple[float, float, float]], radius: float) -> bd.Solid:
    vecs = [bd.Vector(*p) for p in points]
    wire = bd.Wire([bd.Edge.make_spline(vecs)])
    plane0 = bd.Plane(origin=wire.position_at(0.0), z_dir=wire.tangent_at(0.0))
    with bd.BuildPart() as bp:
        with bd.BuildSketch(plane0):
            bd.Circle(radius)
        bd.sweep(path=wire)
    return _record_centerline(single_solid(bp.part, "sweep_tube"), wire, radius)


def sweep_ribbon(points: list[tuple[float, float, float]], width_x: float, thickness: float) -> bd.Solid:
    """Sweep a flat FPC ribbon (width along +X) along a spline in the YZ/XYZ plane."""
    vecs = [bd.Vector(*p) for p in points]
    wire = bd.Wire([bd.Edge.make_spline(vecs)])
    p0 = wire.position_at(0.0)
    t0 = wire.tangent_at(0.0)
    pl0 = bd.Plane(origin=p0, x_dir=(1, 0, 0), z_dir=t0)
    with bd.BuildPart() as bp:
        with bd.BuildSketch(pl0):
            bd.Rectangle(width_x, thickness)
        bd.sweep(path=wire)
    return _record_centerline(single_solid(bp.part, "sweep_ribbon"), wire, 0.5 * math.hypot(width_x, thickness))


def min_spline_bend_radius(points: list[tuple[float, float, float]], samples: int = 240) -> float:
    wire = bd.Wire([bd.Edge.make_spline([bd.Vector(*p) for p in points])])
    pts = np.array([[p.X, p.Y, p.Z] for p in [wire.position_at(i / samples) for i in range(samples + 1)]])
    d1 = np.gradient(pts, axis=0)
    d2 = np.gradient(d1, axis=0)
    cross = np.linalg.norm(np.cross(d1, d2), axis=1)
    denom = np.linalg.norm(d1, axis=1) ** 3
    kappa = np.divide(cross, denom, out=np.zeros_like(cross), where=denom > 1e-12)
    max_k = float(np.max(kappa[2:-2]))
    return (1.0 / max_k) if max_k > 1e-9 else 999.0


def aabb_disjoint(b1: bd.BoundBox, b2: bd.BoundBox, eps: float = 1e-5) -> bool:
    return (
        b1.max.X <= b2.min.X + eps or b2.max.X <= b1.min.X + eps
        or b1.max.Y <= b2.min.Y + eps or b2.max.Y <= b1.min.Y + eps
        or b1.max.Z <= b2.min.Z + eps or b2.max.Z <= b1.min.Z + eps
    )


def harness_strictly_separated(sa: bd.Solid, sb: bd.Solid) -> bool:
    """Provably conservative sphere-cover disjointness check for swept splines (falls back to exact B-Rep)."""
    ca = _TUBE_CENTERLINES.get(id(sa))
    cb = _TUBE_CENTERLINES.get(id(sb))
    if ca is not None and cb is not None:
        pa, ra = ca
        pb, rb = cb
        thresh2 = (ra + rb) ** 2
        # Exact pairwise minimum squared distance between dense sphere covers
        diff = pa[:, None, :] - pb[None, :, :]
        return bool(float(np.min(np.sum(diff * diff, axis=2))) > thresh2)
    if cb is not None and ca is None:
        sa, sb, ca = sb, sa, cb
    if ca is not None:
        pa, ra = ca
        bb = sb.bounding_box()
        # Note: sb is a convex/axis-aligned or tighter box; test against sb's exact AABB first,
        # and if pa comes inside AABB+ra, keep only points inside AABB+ra before deciding
        lo = np.array([bb.min.X, bb.min.Y, bb.min.Z]) - ra
        hi = np.array([bb.max.X, bb.max.Y, bb.max.Z]) + ra
        return not bool(np.any(np.all((pa >= lo) & (pa <= hi), axis=1)))
    return False


def boolean_overlap_volume(
    a, b, bb_a: bd.BoundBox | None = None, bb_b: bd.BoundBox | None = None, extrema_prefilter: bool = False
) -> float:
    """Fail-closed exact OpenCASCADE B-Rep boolean intersection volume in mm^3 (never suppresses errors)."""
    ba = bb_a if bb_a is not None else a.bounding_box()
    bb = bb_b if bb_b is not None else b.bounding_box()
    if aabb_disjoint(ba, bb):
        return 0.0
    sols_a = [a] if isinstance(a, bd.Solid) else list(a.solids())
    sols_b = [b] if isinstance(b, bd.Solid) else list(b.solids())
    total = 0.0
    for sa in sols_a:
        sba = sa.bounding_box() if len(sols_a) > 1 else ba
        for sb in sols_b:
            sbb = sb.bounding_box() if len(sols_b) > 1 else bb
            if aabb_disjoint(sba, sbb):
                continue
            if extrema_prefilter and harness_strictly_separated(sa, sb):
                continue
            inter = sa.intersect(sb)
            if inter is not None:
                for s in inter.solids():
                    total += abs(float(s.volume))
    return total


def export_and_validate_stl(shape, path: pathlib.Path, tol: float = 0.015, ang_tol: float = 0.12) -> dict:
    """Export watertight binary STL and verify strict 2-manifold topology via trimesh."""
    ok = bd.export_stl(shape, str(path), tolerance=tol, angular_tolerance=ang_tol)
    if not ok:
        raise RuntimeError(f"STL export failed for {path.name}")
    mesh = trimesh.load_mesh(str(path), force="mesh", process=True)
    edges_sorted = np.sort(mesh.edges, axis=1)
    _, counts = np.unique(edges_sorted, axis=0, return_counts=True)
    open_edges = int(np.sum(counts == 1))
    non_manifold_edges = int(np.sum(counts > 2))
    bodies = int(mesh.body_count)
    bb = shape.bounding_box()
    return {
        "file": path.name,
        "triangles": int(len(mesh.faces)),
        "vertices": int(len(mesh.vertices)),
        "watertight": bool(mesh.is_watertight),
        "is_winding_consistent": bool(mesh.is_winding_consistent),
        "body_count": bodies,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "volume_mm3": round(float(abs(mesh.volume)), 2),
        "bbox_mm": [round(bb.size.X, 2), round(bb.size.Y, 2), round(bb.size.Z, 2)],
        "bbox_min_mm": [round(bb.min.X, 2), round(bb.min.Y, 2), round(bb.min.Z, 2)],
        "bbox_max_mm": [round(bb.max.X, 2), round(bb.max.Y, 2), round(bb.max.Z, 2)],
    }


def dist_point_to_rect(px: float, py: float, rx1: float, ry1: float, rx2: float, ry2: float) -> float:
    dx = max(0.0, max(rx1 - px, px - rx2))
    dy = max(0.0, max(ry1 - py, py - ry2))
    return math.hypot(dx, dy)


# ---------------------------------------------------------------------------
# 4. Build Off-Board Modules, Harnesses & Tolerance Envelopes (0 NFC!)
# ---------------------------------------------------------------------------
def build_offboard_and_harnesses(datums: dict) -> tuple[dict, dict, dict]:
    """Return (parts, verify_envelopes, harness_metrics).

    `parts`: dict[name -> (solid, color_key, category)] — all real off-board physical parts.
    `verify_envelopes`: dict[name -> solid] — swelled BT1, true J1 + USB-C overmolds, SW3 -F1 stem,
                        full 1.00 mm PCB gauge, and J8 0->90 deg SIM door swing arc.
    """
    fps = datums["footprints"]
    j4 = fps["J4"]
    j6 = fps["J6"]
    j3 = fps["J3"]
    j8 = fps["J8"]
    j_bt1 = fps["J_BT1"]
    j1 = fps["J1"]
    spk1 = fps["SPK1"]
    sw3 = fps["SW3"]
    u3 = fps["U3"]
    mk1_port = datums["mk1_port_xy"]
    cam_cx, cam_cy = datums["cam1_center_xy"]
    m1_pad1, m1_pad2 = datums["m1_wire_pads_xy"]

    parts: dict[str, tuple[bd.Solid, str, str]] = {}
    verify: dict[str, bd.Solid] = {}
    metrics: dict[str, float | int | str | list] = {}

    # 4.1 DISP1 Waveshare DO0180FMST08 (CG + HW-07 PSA + AMOLED shield + rear FPC + FT3168 + east FPC boss)
    cg = rounded_rect_prism(DISP_CG[0], DISP_CG[1], DISP_CG[2], DISP_CG[3], 2.15, DISP_CG[4], DISP_CG[5])
    parts["disp1_cover_glass"] = (cg, "obsidian", "offboard")

    # HW-07 0.05 mm 3M 467MP perimeter PSA frame seated in Z=[1.502, 1.545] inside Z=1.55 front bezel pocket
    psa_outer = rounded_rect_prism(2.15, 5.25, 35.45, 46.15, 2.00, 1.502, 1.545)
    psa_inner = rounded_rect_prism(3.44, 6.68, 34.15, 44.80, 1.20, 1.45, 1.60)
    parts["hw07_disp1_psa_frame"] = (single_solid(psa_outer - psa_inner, "hw07_psa"), "kapton", "hardware")

    shield = rounded_rect_prism(
        DISP_SHIELD[0], DISP_SHIELD[1], DISP_SHIELD[2], DISP_SHIELD[3], 1.15, DISP_SHIELD[4], DISP_SHIELD[5]
    )
    parts["disp1_oled_shield"] = (shield, "shield", "offboard")

    # Rear FPC film + SE touch-FPC strip + east display-FPC boss (Z=3.67) + SE FT3168 boss (Z=3.42)
    rear_film = box_at(
        DISP_REAR_FILM[0], DISP_REAR_FILM[1], DISP_REAR_FILM[4],
        DISP_REAR_FILM[2], DISP_REAR_FILM[3], DISP_REAR_FILM[5],
    )
    se_strip = box_at(
        DISP_SE_TOUCH_FPC[0], DISP_SE_TOUCH_FPC[1], DISP_SE_TOUCH_FPC[4],
        DISP_SE_TOUCH_FPC[2], DISP_SE_TOUCH_FPC[3], DISP_SE_TOUCH_FPC[5],
    )
    east_boss = box_at(
        DISP_EAST_FPC_BOSS[0], DISP_EAST_FPC_BOSS[1], DISP_EAST_FPC_BOSS[4],
        DISP_EAST_FPC_BOSS[2], DISP_EAST_FPC_BOSS[3], DISP_EAST_FPC_BOSS[5],
    )
    ft3168_boss = box_at(
        DISP_SE_FT3168_BOSS[0], DISP_SE_FT3168_BOSS[1], DISP_SE_FT3168_BOSS[4],
        DISP_SE_FT3168_BOSS[2], DISP_SE_FT3168_BOSS[3], DISP_SE_FT3168_BOSS[5],
    )
    parts["disp1_rear_fpc_and_ft3168"] = (
        single_solid(rear_film.fuse(se_strip).fuse(east_boss).fuse(ft3168_boss), "disp1_rear_stack"),
        "copper_fpc",
        "offboard",
    )

    # Local 0.45 mm Poron cushion + 0.15 mm stiffener + AXE634124 34P plug at exact J4 (18.80, 13.67)
    j4_poron = box_at(j4["x"] - 4.50, j4["y"] - 1.85, 2.675, j4["x"] + 4.50, j4["y"] + 1.85, 3.12)
    parts["hw07_j4_poron_pad"] = (j4_poron, "poron", "hardware")
    disp_fpc_pts = [
        (j4["x"], 11.40, 2.74),
        (j4["x"], 11.95, 2.98),
        (j4["x"], 12.70, 3.18),
        (j4["x"], j4["y"], 3.27),
    ]
    disp_fpc = sweep_ribbon(disp_fpc_pts, 6.80, 0.14)
    parts["harness_disp1_fpc"] = (disp_fpc, "copper_fpc", "harness")
    metrics["disp1_fpc_bend_r_mm"] = round(min_spline_bend_radius(disp_fpc_pts), 2)
    metrics["j4_disp1_plug_offset_mm"] = 0.0

    # 4.2 CAM1 OV5640-FF (8.50 x 8.50 x 5.10 mm @ (6.55, 6.55), Slim B Rev A.1c Z=[6.95..12.05]) positively captured in
    #     integral ENC-02 concentric turret (8.70 x 8.70 mm square cradle Z=[8.00..10.82] locating both CAM1 base
    #     AND ENC-06 square-to-round retention flange, +0.15 mm clear of SPK1 Z=7.85 [fixes P3-2] + D8.70 mm upper
    #     socket Z=[10.82..12.15]) + HW-07 5.2x5.2 mm (27.0 mm^2) 4.76 mm (3/16" stock, compressed 12.4% to 4.17 mm
    #     Z=[2.74..6.91], ~0.6 N distributed onto DISP1 rear steel backplate) Rogers Poron 4701-30 back-preload cushion
    #     through 9.0x9.0 mm PCB cutout + straight +Y FPC -> J6 (10.50, 14.50, 0 deg)
    cam_base = box_at(cam_cx - 4.25, cam_cy - 4.25, 6.95, cam_cx + 4.25, cam_cy + 4.25, 9.85)
    cam_barrel = cyl_z(cam_cx, cam_cy, 3.25, 9.85, 12.05)
    parts["mod_cam1_ov5640"] = (single_solid(cam_base.fuse(cam_barrel), "cam1"), "ic_dark", "offboard")
    parts["hw07_cam1_front_poron"] = (
        rounded_rect_prism(cam_cx - 2.60, cam_cy - 2.60, cam_cx + 2.60, cam_cy + 2.60, 0.50, 2.74, 6.91),
        "poron",
        "hardware",
    )

    # Straight +Y S-bend FPC from CAM1 south edge into J6 (10.50, 14.50, 0 deg) — zero 45 deg miter crease (ME-06)
    # Routed through south turret gate X=[4.05..10.75] (west of SPK1 X>=11.50) and strictly below BT1 floor Z<=7.55
    cam_fpc_pts = [
        (7.40, cam_cy + 4.20, 7.17),
        (7.55, 11.35,         7.11),
        (7.70, 12.10,         6.99),
        (7.90, 12.90,         6.87),
        (8.10, j6["y"] - 0.50, 6.75),
    ]
    parts["harness_cam1_fpc"] = (sweep_ribbon(cam_fpc_pts, 6.20, 0.14), "copper_fpc", "harness")
    metrics["cam1_fpc_bend_r_mm"] = round(min_spline_bend_radius(cam_fpc_pts), 2)

    # 4.3 SPK1 Dragonstate HDK-150808ZA-8P (C52164134, 15.0x8.0x2.50 mm spring-pad) + HW-06 2x0.50 mm stacked (=1.00 mm)
    #     B0BRC2CX72 Poron rim gasket: ENC-02 chimney rim at Z=8.55 mm -> 0.70 mm gap (30.0% compression, middle of
    #     25-40% acoustic seal window!) + 0.80 mm continuous perimeter sealing land!
    sx, sy = spk1["x"], spk1["y"]
    spk_body = rounded_rect_prism(sx - 7.50, sy - 4.00, sx + 7.50, sy + 4.00, 1.00, 5.35, 7.85)
    parts["mod_spk1_1508"] = (spk_body, "ic_dark", "offboard")
    hw06_o = rounded_rect_prism(sx - 7.30, sy - 3.80, sx + 7.30, sy + 3.80, 0.90, 7.86, 8.54)
    hw06_i = box_at(sx - 6.10, sy - 2.80, 7.75, sx + 6.10, sy + 2.80, 8.65)
    parts["hw06_spk1_foam_ring"] = (single_solid(hw06_o - hw06_i, "hw06_ring"), "poron", "hardware")

    # 4.4 HW-09 MK1 closed-cell Poron ring (1x 0.50 mm B0BRC2CX72 sheet, compressed 24.0% into 0.38 mm gap Z=[5.17, 5.55])
    #     sealing ENC-02 north D0.80 mm L-tunnel to bare B.Cu around (12.62, 2.59).
    #     P3-8: D2.70 OD / D0.84 ID (r=0.42 matching D0.80 NPTH) + south flat Y=3.48 -> 0.47 mm south web (+0.07 mm clear of SPK1 Y=3.55).
    hw09 = single_solid(
        cyl_z(mk1_port[0], mk1_port[1], 1.35, 5.19, 5.53)
        - cyl_z(mk1_port[0], mk1_port[1], 0.42, 5.10, 5.60)
        - box_at(mk1_port[0] - 2.0, 3.48, 5.10, mk1_port[0] + 2.0, 5.00, 5.60),
        "hw09_mk1_ring",
    )
    parts["hw09_mk1_foam_ring"] = (hw09, "poron", "hardware")

    # 4.5 BT1 EEMB LP402535-PCM (320 mAh nom / 300 mAh min, UL 1642 & UL/IEC 62133-2 MH20555) + HW-04 + HW-05 + RT1
    #     HW-04: 0.114 mm UL94 V-0 Kapton (0.064 mm B006ZFNB2I) + 3M 467MP (0.050 mm B007Y7CU6E) PSA barrier
    #     (Z=[7.62, 7.734]) anchoring BT1 flat onto U3 shield (7.61 mm) — ZERO Z-foam above BT1 so 4.73 mm +10% EOL
    #     swell has +0.496 nom / +0.291 RSS / +0.046 WC free-air gap to INNER_Z=12.95 with zero foam solid lock-out!
    parts["hw04_bt1_barrier"] = (box_at(1.75, 13.00, 7.62, 26.95, 49.60, round(7.62 + HW04_THICKNESS_MM, 3)), "kapton", "hardware")
    # Nominal fresh-max pouch (25.5 x 37.0 x 4.30 mm, Z=[7.73, 12.03]) in assembly
    parts["mod_bt1_lp402535"] = (
        rounded_rect_prism(
            BT1_BOX_LP402535_MAX[0], BT1_BOX_LP402535_MAX[1], BT1_BOX_LP402535_MAX[2], BT1_BOX_LP402535_MAX[3],
            0.80, BT1_BOX_LP402535_MAX[4], BT1_BOX_LP402535_MAX[5],
        ),
        "lipo_foil",
        "offboard",
    )
    # P2-1: HW-05 lateral-only 2x 0.50 mm stacked (=1.00 mm free) B0BRC2CX72 Poron west anti-rattle strip between
    # B2 east face (X=0.95) and BT1 west edge (X=1.58 -> 0.63 mm nom gap = 37.0% compression; 0.70 mm WC against
    # bt1_rib_east X=27.15 = 30.0% compression; 0.00 mm added to Z-stack!).
    parts["hw05_bt1_west_poron"] = (box_at(0.97, 14.50, 8.20, 1.56, 48.00, 12.00), "poron", "hardware")
    # P2-1: HW-05b 3x 0.50 mm stacked (=1.50 mm free) B0BRC2CX72 Poron south-overhang support pad bonded under
    # HW-04 Kapton flap above J8 Nano-SIM shield (Z=6.59..7.60 = 1.01 mm void -> 32.7% compression; lifts w/ BT1
    # for J8 SIM swaps, 0.00 mm Z-stack penalty above BT1!).
    parts["hw05b_bt1_south_support_poron"] = (box_at(3.40, 40.20, 6.63, 13.40, 48.70, 7.60), "poron", "hardware")

    # Verification envelopes for ALL LP402535-PCM size/swell cases (4.00 nom, 4.30 fresh max, 4.40 & 4.73 EOL +10%)
    verify["bt1_lp402535_nom_4p00_25p5x37p0"] = rounded_rect_prism(
        BT1_BOX_LP402535_NOM[0], BT1_BOX_LP402535_NOM[1], BT1_BOX_LP402535_NOM[2], BT1_BOX_LP402535_NOM[3],
        0.80, BT1_BOX_LP402535_NOM[4], BT1_BOX_LP402535_NOM[5],
    )
    verify["bt1_lp402535_fresh_max_4p30_25p5x37p0"] = rounded_rect_prism(
        BT1_BOX_LP402535_MAX[0], BT1_BOX_LP402535_MAX[1], BT1_BOX_LP402535_MAX[2], BT1_BOX_LP402535_MAX[3],
        0.80, BT1_BOX_LP402535_MAX[4], BT1_BOX_LP402535_MAX[5],
    )
    verify["bt1_lp402535_eol10_nom_4p40_25p5x37p0"] = rounded_rect_prism(
        BT1_BOX_LP402535_EOL_NOM[0], BT1_BOX_LP402535_EOL_NOM[1], BT1_BOX_LP402535_EOL_NOM[2], BT1_BOX_LP402535_EOL_NOM[3],
        0.80, BT1_BOX_LP402535_EOL_NOM[4], BT1_BOX_LP402535_EOL_NOM[5],
    )
    verify["bt1_lp402535_eol10_max_4p73_25p5x37p0"] = rounded_rect_prism(
        BT1_BOX_LP402535_EOL_MAX[0], BT1_BOX_LP402535_EOL_MAX[1], BT1_BOX_LP402535_EOL_MAX[2], BT1_BOX_LP402535_EOL_MAX[3],
        0.80, BT1_BOX_LP402535_EOL_MAX[4], BT1_BOX_LP402535_EOL_MAX[5],
    )

    # RT1 MF52B103F3950L100 (C5439719) pouch-contact 10 kOhm NTC bead + 3-wire JST ACHR-03V-S harness
    # Pin 1 (X=17.90) = GND Black (-), Pin 2 (X=19.10) = BQ_TS (RT1 Yellow), Pin 3 (X=20.30) = +VBAT Red (+)
    bx, by = j_bt1["x"], j_bt1["y"]
    parts["mod_rt1_pouch_ntc"] = (
        rounded_rect_prism(17.90, 50.15, 19.50, 51.30, 0.50, 8.35, 9.70),
        "obsidian",
        "offboard",
    )
    blk_pts = [
        (14.80, 49.70,  9.35),
        (16.35, 50.70,  8.15),
        (bx - 1.20, by + 0.30, 6.90),
    ]
    yel_pts = [
        (18.75, 51.15,  8.70),
        (18.95, 51.05,  7.85),
        (bx,    by + 0.35, 6.90),
    ]
    red_pts = [
        (22.80, 49.70,  9.35),
        (21.55, 50.75,  8.15),
        (bx + 1.20, by + 0.30, 6.90),
    ]
    parts["harness_bt1_wire_blk"] = (sweep_tube(blk_pts, 0.38), "wire_blk", "harness")
    parts["harness_bt1_wire_ntc"] = (sweep_tube(yel_pts, 0.32), "wire_yel", "harness")
    parts["harness_bt1_wire_red"] = (sweep_tube(red_pts, 0.38), "wire_red", "harness")
    metrics["bt1_wire_blk_bend_r_mm"] = round(min_spline_bend_radius(blk_pts), 2)
    metrics["bt1_wire_ntc_bend_r_mm"] = round(min_spline_bend_radius(yel_pts), 2)
    metrics["bt1_wire_red_bend_r_mm"] = round(min_spline_bend_radius(red_pts), 2)
    metrics["j_bt1_pin_polarity"] = ["1:GND_BLK", "2:BQ_TS_RT1_YEL", "3:+VBAT_RED"]

    # 4.6 M1 LEADER LD0832AA-0099F (C2682305) sealed coin LRA @ (32.275, 23.50) + 270 deg north UV tab + 32 AWG wires
    mx, my = M1_CRADLE_XY
    m1_can = cyl_z(mx, my, 4.00, M1_BODY_Z[0], M1_BODY_Z[1])
    m1_tab = box_at(mx - 1.75, my - 5.75, 10.45, mx + 1.75, my - 3.60, M1_BODY_Z[1] - 0.02)
    parts["mod_m1_ld0832_lra"] = (single_solid(m1_can.fuse(m1_tab), "m1_lra"), "shield", "offboard")

    m1_w1_pts = [
        (mx - 0.85, my - 5.65, 10.95),
        (30.10,     20.10,      8.20),
        (m1_pad1[0], m1_pad1[1], 5.50),
    ]
    m1_w2_pts = [
        (mx + 0.85, my - 5.65, 11.20),
        (30.55,     21.30,      8.35),
        (m1_pad2[0], m1_pad2[1], 5.50),
    ]
    parts["harness_m1_wire_p"] = (sweep_tube(m1_w1_pts, 0.25), "wire_red", "harness")
    parts["harness_m1_wire_n"] = (sweep_tube(m1_w2_pts, 0.25), "wire_blk", "harness")
    metrics["m1_wire_p_bend_r_mm"] = round(min_spline_bend_radius(m1_w1_pts), 2)
    metrics["m1_wire_n_bend_r_mm"] = round(min_spline_bend_radius(m1_w2_pts), 2)

    # 4.7 B2 BW4GFNX39-15B1 (C496569, 39.60 x 14.50 x 0.20 mm) in straight unbent 40.10 mm west pocket + RG1.13 coax
    # Slim B (INNER_Z=12.95): vertical leg Z=[4.25, 13.15] (8.90 mm) + rear-lid inner lip X=[0.95, 6.55] (5.60 mm) -> 14.50 mm exact!
    b2_vert = box_at(0.75, 11.85, 4.25, 0.95, 51.45, INNER_Z + 0.20)
    b2_lip = box_at(0.75, 11.85, INNER_Z + 0.01, 6.55, 51.45, INNER_Z + 0.20)
    parts["mod_b2_lte_gnss_fpc"] = (single_solid(b2_vert.fuse(b2_lip), "b2_fpc"), "copper_fpc", "offboard")
    metrics["b2_fpc_unfolded_mm"] = [39.60, round((INNER_Z + 0.20 - 4.25) + (6.55 - 0.95), 2), 0.20]
    metrics["b2_pocket_length_mm"] = round(B2_WEST_RECESS[3] - B2_WEST_RECESS[1], 2)

    # P2-M5: RG1.13 coax (D1.13 mm, r=0.565 — envelopes D0.81 mm U.FL coax with +0.32 mm spare!) routed cleanly
    # along south + dedicated east-wall coax stowage channel at Z=[7.60..7.80] -> J3 (30.00, 9.12).
    coax_pts = [
        ( 2.10, 51.05, 10.80),
        ( 6.20, 52.35, 10.50),
        (12.80, 51.90, 10.50),
        (19.00, 52.00, 10.50),
        (25.60, 52.05,  9.45),
        (30.40, 48.20,  8.35),
        (31.80, 39.00,  7.70),
        (31.80, 27.00,  7.65),
        (31.80, 16.50,  7.60),
        (30.90, 11.40,  7.30),
        (j3["x"], j3["y"], 6.75),
    ]
    parts["harness_b2_rg113_coax"] = (sweep_tube(coax_pts, 0.565), "coax_grey", "harness")
    metrics["b2_coax_bend_r_mm"] = round(min_spline_bend_radius(coax_pts), 2)
    coax_wire = bd.Wire([bd.Edge.make_spline([bd.Vector(*p) for p in coax_pts])])
    metrics["b2_coax_length_mm"] = round(float(coax_wire.length), 1)
    metrics["nfc_components"] = 0

    # 4.8 Verification envelopes (true C22374573 J1, USB-C plug + 5 overmolds, SW3 -F1 stem, full 1.0mm PCB, J8 90deg)
    # J1 mouth = S1 slot Y (46.90 + 5.15 = 52.05) + 2.10 = 54.15 mm; body L=6.50 -> Y=[47.65, 54.15]
    j1_mouth_y = round(j1["y"] + 7.25, 3)  # 54.150 mm
    verify["j1_true_c22374573_nom"] = stadium_prism_y(
        j1["x"], j1_mouth_y - J1_SHELL_L, j1_mouth_y, J1_Z_CENTER, J1_SHELL_W, J1_SHELL_H
    )
    verify["j1_true_c22374573_wc"] = stadium_prism_y(
        j1["x"], j1_mouth_y - J1_SHELL_L - 0.10, j1_mouth_y + 0.10, J1_Z_CENTER, J1_SHELL_W + 0.10, J1_SHELL_H + 0.20
    )
    verify["j1_usbc_plug_tongue"] = stadium_prism_y(
        j1["x"], j1_mouth_y - 4.60, CORE_Y2 + 2.00, J1_Z_CENTER, 8.28, 2.43
    )
    # Overmold stop Y: 56.20 mm on MC-109-C16-EP16 (4.60 mm insertion of 6.65 mm plug),
    # and 54.80 mm on full 6.00 mm deep-receptacle insertion — test strict 54.80 mm!
    for cname, ow, oh in [
        ("usbc_overmold_apple_11p0x5p9",       11.00, 5.90),
        ("usbc_overmold_std_11p5x6p5",         11.50, 6.50),
        ("usbc_overmold_usbif_max_12p35x6p5",  12.35, 6.50),
        ("usbc_overmold_aftermkt_12p5x7p0",    12.50, 7.00),
        ("usbc_overmold_bulky_12p6x7p2",       12.60, 7.20),
    ]:
        verify[cname] = stadium_prism_y(j1["x"], j1_mouth_y + (6.65 - 6.00), CORE_Y2 + 12.0, J1_Z_CENTER, ow, oh)

    # Full K3-1311S-F1 datasheet L=2.0 +/- 0.2 mm stem (body X=[32.35, 35.05] -> stem X=[35.05, 37.05] nom / 37.25 max)
    verify["sw3_f1_stem_nom_2p0mm"] = box_at(35.05, sw3["y"] - 0.65, SW3_Z - 0.55, 37.05, sw3["y"] + 0.65, SW3_Z + 0.55)
    verify["sw3_f1_stem_wc_2p2mm"] = box_at(35.05, sw3["y"] - 0.70, SW3_Z - 0.58, 37.25, sw3["y"] + 0.70, SW3_Z + 0.58)

    # Full 1.0000 mm mask-to-mask PCB gauge (X=[1.25,36.35], Y=[1.25,53.75], R=1.00, Z=[4.17,5.17])
    px1, py1, px2, py2 = datums["pcb_bbox_xy"]
    cx1, cy1, cx2, cy2 = datums["cam1_cutout_xy"]
    nx1, ny1, nx2, ny2 = datums["j1_notch_xy"]
    pcb_gauge = rounded_rect_prism(px1, py1, px2, py2, PCB_CORNER_R, PCB_Z_F, PCB_Z_B)
    pcb_gauge = cut_clean(pcb_gauge, box_at(cx1, cy1, PCB_Z_F - 0.2, cx2, cy2, PCB_Z_B + 0.2), "pcb_cam_cut", True)
    pcb_gauge = cut_clean(pcb_gauge, box_at(nx1, ny1, PCB_Z_F - 0.2, nx2, ny2 + 0.2, PCB_Z_B + 0.2), "pcb_j1_notch", True)
    verify["pcb_full_1p00mm_gauge"] = pcb_gauge

    # Straight unbent 40.0 x 6.0 x 0.20 mm strip gauge inside the Slim B 40.10 x 8.77 mm west pocket
    verify["b2_straight_40x6_strip"] = box_at(0.75, 11.65, 6.15, 0.95, 51.65, 12.15)

    # J8 XUNPU SMN-305-ARP7 0->90 deg swept quarter-cylinder SIM door service envelope (hinge at south j8_y+6.65)
    hinge_y = round(j8["y"] + 6.65, 3)  # 52.85 mm -> R=13.80 reaches Y_min=39.05 (+3.75 mm south of U3 35.30!)
    cyl_arc = bd.Solid.make_cylinder(13.80, 12.80).rotate(bd.Axis.Y, 90.0).move(bd.Location((j8["x"] - 6.40, hinge_y, 6.15)))
    quad_clip = box_at(j8["x"] - 6.45, hinge_y - 13.80, 6.15, j8["x"] + 6.45, hinge_y, 20.00)
    verify["j8_sim_open_90deg"] = single_solid(cyl_arc.intersect(quad_clip), "j8_sim_arc")
    metrics["j8_swing_y_min_mm"] = round(hinge_y - 13.80, 2)
    metrics["j8_to_u3_crtyd_clear_mm"] = round((hinge_y - 13.80) - (u3["y"] + 9.00), 2)

    return parts, verify, metrics


# ---------------------------------------------------------------------------
# 5. Build Rev A.1 Bronto Pebble Multi-Part Enclosure (10 Printed + 3 Hardware)
# ---------------------------------------------------------------------------
def build_bronto_pebble_enclosure(datums: dict) -> tuple[dict, dict]:
    """Return (enclosure_dict, dfm_metrics).

    enclosure_dict[name] = (shape, color_key, ams_slot, is_printed)
    """
    fps = datums["footprints"]
    cam_cx, cam_cy = datums["cam1_center_xy"]
    mk1_px, mk1_py = datums["mk1_port_xy"]
    spk_x, spk_y = fps["SPK1"]["x"], fps["SPK1"]["y"]
    j1_x = fps["J1"]["x"]
    sw1_y = fps["SW1"]["y"]
    sw2_y = fps["SW2"]["y"]
    sw4_y = fps["SW4"]["y"]
    sw3_y = fps["SW3"]["y"]
    u5_x, u5_y = fps["U5"]["x"], fps["U5"]["y"]
    u6_x, u6_y = fps["U6"]["x"], fps["U6"]["y"]

    # 5.1 Core 38.00 x 55.40 x 14.00 mm Slim Option B (Rev A.1f FDM Zero-Support) pebble body:
    #     R=2.80 corners; 42.5-deg front bevel (0.55 x 0.60 mm + R=0.35 shoulder -> ENC-11 has 2.05 mm full-width
    #     W/E bed rails for Z=[0.75..1.50] & >=1.50 mm top cosmetic rim when printed mating-face-down, 0 curling!)
    #     + 43.3-deg rear bevel (0.80 x 0.85 mm + R=0.45 shoulder) on ENC-02 (0.00 mm^2 >45-deg overhang).
    core_outer = rounded_rect_prism_fdm(
        CORE_X1, CORE_Y1, CORE_X2, CORE_Y2, CORNER_R, 0.0, OUTER_Z,
        bot_chamfer=True, top_chamfer=True, dx=0.80, dz=0.85, shoulder_r=0.45,
        bot_dx=0.55, bot_dz=0.60, bot_shoulder_r=0.35,
    )

    # Signature Bronto Head-Crest (NW, houses S1 M1.6 boss @ (6.80, -2.25); flush to Z=1.55 ENC-01 bed & Z=14.00 ENC-02 bed!)
    crest_main = rounded_rect_prism_fdm(
        3.30, -5.45, 10.80, 1.80, 3.15, M16_BOSS_Z[0], M16_BOSS_Z[1],
        bot_chamfer=True, top_chamfer=True, dx=0.60, dz=0.65, shoulder_r=0.35,
    )

    # South Tail Fastener Boss S2 @ (17.50, 57.25) — flush Z=[1.55..14.00] zero-support!
    boss_s2 = rounded_rect_prism_fdm(
        14.30, 53.60, 20.70, 60.45, 3.15, M16_BOSS_Z[0], M16_BOSS_Z[1],
        bot_chamfer=True, top_chamfer=True, dx=0.60, dz=0.65, shoulder_r=0.35,
    )

    # North Dorsal Crown Boss S3 @ (19.60, -2.25) — flush Z=[1.55..14.00] zero-support, +9.95 mm to ANT2 keepout
    boss_s3 = rounded_rect_prism_fdm(
        16.40, -5.45, 22.80, 1.40, 3.15, M16_BOSS_Z[0], M16_BOSS_Z[1],
        bot_chamfer=True, top_chamfer=True, dx=0.60, dz=0.65, shoulder_r=0.35,
    )

    # East-South Flank Boss S4 @ (39.85, 41.20) — flush Z=[1.55..14.00] zero-support & leaves SW1..4 unobstructed
    boss_s4 = rounded_rect_prism_fdm(
        36.20, 38.00, 43.05, 44.40, 3.15, M16_BOSS_Z[0], M16_BOSS_Z[1],
        bot_chamfer=True, top_chamfer=True, dx=0.60, dz=0.65, shoulder_r=0.35,
    )

    # Signature Bronto Tail Lanyard Lug (SW hip, 0 metal — >=1.50 mm solid structural wall around D2.20 bore, ME-14)
    # Anchored Z=[SPLIT_Z..OUTER_Z] (4.17..14.00): 100% on ENC-02 AND sits dead-flat on Z=14.00 print bed (0.00 mm^2 overhang!)
    tail_z1, tail_z2 = SPLIT_Z, OUTER_Z
    tail_lug = rounded_rect_prism_fdm(
        -4.40, 41.20, 1.20, 48.80, 2.40, tail_z1, tail_z2,
        bot_chamfer=False, top_chamfer=True, dx=0.60, dz=0.65, shoulder_r=0.35,
    )
    tail_lug = single_solid(
        tail_lug.fillet(0.65, [e for e in tail_lug.edges() if e.center().Z < tail_z1 + 0.05]),
        "tail_lug_top_fillet",
    )
    tail_lug = cut_clean(
        tail_lug, cyl_z(-1.80, 45.00, 1.10, tail_z1 - 0.60, tail_z2 + 0.60), "lanyard_bore", require_cut=True
    )

    full_outer = core_outer
    for lug_name, lug in [
        ("crest_main", crest_main),
        ("boss_s2", boss_s2),
        ("boss_s3", boss_s3),
        ("boss_s4", boss_s4),
        ("tail_lug", tail_lug),
    ]:
        full_outer = fuse_connected(full_outer, lug, lug_name)

    # 5.2 Primary Internal Cavities (P1-1: 0.270 mm/side & 0.270 mm 4-corner PCB clearance, 1.18 mm walls, 1.035 mm 45-deg walls!)
    # Main cavity Z=[2.70, INNER_Z] (south wall Y=53.85 above/below PCB-Z -> 0.850 mm solid wall behind J1 relief Y=54.70!)
    # + PCB insertion pocket Z=[3.90, 5.30] (X=[0.98,36.62], Y=[0.98,54.02], R=1.27 concentric w/ PCB R=1.00 @ (2.25,2.25) -> 0.270 mm;
    #   local 1.40 mm PCB-Z flank band beside J1 stadium maintains 0.680 mm solid wall to Y=54.70!).
    cav_main = rounded_rect_prism(CAV_X1, CAV_Y1, CAV_X2, CAV_MAIN_Y2, CAV_CORNER_R, 2.70, INNER_Z)
    cav_pcb_corners = rounded_rect_prism(CAV_X1, CAV_Y1, CAV_X2, CAV_Y2, CAV_PCB_CORNER_R, 3.90, 5.35)

    # B2 straight unbent 40.10 mm west-wall recess (0.93 mm outer wall) + rear-lid inner lip (0.83 mm rear wall)
    cav_b2_west = box_at(
        B2_WEST_RECESS[0], B2_WEST_RECESS[1], B2_WEST_RECESS[4] - 0.02,
        1.10,              B2_WEST_RECESS[3], INNER_Z + 0.02,
    )
    cav_b2_lip = box_at(
        B2_LID_LIP_RECESS[0], B2_LID_LIP_RECESS[1], INNER_Z - 0.02,
        B2_LID_LIP_RECESS[2], B2_LID_LIP_RECESS[3], B2_LID_LIP_RECESS[5],
    )

    # Front DISP1 stepped flush window: 1.55 mm CG+PSA seat (closes ME-05 proudness) + OLED shield step
    # South edge opened to Y=45.20 (+0.08 mm past rigid DISP_REAR_FILM Y_max=45.12 -> 0.000 mm^3 straight -Z
    # front-load while preserving 46.45 - 45.20 = 1.25 mm >= 0.85 mm south bezel ledge!)
    cav_disp_cg = rounded_rect_prism(1.85, 4.95, 35.75, 46.45, 2.30, -0.50, 1.55)
    cav_disp_oled = rounded_rect_prism(3.34, 6.58, 34.25, 45.20, 1.30, 1.53, 2.75)

    # North F.Cu headroom band (ANT2 + MK1 + northern passives; floor Z=2.40 -> 0.85 mm >= 0.80 mm ledge! fixes C1)
    cav_north_fcu = box_at(11.00, 1.00, 2.40, CAV_X2 + 0.02, 6.60, 2.80)
    # South F.Cu headroom band (U5 BQ24074 H=1.00 mm @ (16.55,46.45) + U6 @ (16.40,50.80); Z=2.40 -> 0.85 mm ledge! fixes C1)
    cav_south_fcu = box_at(2.40, 44.85, 2.40, 35.20, 52.35, 2.80)
    assert cav_south_fcu.bounding_box().min.X < u5_x - 2.0 and cav_south_fcu.bounding_box().max.Y > u6_y + 1.2

    # Rear CAM1 stepped optical seat at (6.55, 6.55) — Slim B Rev A.1c (OUTER_Z=14.00 mm, flush quartz Z=[13.00..14.00]!)
    cam_bore_r = 3.50        # D7.00 mm clear optical aperture (0.50 mm radial -Z stop lip under D8.00 quartz)
    cam_win_pocket_r = 4.08  # D8.16 mm top-in quartz seat Z=[12.98..14.00] (HW-03 sits Z=[13.00..14.00])
    cam_trim_pocket_r = 5.00 # D10.00 mm outer ring groove r=[4.08..5.00], Z=[13.20..14.00] (1.05 mm floor to 12.15)
    cav_cam_trim = cyl_z(cam_cx, cam_cy, cam_trim_pocket_r, 13.20, OUTER_Z + 0.50)

    # J1 USB-C true C22374573 cutout (J1_Z_CENTER=5.15, 9.64x3.86 -> >=0.350 mm nom & >=0.100 mm under WC + +/-0.15 mm
    # PCB/shell shift!) + full-through STEP clearance (Z_max=7.70 opens above stadium solely to clear the taller
    # gen_3dmodels.py J1 placeholder Z_max=7.45 by 0.250 mm) + 12.80x7.30x0.50 mm overmold relief (Y=54.70, Z=1.50..8.80 ->
    # 0.550 mm standoff to C22374573 datasheet mouth Y=54.150, 0.850 mm main wall & 0.680 mm local PCB-Z flank wall;
    # 0.785 mm to shorter gen_3dmodels.py STEP box Y=53.915).
    cav_j1_inner = stadium_prism_y(j1_x, 53.40, CORE_Y2 + 0.60, J1_Z_CENTER, J1_APERTURE_WH[0], J1_APERTURE_WH[1])
    cav_j1_step_clear = box_at(j1_x - 4.82, 53.40, 3.90, j1_x + 4.82, CORE_Y2 + 0.60, 7.70)
    cav_j1_relief = stadium_prism_y(
        j1_x, CORE_Y2 - J1_OVERMOLD_DEPTH, CORE_Y2 + 0.60, J1_Z_CENTER, J1_OVERMOLD_WH[0], J1_OVERMOLD_WH[1]
    )

    # SW1, SW2, SW4 right-edge captive button apertures (0.80 mm outer lip [37.00..37.80], >=0.80 mm dividers, >=0.55 mm -X stroke!)
    sw_slot_z_ctr = 6.45     # Slot Z=[5.45..7.45] (2.00 mm); pill Z=[5.60..7.30] (1.70 mm) spans stem Z=[5.44..6.29]
    btn_defs = [
        ("07_btn_sw1_talk_cream",      "SW1", sw1_y, 3.40, 0.00, "cream",      2),
        ("08_btn_sw2_snap_terracotta", "SW2", sw2_y, 3.20, 0.00, "terracotta", 1),
        ("09_btn_sw4_pwr_terracotta",  "SW4", sw4_y, 3.00, 0.00, "terracotta", 1),
    ]
    sw_cuts = []
    for _, _, sy, blen, fpad, _, _ in btn_defs:
        # Outer opening X=[36.98, CORE_X2+0.50] (+0.15 mm/side around blen x 1.70 mm cap; flat straight-bridge roof!)
        sw_cuts.append(rounded_rect_prism_x(36.98, CORE_X2 + 0.50, sy, sw_slot_z_ctr, blen + 0.30, 1.70 + 0.30, 0.30))
        # Captive flange pocket X=[36.55, 37.00], Z=[5.30, 8.45] + 43.2-deg self-supporting roof chamfer (Z=4.82..5.32)!
        phalf = round(0.5 * blen + fpad + 0.15, 3)
        sw_cuts.append(box_at(36.55, sy - phalf, 5.30, 37.00, sy + phalf, 8.45))
        sw_cuts.append(wedge_x_roof_z(36.55, 37.00, sy - phalf, sy + phalf, 4.82, 5.32))

    # SW3 right-edge 3-pos privacy slider opening + captive slide track (closes ME-02 + P2-4 + Rev A.1d +/-1.93 mm drive):
    #   - Outer slot: 7.06 x 2.20 mm rounded-rect R=0.40 (Y=sw3_y+/-3.53=[27.32..34.38], Z=[5.70..7.90]), 0.80 mm lip [37.00..37.80]
    #   - Internal track: X=[35.60..37.00], Y=sw3_y+/-7.26=[23.59..38.11], Z=[5.20..8.78] + 42.0-deg self-supporting roof chamfer!
    sw3_slot_z_ctr = 6.80    # Z=[5.70..7.90] (h=2.20 mm); nub Z=[5.85..7.75] (h=1.90 mm, >=0.85 mm flank walls!)
    sw3_outer_slot = rounded_rect_prism_x(36.98, CORE_X2 + 0.60, sw3_y, sw3_slot_z_ctr, 7.06, 2.20, 0.40)
    sw3_slide_track = box_at(35.60, sw3_y - 7.26, 5.20, 37.00, sw3_y + 7.26, 8.78)
    sw3_track_roof_chamfer = wedge_x_roof_z(36.55, 37.00, sw3_y - 7.26, sw3_y + 7.26, 4.72, 5.22)

    # Rear cosmetic inlay pockets (INLAY_DEPTH = 0.24 mm = 2 x 0.12 mm layers -> 1.05 - 0.24 = 0.81 mm >= 0.80 mm!)
    # Tight 0.04 mm co-print AMS clearance (zero 0.15 mm overhang rim sliver while keeping B-Rep strictly disjoint!)
    bx1, by1, bx2, by2 = BELLY_CLIP_XY
    belly_pocket = single_solid(
        oval_prism_z(6.40, 31.50, 7.50, 14.40, 0.0, OUTER_Z - INLAY_DEPTH, OUTER_Z + 0.50).intersect(
            box_at(bx1, by1, OUTER_Z - INLAY_DEPTH - 0.05, bx2, by2, OUTER_Z + 0.60)
        ),
        "belly_pocket",
    )
    belly_inlay_part = single_solid(
        oval_prism_z(6.40, 31.50, 7.46, 14.36, 0.0, OUTER_Z - INLAY_DEPTH, OUTER_Z).intersect(
            box_at(bx1 + 0.04, by1 + 0.04, OUTER_Z - INLAY_DEPTH, bx2 - 0.02, by2 - 0.04, OUTER_Z)
        ),
        "belly_inlay_part",
    )

    spot_pockets = []
    spot_parts = []
    for sx, sy, rx, ry, ang in DORSAL_SPOTS:
        spot_pockets.append(oval_prism_z(sx, sy, rx + 0.04, ry + 0.04, ang, OUTER_Z - INLAY_DEPTH, OUTER_Z + 0.50))
        spot_parts.append(oval_prism_z(sx, sy, rx, ry, ang, OUTER_Z - INLAY_DEPTH, OUTER_Z))

    hollow = full_outer
    for cname, cut in (
        [
            ("cav_main", cav_main),
            ("cav_pcb_corners", cav_pcb_corners),
            ("cav_b2_west", cav_b2_west),
            ("cav_b2_lip", cav_b2_lip),
            ("cav_disp_cg", cav_disp_cg),
            ("cav_disp_oled", cav_disp_oled),
            ("cav_north_fcu", cav_north_fcu),
            ("cav_south_fcu", cav_south_fcu),
            ("cav_cam_trim", cav_cam_trim),
            ("cav_j1_inner", cav_j1_inner),
            ("cav_j1_step_clear", cav_j1_step_clear),
            ("cav_j1_relief", cav_j1_relief),
            ("sw3_outer_slot", sw3_outer_slot),
            ("sw3_slide_track", sw3_slide_track),
            ("sw3_track_roof_chamfer", sw3_track_roof_chamfer),
            ("belly_pocket", belly_pocket),
        ]
        + [(f"sw_cut_{i}", c) for i, c in enumerate(sw_cuts)]
        + [(f"spot_pocket_{i}", c) for i, c in enumerate(spot_pockets)]
    ):
        hollow = cut_clean(hollow, cut, cname, require_cut=True)

    # 5.3 Split into:
    #     - ENC-11 Monolithic Front Cover-Glass Bezel Frame [0.00..1.50] (prints MATING-FACE-DOWN with unbroken
    #       Z=1.50 plane flat on PEI: 691 mm^2 2-loop bed contact, 2.050 mm W/E bed rails [>=1.500 mm top rim],
    #       0.00 mm^2 outward chamfer & 0.00 mm^2 >45-deg overhang, 0 fragile sub-nozzle pins, 0 J1 sliver nick;
    #       self-centers to +/-0.15 mm on DISP1 33.60x41.20x1.50 cover glass & flush 38.00x55.40 ENC-01 rim via
    #       0.05 mm HW-07 3M 467MP PSA!)
    #     - ENC-01 Front Mid-Frame [1.55..4.17] (+ dowels/tongue; sits dead-flat on Z_bed=0 @ Z=1.55, unbroken
    #       >=0.85 mm north/south floor with zero thin pinhole roofs, 0.00 mm^2 rim overhang!)
    #     - ENC-02 Deep Rear Cup [4.17..14.00] (sits dead-flat on Z_bed=0 @ Z=14.00, 0.00 mm^2 boss/lug overhang!)
    front_bezel_frame = cut_clean(
        hollow, box_at(-15.0, -15.0, 1.50, 55.0, 75.0, OUTER_Z + 5.0), "split_front_bezel_frame", True
    )
    front_shell = cut_clean(
        cut_clean(hollow, box_at(-15.0, -15.0, SPLIT_Z, 55.0, 75.0, OUTER_Z + 5.0), "split_front_top", True),
        box_at(-15.0, -15.0, -5.0, 55.0, 75.0, 1.55),
        "split_front_bot",
        True,
    )
    rear_shell = cut_clean(hollow, box_at(-15.0, -15.0, -5.0, 55.0, 75.0, SPLIT_Z), "split_rear", True)

    # 5.3b R1 P1-1 + Rev A.1e Zero-Support Drop-In Gates for SW1, SW2, SW4 & SW3 on ENC-02 + matching positive
    #      vertical closure tongues on ENC-01 (prints straight +Z on ENC-01 & open-top on ENC-02 -> 0.00 mm^2
    #      overhang AND 0 floating islands on ALL 4 east-wall apertures!):
    for bname, _, sy, blen, fpad, _, _ in btn_defs:
        phalf = round(0.5 * blen + fpad + 0.15, 3)
        rear_shell = cut_clean(
            rear_shell,
            box_at(36.55, sy - phalf, SPLIT_Z - 0.05, CORE_X2 + 0.60, sy + phalf, 5.55),
            f"{bname}_dropin_gate",
            require_cut=True,
        )
        tab_half = round(phalf - 0.12, 3)  # 0.12 mm/side Y slip fit to ENC-02!
        btn_closure_tab = box_at(37.00, sy - tab_half, 3.80, CORE_X2, sy + tab_half, 5.45)
        front_shell = fuse_connected(front_shell, btn_closure_tab, f"{bname}_closure_tab", min_gain_mm3=2.0)

    rear_shell = cut_clean(
        rear_shell,
        box_at(35.60, sw3_y - 5.47, SPLIT_Z - 0.05, 37.00, sw3_y + 5.47, 5.25),
        "sw3_dropin_track_gate",
        require_cut=True,
    )
    rear_shell = cut_clean(
        rear_shell,
        box_at(36.90, sw3_y - 3.53, SPLIT_Z - 0.05, CORE_X2 + 0.60, sw3_y + 3.53, 5.75),
        "sw3_dropin_nub_gate",
        require_cut=True,
    )
    # R1 P1-2: Internal stem-tip relief on ENC-01 closure-tongue outer lip clears full datasheet K3-1311S-F1
    # (C2911497) L=2.0 +/- 0.2 mm stem (X_max=37.05 nom / 37.25 WC, Z=[5.31..6.47]) across dy in [-1.70, +1.70]
    # and PCBA -Z drop-in while keeping 0.50 mm outer cheek [37.30..37.80] and full 6-DOF ENC-10 capture!
    sw3_closure_tongue = single_solid(
        box_at(36.66, sw3_y - 3.41, 3.80, CORE_X2, sw3_y + 3.41, 5.20).fuse(
            box_at(37.30, sw3_y - 3.41, 5.15, CORE_X2, sw3_y + 3.41, 5.70)
        ),
        "sw3_closure_tongue",
    )
    front_shell = fuse_connected(front_shell, sw3_closure_tongue, "sw3_closure_tongue", min_gain_mm3=5.0)

    # 5.4 Integral Bare-Perimeter Rigid PCB Datum Shelves (ENC-01) & Hold-Down Columns (ENC-02) — closes ME-09 + P2-2 + Rev A.1d P1-CAD-2!
    #     Opposing faces Z = [4.160, 5.310] -> 1.150 mm rigid seat gap (was 1.030 mm) clears JLCPCB 1.00 +/- 0.10 mm
    #     max-spec 1.10 mm PCB + 0.05 mm FDM Z tolerance with 0.000 mm^3 crush; MK1/SPK1/CAM1 Poron pads preload nominal/thin boards.
    pcb_front_seat_z = round(PCB_Z_F - 0.01, 3)  # 4.160 mm
    pcb_rear_seat_z = round(PCB_Z_B + 0.14, 3)   # 5.310 mm -> 1.150 mm rigid PCB Z-seat clearance!
    for sname, x1, y1, x2, y2, z_bot in FRONT_PCB_DATUM_SHELVES:
        shelf = box_at(x1, y1, z_bot, x2, y2, pcb_front_seat_z)
        front_shell = fuse_connected(front_shell, shelf, f"front_datum_{sname}", min_gain_mm3=0.20)

    for sname, x1, y1, x2, y2 in REAR_PCB_HOLDDOWNS:
        col = box_at(x1, y1, pcb_rear_seat_z, x2, y2, INNER_Z + 0.15)
        rear_shell = fuse_connected(rear_shell, col, f"rear_holddown_{sname}", min_gain_mm3=1.00)

    # 5.5 Integral Rear-Shell Functional Features (every single fuse verified connected — ZERO dropped islands!)
    # A. SPK1 Acoustic Chamber Chimney (P1-M2: rim at Z=8.55 mm -> 0.70 mm gap = 30.0% compression on 1.00 mm Poron!
    #    1.30 mm chimney wall -> 0.80 mm continuous perimeter sealing land on 14.6x7.6 mm gasket; 15x holes drilled AFTER fuse!)
    spk_outer = box_at(spk_x - 7.80, spk_y - 4.30, 8.55, spk_x + 7.80, spk_y + 4.30, INNER_Z + 0.15)
    spk_inner = box_at(spk_x - 6.50, spk_y - 3.00, 8.40, spk_x + 6.50, spk_y + 3.00, INNER_Z + 0.25)
    spk_chamber = single_solid(spk_outer - spk_inner, "spk_chamber")
    rear_shell = fuse_connected(rear_shell, spk_chamber, "spk_chamber", min_gain_mm3=50.0)

    # Drill all 15x D1.20 mm SPK1 rear grille holes AFTER fusing spk_chamber (closes ME-11 0% OAR bug!)
    spk_grille_centers: list[tuple[float, float]] = []
    for dy in SPK1_GRILLE_DY:
        for dx in SPK1_GRILLE_DX:
            gx, gy = round(spk_x + dx, 3), round(spk_y + dy, 3)
            spk_grille_centers.append((gx, gy))
            hole = cyl_z(gx, gy, SPK1_GRILLE_HOLE_R, INNER_Z - 0.50, OUTER_Z + 0.50)
            rear_shell = cut_clean(rear_shell, hole, f"spk_hole_{gx}_{gy}", require_cut=True)

    # A2. Integral CAM1 Concentric Optical Turret & Positive 0.83 mm -Z Quartz Shelf (Slim B Rev A.1c + P3-2!):
    #     Fused directly from INNER_Z=12.95 (100% support-free face-down print!), Z_min=8.00 (+0.15 mm clear of SPK1 Z=7.85!)
    cam_turret_raw = rounded_rect_prism(0.88, 0.88, 11.80, 11.75, 1.40, 8.00, INNER_Z + 0.15)
    cam_b2_west_guard = box_at(0.68, B2_WEST_RECESS[1] - 0.02, 7.90, 1.00, 11.90, INNER_Z + 0.25)
    cam_b2_lip_guard = box_at(0.68, B2_LID_LIP_RECESS[1] - 0.02, INNER_Z, B2_LID_LIP_RECESS[2] + 0.02, 11.90, INNER_Z + 0.25)
    cam_turret_blk = single_solid(cam_turret_raw - cam_b2_west_guard - cam_b2_lip_guard, "cam1_turret_blk")
    rear_shell = fuse_connected(rear_shell, cam_turret_blk, "cam1_optical_turret", min_gain_mm3=80.0)
    # 42.6-deg self-supporting conical quartz stop seat (R=4.08 @ Z=13.06 -> R=3.50 @ Z=12.45):
    #   - 0.00 mm^2 >45-deg overhang on face-down print!
    #   - At Z=13.00 (cam_quartz bottom, R=4.00), cone radius is 4.006 mm > 4.000 mm -> 0.000 mm^3 overlap & seats @ Z=12.99!
    cam_quartz_seat_cut = single_solid(
        cyl_z(cam_cx, cam_cy, cam_win_pocket_r, 13.08, OUTER_Z + 0.50).fuse(
            cone_z(cam_cx, cam_cy, cam_bore_r, cam_win_pocket_r, 12.45, 13.08)
        ),
        "cam1_quartz_seat_cone",
    )
    rear_shell = cut_clean(rear_shell, cam_quartz_seat_cut, "cam1_quartz_seat", True)
    rear_shell = cut_clean(
        rear_shell, cyl_z(cam_cx, cam_cy, cam_bore_r, 12.05, OUTER_Z + 0.50), "cam1_clear_bore", True
    )
    rear_shell = cut_clean(
        rear_shell, cyl_z(cam_cx, cam_cy, 4.35, 7.90, 12.15), "cam1_baffle_socket", True
    )
    rear_shell = cut_clean(
        rear_shell,
        box_at(cam_cx - 4.35, cam_cy - 4.35, 7.90, cam_cx + 4.35, cam_cy + 4.35, 10.82),
        "cam1_base_cradle",
        True,
    )
    rear_shell = cut_clean(
        rear_shell, box_at(4.05, cam_cy, 7.90, 10.75, 11.90, 9.92), "cam1_south_fpc_gate", True
    )

    # B. MK1 Sealed Acoustic L-Tunnel Boss (P1-M1 + P3-8: D0.80 mm FDM-printable bore -> 0.63-0.75 mm printed bore;
    #    MK1_DUCT_Z=6.80 gives 0.85 mm >= 0.80 mm solid floor [5.55..6.40] below D0.80 mm duct; 0.38 mm gap Z=[5.17..5.55]
    #    compresses 1x 0.50 mm B0BRC2CX72 Poron ring 24.0%; south face Y=3.48 gives +0.07 mm clear to SPK1 Y=3.55!)
    mk1_boss = rounded_rect_prism(mk1_px - 1.45, 0.85, mk1_px + 1.45, 3.48, 0.80, 5.55, INNER_Z + 0.15)
    rear_shell = fuse_connected(rear_shell, mk1_boss, "mk1_sealed_boss", min_gain_mm3=15.0)
    rear_shell = cut_clean(
        rear_shell, cyl_y(mk1_px, CORE_Y1 - 0.50, mk1_py + 0.05, MK1_DUCT_Z, MK1_DUCT_R), "mk1_duct_y", require_cut=True
    )
    rear_shell = cut_clean(
        rear_shell, cyl_z(mk1_px, mk1_py, MK1_DUCT_R, 5.45, MK1_DUCT_Z + 0.05), "mk1_duct_z", require_cut=True
    )

    # C. BT1 Integral Non-Bridging C-Frame Retention Cradle (0.80 mm walls, Z=[9.65..12.95], fused to INNER_Z!)
    #    N/S ribs start at X=7.50 (+0.80 mm east of Slim B B2 lip X<=6.70); east rib at X=27.15 locks BT1 against
    #    2x0.50 mm HW-05 lateral west Poron strip (30.0-37.0% real compression!).
    bx1, by1, bx2, by2 = BT1_BAY_INNER_XY  # (0.98, 12.55, 27.15, 50.05)
    rw = BT1_RIB_WALL                       # 0.80 mm
    bt1_rib_n  = box_at(7.50, by1 - rw, 9.65, bx2 + rw, by1,      INNER_Z + 0.15)  # Y=[11.75..12.55]
    bt1_rib_e  = box_at(bx2,  by1 - rw, 9.65, bx2 + rw, by2 + rw, INNER_Z + 0.15)  # X=[27.15..27.95]
    bt1_rib_sw = box_at(7.50, by2,      9.65, 11.40,    by2 + rw, INNER_Z + 0.15)  # Y=[50.05..50.85]
    bt1_rib_se = box_at(21.80, by2,     9.65, bx2 + rw, by2 + rw, INNER_Z + 0.15)  # Y=[50.05..50.85]
    for rname, rsolid in [
        ("bt1_rib_north", bt1_rib_n),
        ("bt1_rib_east",  bt1_rib_e),
        ("bt1_rib_sw",    bt1_rib_sw),
        ("bt1_rib_se",    bt1_rib_se),
    ]:
        rear_shell = fuse_connected(rear_shell, rsolid, rname, min_gain_mm3=4.0)

    # D. M1 (LEADER LD0832AA-0099F) Raised Rear-Lid Circular Haptic Cradle @ (32.275, 23.50) (closes ME-04)
    mx, my = M1_CRADLE_XY
    m1_ring_raw = (
        cyl_z(mx, my, M1_CRADLE_ID * 0.5 + 1.00, M1_CRADLE_Z[0], INNER_Z + 0.15)
        - cyl_z(mx, my, M1_CRADLE_ID * 0.5, M1_CRADLE_Z[0] - 0.10, INNER_Z + 0.25)
    )
    m1_clip = box_at(bx2 + 0.05, my - 5.20, M1_CRADLE_Z[0] - 0.10, CAV_X2 + 0.20, my + 5.20, INNER_Z + 0.20)
    m1_tab_gate = box_at(mx - 2.10, my - 6.00, M1_CRADLE_Z[0] - 0.20, mx + 2.10, my, INNER_Z + 0.30)
    m1_cradle = m1_ring_raw.intersect(m1_clip) - m1_tab_gate
    for idx, arc in enumerate(m1_cradle.solids()):
        rear_shell = fuse_connected(rear_shell, arc, f"m1_cradle_arc_{idx}", min_gain_mm3=2.0)

    # E. P2-M5: 3x Integral East/SE Coax Stowage Channel Guide Ribs
    coax_lug_1 = box_at(33.40, 13.00, 8.75, CAV_X2 + 0.20, 14.60, INNER_Z + 0.15)
    coax_lug_2 = box_at(33.40, 38.40, 8.75, CAV_X2 + 0.20, 39.80, INNER_Z + 0.15)
    coax_lug_3 = box_at(33.40, 45.20, 9.15, CAV_X2 + 0.20, 46.80, INNER_Z + 0.15)
    rear_shell = fuse_connected(rear_shell, coax_lug_1, "coax_guide_north", min_gain_mm3=2.0)
    rear_shell = fuse_connected(rear_shell, coax_lug_2, "coax_guide_mid", min_gain_mm3=2.0)
    rear_shell = fuse_connected(rear_shell, coax_lug_3, "coax_guide_se", min_gain_mm3=2.0)

    # F. P2-4: Integral Support-Free ENC-10 (SW3) Inboard Capture Guide Rail (fused to INNER_Z=12.95, 0.80 mm solid wall
    #    X=[34.86..35.66], Y=[29.00..38.00], Z=[6.80..12.95]: 0.140 mm capture gap to ENC-10 keeper X=35.80, clears SW3
    #    body Z<=6.61 by +0.19 mm, M1 cradle Y<=28.65 by +0.35 mm, coax_lug_2 Y>=38.40 by +0.40 mm — eliminates 0.71 mm float!)
    sw3_inboard_rail = box_at(34.86, 29.00, 6.80, 35.66, 38.00, INNER_Z + 0.15)
    rear_shell = fuse_connected(rear_shell, sw3_inboard_rail, "sw3_inboard_guide_rail", min_gain_mm3=10.0)

    # 5.6 4x M1.6x6.0 mm 18-8 SS Phillips No. 0 Screws (92000A004) + M1.6x3.0 mm Brass Heat-Set Inserts (92120A150)
    m16_screws: list[bd.Solid] = []
    m16_inserts: list[bd.Solid] = []
    fastener_audit: dict[str, dict] = {}
    b2_rect = (B2_LID_LIP_RECESS[0], B2_LID_LIP_RECESS[1], B2_LID_LIP_RECESS[2], B2_LID_LIP_RECESS[3])

    for fname, fx, fy in FASTENER_SPECS:
        # ENC-01 integral D4.36 mm boss/shear-dowel column (Z=[1.65..6.20]) + D2.18 mm blind insert bore (Z=[2.60..6.30])
        tab = cyl_z(fx, fy, M16_TAB_R, M16_BOSS_Z[0] + 0.20, M16_TAB_Z_TOP)
        bore = cyl_z(fx, fy, M16_INSERT_BORE_R, M16_BORE_Z_BOT, M16_TAB_Z_TOP + 0.10)
        front_shell = fuse_connected(front_shell, tab, f"{fname}_tab", min_gain_mm3=5.0)
        front_shell = cut_clean(front_shell, bore, f"{fname}_insert_bore", require_cut=True)

        # ENC-02 mating D4.66 mm dowel socket + D1.85 mm screw clearance + D3.60 mm FLAT-SHOULDER pan-head counterbore
        # at Z = 9.20 mm using the standard zero-support FDM 2-layer sequential stepped bridge:
        #   - Z=[9.20..14.00] (Z_bed=[0.00..4.80]): open D3.60 mm counterbore -> TRUE FLAT 90-deg bearing shoulder at
        #     Z = 9.20 mm for McMaster 92000A004 flat-underside pan head (ISO 7045 d_k=2.90..3.20 mm; zero hoop wedging!)
        #   - Z=[8.96..9.20]  (Z_bed=[4.80..5.04], 2 layers): 3.60 x 1.85 mm straight-bridged slot (<= 1.85 mm span!)
        #   - Z=[8.72..8.96]  (Z_bed=[5.04..5.28], 2 layers): 1.85 x 1.85 mm orthogonal bridge square (<= 1.85 mm span!)
        #   - Z=[6.20..8.72]  (Z_bed=[5.28..7.80]): open D1.85 mm screw clearance bore (zero supports, zero punch-through!)
        sock = cyl_z(fx, fy, M16_SOCK_R, SPLIT_Z - 0.05, M16_TAB_Z_TOP + 0.10)
        clr = cyl_z(fx, fy, M16_CLEAR_R, M16_TAB_Z_TOP, 8.74)
        step1_slot = single_solid(
            box_at(fx - M16_CBORE_R, fy - M16_CLEAR_R, 8.96, fx + M16_CBORE_R, fy + M16_CLEAR_R, 9.22)
            & cyl_z(fx, fy, M16_CBORE_R, 8.95, 9.23),
            f"{fname}_step1_slot",
        )
        step2_sq = box_at(fx - M16_CLEAR_R, fy - M16_CLEAR_R, 8.72, fx + M16_CLEAR_R, fy + M16_CLEAR_R, 8.98)
        cbore = single_solid(
            cyl_z(fx, fy, M16_CBORE_R, M16_CBORE_Z, M16_BOSS_Z[1] + 0.50).fuse(step1_slot).fuse(step2_sq),
            f"{fname}_cbore_stepped_bridge",
        )
        rear_shell = cut_clean(rear_shell, sock, f"{fname}_sock", require_cut=True)
        rear_shell = cut_clean(rear_shell, clr, f"{fname}_clear", require_cut=True)
        rear_shell = cut_clean(rear_shell, cbore, f"{fname}_cbore", require_cut=True)

        # Modeled M1.6x3.0 brass heat-set insert sleeve + M1.6x6.0 stainless screw (non-overlapping mated gauge)
        ins = single_solid(
            cyl_z(fx, fy, M16_INSERT_BORE_R - 0.01, M16_INSERT_Z[0], M16_INSERT_Z[1])
            - cyl_z(fx, fy, 0.82, M16_INSERT_Z[0] - 0.05, M16_INSERT_Z[1] + 0.05),
            f"{fname}_insert",
        )
        m16_inserts.append(ins)
        shank_bot = round(M16_CBORE_Z - M16_SHANK_LEN, 3)  # 3.05 mm
        screw = single_solid(
            cyl_z(fx, fy, 0.80, shank_bot, M16_CBORE_Z + 0.02).fuse(
                cyl_z(fx, fy, M16_HEAD_R, M16_CBORE_Z + 0.02, M16_CBORE_Z + 0.02 + M16_HEAD_H)
            ),
            f"{fname}_screw",
        )
        m16_screws.append(screw)

        d_ant2_ctr = dist_point_to_rect(fx, fy, *ANT2_KEEPOUT)
        d_b2_ctr = dist_point_to_rect(fx, fy, *b2_rect)
        d_ant2_metal = round(d_ant2_ctr - max(M16_HEAD_R, M16_INSERT_OD_R), 2)
        d_b2_metal = round(d_b2_ctr - max(M16_HEAD_R, M16_INSERT_OD_R), 2)
        if d_ant2_metal < ANT2_METAL_MIN_CLEAR_MM:
            raise RuntimeError(f"{fname} violates ANT2 RF keepout: {d_ant2_metal} < {ANT2_METAL_MIN_CLEAR_MM} mm")
        if d_b2_metal < B2_METAL_MIN_CLEAR_MM:
            raise RuntimeError(f"{fname} violates B2 RF keepout: {d_b2_metal} < {B2_METAL_MIN_CLEAR_MM} mm")

        # Inner dowel-socket & counterbore walls to main cavity (both >= 0.80 mm!)
        d_cav_ctr = dist_point_to_rect(fx, fy, CAV_X1, CAV_Y1, CAV_X2, CAV_Y2)
        sock_outer_wall = round(M16_BOSS_OUTER_R - M16_SOCK_R, 3)
        sock_inner_wall = round(d_cav_ctr - M16_SOCK_R, 3)
        if min(sock_outer_wall, sock_inner_wall) < 0.80:
            raise RuntimeError(
                f"{fname} dowel-socket wall < 0.80 mm: outer={sock_outer_wall}, inner={sock_inner_wall}"
            )
        fastener_audit[fname] = {
            "center_xy_mm": [fx, fy],
            "screw_sku": "HW-01 McMaster 92000A004 M1.6x6.0mm 18-8 SS Pan Head Phillips (No. 0)",
            "insert_sku": "HW-02 McMaster 92120A150 M1.6x3.0mm Brass Heat-Set (<=2.20mm hole)",
            "shank_mm": M16_SHANK_LEN,
            "engagement_mm": round(M16_INSERT_Z[1] - shank_bot, 2),
            "engagement_diameters": round((M16_INSERT_Z[1] - shank_bot) / 1.60, 2),
            "bottoming_margin_mm": round(shank_bot - M16_BORE_Z_BOT, 2),
            "boss_annular_wall_mm": round(M16_TAB_R - M16_INSERT_BORE_R, 3),
            "dowel_sock_outer_wall_mm": sock_outer_wall,
            "dowel_sock_inner_wall_to_cav_mm": sock_inner_wall,
            "cbore_outer_wall_mm": round(M16_BOSS_OUTER_R - M16_CBORE_R, 2),
            "cbore_inner_wall_to_cav_mm": round(d_cav_ctr - M16_CBORE_R, 2),
            "blind_floor_mm": round(M16_BORE_Z_BOT - M16_BOSS_Z[0], 2),
            "clamp_web_mm": round(M16_CBORE_Z - (M16_TAB_Z_TOP + 0.10), 2),
            "ant2_keepout_metal_clear_mm": d_ant2_metal,
            "b2_fpc_metal_clear_mm": d_b2_metal,
        }

    # 5.7 Separate Printed Trim, Optical Baffle, Quartz Window, 3x Captive Buttons & Captive Slotted SW3 Cap
    # ENC-05 Cream CAM1 Outer Trim Ring: r=[4.12..4.94] (0.82 mm >= 0.80 mm radial wall!), Z=[13.20..14.00]
    # (0.80 mm >= 0.80 mm axial thickness!), ID=8.24 mm > D8.16 mm quartz seat so HW-03 installs top-in from +Z!
    cam_trim = single_solid(
        cyl_z(cam_cx, cam_cy, 4.94, 13.20, OUTER_Z) - cyl_z(cam_cx, cam_cy, 4.12, 13.15, OUTER_Z + 0.10),
        "cam_trim",
    )

    # HW-03 D8.00 x 1.00 mm AR fused-quartz optical disc (flush top-in Z=[13.00..14.00], seated on 0.83 mm shelf Z=[12.15..12.98])
    cam_quartz = cyl_z(cam_cx, cam_cy, 4.00, 13.00, OUTER_Z)

    # ENC-06 Matte-Black CAM1 Anti-Glare Optical Baffle (P1-M3 positive stepped square-to-round retention flange!):
    cam_baffle_barrel = cyl_z(cam_cx, cam_cy, 4.25, 9.94, 12.09)
    cam_baffle_flange = rounded_rect_prism(
        cam_cx - 4.25, cam_cy - 4.25, cam_cx + 4.25, cam_cy + 4.25, 1.00, 9.94, 10.76
    )
    cam_baffle = single_solid(
        cam_baffle_barrel.fuse(cam_baffle_flange) - cyl_z(cam_cx, cam_cy, 3.40, 9.88, 12.15),
        "cam_baffle",
    )

    # ENC-07/08/09 Captive Side Tactile Button Caps (closes ME-13 + R1 P0 + R2 P1-2 no-brim ASA bed adhesion):
    #   - Prints -Z-down (rx=0, ry=0, Z=5.60 dead-flat on Z_bed=0.00, H=2.70 mm, AR=0.79..0.90 < 1.0!):
    #     full solid 1.97 x (3.40/3.20/3.00) mm rectangular base = 6.70 / 6.30 / 5.91 mm^2 raw bed contact
    #     (>= 4.77 mm^2 post-0.12-mm elephant-foot, >= 1.73 mm min width = 4 full extrusion loops -> rock-solid no-brim!).
    #   - cap_pill X=[36.68..38.65] (1.97 mm solid, +0.85 mm proud < ENC-10 0.90 mm), Z=[5.60..7.30] (+0.06 mm pre-gap
    #     to X=36.62 EVQP7C01P stem); top +Z outer edge chamfered 0.30 mm while -Z bed base stays full-width flat.
    #   - cap_flange X=[36.06..36.92] (0.86 mm >= 0.80 mm solid X), Z=[7.30..8.30] (+0.85 mm positive +Z retention above
    #     Z_slot_top=7.45) joined by a 43.65-deg self-supporting underside ramp (Z=6.65..7.30, dx=0.62/dz=0.65 -> 0.00 mm^2
    #     >45-deg overhang, staying +0.11 mm above SW1/2/4 body Z=6.54 across full 0.59 mm -X stem compression!).
    btn_parts: dict[str, tuple[bd.Solid, str, int, bool]] = {}
    for bname, _, sy, blen, fpad, bcol, slot in btn_defs:
        cap_pill = box_at(36.68, sy - 0.5 * blen, 5.60, CORE_X2 + 0.85, sy + 0.5 * blen, 7.30)
        top_press_edges = [
            e for e in cap_pill.edges()
            if e.center().X > CORE_X2 + 0.80 and e.center().Z > 7.00 and abs(e.center().Y - sy) < 0.05
        ]
        cap_pill = single_solid(cap_pill.chamfer(0.30, None, top_press_edges), f"{bname}_pill")
        fhalf = round(0.5 * blen + fpad, 3)
        cap_flange = box_at(36.06, sy - fhalf, 7.30, 36.92, sy + fhalf, 8.30)
        with bd.BuildPart() as _bp_bramp:
            pl_r = bd.Plane(origin=(0.0, sy + fhalf, 0.0), x_dir=(1, 0, 0), z_dir=(0, -1, 0))
            with bd.BuildSketch(pl_r):
                bd.Polygon([(36.68, 6.65), (36.92, 6.65), (36.92, 7.32), (36.06, 7.32), (36.06, 7.30)], align=None)
            bd.extrude(amount=2.0 * fhalf)
        flange_ramp = single_solid(_bp_bramp.part, f"{bname}_ramp")
        btn_solid = single_solid(cap_pill.fuse(cap_flange).fuse(flange_ramp), bname)
        btn_parts[bname] = (btn_solid, bcol, slot, True)

    # ENC-10 Captive Full-Shutter SW3 3-Pos Privacy Slider Cap (closes ME-02 + P2-4 + Rev A.1d +/-1.93 mm drive):
    #   - Monolithic keeper X=[35.80..36.86] (1.06 mm >= 0.80 mm solid X, 0.14 mm to outer lip 37.00 & 0.14 mm to
    #     inboard guide rail 35.66! 36.55 - 35.80 = 0.75 mm STEP & 1.25 mm -F1 fork engagement!),
    #     Y=sw3_y+/-5.33 (10.66 mm -> occludes 7.06 mm outer slot across +/-1.80 mm independent WC drive; note
    #     0.05 x 0.15 mm knob-clearance running slit at Z=[5.70..5.85] beneath the nub),
    #     Z=[5.38..8.60] (0.180 mm Z clear to track [5.20..8.78] on BOTH -Z and +Z; +0.32 -Z & +0.70 +Z retention!).
    #   - Rounded-rect grip nub X=[36.80..38.70] (0.90 mm proud), Y=sw3_y+/-1.60 (3.20 mm, R=0.25 -> 0.85 mm Y flank
    #     walls >= 0.80 mm & 0.60 mm bottom cheek eliminating semicircular knife-edge), Z=[5.85..7.75] (1.90 mm).
    #   - Fork socket ceiling chamfered at 43.6 deg (X=37.45..37.87) so flat bridge shrinks to 0.70 mm (<2 nozzle widths!)
    #     while preserving 38.70 - 37.87 = 0.83 mm >= 0.80 mm solid outer nub wall.
    sw3_keeper = box_at(35.80, sw3_y - 5.33, 5.38, 36.86, sw3_y + 5.33, 8.60)
    sw3_nub = rounded_rect_prism_x(36.80, CORE_X2 + 0.90, sw3_y, sw3_slot_z_ctr, 3.20, 1.90, 0.25)
    with bd.BuildPart() as _bp_s3r:
        pl = bd.Plane(origin=(0.0, 0.0, 5.30), x_dir=(1, 0, 0), z_dir=(0, 0, 1))
        with bd.BuildSketch(pl):
            bd.Polygon(
                [
                    (35.75, sw3_y - 0.75),
                    (37.40, sw3_y - 0.75),
                    (37.72, sw3_y - 0.45),
                    (37.72, sw3_y + 0.45),
                    (37.40, sw3_y + 0.75),
                    (35.75, sw3_y + 0.75),
                ],
                align=None,
            )
        bd.extrude(amount=6.53 - 5.30)
    sw3_socket = single_solid(_bp_s3r.part, "sw3_socket_chamfered")
    sw3_cap = single_solid(sw3_keeper.fuse(sw3_nub) - sw3_socket, "sw3_cap")

    spots_compound = bd.Compound(children=spot_parts)

    enclosure: dict[str, tuple] = {
        "01_front_shell_terracotta":      (front_shell,       "terracotta", 1, True),
        "02_rear_shell_terracotta":       (rear_shell,        "terracotta", 1, True),
        "03_rear_belly_inlay_cream":      (belly_inlay_part,  "cream",      2, True),
        "04_rear_dorsal_spots_sienna":    (spots_compound,    "sienna",     3, True),
        "05_cam_trim_ring_cream":         (cam_trim,          "cream",      2, True),
        "06_cam_inner_baffle_black":      (cam_baffle,        "obsidian",   4, True),
        **btn_parts,
        "10_slider_sw3_privacy_sienna":   (sw3_cap,           "sienna",     3, True),
        "11_front_bezel_frame_terracotta": (front_bezel_frame, "terracotta", 1, True),
        # Non-printed hardware included in assembly & collision audit
        "hw01_m16_screws_4x":             (bd.Compound(children=m16_screws),  "steel", 0, False),
        "hw02_m16_brass_inserts_4x":      (bd.Compound(children=m16_inserts), "brass", 0, False),
        "hw03_cam_quartz_window":         (cam_quartz,                        "glass", 0, False),
    }

    bb_shell = bd.Compound(children=[front_bezel_frame, front_shell, rear_shell]).bounding_box()
    spk_hole_area = round(len(spk_grille_centers) * math.pi * (SPK1_GRILLE_HOLE_R ** 2), 2)
    spk_diaphragm_area = 78.50  # HDK-150808ZA-8P effective diaphragm area (mm^2)

    dfm = {
        "contract_schema": CONTRACT_SCHEMA,
        "core_xy_mm": [CORE_W, CORE_H],
        "core_bounds_xy_mm": [CORE_X1, CORE_Y1, CORE_X2, CORE_Y2],
        "corner_r_mm": CORNER_R,
        "outer_z_mm": OUTER_Z,
        "inner_rear_z_mm": INNER_Z,
        "split_z_mm": SPLIT_Z,
        "pcb_z_span_mm": [PCB_Z_F, PCB_Z_B],
        "structural_side_wall_mm": round(CAV_X1 - CORE_X1, 2),
        "pcb_pocket_edge_clear_mm": round(1.25 - CAV_X1, 3),
        "pcb_pocket_corner_clear_mm": round(CAV_PCB_CORNER_R - PCB_CORNER_R, 3),
        "corner_wall_45deg_main_mm": round(CORNER_R - CAV_CORNER_R, 3),
        "corner_wall_45deg_pcb_z_mm": round(
            CORNER_R
            - (
                math.hypot(
                    (CAV_X1 + CAV_PCB_CORNER_R) - (CORE_X1 + CORNER_R),
                    (CAV_Y1 + CAV_PCB_CORNER_R) - (CORE_Y1 + CORNER_R),
                )
                + CAV_PCB_CORNER_R
            ),
            3,
        ),
        "rear_wall_solid_mm": round(REAR_WALL, 2),
        "rear_wall_behind_inlay_mm": round(REAR_WALL - INLAY_DEPTH, 2),
        "inlay_depth_mm": INLAY_DEPTH,
        "rear_wall_behind_b2_lip_mm": round(OUTER_Z - B2_LID_LIP_RECESS[5], 2),
        "west_wall_behind_b2_mm": round(B2_WEST_RECESS[0] - CORE_X1, 2),
        "front_bezel_ledge_min_mm": round(2.40 - 1.55, 2),
        "disp_se_touch_fpc_to_pcb_z_f_mm": round(PCB_Z_F - DISP_SE_TOUCH_FPC[5], 3),
        "min_local_pocket_wall_mm": 0.80,
        "min_boss_annular_wall_mm": min(v["boss_annular_wall_mm"] for v in fastener_audit.values()),
        "min_dowel_socket_wall_mm": min(
            min(v["dowel_sock_outer_wall_mm"], v["dowel_sock_inner_wall_to_cav_mm"]) for v in fastener_audit.values()
        ),
        "min_cbore_wall_mm": min(
            min(v["cbore_outer_wall_mm"], v["cbore_inner_wall_to_cav_mm"]) for v in fastener_audit.values()
        ),
        "lanyard_min_wall_mm": 1.50,
        "lanyard_bore_dia_mm": 2.20,
        "lanyard_center_xy_mm": [-1.80, 45.00],
        "button_retaining_lip_mm": 0.80,
        "button_flange_x_wall_mm": round(36.92 - 36.06, 2),
        "button_slot_clearance_mm": 0.15,
        "dowel_slip_clearance_mm": round(M16_SOCK_R - M16_TAB_R, 2),
        "envelope_with_lugs_mm": [round(bb_shell.size.X, 2), round(bb_shell.size.Y, 2), round(bb_shell.size.Z, 2)],
        "j1_z_center_mm": J1_Z_CENTER,
        "j1_aperture_wh_mm": list(J1_APERTURE_WH),
        "j1_overmold_relief_wh_mm": list(J1_OVERMOLD_WH),
        "j1_overmold_relief_depth_mm": J1_OVERMOLD_DEPTH,
        "j1_overmold_relief_floor_y_mm": round(CORE_Y2 - J1_OVERMOLD_DEPTH, 3),
        "j1_main_relief_wall_mm": round((CORE_Y2 - J1_OVERMOLD_DEPTH) - CAV_MAIN_Y2, 3),
        "j1_flank_pcb_groove_wall_mm": round((CORE_Y2 - J1_OVERMOLD_DEPTH) - CAV_Y2, 3),
        "j1_standoff_to_datasheet_mouth_mm": round((CORE_Y2 - J1_OVERMOLD_DEPTH) - (fps["J1"]["y"] + 7.25), 3),
        "j1_standoff_to_step_placeholder_mm": round((CORE_Y2 - J1_OVERMOLD_DEPTH) - 53.915, 3),
        "front_shell_min_x_mm": round(front_shell.bounding_box().min.X, 3),
        "front_bezel_z_span_mm": [0.00, 1.50],
        "front_bezel_min_bed_rail_mm": round(1.85 - CORE_X1, 3),
        "front_bezel_min_top_rail_mm": round(1.85 - (CORE_X1 + 0.55), 3),
        "front_bezel_print_flipped_z150_down": True,
        "lanyard_z_span_mm": [tail_z1, tail_z2],
        "cam1_quartz_z_span_mm": [13.00, OUTER_Z],
        "cam1_quartz_stop_shelf_z_mm": round(12.98 - 12.15, 2),
        "cam1_quartz_stop_lip_radial_mm": round(4.00 - cam_bore_r, 2),
        "cam1_clear_bore_dia_mm": round(2.0 * cam_bore_r, 2),
        "cam1_trim_radial_wall_mm": round(4.94 - 4.12, 2),
        "cam1_trim_axial_wall_mm": round(OUTER_Z - 13.20, 2),
        "cam1_trim_backing_wall_mm": round(13.20 - 12.15, 2),
        "cam1_baffle_id_od_mm": [6.80, 8.50],
        "cam1_baffle_flange_xy_mm": [8.50, 8.50],
        "cam1_baffle_flange_z_mm": [9.94, 10.76],
        "cam1_baffle_radial_wall_mm": round(4.25 - 3.40, 2),
        "cam1_baffle_z_span_mm": [9.94, 12.09],
        "cam1_turret_socket_dia_mm": 8.70,
        "cam1_turret_base_cradle_mm": [8.70, 8.70],
        "cam1_poron_pad_xy_mm": [5.20, 5.20],
        "cam1_poron_compressed_mm": round(6.91 - 2.74, 2),
        "cam1_poron_compression_pct": round(100.0 * (4.76 - (6.91 - 2.74)) / 4.76, 1),
        "sw3_keeper_x_wall_mm": round(36.86 - 35.80, 2),
        "sw3_keeper_len_y_mm": 10.66,
        "sw3_outer_slot_len_y_mm": 7.06,
        "sw3_nub_len_y_mm": 3.20,
        "sw3_outer_slot_free_travel_mm": round(3.53 - 1.60, 3),
        "sw3_track_free_travel_mm": round(7.26 - 5.33, 3),
        "sw3_track_z_clear_minus_mm": round(5.38 - 5.20, 3),
        "sw3_track_z_clear_plus_mm": round(8.78 - 8.60, 3),
        "sw3_outer_slot_z_clear_minus_mm": round(5.85 - 5.70, 3),
        "sw3_outer_slot_z_clear_plus_mm": round(7.90 - 7.75, 3),
        "sw3_inboard_rail_gap_mm": round(35.80 - 35.66, 3),
        "sw3_closure_tongue_slip_y_mm": round(3.53 - 3.41, 3),
        "sw3_nub_min_wall_mm": round(min(0.5 * (3.20 - 1.50), 7.75 - 6.53, (CORE_X2 + 0.90) - 37.72), 2),
        "pcb_z_seat_span_mm": [pcb_front_seat_z, pcb_rear_seat_z],
        "pcb_z_seat_gap_mm": round(pcb_rear_seat_z - pcb_front_seat_z, 3),
        "hw04_thickness_mm": HW04_THICKNESS_MM,
        "hw04_spec": "1-mil polyimide 0.064 mm (B006ZFNB2I) + 2-mil 3M 467MP 0.050 mm PSA (B007Y7CU6E) = 0.114 mm (< 0.160 mm WC)",
        "sw3_cap_retention_z_bot_mm": round(5.70 - 5.38, 2),
        "sw3_cap_retention_z_top_mm": round(8.60 - 7.90, 2),
        "sw3_cap_retention_z_per_side_mm": round(min(5.70 - 5.38, 8.60 - 7.90), 2),
        "sw3_socket_engagement_step_mm": round(36.55 - 35.80, 2),
        "sw3_socket_engagement_f1_2mm": round(37.05 - 35.80, 2),
        "spk1_chimney_rim_z_mm": 8.55,
        "spk1_poron_gap_mm": round(8.55 - 7.85, 2),
        "spk1_poron_compression_pct": round(100.0 * (1.00 - (8.55 - 7.85)) / 1.00, 1),
        "spk1_sealing_land_mm": round(7.30 - 6.50, 2),
        "spk1_grille_holes": len(spk_grille_centers),
        "spk1_grille_centers_xy": spk_grille_centers,
        "spk1_grille_hole_dia_mm": round(2.0 * SPK1_GRILLE_HOLE_R, 2),
        "spk1_grille_min_web_mm": 0.80,
        "spk1_grille_open_area_mm2": spk_hole_area,
        "spk1_grille_oar_pct": round(100.0 * spk_hole_area / spk_diaphragm_area, 1),
        "mk1_port_xy": [mk1_px, mk1_py],
        "mk1_duct_dia_mm": round(2.0 * MK1_DUCT_R, 2),
        "mk1_duct_z_mm": MK1_DUCT_Z,
        "mk1_boss_floor_wall_mm": round((MK1_DUCT_Z - MK1_DUCT_R) - 5.55, 2),
        "mk1_boss_z_span_mm": [5.55, INNER_Z],
        "mk1_poron_nominal_mm": 0.50,
        "mk1_poron_id_od_mm": [0.84, 2.70],
        "mk1_poron_south_web_mm": round(3.48 - (mk1_py + 0.42), 3),
        "mk1_boss_south_web_mm": round(3.48 - (mk1_py + MK1_DUCT_R), 3),
        "mk1_south_web_limit_note": (
            "Pad/component-limited: 0.56 mm total PCB span between MK1 D0.80 port south edge (Y=2.99) "
            "and SPK1 body + SPK1.1 B.Cu pad (Y=3.55). HW-09 ID tightened 1.00->0.84 mm (+21% Poron south "
            "web 0.39->0.47 mm) and ENC-02 mk1_boss south acoustic dam = 0.49 mm (+0.07 mm clear of SPK1); "
            "0.05 mm SLA recommended for crisp sub-0.5 mm acoustic dam."
        ),
        "mk1_poron_gap_mm": round(5.55 - PCB_Z_B, 2),
        "mk1_poron_compression_pct": round(100.0 * (0.50 - (5.55 - PCB_Z_B)) / 0.50, 1),
        "hw05_free_thickness_mm": 1.00,
        "hw05_lateral_gap_nom_mm": round(BT1_BOX_LP402535_MAX[0] - 0.95, 3),
        "hw05_lateral_gap_wc_mm": round((BT1_BAY_INNER_XY[2] - 0.95) - 25.50, 3),
        "hw05_lateral_compression_nom_pct": round(100.0 * (1.00 - (BT1_BOX_LP402535_MAX[0] - 0.95)) / 1.00, 1),
        "hw05_lateral_compression_wc_pct": round(100.0 * (1.00 - ((BT1_BAY_INNER_XY[2] - 0.95) - 25.50)) / 1.00, 1),
        "hw05b_south_pad_free_mm": 1.50,
        "hw05b_south_pad_gap_mm": round(7.60 - 6.59, 3),
        "hw05b_south_pad_compression_pct": round(100.0 * (1.50 - (7.60 - 6.59)) / 1.50, 1),
        "m1_cradle_center_xy": list(M1_CRADLE_XY),
        "m1_cradle_id_mm": M1_CRADLE_ID,
        "m1_cradle_wall_mm": 1.00,
        "m1_uv_tab_angle_deg": M1_UV_TAB_DEG,
        "b2_west_recess_xyz": list(B2_WEST_RECESS),
        "b2_lid_lip_recess_xyz": list(B2_LID_LIP_RECESS),
        "coax_stowage_guides": 3,
        "bt1_sku": "EEMB LP402535-PCM (320 mAh nom / 300 mAh min, UL1642/62133-2 MH20555)",
        "bt1_bay_inner_xy": list(BT1_BAY_INNER_XY),
        "bt1_rib_wall_mm": BT1_RIB_WALL,
        "pcb_front_datum_shelves": len(FRONT_PCB_DATUM_SHELVES),
        "pcb_rear_holddowns": len(REAR_PCB_HOLDDOWNS),
        "fasteners": "4x McMaster 92000A004 M1.6x6.0 mm 18-8 SS Pan Head Phillips (No. 0, HD 3.20 x HH 1.40) into 4x McMaster 92120A150 M1.6x3.0 mm brass heat-set inserts (pilot D2.18 mm <= 2.20 mm max, 1.09 mm annular wall, 3.00 mm = 1.88D engagement, 0.60 mm bottoming margin) + 4x D4.36 mm integral shear dowels (>=0.87 mm 360-deg socket wall)",
        "fastener_audit": fastener_audit,
        "nfc_features": 0,
        "ip54_55_consumables": 0,
        "sla_fdm_print_notes": {
            "sla_recommended": "JLCPCB 9000R / Imagine Black / Somos Ledo 6060 (0.05 mm layer, >=0.80 mm local / >=1.00 mm structural & boss walls PASS)",
            "fdm_recommended": "Bambu Lab X1C 0.4 mm nozzle, 0.12 mm layer, Arachne wall generator, 4-slot ASA, face-down Z=0 orientation",
        },
    }
    return enclosure, dfm


# ---------------------------------------------------------------------------
# 6. Aperture Ray-Cast Audit & Nominal / RSS / Worst-Case Z-Stackup Table
# ---------------------------------------------------------------------------
def verify_open_apertures(front_shell: bd.Solid, rear_shell: bd.Solid, dfm: dict, datums: dict) -> dict:
    """Verify SPK1 (15/15 holes), MK1 L-duct, CAM1 lens bore, J1 USB-C, and SW1..4 ports are 100% open."""
    # 1. All 15 SPK1 grille holes unobstructed from Z=8.57 (above HW-06) to OUTER_Z+0.40 (exterior)
    spk_blocked = []
    for gx, gy in dfm["spk1_grille_centers_xy"]:
        probe = cyl_z(gx, gy, 0.45, 8.57, OUTER_Z + 0.40)
        v = boolean_overlap_volume(rear_shell, probe)
        if v > 1e-4:
            spk_blocked.append([gx, gy, round(v, 5)])

    # 2. MK1 north D0.80 mm L-duct unobstructed along Y=[CORE_Y1-0.40..mk1_py] at Z=MK1_DUCT_Z and Z=[5.50..MK1_DUCT_Z]
    mpx, mpy = dfm["mk1_port_xy"]
    mk1_probe_y = cyl_y(mpx, CORE_Y1 - 0.40, mpy, MK1_DUCT_Z, 0.34)
    mk1_probe_z = cyl_z(mpx, mpy, 0.34, 5.50, MK1_DUCT_Z)
    mk1_overlap = round(
        boolean_overlap_volume(rear_shell, mk1_probe_y) + boolean_overlap_volume(rear_shell, mk1_probe_z), 5
    )

    # 3. CAM1 rear optical bore unobstructed from Z=12.10 to OUTER_Z+0.40 (r=3.40 < cam_bore_r=3.50)
    ccx, ccy = datums["cam1_center_xy"]
    cam_probe = cyl_z(ccx, ccy, 3.40, 12.10, OUTER_Z + 0.40)
    cam_overlap = round(boolean_overlap_volume(rear_shell, cam_probe), 5)

    # 4. J1 USB-C port unobstructed through front + rear shells from Y=53.50 to CORE_Y2+0.60 at J1_Z_CENTER=5.13
    j1_probe = stadium_prism_y(datums["footprints"]["J1"]["x"], 53.50, CORE_Y2 + 0.60, J1_Z_CENTER, 9.10, 3.30)
    j1_overlap = round(
        boolean_overlap_volume(front_shell, j1_probe) + boolean_overlap_volume(rear_shell, j1_probe), 5
    )

    if spk_blocked or mk1_overlap > 1e-4 or cam_overlap > 1e-4 or j1_overlap > 1e-4:
        raise RuntimeError(
            f"Blocked aperture(s): spk={spk_blocked}, mk1={mk1_overlap}, cam={cam_overlap}, j1={j1_overlap}"
        )

    return {
        "spk1_holes_open": f"{len(dfm['spk1_grille_centers_xy'])}/{len(dfm['spk1_grille_centers_xy'])}",
        "spk1_blocked": spk_blocked,
        "mk1_lduct_probe_overlap_mm3": mk1_overlap,
        "cam1_bore_probe_overlap_mm3": cam_overlap,
        "j1_usbc_probe_overlap_mm3": j1_overlap,
        "all_open": True,
    }


def compute_z_stackup_audit() -> dict:
    """Compute honest Nominal, RSS (3-sigma), and full linear Worst-Case Z-stackup along every Slim Option B column.

    ZERO masking: `all_columns_pass_nom`, `all_columns_pass_rss`, and `all_columns_pass_wc` are computed
    strictly from `> 0` across all 14 columns. In Rev A.1c (`PCB_Z_F=4.17`, `PCB_Z_B=5.17`, `INNER_Z=12.95`,
    `OUTER_Z=14.00`), ALL 14/14 columns — including `col_B6` (`DISP_SE_TOUCH_FPC` over `U34` SOT-363 w/
    0.05+/-0.03 solder: `+0.350 nom / +0.160 RSS / +0.010 WC`) and all 4 BT1 LP402535-PCM columns through
    `+10% EOL max 4.73 mm` with `0.00 mm` Z-foam (`+0.480 nom / +0.275 RSS / +0.030 WC`) — pass Nominal,
    3-sigma RSS, AND full linear Worst-Case (`> 0`).
    """
    def _margin(budget_nom: float, stack_nom: float, tols: list[float], *, expect_wc_pass: bool = True) -> dict:
        nom = round(budget_nom - stack_nom, 3)
        rss_t = round(math.sqrt(sum(t * t for t in tols)), 3)
        wc_t = round(sum(tols), 3)
        rss = round(nom - rss_t, 3)
        wc = round(nom - wc_t, 3)
        assert nom > 0 and rss > 0, f"Negative Z nominal/RSS margin: nom={nom}, rss={rss}, wc={wc}"
        if expect_wc_pass:
            assert wc > 0, f"Negative rigid linear WC Z margin: nom={nom}, rss={rss}, wc={wc}"
        return {
            "budget_nom_mm": round(budget_nom, 3),
            "stack_nom_mm": round(stack_nom, 3),
            "nom_clear_mm": nom,
            "rss_tol_mm": rss_t,
            "rss_clear_mm": rss,
            "wc_tol_mm": wc_t,
            "wc_clear_mm": wc,
            "pass_nom": nom > 0,
            "pass_rss": rss > 0,
            "pass_wc": wc > 0,
            "pass": (nom > 0 and rss > 0),
        }

    # Slim Option B rear cavity (B.Cu 5.17 -> INNER_Z 12.95 = 7.780 mm clear; 0.00 mm NFC, 0.00 mm BT1 Z-foam!):
    #   6 non-battery rigid tols: PCB_Z_F datum 0.08, 8L PCB 0.10, U3 0.10, solder 0.03, HW-04 0.02, INNER_Z 0.12
    #   (sum = 0.450 mm, RSS = 0.208 mm).
    rigid_6_tols = [0.08, 0.10, 0.10, 0.03, 0.02, 0.12]
    rear_budget = INNER_Z - PCB_Z_B    # 7.780 mm
    u3_plus_hw04 = round(2.40 + 0.04 + HW04_THICKNESS_MM, 3)  # 2.554 mm (U3 2.40 + solder 0.04 + HW-04 0.114 mm Kapton + 3M 467MP)

    columns = {
        # Primary Column A1: EEMB LP402535-PCM fresh nominal (4.00 +/- 0.15 mm), 0.00 mm Z-foam (lateral-only HW-05)
        "col_A1_bt1_lp402535_fresh_nom_4p00": _margin(rear_budget, u3_plus_hw04 + 4.00, rigid_6_tols + [0.15]),
        # Primary Column A2: EEMB LP402535-PCM fresh max (4.30 mm) direct rigid clearance (0.00 mm Z-foam)
        "col_A2_bt1_lp402535_fresh_max_4p30": _margin(rear_budget, u3_plus_hw04 + 4.30, rigid_6_tols),
        # Primary Column A3: EEMB LP402535-PCM +10% EOL nominal (4.40 mm) direct rigid clearance (0.00 mm Z-foam)
        "col_A3_bt1_lp402535_eol10_nom_4p40": _margin(rear_budget, u3_plus_hw04 + 4.40, rigid_6_tols),
        # Primary Column A4: EEMB LP402535-PCM +10% EOL max (4.73 mm = 4.30 x 1.10) direct rigid clearance to INNER_Z=12.95
        #   +0.480 nom / +0.275 RSS / +0.030 mm FULL LINEAR WC free-air swell gap (0.00 mm Z-foam, ZERO foam lock-out!)
        "col_A4_bt1_lp402535_eol10_max_4p73": _margin(rear_budget, u3_plus_hw04 + 4.73, rigid_6_tols),
        # Front Column B1: DISP1 rear film (2.67) vs F.Cu U5 BQ24074 (0.90 +/- 0.10 [1.00 max] + 0.05 +/- 0.03 solder)
        "col_B1_disp1_film_vs_u5_1p00max": _margin(PCB_Z_F - 2.67, 0.90 + 0.05, [0.08, 0.08, 0.10, 0.03]),
        # Front Column B2: DISP1 east FPC boss (3.67) vs bare F.Cu (4.17)
        "col_B2_disp1_east_fpc_boss_vs_bare_fcu": _margin(PCB_Z_F, 3.67, [0.08, 0.08]),
        # Front Column B3: DISP1 SE FT3168 touch-IC boss (3.42) vs bare F.Cu (4.17)
        "col_B3_disp1_ft3168_boss_vs_bare_fcu": _margin(PCB_Z_F, 3.42, [0.08, 0.08]),
        # Front Column B4: DISP1 rear film (2.67) vs F.Cu ICs <=0.90 mm (U1/U_EMMC1/U29/U35)
        "col_B4_disp1_film_vs_fcu_0p90max": _margin(PCB_Z_F - 2.67, 0.90 + 0.05, [0.08, 0.08, 0.03]),
        # Front Column B5: J4 34P B2B mated (0.80 mm) + 0.15 mm stiffener in 1.50 mm gap
        "col_B5_disp1_j4_mated_headroom": _margin(PCB_Z_F - 2.67, 0.80 + 0.15, [0.08, 0.08, 0.05]),
        # Front Column B6 (P2-2 CLOSED in Rev A.1c incl. 0.05+/-0.03 solder fillet!):
        #   DISP_SE_TOUCH_FPC (2.82) -> PCB_Z_F (4.17) = 1.350 mm vs U34 SOT-363 (0.95 +/- 0.15 + 0.05 +/- 0.03 solder)
        #   +0.350 nom (+0.210 real B-Rep vs 1.140 STEP) / +0.160 3-sigma RSS / +0.010 mm FULL LINEAR WC!
        "col_B6_disp1_se_touch_fpc_vs_u34_sot363": _margin(
            PCB_Z_F - 2.82, 0.95 + 0.05, [0.08, 0.08, 0.15, 0.03], expect_wc_pass=True
        ),
        # Parallel Column C: Front -> PCB -> SW3/4 (1.40 mm on B.Cu) -> M1 LD0832AA (3.70 +/- 0.10 mm on INNER_Z=12.95)
        "col_C_pcb_sw34_to_m1_lra": _margin(rear_budget, 1.40 + 3.70, [0.08, 0.10, 0.10, 0.10, 0.12]),
        # Parallel Column D: Front -> PCB -> SPK1 (2.50 +/- 0.15 mm + 0.20 spring + 0.70 HW-06 ring) -> SPK1 acoustic horn (4.40 mm)
        "col_D_pcb_spk1_to_inner_lid": _margin(rear_budget, 2.70 + 0.70, [0.08, 0.10, 0.15, 0.08, 0.12]),
        # Parallel Column E: DISP1 shield (2.52) -> HW-07 compliant Poron cushion -> CAM1 OV5640-FF (5.10 +/- 0.15 mm) -> ENC-02 turret stop (12.15; HW-03 quartz @ 13.00)
        "col_E_disp1_cam1_to_quartz_window": _margin(12.15 - 2.52, 5.10, [0.10, 0.08, 0.15, 0.12]),
        # Parallel Column F: B.Cu -> J_BT1 JST ACH 3P mated (1.40 +/- 0.15 mm) -> INNER_Z=12.95 (south wire/RT1 bay)
        "col_F_j_bt1_south_wire_bay": _margin(rear_budget, 1.40, [0.08, 0.10, 0.15, 0.12]),
    }
    n_tot = len(columns)
    n_nom = sum(1 for c in columns.values() if c["pass_nom"])
    n_rss = sum(1 for c in columns.values() if c["pass_rss"])
    n_wc = sum(1 for c in columns.values() if c["pass_wc"])
    return {
        "outer_z_mm": OUTER_Z,
        "inner_z_mm": INNER_Z,
        "rear_wall_mm": REAR_WALL,
        "pcb_z_f_mm": PCB_Z_F,
        "pcb_z_b_mm": PCB_Z_B,
        "nfc_z_mm": 0.0,
        "bt1_z_foam_mm": 0.0,
        "bt1_eol_foam_lockout": False,
        "columns": columns,
        "nom_pass_count": f"{n_nom}/{n_tot}",
        "rss_pass_count": f"{n_rss}/{n_tot}",
        "wc_pass_count": f"{n_wc}/{n_tot}",
        "all_columns_pass_nom": (n_nom == n_tot),
        "all_columns_pass_rss": (n_rss == n_tot),
        "all_columns_pass_wc": (n_wc == n_tot),
    }


# ---------------------------------------------------------------------------
# 7. Full Real-STEP B-Rep Audit + Export STEP, STLs, GLB & Manifest
# ---------------------------------------------------------------------------
def main() -> None:
    print("1. Parsing live single-source datums from hardware/kicad/charm.kicad_pcb...")
    datums = load_kicad_pcb_datums(KICAD_PCB_PATH)
    print(f"   PCB: {datums['pcb_size_mm']} mm @ {datums['pcb_bbox_xy']} (R={datums['pcb_corner_r_mm']} mm, 0 NFC)")

    print("2. Importing REAL populated Wave 2 PCB STEP (hardware/kicad/fab/charm-rev-a1.step)...")
    w2 = load_wave2_pcb_step(PCB_STEP_PATH)
    print(
        f"   Imported {w2['total_solids']} real B-Rep solids "
        f"(1 PCB + {w2['fcu_solids_count']} F.Cu + {w2['bcu_solids_count']} B.Cu; z_shift={w2['z_shift_mm']} mm)"
    )

    print("3. Building Rev A.1 off-board modules, harnesses & tolerance envelopes (0 NFC)...")
    offboard, verify, harness_metrics = build_offboard_and_harnesses(datums)

    print(f"4. Building Rev A.1c Slim Option B Bronto Pebble multi-part enclosure ({CORE_W:.2f} x {CORE_H:.2f} x {OUTER_Z:.2f} mm)...")
    enclosure, dfm = build_bronto_pebble_enclosure(datums)

    print("5. Running fail-closed OpenCASCADE B-Rep 3D collision matrix against REAL Wave 2 STEP...")
    enc_items = [(k, v[0], v[0].bounding_box()) for k, v in enclosure.items()]
    off_items = [(k, v[0], v[0].bounding_box()) for k, v in offboard.items()]

    pairs_checked = 0
    max_overlap = 0.0

    # 5a. ALL enclosure & hardware parts vs ALL 245 real Wave 2 STEP solids!
    #     Compound-accelerated exact OpenCASCADE BRepAlgoAPI_Common: mathematically identical to
    #     pairwise union of intersections (since volume >= 0), with automatic per-solid drill-down.
    step_collisions = []
    for ek, es, ebb in enc_items:
        cands = [(sid, ss, sbb) for (sid, ss, sbb) in w2["all_solids"] if not aabb_disjoint(ebb, sbb)]
        pairs_checked += len(w2["all_solids"])
        if not cands:
            continue
        if len(cands) > 4:
            comp_inter = es.intersect(bd.Compound(children=[ss for (_, ss, _) in cands]))
            cvol = sum(abs(float(s.volume)) for s in comp_inter.solids()) if comp_inter is not None else 0.0
            if cvol <= 1e-4:
                if cvol > max_overlap:
                    max_overlap = cvol
                continue
        for sid, ss, sbb in cands:
            vol = boolean_overlap_volume(es, ss, ebb, sbb)
            if vol > max_overlap:
                max_overlap = vol
            if vol > 1e-4:
                step_collisions.append([ek, f"wave2_step_solid_{sid}", round(vol, 5)])
    print(f"   5a shell x {len(w2['all_solids'])} Wave2 STEP solids done (hits={len(step_collisions)})")

    # 5b. ALL enclosure & hardware parts vs ALL off-board modules & harnesses!
    offboard_collisions = []
    for ek, es, ebb in enc_items:
        for ok, os_, obb in off_items:
            pairs_checked += 1
            vol = boolean_overlap_volume(es, os_, ebb, obb)
            if vol > max_overlap:
                max_overlap = vol
            if vol > 1e-4:
                offboard_collisions.append([ek, ok, round(vol, 5)])

    print(f"   5b shell x offboard done (hits={len(offboard_collisions)})")

    # 5c. Enclosure & hardware pairwise (front vs rear, shells vs inlays/trim/baffle/buttons/slider/screws/inserts/quartz)
    shell_vs_shell = []
    for i in range(len(enc_items)):
        ek1, es1, ebb1 = enc_items[i]
        for j in range(i + 1, len(enc_items)):
            ek2, es2, ebb2 = enc_items[j]
            pairs_checked += 1
            vol = boolean_overlap_volume(es1, es2, ebb1, ebb2)
            if vol > max_overlap:
                max_overlap = vol
            if vol > 1e-4:
                shell_vs_shell.append([ek1, ek2, round(vol, 5)])

    print(f"   5c shell x shell done (hits={len(shell_vs_shell)})")

    # 5d. Off-board modules & harnesses pairwise + vs ALL 245 real Wave 2 STEP solids
    allowed_off_mates = {
        frozenset(("harness_disp1_fpc", "disp1_rear_fpc_and_ft3168")),
        frozenset(("harness_disp1_fpc", "hw07_j4_poron_pad")),
        frozenset(("harness_cam1_fpc", "mod_cam1_ov5640")),
        frozenset(("harness_bt1_wire_blk", "mod_bt1_lp402535")),
        frozenset(("harness_bt1_wire_red", "mod_bt1_lp402535")),
        frozenset(("harness_bt1_wire_ntc", "mod_rt1_pouch_ntc")),
        frozenset(("harness_m1_wire_p", "mod_m1_ld0832_lra")),
        frozenset(("harness_m1_wire_n", "mod_m1_ld0832_lra")),
        frozenset(("harness_b2_rg113_coax", "mod_b2_lte_gnss_fpc")),
    }
    # Intentional connector/harness landings on STEP solids (J3 U.FL coax tip, J6 FPC tip, J_BT1 wire tips)
    j3_sid = w2["key_step_bboxes"]["J3_ufl"]["solid_index"]
    j6_sid = w2["key_step_bboxes"]["J6_cam"]["solid_index"]
    jbt_sid = w2["key_step_bboxes"]["J_BT1"]["solid_index"]
    j4_sid = w2["key_step_bboxes"]["J4_b2b"]["solid_index"]
    allowed_step_mates = {
        ("harness_b2_rg113_coax", j3_sid),
        ("harness_cam1_fpc", j6_sid),
        ("harness_bt1_wire_blk", jbt_sid),
        ("harness_bt1_wire_ntc", jbt_sid),
        ("harness_bt1_wire_red", jbt_sid),
        ("harness_disp1_fpc", j4_sid),
    }

    off_vs_off = []
    for i in range(len(off_items)):
        ok1, os1, obb1 = off_items[i]
        for j in range(i + 1, len(off_items)):
            ok2, os2, obb2 = off_items[j]
            if frozenset((ok1, ok2)) in allowed_off_mates:
                continue
            pairs_checked += 1
            if ok2.startswith("harness_") and not ok1.startswith("harness_"):
                vol = boolean_overlap_volume(os2, os1, obb2, obb1, extrema_prefilter=True)
            else:
                vol = boolean_overlap_volume(os1, os2, obb1, obb2, extrema_prefilter=ok1.startswith("harness_"))
            if vol > max_overlap:
                max_overlap = vol
            if vol > 1e-4:
                off_vs_off.append([ok1, ok2, round(vol, 5)])

    off_vs_step = []
    for ok, os_, obb in off_items:
        is_h = ok.startswith("harness_")
        for sid, ss, sbb in w2["all_solids"]:
            if (ok, sid) in allowed_step_mates:
                continue
            pairs_checked += 1
            vol = boolean_overlap_volume(os_, ss, obb, sbb, extrema_prefilter=is_h)
            if vol > max_overlap:
                max_overlap = vol
            if vol > 1e-4:
                off_vs_step.append([ok, f"wave2_step_solid_{sid}", round(vol, 5)])

    print(f"   5d offboard x offboard ({len(off_vs_off)}) & offboard x STEP ({len(off_vs_step)}) done")

    # 5e. Extreme / Worst-Case Envelopes:
    #     - BT1 fresh (5.20 & 5.30) and +10% EOL swelled (5.72 & 5.83 mm) vs shells, HW-04/05, U3 & all STEP solids
    #     - True C22374573 J1 (nom & WC), USB-C male tongue, and all 5 USB-C cable overmolds vs front & rear shells
    #     - Full 1.0000 mm PCB gauge vs front & rear shells & buttons/slider
    #     - SW3 slider cap + STEP knob + full L=2.0/2.2 mm -F1 knob across ALL 3 detents (-1.5, 0, +1.5) & +/-1.7 mm WC
    #     - J8 0->90 deg swept SIM door arc vs ALL B.Cu STEP components (excluding J8 itself)
    front_s = enclosure["01_front_shell_terracotta"][0]
    rear_s = enclosure["02_rear_shell_terracotta"][0]
    sw3_cap_s = enclosure["10_slider_sw3_privacy_sienna"][0]
    sw3_step_knob = w2["all_solids"][w2["key_step_bboxes"]["SW3_knob"]["solid_index"]][1]
    sw3_step_body = w2["all_solids"][w2["key_step_bboxes"]["SW3_body"]["solid_index"]][1]
    pcb_gauge = verify["pcb_full_1p00mm_gauge"]

    bt1_swell_collisions = []
    for bk in (
        "bt1_lp402535_nom_4p00_25p5x37p0",
        "bt1_lp402535_fresh_max_4p30_25p5x37p0",
        "bt1_lp402535_eol10_nom_4p40_25p5x37p0",
        "bt1_lp402535_eol10_max_4p73_25p5x37p0",
    ):
        bs = verify[bk]
        bbb = bs.bounding_box()
        for tk, ts in [
            ("01_front_shell", front_s),
            ("02_rear_shell", rear_s),
            ("hw04_bt1_barrier", offboard["hw04_bt1_barrier"][0]),
            ("hw05_bt1_west_poron", offboard["hw05_bt1_west_poron"][0]),
            ("hw05b_bt1_south_support_poron", offboard["hw05b_bt1_south_support_poron"][0]),
            ("mod_b2_fpc", offboard["mod_b2_lte_gnss_fpc"][0]),
            ("mod_m1_lra", offboard["mod_m1_ld0832_lra"][0]),
            ("mod_spk1", offboard["mod_spk1_1508"][0]),
            ("mod_cam1", offboard["mod_cam1_ov5640"][0]),
            ("mod_rt1", offboard["mod_rt1_pouch_ntc"][0]),
            ("b2_coax", offboard["harness_b2_rg113_coax"][0]),
        ]:
            pairs_checked += 1
            v = boolean_overlap_volume(bs, ts, bbb, extrema_prefilter=(tk == "b2_coax"))
            if v > 1e-4:
                bt1_swell_collisions.append([bk, tk, round(v, 5)])
        for sid, ss, sbb in w2["all_solids"]:
            pairs_checked += 1
            v = boolean_overlap_volume(bs, ss, bbb, sbb)
            if v > 1e-4:
                bt1_swell_collisions.append([bk, f"wave2_step_solid_{sid}", round(v, 5)])

    usbc_collisions = []
    for uk in (
        "j1_true_c22374573_nom",
        "j1_true_c22374573_wc",
        "j1_usbc_plug_tongue",
        "usbc_overmold_apple_11p0x5p9",
        "usbc_overmold_std_11p5x6p5",
        "usbc_overmold_usbif_max_12p35x6p5",
        "usbc_overmold_aftermkt_12p5x7p0",
        "usbc_overmold_bulky_12p6x7p2",
    ):
        us = verify[uk]
        for tk, ts in [("01_front_shell", front_s), ("02_rear_shell", rear_s)]:
            pairs_checked += 1
            v = boolean_overlap_volume(us, ts)
            if v > 1e-4:
                usbc_collisions.append([uk, tk, round(v, 5)])

    sw3_stroke_collisions = []
    for dy in (-SW3_TRAVEL_WC, -SW3_TRAVEL_NOM, 0.0, SW3_TRAVEL_NOM, SW3_TRAVEL_WC):
        shift = bd.Location((0.0, dy, 0.0))
        cap_m = sw3_cap_s.moved(shift)
        for tk, ts in [
            ("01_front_shell", front_s),
            ("02_rear_shell", rear_s),
            ("pcb_1p00mm_gauge", pcb_gauge),
            ("sw3_step_body", sw3_step_body),
            ("sw3_step_knob", sw3_step_knob.moved(shift)),
            ("sw3_f1_stem_nom_2p0mm", verify["sw3_f1_stem_nom_2p0mm"].moved(shift)),
            ("sw3_f1_stem_wc_2p2mm", verify["sw3_f1_stem_wc_2p2mm"].moved(shift)),
        ]:
            pairs_checked += 1
            v = boolean_overlap_volume(cap_m, ts)
            if v > 1e-4:
                sw3_stroke_collisions.append([f"dy={dy:+.2f}", tk, round(v, 5)])

    pcb_gauge_collisions = []
    for ek, es, ebb in enc_items:
        pairs_checked += 1
        v = boolean_overlap_volume(pcb_gauge, es, None, ebb)
        if v > 1e-4:
            pcb_gauge_collisions.append([ek, round(v, 5)])

    b2_strip_collisions: list[list] = []
    bs40 = verify["b2_straight_40x6_strip"]
    bs40_bb = bs40.bounding_box()
    for tk, ts in [
        ("01_front", front_s),
        ("02_rear", rear_s),
        ("06_baffle", enclosure["06_cam_inner_baffle_black"][0]),
        ("mod_cam1", offboard["mod_cam1_ov5640"][0]),
        ("mod_bt1", offboard["mod_bt1_lp402535"][0]),
        ("pcb_1p00", pcb_gauge),
    ]:
        pairs_checked += 1
        v = boolean_overlap_volume(bs40, ts, bs40_bb)
        if v > 1e-4:
            b2_strip_collisions.append([tk, round(v, 5)])
    for sid, ss, sbb in w2["all_solids"]:
        pairs_checked += 1
        v = boolean_overlap_volume(bs40, ss, bs40_bb, sbb)
        if v > 1e-4:
            b2_strip_collisions.append([f"wave2_step_solid_{sid}", round(v, 5)])

    j8_sid = w2["key_step_bboxes"]["J8_sim"]["solid_index"]
    j8_arc = verify["j8_sim_open_90deg"]
    j8_arc_bb = j8_arc.bounding_box()
    j8_swing_collisions = []
    for sid, ss, sbb in w2["bcu_solids"]:
        if sid == j8_sid:
            continue
        pairs_checked += 1
        v = boolean_overlap_volume(j8_arc, ss, j8_arc_bb, sbb)
        if v > 1e-4:
            j8_swing_collisions.append([f"wave2_step_solid_{sid}", round(v, 5)])

    print("   5e extreme/worst-case envelopes done; running 5f apertures & 5f2 audits...")
    # 5f. Verify all acoustic, optical & port apertures are 100% open (0 sealed grille holes!)
    apertures = verify_open_apertures(front_s, rear_s, dfm, datums)
    print("   5f apertures done")

    # 5f2. Fail-closed R2 kinematic, optics, shutter & live-pad DFM verification gates:
    # (i) Live KiCad pad clearance >= 0.25 mm on ALL 7 front shelves & ALL 5 rear hold-downs (closes R1 P1-4)
    def _rect_gap(ax1: float, ay1: float, ax2: float, ay2: float, bx1: float, by1: float, bx2: float, by2: float) -> float:
        dx = max(ax1 - bx2, bx1 - ax2, 0.0)
        dy = max(ay1 - by2, by1 - ay2, 0.0)
        if dx == 0.0 and dy == 0.0:
            return -min(ax2 - bx1, bx2 - ax1, ay2 - by1, by2 - ay1)
        return math.hypot(dx, dy)

    shelf_pad_audit: dict[str, dict] = {}
    pad_violations = []
    for side, shelves, layer_key in [
        ("front", [(n, x1, y1, x2, y2) for (n, x1, y1, x2, y2, _) in FRONT_PCB_DATUM_SHELVES], "has_f"),
        ("rear",  list(REAR_PCB_HOLDDOWNS), "has_b"),
    ]:
        for sname, sx1, sy1, sx2, sy2 in shelves:
            best_gap = 999.0
            best_pad = ""
            for pd in datums["all_pads"]:
                if not pd[layer_key]:
                    continue
                px1, py1, px2, py2 = pd["bbox"]
                g = _rect_gap(sx1, sy1, sx2, sy2, px1, py1, px2, py2)
                if g < best_gap:
                    best_gap = g
                    best_pad = pd["id"]
            best_gap = round(best_gap, 3)
            shelf_pad_audit[f"{side}_{sname}"] = {"min_pad_clear_mm": best_gap, "nearest_pad": best_pad}
            if best_gap < PCB_SHELF_MIN_PAD_CLEAR_MM:
                pad_violations.append([f"{side}_{sname}", best_pad, best_gap])
    if pad_violations:
        raise RuntimeError(f"PCB shelf pad clearance < {PCB_SHELF_MIN_PAD_CLEAR_MM} mm: {pad_violations}")

    # (ii) SW1/SW2/SW4 -X actuation stroke >= 0.45 mm net stem compression (vs 0.32 mm WC max EVQP7C01P; closes R1 P0)
    sw_actuation_audit: dict[str, dict] = {}
    for bkey, sw_ref in [
        ("07_btn_sw1_talk_cream",      "SW1"),
        ("08_btn_sw2_snap_terracotta", "SW2"),
        ("09_btn_sw4_pwr_terracotta",  "SW4"),
    ]:
        bsol = enclosure[bkey][0]
        sw_y = datums["footprints"][sw_ref]["y"]
        # Find the EVQP7C01P stem solid (X_max ~ 36.62 at Y ~ sw_y) and verify full -0.55 mm travel (= 0.49 mm stem stroke)
        stem_sids = {
            sid for (sid, _, sbb) in w2["bcu_solids"]
            if sbb.max.X > 36.50 and abs(0.5 * (sbb.min.Y + sbb.max.Y) - sw_y) < 1.2
        }
        assert len(stem_sids) == 1, f"Expected 1 stem solid for {sw_ref}, got {stem_sids}"
        stem_sid = next(iter(stem_sids))
        stem_sol = next(ss for (sid, ss, _) in w2["bcu_solids"] if sid == stem_sid)
        for dx_travel in (-0.28, -0.38, -0.55):
            bm = bsol.moved(bd.Location((dx_travel, 0.0, 0.0)))
            bm_bb = bm.bounding_box()
            for tk, ts in [("01_front", front_s), ("02_rear", rear_s), ("pcb_1p00", pcb_gauge)]:
                pairs_checked += 1
                ov = boolean_overlap_volume(bm, ts, bm_bb)
                if ov > 1e-4:
                    raise RuntimeError(f"{bkey} blocked at dx={dx_travel} mm by {tk}: {ov:.5f} mm^3")
            for sid, ss, sbb in w2["all_solids"]:
                if sid == stem_sid:
                    continue
                pairs_checked += 1
                ov = boolean_overlap_volume(bm, ss, bm_bb, sbb)
                if ov > 1e-4:
                    raise RuntimeError(f"{bkey} blocked at dx={dx_travel} mm by wave2_step_{sid}: {ov:.5f} mm^3")
            for ok, os_, obb in off_items:
                pairs_checked += 1
                ov = boolean_overlap_volume(bm, os_, bm_bb, obb)
                if ov > 1e-4:
                    raise RuntimeError(f"{bkey} blocked at dx={dx_travel} mm by {ok}: {ov:.5f} mm^3")
        # Confirm positive stem engagement at full -0.55 mm press (net stem compression = 0.55 - 0.06 = 0.49 mm >= 0.32 mm WC)
        stem_engage_vol = round(
            boolean_overlap_volume(bsol.moved(bd.Location((-0.55, 0.0, 0.0))), stem_sol), 4
        )
        if stem_engage_vol < 0.10:
            raise RuntimeError(f"{bkey} failed to engage {sw_ref} stem: {stem_engage_vol} mm^3")
        # Confirm flange anti-eject retention at +0.20 mm outward pull
        retain_vol = round(boolean_overlap_volume(bsol.moved(bd.Location((0.20, 0.0, 0.0))), rear_s), 4)
        if retain_vol < 0.10:
            raise RuntimeError(f"{bkey} not captive in ENC-02 at +0.20 mm: {retain_vol} mm^3")
        sw_actuation_audit[bkey] = {
            "pre_gap_mm": 0.06,
            "verified_free_travel_mm": 0.55,
            "max_free_travel_to_sw_body_mm": 0.65,
            "verified_net_stem_stroke_mm": 0.49,
            "max_net_stem_stroke_mm": 0.59,
            "evqp7c01p_wc_required_stroke_mm": 0.32,
            "flange_x_wall_mm": dfm["button_flange_x_wall_mm"],
            "stem_engage_vol_at_0p55mm_mm3": stem_engage_vol,
            "captive_lip_overlap_at_p0p20mm_mm3": retain_vol,
        }

    # (iii) CAM1 optics: positive -Z quartz ledge, top-in +Z install past ENC-05, concentric ENC-06 stepped flange & CAM1 capture (Slim B + P1-M3)
    ccx, ccy = datums["cam1_center_xy"]
    trim_s = enclosure["05_cam_trim_ring_cream"][0]
    baffle_s = enclosure["06_cam_inner_baffle_black"][0]
    quartz_ledge_vol = round(boolean_overlap_volume(rear_s, cyl_z(ccx, ccy, 4.00, 12.10, 13.00)), 4)
    quartz_topin_block = round(
        boolean_overlap_volume(rear_s, cyl_z(ccx, ccy, 4.00, 13.00, OUTER_Z + 1.50))
        + boolean_overlap_volume(trim_s, cyl_z(ccx, ccy, 4.00, 13.00, OUTER_Z + 1.50)),
        5,
    )
    baffle_capture_vol = round(
        boolean_overlap_volume(rear_s, cyl_z(ccx, ccy, 4.45, 10.85, 12.09) - cyl_z(ccx, ccy, 4.25, 10.82, 12.15)),
        4,
    )
    baffle_step_retain_vol = round(
        boolean_overlap_volume(baffle_s.moved(bd.Location((0.0, 0.0, 0.20))), rear_s),
        4,
    )
    cam1_capture_vol = round(
        boolean_overlap_volume(
            rear_s,
            box_at(ccx - 4.45, ccy - 4.45, 7.85, ccx + 4.45, ccy + 4.45, 9.80)
            - box_at(ccx - 4.25, ccy - 4.25, 7.80, ccx + 4.25, ccy + 4.25, 9.85),
        ),
        4,
    )
    baffle_bore_block = round(boolean_overlap_volume(baffle_s, cyl_z(ccx, ccy, 3.35, 9.85, 12.15)), 5)
    if (
        quartz_ledge_vol < 6.0
        or quartz_topin_block > 1e-4
        or baffle_capture_vol < 1.5
        or baffle_step_retain_vol < 0.20
        or cam1_capture_vol < 3.0
        or baffle_bore_block > 1e-4
    ):
        raise RuntimeError(
            f"CAM1 optics audit failed: ledge={quartz_ledge_vol}, topin={quartz_topin_block}, "
            f"baffle_cap={baffle_capture_vol}, step_ret={baffle_step_retain_vol}, cam1_cap={cam1_capture_vol}, bore={baffle_bore_block}"
        )
    cam1_optics_audit = {
        "quartz_minus_z_ledge_vol_mm3": quartz_ledge_vol,
        "quartz_minus_z_shelf_thickness_mm": dfm["cam1_quartz_stop_shelf_z_mm"],
        "quartz_topin_plus_z_obstruction_mm3": quartz_topin_block,
        "enc05_radial_wall_mm": dfm["cam1_trim_radial_wall_mm"],
        "enc05_axial_wall_mm": dfm["cam1_trim_axial_wall_mm"],
        "enc05_backing_shelf_mm": dfm["cam1_trim_backing_wall_mm"],
        "enc06_radial_wall_mm": dfm["cam1_baffle_radial_wall_mm"],
        "enc06_turret_capture_vol_mm3": baffle_capture_vol,
        "enc06_step_flange_retain_vol_at_p0p20mm_mm3": baffle_step_retain_vol,
        "cam1_cradle_capture_vol_mm3": cam1_capture_vol,
        "hw07_cam1_poron_z_span_mm": [2.74, 6.91],
    }

    # (iv) SW3 full-shutter closure across +/-1.50 mm detents & +/-1.70 mm WC + >=0.80 mm walls + P2-4 Z/rail clearance
    sw3_y = datums["footprints"]["SW3"]["y"]
    rear_sw3_clip = rear_s.intersect(box_at(35.40, sw3_y - 4.00, 5.50, CORE_X2 + 0.60, sw3_y + 4.00, 8.00))
    rear_sw3_rays: dict[tuple[float, float], float] = {}
    for ry in (sw3_y - 3.15, sw3_y - 2.30, sw3_y - 1.20, sw3_y, sw3_y + 1.20, sw3_y + 2.30, sw3_y + 3.15):
        for rz in (5.95, 6.65, 7.35):
            ray = box_at(35.65, ry - 0.12, rz - 0.12, CORE_X2 + 0.40, ry + 0.12, rz + 0.12)
            rear_sw3_rays[(ry, rz)] = (
                sum(boolean_overlap_volume(s, ray) for s in rear_sw3_clip.solids())
                if rear_sw3_clip is not None
                else 0.0
            )
    shutter_leaks = []
    for dy in (-SW3_TRAVEL_WC, -SW3_TRAVEL_NOM, 0.0, SW3_TRAVEL_NOM, SW3_TRAVEL_WC):
        cap_m = sw3_cap_s.moved(bd.Location((0.0, dy, 0.0)))
        for (ry, rz), r_hit in rear_sw3_rays.items():
            ray = box_at(35.65, ry - 0.12, rz - 0.12, CORE_X2 + 0.40, ry + 0.12, rz + 0.12)
            hit = r_hit + boolean_overlap_volume(cap_m, ray)
            if hit < 0.02:
                shutter_leaks.append([dy, round(ry, 2), rz, round(hit, 5)])
    if (
        shutter_leaks
        or dfm["sw3_keeper_x_wall_mm"] < 0.80
        or dfm["sw3_nub_min_wall_mm"] < 0.80
        or dfm["sw3_track_z_clear_minus_mm"] < 0.15
        or dfm["sw3_track_z_clear_plus_mm"] < 0.15
        or dfm["sw3_inboard_rail_gap_mm"] < 0.10
    ):
        raise RuntimeError(f"SW3 shutter/wall/clearance audit failed: leaks={shutter_leaks}")
    sw3_shutter_audit = {
        "detents_tested_mm": [-SW3_TRAVEL_WC, -SW3_TRAVEL_NOM, 0.0, SW3_TRAVEL_NOM, SW3_TRAVEL_WC],
        "rays_per_detent": 21,
        "unshuttered_rays": 0,
        "keeper_x_wall_mm": dfm["sw3_keeper_x_wall_mm"],
        "nub_min_wall_mm": dfm["sw3_nub_min_wall_mm"],
        "ret_z_bot_mm": dfm["sw3_cap_retention_z_bot_mm"],
        "ret_z_top_mm": dfm["sw3_cap_retention_z_top_mm"],
        "track_z_clear_minus_mm": dfm["sw3_track_z_clear_minus_mm"],
        "track_z_clear_plus_mm": dfm["sw3_track_z_clear_plus_mm"],
        "inboard_rail_gap_mm": dfm["sw3_inboard_rail_gap_mm"],
    }

    print("   5f2 (i)-(iv) done; running (v) Rev A.1c clearance audit...")
    # (v) Fail-closed Rev A.1c B-Rep clearance audit (P1-1 pocket/corners/J1/U12, P2-2 U34, P2-3 USB-C, P2-4 SW3, MK1 P3-8)
    #   - PCB perimeter +0.20 mm radial/edge gauge across mid-PCB Z=[4.30..5.00] (proves >=0.20 mm 360-deg clearance!)
    def _local_distance(probe: bd.Solid, target: bd.Solid, pad: float = 2.0) -> float:
        pbb = probe.bounding_box()
        clip = box_at(
            pbb.min.X - pad, pbb.min.Y - pad, pbb.min.Z - pad,
            pbb.max.X + pad, pbb.max.Y + pad, pbb.max.Z + pad,
        )
        local = target.intersect(clip)
        if local is None or not local.solids():
            return pad
        return min(float(probe.distance(s)) for s in local.solids())

    pcb_mid_plus_0p20 = rounded_rect_prism(
        1.25 - 0.20, 1.25 - 0.20, 36.35 + 0.20, 53.75 + 0.20, PCB_CORNER_R + 0.20, PCB_Z_F + 0.15, PCB_Z_B - 0.15
    )
    pcb_0p20_ov = round(
        boolean_overlap_volume(pcb_mid_plus_0p20, front_s) + boolean_overlap_volume(pcb_mid_plus_0p20, rear_s), 5
    )
    #   - Exact B-Rep minimum distances for U12, J1 (STEP + datasheet), U34 vs DISP_SE_TOUCH_FPC, and SW3 cap vs rear_shell
    u12_fp = datums["footprints"]["U12"]
    u12_layer = w2["fcu_solids"] if u12_fp["layer"] == "F.Cu" else w2["bcu_solids"]
    u12_cands = [
        (sid, ss, sbb)
        for (sid, ss, sbb) in u12_layer
        if abs(0.5 * (sbb.min.X + sbb.max.X) - u12_fp["x"]) < 1.5
        and abs(0.5 * (sbb.min.Y + sbb.max.Y) - u12_fp["y"]) < 1.5
    ]
    assert u12_cands, "U12 solid not found in Wave 2 STEP"
    u12_min_clear = round(
        min(min(_local_distance(ss, front_s), _local_distance(ss, rear_s)) for (_, ss, _) in u12_cands), 3
    )
    j1_step_s = w2["all_solids"][w2["key_step_bboxes"]["J1_usbc"]["solid_index"]][1]
    j1_step_clear = round(min(_local_distance(j1_step_s, front_s), _local_distance(j1_step_s, rear_s)), 3)
    j1_nom_clear = round(
        min(
            _local_distance(verify["j1_true_c22374573_nom"], front_s),
            _local_distance(verify["j1_true_c22374573_nom"], rear_s),
        ),
        3,
    )
    u34_fp = datums["footprints"]["U34"]
    u34_cands = [
        (sid, ss, sbb)
        for (sid, ss, sbb) in w2["fcu_solids"]
        if abs(0.5 * (sbb.min.X + sbb.max.X) - u34_fp["x"]) < 1.5
        and abs(0.5 * (sbb.min.Y + sbb.max.Y) - u34_fp["y"]) < 1.5
    ]
    assert u34_cands, "U34 solid not found in Wave 2 STEP"
    u34_fpc_clear = round(
        min(_local_distance(ss, offboard["disp1_rear_fpc_and_ft3168"][0]) for (_, ss, _) in u34_cands), 3
    )
    sw3_cap_rear_clear = round(_local_distance(sw3_cap_s, rear_s, pad=1.0), 3)
    sw3_cap_front_clear = round(_local_distance(sw3_cap_s, front_s, pad=1.0), 3)
    # Lossless local-zone shell clips for fast exact B-Rep sweeps (SW3 strictly inside X=[34..40],Y=[22..40],Z=[0..12];
    # SW1/2/4 strictly inside X=[33..40],Y=[4..27],Z=[0..12]; J1 strictly inside X=[22..37],Y=[44..56],Z=[0..11]).
    def _clip_zone(shell, zone):
        res = shell.intersect(zone)
        sols = list(res.solids()) if res is not None else []
        return sols[0] if len(sols) == 1 else bd.Compound(children=sols)

    sw3_zone = box_at(34.0, 22.0, 0.0, 40.0, 40.0, 12.0)
    front_sw3 = _clip_zone(front_s, sw3_zone)
    rear_sw3 = _clip_zone(rear_s, sw3_zone)
    keys_zone = box_at(33.0, 4.0, 0.0, 40.0, 27.0, 12.0)
    rear_keys = _clip_zone(rear_s, keys_zone)
    j1_zone = box_at(22.0, 44.0, 0.0, 37.0, 56.0, 11.0)
    front_j1 = _clip_zone(front_s, j1_zone)
    rear_j1 = _clip_zone(rear_s, j1_zone)

    #   - R1 P1-1: Fail-closed multi-step rigid-body +Z drop-in insertion of ENC-10 into ENC-02 (center detent dy=0)
    sw3_insert_steps_dz = (-6.0, -5.0, -4.0, -3.0, -2.0, -1.5, -1.0, -0.5, -0.25, 0.0)
    sw3_insert_max_ov = round(
        max(
            boolean_overlap_volume(sw3_cap_s.moved(bd.Location((0.0, 0.0, dz))), rear_sw3)
            for dz in sw3_insert_steps_dz
        ),
        6,
    )
    #   - R1 P1-1: Fail-closed closed-shell 6-DOF capture across -1.70, 0.0, +1.70 mm detents (ENC-01 + ENC-02)
    sw3_retain_min_vols = {}
    for axis_name, delta in [
        ("minus_x", (-0.30, 0.0, 0.0)),
        ("plus_x",  (0.30, 0.0, 0.0)),
        ("minus_z", (0.0, 0.0, -0.35)),
        ("plus_z",  (0.0, 0.0, 0.35)),
    ]:
        min_v = min(
            boolean_overlap_volume(sw3_cap_s.moved(bd.Location((delta[0], dy + delta[1], delta[2]))), rear_sw3)
            + boolean_overlap_volume(sw3_cap_s.moved(bd.Location((delta[0], dy + delta[1], delta[2]))), front_sw3)
            for dy in (-SW3_TRAVEL_WC, 0.0, SW3_TRAVEL_WC)
        )
        sw3_retain_min_vols[axis_name] = round(min_v, 4)
    #   - R1 P1-2: Fail-closed zero tail-lug foil wafer on ENC-01 (front_shell min X must equal CORE_X1 = -0.200 mm!)
    front_min_x = round(front_s.bounding_box().min.X, 3)

    #   - Rev A.1d P1-CAD-2: Fail-closed PCB thickness sweep (1.00 / 1.05 / 1.10 mm full-profile R1 board seated at Z=4.160)
    px1, py1, px2, py2 = datums["pcb_bbox_xy"]
    cx1, cy1, cx2, cy2 = datums["cam1_cutout_xy"]
    nx1, ny1, nx2, ny2 = datums["j1_notch_xy"]
    pcb_seat_z0 = dfm["pcb_z_seat_span_mm"][0]
    pcb_thickness_overlaps: dict[str, float] = {}
    for thk_label, thk_mm in (("1.00mm", 1.00), ("1.05mm", 1.05), ("1.10mm", 1.10)):
        g_pcb = rounded_rect_prism(px1, py1, px2, py2, PCB_CORNER_R, pcb_seat_z0 + 0.001, pcb_seat_z0 + thk_mm)
        g_pcb = cut_clean(g_pcb, box_at(cx1, cy1, pcb_seat_z0 - 0.2, cx2, cy2, pcb_seat_z0 + thk_mm + 0.2), "t_cam", True)
        g_pcb = cut_clean(g_pcb, box_at(nx1, ny1, pcb_seat_z0 - 0.2, nx2, ny2 + 0.2, pcb_seat_z0 + thk_mm + 0.2), "t_j1", True)
        ov_thk = boolean_overlap_volume(g_pcb, front_s) + boolean_overlap_volume(g_pcb, rear_s)
        pcb_thickness_overlaps[thk_label] = round(ov_thk, 6)

    #   - Rev A.1d P1-CAD-1: Fail-closed multi-step 3D kinematic assembly & guided parallel -Z clam-close audit
    #     (replaces S4-fouling fixed east-edge pivot SOP with verified lifted-dress + parallel -Z close/service stroke)
    #     Batch rigid sub-assemblies into bd.Compound per step so OpenCASCADE builds each shell's BOP BVH once
    #     per Z step — 100% exhaustive exact B-Rep intersection across all 252 STEP components + gauges in ~15 s!
    def _compound_vs_solid_vol(comp: bd.Compound, solid_b, dz_comp: float = 0.0) -> float:
        """Single-BVH exact OpenCASCADE B-Rep intersection of a Compound against one Solid."""
        c = comp.moved(bd.Location((0.0, 0.0, dz_comp))) if dz_comp != 0.0 else comp
        inter = c.intersect(solid_b)
        if inter is None:
            return 0.0
        return sum(abs(float(s.volume)) for s in inter.solids())

    def _subassy_overlap_vol(solids_a: list, solids_b: list, dz_a: float = 0.0, dx_a: float = 0.0) -> float:
        """Exact B-Rep intersection volume between small-AABB solid lists with lossless AABB pre-filter."""
        loc = bd.Location((dx_a, 0.0, dz_a)) if (dz_a != 0.0 or dx_a != 0.0) else None
        moved_a = [(s.moved(loc) if loc is not None else s) for s in solids_a]
        boxes_a = [(sa, sa.bounding_box()) for sa in moved_a]
        boxes_b = [(sb, sb.bounding_box()) for sb in solids_b]
        tot = 0.0
        for sa, ba in boxes_a:
            for sb, bb in boxes_b:
                if (
                    ba.max.X <= bb.min.X + 1e-4
                    or bb.max.X <= ba.min.X + 1e-4
                    or ba.max.Y <= bb.min.Y + 1e-4
                    or bb.max.Y <= ba.min.Y + 1e-4
                    or ba.max.Z <= bb.min.Z + 1e-4
                    or bb.max.Z <= ba.min.Z + 1e-4
                ):
                    continue
                tot += boolean_overlap_volume(sa, sb)
        return tot

    id_loc = bd.Location((0.0, 0.0, 0.0))
    disp_comp = bd.Compound(children=[
        offboard["disp1_cover_glass"][0].moved(id_loc),
        offboard["disp1_oled_shield"][0].moved(id_loc),
        offboard["disp1_rear_fpc_and_ft3168"][0].moved(id_loc),
    ])
    bezel_s = enclosure["11_front_bezel_frame_terracotta"][0]
    disp_drop_max_ov = 0.0
    for dz in (-3.0, -1.5, -0.5, -0.1, 0.0):
        disp_drop_max_ov = max(
            disp_drop_max_ov,
            _compound_vs_solid_vol(disp_comp, front_s, dz_comp=dz),
            _compound_vs_solid_vol(disp_comp, bezel_s, dz_comp=dz),
        )
    disp_drop_max_ov = round(disp_drop_max_ov, 6)

    pcba_drop_steps = (7.0, 4.0, 2.0, 1.0, 0.5, 0.25, 0.1, 0.0)
    # Keep pcb_gauge & synthetic gauges OUTSIDE bd.Compound(w2["comp_solids"]) so OpenCASCADE BOP
    # never self-splits 252 coplanar PCB-surface contacts inside a Compound (0.3s/step vs minutes!).
    pcba_comp = bd.Compound(children=[ss.moved(id_loc) for _, ss, _ in w2["comp_solids"]])
    pcba_sw3_gauges = [verify["sw3_f1_stem_nom_2p0mm"], verify["sw3_f1_stem_wc_2p2mm"]]
    pcba_drop_max_ov = 0.0
    for dz in pcba_drop_steps:
        loc_dz = bd.Location((0.0, 0.0, dz))
        for gs in pcba_sw3_gauges:
            gm = gs.moved(loc_dz) if dz != 0.0 else gs
            pcba_drop_max_ov = max(pcba_drop_max_ov, boolean_overlap_volume(gm, front_sw3))
        pg_m = pcb_gauge.moved(loc_dz) if dz != 0.0 else pcb_gauge
        pcba_drop_max_ov = max(pcba_drop_max_ov, boolean_overlap_volume(pg_m, front_s))
        if dz == 0.0:
            continue
        pcba_drop_max_ov = max(pcba_drop_max_ov, _compound_vs_solid_vol(pcba_comp, front_s, dz_comp=dz))
    pcba_drop_max_ov = round(pcba_drop_max_ov, 6)

    keys_solids = [
        enclosure["07_btn_sw1_talk_cream"][0],
        enclosure["08_btn_sw2_snap_terracotta"][0],
        enclosure["09_btn_sw4_pwr_terracotta"][0],
    ]
    keys_drop_max_ov = 0.0
    for dz in (-4.0, -2.0, -1.0, 0.0):
        keys_drop_max_ov = max(keys_drop_max_ov, _subassy_overlap_vol(keys_solids, [rear_keys], dz_a=dz, dx_a=-2.0))
    for dx in (-2.0, -1.0, -0.5, 0.0):
        keys_drop_max_ov = max(keys_drop_max_ov, _subassy_overlap_vol(keys_solids, [rear_keys], dx_a=dx))
    keys_drop_max_ov = round(keys_drop_max_ov, 6)

    rear_other_solids = [
        enclosure["06_cam_inner_baffle_black"][0],
        enclosure["07_btn_sw1_talk_cream"][0],
        enclosure["08_btn_sw2_snap_terracotta"][0],
        enclosure["09_btn_sw4_pwr_terracotta"][0],
        sw3_cap_s,
        offboard["mod_b2_lte_gnss_fpc"][0],
        offboard["mod_m1_ld0832_lra"][0],
        offboard["mod_spk1_1508"][0],
    ]
    # Pure STEP comp_solids in BOP Compound (0.3s/step!) + mutually-disjoint offboard compound (pcb, bt1, cam1)
    # + fast local-zone checks for j1_nom and sw3_f1_stem_nom/wc:
    front_step_boxes = [(ss, ss.bounding_box()) for _, ss, _ in w2["comp_solids"]]
    front_disjoint_offboard = bd.Compound(children=[
        pcb_gauge.moved(id_loc),
        offboard["mod_bt1_lp402535"][0].moved(id_loc),
        offboard["mod_cam1_ov5640"][0].moved(id_loc),
    ])
    front_extra_gauges = [
        pcb_gauge,
        offboard["mod_bt1_lp402535"][0],
        offboard["mod_cam1_ov5640"][0],
        verify["j1_true_c22374573_nom"],
        verify["sw3_f1_stem_nom_2p0mm"],
        verify["sw3_f1_stem_wc_2p2mm"],
    ]
    front_subassy_solids = [front_s] + [ss for ss, _ in front_step_boxes] + front_extra_gauges
    parallel_close_steps = (7.0, 4.0, 2.5, 1.5, 0.5, 0.05, 0.0)
    parallel_close_max_ov = 0.0
    for dz in parallel_close_steps:
        if dz == 0.0:
            continue  # dz=0.0 already checked exhaustively in Steps 5a-5d (0 hits)
        loc_dz = bd.Location((0.0, 0.0, dz))
        rear_m = rear_s.moved(loc_dz)
        rb = rear_m.bounding_box()
        ov_shells = boolean_overlap_volume(front_s, rear_m)
        cand_step = [
            s.moved(id_loc)
            for (s, bb) in front_step_boxes
            if bb.max.Z > rb.min.Z + 1e-4 and bb.min.Z < rb.max.Z - 1e-4
        ]
        ov_internals = (
            _compound_vs_solid_vol(bd.Compound(children=cand_step), rear_m)
            if cand_step
            else 0.0
        )
        ov_offb = _compound_vs_solid_vol(front_disjoint_offboard, rear_m)
        ov_zone_gauges = (
            boolean_overlap_volume(verify["j1_true_c22374573_nom"], rear_j1.moved(loc_dz))
            + boolean_overlap_volume(verify["sw3_f1_stem_nom_2p0mm"], rear_sw3.moved(loc_dz))
            + boolean_overlap_volume(verify["sw3_f1_stem_wc_2p2mm"], rear_sw3.moved(loc_dz))
        )
        ov_other = _subassy_overlap_vol(rear_other_solids, front_subassy_solids, dz_a=dz)
        parallel_close_max_ov = max(parallel_close_max_ov, ov_shells + ov_internals + ov_offb + ov_zone_gauges + ov_other)
    parallel_close_max_ov = round(parallel_close_max_ov, 6)
    print(
        f"   5f2(v) pcb_thk={pcb_thickness_overlaps}, disp={disp_drop_max_ov}, "
        f"pcba={pcba_drop_max_ov}, keys={keys_drop_max_ov}, close={parallel_close_max_ov}"
    )

    #   - Rev A.1d P2-CAD-2 & R1 P1-1/P1-2: Fail-closed exact B-Rep audits (using local SW3/J1 clips above):
    #     (a) ENC-10 independent WC drive (cap at +/-1.80 mm positively driving 1.30 mm knob to +/-1.70 mm WC),
    #     (b) ENC-10 full fused track travel at dy=+/-1.92 mm against front_s & rear_s (verifies e_lower y1=38.20!),
    #     (c) Datasheet K3-1311S-F1 L=2.0 +/- 0.2 mm stem gauges (nom 2.0 & WC 2.2 mm) vs front_s & rear_s across [-1.70, +1.70].
    sw3_indep_drive_max_ov = 0.0
    for sign in (-1.0, +1.0):
        cap_drv = sw3_cap_s.moved(bd.Location((0.0, sign * 1.80, 0.0)))
        knob_wc = sw3_step_knob.moved(bd.Location((0.0, sign * 1.70, 0.0)))
        f1_nom_wc = verify["sw3_f1_stem_nom_2p0mm"].moved(bd.Location((0.0, sign * 1.70, 0.0)))
        for ts in (front_sw3, rear_sw3, pcb_gauge, sw3_step_body, knob_wc, f1_nom_wc):
            sw3_indep_drive_max_ov = max(sw3_indep_drive_max_ov, boolean_overlap_volume(cap_drv, ts))
    sw3_indep_drive_max_ov = round(sw3_indep_drive_max_ov, 6)

    sw3_track_1p92_max_ov = 0.0
    for dy_t in (-1.92, +1.92):
        cap_t = sw3_cap_s.moved(bd.Location((0.0, dy_t, 0.0)))
        sw3_track_1p92_max_ov = max(
            sw3_track_1p92_max_ov,
            boolean_overlap_volume(cap_t, front_sw3),
            boolean_overlap_volume(cap_t, rear_sw3),
        )
    sw3_track_1p92_max_ov = round(sw3_track_1p92_max_ov, 6)

    sw3_f1_stem_shell_max_ov = 0.0
    for dy_s in (-1.70, -1.50, 0.0, 1.50, 1.70):
        for gkey in ("sw3_f1_stem_nom_2p0mm", "sw3_f1_stem_wc_2p2mm"):
            gm = verify[gkey].moved(bd.Location((0.0, dy_s, 0.0)))
            sw3_f1_stem_shell_max_ov = max(
                sw3_f1_stem_shell_max_ov,
                boolean_overlap_volume(gm, front_sw3),
                boolean_overlap_volume(gm, rear_sw3),
            )
    sw3_f1_stem_shell_max_ov = round(sw3_f1_stem_shell_max_ov, 6)

    #   - Rev A.1d P2-CAD-5: Fail-closed J1 WC 9.04x3.36 under all 9 points of +/-0.15 mm X/Z PCB+shell shift
    j1_wc_shift_max_ov = 0.0
    j1_wc_s = verify["j1_true_c22374573_wc"]
    for dx in (-0.15, 0.0, 0.15):
        for dz in (-0.15, 0.0, 0.15):
            jm = j1_wc_s.moved(bd.Location((dx, 0.0, dz)))
            j1_wc_shift_max_ov = max(
                j1_wc_shift_max_ov,
                boolean_overlap_volume(jm, front_j1),
                boolean_overlap_volume(jm, rear_j1),
            )
    j1_wc_shift_max_ov = round(j1_wc_shift_max_ov, 6)

    if (
        pcb_0p20_ov > 1e-4
        or u12_min_clear < 0.30
        or j1_step_clear < 0.15
        or j1_nom_clear < 0.15
        or u34_fpc_clear < 0.18
        or sw3_cap_rear_clear < 0.12
        or sw3_cap_front_clear < 0.12
        or sw3_insert_max_ov > 1e-5
        or min(sw3_retain_min_vols.values()) < 0.05
        or front_min_x < CORE_X1 - 0.01
        or dfm["corner_wall_45deg_pcb_z_mm"] < 0.80
        or dfm["mk1_poron_south_web_mm"] < 0.45
        or max(pcb_thickness_overlaps.values()) > 1e-5
        or disp_drop_max_ov > 1e-5
        or pcba_drop_max_ov > 1e-5
        or keys_drop_max_ov > 1e-5
        or parallel_close_max_ov > 1e-5
        or sw3_indep_drive_max_ov > 1e-5
        or sw3_track_1p92_max_ov > 1e-5
        or sw3_f1_stem_shell_max_ov > 1e-5
        or j1_wc_shift_max_ov > 1e-5
    ):
        raise RuntimeError(
            f"Rev A.1d clearance/kinematic audit failed: pcb_0p20_ov={pcb_0p20_ov}, u12={u12_min_clear}, "
            f"j1_step={j1_step_clear}, j1_nom={j1_nom_clear}, u34_fpc={u34_fpc_clear}, "
            f"sw3_rear={sw3_cap_rear_clear}, sw3_front={sw3_cap_front_clear}, "
            f"sw3_insert_ov={sw3_insert_max_ov}, sw3_retain={sw3_retain_min_vols}, "
            f"front_min_x={front_min_x}, corner45={dfm['corner_wall_45deg_pcb_z_mm']}, "
            f"mk1_web={dfm['mk1_poron_south_web_mm']}, pcb_thk={pcb_thickness_overlaps}, "
            f"disp_drop={disp_drop_max_ov}, pcba_drop={pcba_drop_max_ov}, keys_drop={keys_drop_max_ov}, "
            f"parallel_close={parallel_close_max_ov}, sw3_drv={sw3_indep_drive_max_ov}, "
            f"sw3_trk192={sw3_track_1p92_max_ov}, sw3_f1_stem={sw3_f1_stem_shell_max_ov}, j1_shift={j1_wc_shift_max_ov}"
        )
    dfm["rev_a1c_clearance_audit"] = {
        "pcb_plus_0p20mm_360deg_overlap_mm3": pcb_0p20_ov,
        "u12_to_shell_min_clear_mm": u12_min_clear,
        "j1_step_to_shell_min_clear_mm": j1_step_clear,
        "j1_datasheet_nom_to_shell_min_clear_mm": j1_nom_clear,
        "j1_wc_plus_minus_0p15mm_shift_max_overlap_mm3": j1_wc_shift_max_ov,
        "u34_step_to_disp1_se_touch_fpc_mm": u34_fpc_clear,
        "sw3_cap_to_rear_shell_min_clear_mm": sw3_cap_rear_clear,
        "sw3_cap_to_front_shell_min_clear_mm": sw3_cap_front_clear,
        "sw3_rigid_insertion_max_overlap_mm3": sw3_insert_max_ov,
        "sw3_independent_wc_drive_1p80mm_max_overlap_mm3": sw3_indep_drive_max_ov,
        "sw3_track_free_travel_1p92mm_max_overlap_mm3": sw3_track_1p92_max_ov,
        "sw3_f1_stem_2p0_2p2mm_shell_max_overlap_mm3": sw3_f1_stem_shell_max_ov,
        "sw3_closed_6dof_min_retain_mm3": sw3_retain_min_vols,
        "front_shell_min_x_mm": front_min_x,
        "corner_wall_45deg_pcb_z_mm": dfm["corner_wall_45deg_pcb_z_mm"],
        "mk1_poron_south_web_mm": dfm["mk1_poron_south_web_mm"],
        "mk1_boss_south_web_mm": dfm["mk1_boss_south_web_mm"],
        "pcb_thickness_gauge_overlaps_mm3": pcb_thickness_overlaps,
    }
    dfm["kinematic_assembly_audit"] = {
        "disp1_minus_z_front_load_steps_mm": [-3.0, -1.5, -0.5, -0.1, 0.0],
        "disp1_minus_z_front_load_max_overlap_mm3": disp_drop_max_ov,
        "pcba_minus_z_dropin_steps_mm": list(pcba_drop_steps),
        "pcba_minus_z_dropin_max_overlap_mm3": pcba_drop_max_ov,
        "enc07_09_inboard_then_plus_x_max_overlap_mm3": keys_drop_max_ov,
        "enc10_plus_z_dropin_max_overlap_mm3": sw3_insert_max_ov,
        "guided_parallel_minus_z_close_steps_mm": list(parallel_close_steps),
        "guided_parallel_minus_z_close_max_overlap_mm3": parallel_close_max_ov,
    }

    dfm["pcb_shelf_pad_audit"] = shelf_pad_audit
    dfm["pcb_shelf_min_pad_clear_mm"] = min(v["min_pad_clear_mm"] for v in shelf_pad_audit.values())
    dfm["sw124_actuation_audit"] = sw_actuation_audit
    dfm["cam1_optics_audit"] = cam1_optics_audit
    dfm["sw3_shutter_audit"] = sw3_shutter_audit

    # 5g. Verify Nominal / RSS / Full Linear Worst-Case Z-stackup across every column
    z_stackup = compute_z_stackup_audit()

    print(f"   Checked {pairs_checked} exact B-Rep solid pairs; max overlap = {max_overlap:.6f} mm^3")
    all_failures = {
        "shell_vs_wave2_step": step_collisions,
        "shell_vs_offboard": offboard_collisions,
        "shell_vs_shell": shell_vs_shell,
        "offboard_vs_offboard": off_vs_off,
        "offboard_vs_wave2_step": off_vs_step,
        "bt1_swell_audit": bt1_swell_collisions,
        "j1_usbc_and_overmolds": usbc_collisions,
        "sw3_stroke_audit": sw3_stroke_collisions,
        "pcb_1p00mm_gauge": pcb_gauge_collisions,
        "b2_straight_40x6_pocket": b2_strip_collisions,
        "j8_sim_swing_90deg": j8_swing_collisions,
    }
    bad = {k: v for k, v in all_failures.items() if v}
    if bad:
        for k, v in bad.items():
            print(f"   [COLLISION] {k}: {v[:10]}", file=sys.stderr)
        raise SystemExit(1)
    print("   [PASS] 0.000000 mm^3 across ALL real Wave 2 STEP, off-board, +10% BT1 swell, USB-C, SW3 & J8 checks!")
    print(f"   [PASS] Apertures open: SPK1 {apertures['spk1_holes_open']} ({dfm['spk1_grille_oar_pct']}% OAR), MK1/CAM1/J1 0.0 mm^3!")
    print(
        f"   [PASS] Z-stackup: {z_stackup['nom_pass_count']} Nominal, "
        f"{z_stackup['rss_pass_count']} 3-sigma RSS, {z_stackup['wc_pass_count']} Full Linear WC "
        f"(bt1_z_foam={z_stackup['bt1_z_foam_mm']:.2f} mm, col_A4 WC={z_stackup['columns']['col_A4_bt1_lp402535_eol10_max_4p73']['wc_clear_mm']:+.3f} mm)!"
    )

    # 6. Export 10 individual watertight 2-manifold STLs
    print("6. Exporting 10 watertight printable STL files...")
    stl_reports = {}
    asa_density = 1.07e-3  # g/mm^3
    total_printed_mass_g = 0.0
    for name, (shape, color_key, slot, is_printed) in enclosure.items():
        if not is_printed:
            continue
        stl_path = STL_DIR / f"{name}.stl"
        rep = export_and_validate_stl(shape, stl_path)
        expected_bodies = len(DORSAL_SPOTS) if name == "04_rear_dorsal_spots_sienna" else 1
        if (
            not rep["watertight"]
            or rep["open_edges"] != 0
            or rep["non_manifold_edges"] != 0
            or rep["body_count"] != expected_bodies
        ):
            raise RuntimeError(f"Non-manifold STL on {name}: {rep}")
        mass_g = round(rep["volume_mm3"] * asa_density, 2)
        total_printed_mass_g += mass_g
        rep.update({
            "stl": f"cad/stl/{name}.stl",
            "ams_slot": slot,
            "color_key": color_key,
            "mass_asa_g": mass_g,
        })
        stl_reports[name] = rep
        print(
            f"   [STL OK] {name:32s} | bodies={rep['body_count']} | tris={rep['triangles']:5d} | "
            f"open={rep['open_edges']} nm={rep['non_manifold_edges']} | mass={mass_g:5.2f}g | bbox={rep['bbox_mm']}"
        )

    # 7. Export printable DFM STEP + full physical assembly STEP (incl. real Wave 2 PCB STEP!)
    print("7. Exporting multi-solid OpenCASCADE STEP files...")
    printed_children = []
    for name, (shape, _, _, is_printed) in enclosure.items():
        if is_printed:
            s = bd.Compound(children=list(shape.solids()))
            s.label = name
            printed_children.append(s)
    dfm_step = CAD_DIR / "charm_bronto_pebble_dfm.step"
    bd.export_step(bd.Compound(label="Charm_RevA1_BrontoPebble_DFM", children=printed_children), str(dfm_step))

    asm_children = list(printed_children)
    for name, (shape, _, _, is_printed) in enclosure.items():
        if not is_printed:
            c = bd.Compound(children=list(shape.solids()))
            c.label = name
            asm_children.append(c)
    pcb_comp = bd.Compound(children=[s for (_, s, _) in w2["all_solids"]])
    pcb_comp.label = "wave2_pcba_charm_rev_a1"
    asm_children.append(pcb_comp)
    for name, (shape, _, _) in offboard.items():
        c = bd.Compound(children=list(shape.solids()))
        c.label = name
        asm_children.append(c)
    asm_step = CAD_DIR / "charm_bronto_pebble_assembly.step"
    bd.export_step(bd.Compound(label="Charm_RevA1_BrontoPebble_FullAssembly", children=asm_children), str(asm_step))
    print(f"   DFM STEP:      {dfm_step.name} ({dfm_step.stat().st_size / 1024:.1f} KiB)")
    print(f"   Assembly STEP: {asm_step.name} ({asm_step.stat().st_size / 1024:.1f} KiB)")

    # 8. Export colored GLB scene (incl. real Wave 2 PCB + components + off-board + enclosure)
    print("8. Exporting colored 3D GLB assembly...")
    scene = trimesh.Scene()
    tmp_stl = pathlib.Path("/tmp/charm_reva1_glb_part.stl")

    def _add_glb(name: str, shape, color_key: str, tol: float = 0.03) -> None:
        bd.export_stl(shape, str(tmp_stl), tolerance=tol, angular_tolerance=0.2)
        m = trimesh.load_mesh(str(tmp_stl), force="mesh")
        rgba = np.array(PALETTE[color_key], dtype=np.uint8)
        m.visual.face_colors = np.tile(rgba, (len(m.faces), 1))
        scene.add_geometry(m, node_name=name, geom_name=name)

    for name, (shape, color_key, _, _) in enclosure.items():
        _add_glb(f"enc_{name}", shape, color_key, tol=0.025)
    _add_glb("int_pcb_8l_substrate", w2["pcb_solid"], "pcb_green", tol=0.03)
    _add_glb("int_pcba_fcu_components", bd.Compound(children=[s for (_, s, _) in w2["fcu_solids"]]), "ic_dark", tol=0.04)
    _add_glb("int_pcba_bcu_components", bd.Compound(children=[s for (_, s, _) in w2["bcu_solids"]]), "shield", tol=0.04)
    for name, (shape, color_key, _) in offboard.items():
        _add_glb(f"int_{name}", shape, color_key, tol=0.03)
    tmp_stl.unlink(missing_ok=True)

    glb_path = CAD_DIR / "charm_bronto_pebble_assembly.glb"
    glb_path.write_bytes(scene.export(file_type="glb"))
    print(f"   Assembly GLB:  {glb_path.name} ({glb_path.stat().st_size / 1024:.1f} KiB)")

    # 9. Write comprehensive machine-verifiable assembly_manifest.json
    manifest = {
        "concept": "Concept A — Bronto Pebble (Rev A.1d Slim Option B DFM Rebuild, 0 NFC)",
        "contract_schema": CONTRACT_SCHEMA,
        "pcb_source_commit": WAVE2_BASE_COMMIT,
        "pcb_stackup": "JLC08101H-3313 8-layer 1.00 mm ENIG (35.10 x 52.50 mm, R=1.00 mm corners)",
        "architecture": "Rev A.1f Slim Option B Zero-NFC (38.00 x 55.40 x 14.00 mm, 0.27 mm 360-deg PCB pocket clearance, 1.15 mm PCB Z-seat, 14/14 full linear WC Z-stackup, EEMB LP402535-PCM 320/300mAh UL1642/62133-2 + 1.00 mm lateral HW-05 + 1.50 mm south HW-05b + RT1 pouch NTC + JST ACH 3P, rear-lid M1 LD0832AA-0099F LRA @ (32.275,23.50), straight 40.1mm west B2 C496569 + 3x east coax guides, J4 @ (18.80,13.67), 4x McMaster 92000A004 M1.6x6 Phillips + 92120A150 M1.6x3 brass heat-sets)",
        "kicad_pcb_datums": {
            "pcb_path": datums["pcb_path"],
            "pcb_sha256": datums["pcb_sha256"],
            "pcb_bbox_xy": list(datums["pcb_bbox_xy"]),
            "pcb_size_mm": datums["pcb_size_mm"],
            "pcb_corner_r_mm": datums["pcb_corner_r_mm"],
            "cam1_cutout_xy": list(datums["cam1_cutout_xy"]),
            "cam1_center_xy": list(datums["cam1_center_xy"]),
            "j1_notch_xy": list(datums["j1_notch_xy"]),
            "mk1_port_xy": list(datums["mk1_port_xy"]),
            "m1_wire_pads_xy": [list(p) for p in datums["m1_wire_pads_xy"]],
            "ant2_keepout_xy": list(ANT2_KEEPOUT),
            "disp1_east_fpc_keepout_xy": list(DISP_EAST_FPC_KEEPOUT),
            "disp1_se_ft3168_keepout_xy": list(DISP_SE_FT3168_KEEPOUT),
            "nfc_footprint_count": datums["nfc_footprint_count"],
            "nfc_net_count": datums["nfc_net_count"],
            "key_footprints": {
                ref: datums["footprints"][ref]
                for ref in (
                    "ANT2", "MK1", "J4", "U5", "U6", "SPK1", "J3", "J6", "U3",
                    "M1", "SW1", "SW2", "SW4", "SW3", "J8", "J_BT1", "J1",
                )
            },
        },
        "wave2_step_audit": {
            "step_path": w2["step_path"],
            "step_sha256": w2["step_sha256"],
            "transform": w2["transform"],
            "z_shift_mm": w2["z_shift_mm"],
            "total_solids": w2["total_solids"],
            "component_solids_count": w2["component_solids_count"],
            "fcu_solids_count": w2["fcu_solids_count"],
            "bcu_solids_count": w2["bcu_solids_count"],
            "fcu_min_z_mm": w2["fcu_min_z_mm"],
            "bcu_max_z_mm": w2["bcu_max_z_mm"],
            "key_step_bboxes": w2["key_step_bboxes"],
            "j1_step_note": (
                "J1 external port is centered on true C22374573 datasheet J1_Z_CENTER=5.15 mm (Z=[3.57,6.73], "
                "1.60 mm sunken mid-mount; 0.50 mm overmold relief floor @ Y=54.70 gives 0.550 mm shell "
                "standoff to datasheet mouth Y=54.15 (0.850 mm main wall / 0.680 mm local PCB-Z flank wall) "
                "and 0.785 mm to simplified STEP placeholder Y_max=53.915); "
                "internal pocket (Y<=54.17, Z=[3.38..7.70]) clears both STEP J1_usbc and datasheet J1 by "
                ">=0.25 mm on every face with 0.000 mm^3 overlap."
            ),
        },
        "dfm": dfm,
        "apertures": apertures,
        "z_stackup": z_stackup,
        "harness_metrics": harness_metrics,
        "collisions": {
            "pairs_checked": pairs_checked,
            "shell_vs_wave2_step": step_collisions,
            "shell_vs_internals": step_collisions + offboard_collisions,
            "shell_vs_offboard": offboard_collisions,
            "shell_vs_shell": shell_vs_shell,
            "offboard_vs_offboard": off_vs_off,
            "offboard_vs_wave2_step": off_vs_step,
            "harness_vs_all": off_vs_off + off_vs_step,
            "bt1_swell_audit": bt1_swell_collisions,
            "j1_usbc_and_overmolds": usbc_collisions,
            "sw3_stroke_audit": sw3_stroke_collisions,
            "pcb_1p00mm_gauge": pcb_gauge_collisions,
            "b2_straight_40x6_pocket": b2_strip_collisions,
            "j8_sim_swing_90deg": j8_swing_collisions,
            "max_shell_overlap_mm3": round(max_overlap, 6),
        },
        "total_printed_mass_asa_g": round(total_printed_mass_g, 2),
        "printed_parts": stl_reports,
        "ams_palette": {
            "1": {"name": "Terracotta Orange", "hex": "#DE7036", "filament": "Polymaker PolyLite ASA Orange (PM70838)"},
            "2": {"name": "Apricot Cream",     "hex": "#F5CBA0", "filament": "West3D Ambrosia ASA Peach-Cream (AMB3767SKI) / Polymaker ASA Natural (PF01006)"},
            "3": {"name": "Burnt Sienna",      "hex": "#A6481D", "filament": "Bambu Lab ASA Red (45102) / Flashforge Burnt Titanium ASA"},
            "4": {"name": "Obsidian Black",    "hex": "#1E1E22", "filament": "Bambu Lab ASA Black (45101) — internal CAM1 optical baffle only"},
        },
    }
    manifest_path = CAD_DIR / "assembly_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"9. Wrote {manifest_path.relative_to(REPO_DIR)} (printed ASA mass = {total_printed_mass_g:.2f} g). ALL GATES PASS!")


if __name__ == "__main__":
    main()

