#!/usr/bin/env python3
"""Export human-reviewable Electrical Review Pack for Charm Rev A under docs/review/.

Generates directly from canonical KiCad 10 sources (hardware/kicad/charm.kicad_sch & charm.kicad_pcb):
  - docs/review/charm_rev_a_schematic.pdf          (all 7 hierarchical schematic sheets, vector PDF)
  - docs/review/charm_rev_a_pcb_8layer_plots.pdf   (multipage vector PDF: F.Cu, In1..In6.Cu, B.Cu, F/B.Silkscreen)
  - docs/review/charm_rev_a_assembly_top.pdf       (vector Top Assembly/Fab w/ refdes, pin-1 & sketched pads)
  - docs/review/charm_rev_a_assembly_bottom.pdf    (mirrored vector Bottom Assembly/Fab w/ forward-reading refdes)
  - docs/review/layers/*.png                       (10 high-DPI cropped PNGs for direct browser inspection on GitHub)
"""

import pathlib
import shutil
import subprocess
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
KICAD_DIR = SCRIPT_DIR.parent
REPO_DIR = KICAD_DIR.parents[1]
SCH_PATH = KICAD_DIR / "charm.kicad_sch"
PCB_PATH = KICAD_DIR / "charm.kicad_pcb"
REVIEW_DIR = REPO_DIR / "docs" / "review"
LAYERS_DIR = REVIEW_DIR / "layers"


def find_kicad_cli() -> str:
    found = shutil.which("kicad-cli")
    if found:
        return found
    local_bin = pathlib.Path.home() / ".local" / "bin" / "kicad-cli"
    if local_bin.exists():
        return str(local_bin)
    raise FileNotFoundError("kicad-cli not found on PATH or ~/.local/bin/kicad-cli")


def run(cmd, cwd=KICAD_DIR):
    print("+", " ".join(str(c) for c in cmd))
    subprocess.run(cmd, cwd=str(cwd), check=True)


