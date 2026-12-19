#!/usr/bin/env python3
"""Generate Charm v6 project footprints (libs/charm.pretty) and symbols (libs/charm.kicad_sym)."""
import math
import os
import re
from pathlib import Path

KICAD_DIR = Path(__file__).resolve().parent.parent
PRETTY = KICAD_DIR / "libs/charm.pretty"
SYM_FILE = KICAD_DIR / "libs/charm.kicad_sym"


def _find_kicad_share(subdir: str, env_var: str) -> Path:
    env_val = os.environ.get(env_var)
    if env_val:
        return Path(env_val)
    for base in (
        Path.home() / ".local/opt/kicad/usr/share/kicad",
        Path("/usr/share/kicad"),
        Path("/usr/local/share/kicad"),
    ):
        cand = base / subdir
        if cand.exists():
            return cand
    return Path("/usr/share/kicad") / subdir


KICAD_SYS_SYM = _find_kicad_share("symbols", "KICAD_SYMBOL_DIR")

# J4 (CHIN-BAN GY071S034 C49451423 / Panasonic AXE534127 C6863072) 34P B2B chirality selector (kn-039084 v5 §4.2).
# "CCW" (default): odd pins 1..33 at Y=+1.20 mm (south), even pins 2..34 at Y=-1.20 mm (north) for X=(k-8)*0.40 mm.
# "CW"  (1-line Y-mirror flip after 30 s B0DSVK5576 U4 DMM check): odd pins at Y=-1.20 mm, even pins at Y=+1.20 mm.
J4_CHIRALITY = os.environ.get("CHARM_J4_CHIRALITY", "CCW")
if J4_CHIRALITY not in ("CCW", "CW"):
    raise ValueError(f"Unsupported J4_CHIRALITY={J4_CHIRALITY!r}; expected 'CCW' or 'CW'")

# Retired Rev A / NFC footprints purged on every regeneration so charm.pretty holds zero stale parts (kn-039084 v5).
RETIRED_FOOTPRINTS = (
    "Charm_NFC_Loop_2P",
    "ST_ST25DV04KC_WLCSP-10",
    "YIYUAN_YTC1P-6030-01_Pogo",
    "Johanson_2450AT42A100E",
    "TI_TPS22916BYFPR_DSBGA-4",
    "KOTL_Z3OC1T8219731_ERM",
    "C0820B006F_ERM",
    "HCTL_HC-1.0-2PLT",
    "Charm_Pad_2P_Batt",
    "SAW_5P_1.4x1.1mm",
    "Himax_HX6538-A_WLCSP-65",
)


def fp_header(name, descr, tags, attrs=("smd",), ref_y=-2.5, val_y=2.5):
    attr_str = " ".join(attrs)
    return f"""(footprint "{name}"
\t(version 20260206)
\t(generator "charm_gen_libs")
\t(layer "F.Cu")
\t(descr "{descr}")
\t(tags "{tags}")
\t(property "Reference" "REF**"
\t\t(at 0 {ref_y:.3f} 0)
\t\t(layer "F.SilkS")
\t\t(effects (font (size 0.8 0.8) (thickness 0.12)))
\t)
\t(property "Value" "{name}"
\t\t(at 0 {val_y:.3f} 0)
\t\t(layer "F.Fab")
\t\t(effects (font (size 0.8 0.8) (thickness 0.12)))
\t)
\t(attr {attr_str})
"""


def rect_lines(x1, y1, x2, y2, layer, width=0.1):
    return (
        f'\t(fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
        f'(stroke (width {width:.3f}) (type default)) (fill no) (layer "{layer}"))\n'
    )


def pad_smd(num, x, y, w, h, shape="roundrect", rratio=0.25, mask_margin=None, paste_ratio=None):
    extra = f" (roundrect_rratio {rratio})" if shape == "roundrect" else ""
    if mask_margin is not None:
        extra += f" (solder_mask_margin {mask_margin:.4f})"
    if paste_ratio is not None:
        extra += f" (solder_paste_margin_ratio {paste_ratio:.4f})"
    return (
        f'\t(pad "{num}" smd {shape} (at {x:.4f} {y:.4f}) (size {w:.4f} {h:.4f}) '
        f'(layers "F.Cu" "F.Mask" "F.Paste"){extra})\n'
    )


def pad_smd_nopaste(num, x, y, w, h, shape="rect"):
    return (
        f'\t(pad "{num}" smd {shape} (at {x:.4f} {y:.4f}) (size {w:.4f} {h:.4f}) '
        f'(layers "F.Cu" "F.Mask"))\n'
    )


def fp_keepout_rect(x1, y1, x2, y2, layer="F.Cu", allow_pads=False):
    pads_rule = "allowed" if allow_pads else "not_allowed"
    return (
        f'\t(zone\n'
        f'\t\t(net 0)\n'
        f'\t\t(net_name "")\n'
        f'\t\t(layer "{layer}")\n'
        f'\t\t(hatch edge 0.5)\n'
        f'\t\t(connect_pads (clearance 0))\n'
        f'\t\t(min_thickness 0.1)\n'
        f'\t\t(keepout (tracks not_allowed) (vias not_allowed) (pads {pads_rule}) (copperpour not_allowed) (footprints allowed))\n'
        f'\t\t(fill (thermal_gap 0.2) (thermal_bridge_width 0.2))\n'
        f'\t\t(polygon (pts (xy {x1:.4f} {y1:.4f}) (xy {x2:.4f} {y1:.4f}) (xy {x2:.4f} {y2:.4f}) (xy {x1:.4f} {y2:.4f})))\n'
        f'\t)\n'
    )


def pad_smd_epad_window(num, x, y, w, h, nx, ny, coverage=0.55, gap=0.20, margin=0.10):
    """Thermal exposed pad (F.Cu+F.Mask, no solid F.Paste) + nx*ny window-pane F.Paste apertures (~55% area)."""
    s = pad_smd_nopaste(num, x, y, w, h)
    avail_w = w - 2.0 * margin - (nx - 1) * gap
    avail_h = h - 2.0 * margin - (ny - 1) * gap
    scale = (coverage * w * h / (avail_w * avail_h)) ** 0.5
    scale = min(1.0, max(0.50, scale))
    pw = avail_w / nx * scale
    ph = avail_h / ny * scale
    pitch_x = (w - 2.0 * margin - pw) / (nx - 1) if nx > 1 else 0.0
    pitch_y = (h - 2.0 * margin - ph) / (ny - 1) if ny > 1 else 0.0
    for ix in range(nx):
        px = x + (-(w - 2.0 * margin - pw) / 2.0 + ix * pitch_x if nx > 1 else 0.0)
        for iy in range(ny):
            py = y + (-(h - 2.0 * margin - ph) / 2.0 + iy * pitch_y if ny > 1 else 0.0)
            s += (
                f'\t(pad "" smd rect (at {px:.4f} {py:.4f}) (size {pw:.4f} {ph:.4f}) '
                f'(layers "F.Paste"))\n'
            )
    return s


