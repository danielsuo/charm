#!/usr/bin/env python3
"""Generate high-res 2D, 3D KiCad PCB, and 3D Stacked Enclosure PNG renders under hardware/kicad/renders/."""
import math
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

KICAD_DIR = Path(__file__).resolve().parent.parent
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
OUT_DIR = KICAD_DIR / "renders"


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=str(KICAD_DIR), check=True)


def pdf_to_png(pdf_path: Path, png_path: Path, dpi: int = 350, crop_pad: int = 40):
    prefix = pdf_path.with_suffix("")
    run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", str(pdf_path), str(prefix)])
    raw = prefix.with_suffix(".png")
    im = Image.open(raw).convert("RGB")
    # Auto-crop whitespace around board
    bg = im.getpixel((0, 0))
    px = im.load()
    w, h = im.size
    x0, y0, x1, y1 = w, h, 0, 0
    for y in range(0, h, 2):
        for x in range(0, w, 2):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 18:
                if x < x0: x0 = x
                if x > x1: x1 = x
                if y < y0: y0 = y
                if y > y1: y1 = y
    if x1 > x0 and y1 > y0:
        im = im.crop((max(0, x0 - crop_pad), max(0, y0 - crop_pad), min(w, x1 + crop_pad), min(h, y1 + crop_pad)))
    im.save(png_path, optimize=True)
    if raw != png_path and raw.exists():
        raw.unlink()
    if pdf_path.exists():
        pdf_path.unlink()
    print(f"Saved {png_path} ({im.size[0]}x{im.size[1]})")


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def make_grid_composite(tiles, out_path: Path, title: str, cols: int = 3):
    imgs = [Image.open(p).convert("RGB") for _, p in tiles]
    mw = max(i.size[0] for i in imgs)
    mh = max(i.size[1] for i in imgs)
    rows = (len(tiles) + cols - 1) // cols
    pad = 40
    hdr = 72
    lbl_h = 42
    W = mw * cols + pad * (cols + 1)
    H = mh * rows + pad * (rows + 1) + hdr + lbl_h * rows
    canvas = Image.new("RGB", (W, H), (248, 250, 252))
    draw = ImageDraw.Draw(canvas)
    f_title = load_font(32, bold=True)
    f_lbl = load_font(22, bold=True)
    draw.text((pad, 20), title, fill=(15, 23, 42), font=f_title)
    for idx, ((label, _), im) in enumerate(zip(tiles, imgs)):
        col = idx % cols
        row = idx // cols
        ox = pad + col * (mw + pad)
        oy = hdr + pad + row * (mh + pad + lbl_h)
        draw.text((ox, oy), label, fill=(30, 41, 59), font=f_lbl)
        dx = ox + (mw - im.size[0]) // 2
        dy = oy + lbl_h + (mh - im.size[1]) // 2
        canvas.paste(im, (dx, dy))
        draw.rectangle([ox - 2, oy + lbl_h - 2, ox + mw + 2, oy + lbl_h + mh + 2], outline=(203, 213, 225), width=2)
    canvas.save(out_path, optimize=True)
    print(f"Saved {out_path} ({W}x{H})")


# ---------------- 3D Isometric Mechanical/Enclosure Painter ----------------
def shade_color(rgb, factor):
    return tuple(max(0, min(255, int(round(c * factor)))) for c in rgb)


def make_iso_proj(cx, cy, scale, yaw_deg=34.0, pitch_deg=26.0):
    ry = math.radians(yaw_deg)
    rp = math.radians(pitch_deg)
    cyw, syw = math.cos(ry), math.sin(ry)
    cpt, spt = math.cos(rp), math.sin(rp)

    def proj(x, y, z):
        # Center around real Edge.Cuts PCB center (18.80, 23.65, 0) for 35.10x44.80mm PCB [1.25..36.35, 1.25..46.05]
        x0, y0 = x - 18.80, y - 23.65
        xr = x0 * cyw - y0 * syw
        yr = x0 * syw + y0 * cyw
        sx = cx + xr * scale
        sy = cy + (yr * spt - z * cpt) * scale
        depth = yr * cpt + z * spt
        return sx, sy, depth

    return proj