def load_font(size: int, bold: bool = False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    for p in candidates:
        if pathlib.Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def render_pdf_to_annotated_png(
    pdf_path: pathlib.Path,
    png_path: pathlib.Path,
    title: str,
    subtitle: str,
    dpi: int = 360,
    crop_pad: int = 48,
):
    """Rasterize single-page vector PDF via pdftoppm, auto-crop margins, and stamp crisp review header."""
    prefix = pdf_path.with_suffix("")
    run(["pdftoppm", "-png", "-r", str(dpi), "-singlefile", str(pdf_path), str(prefix)], cwd=pdf_path.parent)
    raw_png = prefix.with_suffix(".png")
    im = Image.open(raw_png).convert("RGB")

    # Fast NumPy auto-crop of uniform white background around board
    arr = np.asarray(im, dtype=np.int16)
    bg = arr[0, 0]
    mask = np.sum(np.abs(arr - bg), axis=2) > 14
    ys, xs = np.nonzero(mask)
    w, h = im.size
    if len(xs) > 0 and len(ys) > 0:
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        im = im.crop((max(0, x0 - crop_pad), max(0, y0 - crop_pad), min(w, x1 + crop_pad), min(h, y1 + crop_pad)))

    # Add crisp header bar so layer name, orientation, and board dimensions are unambiguous
    hdr_h = 84
    canvas = Image.new("RGB", (im.size[0], im.size[1] + hdr_h), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    draw.rectangle([0, 0, canvas.size[0], hdr_h], fill=(248, 250, 252))
    draw.line([(0, hdr_h - 1), (canvas.size[0], hdr_h - 1)], fill=(203, 213, 225), width=2)
    draw.text((24, 14), title, fill=(15, 23, 42), font=load_font(26, bold=True))
    draw.text((24, 48), subtitle, fill=(71, 85, 105), font=load_font(17, bold=False))
    canvas.paste(im, (0, hdr_h))
    canvas.save(png_path, optimize=True)
    print(f"  Saved {png_path.relative_to(REPO_DIR)} ({canvas.size[0]}x{canvas.size[1]}, {png_path.stat().st_size // 1024} KiB)")


def count_pdf_pages(pdf_path: pathlib.Path) -> int:
    """Count PDF pages using pdfinfo if available, falling back to /Type /Page token scan."""
    if shutil.which("pdfinfo"):
        out = subprocess.check_output(["pdfinfo", str(pdf_path)], text=True)
        for line in out.splitlines():
            if line.startswith("Pages:"):
                return int(line.split(":", 1)[1].strip())
    data = pdf_path.read_bytes()
    return data.count(b"/Type /Page\n") + data.count(b"/Type /Page\r") + data.count(b"/Type /Page ")


def main():
    kicad_cli = find_kicad_cli()
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    LAYERS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Full 7-Sheet Hierarchical Schematic PDF
    sch_pdf = REVIEW_DIR / "charm_rev_a_schematic.pdf"
    run([
        kicad_cli, "sch", "export", "pdf",
        "--draw-hop-over",
        "-o", str(sch_pdf),
        str(SCH_PATH),
    ])
    sch_pages = count_pdf_pages(sch_pdf)
    print(f"  Schematic PDF: {sch_pdf.name} ({sch_pages} pages, {sch_pdf.stat().st_size // 1024} KiB)")
    assert sch_pages == 7, f"Expected 7 schematic sheets, got {sch_pages}"

    # 2. Multipage 8-Layer PCB Vector PDF (F.Cu, In1..In6.Cu, B.Cu, F.Silkscreen, B.Silkscreen)
    pcb_8l_pdf = REVIEW_DIR / "charm_rev_a_pcb_8layer_plots.pdf"
    run([
        kicad_cli, "pcb", "export", "pdf",
        "--mode-multipage",
        "--layers", "F.Cu,In1.Cu,In2.Cu,In3.Cu,In4.Cu,In5.Cu,In6.Cu,B.Cu,F.Silkscreen,B.Silkscreen",
        "--common-layers", "Edge.Cuts",
        "--include-border-title",
        "--scale", "0",
        "--drill-shape-opt", "2",
        "-o", str(pcb_8l_pdf),
        str(PCB_PATH),
    ])
    pcb_pages = count_pdf_pages(pcb_8l_pdf)
    print(f"  8-Layer PCB PDF: {pcb_8l_pdf.name} ({pcb_pages} pages, {pcb_8l_pdf.stat().st_size // 1024} KiB)")
    assert pcb_pages == 10, f"Expected 10 pages (8 Cu + 2 Silk), got {pcb_pages}"

    # 3. Top & Bottom Assembly / Fab Vector PDFs (with refdes, pin-1 markers, sketched pads, DNP crossout)
    assy_top_pdf = REVIEW_DIR / "charm_rev_a_assembly_top.pdf"
    run([
        kicad_cli, "pcb", "export", "pdf",
        "--mode-single",
        "--layers", "F.Fab,F.Silkscreen,F.Courtyard,Edge.Cuts",
        "--sketch-pads-on-fab-layers",
        "--crossout-DNP-footprints-on-fab-layers",
        "--include-border-title",
        "--scale", "0",
        "--drill-shape-opt", "2",
        "-o", str(assy_top_pdf),
        str(PCB_PATH),
    ])
    assy_bot_pdf = REVIEW_DIR / "charm_rev_a_assembly_bottom.pdf"
    run([
        kicad_cli, "pcb", "export", "pdf",
        "--mode-single",
        "--layers", "B.Fab,B.Silkscreen,B.Courtyard,Edge.Cuts",
        "--mirror",
        "--sketch-pads-on-fab-layers",
        "--crossout-DNP-footprints-on-fab-layers",
        "--include-border-title",
        "--scale", "0",
        "--drill-shape-opt", "2",
        "-o", str(assy_bot_pdf),
        str(PCB_PATH),
    ])
    print(f"  Assembly PDFs: top={assy_top_pdf.stat().st_size // 1024} KiB, bottom={assy_bot_pdf.stat().st_size // 1024} KiB")

    # 4. High-Resolution Per-Layer PNG Plots (10 crisp images for direct GitHub browser review)
    layer_specs = [
        ("01_F_Cu_top_copper_silk.png",   "F.Cu,F.Silkscreen,Edge.Cuts", False, False, 400,
         "Layer 1 / 8 — F.Cu (Top Copper + Silkscreen)",
         "Top View | 35.10 x 52.50 x 1.00 mm (JLC08101H-3313) | CAM1 9x9mm Cutout | MK1 Open Port | ANT2 Keepout"),
        ("02_In1_Cu_gnd_plane.png",       "In1.Cu,Edge.Cuts",            False, False, 320,
         "Layer 2 / 8 — In1.Cu (Pure Monolithic GND Reference Plane)",
         "Top View | 0.00 mm non-GND | Continuous RF & High-Speed Return Plane under F.Cu"),
        ("03_In2_Cu_pdn_signal_h.png",    "In2.Cu,Edge.Cuts",            False, False, 360,
         "Layer 3 / 8 — In2.Cu (PDN Power Pours + Horizontal Signal)",
         "Top View | 8L JLC08101H-3313 | Controlled Impedance Inner Signal/Power Plane"),
        ("04_In3_Cu_pdn_signal_v.png",    "In3.Cu,Edge.Cuts",            False, False, 360,
         "Layer 4 / 8 — In3.Cu (PDN Power Pours + Vertical Signal)",
         "Top View | 8L JLC08101H-3313 | Controlled Impedance Inner Signal/Power Plane"),
        ("05_In4_Cu_signal_power.png",    "In4.Cu,Edge.Cuts",            False, False, 360,
         "Layer 5 / 8 — In4.Cu (Inner Signal & Power Routing)",
         "Top View | 8L JLC08101H-3313 | ANT2 & NPTH Keepouts Preserved"),
        ("06_In5_Cu_signal_power.png",    "In5.Cu,Edge.Cuts",            False, False, 360,
         "Layer 6 / 8 — In5.Cu (Inner Signal & Power Routing)",
         "Top View | 8L JLC08101H-3313 | Gate A F-01 Verified ANT2 + SW/MK1 NPTH Keepouts"),
        ("07_In6_Cu_gnd_plane.png",       "In6.Cu,Edge.Cuts",            False, False, 320,
         "Layer 7 / 8 — In6.Cu (Pure Monolithic GND Reference Plane)",
         "Top View | 0.00 mm non-GND | Continuous RF & Modem Return Plane above B.Cu"),
        ("08_B_Cu_bottom_copper_silk.png", "B.Cu,B.Silkscreen,Edge.Cuts", True, False, 400,
         "Layer 8 / 8 — B.Cu (Bottom Copper + Silkscreen, Mirrored)",
         "Bottom View (Mirrored so RefDes Read Forward) | U3 LTE, J1 USB-C, J6/J8/J3/J_BT1, M1 LRA, SW1-4"),
        ("09_top_assembly_fab.png",       "F.Fab,F.Silkscreen,Edge.Cuts", False, True, 450,
         "Top Assembly & Fab Drawing (F.Fab + F.Silkscreen + Sketched Pads)",
         "Top View | 168 SMT Placements | RefDes, Pin-1 Markers & DNP Crossouts | 35.10 x 52.50 mm"),
        ("10_bottom_assembly_fab.png",    "B.Fab,B.Silkscreen,Edge.Cuts", True, True,  450,
         "Bottom Assembly & Fab Drawing (B.Fab + B.Silkscreen + Sketched Pads, Mirrored)",
         "Bottom View (Mirrored Forward-Reading) | 71 SMT Placements | Rev A.1 M1 LRA Wire Pads, 3P J_BT1, SPK1 Pads (0 NFC)"),
    ]

    with tempfile.TemporaryDirectory(prefix="charm_review_pdf_") as tmpdir:
        tmp = pathlib.Path(tmpdir)
        for fname, layers, mirror, is_fab, dpi, title, subtitle in layer_specs:
            tmp_pdf = tmp / (pathlib.Path(fname).stem + ".pdf")
            cmd = [
                kicad_cli, "pcb", "export", "pdf",
                "--mode-single",
                "--layers", layers,
                "--scale", "0",
                "--drill-shape-opt", "2",
            ]
            if is_fab:
                cmd.extend(["--sketch-pads-on-fab-layers", "--crossout-DNP-footprints-on-fab-layers"])
            if mirror:
                cmd.append("--mirror")
            cmd.extend(["-o", str(tmp_pdf), str(PCB_PATH)])
            run(cmd)
            render_pdf_to_annotated_png(tmp_pdf, LAYERS_DIR / fname, title, subtitle, dpi=dpi)

    print("Electrical Review Pack export complete under docs/review/!")


if __name__ == "__main__":
    main()