def pad_smd_annular(num, cx, cy, od, id_mm, paste_gap=0.10, paste_id=None):
    """Concentric annular SMD seal-ring pad (F.Cu+F.Mask) + 4-quadrant F.Paste per DS-000069 Fig 13/14."""
    import math
    ro, ri = od / 2.0, id_mm / 2.0
    n = 32
    # Anchor sits inside the copper ring at (cx - (ro+ri)/2, cy); two overlapping C-halves form a closed hole-clean ring
    rm = 0.5 * (ro + ri)
    ax, ay = cx - rm, cy
    polys_shifted = ""
    for s0, s1 in ((0, n // 2), (n // 2, n)):
        pts_o = [(rm + ro * math.cos(2 * math.pi * k / n), ro * math.sin(2 * math.pi * k / n)) for k in range(s0, s1 + 1)]
        pts_i = [(rm + ri * math.cos(2 * math.pi * k / n), ri * math.sin(2 * math.pi * k / n)) for k in range(s1, s0 - 1, -1)]
        xy = " ".join(f"(xy {px:.4f} {py:.4f})" for px, py in (pts_o + pts_i))
        polys_shifted += f"\t\t\t(gr_poly (pts {xy}) (width 0) (fill yes))\n"
    anchor_w = round((ro - ri) * 0.8, 4)
    out = (
        f'\t(pad "{num}" smd custom (at {ax:.4f} {ay:.4f}) (size {anchor_w:.4f} {anchor_w:.4f}) '
        f'(layers "F.Cu" "F.Mask")\n'
        f'\t\t(options (clearance outline) (anchor circle))\n'
        f'\t\t(primitives\n{polys_shifted}\t\t)\n\t)\n'
    )
    # 4-quadrant segmented solder paste stencil (DS-000069 Fig 14: OD=1.625, ID=1.125, 4x 0.10mm vent gaps)
    pri = (paste_id if paste_id is not None else (id_mm + 0.10)) / 2.0
    dth = math.asin(min(0.9, (paste_gap / 2.0) / pri))
    for q in range(4):
        t0 = q * (math.pi / 2.0) + dth
        t1 = (q + 1) * (math.pi / 2.0) - dth
        steps = 8
        pts_o = [(cx + ro * math.cos(t0 + (t1 - t0) * k / steps), cy + ro * math.sin(t0 + (t1 - t0) * k / steps)) for k in range(steps + 1)]
        pts_i = [(cx + pri * math.cos(t0 + (t1 - t0) * k / steps), cy + pri * math.sin(t0 + (t1 - t0) * k / steps)) for k in range(steps, -1, -1)]
        xy = " ".join(f"(xy {px:.4f} {py:.4f})" for px, py in (pts_o + pts_i))
        out += f'\t(fp_poly (pts {xy}) (stroke (width 0) (type solid)) (fill yes) (layer "F.Paste"))\n'
    return out


def silk_dot(x, y, r=0.12):
    return (
        f'\t(fp_circle (center {x:.3f} {y:.3f}) (end {x + r:.3f} {y:.3f}) '
        f'(stroke (width 0.15) (type solid)) (fill yes) (layer "F.SilkS"))\n'
        f'\t(fp_circle (center {x:.3f} {y:.3f}) (end {x + r:.3f} {y:.3f}) '
        f'(stroke (width 0.10) (type solid)) (fill yes) (layer "F.Fab"))\n'
    )


def pad_tht_slot(num, x, y, w, h, dw, dh):
    return (
        f'\t(pad "{num}" thru_hole oval (at {x:.3f} {y:.3f}) (size {w:.3f} {h:.3f}) '
        f'(drill oval {dw:.3f} {dh:.3f}) (layers "*.Cu" "*.Mask"))\n'
    )


def pad_npth(x, y, d):
    return f'\t(pad "" np_thru_hole circle (at {x:.3f} {y:.3f}) (size {d:.3f} {d:.3f}) (drill {d:.3f}) (layers "*.Cu" "*.Mask"))\n'


def write_fp(name, body):
    PRETTY.mkdir(parents=True, exist_ok=True)
    (PRETTY / f"{name}.kicad_mod").write_text(body + ")\n")


def gen_all_footprints():
    PRETTY.mkdir(parents=True, exist_ok=True)
    for retired_fp in RETIRED_FOOTPRINTS:
        (PRETTY / f"{retired_fp}.kicad_mod").unlink(missing_ok=True)

    # 1. Hanbo MC-109-C16-EP16 (mid-mount 16-pin USB-C; C22374573 p.1 Recommended PCB Layout; P0-DFM-01 >=0.25mm slot annular ring)
    # Origin at center of SMD pad row (y=0.00); cutout back wall y=+0.65, width 9.26mm (+-4.63mm).
    # 4 PTH shield slots: X=+-5.62mm (11.24mm c-c), rear Y=+1.15mm (1.10x1.60 pad / 0.60x1.10 drill -> 0.25mm ring),
    # front Y=+5.15mm (1.10x2.00 pad / 0.60x1.50 drill -> 0.25mm ring, 4.00mm spacing), PCB EDGE y=+7.25mm.
    b = fp_header("Hanbo_MC-109-C16-EP16", "Hanbo MC-109-C16-EP16 mid-mount 16P USB-C (C22374573, 0.25mm slot ring)", "usbc midmount")
    b += rect_lines(-6.20, -0.80, 6.20, 7.25, "F.CrtYd", 0.05)
    b += rect_lines(-4.47, -0.55, 4.47, 7.25, "F.Fab", 0.1)
    usbc_pads = [
        ("A1B12", -3.20, 0.60), ("A4B9", -2.40, 0.60),
        ("B8", -1.75, 0.30), ("A5", -1.25, 0.30), ("B7", -0.75, 0.30),
        ("A6", -0.25, 0.30), ("A7", 0.25, 0.30), ("B6", 0.75, 0.30),
        ("A8", 1.25, 0.30), ("B5", 1.75, 0.30),
        ("B4A9", 2.40, 0.60), ("B1A12", 3.20, 0.60),
    ]
    for nm, x, w in usbc_pads:
        b += pad_smd(nm, x, -0.125, w, 0.95)
    b += silk_dot(-3.85, -0.45)
    b += pad_tht_slot("S1", -5.62, 1.15, 1.10, 1.60, 0.60, 1.10)
    b += pad_tht_slot("S1",  5.62, 1.15, 1.10, 1.60, 0.60, 1.10)
    b += pad_tht_slot("S1", -5.62, 5.15, 1.10, 2.00, 0.60, 1.50)
    b += pad_tht_slot("S1",  5.62, 5.15, 1.10, 2.00, 0.60, 1.50)
    write_fp("Hanbo_MC-109-C16-EP16", b)

    # 2. L1a-S1 FPC Connectors:
    # 2a. Hirose FH35C-19S-0.3SHW(50) 19P 0.30mm staggered ZIF (C2889269, H=0.90mm)
    b = fp_header("Hirose_FH35C-19S-0.3SHW", "Hirose FH35C-19S-0.3SHW(50) 19P 0.30mm staggered FPC H=0.90mm (C2889269)", "fpc 0.3mm fh35c")
    b += rect_lines(-4.10, -2.05, 4.10, 2.05, "F.CrtYd", 0.05)
    b += rect_lines(-3.85, -1.675, 3.85, 1.675, "F.Fab", 0.1)
    # Odd contacts 1,3..19 bottom row (+1.400, 0.30x0.80); Even contacts 2,4..18 top row (-1.475, 0.30x0.65); Pin 1 on +X (right)
    for i in range(1, 20):
        x = (10 - i) * 0.30
        if i % 2 == 1:
            b += pad_smd(str(i), x, 1.400, 0.30, 0.80)
        else:
            b += pad_smd(str(i), x, -1.475, 0.30, 0.65)
    # Mechanical retention fittings (unnumbered, 0.40x0.95mm at x=+-3.20, y=+1.125)
    b += pad_smd("", -3.20, 1.125, 0.40, 0.95)
    b += pad_smd("",  3.20, 1.125, 0.40, 0.95)
    write_fp("Hirose_FH35C-19S-0.3SHW", b)

    # 2a-bis. CHIN-BAN GY071S034 (C49451423) / Panasonic AXE534127 (C6863072, ACCTB7C p.8) 34P 0.40mm B2B Socket (kn-039084 v5 §4.1-4.2)
    # Frozen dual-compatible land pattern (J4_CHIRALITY default "CCW"; 1-line toggle to "CW" after 30 s B0DSVK5576 U4 DMM gate):
    #   34 signal pads: 0.22x0.50mm @ 0.40mm pitch, Y=+-1.20mm (|Y|=0.95..1.45mm -> 1.90mm inner gap, 2.90mm outer span, ~70% paste area)
    #   4 hold-down GND tabs 35..38: 0.90x0.92mm @ X=+-4.20, Y=+-0.99 (|X|=3.75..4.65, |Y|=0.53..1.45mm -> 1.06mm inner gap, 2.90mm outer)
    #   F.Cu route keepout inside |X|<3.55, |Y|<0.95mm (ACCTB7C inner insulation zone) + D0.25mm Pin-1 dot & chevron outside courtyard.
    y_odd = 1.20 if J4_CHIRALITY == "CCW" else -1.20
    y_even = -y_odd
    p1_s = 1.0 if y_odd > 0 else -1.0
    b = fp_header(
        "CHIN-BAN_GY071S034_B2B-34P",
        f"CHIN-BAN GY071S034 (C49451423) / Panasonic AXE534127 (C6863072) 34P 0.40mm B2B Socket MH=0.80mm ({J4_CHIRALITY}, 70% paste)",
        "b2b 0.4mm axe534124 axe534127 gy071s034",
    )
    b += rect_lines(-4.85, -1.65, 4.85, 1.65, "F.CrtYd", 0.05)
    b += rect_lines(-4.65, -1.25, 4.65, 1.25, "F.Fab", 0.1)
    b += silk_dot(-3.20, p1_s * 1.85, r=0.125)
    for lyr in ("F.SilkS", "F.Fab"):
        b += f'\t(fp_line (start -3.450 {p1_s * 2.150:.3f}) (end -3.200 {p1_s * 1.980:.3f}) (stroke (width 0.120) (type solid)) (layer "{lyr}"))\n'
        b += f'\t(fp_line (start -2.950 {p1_s * 2.150:.3f}) (end -3.200 {p1_s * 1.980:.3f}) (stroke (width 0.120) (type solid)) (layer "{lyr}"))\n'
    for k in range(17):
        x = (k - 8) * 0.40
        b += pad_smd(str(2 * k + 1), x, y_odd,  0.22, 0.50, paste_ratio=-0.08)
        b += pad_smd(str(2 * k + 2), x, y_even, 0.22, 0.50, paste_ratio=-0.08)
    b += pad_smd("35", -4.20,  0.99, 0.90, 0.92)
    b += pad_smd("36", -4.20, -0.99, 0.90, 0.92)
    b += pad_smd("37",  4.20,  0.99, 0.90, 0.92)
    b += pad_smd("38",  4.20, -0.99, 0.90, 0.92)
    b += fp_keepout_rect(-3.55, -0.95, 3.55, 0.95, layer="F.Cu", allow_pads=True)
    write_fp("CHIN-BAN_GY071S034_B2B-34P", b)

    # 2b. XUNPU FPC-05F-24PH15 (C2856821) & FPC-05F-8PH15 (C2856815) 0.50mm H=1.50mm ZIF
    # Verified C2856821.pdf: Pin 1 on -X (left), pads 0.30x0.90 at y=-1.60, mech tabs 1.10x1.80 at x=+-((N-1)*0.25+2.15), y=+1.10
    def gen_xunpu_fpc(name, n_pins, descr):
        b = fp_header(name, descr, "fpc 0.5mm xunpu 1.5mm")
        tab_x = (n_pins - 1) * 0.25 + 2.15
        body_hw = (n_pins - 1) * 0.25 + 2.30
        half_w = max(tab_x + 0.80, body_hw + 0.25)
        b += rect_lines(-half_w, -2.30, half_w, 2.45, "F.CrtYd", 0.05)
        b += rect_lines(-body_hw, -1.40, body_hw, 2.20, "F.Fab", 0.1)
        for i in range(n_pins):
            x = (i - (n_pins - 1) / 2.0) * 0.50
            b += pad_smd(str(i + 1), x, -1.60, 0.30, 0.90)
        b += silk_dot(-((n_pins - 1) * 0.25 + 0.65), -1.85)
        b += pad_smd("MP", -tab_x, 1.10, 1.10, 1.80)
        b += pad_smd("MP",  tab_x, 1.10, 1.10, 1.80)
        write_fp(name, b)

    gen_xunpu_fpc("XUNPU_FPC-05F-24PH15", 24, "XUNPU FPC-05F-24PH15 24P 0.5mm ZIF H=1.50mm (C2856821)")
    gen_xunpu_fpc("XUNPU_FPC-05F-8PH15", 8, "XUNPU FPC-05F-8PH15 8P 0.5mm ZIF H=1.50mm (C2856815)")

    # 2c. AP Memory APS6404L-3SQR-ZR USON-8L 3.0x2.0x0.55mm (C3040877; P1-DFM-11 exposed vertical 0.20x1.60mm center-paddle F.Cu keepout)
    # Exposed unbonded center paddle spans [-0.15, +0.15] x [-0.85, +0.85] mm max tol (+0.10mm guard -> [-0.25, +0.25] x [-0.95, +0.95] mm F.Cu keepout).
    b = fp_header("APMemory_USON-8_3x2mm", "AP Memory APS6404L-3SQR-ZR USON-8L 3x2mm 8MB Quad PSRAM w/ 0.20x1.60mm paddle keepout (C3040877)", "uson8 psram aps6404l")
    b += rect_lines(-1.75, -1.20, 1.75, 1.20, "F.CrtYd", 0.05)
    b += rect_lines(-1.50, -1.00, 1.50, 1.00, "F.Fab", 0.1)
    b += rect_lines(-0.10, -0.80, 0.10, 0.80, "F.Fab", 0.08)   # Exposed 0.20x1.60mm center paddle (no copper/vias underneath)
    b += silk_dot(-1.72, -0.75, 0.10)
    for i in range(4):
        y = (i - 1.5) * 0.50
        b += pad_smd(str(i + 1), -1.275, y, 0.65, 0.25)   # Left: 1..4
        b += pad_smd(str(8 - i),  1.275, y, 0.65, 0.25)   # Right: 8..5
    b += fp_keepout_rect(-0.25, -0.95, 0.25, 0.95, layer="F.Cu", allow_pads=False)
    write_fp("APMemory_USON-8_3x2mm", b)

    # 2d. T201640MFBDE2X SMD2016-4P 2.0x1.6x0.50mm 40MHz Crystal (t2016_p-2.png)
    b = fp_header("Crystal_SMD_2016-4Pin_2.0x1.6mm", "T201640MFBDE2X 40MHz SMD2016-4P crystal (C20885029)", "crystal 2016 40mhz")
    b += rect_lines(-1.30, -1.10, 1.30, 1.10, "F.CrtYd", 0.05)
    b += rect_lines(-1.00, -0.80, 1.00, 0.80, "F.Fab", 0.1)
    # Top View: #1 bot-left, #2 bot-right(GND), #3 top-right, #4 top-left(GND)
    b += pad_smd("1", -0.675,  0.525, 0.85, 0.75)
    b += pad_smd("2",  0.675,  0.525, 0.85, 0.75)
    b += pad_smd("3",  0.675, -0.525, 0.85, 0.75)
    b += pad_smd("4", -0.675, -0.525, 0.85, 0.75)
    write_fp("Crystal_SMD_2016-4Pin_2.0x1.6mm", b)

    # 2b. TI UQFN-12 RUT0012A (TXU0204RUTR 1.7x2.0x0.55mm, txu_rut-36.png)
    b = fp_header("TI_UQFN-12_1.7x2.0mm_P0.4mm", "TI TXU0204RUTR UQFN-12 1.7x2.0x0.55mm (C5217875)", "uqfn12 txu0204")
    b += rect_lines(-1.17, -1.32, 1.17, 1.32, "F.CrtYd", 0.05)
    b += rect_lines(-0.85, -1.00, 0.85, 1.00, "F.Fab", 0.1)
    for i in range(5):
        b += pad_smd(str(i + 1), -0.70, -0.80 + i * 0.40, 0.70, 0.20)
    b += pad_smd("6", 0.00, 0.85, 0.20, 0.70)
    for i in range(5):
        b += pad_smd(str(i + 7), 0.70, 0.80 - i * 0.40, 0.70, 0.20)
    b += pad_smd("12", 0.00, -0.85, 0.20, 0.70)
    write_fp("TI_UQFN-12_1.7x2.0mm_P0.4mm", b)

    # 2c. TI UQFN-16 RSV0016A (SN74AVC4T774RSVR 1.8x2.6x0.55mm, C779392, sn74_rsv-29.png)
    b = fp_header("TI_UQFN-16_1.8x2.6mm_P0.4mm", "TI SN74AVC4T774RSVR UQFN-16 1.8x2.6x0.55mm (C779392)", "uqfn16 rsv16 sn74avc4t774")
    b += rect_lines(-1.25, -1.65, 1.25, 1.65, "F.CrtYd", 0.05)
    b += rect_lines(-0.90, -1.30, 0.90, 1.30, "F.Fab", 0.1)
    for i in range(4):
        y = -0.60 + i * 0.40
        b += pad_smd(str(i + 1), -0.80, y, 0.60, 0.20)
        b += pad_smd(str(12 - i), 0.80, y, 0.60, 0.20)
    for i in range(4):
        x = -0.60 + i * 0.40
        b += pad_smd(str(5 + i), x, 1.20, 0.20, 0.60)
        b += pad_smd(str(16 - i), x, -1.20, 0.20, 0.60)
    write_fp("TI_UQFN-16_1.8x2.6mm_P0.4mm", b)

    # 3. ShouHan NANO SIM 7P H1.37 (sim_p-1.png)
    b = fp_header("ShouHan_NANO_SIM_7P_H1.37", "SHOU HAN NANO SIM 7P H1.37 (C7529384)", "nano sim")
    b += rect_lines(-6.8, -7.2, 6.8, 7.2, "F.CrtYd", 0.05)
    b += rect_lines(-6.5, -6.9, 6.5, 6.9, "F.Fab", 0.1)
    # Top row contact pins C3, C7, C2, C6, C1, C5 at 1.27mm pitch + CD at +0.95mm
    sim_pins = [("C3", -3.40), ("C7", -2.13), ("C2", -0.86), ("C6", 0.41), ("C1", 1.68), ("C5", 2.95), ("CD", 3.90)]
    for nm, x in sim_pins:
        b += pad_smd(nm, x, -6.40, 0.80, 1.14)
    # 4 GND shell tabs
    for gx, gy in [(-6.15, -4.60), (6.15, -4.60), (-6.15, 5.90), (6.15, 5.90)]:
        b += pad_smd("GND", gx, gy, 1.10, 2.10)
    write_fp("ShouHan_NANO_SIM_7P_H1.37", b)

    # 3b. XUNPU SMN-305-ARP7 Hinged 4FF Nano-SIM (13.00 x 14.10 x 1.40mm, C720512, verified C720512.pdf p.1 & EasyEDA C720512)
    # 4.10mm from C1..C7 centerline (Y=-6.45) -> upper GND shield tabs at Y=-2.35; +8.80mm -> lower SW/GND tabs at Y=+6.45 (F-07)
    b = fp_header("XUNPU_SMN-305-ARP7", "XUNPU SMN-305-ARP7 Hinged Nano SIM 13.0x14.1x1.4mm (C720512)", "nano sim smn305")
    b += rect_lines(-6.55, -7.10, 6.55, 7.40, "F.CrtYd", 0.05)
    b += rect_lines(-5.60, -6.75, 5.60, 6.90, "F.Fab", 0.1)
    b += silk_dot(-4.10, -6.45)
    for nm, x in [("C1", -3.175), ("C5", -1.905), ("C2", -0.635), ("C6", 0.635), ("C3", 1.905), ("C7", 3.175)]:
        b += pad_smd(nm, x, -6.45, 0.90, 1.20)
    b += pad_smd("GND", -5.85, -2.35, 1.30, 1.80)
    b += pad_smd("GND",  5.85, -2.35, 1.30, 1.80)
    b += pad_smd("SW",  -5.85,  6.45, 1.30, 1.80)  # Bottom-left card detect switch (WITH CARD: closes to C5 GND = active-LOW)
    b += pad_smd("GND",  5.85,  6.45, 1.30, 1.80)
    write_fp("XUNPU_SMN-305-ARP7", b)

    # 4. Ignion NN03-310 (nn03_p-4.png, 30.0 x 3.0mm)
    b = fp_header("Ignion_NN03-310", "Ignion TRIO mXTEND NN03-310 30x3x1mm LTE antenna", "antenna lte")
    b += rect_lines(-15.5, -2.0, 15.5, 2.0, "F.CrtYd", 0.05)
    b += rect_lines(-15.0, -1.5, 15.0, 1.5, "F.Fab", 0.1)
    b += pad_smd("1", -12.75, 0.0, 1.00, 2.50)   # RF feed pad
    b += pad_smd("2", -14.25, 0.0, 1.00, 2.50)   # Anchor / GND pad left
    b += pad_smd("3", 0.0, 0.0, 2.00, 2.50)      # Center anchor pad
    b += pad_smd("4", 13.50, 0.0, 3.00, 2.50)    # Right anchor pad
    write_fp("Ignion_NN03-310", b)

    # 5. PulseLarsen W3008 2.4GHz Ceramic Chip Antenna (C581402 Issue 1823 p.5, 3.20x1.60x1.10mm, 3-pad layout; kn-039084 v5 §3.1)
    # 4.00mm outer X span, 2.40mm inner X gap (X=+-1.60mm); 0.30mm Y gap between Pad 1 (Feed) & Pad 2 (edge GND); 4.00x4.25mm 8L keepout.
    b = fp_header("PulseLarsen_W3008", "PulseLarsen W3008 2.4GHz 3.2x1.6x1.1mm 3-pad ceramic antenna (C581402)", "antenna 2.4g w3008 C581402", ref_y=-1.4, val_y=1.4)
    b += rect_lines(-2.10, -0.90, 2.10, 0.90, "F.CrtYd", 0.05)
    b += rect_lines(-1.60, -0.80, 1.60, 0.80, "F.Fab", 0.1)
    b += silk_dot(2.18, 0.475, 0.10)              # Pad 1 (50R Feed) marker outside courtyard
    b += pad_smd("1",  1.6000,  0.4750, 0.80, 0.65)  # Feed (50R CPWG; [+1.20..+2.00, +0.15..+0.80])
    b += pad_smd("2",  1.6000, -0.4750, 0.80, 0.65)  # GND (board-edge shunt-GND; [+1.20..+2.00, -0.80..-0.15], 0.30mm Y gap to Pad 1)
    b += pad_smd("3", -1.6000,  0.0000, 0.80, 1.60)  # GND (west anchor; [-2.00..-1.20, -0.80..+0.80])
    write_fp("PulseLarsen_W3008", b)

    # 8. TI TPS22916CNYFPR DSBGA-4 (SLVSDO5F YFP0004: 0.78x0.78x0.50mm, 0.40mm pitch, D=0.220mm NSMD +0.030mm mask -> 0.120mm LPI dam; C2655476)
    b = fp_header("TI_TPS22916CNYFPR_DSBGA-4", "TI TPS22916CNYFPR DSBGA-4 0.78x0.78mm P0.40mm slow-slew no-QOD load switch (C2655476)", "dsbga4 tps22916cn C2655476", ref_y=-1.0, val_y=1.0)
    b += rect_lines(-0.55, -0.55, 0.55, 0.55, "F.CrtYd", 0.05)
    b += rect_lines(-0.39, -0.39, 0.39, 0.39, "F.Fab", 0.1)
    b += silk_dot(-0.52, -0.52, 0.10)
    for nm, x, y in [("A1", -0.2000, -0.2000), ("A2", 0.2000, -0.2000), ("B1", -0.2000, 0.2000), ("B2", 0.2000, 0.2000)]:
        b += pad_smd(nm, x, y, 0.220, 0.220, shape="circle", mask_margin=0.0300)
    write_fp("TI_TPS22916CNYFPR_DSBGA-4", b)

    # 9. TI TPS22965DSGR UDFN-8 (2.0 x 2.0mm, 0.5mm pitch + EP 9 w/ 1x2 segmented paste)
    b = fp_header("TI_TPS22965DSGR_UDFN-8", "TI TPS22965DSGR WSON-8 2x2mm 4A load switch (C122837)", "wson8 udfn8")
    b += rect_lines(-1.45, -1.25, 1.45, 1.25, "F.CrtYd", 0.05)
    b += rect_lines(-1.00, -1.00, 1.00, 1.00, "F.Fab", 0.1)
    for i in range(4):
        y = (i - 1.5) * 0.50
        b += pad_smd(str(i + 1), -0.95, y, 0.65, 0.25)
        b += pad_smd(str(8 - i), 0.95, y, 0.65, 0.25)
    b += pad_smd_epad_window("9", 0.0, 0.0, 0.85, 1.55, 1, 2, coverage=0.58, gap=0.18, margin=0.08)
    write_fp("TI_TPS22965DSGR_UDFN-8", b)

    # 10. TI TPS63020DSJR VSON-14 (3.0 x 4.0mm, 0.5mm pitch + EP 15 w/ 2x3 window-pane paste)
    b = fp_header("TI_TPS63020DSJR_VSON-14", "TI TPS63020DSJR VSON-14-EP 3x4mm 3A buck-boost (C15483)", "vson14 tps63020")
    b += rect_lines(-1.97, -2.12, 1.97, 2.12, "F.CrtYd", 0.05)
    b += rect_lines(-1.50, -2.00, 1.50, 2.00, "F.Fab", 0.1)
    for i in range(7):
        y = (i - 3.0) * 0.50
        b += pad_smd(str(i + 1), -1.45, y, 0.80, 0.28)
        b += pad_smd(str(14 - i), 1.45, y, 0.80, 0.28)
    b += pad_smd_epad_window("15", 0.0, 0.0, 1.55, 3.20, 2, 3, coverage=0.55, gap=0.20, margin=0.10)
    write_fp("TI_TPS63020DSJR_VSON-14", b)

    # 11. NXP PCA9535AHF,128 HWQFN-24 (4.0 x 4.0mm, 0.5mm pitch + EP 25 w/ 2x2 window-pane paste)
    b = fp_header("NXP_PCA9535AHF_HWQFN-24", "NXP PCA9535AHF HWQFN-24 4x4mm 16-bit I2C expander (C2669654)", "hwqfn24 pca9535")
    b += rect_lines(-2.42, -2.42, 2.42, 2.42, "F.CrtYd", 0.05)
    b += rect_lines(-2.00, -2.00, 2.00, 2.00, "F.Fab", 0.1)
    for i in range(6):
        off = (i - 2.5) * 0.50
        b += pad_smd(str(i + 1), -1.95, off, 0.70, 0.25)        # Left: 1..6 (top->bot)
        b += pad_smd(str(i + 7), off, 1.95, 0.25, 0.70)         # Bot: 7..12 (left->right)
        b += pad_smd(str(i + 13), 1.95, -off, 0.70, 0.25)       # Right: 13..18 (bot->top)
        b += pad_smd(str(i + 19), -off, -1.95, 0.25, 0.70)      # Top: 19..24 (right->left)
    b += pad_smd_epad_window("25", 0.0, 0.0, 2.50, 2.50, 2, 2, coverage=0.55, gap=0.25, margin=0.12)
    write_fp("NXP_PCA9535AHF_HWQFN-24", b)

    # 12. Maxim MAX17048G+T10 DFN-8 (2.0 x 2.0mm + EP 9 w/ 2x1 segmented paste)
    b = fp_header("Maxim_MAX17048G_DFN-8", "MAX17048G+T10 TDFN-8 2x2mm fuel gauge (C2682616)", "dfn8 max17048")
    b += rect_lines(-1.12, -1.40, 1.12, 1.40, "F.CrtYd", 0.05)
    b += rect_lines(-1.00, -1.00, 1.00, 1.00, "F.Fab", 0.1)
    for i in range(4):
        x = (i - 1.5) * 0.50
        b += pad_smd(str(i + 1), x, 0.95, 0.28, 0.65)           # Bot: 1..4
        b += pad_smd(str(8 - i), x, -0.95, 0.28, 0.65)          # Top: 8..5
    b += pad_smd_epad_window("9", 0.0, 0.0, 1.55, 0.85, 2, 1, coverage=0.58, gap=0.18, margin=0.08)
    write_fp("Maxim_MAX17048G_DFN-8", b)

    # 13. InvenSense ICS-43434 LGA-6 (DS-000069 v1.2 Fig 3/13/14/15: 3.50 x 2.65 x 0.98mm U-pattern + Pad 3 annular seal ring)
    b = fp_header("InvenSense_ICS-43434_LGA-6", "TDK InvenSense ICS-43434 I2S MEMS mic DS-000069 (C5656610)", "lga6 mic")
    b += rect_lines(-1.95, -1.525, 1.95, 1.525, "F.CrtYd", 0.05)
    b += rect_lines(-1.75, -1.325, 1.75, 1.325, "F.Fab", 0.1)
    b += silk_dot(1.92, -1.25, 0.10)  # Pin 1 (WS) top-right corner per Fig 3 rotated 90 deg CCW (port at -X)
    # 5 rectangular 1:1 signal/power pads (0.522 x 0.600mm) in U-pattern; exact offsets from Fig 13 & Fig 15
    mic_pads = [
        ("1", 1.3640, -0.9000),  # WS (outer top-right, Pin 1)
        ("2", 0.5420, -0.9000),  # LR (inner top)
        ("4", 0.5420,  0.9000),  # SCK (inner bottom)
        ("5", 1.3640,  0.9000),  # VDD (outer bottom-right)
        ("6", 1.3640,  0.0000),  # SD (outer middle-right)
    ]
    for nm, x, y in mic_pads:
        b += pad_smd(nm, x, y, 0.522, 0.600)
    # Pad 3 (GND): concentric annular solder seal ring (OD=1.625, ID=1.025mm) + 4-quadrant F.Paste around 0.80mm NPTH bottom acoustic port
    b += pad_smd_annular("3", -0.7100, 0.0000, od=1.625, id_mm=1.025, paste_gap=0.10, paste_id=1.125)
    b += pad_npth(-0.710, 0.000, 0.80)
    write_fp("InvenSense_ICS-43434_LGA-6", b)

    # 14. YSMC0320H-1R5MB (3.0 x 3.0 x 2.0mm power inductor)
    b = fp_header("YSMC0320H-1R5MB_3x3", "YSMC0320H-1R5MB 1.5uH 6.5A 3x3x2mm inductor (C41405950)", "inductor 3x3")
    b += rect_lines(-1.80, -1.80, 1.80, 1.80, "F.CrtYd", 0.05)
    b += rect_lines(-1.50, -1.50, 1.50, 1.50, "F.Fab", 0.1)
    b += pad_smd("1", -1.05, 0.0, 1.10, 2.70)
    b += pad_smd("2", 1.05, 0.0, 1.10, 2.70)
    write_fp("YSMC0320H-1R5MB_3x3", b)

    # 15. Dragonstate HDK-150808ZA-8P (15x8x2.5mm spring speaker, C52164134; DSE-5039 Rev 1 p.6 opposite-end ENIG pads 13.75mm c-c)
    b = fp_header("Dragonstate_HDK-150808ZA-8P", "Dragonstate HDK-150808ZA-8P 15x8x2.5mm spring speaker (C52164134)", "speaker")
    b += rect_lines(-7.90, -4.15, 7.90, 4.15, "F.CrtYd", 0.05)
    b += rect_lines(-7.50, -4.00, 7.50, 4.00, "F.Fab", 0.1)
    b += silk_dot(-6.875, 1.55, 0.12)  # '+' Pad 1 polarity mark
    # Opposite-end compression spring contact pads at x=+-6.875mm (13.75mm c-c), y=+3.00mm (no solder paste)
    b += pad_smd_nopaste("1", -6.875, 3.00, 1.60, 2.00)
    b += pad_smd_nopaste("2",  6.875, 3.00, 1.60, 2.00)
    write_fp("Dragonstate_HDK-150808ZA-8P", b)

    # 16. K2-1107ST-A4DW-06 (retained in lib for reference; SW1/SW2/SW4 use SW_SPST_EVQP7C C388883!)
    b = fp_header("K2-1107ST-A4DW-06", "K2-1107ST-A4DW-06 tact switch (C118141)", "switch tact")
    b += rect_lines(-3.3, -2.1, 3.3, 2.1, "F.CrtYd", 0.05)
    b += rect_lines(-3.05, -1.8, 3.05, 1.8, "F.Fab", 0.1)
    b += pad_smd("1", -1.40, -1.30, 1.10, 1.00)
    b += pad_smd("2", 1.40, -1.30, 1.10, 1.00)
    b += pad_smd("3", -2.85, 1.00, 1.00, 1.20)
    b += pad_smd("3", 2.85, 1.00, 1.00, 1.20)
    write_fp("K2-1107ST-A4DW-06", b)

    # 17. Korean Hroparts K3-1311S-F1 (C2911497 p.1 PCB Pattern Layout; ME-02 fixed symmetric 2.70mm body Y=[-1.35..+1.35], CrtYd Y=[-2.85..+1.50])
    b = fp_header("K3-1311S-F1", "HRO K3-1311S-F1 3-position SP3T privacy slide switch (C2911497, symmetric 2.70mm body)", "switch slide sp3t C2911497")
    b += rect_lines(-5.95, -2.85, 5.95, 1.50, "F.CrtYd", 0.05)
    b += rect_lines(-5.25, -1.35, 5.25, 1.35, "F.Fab", 0.1)
    b += silk_dot(-3.85, -2.10, 0.12)
    for nm, x in [("1", -3.000), ("2", -1.500), ("3", 1.500), ("4", 3.000)]:
        b += pad_smd(nm, x, -2.075, 0.90, 1.25)
    b += pad_smd("5", -5.300, 0.000, 1.00, 0.90)
    b += pad_smd("5",  5.300, 0.000, 1.00, 0.90)
    b += pad_npth(-2.500, 0.000, 0.90)
    b += pad_npth( 2.500, 0.000, 0.90)
    write_fp("K3-1311S-F1", b)

    # 18. LEADER LD0832AA-0099F Sealed Z-Axis Coin LRA Wire Solder Pads (C2682305, D8.0x3.25mm non-reflow on rear-lid 3M 9448HK PSA; kn-039084 v5 §2.1)
    # 2x bare-ENIG 1.60x1.20mm B.Cu wire pads at 2.50mm pitch (at B.Cu (29.10, 24.25, 0 deg) -> M1.1=(29.10,23.00) HAP_OUT_P, M1.2=(29.10,25.50) HAP_OUT_N);
    # excluded from JLCPCB SMT BOM & CPL (hand-tack 32 AWG tinned leads <=350C <=2s after reflow; NEVER pass coin LRA through SMT reflow).
    b = fp_header(
        "LEADER_LD0832_WirePads_2P",
        "LEADER LD0832AA-0099F D8.0x3.25mm Coin LRA 2x 1.60x1.20mm B.Cu hand-solder wire pads (C2682305 loose, rear-lid PSA, DNP on SMT CPL)",
        "lra haptic wirepads hand-solder rear-lid-psa C2682305",
        attrs=("smd", "exclude_from_pos_files", "exclude_from_bom", "dnp"),
        ref_y=-2.5, val_y=2.5,
    )
    b += rect_lines(-0.95, -2.00, 0.95, 2.00, "F.CrtYd", 0.05)
    b += rect_lines(-0.80, -1.85, 0.80, 1.85, "F.Fab", 0.1)
    for pol_lyr in ("F.SilkS", "F.Fab"):
        # '+' marker adjacent to Pad 1 (y=-1.25, HAP_OUT_P Red) and '-' adjacent to Pad 2 (y=+1.25, HAP_OUT_N Black)
        b += f'\t(fp_line (start -1.450 -1.250) (end -1.050 -1.250) (stroke (width 0.150) (type solid)) (layer "{pol_lyr}"))\n'
        b += f'\t(fp_line (start -1.250 -1.450) (end -1.250 -1.050) (stroke (width 0.150) (type solid)) (layer "{pol_lyr}"))\n'
        b += f'\t(fp_line (start -1.450  1.250) (end -1.050  1.250) (stroke (width 0.150) (type solid)) (layer "{pol_lyr}"))\n'
    b += pad_smd_nopaste("1", 0.0000, -1.2500, 1.60, 1.20)  # M+ (HAP_OUT_P, Red 32 AWG, rear-lid PSA LRA)
    b += pad_smd_nopaste("2", 0.0000,  1.2500, 1.60, 1.20)  # M- (HAP_OUT_N, Black 32 AWG, rear-lid PSA LRA)
    write_fp("LEADER_LD0832_WirePads_2P", b)

    # 19. MFF2 eUICC DFN-8 (5.0 x 6.0mm, DNP)
    b = fp_header("MFF2_eUICC_DFN-8_5x6mm", "MFF2 eUICC DFN-8 5x6mm eSIM (DNP)", "mff2 esim", attrs=("smd", "dnp"))
    b += rect_lines(-3.0, -3.4, 3.0, 3.4, "F.CrtYd", 0.05)
    b += rect_lines(-2.5, -3.0, 2.5, 3.0, "F.Fab", 0.1)
    for i in range(4):
        y = (i - 1.5) * 1.27
        b += pad_smd(str(i + 1), -2.40, y, 1.20, 0.70)
        b += pad_smd(str(8 - i), 2.40, y, 1.20, 0.70)
    b += pad_smd("9", 0.0, 0.0, 2.00, 4.00)
    write_fp("MFF2_eUICC_DFN-8_5x6mm", b)

    # 20. Assembly-Only mechanical/module BOM marker (DISP1, TP1, CAM1, BT1, RT1, B2)
    b = fp_header("Charm_Assembly_Only", "Off-board/mechanical BOM reference (exclude from SMT CPL)", "assembly", attrs=("virtual", "exclude_from_pos_files"))
    b += rect_lines(-1.0, -1.0, 1.0, 1.0, "F.Fab", 0.1)
    write_fp("Charm_Assembly_Only", b)

    # 21. JST BM03B-ACHSS-GAN-ETF(LF)(SN) 1.20mm 3P Vertical SMD Battery Header (C5118705, JST ACH p.1 <2, 3 circuits>; kn-039084 v5 §1.4 & §7)
    # 5.40 x 4.30 x 1.40mm mated (2.0A w/ AWG28; mates ACHR-03V-S + SACH-003G-P0.2):
    #   3x signal pads 0.60x0.85mm at X in {-1.20, 0.00, +1.20}, Y=-1.875 (Y in [-2.30, -1.45]): 1=GND, 2=BQ_TS (RT1), 3=+VBAT
    #   2x SMT retention tabs MP 0.70x0.80mm at X=+-2.35, Y=+1.90 (|X| in [2.00, 2.70], Y in [+1.50, +2.30]); 5.40x4.60mm outer envelope, 3.75mm tab-to-sig-inner.
    b = fp_header(
        "JST_BM03B-ACHSS-GAN-ETF",
        "JST BM03B-ACHSS-GAN-ETF(LF)(SN) 1.20mm 3P 2.0A H=1.40mm SMD battery header (C5118705: 1=GND, 2=BQ_TS, 3=+VBAT)",
        "jst ach 1.2mm 3p battery C5118705",
        ref_y=-3.0, val_y=3.0,
    )
    b += rect_lines(-2.95, -2.55, 2.95, 2.55, "F.CrtYd", 0.05)
    b += rect_lines(-2.70, -2.15, 2.70, 2.15, "F.Fab", 0.1)
    b += silk_dot(-1.95, -2.15, 0.12)
    for pol_lyr in ("F.SilkS", "F.Fab"):
        # '-' at Pin 1 (x=-1.20, GND) and '+' at Pin 3 (x=+1.20, +VBAT)
        b += f'\t(fp_line (start -2.550 -1.875) (end -1.950 -1.875) (stroke (width 0.180) (type solid)) (layer "{pol_lyr}"))\n'
        b += f'\t(fp_line (start  1.950 -1.875) (end  2.550 -1.875) (stroke (width 0.180) (type solid)) (layer "{pol_lyr}"))\n'
        b += f'\t(fp_line (start  2.250 -2.175) (end  2.250 -1.575) (stroke (width 0.180) (type solid)) (layer "{pol_lyr}"))\n'
    b += pad_smd("1",  -1.2000, -1.8750, 0.60, 0.85)  # Pin 1 = GND (Black -, RT1 return)
    b += pad_smd("2",   0.0000, -1.8750, 0.60, 0.85)  # Pin 2 = BQ_TS (RT1 10k B=3950K pouch NTC)
    b += pad_smd("3",   1.2000, -1.8750, 0.60, 0.85)  # Pin 3 = +VBAT (Red +)
    b += pad_smd("MP", -2.3500,  1.9000, 0.70, 0.80)  # SMT retention tab MP1 (GND)
    b += pad_smd("MP",  2.3500,  1.9000, 0.70, 0.80)  # SMT retention tab MP2 (GND)
    write_fp("JST_BM03B-ACHSS-GAN-ETF", b)

    # 22b. JLCPCB PCBA Global Optical Fiducial (1.0mm bare ENIG Cu dot, 2.0mm solder-mask opening, no paste, exclude BOM/CPL)
    b = fp_header(
        "Charm_Fiducial_1mm_Mask2mm",
        "JLCPCB global optical fiducial 1.0mm Cu / 2.0mm mask opening",
        "fiducial jlcpcb",
        attrs=("smd", "exclude_from_pos_files", "exclude_from_bom"),
        ref_y=-1.5, val_y=1.5,
    )
    b += '\t(fp_circle (center 0 0) (end 1.02 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
    b += '\t(fp_circle (center 0 0) (end 1.00 0) (stroke (width 0.10) (type solid)) (fill no) (layer "F.Fab"))\n'
    b += '\t(pad "" smd circle (at 0 0) (size 1.0000 1.0000) (layers "F.Cu" "F.Mask") (solder_mask_margin 0.5000))\n'
    write_fp("Charm_Fiducial_1mm_Mask2mm", b)

    # 22c. Day-1 Bring-Up Test Pad (D1.00mm bare ENIG circle, B.Cu-accessible, no stencil paste, excluded from SMT BOM/CPL)
    b = fp_header(
        "Charm_TestPad_1P",
        "1.0mm bare ENIG bring-up test pad (B.Cu accessible, exclude from SMT BOM/CPL)",
        "testpad bringup",
        attrs=("smd", "exclude_from_pos_files", "exclude_from_bom"),
        ref_y=-1.1, val_y=1.1,
    )
    b += '\t(fp_circle (center 0 0) (end 0.65 0) (stroke (width 0.05) (type solid)) (fill no) (layer "F.CrtYd"))\n'
    b += '\t(fp_circle (center 0 0) (end 0.50 0) (stroke (width 0.10) (type solid)) (fill no) (layer "F.Fab"))\n'
    b += pad_smd_nopaste("1", 0.0, 0.0, 1.0, 1.0, shape="circle")
    write_fp("Charm_TestPad_1P", b)

    # 23. AT6558R-5N32 QFN-40-1EP 5.0x5.0x0.90mm P0.40mm EP3.4x3.4mm (C500608, at6_pkg-22.png, 3x3 window-pane EPAD paste)
    b = fp_header("QFN-40-1EP_5x5mm_P0.4mm_EP3.4x3.4mm", "AT6558R-5N32 QFN-40 5x5x0.90mm P0.4mm EP3.4x3.4mm (C500608)", "qfn40 at6558r gnss", ref_y=-3.2, val_y=3.2)
    b += rect_lines(-2.85, -2.85, 2.85, 2.85, "F.CrtYd", 0.05)
    b += rect_lines(-2.50, -2.50, 2.50, 2.50, "F.Fab", 0.1)
    b += '\t(fp_circle (center -2.70 -2.20) (end -2.60 -2.20) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    for i in range(10):
        off = (i - 4.5) * 0.40
        b += pad_smd(str(i + 1),  -2.40,  off, 0.65, 0.22)       # Left: 1..10 (top->bot)
        b += pad_smd(str(i + 11),  off,   2.40, 0.22, 0.65)      # Bot: 11..20 (left->right)
        b += pad_smd(str(i + 21),  2.40, -off, 0.65, 0.22)       # Right: 21..30 (bot->top)
        b += pad_smd(str(i + 31), -off,  -2.40, 0.22, 0.65)      # Top: 31..40 (right->left)
    b += pad_smd_epad_window("41", 0.0, 0.0, 3.40, 3.40, 3, 3, coverage=0.55, gap=0.25, margin=0.15)
    write_fp("QFN-40-1EP_5x5mm_P0.4mm_EP3.4x3.4mm", b)

    # 24. Qualcomm/RF360 B39162B4327P810 Quad-Constellation GNSS SAW Filter 1.4x1.1x0.45mm 5-pad (C2650956 p.5 Fig. 2 THRU/Top View; kn-039084 v5 §3.2)
    # 5x 0.30x0.375mm pads (0.20mm gap): 1=Input (-0.50,0), 2=GND (0,+0.2875), 3=GND (+0.50,+0.2875), 4=Output (+0.50,-0.2875), 5=GND (0,-0.2875).
    b = fp_header("Qualcomm_B39162B4327P810_1.4x1.1mm", "Qualcomm/RF360 B39162B4327P810 GPS/GAL/BDS/GLO SAW Filter 1.4x1.1x0.45mm (C2650956)", "saw gnss b4327 C2650956", ref_y=-1.2, val_y=1.2)
    b += rect_lines(-0.90, -0.75, 0.90, 0.75, "F.CrtYd", 0.05)
    b += rect_lines(-0.70, -0.55, 0.70, 0.55, "F.Fab", 0.1)
    b += silk_dot(-0.88, 0.42, 0.10)  # Pin 1 marking dot per Fig. 2 Top View
    b += pad_smd("1", -0.5000,  0.0000, 0.300, 0.375)  # Input (left center)
    b += pad_smd("2",  0.0000,  0.2875, 0.300, 0.375)  # GND (bottom middle)
    b += pad_smd("3",  0.5000,  0.2875, 0.300, 0.375)  # GND (bottom right)
    b += pad_smd("4",  0.5000, -0.2875, 0.300, 0.375)  # Output (top right)
    b += pad_smd("5",  0.0000, -0.2875, 0.300, 0.375)  # GND (top middle)
    write_fp("Qualcomm_B39162B4327P810_1.4x1.1mm", b)

    # 24b. DAPU T2016C-A5A9-26.00MHz 26.000MHz +-0.5ppm 1.70-3.63V Clipped-Sine TCXO 2.05x1.65x0.70mm (C7503005 DPTC2016 v1.0 p.4 Top View; kn-039084 v5 §3.4)
    # 4x 0.63x0.825mm pads @ (+-0.910, +-0.6125) -> 2.45x2.05mm outer, 1.19x0.40mm inner gap; Pin 1=NC (float!), Pin 2=GND, Pin 3=OUT, Pin 4=VCC.
    b = fp_header("DAPU_T2016C_2.0x1.6mm", "DAPU T2016C-A5A9-26.00MHz +-0.5ppm TCXO 2.05x1.65x0.70mm Pin1=NC (C7503005)", "tcxo 26mhz 2016 dapu C7503005", ref_y=-1.5, val_y=1.5)
    b += rect_lines(-1.35, -1.15, 1.35, 1.15, "F.CrtYd", 0.05)
    b += rect_lines(-1.025, -0.825, 1.025, 0.825, "F.Fab", 0.1)
    b += silk_dot(-1.42, 0.612, 0.10)  # Pin 1 bottom-left dot outside courtyard
    b += pad_smd("1", -0.9100,  0.6125, 0.630, 0.825)  # NC (strictly floating — do not tie to GND!)
    b += pad_smd("2",  0.9100,  0.6125, 0.630, 0.825)  # GND
    b += pad_smd("3",  0.9100, -0.6125, 0.630, 0.825)  # OUTPUT (26.000 MHz clipped sine)
    b += pad_smd("4", -0.9100, -0.6125, 0.630, 0.825)  # VCC (1.70-3.63V)
    write_fp("DAPU_T2016C_2.0x1.6mm", b)

    # 24c. TI TPD2E2U06DRLR SOT-5X3 / DRL0005A 1.60x1.20x0.60mm P0.50mm VBUS-Free USB D+/D- TVS (C1972959 SLVSAC7E DRL0005A Example Board Layout: 5x 0.67x0.30 @ X=+-0.74, Y=-0.5/0/+0.5)
    b = fp_header("Texas_R-PDSO-N5_DRL-5", "TI TPD2E2U06DRLR SOT-5X3 DRL0005A 1.6x1.2x0.6mm VBUS-free USB ESD TVS (C1972959)", "tvs esd usb sot553 drl5 C1972959", ref_y=-1.3, val_y=1.3)
    b += rect_lines(-1.25, -0.95, 1.25, 0.95, "F.CrtYd", 0.05)
    b += rect_lines(-0.60, -0.80, 0.60, 0.80, "F.Fab", 0.1)
    b += silk_dot(-1.35, -0.50, 0.10)
    b += pad_smd("1", -0.7400, -0.5000, 0.670, 0.300)  # NC
    b += pad_smd("2", -0.7400,  0.0000, 0.670, 0.300)  # NC
    b += pad_smd("3", -0.7400,  0.5000, 0.670, 0.300)  # IO1 (USB_D_N)
    b += pad_smd("4",  0.7400,  0.5000, 0.670, 0.300)  # GND
    b += pad_smd("5",  0.7400, -0.5000, 0.670, 0.300)  # IO2 (USB_D_P)
    write_fp("Texas_R-PDSO-N5_DRL-5", b)

    # 25. Maxim MAX2659ELT+T 6-uDFN 1.0x1.5x0.75mm P0.50mm (C28043, lna_max2659_p-1.png)
    b = fp_header("Maxim_uDFN-6_1.5x1.0mm_P0.5mm", "Maxim MAX2659ELT+T GNSS LNA uDFN-6 1.0x1.5x0.75mm (C28043)", "udfn6 lna max2659", ref_y=-1.2, val_y=1.2)
    b += rect_lines(-1.00, -0.88, 1.00, 0.88, "F.CrtYd", 0.05)
    b += rect_lines(-0.50, -0.75, 0.50, 0.75, "F.Fab", 0.1)
    b += '\t(fp_circle (center -0.85 -0.65) (end -0.78 -0.65) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    b += pad_smd("1", -0.50, -0.50, 0.62, 0.25)  # GND
    b += pad_smd("2", -0.50,  0.00, 0.62, 0.25)  # GND
    b += pad_smd("3", -0.50,  0.50, 0.62, 0.25)  # RFIN
    b += pad_smd("4",  0.50,  0.50, 0.62, 0.25)  # VCC
    b += pad_smd("5",  0.50,  0.00, 0.62, 0.25)  # SHDN_N
    b += pad_smd("6",  0.50, -0.50, 0.62, 0.25)  # RFOUT
    write_fp("Maxim_uDFN-6_1.5x1.0mm_P0.5mm", b)

    # 16. Infineon BGS12P2L6E6327 TSLP-6-4 / XFDFN-6 0.70x1.10x0.31mm (C3312945, NSMD 0.25x0.25mm @ 0.40mm pitch)
    b = fp_header("Infineon_TSLP-6-4_0.7x1.1mm", "Infineon BGS12P2L6 RF SPDT TSLP-6-4 0.7x1.1x0.31mm", "RF SPDT Switch TSLP-6-4", ref_y=-1.0, val_y=1.0)
    b += rect_lines(-0.35, -0.55, 0.35, 0.55, "F.Fab", 0.1)
    b += rect_lines(-0.48, -0.68, 0.48, 0.68, "F.CrtYd", 0.05)
    b += '\t(fp_circle (center -0.52 -0.52) (end -0.47 -0.52) (stroke (width 0.12) (type solid)) (fill yes) (layer "F.SilkS"))\n'
    b += pad_smd("1", -0.20, -0.40, 0.25, 0.25)  # RF2
    b += pad_smd("2", -0.20,  0.00, 0.25, 0.25)  # GND
    b += pad_smd("3", -0.20,  0.40, 0.25, 0.25)  # RF1
    b += pad_smd("4",  0.20,  0.40, 0.25, 0.25)  # VDD
    b += pad_smd("5",  0.20,  0.00, 0.25, 0.25)  # RFIN
    b += pad_smd("6",  0.20, -0.40, 0.25, 0.25)  # CTRL
    write_fp("Infineon_TSLP-6-4_0.7x1.1mm", b)

    # Copy all referenced standard KiCad footprints into charm.pretty so project is 100% self-contained
    import shutil
    sys_fp = _find_kicad_share("footprints", "KICAD_FOOTPRINT_DIR")
    copy_fps = [
        ("Package_DFN_QFN.pretty", "QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias.kicad_mod"),
        ("Package_BGA.pretty", "LFBGA-153_11.5x13mm_Layout14x14_P0.5mm.kicad_mod"),
        ("Package_DFN_QFN.pretty", "VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm.kicad_mod"),
        ("Package_DFN_QFN.pretty", "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm.kicad_mod"),
        ("Package_DFN_QFN.pretty", "Diodes_DFN1006-3.kicad_mod"),
        ("Package_SO.pretty", "TSSOP-10_3x3mm_P0.5mm.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-666.kicad_mod"),
        ("Package_SO.pretty", "TSSOP-14_4.4x5mm_P0.65mm.kicad_mod"),
        ("Package_SO.pretty", "TSSOP-24_4.4x7.8mm_P0.65mm.kicad_mod"),
        ("Package_DFN_QFN.pretty", "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-523.kicad_mod"),
        ("Button_Switch_SMD.pretty", "SW_SPST_EVQP7C.kicad_mod"),
        ("Package_SO.pretty", "VSSOP-8_2.3x2mm_P0.5mm.kicad_mod"),
        ("Package_SO.pretty", "MSOP-10_3x3mm_P0.5mm.kicad_mod"),
        ("Package_SON.pretty", "Texas_X2SON-4_1x1mm_P0.65mm.kicad_mod"),
        ("Package_LGA.pretty", "Bosch_LGA-14_3x2.5mm_P0.5mm.kicad_mod"),
        ("Package_SON.pretty", "Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-23.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-23-3.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-23-5.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-23-6.kicad_mod"),
        ("Package_TO_SOT_SMD.pretty", "SOT-353_SC-70-5.kicad_mod"),
        ("Connector_Coaxial.pretty", "U.FL_Hirose_U.FL-R-SMT-1_Vertical.kicad_mod"),
        ("Resistor_SMD.pretty", "R_0402_1005Metric.kicad_mod"),
        ("Resistor_SMD.pretty", "R_0603_1608Metric.kicad_mod"),
        ("Resistor_SMD.pretty", "R_0805_2012Metric.kicad_mod"),
        ("Capacitor_SMD.pretty", "C_0402_1005Metric.kicad_mod"),
        ("Capacitor_SMD.pretty", "C_0603_1608Metric.kicad_mod"),
        ("Capacitor_SMD.pretty", "C_0805_2012Metric.kicad_mod"),
        ("Capacitor_Tantalum_SMD.pretty", "CP_EIA-3528-21_Kemet-B.kicad_mod"),
        ("Inductor_SMD.pretty", "L_0402_1005Metric.kicad_mod"),
        ("Inductor_SMD.pretty", "L_0603_1608Metric.kicad_mod"),
        ("Inductor_SMD.pretty", "L_0805_2012Metric.kicad_mod"),
        ("Crystal.pretty", "Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod"),
        ("Crystal.pretty", "Crystal_SMD_3215-2Pin_3.2x1.5mm.kicad_mod"),
        ("Diode_SMD.pretty", "D_SOD-323.kicad_mod"),
        ("Diode_SMD.pretty", "D_SOD-882.kicad_mod"),
        ("LED_SMD.pretty", "LED_0603_1608Metric.kicad_mod"),
    ]
    for lib, fn in copy_fps:
        if fn in ("LFBGA-153_11.5x13mm_Layout14x14_P0.5mm.kicad_mod",
                    "QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias.kicad_mod",
                    "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias.kicad_mod",
                    "VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm.kicad_mod",
                    "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm.kicad_mod",
                    "QFN-16-1EP_3x3mm_P0.5mm_EP1.675x1.675mm.kicad_mod"):
            txt = (sys_fp / lib / fn).read_text()
            txt = re.sub(r'\n\t\(pad "[^"]*" thru_hole .*?\n\t\)', '', txt, flags=re.S)
            # Remove opposite-side copper/mask thermal pad so B.Cu U3/J8 never short F.Cu QFNs
            txt = re.sub(r'\n\t\(pad "[^"]*" smd rect\n\t\t\(at 0 0[^\)]*\)\n\t\t\(size [^\)]+\)(?:\n\t\t\(property [^\)]+\))?\n\t\t\(layers "B\.Cu"(?: "B\.Mask")?\).*?\n\t\)', '', txt, flags=re.S)
            # Apply IPC-7351 Level C courtyard excess (+0.12mm around pads/body)
            bounds = {
                "LFBGA-153_11.5x13mm_Layout14x14_P0.5mm.kicad_mod": (-5.90, -6.65, 5.90, 6.65),
                "QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias.kicad_mod": (-4.00, -4.00, 4.00, 4.00),
                "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias.kicad_mod": (-2.50, -2.50, 2.50, 2.50),
                "VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm.kicad_mod": (-2.00, -2.00, 2.00, 2.00),
                "TQFN-16-1EP_3x3mm_P0.5mm_EP1.23x1.23mm.kicad_mod": (-2.00, -2.00, 2.00, 2.00),
                "QFN-16-1EP_3x3mm_P0.5mm_EP1.675x1.675mm.kicad_mod": (-2.00, -2.00, 2.00, 2.00),
            }[fn]
            # Strip existing F.CrtYd rect/lines and emit clean Level C F.CrtYd rect
            txt = re.sub(r'\n\t\(fp_(?:rect|line)\b.*?\(layer "F\.CrtYd"\)\s*\n\t\)', '', txt, flags=re.S)
            if fn == "LFBGA-153_11.5x13mm_Layout14x14_P0.5mm.kicad_mod":
                # P0-DFM-04 (kn-039084 v5): populate ALL 153/153 D0.25mm NSMD ball lands per Samsung KLMBG2JETD-B041
                # / JESD84-B51 (zero omitted balls — preserves P7 RFU and corner thermal-fatigue anchor balls B1, N14, P13).
                txt = txt.replace("(size 0.24 0.24)", "(size 0.25 0.25)")
            c_rect = f'\n\t(fp_rect\n\t\t(start {bounds[0]} {bounds[1]})\n\t\t(end {bounds[2]} {bounds[3]})\n\t\t(stroke (width 0.05) (type solid))\n\t\t(fill no)\n\t\t(layer "F.CrtYd")\n\t)'
            txt = txt.replace('\n\t(attr ', c_rect + '\n\t(attr ', 1)
            (PRETTY / fn).write_text(txt)
        elif fn in ("R_0402_1005Metric.kicad_mod", "C_0402_1005Metric.kicad_mod", "L_0402_1005Metric.kicad_mod"):
            # IPC-7351 Level C (high-density wearable, 0.08mm courtyard excess -> 0.16mm pad-to-pad clearance;
            # F.Fab carries full 0402 body outline, omitting sub-0.25mm inter-pad silk flecks per IPC-7351C)
            txt = (sys_fp / lib / fn).read_text()
            txt = re.sub(r'\n\t\(fp_line\b.*?\(layer "F\.SilkS"\)\s*\n\t\)', '', txt, flags=re.S)
            txt = re.sub(
                r'\(fp_rect\s+\(start [^\)]+\)\s+\(end [^\)]+\)(.*?)\(layer "F\.CrtYd"\)',
                r'(fp_rect\n\t\t(start -0.84 -0.39)\n\t\t(end 0.84 0.39)\1(layer "F.CrtYd")',
                txt, flags=re.S,
            )
            (PRETTY / fn).write_text(txt)
        elif fn in ("Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod", "Bosch_LGA-14_3x2.5mm_P0.5mm.kicad_mod",
                    "Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm.kicad_mod",
                    "Texas_X2SON-4_1x1mm_P0.65mm.kicad_mod", "SOT-23-6.kicad_mod", "SOT-23.kicad_mod",
                    "SOT-23-3.kicad_mod", "SOT-23-5.kicad_mod",
                    "TSSOP-14_4.4x5mm_P0.65mm.kicad_mod", "TSSOP-24_4.4x7.8mm_P0.65mm.kicad_mod"):
            txt = (sys_fp / lib / fn).read_text()
            b2 = {
                "Crystal_SMD_3225-4Pin_3.2x2.5mm.kicad_mod": (-1.92, -1.57, 1.92, 1.57),
                "Bosch_LGA-14_3x2.5mm_P0.5mm.kicad_mod": (-1.72, -1.47, 1.72, 1.47),
                "Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm.kicad_mod": (-2.00, -1.12, 2.00, 1.12),
                "Texas_X2SON-4_1x1mm_P0.65mm.kicad_mod": (-0.78, -0.60, 0.78, 0.60),
                "SOT-23-6.kicad_mod": (-1.92, -1.55, 1.92, 1.55),
                "SOT-23.kicad_mod": (-1.80, -1.55, 1.80, 1.55),
                "SOT-23-3.kicad_mod": (-1.80, -1.55, 1.80, 1.55),
                "SOT-23-5.kicad_mod": (-1.92, -1.55, 1.92, 1.55),
                "TSSOP-14_4.4x5mm_P0.65mm.kicad_mod": (-3.65, -2.65, 3.65, 2.65),
                "TSSOP-24_4.4x7.8mm_P0.65mm.kicad_mod": (-3.65, -4.05, 3.65, 4.05),
            }[fn]
            txt = re.sub(r'\n\t\(fp_(?:rect|line)\b.*?\(layer "F\.CrtYd"\)\s*\n\t\)', '', txt, flags=re.S)
            c_rect = f'\n\t(fp_rect\n\t\t(start {b2[0]} {b2[1]})\n\t\t(end {b2[2]} {b2[3]})\n\t\t(stroke (width 0.05) (type solid))\n\t\t(fill no)\n\t\t(layer "F.CrtYd")\n\t)'
            txt = txt.replace('\n\t(attr ', c_rect + '\n\t(attr ', 1)
            (PRETTY / fn).write_text(txt)
        elif fn in ("R_0603_1608Metric.kicad_mod", "C_0603_1608Metric.kicad_mod", "L_0603_1608Metric.kicad_mod", "LED_0603_1608Metric.kicad_mod"):
            txt = (sys_fp / lib / fn).read_text()
            if fn != "LED_0603_1608Metric.kicad_mod":
                txt = re.sub(r'\n\t\(fp_line\b.*?\(layer "F\.SilkS"\)\s*\n\t\)', '', txt, flags=re.S)
            txt = re.sub(
                r'\(fp_rect\s+\(start [^\)]+\)\s+\(end [^\)]+\)(.*?)\(layer "F\.CrtYd"\)',
                r'(fp_rect\n\t\t(start -1.35 -0.60)\n\t\t(end 1.35 0.60)\1(layer "F.CrtYd")',
                txt, flags=re.S,
            )
            (PRETTY / fn).write_text(txt)
        elif fn in ("R_0805_2012Metric.kicad_mod", "C_0805_2012Metric.kicad_mod"):
            # IPC-7351 Level C (high-density wearable, 0.10mm courtyard excess over 2.90x1.45 pads)
            txt = (sys_fp / lib / fn).read_text()
            txt = re.sub(
                r'\(fp_rect\s+\(start [^\)]+\)\s+\(end [^\)]+\)(.*?)\(layer "F\.CrtYd"\)',
                r'(fp_rect\n\t\t(start -1.55 -0.83)\n\t\t(end 1.55 0.83)\1(layer "F.CrtYd")',
                txt, flags=re.S,
            )
            (PRETTY / fn).write_text(txt)
        elif fn == "Diodes_DFN1006-3.kicad_mod":
            # 2N7002KN datasheet: widen Gate/Source pads 1 & 2 by +0.05mm (0.25 -> 0.30mm, keeping 0.15mm gap);
            # keep F.SilkS body lines and omit oversized out-of-courtyard pin-1 triangle (F.Fab chamfer marks pin 1)
            txt = (sys_fp / lib / fn).read_text()
            txt = txt.replace("(size 0.25 0.4)", "(size 0.3 0.4)")
            txt = re.sub(r'\n\t\(fp_poly\b.*?\(layer "F\.SilkS"\).*?\n\t\)', '', txt, flags=re.S)
            (PRETTY / fn).write_text(txt)
        elif fn == "SW_SPST_EVQP7C.kicad_mod":
            # Straight-lead Panasonic EVQP7C01P: widen outer pad span 5.00 -> 5.20mm (inner span 2.20mm unchanged)
            txt = (sys_fp / lib / fn).read_text()
            txt = txt.replace("(at -1.8 ", "(at -1.85 ").replace("(at 1.8 ", "(at 1.85 ")
            txt = txt.replace("(size 1.4 1.05)", "(size 1.5 1.05)")
            (PRETTY / fn).write_text(txt)
        elif fn == "CP_EIA-3528-21_Kemet-B.kicad_mod":
            # KEMET T520B107M010ATE070 100uF 10V Case-B polymer tantalum: >=0.15mm polarized anode bracket + '+' cross
            # clearing Pad 1 (-2.49..-0.53, +-1.10) & Pad 2 (+0.53..+2.49, +-1.10) with zero silk-over-copper clipping
            txt = (sys_fp / lib / fn).read_text()
            txt = re.sub(r'\n\t\(fp_line\b.*?\(layer "F\.SilkS"\)\s*\n\t\)', '', txt, flags=re.S)
            plus_silk = (
                '\n\t(fp_line (start -2.45 -1.36) (end -2.45 -1.51) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -2.45 -1.51) (end 1.80 -1.51) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -2.45 1.36) (end -2.45 1.51) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -2.45 1.51) (end 1.80 1.51) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -0.36 0.00) (end 0.04 0.00) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -0.16 -0.20) (end -0.16 0.20) (stroke (width 0.15) (type solid)) (layer "F.SilkS"))'
                '\n\t(fp_line (start -2.35 -1.10) (end -2.35 1.10) (stroke (width 0.18) (type solid)) (layer "F.Fab"))'
            )
            txt = txt.replace('\n\t(pad "1"', plus_silk + '\n\t(pad "1"', 1)
            (PRETTY / fn).write_text(txt)
        else:
            shutil.copy2(sys_fp / lib / fn, PRETTY / fn)



def extract_sys_symbol(sym_file, sym_name, out_name=None):
    txt = (KICAD_SYS_SYM / sym_file).read_text()
    pat = re.compile(rf"\n\t\(symbol \"{re.escape(sym_name)}\"\n.*?(?=\n\t\(symbol |\n\)\s*$)", re.S)
    m = pat.search(txt)
    if not m:
        raise RuntimeError(f"Symbol {sym_name} not found in {sym_file}")
    blk = m.group(0)
    # Resolve (extends "Base") by copying Base and applying overrides if present
    ext = re.search(r'\(extends "([^"]+)"\)', blk)
    if ext:
        base_blk = extract_sys_symbol(sym_file, ext.group(1), out_name=None)
        if out_name:
            base_blk = base_blk.replace(f'(symbol "{ext.group(1)}"', f'(symbol "{out_name}"', 1)
            base_blk = base_blk.replace(f'(symbol "{ext.group(1)}_', f'(symbol "{out_name}_')
        return base_blk
    if out_name and out_name != sym_name:
        blk = blk.replace(f'(symbol "{sym_name}"', f'(symbol "{out_name}"', 1)
        blk = re.sub(rf'\(symbol "{re.escape(sym_name)}_(\d+_\d+)"', rf'(symbol "{out_name}_\1"', blk)
    return blk


def make_pin(name, num, x, y, angle=0, length=2.54, ptype="bidirectional"):
    return (
        f'\t\t\t(pin {ptype} line (at {x:.2f} {y:.2f} {angle}) (length {length:.2f})\n'
        f'\t\t\t\t(name "{name}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t\t(number "{num}" (effects (font (size 1.016 1.016))))\n'
        f'\t\t\t)\n'
    )


def make_custom_sym(name, ref, val, fp, ds, desc, left_pins, right_pins, top_pins=(), bot_pins=(), width=25.4):
    n_rows = max(len(left_pins), len(right_pins), 2)
    h = max((n_rows + 1) * 2.54, 10.16)
    x_l, x_r = -width / 2, width / 2
    y_t, y_b = h / 2, -h / 2
    # Snap rectangle to 2.54mm grid
    y_t = round(y_t / 2.54) * 2.54
    y_b = -y_t
    x_l = -round((width / 2) / 2.54) * 2.54
    x_r = -x_l

    s = f"""\n\t(symbol "{name}"
\t\t(pin_names (offset 1.016))
\t\t(exclude_from_sim no)
\t\t(in_bom yes)
\t\t(on_board yes)
\t\t(property "Reference" "{ref}" (at {x_l:.2f} {y_t + 1.27:.2f} 0) (effects (font (size 1.27 1.27)) (justify left)))
\t\t(property "Value" "{val}" (at {x_l:.2f} {y_b - 1.524:.2f} 0) (effects (font (size 1.27 1.27)) (justify left)))
\t\t(property "Footprint" "{fp}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Datasheet" "{ds}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(property "Description" "{desc}" (at 0 0 0) (effects (font (size 1.27 1.27)) (hide yes)))
\t\t(symbol "{name}_0_1"
\t\t\t(rectangle (start {x_l:.2f} {y_t:.2f}) (end {x_r:.2f} {y_b:.2f}) (stroke (width 0.254) (type default)) (fill (type background)))
\t\t)
\t\t(symbol "{name}_1_1"
"""
    for idx, (nm, num, pt) in enumerate(left_pins):
        y = y_t - (idx + 1) * 2.54
        s += make_pin(nm, num, x_l - 2.54, y, 0, 2.54, pt)
    for idx, (nm, num, pt) in enumerate(right_pins):
        y = y_t - (idx + 1) * 2.54
        s += make_pin(nm, num, x_r + 2.54, y, 180, 2.54, pt)
    for idx, (nm, num, pt) in enumerate(top_pins):
        x = x_l + (idx + 1) * 2.54
        s += make_pin(nm, num, x, y_t + 2.54, 270, 2.54, pt)
    for idx, (nm, num, pt) in enumerate(bot_pins):
        x = x_l + (idx + 1) * 2.54
        s += make_pin(nm, num, x, y_b - 2.54, 90, 2.54, pt)
    s += "\t\t)\n\t)"
    return s


def gen_symbol_lib():
    blocks = []

    # 1. ESP32-S3-PICO-1-N8R8 (Espressif Table 2-1 verified pins 1..57)
    pico_left = [
        ("LNA_IN", "1", "bidirectional"), ("VDD3P3", "2", "power_in"), ("VDD3P3", "3", "power_in"),
        ("CHIP_PU", "4", "input"), ("GPIO0", "5", "bidirectional"), ("GPIO1", "6", "bidirectional"),
        ("GPIO2", "7", "bidirectional"), ("GPIO3", "8", "bidirectional"), ("GPIO4", "9", "bidirectional"),
        ("GPIO5", "10", "bidirectional"), ("GPIO6", "11", "bidirectional"), ("GPIO7", "12", "bidirectional"),
        ("GPIO8", "13", "bidirectional"), ("GPIO9", "14", "bidirectional"), ("GPIO10", "15", "bidirectional"),
        ("GPIO11", "16", "bidirectional"), ("GPIO12", "17", "bidirectional"), ("GPIO13", "18", "bidirectional"),
        ("GPIO14", "19", "bidirectional"), ("VDD3P3_RTC", "20", "power_in"), ("GPIO15", "21", "bidirectional"),
        ("GPIO16", "22", "bidirectional"), ("GPIO17", "23", "bidirectional"), ("GPIO18", "24", "bidirectional"),
        ("GPIO19_USBDM", "25", "bidirectional"), ("GPIO20_USBDP", "26", "bidirectional"), ("GPIO21", "27", "bidirectional"),
        ("SPICS1_PSRAM", "28", "no_connect"), ("VDD_SPI", "29", "power_out"),
    ]
    pico_right = [
        ("VDDA", "56", "power_in"), ("VDDA", "55", "power_in"), ("NC54", "54", "no_connect"), ("NC53", "53", "no_connect"),
        ("GPIO46", "52", "bidirectional"), ("GPIO45", "51", "bidirectional"), ("GPIO44_U0RXD", "50", "bidirectional"),
        ("GPIO43_U0TXD", "49", "bidirectional"), ("GPIO42_MTMS", "48", "bidirectional"), ("GPIO41_MTDI", "47", "bidirectional"),
        ("VDD3P3_CPU", "46", "power_in"), ("GPIO40_MTDO", "45", "bidirectional"), ("GPIO39_MTCK", "44", "bidirectional"),
        ("GPIO38", "43", "bidirectional"), ("GPIO37_PSRAM", "42", "no_connect"), ("GPIO36_PSRAM", "41", "no_connect"),
        ("GPIO35_PSRAM", "40", "no_connect"), ("GPIO34_PSRAM", "39", "no_connect"), ("GPIO33_PSRAM", "38", "no_connect"),
        ("GPIO47", "37", "bidirectional"), ("GPIO48", "36", "bidirectional"), ("NC35", "35", "no_connect"),
        ("NC34", "34", "no_connect"), ("NC33", "33", "no_connect"), ("NC32", "32", "no_connect"),
        ("NC31", "31", "no_connect"), ("NC30", "30", "no_connect"), ("GND", "57", "power_in"),
    ]
    blocks.append(make_custom_sym(
        "ESP32-S3-PICO-1-N8R8", "U", "ESP32-S3-PICO-1-N8R8",
        "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias",
        "https://www.espressif.com/sites/default/files/documentation/esp32-s3-pico-1_datasheet_en.pdf",
        "ESP32-S3 SiP 8MB Flash + 8MB Octal PSRAM LGA-56", pico_left, pico_right, width=35.56
    ))

    # 1b. ESP32-S3FN8 (QFN-56 7x7x0.85mm, 8MB Quad Flash, 38 free 3.3V GPIOs; esp32s3.pdf v1.9)
    fn8_left = [
        ("LNA_IN", "1", "bidirectional"), ("VDD3P3", "2", "power_in"), ("VDD3P3", "3", "power_in"),
        ("CHIP_PU", "4", "input"), ("GPIO0", "5", "bidirectional"), ("GPIO1", "6", "bidirectional"),
        ("GPIO2", "7", "bidirectional"), ("GPIO3", "8", "bidirectional"), ("GPIO4", "9", "bidirectional"),
        ("GPIO5", "10", "bidirectional"), ("GPIO6", "11", "bidirectional"), ("GPIO7", "12", "bidirectional"),
        ("GPIO8", "13", "bidirectional"), ("GPIO9", "14", "bidirectional"), ("GPIO10", "15", "bidirectional"),
        ("GPIO11", "16", "bidirectional"), ("GPIO12", "17", "bidirectional"), ("GPIO13", "18", "bidirectional"),
        ("GPIO14", "19", "bidirectional"), ("VDD3P3_RTC", "20", "power_in"), ("GPIO15", "21", "bidirectional"),
        ("GPIO16", "22", "bidirectional"), ("GPIO17", "23", "bidirectional"), ("GPIO18", "24", "bidirectional"),
        ("GPIO19_USBDM", "25", "bidirectional"), ("GPIO20_USBDP", "26", "bidirectional"), ("GPIO21", "27", "bidirectional"),
        ("SPICS1_GPIO26", "28", "bidirectional"), ("VDD_SPI", "29", "power_out"),
    ]
    fn8_right = [
        ("VDDA", "56", "power_in"), ("VDDA", "55", "power_in"), ("XTAL_P", "54", "passive"), ("XTAL_N", "53", "passive"),
        ("GPIO46", "52", "bidirectional"), ("GPIO45", "51", "bidirectional"), ("GPIO44_U0RXD", "50", "bidirectional"),
        ("GPIO43_U0TXD", "49", "bidirectional"), ("GPIO42_MTMS", "48", "bidirectional"), ("GPIO41_MTDI", "47", "bidirectional"),
        ("VDD3P3_CPU", "46", "power_in"), ("GPIO40_MTDO", "45", "bidirectional"), ("GPIO39_MTCK", "44", "bidirectional"),
        ("GPIO38", "43", "bidirectional"), ("GPIO37", "42", "bidirectional"), ("GPIO36", "41", "bidirectional"),
        ("GPIO35", "40", "bidirectional"), ("GPIO34", "39", "bidirectional"), ("GPIO33", "38", "bidirectional"),
        ("GPIO47_SPICLK_P", "37", "bidirectional"), ("GPIO48_SPICLK_N", "36", "bidirectional"),
        ("SPID_GPIO32", "35", "bidirectional"), ("SPIQ_GPIO31", "34", "bidirectional"),
        ("SPICLK_GPIO30", "33", "bidirectional"), ("SPICS0_GPIO29", "32", "no_connect"),
        ("SPIWP_GPIO28", "31", "bidirectional"), ("SPIHD_GPIO27", "30", "bidirectional"), ("GND", "57", "power_in"),
    ]
    blocks.append(make_custom_sym(
        "ESP32-S3FN8", "U", "ESP32-S3FN8",
        "Package_DFN_QFN:QFN-56-1EP_7x7mm_P0.4mm_EP4x4mm_ThermalVias",
        "https://www.espressif.com/sites/default/files/documentation/esp32-s3_datasheet_en.pdf",
        "ESP32-S3FN8 SoC 8MB Quad Flash + 38 free 3.3V GPIOs QFN-56 (C2913196)", fn8_left, fn8_right, width=35.56
    ))

    # 1c. AP Memory APS6404L-3SQR-ZR 8MB (64Mbit) 3.3V Quad PSRAM USON-8L 3x2mm (aps6404l_p-04.png)
    blocks.append(make_custom_sym(
        "APS6404L-3SQR-ZR", "U", "APS6404L-3SQR-ZR", "charm:APMemory_USON-8_3x2mm",
        "https://www.lcsc.com/datasheet/lcsc_datasheet_2408141418_AP-Memory-APS6404L-3SQR-ZR_C3040877.pdf",
        "8MB (64Mbit) 3.3V Quad SPI PSRAM USON-8L 3x2x0.55mm (C3040877)",
        [("~{CE}", "1", "input"), ("SO_SIO1", "2", "bidirectional"), ("SIO2", "3", "bidirectional"), ("VSS", "4", "power_in")],
        [("VDD", "8", "power_in"), ("SIO3", "7", "bidirectional"), ("SCLK", "6", "input"), ("SI_SIO0", "5", "bidirectional")],
        width=22.86
    ))

    # 2. Quectel EG800Q-NA (LGA-109, verified pins; grouped GND/RESERVED cleanly)
    eg_left = [
        ("VBAT_BB", "42", "power_in"), ("VBAT_RF", "43", "power_in"),
        ("VDD_EXT", "24", "power_out"), ("~{PWRKEY}", "7", "input"),
        ("~{RESET}", "15", "input"), ("STATUS", "25", "output"),
        ("NET_STATUS", "16", "output"), ("PSM_IND", "83", "output"),
        ("MAIN_TXD", "18", "output"), ("MAIN_RXD", "17", "input"),
        ("MAIN_RTS", "23", "input"), ("MAIN_CTS", "22", "output"),
        ("MAIN_RI", "20", "output"), ("MAIN_DTR", "19", "input"),
        ("MAIN_DCD", "21", "output"), ("~{USB_BOOT}", "82", "input"),
    ]
    eg_right = [
        ("ANT_MAIN", "35", "bidirectional"),
        ("USIM_VDD", "14", "power_out"), ("USIM_DATA", "11", "bidirectional"),
        ("USIM_CLK", "13", "output"), ("USIM_RST", "12", "output"),
        ("USIM_DET", "79", "input"),
        ("USB_DP", "59", "bidirectional"), ("USB_DM", "60", "bidirectional"), ("USB_VBUS", "61", "input"),
    ] + [("GND", str(g), "power_in") for g in [1,10,27,34,36,37,40,41,45,46,47,48,70,71,72,73,88,89,90,91,92,93,94,95]]
    # Remaining pins (RESERVED / unused I2C/AUX/PCM/ADC) as no_connect so footprint 109 pads all exist
    used_eg = {p[1] for p in eg_left + eg_right}
    nc_eg = [(f"RSV_{i}", str(i), "no_connect") for i in range(1, 110) if str(i) not in used_eg]
    eg_left_full = eg_left + nc_eg[:26]
    eg_right_full = eg_right + nc_eg[26:]
    blocks.append(make_custom_sym(
        "EG800Q-NA", "U", "EG800QNALC-N03-SNNSA",
        "charm:Quectel_EG800Q_LGA-109",
        "https://datasheet.lcsc.com/datasheet/pdf/017f76e032d8d4a0f6eb5cb31baa14e5.pdf?productCode=C20068931",
        "Quectel EG800Q-NA LTE Cat-1 bis LGA-109", eg_left_full, eg_right_full, width=35.56
    ))

    # 3. Samsung KLMBG2JETD-B041 32GB eMMC (FBGA-153, active 1-bit + power/VSS pins + NC/RFU)
    emmc_left = [
        ("CMD", "M5", "bidirectional"), ("CLK", "M6", "input"), ("DAT0", "A3", "bidirectional"),
        ("RSTN", "K5", "input"), ("DATA_STROBE", "H5", "output"),
        ("DAT1", "A4", "no_connect"), ("DAT2", "A5", "no_connect"), ("DAT3", "B2", "no_connect"),
        ("DAT4", "B3", "no_connect"), ("DAT5", "B4", "no_connect"), ("DAT6", "B5", "no_connect"),
        ("DAT7", "B6", "no_connect"), ("VDDI", "C2", "passive"),
    ]
    emmc_right = [
        ("VDD_C6", "C6", "power_in"), ("VDD_M4", "M4", "power_in"), ("VDD_N4", "N4", "power_in"),
        ("VDD_P3", "P3", "power_in"), ("VDD_P5", "P5", "power_in"),
        ("VDDF_E6", "E6", "power_in"), ("VDDF_F5", "F5", "power_in"), ("VDDF_J10", "J10", "power_in"), ("VDDF_K9", "K9", "power_in"),
        ("VSS_A6", "A6", "power_in"), ("VSS_C4", "C4", "power_in"), ("VSS_E7", "E7", "power_in"),
        ("VSS_G5", "G5", "power_in"), ("VSS_H10", "H10", "power_in"), ("VSS_J5", "J5", "power_in"),
        ("VSS_K8", "K8", "power_in"), ("VSS_N2", "N2", "power_in"), ("VSS_N5", "N5", "power_in"),
        ("VSS_P4", "P4", "power_in"), ("VSS_P6", "P6", "power_in"),
    ]
    blocks.append(make_custom_sym(
        "KLMBG2JETD-B041", "U", "KLMBG2JETD-B041",
        "Package_BGA:LFBGA-153_11.5x13mm_Layout14x14_P0.5mm",
        "https://datasheet.lcsc.com/datasheet/pdf/8cca530d6d5054b226dcd9a69d076028.pdf?productCode=C2803245",
        "Samsung 32GB eMMC 5.1 FBGA-153 (1-bit SDMMC)", emmc_left, emmc_right, width=30.48
    ))

    # 4. NXP PCA9535AHF,128 HWQFN-24 (1..24 + EP 25)
    pca_l = [
        ("VDD", "21", "power_in"), ("SCL", "19", "input"), ("SDA", "20", "bidirectional"),
        ("~{INT}", "22", "open_collector"), ("A0", "18", "input"), ("A1", "23", "input"), ("A2", "24", "input"),
        ("VSS", "9", "power_in"), ("EP", "25", "power_in"),
    ]
    pca_r = [
        ("IO0_0", "1", "bidirectional"), ("IO0_1", "2", "bidirectional"), ("IO0_2", "3", "bidirectional"),
        ("IO0_3", "4", "bidirectional"), ("IO0_4", "5", "bidirectional"), ("IO0_5", "6", "bidirectional"),
        ("IO0_6", "7", "bidirectional"), ("IO0_7", "8", "bidirectional"),
        ("IO1_0", "10", "bidirectional"), ("IO1_1", "11", "bidirectional"), ("IO1_2", "12", "bidirectional"),
        ("IO1_3", "13", "bidirectional"), ("IO1_4", "14", "bidirectional"), ("IO1_5", "15", "bidirectional"),
        ("IO1_6", "16", "bidirectional"), ("IO1_7", "17", "bidirectional"),
    ]
    blocks.append(make_custom_sym(
        "PCA9535AHF", "U", "PCA9535AHF,128", "charm:NXP_PCA9535AHF_HWQFN-24",
        "https://www.nxp.com/docs/en/data-sheet/PCA9535_PCA9535C.pdf",
        "16-bit I2C GPIO Expander HWQFN-24", pca_l, pca_r, width=25.4
    ))

    # 5. TI TPS63020DSJR VSON-14 + PowerPAD 15
    blocks.append(make_custom_sym(
        "TPS63020DSJR", "U", "TPS63020DSJR", "charm:TI_TPS63020DSJR_VSON-14",
        "https://datasheet.lcsc.com/datasheet/pdf/271c6fdbdbbe4f399863e9ed77569dc1.pdf?productCode=C15483",
        "3A Buck-Boost Converter VSON-14",
        [("VINA", "1", "power_in"), ("VIN", "10", "power_in"), ("VIN", "11", "power_in"),
         ("EN", "12", "input"), ("PS/SYNC", "13", "input"), ("GND", "2", "power_in"), ("PGND", "15", "power_in")],
        [("L1", "8", "bidirectional"), ("L1", "9", "bidirectional"), ("L2", "6", "bidirectional"), ("L2", "7", "bidirectional"),
         ("VOUT", "4", "power_out"), ("VOUT", "5", "passive"), ("FB", "3", "input"), ("PG", "14", "open_collector")],
        width=25.4
    ))

    # 6. TI TPS22965DSGR WSON-8 + EP 9
    blocks.append(make_custom_sym(
        "TPS22965DSGR", "U", "TPS22965DSGR", "charm:TI_TPS22965DSGR_UDFN-8",
        "https://datasheet.lcsc.com/datasheet/pdf/0f9926a3ea29a9b4c253723ba056a8f9.pdf?productCode=C122837",
        "4A (6A peak) Slew-Limited Load Switch",
        [("VIN1", "1", "power_in"), ("VIN2", "2", "power_in"), ("ON", "3", "input"), ("VBIAS", "4", "power_in")],
        [("VOUT1", "7", "power_out"), ("VOUT2", "8", "passive"), ("CT", "6", "passive"), ("GND", "5", "power_in"), ("EP", "9", "power_in")],
        width=20.32
    ))

    # 7. TI TPS22916CNYFPR DSBGA-4 (C2655476: 2A slow-slew 3.2mV/us no-QOD load switch, replaces retired C2150095)
    blocks.append(make_custom_sym(
        "TPS22916CNYFPR", "U", "TPS22916CNYFPR", "charm:TI_TPS22916CNYFPR_DSBGA-4",
        "https://www.ti.com/lit/ds/symlink/tps22916.pdf",
        "TI TPS22916CNYFPR 2A Slow-Slew No-QOD Load Switch DSBGA-4 (C2655476)",
        [("VIN", "A2", "power_in"), ("ON", "B2", "input")],
        [("VOUT", "A1", "power_out"), ("GND", "B1", "power_in")],
        width=17.78
    ))

    # 8. Maxim MAX17048G+T10 DFN-8 + EP 9
    blocks.append(make_custom_sym(
        "MAX17048G", "U", "MAX17048G+T10", "charm:Maxim_MAX17048G_DFN-8",
        "https://datasheet.lcsc.com/datasheet/pdf/6ea2434b9fcbd476e93afe7bcb1f53c0.pdf?productCode=C2682616",
        "1-Cell ModelGauge Fuel Gauge TDFN-8",
        [("VDD", "3", "power_in"), ("CELL", "2", "passive"), ("CTG", "1", "power_in"), ("GND", "4", "power_in"), ("EP", "9", "power_in")],
        [("SDA", "8", "bidirectional"), ("SCL", "7", "input"), ("QSTRT", "6", "input"), ("ALRT", "5", "open_collector")],
        width=20.32
    ))

    # 9. TXU0204RUTR UQFN-12 (0.55mm H) & TXU0102DCUR VSSOP-8 (0.90mm H)
    blocks.append(make_custom_sym(
        "TXU0204RUTR", "U", "TXU0204RUTR", "charm:TI_UQFN-12_1.7x2.0mm_P0.4mm",
        "https://www.ti.com/lit/ds/symlink/txu0204.pdf",
        "4-Bit Fixed-Direction Level Translator UQFN-12 (0.55mm H)",
        [("VCCA", "1", "power_in"), ("A1", "2", "input"), ("A2", "3", "input"), ("A3Y", "4", "output"), ("A4Y", "5", "output"), ("GND", "6", "power_in")],
        [("VCCB", "11", "power_in"), ("B1Y", "10", "output"), ("B2Y", "9", "output"), ("B3", "8", "input"), ("B4", "7", "input"), ("OE", "12", "input")],
        width=22.86
    ))
    blocks.append(make_custom_sym(
        "TXU0204PWR", "U", "TXU0204PWR", "Package_SO:TSSOP-14_4.4x5mm_P0.65mm",
        "https://www.ti.com/lit/ds/symlink/txu0204.pdf",
        "4-Bit Fixed-Direction Level Translator TSSOP-14 (C4363888)",
        [("VCCA", "1", "power_in"), ("A1", "2", "input"), ("A2", "3", "input"), ("A3Y", "4", "output"), ("A4Y", "5", "output"), ("NC6", "6", "no_connect"), ("GND", "7", "power_in")],
        [("VCCB", "14", "power_in"), ("B1Y", "13", "output"), ("B2Y", "12", "output"), ("B3", "11", "input"), ("B4", "10", "input"), ("NC9", "9", "no_connect"), ("OE", "8", "input")],
        width=22.86
    ))
    blocks.append(make_custom_sym(
        "SN74AVC4T774RSVR", "U", "SN74AVC4T774RSVR", "charm:TI_UQFN-16_1.8x2.6mm_P0.4mm",
        "https://datasheet.lcsc.com/datasheet/pdf/38c6497ea72b1cf5cff0ffecd3c42e4c.pdf?productCode=C779392",
        "4-Bit Dual-Supply Bus Transceiver UQFN-16 1.8x2.6x0.55mm (C779392)",
        [("VCCA", "14", "power_in"), ("DIR1", "15", "input"), ("DIR2", "16", "input"), ("DIR3", "5", "input"), ("DIR4", "6", "input"),
         ("A1", "1", "bidirectional"), ("A2", "2", "bidirectional"), ("A3", "3", "input"), ("A4", "4", "input"), ("GND", "8", "power_in")],
        [("VCCB", "13", "power_in"), ("~{OE}", "7", "input"),
         ("B1", "12", "bidirectional"), ("B2", "11", "bidirectional"), ("B3", "10", "bidirectional"), ("B4", "9", "bidirectional")],
        width=25.4
    ))
    blocks.append(make_custom_sym(
        "TXU0102DCUR", "U", "TXU0102DCUR", "charm:VSSOP-8_2.3x2mm_P0.5mm",
        "https://datasheet.lcsc.com/datasheet/pdf/e6494b6a1dee8cbd61d3c3f0229e35c8.pdf?productCode=C5217871",
        "TI TXU0102DCUR 2-Bit Unidirectional Level Translator VSSOP-8 (C5217871)",
        [("VCCA", "3", "power_in"), ("A1", "5", "input"), ("A2", "4", "input"), ("GND", "2", "power_in")],
        [("VCCB", "7", "power_in"), ("B1Y", "8", "output"), ("B2Y", "1", "output"), ("OE", "6", "input")],
        width=20.32
    ))
    blocks.append(make_custom_sym(
        "TXU0202DCUR", "U", "TXU0202DCUR", "charm:VSSOP-8_2.3x2mm_P0.5mm",
        "https://www.ti.com/lit/ds/symlink/txu0202.pdf",
        "TI TXU0202DCUR 2-Bit Opposing-Direction UART Isolator/Translator w/ I_off VSSOP-8 (C5186957)",
        [("VCCA", "3", "power_in"), ("A1", "5", "input"), ("A2Y", "4", "tri_state"), ("OE", "6", "input"), ("GND", "2", "power_in")],
        [("VCCB", "7", "power_in"), ("B1Y", "8", "tri_state"), ("B2", "1", "input")],
        width=20.32
    ))

    # 9b. TI TCA9548ARGER VQFN-24-EP (4x4x0.80mm; verified Table 4-1 RGE pinout)
    blocks.append(make_custom_sym(
        "TCA9548ARGER", "U", "TCA9548ARGER", "Package_DFN_QFN:QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_ThermalVias",
        "https://www.ti.com/lit/ds/symlink/tca9548a.pdf",
        "8-Channel I2C Switch VQFN-24-EP (0.80mm H)",
        [("VCC", "21", "power_in"), ("SCL", "19", "input"), ("SDA", "20", "bidirectional"),
         ("~{RESET}", "24", "input"), ("A0", "22", "input"), ("A1", "23", "input"), ("A2", "18", "input"),
         ("GND", "9", "power_in"), ("EP", "25", "power_in")],
        [("SD0", "1", "bidirectional"), ("SC0", "2", "bidirectional"),
         ("SD1", "3", "bidirectional"), ("SC1", "4", "bidirectional"),
         ("SD2", "5", "bidirectional"), ("SC2", "6", "bidirectional"),
         ("SD3", "7", "bidirectional"), ("SC3", "8", "bidirectional"),
         ("SD4", "10", "bidirectional"), ("SC4", "11", "bidirectional"),
         ("SD5", "12", "bidirectional"), ("SC5", "13", "bidirectional"),
         ("SD6", "14", "bidirectional"), ("SC6", "15", "bidirectional"),
         ("SD7", "16", "bidirectional"), ("SC7", "17", "bidirectional")],
        width=25.4
    ))
    blocks.append(make_custom_sym(
        "TCA9548APWR", "U", "TCA9548APWR", "Package_SO:TSSOP-24_4.4x7.8mm_P0.65mm",
        "https://www.ti.com/lit/ds/symlink/tca9548a.pdf",
        "8-Channel I2C Switch TSSOP-24 (C130026)",
        [("VCC", "24", "power_in"), ("SCL", "22", "input"), ("SDA", "23", "bidirectional"),
         ("~{RESET}", "3", "input"), ("A0", "1", "input"), ("A1", "2", "input"), ("A2", "21", "input"),
         ("GND", "12", "power_in")],
        [("SD0", "4", "bidirectional"), ("SC0", "5", "bidirectional"),
         ("SD1", "6", "bidirectional"), ("SC1", "7", "bidirectional"),
         ("SD2", "8", "bidirectional"), ("SC2", "9", "bidirectional"),
         ("SD3", "10", "bidirectional"), ("SC3", "11", "bidirectional"),
         ("SD4", "13", "bidirectional"), ("SC4", "14", "bidirectional"),
         ("SD5", "15", "bidirectional"), ("SC5", "16", "bidirectional"),
         ("SD6", "17", "bidirectional"), ("SC6", "18", "bidirectional"),
         ("SD7", "19", "bidirectional"), ("SC7", "20", "bidirectional")],
        width=25.4
    ))

    # 10b. Camera LDOs: TI TLV75728PDBVR (2.80V +-1% 1A AVDD+DOVDD, C2863639) & TI TLV75515PDBVR (1.50V +-1% 500mA DVDD, C2867152)
    blocks.append(make_custom_sym(
        "TLV75728PDBVR", "U", "TLV75728PDBVR", "charm:SOT-23-5",
        "https://www.ti.com/lit/ds/symlink/tlv757p.pdf",
        "TI TLV75728PDBVR 2.80V +-1% 1A Low-Dropout LDO SOT-23-5 for OV5640 DOVDD+AVDD (C2863639)",
        [("IN", "1", "power_in"), ("EN", "3", "input"), ("GND", "2", "power_in")],
        [("OUT", "5", "power_out"), ("NC", "4", "no_connect")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "TLV75515PDBVR", "U", "TLV75515PDBVR", "charm:SOT-23-5",
        "https://www.ti.com/lit/ds/symlink/tlv755p.pdf",
        "TI TLV75515PDBVR 1.50V +-1% 500mA Low-Dropout LDO SOT-23-5 for OV5640 DVDD (C2867152)",
        [("IN", "1", "power_in"), ("EN", "3", "input"), ("GND", "2", "power_in")],
        [("OUT", "5", "power_out"), ("NC", "4", "no_connect")],
        width=17.78
    ))

    # 10. LDOs: LP590718 (1.8V X2SON-4), LP5907SNX-2.8 (2.8V X2SON-4), TPLP5907SNX-1.5 (1.5V DFN-4)
    blocks.append(make_custom_sym(
        "LP590718QDQNRQ1", "U", "LP590718QDQNRQ1", "Package_SON:Texas_X2SON-4_1x1mm_P0.65mm",
        "https://datasheet.lcsc.com/datasheet/pdf/3db17c095f8bfcf3e5b7145901576c86.pdf?productCode=C2866077",
        "1.8V 250mA Ultra-Low-Noise LDO X2-SON-4 (0.40mm H)",
        [("IN", "4", "power_in"), ("EN", "3", "input"), ("EP", "5", "power_in")],
        [("OUT", "1", "power_out"), ("GND", "2", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "LP5907SNX-2.8", "U", "LP5907SNX-2.8/NOPB", "Package_SON:Texas_X2SON-4_1x1mm_P0.65mm",
        "https://www.ti.com/lit/ds/symlink/lp5907.pdf",
        "2.8V 250mA Ultra-Low-Noise LDO X2-SON-4 (0.40mm H)",
        [("IN", "4", "power_in"), ("EN", "3", "input"), ("EP", "5", "power_in")],
        [("OUT", "1", "power_out"), ("GND", "2", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "TPLP5907SNX-1.5", "U", "TPLP5907SNX-1.5", "Package_SON:Texas_X2SON-4_1x1mm_P0.65mm",
        "", "1.5V 300mA Ultra-Low-Noise LDO DFN-4 (0.40mm H)",
        [("IN", "4", "power_in"), ("EN", "3", "input"), ("EP", "5", "power_in")],
        [("OUT", "1", "power_out"), ("GND", "2", "power_in")],
        width=17.78
    ))

    # 11. Sensors, Audio & Vision (NFC dropped completely in Rev A.1 per kn-039084 v5)
    blocks.append(make_custom_sym(
        "ICS-43434", "MK", "ICS-43434", "charm:InvenSense_ICS-43434_LGA-6",
        "https://datasheet.lcsc.com/datasheet/pdf/71ad5077f354aad3d252d8bdaf2401d5.pdf?productCode=C5656610",
        "I2S Digital MEMS Microphone LGA-6",
        [("VDD", "5", "power_in"), ("LR", "2", "input"), ("GND", "3", "power_in")],
        [("SCK", "4", "input"), ("WS", "1", "input"), ("SD", "6", "output")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "BMI270", "U", "BMI270", "charm:Bosch_LGA-14_3x2.5mm_P0.5mm",
        "https://datasheet.lcsc.com/datasheet/pdf/3a58504f6333c054470bbde99576876b.pdf?productCode=C783493",
        "Bosch BMI270 6-Axis Low-Power IMU w/ On-Chip Temperature Sensor LGA-14 (C783493)",
        [("VDD", "8", "power_in"), ("VDDIO", "5", "power_in"), ("GND", "7", "power_in"), ("GNDIO", "6", "power_in"),
         ("SDO", "1", "input"), ("CSB", "12", "input"), ("ASDx", "2", "no_connect"), ("ASCx", "3", "no_connect")],
        [("SCx", "13", "input"), ("SDx", "14", "bidirectional"), ("INT1", "4", "output"),
         ("INT2", "9", "no_connect"), ("OCSB", "10", "input"), ("OSDO", "11", "no_connect")],
        width=22.86
    ))
    # HX6538-A WLCSP-65 (active interfaces + Himax NDA note on ball map)
    hx_l = [
        ("VDD33", "A1", "power_in"), ("VDD18_IO", "A2", "power_in"), ("VDDCORE", "A3", "power_out"),
        ("SPI_S_DI", "B1", "input"), ("SPI_S_DO", "B2", "output"), ("SPI_S_CLK", "B3", "input"),
        ("SPI_S_CS", "B4", "input"), ("AON_GPIO0", "B5", "output"), ("RESET_N", "B6", "input"),
        ("XIN", "C1", "input"), ("XOUT", "C2", "output"),
        ("GND_1", "E1", "power_in"), ("GND_2", "E2", "power_in"),
    ]
    hx_r = [
        ("QSPI_CS", "D1", "output"), ("QSPI_CLK", "D2", "output"), ("QSPI_IO0", "D3", "bidirectional"),
        ("QSPI_IO1", "D4", "bidirectional"), ("QSPI_IO2", "D5", "bidirectional"), ("QSPI_IO3", "D6", "bidirectional"),
        ("MIPI_CKP", "C8", "input"), ("MIPI_CKN", "C9", "input"),
        ("MIPI_DP0", "C10", "input"), ("MIPI_DN0", "C11", "input"),
        ("MIPI_DP1", "D10", "input"), ("MIPI_DN1", "D11", "input"),
        ("SEN_SCL", "D12", "output"), ("SEN_SDA", "D13", "bidirectional"), ("SEN_MCLK", "E12", "output"), ("SEN_PWDN", "E13", "output"),
    ]
    used_hx = {p[1] for p in hx_l + hx_r}
    all_hx_balls = [f"{r}{c}" for r in "ABCDE" for c in range(1, 14)]
    nc_hx = [(f"NC_{b}", b, "no_connect") for b in all_hx_balls if b not in used_hx]
    blocks.append(make_custom_sym(
        "HX6538-A", "U", "HX6538-A", "charm:Himax_HX6538-A_WLCSP-65",
        "", "Himax WiseEye2 Vision Coprocessor WLCSP-65 (verify NDA ball map pre-fab)",
        hx_l + nc_hx[:18], hx_r + nc_hx[18:], width=30.48
    ))
    blocks.append(make_custom_sym(
        "W25Q16JVUXIQ", "U", "W25Q16JVUXIQ", "Package_SON:Winbond_USON-8-1EP_3x2mm_P0.5mm_EP0.2x1.6mm",
        "", "16Mbit QSPI NOR Flash USON-8",
        [("~{CS}", "1", "input"), ("DO_IO1", "2", "bidirectional"), ("~{WP}_IO2", "3", "bidirectional"), ("GND", "4", "power_in"), ("EP", "9", "power_in")],
        [("VCC", "8", "power_in"), ("~{HOLD}_IO3", "7", "bidirectional"), ("CLK", "6", "input"), ("DI_IO0", "5", "bidirectional")],
        width=22.86
    ))

    # 12. Connectors, ESD_SIM, Antennas, Switches, Speaker, Motor, Mechanical BOM
    blocks.append(make_custom_sym(
        "MC-109-C16-EP16", "J", "MC-109-C16-EP16", "charm:Hanbo_MC-109-C16-EP16",
        "https://datasheet.lcsc.com/datasheet/pdf/3e821bd8a6c01a03ca3cd44668a635af.pdf?productCode=C22374573",
        "16P Mid-Mount USB-C Receptacle",
        [("GND_L", "A1B12", "power_in"), ("VBUS_L", "A4B9", "passive"), ("CC1", "A5", "bidirectional"),
         ("DP1", "A6", "bidirectional"), ("DN1", "A7", "bidirectional"), ("SBU1", "A8", "no_connect")],
        [("GND_R", "B1A12", "power_in"), ("VBUS_R", "B4A9", "passive"), ("CC2", "B5", "bidirectional"),
         ("DP2", "B6", "bidirectional"), ("DN2", "B7", "bidirectional"), ("SBU2", "B8", "no_connect"), ("SHIELD", "S1", "power_in")],
        width=22.86
    ))
    blocks.append(make_custom_sym(
        "FPC-19P", "J", "FH35C-19S-0.3SHW(50)", "charm:Hirose_FH35C-19S-0.3SHW",
        "https://www.lcsc.com/datasheet/lcsc_datasheet_1811071030_HRS-Hirose-FH35C-19S-0-3SHW-50_C2889269.pdf",
        "CFAL368448A0-0193DW 1.93in 368x448 AMOLED+Touch 19P 0.30mm FPC (C2889269)",
        [(f"P{i}", str(i), "passive") for i in range(1, 11)],
        [(f"P{i}", str(i), "passive") for i in range(11, 20)],
        width=22.86
    ))
    blocks.append(make_custom_sym(
        "B2B-34P-0.4", "J", "GY071S034", "charm:CHIN-BAN_GY071S034_B2B-34P",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C49451423",
        "DO0180FMST08 1.78in 368x448 AMOLED+Touch 34P 0.40mm B2B Socket (C49451423 / AXE534127 C6863072)",
        [(f"P{2*k+1}", str(2 * k + 1), "passive") for k in range(17)] + [("SH35", "35", "power_in"), ("SH36", "36", "power_in")],
        [(f"P{2*k+2}", str(2 * k + 2), "passive") for k in range(17)] + [("SH37", "37", "power_in"), ("SH38", "38", "power_in")],
        width=25.40
    ))
    blocks.append(make_custom_sym(
        "FPC-24P", "J", "FPC-05F-24PH15", "charm:XUNPU_FPC-05F-24PH15",
        "https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2108171130_XUNPU-FPC-05F-24PH15_C2856821.pdf",
        "OV5640-FF 24P 0.5mm Bottom-Contact DVP Camera FPC (C2856821; reversed k->25-k mating)",
        [(f"P{i}", str(i), "passive") for i in range(1, 13)],
        [(f"P{i}", str(i), "passive") for i in range(13, 25)] + [("SHIELD", "MP", "power_in")],
        width=22.86
    ))
    blocks.append(make_custom_sym(
        "FPC-8P", "J", "FPC-05F-8PH15", "charm:XUNPU_FPC-05F-8PH15",
        "", "Top-Edge FP1 8P 0.5mm SPI Fingerprint FPC (C2856815)",
        [(f"P{i}", str(i), "passive") for i in range(1, 5)],
        [(f"P{i}", str(i), "passive") for i in range(5, 9)] + [("SHIELD", "MP", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "NANO_SIM_7P", "J", "NANO SIM 7P H1.37", "charm:ShouHan_NANO_SIM_7P_H1.37",
        "https://datasheet.lcsc.com/datasheet/pdf/1b2fddd0ad9d39019856f8d793609dcd.pdf?productCode=C7529384",
        "Push-Push Nano SIM 7P Socket H1.37",
        [("VCC", "C1", "power_in"), ("RST", "C2", "input"), ("CLK", "C3", "input"), ("GND", "C5", "power_in")],
        [("VPP", "C6", "no_connect"), ("I/O", "C7", "bidirectional"), ("CD", "CD", "passive"), ("SHIELD", "GND", "power_in")],
        width=20.32
    ))
    blocks.append(make_custom_sym(
        "SMN-305-ARP7", "J", "SMN-305-ARP7", "charm:XUNPU_SMN-305-ARP7",
        "https://datasheet.lcsc.com/datasheet/pdf/f32c0b78a8e77ac2973e1921e291d7e6.pdf?productCode=C720512",
        "XUNPU Hinged 4FF Nano SIM Socket 13.0x14.1x1.40mm (C720512)",
        [("VCC", "C1", "power_in"), ("RST", "C2", "input"), ("CLK", "C3", "input"), ("GND", "C5", "power_in")],
        [("VPP", "C6", "no_connect"), ("I/O", "C7", "bidirectional"), ("S/W", "SW", "passive"), ("SHIELD", "GND", "power_in")],
        width=20.32
    ))
    blocks.append(make_custom_sym(
        "MFF2_eUICC", "U", "MFF2 eUICC (DNP)", "charm:MFF2_eUICC_DFN-8_5x6mm",
        "", "ETSI TS 102 671 MFF2 eSIM DFN-8 5x6mm (DNP at JLCPCB; bench hot-air)",
        [("GND", "1", "power_in"), ("NC2", "2", "no_connect"), ("I/O", "3", "bidirectional"), ("NC4", "4", "no_connect")],
        [("VCC", "8", "power_in"), ("RST", "7", "input"), ("CLK", "6", "input"), ("NC5", "5", "no_connect"), ("EP", "9", "power_in")],
        width=20.32
    ))
    blocks.append(make_custom_sym(
        "ESDALC6V1W5", "D", "ESDALC6V1W5", "charm:SOT-353_SC-70-5",
        "https://www.st.com/resource/en/datasheet/esdalc6v1w5.pdf",
        "ST ESDALC6V1W5 Ultra-Low-Cap (7.5pF) 4-Line SIM ESD Array SOT-323-5 (C703691)",
        [("IO1", "1", "passive"), ("GND", "2", "power_in"), ("IO2", "3", "passive")],
        [("IO3", "4", "passive"), ("IO4", "5", "passive")],
        width=15.24
    ))
    blocks.append(make_custom_sym(
        "PESD5V0S1BL", "D", "PESD5V0S1BL,315", "charm:D_SOD-882",
        "https://assets.nexperia.com/documents/data-sheet/PESD5V0S1BL.pdf",
        "Nexperia PESD5V0S1BL,315 Bidirectional 5V ESD TVS SOD-882/DFN1006-2 (C84374)",
        [("A1", "1", "passive")], [("A2", "2", "passive")],
        width=12.70
    ))
    blocks.append(make_custom_sym(
        "SN74LVC2G34", "U", "SN74LVC2G34DCKR", "charm:SOT-363_SC-70-6",
        "https://www.ti.com/lit/ds/symlink/sn74lvc2g34.pdf",
        "TI SN74LVC2G34DCKR Dual Non-Inverting Buffer w/ I_off Partial-Power-Down SC-70-6 (C14461)",
        [("1A", "1", "input"), ("2A", "3", "input"), ("GND", "2", "power_in")],
        [("1Y", "6", "output"), ("2Y", "4", "output"), ("VCC", "5", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "Fiducial_JLC", "FID", "Fiducial_1mm", "charm:Charm_Fiducial_1mm_Mask2mm",
        "", "JLCPCB global optical fiducial (1.0mm ENIG Cu, 2.0mm mask opening, excluded from BOM/CPL)",
        [], [], width=12.70
    ))
    blocks.append(make_custom_sym(
        "U_FL_Coax", "J", "U.FL-R-SMT-1(10)", "Connector_Coaxial:U.FL_Hirose_U.FL-R-SMT-1_Vertical",
        "", "U.FL RF Test / Bypass Coax (DNP when ANT1 populated)",
        [("IN", "1", "passive")], [("GND", "2", "power_in")], width=15.24
    ))
    blocks.append(make_custom_sym(
        "NN03-310", "ANT", "NN03-310", "charm:Ignion_NN03-310",
        "https://ignion.io/files/DS_NN03-310.pdf", "Ignion TRIO mXTEND LTE Chip Antenna 30x3mm",
        [("FEED", "1", "passive")], [("GND2", "2", "passive"), ("ANCHOR3", "3", "no_connect"), ("ANCHOR4", "4", "no_connect")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "PulseLarsen_W3008", "ANT", "W3008", "charm:PulseLarsen_W3008",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C581402",
        "PulseLarsen W3008 2.4GHz 3.2x1.6x1.1mm 3-Pad Ceramic Chip Antenna (C581402)",
        [("FEED", "1", "passive")], [("GND_EDGE", "2", "power_in"), ("GND_WEST", "3", "power_in")], width=17.78
    ))
    blocks.append(make_custom_sym(
        "HDK-150808ZA-8P", "LS", "HDK-150808ZA-8P", "charm:Dragonstate_HDK-150808ZA-8P",
        "https://wmsc.lcsc.com/wmsc/upload/file/pdf/v2/lcsc/2410161649_Changzhou-Dragon-State-Elec-HDK-150808ZA-8P_C52164134.pdf",
        "Dragonstate 15x8x2.5mm 8-Ohm Spring-Contact Micro Speaker (C52164134)",
        [("+", "1", "passive"), ("-", "2", "passive")], [], width=15.24
    ))
    blocks.append(make_custom_sym(
        "LEADER_LD0832_LRA", "M", "LD0832AA-0099F", "charm:LEADER_LD0832_WirePads_2P",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C2682305",
        "LEADER LD0832AA-0099F D8.0x3.25mm 1.8Vrms 235Hz Sealed Z-Axis Coin LRA (C2682305 loose, rear-lid PSA, hand-solder to B.Cu pads)",
        [("+", "1", "passive"), ("-", "2", "passive")], [], width=17.78
    ))
    blocks.append(make_custom_sym(
        "SW_Tact_Side", "SW", "EVQP7C01P", "charm:SW_SPST_EVQP7C",
        "https://www.lcsc.com/datasheet/lcsc_datasheet_1912111437_PANASONIC-EVQP7C01P_C388883.pdf",
        "Panasonic Side-Push Tactile Switch 3.55x3.5x1.35mm",
        [("A", "1", "passive")], [("B", "2", "passive")], width=15.24
    ))
    blocks.append(make_custom_sym(
        "SW_SP3T_Slide", "SW", "K3-1311S-F1", "charm:K3-1311S-F1",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C2911497",
        "HRO K3-1311S-F1 3-Position SP3T Privacy Slide Switch (Pin 3=COM: 3-1 LOCK, 3-2 LIVE, 3-4 MIC_OFF)",
        [("T1_LOCK", "1", "passive"), ("T2_LIVE", "2", "passive")],
        [("COM", "3", "passive"), ("T3_MICOFF", "4", "passive"), ("SHIELD", "5", "power_in")], width=17.78
    ))
    blocks.append(make_custom_sym(
        "Assembly_BOM_Item", "U", "Assembly_Item", "charm:Charm_Assembly_Only",
        "", "Off-board / module BOM item (DISP1, TP1, CAM1, BT1, RT1, B2)",
        [], [], width=20.32
    ))
    blocks.append(make_custom_sym(
        "JST_BM03B-ACHSS-GAN-ETF", "J", "BM03B-ACHSS-GAN-ETF(LF)(SN)", "charm:JST_BM03B-ACHSS-GAN-ETF",
        "https://www.jst-mfg.com/product/pdf/eng/eACH.pdf",
        "JST BM03B-ACHSS-GAN-ETF(LF)(SN) 1.20mm 3P 2.0A H=1.40mm SMD Battery Header (C5118705: 1=GND, 2=BQ_TS, 3=+VBAT)",
        [("VBAT", "3", "passive"), ("TS", "2", "passive"), ("GND", "1", "power_in")], [("MP", "MP", "power_in")], width=17.78
    ))
    blocks.append(make_custom_sym(
        "TPD2E2U06DRLR", "D", "TPD2E2U06DRLR", "charm:Texas_R-PDSO-N5_DRL-5",
        "https://www.ti.com/lit/ds/symlink/tpd2e2u06.pdf",
        "TI TPD2E2U06DRLR VBUS-Free 2-Ch 1.5pF USB 2.0 ESD Protection SOT-553-5 (C1972959)",
        [("IO1", "3", "passive"), ("IO2", "5", "passive")],
        [("GND", "4", "power_in"), ("NC1", "1", "no_connect"), ("NC2", "2", "no_connect")], width=17.78
    ))
    blocks.append(make_custom_sym(
        "Boot_TestPad", "TP", "TestPad_1mm", "charm:Charm_TestPad_1P",
        "", "1.0mm B.Cu-accessible bare-ENIG bring-up test pad",
        [("1", "1", "passive")], [], width=12.70
    ))

    # 13. G1 Standalone GNSS (AT6558R-5N32, DAPU T2016C-A5A9-26.00MHz TCXO, Qualcomm B39162B4327P810 SAW, MAX2659ELT+T LNA)
    at_left = [
        ("RF_IN", "40", "input"), ("VDD_RF", "39", "passive"), ("VDD_PLL", "38", "passive"),
        ("VDD_ANA", "1", "passive"), ("VX_OUT", "2", "power_out"), ("XREF", "3", "input"),
        ("TST_RF", "4", "no_connect"), ("VDD12BK", "5", "passive"), ("VDD_BK", "6", "power_in"),
        ("VDD_IO", "7", "power_in"), ("DX_IN", "21", "power_in"), ("DX_OUT", "22", "passive"),
        ("VCORE", "23", "passive"), ("VDD12BB", "24", "passive"),
        ("RTC_O", "11", "passive"), ("RTC_I", "12", "passive"),
        ("ANT_BIAS", "10", "no_connect"), ("EP_GND", "41", "power_in"),
    ]
    at_right = [
        ("GPIO0_TXD0", "19", "output"), ("GPIO1_RXD0", "18", "input"),
        ("~{RST}", "17", "input"), ("GPIO13_1PPS", "35", "output"),
        ("ON_OFF", "30", "no_connect"), ("TEST", "29", "no_connect"),
        ("GPIO8", "8", "no_connect"), ("NC9", "9", "no_connect"),
        ("GPIO4", "13", "no_connect"), ("GPIO5", "14", "no_connect"),
        ("TCK", "15", "no_connect"), ("TMS", "16", "no_connect"),
        ("GPIO6", "20", "no_connect"), ("NC25", "25", "no_connect"),
        ("NC26", "26", "no_connect"), ("NC27", "27", "no_connect"),
        ("NC28", "28", "no_connect"), ("GPIO10", "31", "no_connect"),
        ("GPIO11", "32", "no_connect"), ("GPIO16", "33", "no_connect"),
        ("GPIO12", "34", "no_connect"), ("GPIO14", "36", "no_connect"),
        ("GPIO15", "37", "no_connect"),
    ]
    blocks.append(make_custom_sym(
        "AT6558R-5N32", "U", "AT6558R-5N32", "charm:QFN-40-1EP_5x5mm_P0.4mm_EP3.4x3.4mm",
        "https://datasheet.lcsc.com/datasheet/pdf/0d2d3afb0c059833f0f158f0a88df574.pdf?productCode=C500608",
        "Zhongkewei AT6558R-5N32 Multi-GNSS Receiver QFN-40 5x5x0.90mm (C500608)",
        at_left, at_right, width=30.48
    ))
    blocks.append(make_custom_sym(
        "DAPU_T2016C_26MHz", "Y", "T2016C-A5A9-26.00MHz", "charm:DAPU_T2016C_2.0x1.6mm",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C7503005",
        "DAPU T2016C-A5A9-26.00MHz 1.70-3.63V +-0.5ppm Clipped-Sine TCXO 2.05x1.65x0.70mm Pin1=NC (C7503005)",
        [("VCC", "4", "power_in"), ("NC", "1", "no_connect")],
        [("OUT", "3", "output"), ("GND", "2", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "B39162B4327P810", "F", "B39162B4327P810", "charm:Qualcomm_B39162B4327P810_1.4x1.1mm",
        "https://wmsc.lcsc.com/ftps/wm/product/detail?productCode=C2650956",
        "Qualcomm/RF360 B39162B4327P810 GPS/GAL/BDS/GLO Quad-GNSS SAW Filter 1.4x1.1x0.45mm (C2650956)",
        [("IN", "1", "passive"), ("GND2", "2", "power_in")],
        [("OUT", "4", "passive"), ("GND3", "3", "power_in"), ("GND5", "5", "power_in")],
        width=17.78
    ))
    blocks.append(make_custom_sym(
        "MAX2659ELT", "U", "MAX2659ELT+T", "charm:Maxim_uDFN-6_1.5x1.0mm_P0.5mm",
        "https://datasheet.lcsc.com/datasheet/pdf/5e64f5a18977db17e17eb964b3391502.pdf?productCode=C28043",
        "Maxim MAX2659ELT+T 1575.42MHz GNSS LNA 20.5dB 0.8dB NF uDFN-6 (C28043)",
        [("RFIN", "3", "input"), ("GND1", "1", "power_in"), ("GND2", "2", "power_in")],
        [("RFOUT", "6", "output"), ("VCC", "4", "power_in"), ("~{SHDN}", "5", "input")],
        width=20.32
    ))
    blocks.append(make_custom_sym(
        "BGS12P2L6", "U", "BGS12P2L6E6327", "charm:Infineon_TSLP-6-4_0.7x1.1mm",
        "https://datasheet.lcsc.com/datasheet/pdf/652a1af3dd9e97b5c34a8b2f14e93163.pdf?productCode=C3312945",
        "Infineon BGS12P2L6E6327 +37dBm RF CMOS SPDT Switch TSLP-6-4 0.7x1.1x0.31mm (C3312945)",
        [("VDD", "4", "power_in"), ("RFIN", "5", "bidirectional"), ("CTRL", "6", "input")],
        [("RF1", "3", "bidirectional"), ("GND", "2", "power_in"), ("RF2", "1", "bidirectional")],
        width=20.32
    ))

    # Also copy verified KiCad built-in symbols directly into charm.kicad_sym so every sheet is self-contained!
    for sfile, sname, outname in [
        ("Battery_Management.kicad_sym", "BQ24074RGT", "BQ24074RGT"),
        ("Audio.kicad_sym", "MAX98357A", "MAX98357A"),
        ("Driver.kicad_sym", "DRV2605LDGS", "DRV2605LDGS"),
        ("Device.kicad_sym", "R", "R"),
        ("Device.kicad_sym", "C", "C"),
        ("Device.kicad_sym", "C_Polarized", "C_Polarized"),
        ("Device.kicad_sym", "L", "L"),
        ("Device.kicad_sym", "Crystal_GND24", "Crystal_GND24"),
        ("Device.kicad_sym", "Crystal", "Crystal_2P"),
        ("Device.kicad_sym", "D_Schottky", "D_Schottky"),
        ("Device.kicad_sym", "LED", "LED"),
        ("Device.kicad_sym", "FerriteBead", "FerriteBead"),
    ]:
        blk = extract_sys_symbol(sfile, sname, outname)
        if outname == "BQ24074RGT":
            # Make pin 3 (BAT) and pin 11 (OUT) passive so twin pins don't trigger pin_to_pin power_out conflict
            for pnum in ("3", "11"):
                blk = re.sub(
                    rf'(\(pin )power_out( line(?:(?!\(pin ).)*?\(number "{pnum}")',
                    r'\g<1>passive\g<2>',
                    blk,
                    flags=re.S,
                )
        if outname == "MAX98357A":
            blk = re.sub(r'(\(pin )unspecified( line(?:(?!\(pin ).)*?\(number "17")', r'\g<1>power_in\g<2>', blk, flags=re.S)
        blocks.append(blk)

    # Fix all system footprint references -> charm:<name> so project is 100% self-contained
    blocks = [
        re.sub(
            r'"(?:Package_DFN_QFN|Package_BGA|Package_SO|Package_SON|Package_LGA|Package_TO_SOT_SMD|Button_Switch_SMD|Connector_Coaxial|Resistor_SMD|Capacitor_SMD|Inductor_SMD|Crystal|Diode_SMD|LED_SMD):([^"]+)"',
            r'"charm:\1"',
            b,
        )
        for b in blocks
    ]

    # Add DMG1013T-7 (SOT-523: 1=G, 2=S, 3=D, 0.80mm H) and 2N7002KN (DFN1006-3: 1=G, 2=S, 3=D) by cloning Q_PMOS / Q_NMOS with 1/2/3 pins
    for src, dst, val, fp_ref, desc in [
        ("Q_PMOS", "DMG1013T-7", "DMG1013T-7", "charm:SOT-523", "P-Channel MOSFET 20V 460mA SOT-523 0.80mm H (1=G, 2=S, 3=D)"),
        ("Q_PMOS", "AO3401A", "AO3401A", "charm:SOT-23", "P-Channel MOSFET 30V 4A SOT-23 1.12mm H (1=G, 2=S, 3=D, C15127)"),
        ("Q_NMOS", "2N7002KN", "2N7002KN", "charm:Diodes_DFN1006-3", "N-Channel MOSFET 60V DFN1006-3 (1=G, 2=S, 3=D)"),
    ]:
        blk = extract_sys_symbol("Device.kicad_sym", src, dst)
        blk = blk.replace(f'(property "Value" "{dst}"', f'(property "Value" "{val}"')
        blk = blk.replace('(property "Footprint" ""', f'(property "Footprint" "{fp_ref}"')
        blk = re.sub(r'\(property "Description" "[^"]*"', f'(property "Description" "{desc}"', blk)
        # Replace pin numbers G->1, S->2, D->3 (match pin block by name)
        blk = re.sub(r'(\(name "G"[\s\S]*?\(number )"G"', r'\g<1>"1"', blk)
        blk = re.sub(r'(\(name "S"[\s\S]*?\(number )"S"', r'\g<1>"2"', blk)
        blk = re.sub(r'(\(name "D"[\s\S]*?\(number )"D"', r'\g<1>"3"', blk)
        blocks.append(blk)

    # Power symbols (global power nets + PWR_FLAG)
    blocks.append(extract_sys_symbol("power.kicad_sym", "GND", "GND"))
    blocks.append(extract_sys_symbol("power.kicad_sym", "PWR_FLAG", "PWR_FLAG"))
    p3v3_tpl = extract_sys_symbol("power.kicad_sym", "+3V3", "+3V3")
    for rail in [
        "+VBUS", "+VBAT", "+VSYS", "+3V3", "+1V8", "+2V8", "+1V5",
        "+3V3_REG", "+3V3_DISP", "+3V3_AUDIO", "+3V3_CAM", "+1V8_CAM", "+2V8_CAM", "+1V5_CAM", "+1V2_CAM",
        "+3V3_FP", "+3V3_SENS", "+3V3_CELL", "+1V8_CELL", "+3V3_GNSS",
    ]:
        r_blk = p3v3_tpl.replace('"+3V3_', f'"{rail}_').replace('"+3V3"', f'"{rail}"')
        blocks.append(r_blk)

    sym_lib = (
        '(kicad_symbol_lib\n'
        '\t(version 20251024)\n'
        '\t(generator "charm_gen_libs")\n'
        '\t(generator_version "10.0")'
        + "".join(blocks)
        + "\n)\n"
    )
    SYM_FILE.write_text(sym_lib)
    print(f"Generated {len(list(PRETTY.glob('*.kicad_mod')))} footprints & {SYM_FILE.name} ({SYM_FILE.stat().st_size} bytes)")


if __name__ == "__main__":
    gen_all_footprints()
    gen_symbol_lib()