def add_box(faces, proj, x1, y1, z1, x2, y2, z2, color, outline=(30, 41, 59), label=None, text_col=(255, 255, 255), alpha=255, layer_order=0):
    pts = [
        (x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1),
        (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2),
    ]
    quads = [
        ([4, 5, 6, 7], 1.04),
        ([0, 1, 5, 4], 0.80),
        ([2, 3, 7, 6], 0.88),
        ([1, 2, 6, 5], 0.72),
        ([3, 0, 4, 7], 0.94),
        ([0, 3, 2, 1], 0.55),
    ]
    p2 = [proj(*p) for p in pts]
    for idxs, sh in quads:
        poly = [(p2[i][0], p2[i][1]) for i in idxs]
        area = sum(poly[i][0] * poly[(i + 1) % 4][1] - poly[(i + 1) % 4][0] * poly[i][1] for i in range(4))
        depth = sum(p2[i][2] for i in idxs) / 4.0
        lbl = label if idxs == [4, 5, 6, 7] else None
        faces.append((layer_order, depth, poly, shade_color(color, sh), outline, lbl, text_col, alpha, abs(area)))


def render_faces(W, H, bg, faces, title, subtitle):
    im = Image.new("RGBA", (W, H), bg + (255,))
    draw = ImageDraw.Draw(im, "RGBA")
    f_title = load_font(32, bold=True)
    f_sub = load_font(19, bold=False)
    f_lbl = load_font(15, bold=True)
    draw.text((48, 28), title, fill=(15, 23, 42, 255), font=f_title)
    draw.text((48, 70), subtitle, fill=(71, 85, 105, 255), font=f_sub)
    for layer_order, depth, poly, fill, outline, lbl, tcol, alpha, area in sorted(faces, key=lambda x: (x[0], x[1])):
        if area < 4.0:
            continue
        draw.polygon(poly, fill=fill + (alpha,), outline=outline + (min(255, alpha + 40),))
        if lbl:
            cx = sum(p[0] for p in poly) / 4.0
            cy = sum(p[1] for p in poly) / 4.0
            lines = lbl.split("\n")
            y0 = cy - (len(lines) * 18) / 2.0
            for li, line in enumerate(lines):
                bb = draw.textbbox((0, 0), line, font=f_lbl)
                tw = bb[2] - bb[0]
                draw.text((cx - tw / 2, y0 + li * 20), line, fill=tcol + (255,), font=f_lbl)
    return im.convert("RGB")


def render_stacked_3d_views():
    W, H = 1800, 1300
    bg = (244, 247, 251)

    # 1. Isometric Exploded & Cutaway Stacked Assembly
    faces = []
    proj = make_iso_proj(W * 0.37, H * 0.56, scale=17.5, yaw_deg=-35.0, pitch_deg=26.0)
    # Layer 0: Rear Flush Shell (exact 0.0..37.6 x 0.0..47.3 mm)
    add_box(faces, proj, 0.0, 0.0, -24.0, 37.6, 47.3, -18.5, (51, 65, 85), (15, 23, 42), None, (226, 232, 240), layer_order=0)
    # Layer 1: B2 Bat Wireless BW4GFNX39-15B1 (C496569) LTE+GNSS FPC antenna on rear wall
    add_box(faces, proj, 10.5, 3.5, -17.5, 25.5, 42.5, -17.1, (217, 119, 6), (120, 53, 15), "B2 BW4GFNX39 LTE+GPS", (255, 255, 255), layer_order=1)
    # Layer 2: Tier-3 502530 400mAh LiPo (25x30x5mm) + M1 ERM + B.Cu U3/J8/SPK1 + OV5640-FF
    add_box(faces, proj, 1.65, 12.05, -14.2, 33.65, 37.55, -9.2, (148, 163, 184), (30, 41, 59), "BT1 502530 400mAh LiPo (5.0mm)", (15, 23, 42), layer_order=2)
    add_box(faces, proj, 2.48, 29.02, -13.2, 6.12, 31.18, -11.2, (100, 116, 139), (15, 23, 42), "M1", (255, 255, 255), layer_order=2)
    add_box(faces, proj, 1.52, 31.93, -8.0, 15.78, 45.08, -6.6, (203, 213, 225), (30, 41, 59), "J8 S2 Nano-SIM", (15, 23, 42), layer_order=3)
    add_box(faces, proj, 10.12, 11.97, -8.5, 26.27, 30.14, -6.1, (30, 41, 59), (15, 23, 42), "U3 EG800Q-NA", (255, 255, 255), layer_order=3)
    add_box(faces, proj, 11.53, 2.58, -8.0, 27.07, 11.12, -6.2, (71, 85, 105), (15, 23, 42), "SPK1", (255, 255, 255), layer_order=3)
    add_box(faces, proj, 2.30, 2.30, -9.5, 10.80, 10.80, -4.4, (30, 41, 59), (15, 23, 42), "CAM1 OV5640-FF", (255, 255, 255), layer_order=3)

    # Layer 4: 6L 0.80mm ENIG PCB (exact 1.25..36.35 x 1.25..46.05 = 35.10 x 44.80 mm around CAM1 cutout [1.80..10.80, 1.80..10.80])
    add_box(faces, proj, 10.80, 1.25, 0.0, 36.35, 46.05, 0.8, (21, 128, 61), (6, 78, 59), "6L 0.80mm ENIG PCB (35.1x44.8mm)", (255, 255, 255), layer_order=4)
    add_box(faces, proj, 1.25, 10.80, 0.0, 10.80, 46.05, 0.8, (21, 128, 61), (6, 78, 59), layer_order=4)
    add_box(faces, proj, 25.5, 11.4, 0.8, 32.5, 18.4, 1.7, (30, 41, 59), (15, 23, 42), "U1 S3", (255, 255, 255), layer_order=5)
    add_box(faces, proj, 11.70, 5.70, 0.8, 24.70, 17.20, 1.7, (30, 41, 59), (15, 23, 42), "eMMC", (255, 255, 255), layer_order=5)
    add_box(faces, proj, 27.65, 21.50, 0.8, 32.65, 26.50, 1.7, (30, 41, 59), (15, 23, 42), "U29 GPS", (255, 255, 255), layer_order=5)
    add_box(faces, proj, 13.75, 2.00, 0.8, 17.25, 4.60, 1.7, (71, 85, 105), (15, 23, 42), "MK1", (255, 255, 255), layer_order=5)
    add_box(faces, proj, 28.35, 1.25, 0.8, 36.35, 6.40, 1.7, (226, 232, 240), (71, 85, 105), "ANT2", (15, 23, 42), layer_order=5)

    # Layer 6: 1.78" 368x448 AMOLED (3.50..34.11 x 6.50..44.90) + 2.5D Cover Glass (2.00..35.60 x 5.10..46.30)
    add_box(faces, proj, 3.50, 6.50, 7.5, 34.11, 44.90, 8.6, (15, 23, 42), (2, 6, 23), "DO0180FMST08 1.78\" AMOLED (368x448)", (226, 232, 240), layer_order=6)
    add_box(faces, proj, 2.00, 5.10, 8.8, 35.60, 46.30, 9.7, (56, 189, 248), (14, 116, 144), "2.5D Cover Glass (33.6x41.2mm)", (15, 23, 42), alpha=125, layer_order=7)

    # Layer 8: Open Top Bezel Frame (exact 37.6 x 47.3 mm outer around 33.6 x 41.2 mm CG)
    add_box(faces, proj, 0.0, 0.0, 14.5, 37.6, 5.10, 15.8, (71, 85, 105), (15, 23, 42), layer_order=8)
    add_box(faces, proj, 0.0, 46.30, 14.5, 37.6, 47.30, 15.8, (71, 85, 105), (15, 23, 42), layer_order=8)
    add_box(faces, proj, 0.0, 5.10, 14.5, 2.00, 46.30, 15.8, (71, 85, 105), (15, 23, 42), layer_order=8)
    add_box(faces, proj, 35.60, 5.10, 14.5, 37.60, 46.30, 15.8, (71, 85, 105), (15, 23, 42), layer_order=8)

    im = render_faces(
        W, H, bg, faces,
        "Charm Rev A.1 — Isometric Exploded Stack (37.60 x 55.00 x 15.80 mm Bronto Pebble Shell)",
        "400 mAh DTP502535 + Hinged 4FF Nano-SIM + AT6558R GNSS + 0 NFC | 8L 1.00mm ENIG PCB (35.10x52.50mm)",
    )
    draw = ImageDraw.Draw(im)
    f_h = load_font(21, bold=True)
    f_b = load_font(17, bold=False)
    rx = W - 510
    draw.rounded_rectangle([rx, 130, W - 40, 650], radius=14, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    notes = [
        ("Z-Stackup (15.80 mm Rev A.1)", True),
        ("• Front Shell + 2.5D CG: 1.00 mm", False),
        ("• DO0180FMST08 1.78\" AMOLED: 1.12 mm", False),
        ("• F.Cu Thin Components: <= 0.90 mm", False),
        ("• 8L ENIG PCB (JLC08101H-3313): 1.00mm", False),
        ("• B.Cu Modem + J8 SIM: 2.40 mm", False),
        ("• BT1 DTP502535 400mAh LiPo: 5.50 mm", False),
        ("• B2 BW4GFNX39 + Rear Wall: 2.00 mm", False),
        ("  Total Thickness: 15.80 mm Bronto Pebble", True),
        ("", False),
        ("Rev A.1 Hardware Highlights", True),
        ("• +J_BT1 BM03B-ACHSS-GAN-ETF 3P + RT1", False),
        ("• +M1 LD0832AA-0099F non-reflow coin LRA", False),
        ("• 0 NFC (U11/L_NFC/J_NFC dropped)", False),
        ("• 239 SMT placements / 83 LCSC codes", False),
    ]
    y_t = 152
    for txt, is_b in notes:
        draw.text((rx + 20, y_t), txt, fill=(15, 23, 42) if is_b else (51, 65, 85), font=f_h if is_b else f_b)
        y_t += 31 if txt else 14
    im.save(OUT_DIR / "render_3d_exploded_iso.png", optimize=True)
    print("Saved render_3d_exploded_iso.png")

    # 2. Front View: 1.78" 2.5D CG Display & Pocket Charm Enclosure (yaw=+32 shows East SW1-4 & South USB-C!)
    faces_f = []
    proj_f = make_iso_proj(W * 0.44, H * 0.56, scale=21.5, yaw_deg=32.0, pitch_deg=24.0)
    add_box(faces_f, proj_f, 0.0, 0.0, -12.0, 37.6, 47.3, 0.85, (30, 41, 59), (2, 6, 23), layer_order=0)
    for name, sy in [("SW1", 9.8), ("SW2", 16.2), ("SW4", 22.6), ("SW3", 31.2)]:
        add_box(faces_f, proj_f, 37.4, sy - 1.6, -5.5, 38.4, sy + 1.6, -3.5, (148, 163, 184), (30, 41, 59), layer_order=1)
    add_box(faces_f, proj_f, 25.31, 46.8, -6.5, 34.29, 47.8, -3.3, (148, 163, 184), (15, 23, 42), layer_order=1)
    add_box(faces_f, proj_f, 2.00, 5.10, 0.85, 35.60, 46.30, 1.45, (15, 23, 42), (56, 189, 248), layer_order=2)
    add_box(faces_f, proj_f, 3.50, 6.50, 1.45, 34.11, 44.90, 1.55, (14, 116, 144), (56, 189, 248), "CHARM v6 Rev A\n1.78\" 368x448 AMOLED\n2.5D Cover Glass\nLTE + G1 GPS", (255, 255, 255), layer_order=3)
    im_f = render_faces(
        W, H, bg, faces_f,
        "Charm Rev A.1 — Front 1.78\" 2.5D Cover Glass Display & Pocket Enclosure",
        "37.60 x 55.00 x 15.80 mm Bronto Pebble Shell | DO0180FMST08 (368x448 QSPI) + SW1-4 Side Buttons + USB-C",
    )
    draw_f = ImageDraw.Draw(im_f)
    draw_f.rounded_rectangle([W - 490, 150, W - 40, 470], radius=14, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
    f_specs = [
        ("Front Enclosure Specs", True),
        ("• Outer Envelope: 37.60 x 55.00 x 15.80 mm", False),
        ("• Cover Glass: 33.60 x 41.20 mm (2.5D)", False),
        ("• Display: DO0180FMST08 1.78\" AMOLED", False),
        ("• East Edge: SW1 TALK, SW2 SNAP,", False),
        ("             SW4 PWR, SW3 PRIVACY", False),
        ("• South: USB-C (J1) | North: MK1 Mic", False),
        ("• Zero FP1 Strip (0.00 mm growth)", False),
    ]
    yt = 172
    for txt, is_b in f_specs:
        draw_f.text((W - 470, yt), txt, fill=(15, 23, 42) if is_b else (51, 65, 85), font=f_h if is_b else f_b)
        yt += 33
    im_f.save(OUT_DIR / "render_3d_front_display.png", optimize=True)
    print("Saved render_3d_front_display.png")

    # 3. Back Flush View: OV5640-FF + 502530 Stacked Battery + S2 Nano-SIM + Cutaway
    faces_b = []
    proj_b = make_iso_proj(W * 0.38, H * 0.56, scale=19.5, yaw_deg=212.0, pitch_deg=24.0)
    add_box(faces_b, proj_b, 10.80, 1.25, 0.0, 36.35, 46.05, 0.8, (21, 128, 61), (6, 78, 59), layer_order=0)
    add_box(faces_b, proj_b, 1.25, 10.80, 0.0, 10.80, 46.05, 0.8, (21, 128, 61), (6, 78, 59), layer_order=0)
    add_box(faces_b, proj_b, 10.12, 11.97, 0.8, 26.27, 30.14, 3.2, (30, 41, 59), (2, 6, 23), None, (255, 255, 255), layer_order=1)
    add_box(faces_b, proj_b, 1.52, 31.93, 0.8, 15.78, 45.08, 2.2, (203, 213, 225), (30, 41, 59), None, (15, 23, 42), layer_order=1)
    add_box(faces_b, proj_b, 11.53, 2.58, 0.8, 27.07, 11.12, 2.6, (71, 85, 105), (15, 23, 42), "SPK1", (255, 255, 255), layer_order=1)
    add_box(faces_b, proj_b, 2.30, 2.30, 0.0, 10.80, 10.80, 5.1, (15, 23, 42), (2, 6, 23), None, (255, 255, 255), layer_order=2)
    add_box(faces_b, proj_b, 2.48, 29.02, 0.8, 6.12, 31.18, 2.8, (100, 116, 139), (15, 23, 42), "M1", (255, 255, 255), layer_order=1)
    add_box(faces_b, proj_b, 1.65, 12.05, 3.6, 33.65, 37.55, 8.6, (148, 163, 184), (30, 41, 59), None, (15, 23, 42), alpha=150, layer_order=3)
    add_box(faces_b, proj_b, 10.5, 3.5, 9.2, 25.5, 42.5, 9.6, (217, 119, 6), (120, 53, 15), "B2 BW4GFNX39-15B1 Ant", (255, 255, 255), alpha=170, layer_order=4)
    im_b = render_faces(
        W, H, bg, faces_b,
        "Charm Rev A — Rear Stacked Assembly Cutaway (OV5640-FF + 502530 LiPo + S2 Nano-SIM)",
        "9x9mm CAM1 Through-Cutout | U3 EG800Q-NA + J8 S2 Hinged Nano-SIM + M1 ERM + B2 BW4GFNX39-15B1",
    )
    draw_b = ImageDraw.Draw(im_b)
    # Clean non-occluded leader lines + right-hand legend card for all rear stack modules
    callouts = [
        ("CAM1 OV5640-FF (5.1mm)", (6.5, 6.5, 5.1), (1250, 220)),
        ("J8 S2 4FF Nano-SIM", (8.6, 38.5, 2.2), (1250, 310)),
        ("BT1 502530 400mAh LiPo (5.0mm)", (17.6, 24.8, 8.6), (1250, 400)),
        ("U3 EG800Q-NA (2.4mm)", (18.2, 21.0, 3.2), (1250, 490)),
    ]
    f_call = load_font(18, bold=True)
    for ctext, (wx, wy, wz), (lx, ly) in callouts:
        px, py, _ = proj_b(wx, wy, wz)
        draw_b.line([(px, py), (lx - 10, ly + 12)], fill=(30, 41, 59), width=2)
        draw_b.ellipse([px - 4, py - 4, px + 4, py + 4], fill=(220, 38, 38))
        draw_b.rounded_rectangle([lx - 10, ly - 6, W - 40, ly + 32], radius=8, fill=(255, 255, 255), outline=(203, 213, 225), width=2)
        draw_b.text((lx + 6, ly + 2), ctext, fill=(15, 23, 42), font=f_call)
    im_b.save(OUT_DIR / "render_3d_back_flush_stack.png", optimize=True)
    print("Saved render_3d_back_flush_stack.png")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    tmp = OUT_DIR / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)

    # 1. High-res 2D vector PDF -> 350 DPI PNGs (mirror B.Cu & B.Fab so silkscreen/RefDes read forward!)
    exports = [
        ("render_2d_f_cu.png", "F.Cu,F.Silkscreen,F.Courtyard,Edge.Cuts", False, False),
        ("render_2d_b_cu.png", "B.Cu,B.Silkscreen,B.Courtyard,Edge.Cuts", True, False),
        ("render_2d_assembly_top.png", "F.Fab,F.Silkscreen,Edge.Cuts", False, True),
        ("render_2d_assembly_bottom.png", "B.Fab,B.Silkscreen,Edge.Cuts", True, True),
    ]
    for fname, layers, mirror, is_fab in exports:
        pdf_p = tmp / (Path(fname).stem + ".pdf")
        cmd = ["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--scale", "0", "--layers", layers]
        if is_fab:
            cmd.append("--sketch-pads-on-fab-layers")
        if mirror:
            cmd.append("--mirror")
        cmd.extend(["-o", str(pdf_p), str(PCB_PATH)])
        run(cmd)
        pdf_to_png(pdf_p, OUT_DIR / fname, dpi=350)

    inner_tiles = []
    for lname, title in [
        ("In1.Cu", "In1.Cu (Pure Solid GND Plane — 0.00 mm non-GND)"),
        ("In2.Cu", "In2.Cu (PDN Pours + Signal H)"),
        ("In3.Cu", "In3.Cu (PDN Pours + Signal V)"),
        ("In4.Cu", "In4.Cu (Signal / Power Plane)"),
        ("In5.Cu", "In5.Cu (Signal / Power Plane)"),
        ("In6.Cu", "In6.Cu (Pure Solid GND Plane — 0.00 mm non-GND)"),
    ]:
        safe = lname.replace(".", "_")
        pdf_p = tmp / f"{safe}.pdf"
        png_p = tmp / f"{safe}.png"
        run(["kicad-cli", "pcb", "export", "pdf", "--mode-single", "--scale", "0", "--layers", f"{lname},Edge.Cuts", "-o", str(pdf_p), str(PCB_PATH)])
        pdf_to_png(pdf_p, png_p, dpi=280)
        inner_tiles.append((title, png_p))
    make_grid_composite(inner_tiles, OUT_DIR / "render_2d_inner_layers.png", "Charm Rev A + G1 + W1-ZS-290 — 8L JLC08101H-3313 Inner Copper Layers (In1..In6)", cols=3)
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)

    # 2. Real KiCad 10 3D raytraced PCB renders
    run([
        "kicad-cli", "pcb", "render", "--quality", "high", "--floor", "--perspective",
        "--background", "opaque", "--side", "top", "--rotate", "-32,0,28", "--zoom", "0.80",
        "-w", "1800", "-h", "1300", "-o", str(OUT_DIR / "render_3d_pcb_top.png"), str(PCB_PATH),
    ])
    run([
        "kicad-cli", "pcb", "render", "--quality", "high", "--floor", "--perspective",
        "--background", "opaque", "--side", "bottom", "--rotate", "-32,0,-28", "--zoom", "0.80",
        "-w", "1800", "-h", "1300", "-o", str(OUT_DIR / "render_3d_pcb_bottom.png"), str(PCB_PATH),
    ])

    # 3. 3D Stacked Pocket Charm Enclosure + Cutaway/Exploded Assembly renders
    render_stacked_3d_views()


if __name__ == "__main__":
    main()
