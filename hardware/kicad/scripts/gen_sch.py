#!/usr/bin/env python3
"""Generate KiCad 10 project + 7-sheet hierarchical schematics for Charm v6 1.78in Stacked Rev A.1 + G1 (kn-039084 v5)."""
import json
import math
import re
import uuid
from pathlib import Path

KICAD_DIR = Path(__file__).resolve().parent.parent
SYM_FILE = KICAD_DIR / "libs/charm.kicad_sym"
SHEETS_DIR = KICAD_DIR / "sheets"
ROOT_UUID = "11111111-1111-4111-8111-111111111101"


LCSC_META = {
    "C25905": ("0402WGF5101TCE", "UNI-ROYAL", "Basic"),
    "C25882": ("0402WGF2401TCE", "UNI-ROYAL", "Extended"),
    "C25744": ("0402WGF1002TCE", "UNI-ROYAL", "Basic"),
    "C25741": ("0402WGF1003TCE", "UNI-ROYAL", "Basic"),
    "C26083": ("0402WGF1004TCE", "UNI-ROYAL", "Basic"),
    "C25900": ("0402WGF4701TCE", "UNI-ROYAL", "Basic"),
    "C25092": ("0402WGF220JTCE", "UNI-ROYAL", "Basic"),
    "C25794": ("0402WGF5102TCE", "UNI-ROYAL", "Basic"),
    "C4109": ("0402WGF2001TCE", "UNI-ROYAL", "Basic"),
    "C25871": ("0402WGF1801TCE", "UNI-ROYAL", "Extended"),
    "C25760": ("0402WGF1803TCE", "UNI-ROYAL", "Extended"),
    "C25755": ("0402WGF1503TCE", "UNI-ROYAL", "Extended"),
    "C52923": ("CL05A105KA5NQNC", "Samsung Electro-Mechanics", "Basic"),
    "C307331": ("CL05B104KB54PNC", "Samsung Electro-Mechanics", "Basic"),
    "C1523": ("0402B102K500NT", "FH", "Basic"),
    "C32949": ("CL05C100JB5NNNC", "Samsung Electro-Mechanics", "Basic"),
    "C1547": ("0402CG120J500NT", "FH", "Basic"),
    "C1562": ("0402CG330J500NT", "FH", "Basic"),
    "C1552": ("0402CG1R5C500NT", "FH", "Extended"),
    "C1553": ("0402CG1R8C500NT", "FH", "Extended"),
    "C1554": ("0402CG200J500NT", "FH", "Basic"),
    "C1559": ("0402CG2R2C500NT", "FH", "Extended"),
    "C17168": ("0402WGF0000TCE", "UNI-ROYAL", "Basic"),
    "C21189": ("0603WAF0000T5E", "UNI-ROYAL", "Basic"),
    "C17477": ("0805W8F0000T5E", "UNI-ROYAL", "Basic"),
    "C25890": ("0402WGF3301TCE", "UNI-ROYAL", "Basic"),
    "C25891": ("0402WGF3601TCE", "UNI-ROYAL", "Extended"),
    "C25792": ("0402WGF4702TCE", "UNI-ROYAL", "Basic"),
    "C25105": ("0402WGF330JTCE", "UNI-ROYAL", "Basic"),
    "C25118": ("0402WGF470JTCE", "UNI-ROYAL", "Preferred"),
    "C1883577": ("RE0402BRE071ML", "YAGEO", "Extended"),
    "C852576": ("RT0402BRD07187KL", "YAGEO", "Extended"),
    "C19666": ("CL10A475KO8NNNC", "Samsung Electro-Mechanics", "Basic"),
    "C96446": ("CL10A106MA8NRNC", "Samsung Electro-Mechanics", "Basic"),
    "C45783": ("CL21A226MAQNNNE", "Samsung Electro-Mechanics", "Basic"),
    "C113054": ("LQG15HN2N7S02D", "Murata Electronics", "Extended"),
    "C14033": ("SDCL1005C3N9STDF", "Sunlord", "Extended"),
    "C22727": ("SDCL1005C2N4STDF", "Sunlord", "Extended"),
    "C74301": ("SDCL1005C24NJTDF", "Sunlord", "Extended"),
    "C18222": ("LQG15HS1N0S02D", "muRata", "Extended"),
    "C167469": ("LQW15AN20NG00D", "muRata", "Extended"),
    "C82919": ("LQW15AN6N8G00D", "muRata", "Extended"),
    "C96056": ("LQW15AN6N8H00D", "muRata", "Extended"),
    "C668465": ("LQW15AN6N2B80D", "muRata", "Extended"),
    "C3312945": ("BGS12P2L6E6327", "Infineon", "Extended"),
    "C1544": ("0402CG0R5C500NT", "FH", "Extended"),
    "C1535": ("0402B331K500NT", "FH", "Basic"),
    "C75274": ("0402CG471J500NT", "FH", "Extended"),
    "C60425": ("0402B333K160NT", "FH", "Extended"),
    "C1546": ("0402CG101J500NT", "FH", "Basic"),
    "C1555": ("0402CG220J500NT", "FH", "Basic"),
    "C15195": ("CL05B103KB5NNNC", "Samsung Electro-Mechanics", "Basic"),
    "C48616912": ("3131M-32.768DW08LLL", "HCI", "Extended"),
    "C4940": ("0402WGF3401TCE", "UNI-ROYAL", "Extended"),
    "C85812": ("BLM15AG121SN1D", "Murata Electronics", "Extended"),
    "C77131": ("NCP15XH103F03RC", "Murata Electronics", "Extended"),
    "C5439719": ("MF52B103F3950L100", "SURGING", "Extended"),
    "C600583": ("T520B107M010ATE070", "KEMET", "Extended"),
    "C5118705": ("BM03B-ACHSS-GAN-ETF(LF)(SN)", "JST", "Extended"),
    "C2682305": ("LD0832AA-0099F", "LEADER", "Extended"),
    "C581402": ("W3008", "PulseLarsen", "Extended"),
    "C2650956": ("B39162B4327P810", "Qualcomm", "Extended"),
    "C7503005": ("T2016C-A5A9-26.00MHz", "DAPU", "Extended"),
    "C2655476": ("TPS22916CNYFPR", "TI", "Extended"),
    "C5186957": ("TXU0202DCUR", "TI", "Extended"),
    "C2863639": ("TLV75728PDBVR", "TI", "Extended"),
    "C2867152": ("TLV75515PDBVR", "TI", "Extended"),
    "C1972959": ("TPD2E2U06DRLR", "TI", "Extended"),
    "C7420784": ("S201640M9PF10PPM", "SST", "Extended"),
    "C703691": ("ESDALC6V1W5", "STMicroelectronics", "Extended"),
    "C84374": ("PESD5V0S1BL,315", "Nexperia", "Extended"),
    "C12669": ("LQG15HS27NJ02D", "Murata Electronics", "Extended"),
    "C98327": ("MPL1608S2R2MHT", "Sunlord", "Extended"),
    "C496569": ("BW4GFNX39-15B1", "Bat Wireless", "Extended"),
}


def snap(v: float) -> float:
    return round(round(v / 1.27) * 1.27, 3)


def esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def uid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"charm-v6-{seed}"))


def parse_lib():
    txt = re.sub(r'\n\)\s*$', '', SYM_FILE.read_text())
    parts = re.split(r'\n\t\(symbol "([^"]+)"\n', txt)[1:]
    lib = {}
    for i in range(0, len(parts), 2):
        name, body = parts[i], parts[i + 1]
        # Store raw symbol block with top-level renamed to charm:<name>
        full_blk = f'\t\t(symbol "charm:{name}"\n' + "\n".join(
            "\t" + ln if ln else "" for ln in body.splitlines()
        ) + "\n"
        # Parse pins (at x y ang) (length l) ... (name "n") ... (number "num")
        pins = []
        for pm in re.finditer(
            r'\(pin\s+(\S+)\s+\S+\s+\(at\s+([^\)]+)\)\s+\(length\s+([^\)]+)\).*?\(name\s+"([^"]*)".*?\(number\s+"([^"]*)"',
            body,
            re.S,
        ):
            ptype, at_s, length_s, pname, pnum = pm.groups()
            px, py, pang = [float(v) for v in at_s.split()]
            pins.append({"type": ptype, "x": px, "y": py, "ang": pang, "name": pname, "num": pnum})
        lib[name] = {"block": full_blk, "pins": pins}
    return lib


class Sheet:
    def __init__(self, name, filename, sheet_uuid, title, page_num, lib):
        self.name = name
        self.filename = filename
        self.uuid = sheet_uuid
        self.title = title
        self.page_num = page_num
        self.lib = lib
        self.used_syms = set()
        self.items = []
        self.pwr_idx = 1

    def _pin_world(self, sym_name, sx, sy, rot, pin_key, by="num"):
        pins = self.lib[sym_name]["pins"]
        matches = [p for p in pins if p[by] == pin_key]
        if not matches:
            raise KeyError(f"Symbol {sym_name} missing pin {by}={pin_key}")
        p = matches[0]
        rad = math.radians(rot)
        rx = p["x"] * math.cos(rad) - p["y"] * math.sin(rad)
        ry = p["x"] * math.sin(rad) + p["y"] * math.cos(rad)
        wx = round(sx + rx, 3)
        wy = round(sy - ry, 3)
        pang = (p["ang"] + rot) % 360
        return wx, wy, pang, p

    def add_sym(self, sym_name, ref, val, x, y, rot=0, fp=None, lcsc="", mpn="", mfr="", bom="SMT", dnp=False):
        x, y = snap(x), snap(y)
        self.used_syms.add(sym_name)
        suuid = uid(f"{self.filename}:{ref}:{x}:{y}")
        path_str = f"/{ROOT_UUID}" if self.page_num == "1" else f"/{ROOT_UUID}/{self.uuid}"
        pins_str = "".join(
            f'\t\t(pin "{p["num"]}" (uuid "{uid(suuid + ":" + p["num"])}"))\n'
            for p in self.lib[sym_name]["pins"]
        )
        fp_val = fp if fp else ""
        # Extract default footprint from lib if not overridden
        if not fp_val:
            m = re.search(r'\(property "Footprint" "([^"]*)"', self.lib[sym_name]["block"])
            fp_val = m.group(1) if m else ""
        if lcsc in LCSC_META:
            meta_mpn, meta_mfr, meta_tier = LCSC_META[lcsc]
            mpn = meta_mpn
            mfr = meta_mfr
            if bom == "SMT":
                bom = f"SMT ({meta_tier})"
        if dnp:
            bom = "DNP"
        dnp_line = "\t\t(dnp yes)\n" if dnp else ""
        extra_fields = ""
        fy = y + 3.81
        for k, v in [("LCSC", lcsc), ("MPN", mpn or val), ("Manufacturer", mfr), ("BOM_Type", bom)]:
            if v:
                extra_fields += (
                    f'\t\t(property "{k}" "{v}" (at {x:.2f} {fy:.2f} 0)\n'
                    f'\t\t\t(effects (font (size 1.016 1.016)) (hide yes))\n\t\t)\n'
                )
        in_bom_flag = "no" if (bom == "PCB" or lcsc in ("FID", "PAD")) else "yes"
        on_board_flag = "no" if sym_name == "Assembly_BOM_Item" else "yes"
        blk = (
            f'\t(symbol\n'
            f'\t\t(lib_id "charm:{sym_name}")\n'
            f'\t\t(at {x:.3f} {y:.3f} {rot})\n'
            f'\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom {in_bom_flag})\n'
            f'\t\t(on_board {on_board_flag})\n'
            f'{dnp_line}'
            f'\t\t(uuid "{suuid}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x + 2.54:.2f} {y - 2.54:.2f} 0) (effects (font (size 1.143 1.143)) (justify left)))\n'
            f'\t\t(property "Value" "{val}" (at {x + 2.54:.2f} {y + 0.635:.2f} 0) (effects (font (size 1.143 1.143)) (justify left)))\n'
            f'\t\t(property "Footprint" "{fp_val}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'\t\t(property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'{extra_fields}'
            f'{pins_str}'
            f'\t\t(instances\n'
            f'\t\t\t(project "charm"\n'
            f'\t\t\t\t(path "{path_str}"\n'
            f'\t\t\t\t\t(reference "{ref}")\n'
            f'\t\t\t\t\t(unit 1)\n'
            f'\t\t\t\t)\n'
            f'\t\t\t)\n'
            f'\t\t)\n'
            f'\t)\n'
        )
        self.items.append(blk)
        return {"sym": sym_name, "ref": ref, "x": x, "y": y, "rot": rot}

    def add_pwr(self, net_name, x, y, rot=0):
        x, y = round(x, 3), round(y, 3)
        self.used_syms.add(net_name)
        ref = f"#FLG{self.page_num}{self.pwr_idx:03d}" if net_name == "PWR_FLAG" else f"#PWR{self.page_num}{self.pwr_idx:03d}"
        self.pwr_idx += 1
        suuid = uid(f"{self.filename}:{ref}:{x}:{y}")
        path_str = f"/{ROOT_UUID}" if self.page_num == "1" else f"/{ROOT_UUID}/{self.uuid}"
        blk = (
            f'\t(symbol\n'
            f'\t\t(lib_id "charm:{net_name}")\n'
            f'\t\t(at {x:.3f} {y:.3f} {rot})\n'
            f'\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom yes)\n'
            f'\t\t(on_board yes)\n'
            f'\t\t(uuid "{suuid}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'\t\t(property "Value" "{net_name}" (at {x:.2f} {y + (2.54 if net_name == "GND" else -2.54):.2f} 0) (effects (font (size 1.016 1.016))))\n'
            f'\t\t(property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'\t\t(property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n'
            f'\t\t(pin "1" (uuid "{uid(suuid + ":1")}"))\n'
            f'\t\t(instances\n'
            f'\t\t\t(project "charm"\n'
            f'\t\t\t\t(path "{path_str}"\n'
            f'\t\t\t\t\t(reference "{ref}")\n'
            f'\t\t\t\t\t(unit 1)\n'
            f'\t\t\t\t)\n'
            f'\t\t\t)\n'
            f'\t\t)\n'
            f'\t)\n'
        )
        self.items.append(blk)

    def wire(self, x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        wuuid = uid(f"w:{self.filename}:{len(self.items)}:{x1}:{y1}:{x2}:{y2}")
        self.items.append(
            f'\t(wire (pts (xy {x1:.3f} {y1:.3f}) (xy {x2:.3f} {y2:.3f}))\n'
            f'\t\t(stroke (width 0) (type default))\n'
            f'\t\t(uuid "{wuuid}")\n\t)\n'
        )

    def g_label(self, text, x, y, ang=0, shape="bidirectional"):
        luuid = uid(f"gl:{self.filename}:{len(self.items)}:{text}:{x}:{y}")
        self.items.append(
            f'\t(global_label "{text}" (shape {shape}) (at {x:.3f} {y:.3f} {ang})\n'
            f'\t\t(effects (font (size 1.016 1.016)) (justify {"right" if ang == 180 else "left"}))\n'
            f'\t\t(uuid "{luuid}")\n'
            f'\t\t(property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {x:.3f} {y:.3f} 0) (effects (font (size 1.016 1.016)) (hide yes)))\n\t)\n'
        )

    def nc(self, x, y):
        nuuid = uid(f"nc:{self.filename}:{len(self.items)}:{x}:{y}")
        self.items.append(f'\t(no_connect (at {x:.3f} {y:.3f}) (uuid "{nuuid}"))\n')

    def note(self, text, x, y):
        x, y = snap(x), snap(y)
        tuuid = uid(f"txt:{self.filename}:{len(self.items)}:{x}:{y}")
        self.items.append(
            f'\t(text "{esc(text)}" (exclude_from_sim no) (at {x:.2f} {y:.2f} 0)\n'
            f'\t\t(effects (font (size 1.524 1.524)) (justify left))\n\t\t(uuid "{tuuid}")\n\t)\n'
        )

    def pin_net(self, comp, pin_key, net, stub=5.08, by="num"):
        wx, wy, pang, _ = self._pin_world(comp["sym"], comp["x"], comp["y"], comp["rot"], pin_key, by=by)
        # Note: KiCad pin angle points INTO the symbol body from the connection end!
        # Wait: pin (at -12.7 0 0) is on LEFT of symbol pointing RIGHT (0 deg), so outward away from body is 180 deg!
        out_ang = (pang + 180) % 360
        rad = math.radians(out_ang)
        ex = round(wx + stub * math.cos(rad), 3)
        ey = round(wy - stub * math.sin(rad), 3)
        if net == "NC":
            self.nc(wx, wy)
            return
        self.wire(wx, wy, ex, ey)
        if net in {"GND", "+VBUS", "+VBAT", "+VSYS", "+3V3", "+3V3_REG", "+1V8", "+2V8", "+1V5",
                   "+3V3_DISP", "+3V3_AUDIO", "+3V3_CAM", "+1V8_CAM", "+2V8_CAM", "+1V5_CAM",
                   "+3V3_SENS", "+3V3_CELL", "+1V8_CELL", "+3V3_GNSS"}:
            # Orient power symbol vertically: GND points down (rot 0), rails point up (rot 0)
            self.add_pwr(net, ex, ey, rot=0)
        else:
            lang = 180 if abs(math.cos(rad) + 1) < 0.2 else (0 if abs(math.cos(rad) - 1) < 0.2 else 0)
            self.g_label(net, ex, ey, ang=lang)

    def bind_all(self, comp, net_map, default_nc=True):
        """Bind every pin on comp by pin number; remaining pins get NC (or GND if name starts with GND/VSS)."""
        for p in self.lib[comp["sym"]]["pins"]:
            num = p["num"]
            if num in net_map:
                self.pin_net(comp, num, net_map[num])
            elif default_nc:
                self.pin_net(comp, num, "NC")

    def place_two_pin_horiz(self, sym, ref, val, x, y, net1, net2, fp, lcsc="", mpn="", mfr="", dnp=False):
        # rot=90 puts pin1 on LEFT (x-3.81, y), pin2 on RIGHT (x+3.81, y)
        c = self.add_sym(sym, ref, val, x, y, rot=90, fp=fp, lcsc=lcsc, mpn=mpn, mfr=mfr, dnp=dnp)
        self.pin_net(c, "1", net1, stub=2.54)
        self.pin_net(c, "2", net2, stub=2.54)
        return c

    def place_two_pin_vert(self, sym, ref, val, x, y, net_top, net_bot, fp, lcsc="", mpn="", mfr="", dnp=False):
        # rot=0 puts pin1 at TOP (x, y-3.81), pin2 at BOTTOM (x, y+3.81)
        c = self.add_sym(sym, ref, val, x, y, rot=0, fp=fp, lcsc=lcsc, mpn=mpn, mfr=mfr, dnp=dnp)
        self.pin_net(c, "1", net_top, stub=2.54)
        self.pin_net(c, "2", net_bot, stub=2.54)
        return c

    def render(self, child_sheets=()):
        lib_syms = "\n".join(self.lib[s]["block"] for s in sorted(self.used_syms))
        sheets_str = ""
        for idx, (ch_name, ch_file, ch_uuid, sx, sy) in enumerate(child_sheets, start=2):
            sx, sy = snap(sx), snap(sy)
            sheets_str += (
                f'\t(sheet (at {sx:.2f} {sy:.2f}) (size 50.80 25.40)\n'
                f'\t\t(fields_autoplaced yes)\n'
                f'\t\t(stroke (width 0.1524) (type solid))\n'
                f'\t\t(fill (color 0 0 0 0.0000))\n'
                f'\t\t(uuid "{ch_uuid}")\n'
                f'\t\t(property "Sheetname" "{ch_name}" (at {sx:.2f} {sy - 1.5:.2f} 0) (effects (font (size 1.524 1.524)) (justify left bottom)))\n'
                f'\t\t(property "Sheetfile" "{ch_file}" (at {sx:.2f} {sy + 27.5:.2f} 0) (effects (font (size 1.27 1.27)) (justify left top)))\n'
                f'\t\t(instances (project "charm" (path "/{ROOT_UUID}" (page "{idx}"))))\n'
                f'\t)\n'
            )
        # Clean sheet_instances block
        if self.page_num == "1":
            si = '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n'
        else:
            si = ""
        return (
            f'(kicad_sch\n'
            f'\t(version 20250114)\n'
            f'\t(generator "charm_gen_sch")\n'
            f'\t(generator_version "10.0")\n'
            f'\t(uuid "{self.uuid}")\n'
            f'\t(paper "A3")\n'
            f'\t(title_block\n'
            f'\t\t(title "{self.title}")\n'
            f'\t\t(date "2026-12-19")\n'
            f'\t\t(rev "v6-RevA.1")\n'
            f'\t\t(company "Charm Hardware — 37.60x55.00x15.80mm Stacked Rev A.1 + G1 (8L 1.00mm JLC08101H-3313, NFC Removed)")\n'
            f'\t)\n'
            f'\t(lib_symbols\n{lib_syms}\t)\n'
            + "".join(self.items)
            + sheets_str
            + si
            + '\t(embedded_fonts no)\n)\n'
        )


def gen_project():
    pro = {
        "board": {
            "3dviewports": [],
            "design_settings": {
                "defaults": {
                    "board_outline_line_width": 0.05,
                    "copper_line_width": 0.15,
                    "courtyard_line_width": 0.05,
                    "silk_line_width": 0.15,
                    "silk_text_size_h": 0.8,
                    "silk_text_size_v": 0.8,
                    "silk_text_thickness": 0.15,
                    "zones": {"min_clearance": 0.2},
                },
                "diff_pair_dimensions": [{"gap": 0.127, "via_gap": 0.25, "width": 0.14}],
                "drc_exclusions": [],
                "rules": {
                    "min_clearance": 0.09,
                    "min_copper_edge_clearance": 0.25,
                    "min_hole_clearance": 0.254,
                    "min_hole_to_hole": 0.254,
                    "min_microvia_diameter": 0.2,
                    "min_microvia_drill": 0.1,
                    "min_silk_clearance": 0.0,
                    "min_text_height": 0.6,
                    "min_text_thickness": 0.1,
                    "min_through_hole_diameter": 0.15,
                    "min_track_width": 0.09,
                    "min_via_annular_width": 0.075,
                    "min_via_diameter": 0.3,
                    "use_height_for_length_calcs": True,
                },
                "track_widths": [0.0, 0.09, 0.127, 0.15, 0.25, 0.35, 0.5],
                "via_dimensions": [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.4, "drill": 0.2}, {"diameter": 0.5, "drill": 0.3}],
                "zones_allow_external_fillets": False,
            },
            "layer_presets": [],
            "viewports": [],
        },
        "meta": {"filename": "charm.kicad_pro", "version": 3},
        "net_settings": {
            "classes": [
                {"bus_width": 12, "clearance": 0.1, "diff_pair_gap": 0.127, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.2, "microvia_drill": 0.1, "name": "Default", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2147483647, "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.127, "via_diameter": 0.4, "via_drill": 0.2, "wire_width": 6},
                {"bus_width": 12, "clearance": 0.105, "diff_pair_gap": 0.127, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.2, "microvia_drill": 0.1, "name": "PWR", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 1, "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.35, "via_diameter": 0.45, "via_drill": 0.2, "wire_width": 6},
                {"bus_width": 12, "clearance": 0.15, "diff_pair_gap": 0.127, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.2, "microvia_drill": 0.1, "name": "RF_50R", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 2, "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.25, "via_diameter": 0.4, "via_drill": 0.2, "wire_width": 6},
                {"bus_width": 12, "clearance": 0.12, "diff_pair_gap": 0.127, "diff_pair_via_gap": 0.25, "diff_pair_width": 0.14, "line_style": 0, "microvia_diameter": 0.2, "microvia_drill": 0.1, "name": "USB_90R", "pcb_color": "rgba(0, 0, 0, 0.000)", "priority": 3, "schematic_color": "rgba(0, 0, 0, 0.000)", "track_width": 0.14, "via_diameter": 0.4, "via_drill": 0.2, "wire_width": 6},
            ],
            "meta": {"version": 4},
            "netclass_assignments": None,
            "netclass_patterns": [
                {"netclass": "PWR", "pattern": "*3V*"},
                {"netclass": "PWR", "pattern": "*VBAT*"},
                {"netclass": "PWR", "pattern": "*VSYS*"},
                {"netclass": "PWR", "pattern": "*VBUS*"},
                {"netclass": "PWR", "pattern": "MODEM_VBAT*"},
                {"netclass": "PWR", "pattern": "MODEM_3V8*"},
                {"netclass": "PWR", "pattern": "GND"},
                {"netclass": "RF_50R", "pattern": "RF_*"},
                {"netclass": "USB_90R", "pattern": "USB_D_*"},
            ],
        },
        "schematic": {
            "legacy_lib_dir": "",
            "legacy_lib_list": [],
            "meta": {"version": 1},
            "ngspice": {"meta": {"version": 0}, "model_evaluator": "", "sim_mode": "0"},
            "text_var_overrides": {},
        },
        "sheets": [],
    }
    pro_path = KICAD_DIR / "charm.kicad_pro"
    if not pro_path.exists():
        pro_path.write_text(json.dumps(pro, indent=2) + "\n")


def main():
    SHEETS_DIR.mkdir(parents=True, exist_ok=True)
    lib = parse_lib()
    gen_project()

    children = [
        ("Power & Battery", "sheets/power_battery.kicad_sch", uid("sheet:power_battery")),
        ("MCU, Storage & I/O Expander", "sheets/mcu_storage.kicad_sch", uid("sheet:mcu_storage")),
        ("Cellular Cat-1 bis & SIM", "sheets/cellular_sim.kicad_sch", uid("sheet:cellular_sim")),
        ("Display, Audio & Haptics", "sheets/display_audio_haptics.kicad_sch", uid("sheet:display_audio_haptics")),
        ("Vision & Sensors", "sheets/vision_sensors.kicad_sch", uid("sheet:vision_sensors")),
        ("Standalone GNSS (G1)", "sheets/gnss.kicad_sch", uid("sheet:gnss")),
    ]

    # =========================================================================
    # SHEET 1: ROOT (charm.kicad_sch)
    # =========================================================================
    s1 = Sheet("Root", "charm.kicad_sch", ROOT_UUID, "Charm v6 1.78in Stacked Rev A.1 + G1 — Root Architecture", "1", lib)
    s1.note("CHARM v6 1.78\" STACKED REV A.1 + G1 (37.60x55.00x15.80mm, 35.10x52.50mm 1.00mm 8L ENIG JLC08101H-3313; NFC dropped per kn-039046)\nSheet 1: System Hierarchy, Off-Board Module/Bench BOM & JLCPCB Global Fiducials (kn-039084 v5)", 25, 25)
    # Root Sheet note & off-board assembly BOM items (PWR_FLAGs live on the originating sheets s2/s5)
    # Assembly-only off-board BOM items (excluded from SMT pick-and-place)
    asm_items = [
        ("DISP1", "DO0180FMST08", "Waveshare/DWO", "ASSEMBLY", "1.78\" 368x448 QSPI AMOLED+2.5D CG (33.60x41.20x2.52mm, AXE634124 -> J4 GY071S034 C49451423 / AXE534127 C6863072)"),
        ("TP1", "FT3168-CST820-CTP", "FocalTech/Hynitron", "ASSEMBLY", "Integrated FT3168 (0x38) / CST820 (0x15) CapTouch (I2C on U25 Ch2, TP_VDD on J4.16/18/20)"),
        ("CAM1", "OV5640-FF-5MP", "OmniVision", "ASSEMBLY", "OV5640-FF 5MP Flush 24P DVP Camera (8.5x8.5x5.10mm; bottom-contact J6 k->25-k; 2.80V DOVDD/AVDD, 1.50V DVDD)"),
        ("BT1", "LP402535-PCM-320mAh", "EEMB", "ASSEMBLY", "EEMB LP402535-PCM 320mAh 3.7V LiPo (4.0x25.0x35.0mm nom / 4.3x25.5x36.0mm max, <=160mOhm, 2.0C, UL1642/IEC62133-2, ACHR-03V-S plug -> J_BT1 BM03B-ACHSS C5118705)"),
        ("RT1", "MF52B103F3950L100", "SURGING", "C5439719", "10kOhm +-1% B=3950K pouch-contact NTC bead Kapton-taped to BT1 south PCM shoulder (J_BT1.2 BQ_TS <-> J_BT1.1 GND; LCSC C5439719)"),
        ("B2", "BW4GFNX39-15B1", "Bat Wireless", "C496569", "Compact Wideband 4G LTE+GNSS FPC 39.6x14.5x0.20mm (824-2700MHz + GNSS L1 VSWR~2.0, B12/B13 fallback) RG1.13 120mm U.FL -> J3 (LCSC C496569)"),
    ]
    for i, (ref, val, mfr, lcsc_code, desc) in enumerate(asm_items):
        s1.add_sym("Assembly_BOM_Item", ref, val, 210, 40 + i * 22, lcsc=lcsc_code, mpn=val, mfr=mfr, bom="Assembly")
    # 5x JLCPCB global optical fiducials (FID1..FID3 F.Cu, FID4 & FID6 B.Cu diagonal 23.5mm baseline; 1.0mm ENIG Cu / 2.0mm mask opening, excluded from BOM/CPL)
    for fi, fref in enumerate(("FID1", "FID2", "FID3", "FID4", "FID6")):
        s1.add_sym("Fiducial_JLC", fref, "Fiducial_1mm", 290 + (fi % 3) * 22, 45 + (fi // 3) * 25, lcsc="FID", mpn="FIDUCIAL_1MM", bom="PCB")

    child_boxes = [(n, f, u, 30 + (i % 2) * 75, 45 + (i // 2) * 45) for i, (n, f, u) in enumerate(children)]

    # =========================================================================
    # SHEET 2: POWER & BATTERY
    # =========================================================================
    s2 = Sheet(children[0][0], children[0][1], children[0][2], "Sheet 2: USB-C, BQ24074 (USB500+CHG_CE+RT1), MAX17048, Dual TPS63020 (+3.17V/+3.83V), Load Switches & Camera LDOs", "2", lib)

    # Power flags for external J1 (+VBUS, GND), post-0R-jumper +3V3 rail, and post-FB2 +3V3_GNSS rail
    for idx, net in enumerate(["GND", "+VBUS", "+3V3", "+3V3_GNSS"]):
        px, py = snap(35.56 + idx * 25.40), snap(25.40)
        s2.add_pwr("PWR_FLAG", px - 5.08, py)
        s2.wire(px - 5.08, py, px, py)
        s2.add_pwr(net, px, py)
    # PWR_FLAG on VSYS_U8 downstream of 2x parallel 0R 0805 jumpers R_ISO2/R_ISO3 (+VSYS -> U8, kn-039084 v5 §1.3/§5/§7)
    s2.add_pwr("PWR_FLAG", snap(254.00), snap(139.70))
    s2.wire(snap(254.00), snap(139.70), snap(259.08), snap(139.70))
    s2.g_label("VSYS_U8", snap(259.08), snap(139.70), ang=0)

    # USB-C (J1.S1 widened to 1.10mm for >=0.25mm slot ring) & VBUS-free ESD_USB1 (TI TPD2E2U06DRLR C1972959, 0.00V VBUS back-feed)
    j1 = s2.add_sym("MC-109-C16-EP16", "J1", "MC-109-C16-EP16", 45, 55, lcsc="C22374573", mpn="MC-109-C16-EP16", mfr="Hanbo")
    s2.bind_all(j1, {
        "A1B12": "GND", "B1A12": "GND", "S1": "GND",
        "A4B9": "+VBUS", "B4A9": "+VBUS",
        "A5": "USB_CC1", "B5": "USB_CC2",
        "A6": "USB_D_P", "B6": "USB_D_P",
        "A7": "USB_D_N", "B7": "USB_D_N",
    })
    s2.place_two_pin_vert("R", "R1", "5.1k", 30, 95, "USB_CC1", "GND", "charm:R_0402_1005Metric", lcsc="C25905", mpn="0402WGF5101TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R2", "5.1k", 45, 95, "USB_CC2", "GND", "charm:R_0402_1005Metric", lcsc="C25905", mpn="0402WGF5101TCE", mfr="UNI-ROYAL")
    esd_cc1 = s2.add_sym("PESD5V0S1BL", "ESD_CC1", "PESD5V0S1BL,315", 30, 118, lcsc="C84374", mpn="PESD5V0S1BL,315", mfr="Nexperia")
    s2.bind_all(esd_cc1, {"1": "USB_CC1", "2": "GND"})
    esd_cc2 = s2.add_sym("PESD5V0S1BL", "ESD_CC2", "PESD5V0S1BL,315", 68, 118, lcsc="C84374", mpn="PESD5V0S1BL,315", mfr="Nexperia")
    s2.bind_all(esd_cc2, {"1": "USB_CC2", "2": "GND"})

    esd_usb = s2.add_sym("TPD2E2U06DRLR", "ESD_USB1", "TPD2E2U06DRLR", 95, 55, lcsc="C1972959", mpn="TPD2E2U06DRLR", mfr="TI")
    s2.bind_all(esd_usb, {"1": "NC", "2": "NC", "3": "USB_D_N", "4": "GND", "5": "USB_D_P"})

    # J_BT1 JST BM03B-ACHSS-GAN-ETF(LF)(SN) 1.20mm 3P 2.0A H=1.40mm SMD header (C5118705: Pin 1=GND, Pin 2=BQ_TS pouch RT1 C5439719, Pin 3=+VBAT)
    j_bt = s2.add_sym("JST_BM03B-ACHSS-GAN-ETF", "J_BT1", "BM03B-ACHSS-GAN-ETF(LF)(SN)", 95, 92, lcsc="C5118705", mpn="BM03B-ACHSS-GAN-ETF(LF)(SN)", mfr="JST", bom="SMT")
    s2.bind_all(j_bt, {"1": "GND", "2": "BQ_TS", "3": "+VBAT", "MP": "GND"})

    # U5 BQ24074RGTR (EN1=+VSYS, EN2=GND -> USB500 + 4.50V VIN-DPM; R4=5.1k C25905 -> 174.5mA typ / 194.7mA max <=0.65C on 300mAh min / <=0.61C on 320mAh nom EEMB LP402535;
    # /CE pin 4 -> CHG_CE on U26.11 P1.1 + R82=100k PD [FW inhibits >=43.0C, resumes <=40.0C]; TS pin 1 -> J_BT1.2 RT1 C5439719, R7 DNP)
    u5 = s2.add_sym("BQ24074RGT", "U5", "BQ24074RGTR", 155, 65, lcsc="C54313", mpn="BQ24074RGTR", mfr="TI")
    s2.bind_all(u5, {
        "13": "+VBUS", "10": "+VSYS", "11": "+VSYS", "2": "+VBAT", "3": "+VBAT",
        "8": "GND", "17": "GND", "4": "CHG_CE", "6": "+VSYS", "5": "GND",
        "12": "BQ_ILIM", "16": "BQ_ISET", "15": "BQ_ITERM", "14": "BQ_TMR", "1": "BQ_TS",
        "9": "CHG_STAT_N", "7": "USB_PGOOD_N",
    })
    s2.place_two_pin_vert("C", "C1", "1uF", 130, 45, "+VBUS", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s2.place_two_pin_vert("C", "C2", "4.7uF", 185, 45, "+VSYS", "GND", "charm:C_0603_1608Metric", lcsc="C19666")
    s2.place_two_pin_vert("C", "C3", "4.7uF", 198, 45, "+VBAT", "GND", "charm:C_0603_1608Metric", lcsc="C19666")
    s2.place_two_pin_vert("R", "R3", "3.4k", 130, 105, "BQ_ILIM", "GND", "charm:R_0402_1005Metric", lcsc="C4940", mpn="0402WGF3401TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R4", "5.1k", 143, 105, "BQ_ISET", "GND", "charm:R_0402_1005Metric", lcsc="C25905", mpn="0402WGF5101TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R5", "2.0k", 156, 105, "BQ_ITERM", "GND", "charm:R_0402_1005Metric", lcsc="C4109", mpn="0402WGF2001TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R6", "51k", 169, 105, "BQ_TMR", "GND", "charm:R_0402_1005Metric", lcsc="C25794", mpn="0402WGF5102TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R7", "10k_NTC_DNP", 182, 105, "BQ_TS", "GND", "charm:R_0402_1005Metric", lcsc="C77131", mpn="NCP15XH103F03RC", mfr="Murata Electronics", dnp=True)
    s2.place_two_pin_vert("R", "R8", "100k", 195, 105, "+3V3", "CHG_STAT_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("R", "R9", "100k", 208, 105, "+3V3", "USB_PGOOD_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("R", "R82", "100k", 221, 105, "CHG_CE", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    # U6 MAX17048G+T10 fuel gauge (I2C0 0x36)
    u6 = s2.add_sym("MAX17048G", "U6", "MAX17048G+T10", 245, 65, lcsc="C2682616", mpn="MAX17048G+T10", mfr="Analog Devices")
    s2.bind_all(u6, {"3": "+VBAT", "2": "+VBAT", "1": "GND", "4": "GND", "9": "GND", "6": "GND", "8": "I2C_SDA", "7": "I2C_SCL", "5": "NC"})
    s2.place_two_pin_vert("C", "C4", "100nF", 225, 45, "+VBAT", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # Day-1 B.Cu-accessible D1.0mm power rail bring-up test pads (excluded from SMT BOM/CPL)
    for tpi, (tpref, tpnet) in enumerate([
        ("TP_GND1", "GND"), ("TP_VBUS1", "+VBUS"), ("TP_VBAT1", "+VBAT"),
        ("TP_VSYS1", "+VSYS"), ("TP_3V3", "+3V3"), ("TP_3V8", "MODEM_VBAT"),
    ]):
        tp = s2.add_sym("Boot_TestPad", tpref, tpnet, 295 + (tpi % 3) * 32, 55 + (tpi // 3) * 28, lcsc="PAD", mpn=tpref, bom="PCB")
        s2.bind_all(tp, {"1": tpnet})

    # U7 TPS63020DSJR (+3V3 always-on rail: R10=1.0M 0.1% C1883577 / R11=187k 0.1% C852576 -> 3.174V nom, [3.137..3.211V] PWM, 3.338V PFM max) + R_ISO1 0R 0603 jumper
    u7 = s2.add_sym("TPS63020DSJR", "U7", "TPS63020DSJR", 55, 165, lcsc="C15483", mpn="TPS63020DSJR", mfr="TI")
    s2.bind_all(u7, {
        "1": "+VSYS", "10": "+VSYS", "11": "+VSYS", "12": "+VSYS", "13": "GND", "2": "GND", "15": "GND",
        "8": "SW1_3V3", "9": "SW1_3V3", "6": "SW2_3V3", "7": "SW2_3V3",
        "4": "+3V3_REG", "5": "+3V3_REG", "3": "FB_3V3", "14": "NC",
    })
    s2.place_two_pin_horiz("L", "L1", "1.5uH", 95, 140, "SW1_3V3", "SW2_3V3", "charm:YSMC0320H-1R5MB_3x3", lcsc="C41405950", mpn="YSMC0320H-1R5MB", mfr="YJYCOIN")
    s2.place_two_pin_vert("C", "C5", "10uF", 25, 160, "+VSYS", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s2.place_two_pin_vert("C", "C6", "10uF", 38, 160, "+VSYS", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s2.place_two_pin_vert("C", "C7", "100nF", 25, 185, "+VSYS", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s2.place_two_pin_vert("C", "C8", "22uF", 105, 165, "+3V3_REG", "GND", "charm:C_0805_2012Metric", lcsc="C45783")
    s2.place_two_pin_vert("C", "C9", "22uF", 118, 165, "+3V3_REG", "GND", "charm:C_0805_2012Metric", lcsc="C45783")
    s2.place_two_pin_vert("C", "C10", "100nF", 131, 165, "+3V3_REG", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s2.place_two_pin_vert("R", "R10", "1.0M_0.1%", 90, 195, "+3V3_REG", "FB_3V3", "charm:R_0402_1005Metric", lcsc="C1883577", mpn="RE0402BRE071ML", mfr="YAGEO")
    s2.place_two_pin_vert("R", "R11", "187k_0.1%", 90, 212, "FB_3V3", "GND", "charm:R_0402_1005Metric", lcsc="C852576", mpn="RT0402BRD07187KL", mfr="YAGEO")
    s2.place_two_pin_vert("C", "C11", "10pF", 104, 195, "+3V3_REG", "FB_3V3", "charm:C_0402_1005Metric", lcsc="C32949", mpn="CL05C100JB5NNNC", mfr="Samsung")
    s2.place_two_pin_horiz("R", "R_ISO1", "0R", 122, 212, "+3V3_REG", "+3V3", "charm:R_0603_1608Metric", lcsc="C21189", mpn="0603WAF0000T5E", mfr="UNI-ROYAL")

    # +VSYS -> R_ISO2||R_ISO3 (2x 0R 0805 C17477, 4A rated / <25mOhm WC; kn-039084 v5 §1.3/§5/§7 2x_parallel_0805_VSYS_U8) -> VSYS_U8 -> U8 TPS63020DSJR (+3.833V, 0mV post-FB drop) -> MODEM_3V8_PRE -> U13 TPS22965DSGR -> CBULK1..5 -> MODEM_VBAT
    s2.place_two_pin_horiz("R", "R_ISO2", "0R", 252, 200, "+VSYS", "VSYS_U8", "charm:R_0805_2012Metric", lcsc="C17477", mpn="0805W8F0000T5E", mfr="UNI-ROYAL")
    s2.place_two_pin_horiz("R", "R_ISO3", "0R", 252, 214, "+VSYS", "VSYS_U8", "charm:R_0805_2012Metric", lcsc="C17477", mpn="0805W8F0000T5E", mfr="UNI-ROYAL")
    u8 = s2.add_sym("TPS63020DSJR", "U8", "TPS63020DSJR", 175, 165, lcsc="C15483", mpn="TPS63020DSJR", mfr="TI")
    s2.bind_all(u8, {
        "1": "VSYS_U8", "10": "VSYS_U8", "11": "VSYS_U8", "12": "MODEM_EN", "13": "GND", "2": "GND", "15": "GND",
        "8": "SW1_3V8", "9": "SW1_3V8", "6": "SW2_3V8", "7": "SW2_3V8",
        "4": "MODEM_3V8_PRE", "5": "MODEM_3V8_PRE", "3": "FB_3V8", "14": "NC",
    })
    s2.place_two_pin_horiz("L", "L2", "1.5uH", 215, 140, "SW1_3V8", "SW2_3V8", "charm:YSMC0320H-1R5MB_3x3", lcsc="C41405950", mpn="YSMC0320H-1R5MB", mfr="YJYCOIN")
    s2.place_two_pin_vert("R", "R14", "100k", 145, 185, "MODEM_EN", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("C", "C12", "10uF", 145, 160, "VSYS_U8", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s2.place_two_pin_vert("C", "C13", "10uF", 158, 160, "VSYS_U8", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s2.place_two_pin_vert("C", "C14", "22uF", 220, 165, "MODEM_3V8_PRE", "GND", "charm:C_0805_2012Metric", lcsc="C45783")
    s2.place_two_pin_vert("C", "C15", "22uF", 233, 165, "MODEM_3V8_PRE", "GND", "charm:C_0805_2012Metric", lcsc="C45783")
    s2.place_two_pin_vert("R", "R12", "1.0M", 210, 195, "MODEM_3V8_PRE", "FB_3V8", "charm:R_0402_1005Metric", lcsc="C26083", mpn="0402WGF1004TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("R", "R13", "150k", 210, 212, "FB_3V8", "GND", "charm:R_0402_1005Metric", lcsc="C25755", mpn="0402WGF1503TCE", mfr="UNI-ROYAL")
    s2.place_two_pin_vert("C", "C16", "10pF", 224, 195, "MODEM_3V8_PRE", "FB_3V8", "charm:C_0402_1005Metric", lcsc="C32949", mpn="CL05C100JB5NNNC", mfr="Samsung")

    # U13 TPS22965DSGR (F-04: VBIAS pin 4 = MODEM_3V8_PRE == VIN = 3.833V per SLVSBJ0 VIN<=VBIAS; C17=10nF -> ~14ms slew, 0uA off-state VBIAS) + 5x 100uF 10V 70mOhm KEMET T520 -> MODEM_VBAT
    u13 = s2.add_sym("TPS22965DSGR", "U13", "TPS22965DSGR", 280, 165, lcsc="C122837", mpn="TPS22965DSGR", mfr="TI")
    s2.bind_all(u13, {"1": "MODEM_3V8_PRE", "2": "MODEM_3V8_PRE", "3": "MODEM_EN", "4": "MODEM_3V8_PRE", "6": "U13_CT", "5": "GND", "9": "GND", "7": "MODEM_VBAT", "8": "MODEM_VBAT"})
    s2.place_two_pin_vert("C", "C17", "10nF", 312, 185, "U13_CT", "GND", "charm:C_0402_1005Metric", lcsc="C15195", mpn="CL05B103KB5NNNC", mfr="Samsung Electro-Mechanics")
    for idx in range(5):
        s2.place_two_pin_vert("C_Polarized", f"CBULK{idx+1}", "100uF_10V", 330 + idx * 14, 165, "MODEM_VBAT", "GND", "charm:CP_EIA-3528-21_Kemet-B", lcsc="C600583", mpn="T520B107M010ATE070", mfr="KEMET")
    s2.place_two_pin_vert("C", "C18", "10uF", 330, 195, "MODEM_VBAT", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s2.place_two_pin_vert("C", "C19", "100nF", 344, 195, "MODEM_VBAT", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # Gated Rails: U24/U18/U28 TI TPS22916CNYFPR (C2655476, 3.2mV/us slow-slew, no-QOD), U21 TLV75728PDBVR (+2V8_CAM), U27 TLV75515PDBVR (+1V5_CAM)
    u24 = s2.add_sym("TPS22916CNYFPR", "U24", "TPS22916CNYFPR", 45, 250, lcsc="C2655476", mpn="TPS22916CNYFPR", mfr="TI")
    s2.bind_all(u24, {"A2": "+3V3", "B2": "DISP_PWR_EN", "B1": "GND", "A1": "+3V3_DISP"})
    s2.place_two_pin_vert("R", "R15", "100k", 25, 255, "DISP_PWR_EN", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("C", "C20", "1uF", 25, 235, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    for ci, (cname, cval, cfp, clcsc) in enumerate([
        ("C21", "10uF", "charm:C_0603_1608Metric", "C96446"),
        ("C22", "10uF", "charm:C_0603_1608Metric", "C96446"),
        ("C23", "100nF", "charm:C_0402_1005Metric", "C307331"),
        ("C24", "100nF", "charm:C_0402_1005Metric", "C307331"),
    ]):
        s2.place_two_pin_vert("C", cname, cval, 72 + ci * 13, 250, "+3V3_DISP", "GND", cfp, lcsc=clcsc)

    u18 = s2.add_sym("TPS22916CNYFPR", "U18", "TPS22916CNYFPR", 145, 250, lcsc="C2655476", mpn="TPS22916CNYFPR", mfr="TI")
    s2.bind_all(u18, {"A2": "+3V3", "B2": "CAM_PWR_EN", "B1": "GND", "A1": "+3V3_CAM"})
    s2.place_two_pin_vert("R", "R16", "100k", 125, 255, "CAM_PWR_EN", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("C", "C25", "1uF", 125, 235, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s2.place_two_pin_vert("C", "C26", "1uF", 172, 250, "+3V3_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C52923")

    # U21 TI TLV75728PDBVR (C2863639, 2.80V +-1% 1A LDO, V_DO<=98mV @ 150mA -> +2V8_CAM AVDD+DOVDD <=3.00V) & U27 TI TLV75515PDBVR (C2867152, 1.50V +-1% 500mA -> +1V5_CAM DVDD via +3V3_CAM)
    u21 = s2.add_sym("TLV75728PDBVR", "U21", "TLV75728PDBVR", 220, 250, lcsc="C2863639", mpn="TLV75728PDBVR", mfr="TI")
    s2.bind_all(u21, {"1": "+3V3", "3": "CAM_PWR_EN", "2": "GND", "4": "NC", "5": "+2V8_CAM"})
    s2.place_two_pin_vert("C", "C27", "1uF", 198, 250, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s2.place_two_pin_vert("C", "C29", "1uF", 242, 250, "+2V8_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C52923")

    u27 = s2.add_sym("TLV75515PDBVR", "U27", "TLV75515PDBVR", 295, 250, lcsc="C2867152", mpn="TLV75515PDBVR", mfr="TI")
    s2.bind_all(u27, {"1": "+3V3_CAM", "3": "CAM_PWR_EN", "2": "GND", "4": "NC", "5": "+1V5_CAM"})
    s2.place_two_pin_vert("C", "C28", "1uF", 273, 250, "+3V3_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s2.place_two_pin_vert("C", "C30", "1uF", 317, 250, "+1V5_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C52923")

    # U28 TI TPS22916CNYFPR (C2655476, +3V3_GNSS slow-slew no-QOD switch) + FB2 BLM15AG121SN1D (C85812) LC ripple filter (P2-8)
    u28 = s2.add_sym("TPS22916CNYFPR", "U28", "TPS22916CNYFPR", 365, 250, lcsc="C2655476", mpn="TPS22916CNYFPR", mfr="TI")
    s2.bind_all(u28, {"A2": "+3V3", "B2": "GNSS_PWR_EN", "B1": "GND", "A1": "+3V3_GNSS_SW"})
    s2.place_two_pin_horiz("L", "FB2", "120R@100MHz", 385, 235, "+3V3_GNSS_SW", "+3V3_GNSS", "charm:L_0402_1005Metric", lcsc="C85812", mpn="BLM15AG121SN1D", mfr="Murata")
    s2.place_two_pin_vert("R", "R64", "100k", 345, 255, "GNSS_PWR_EN", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s2.place_two_pin_vert("C", "C72", "1uF", 345, 235, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s2.place_two_pin_vert("C", "C73", "1uF", 398, 255, "+3V3_GNSS", "GND", "charm:C_0402_1005Metric", lcsc="C52923")

    # =========================================================================
    # SHEET 3: MCU (ESP32-S3FN8 + U_PSRAM + Y1), eMMC, DUAL PCA9535, U25 MUX, ANT2, SWITCHES
    # =========================================================================
    s3 = Sheet(children[1][0], children[1][1], children[1][2], "Sheet 3: ESP32-S3FN8 + APS6404L PSRAM + Y1, 32GB eMMC, Dual PCA9535, TCA9548A, ANT2 & Switches", "3", lib)
    u1 = s3.add_sym("ESP32-S3FN8", "U1", "ESP32-S3FN8", 95, 130, lcsc="C2913196", mpn="ESP32-S3FN8", mfr="Espressif")
    s3.bind_all(u1, {
        "1": "RF_2G4_MCU",
        "2": "+3V3", "3": "+3V3", "20": "+3V3", "46": "+3V3", "55": "+3V3", "56": "+3V3",
        "57": "GND",
        "4": "CHIP_PU",
        "5": "BOOT_PAD", "6": "SW4_PWR_N", "7": "GNSS_MCU_RXD", "8": "CAM_D0",
        "9": "OLED_D0", "10": "OLED_D1", "11": "OLED_D2", "12": "OLED_D3", "13": "OLED_CS_N", "14": "OLED_SCLK_SRC",
        "15": "CAM_D1", "16": "EXP_INT_N", "17": "CAM_D2", "18": "IMU_INT1",
        "19": "I2C_SCL", "21": "I2C_SDA",
        "22": "MODEM_TX", "23": "MODEM_RX", "24": "GNSS_MCU_TXD",
        "25": "USB_D_N", "26": "USB_D_P",
        "27": "EMMC_CLK_SRC", "28": "PSRAM_CS_N", "29": "U1_VDD_SPI",
        "30": "SPI_HD", "31": "SPI_WP", "32": "NC", "33": "SPI_CLK", "34": "SPI_Q", "35": "SPI_D",
        "36": "CAM_XCLK_SRC", "37": "CAM_PCLK",
        "38": "CAM_D3", "39": "CAM_D4", "40": "CAM_D5", "41": "CAM_D6", "42": "CAM_VSYNC",
        "43": "EMMC_CMD", "44": "EMMC_D0",
        "45": "I2S_BCLK_SRC", "47": "I2S_WS", "48": "I2S_DIN", "49": "I2S_DOUT",
        "50": "CAM_HREF", "51": "STRAP_GPIO45", "52": "CAM_D7",
        "53": "XTAL_N", "54": "XTAL_P",
    })
    # Series clock damping resistors placed <=2.0mm from U1 source driver pins (P1-DIG-02/06; kn-039084 v5 §5)
    s3.place_two_pin_horiz("R", "R_DAMP1", "47R", 35, 175, "CAM_XCLK_SRC", "CAM_XCLK_MCU", "charm:R_0402_1005Metric", lcsc="C25118", mpn="0402WGF470JTCE", mfr="UNI-ROYAL")
    s3.place_two_pin_horiz("R", "R_DAMP2", "33R", 35, 188, "OLED_SCLK_SRC", "OLED_SCLK", "charm:R_0402_1005Metric", lcsc="C25105", mpn="0402WGF330JTCE", mfr="UNI-ROYAL")
    s3.place_two_pin_horiz("R", "R_DAMP3", "33R", 35, 201, "EMMC_CLK_SRC", "EMMC_CLK", "charm:R_0402_1005Metric", lcsc="C25105", mpn="0402WGF330JTCE", mfr="UNI-ROYAL")
    s3.place_two_pin_horiz("R", "R_DAMP4", "33R", 35, 214, "I2S_BCLK_SRC", "I2S_BCLK", "charm:R_0402_1005Metric", lcsc="C25105", mpn="0402WGF330JTCE", mfr="UNI-ROYAL")

    # Y1 40MHz +-10ppm/+-10ppm Crystal (SST S201640M9PF10PPM C7420784, CL=9pF) + 24nH XTAL_P filter + 2x 12pF C0G load caps
    s3.place_two_pin_horiz("L", "XTAL_L1", "24nH", 130, 110, "XTAL_P", "XTAL_P_FLT", "charm:L_0402_1005Metric", lcsc="C74301", mpn="SDCL1005C24NJTDF", mfr="Sunlord")
    y1 = s3.add_sym("Crystal_GND24", "Y1", "S201640M9PF10PPM", 152, 125, fp="charm:Crystal_SMD_2016-4Pin_2.0x1.6mm", lcsc="C7420784", mpn="S201640M9PF10PPM", mfr="SST")
    s3.bind_all(y1, {"1": "XTAL_N", "3": "XTAL_P_FLT", "2": "GND", "4": "GND"})
    s3.place_two_pin_vert("C", "C68", "12pF", 135, 145, "XTAL_N", "GND", "charm:C_0402_1005Metric", lcsc="C1547")
    s3.place_two_pin_vert("C", "C69", "12pF", 168, 145, "XTAL_P_FLT", "GND", "charm:C_0402_1005Metric", lcsc="C1547")

    # U_PSRAM1 APS6404L-3SQR-ZR (8MB Quad SPI PSRAM, 0.20x1.60mm paddle keepout, CONFIG_SPIRAM_XIP_FROM_PSRAM=n) + R_ISO4 DNP 0R +3V3->U1_VDD_SPI bypass (P1-DIG-04)
    u_psram = s3.add_sym("APS6404L-3SQR-ZR", "U_PSRAM1", "APS6404L-3SQR-ZR", 145, 185, lcsc="C3040877", mpn="APS6404L-3SQR-ZR", mfr="AP Memory")
    s3.bind_all(u_psram, {
        "1": "PSRAM_CS_N", "2": "SPI_Q", "3": "SPI_WP", "4": "GND",
        "5": "SPI_D", "6": "SPI_CLK", "7": "SPI_HD", "8": "U1_VDD_SPI",
    })
    s3.place_two_pin_vert("C", "C70", "100nF", 172, 185, "U1_VDD_SPI", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s3.place_two_pin_vert("R", "R55", "10k", 122, 185, "U1_VDD_SPI", "PSRAM_CS_N", "charm:R_0402_1005Metric", lcsc="C25744")
    s3.place_two_pin_vert("R", "R_ISO4", "0R_DNP", 145, 215, "+3V3", "U1_VDD_SPI", "charm:R_0402_1005Metric", lcsc="C17168", mpn="0402WGF0000TCE", mfr="UNI-ROYAL", dnp=True)

    # ESP32-S3 decoupling (incl. C94 10nF HF bypass at VDDA pins 55/56), CHIP_PU RC, pull-ups, ANT2 2.4GHz W3008 + pi-match
    for idx, (cn, cv, cfp, clc) in enumerate([
        ("C32", "10uF", "charm:C_0603_1608Metric", "C96446"),
        ("C33", "100nF", "charm:C_0402_1005Metric", "C307331"),
        ("C34", "100nF", "charm:C_0402_1005Metric", "C307331"),
        ("C35", "100nF", "charm:C_0402_1005Metric", "C307331"),
        ("C36", "100nF", "charm:C_0402_1005Metric", "C307331"),
        ("C94", "10nF", "charm:C_0402_1005Metric", "C15195"),
    ]):
        s3.place_two_pin_vert("C", cn, cv, 155 + idx * 11, 35, "+3V3", "GND", cfp, lcsc=clc)
    s3.place_two_pin_vert("C", "C37", "1uF", 225, 35, "U1_VDD_SPI", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s3.place_two_pin_vert("R", "R19", "10k", 30, 45, "+3V3", "CHIP_PU", "charm:R_0402_1005Metric", lcsc="C25744")
    s3.place_two_pin_vert("C", "C38", "1uF", 30, 62, "CHIP_PU", "GND", "charm:C_0402_1005Metric", lcsc="C52923")

    # 2.4GHz RF chain (kn-039084 v5 §3.1):
    #   (1) Lumped ESP32-S3 LNA_IN (35+j0R -> 50R) CLC harmonic filter at U1.1: C39 (1.8pF C1553) - L3 (2.4nH C22727) - C40 (1.8pF C1553) -> RF_2G4_50R (50R CPWG)
    #   (2) Dedicated ANT2 VNA-tuning pi at W3008 feed (default unmatched per W3008 p.2): C100 (1.5pF_DNP C1552) - R85 (0R C17168 Basic) - C101 (1.5pF_DNP C1552) -> RF_2G4_ANT -> ANT2.1 (W3008 C581402, 3-pad)
    s3.place_two_pin_vert("C", "C39", "1.8pF", 12, 108, "RF_2G4_MCU", "GND", "charm:C_0402_1005Metric", lcsc="C1553")
    s3.place_two_pin_horiz("L", "L3", "2.4nH", 22, 98, "RF_2G4_MCU", "RF_2G4_50R", "charm:L_0402_1005Metric", lcsc="C22727")
    s3.place_two_pin_vert("C", "C40", "1.8pF", 32, 108, "RF_2G4_50R", "GND", "charm:C_0402_1005Metric", lcsc="C1553")
    s3.place_two_pin_vert("C", "C100", "1.5pF_DNP", 42, 108, "RF_2G4_50R", "GND", "charm:C_0402_1005Metric", lcsc="C1552", mpn="0402CG1R5C500NT", mfr="FH", dnp=True)
    s3.place_two_pin_horiz("R", "R85", "0R", 52, 98, "RF_2G4_50R", "RF_2G4_ANT", "charm:R_0402_1005Metric", lcsc="C17168", mpn="0402WGF0000TCE", mfr="UNI-ROYAL")
    s3.place_two_pin_vert("C", "C101", "1.5pF_DNP", 62, 108, "RF_2G4_ANT", "GND", "charm:C_0402_1005Metric", lcsc="C1552", mpn="0402CG1R5C500NT", mfr="FH", dnp=True)
    ant2 = s3.add_sym("PulseLarsen_W3008", "ANT2", "W3008", 22, 138, lcsc="C581402", mpn="W3008", mfr="PulseLarsen")
    s3.bind_all(ant2, {"1": "RF_2G4_ANT", "2": "GND", "3": "GND"})

    # Day-1 B.Cu-accessible D1.0mm MCU & UART bring-up test pads (TP_BOOT1 moved off F.Cu under DISP1 -> B.Cu; excluded from SMT BOM/CPL)
    for tpi, (tpref, tpnet) in enumerate([
        ("TP_BOOT1", "BOOT_PAD"), ("TP_EN1", "CHIP_PU"), ("TP_GND2", "GND"),
        ("TP_U0TX1", "I2S_DOUT"), ("TP_U0RX1", "CAM_HREF"),
        ("TP_MODEM_TX1", "MODEM_TX"), ("TP_MODEM_RX1", "MODEM_RX"),
    ]):
        tp = s3.add_sym("Boot_TestPad", tpref, tpnet, 290 + (tpi % 3) * 32, 240 + (tpi // 3) * 14, lcsc="PAD", mpn=tpref, bom="PCB")
        s3.bind_all(tp, {"1": tpnet})

    # GPIO pull-ups / pull-downs / root I2C0 3.6k pull-ups (R28/R29 C25891: t_r=248ns < 300ns @ 400kHz, I_OL=0.88mA < 3mA)
    pu_nets = [
        ("R20", "10k", "BOOT_PAD"), ("R21", "10k", "SW1_TALK_N"), ("R22", "10k", "SW2_SNAP_N"),
        ("R23", "10k", "SW4_PWR_N"), ("R24", "10k", "OLED_CS_N"),
        ("R26", "10k", "EXP_INT_N"), ("R28", "3.6k", "I2C_SCL"),
        ("R29", "3.6k", "I2C_SDA"), ("R30", "10k", "EMMC_CMD"), ("R31", "10k", "EMMC_D0"),
        ("R32", "10k", "EMMC_RSTN"),
    ]
    for i, (rn, rv, net) in enumerate(pu_nets):
        # F-06: R24 (OLED_CS_N) pulls up to gated +3V3_DISP (0uA sleep leakage into SH8601 when DISP_PWR_EN=0)
        pu_rail = "+3V3_DISP" if rn == "R24" else "+3V3"
        s3.place_two_pin_vert("R", rn, rv, 180 + (i % 7) * 14, 60 + (i // 7) * 24, pu_rail, net, "charm:R_0402_1005Metric", lcsc="C25744" if rv == "10k" else "C25891")
    # Boot strapping pull-downs: GPIO45 (STRAP_GPIO45, VDD_SPI=3.3V) & GPIO46 (CAM_D7, Boot=0)
    s3.place_two_pin_vert("R", "R56", "10k", 278, 60, "STRAP_GPIO45", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    s3.place_two_pin_vert("R", "R57", "10k", 291, 60, "CAM_D7", "GND", "charm:R_0402_1005Metric", lcsc="C25744")

    # U_EMMC1 Samsung 32GB eMMC (1-bit SDMMC @ 3.3V)
    u_emmc = s3.add_sym("KLMBG2JETD-B041", "U_EMMC1", "KLMBG2JETD-B041", 215, 145, lcsc="C2803245", mpn="KLMBG2JETD-B041", mfr="Samsung")
    emmc_map = {"M6": "EMMC_CLK", "M5": "EMMC_CMD", "A3": "EMMC_D0", "K5": "EMMC_RSTN", "C2": "EMMC_VDDI"}
    for p in ["C6", "M4", "N4", "P3", "P5", "E6", "F5", "J10", "K9"]:
        emmc_map[p] = "+3V3"
    for p in ["A6", "C4", "E7", "G5", "H10", "J5", "K8", "N2", "N5", "P4", "P6"]:
        emmc_map[p] = "GND"
    s3.bind_all(u_emmc, emmc_map)
    s3.place_two_pin_vert("C", "C41", "1uF", 180, 190, "EMMC_VDDI", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s3.place_two_pin_vert("C", "C42", "4.7uF", 194, 190, "+3V3", "GND", "charm:C_0603_1608Metric", lcsc="C19666")
    s3.place_two_pin_vert("C", "C43", "100nF", 208, 190, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # U15 PCA9535AHF,128 (I2C 0x20, A2=A1=A0=0, INT# -> EXP_INT_N)
    u15 = s3.add_sym("PCA9535AHF", "U15", "PCA9535AHF,128", 305, 85, lcsc="C2669654", mpn="PCA9535AHF,128", mfr="NXP")
    s3.bind_all(u15, {
        "21": "+3V3", "9": "GND", "25": "GND", "18": "GND", "23": "GND", "24": "GND",
        "19": "I2C_SCL", "20": "I2C_SDA", "22": "EXP_INT_N",
        "1": "LCD_RST_N", "2": "TP_RST_N", "3": "CAM_PWR_EN", "4": "CHG_STAT_N",
        "5": "MODEM_EN", "6": "DISP_PWR_EN", "7": "MODEM_RST_CTL", "8": "GNSS_PWR_EN",
        "10": "AMP_SD_N", "11": "GNSS_1PPS", "12": "LCD_TE", "13": "TP_INT_N",
        "14": "SW3_LOCK_N", "15": "SW3_MICOFF_N", "16": "MODEM_RI_N", "17": "MODEM_STATUS",
    })
    s3.place_two_pin_vert("C", "C44", "100nF", 275, 55, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # U26 PCA9535AHF,128 (I2C 0x21, A0=+3V3, A1=A2=0, wired-OR INT# -> EXP_INT_N; P0.3=GNSS_RST_N open-drain Hi-Z, P0.7=USB_PGOOD_N, P1.0=I2C_MUX_RST_N, P1.1=CHG_CE -> U5.4 /CE + R82, P1.2..P1.7 conditioned low)
    u26 = s3.add_sym("PCA9535AHF", "U26", "PCA9535AHF,128", 375, 85, lcsc="C2669654", mpn="PCA9535AHF,128", mfr="NXP")
    s3.bind_all(u26, {
        "21": "+3V3", "9": "GND", "25": "GND", "18": "+3V3", "23": "GND", "24": "GND",
        "19": "I2C_SCL", "20": "I2C_SDA", "22": "EXP_INT_N",
        "1": "SW1_TALK_N", "2": "SW2_SNAP_N", "3": "MODEM_PWRKEY_CTL", "4": "GNSS_RST_N",
        "5": "CAM_PWDN", "6": "CAM_RST_MCU", "7": "RF_SW_GNSS", "8": "USB_PGOOD_N",
        "10": "I2C_MUX_RST_N", "11": "CHG_CE",
        "12": "U26_SPARE_PD", "13": "U26_SPARE_PD", "14": "U26_SPARE_PD",
        "15": "U26_SPARE_PD", "16": "U26_SPARE_PD", "17": "U26_SPARE_PD",
    })
    s3.place_two_pin_vert("C", "C71", "100nF", 345, 55, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s3.place_two_pin_vert("R", "R58", "10k", 345, 110, "CAM_PWDN", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    s3.place_two_pin_vert("R", "R59", "10k", 358, 110, "CAM_RST_N", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    # Condition all gated-domain U15 inputs/resets & U26 spare pins (0 sleep shoot-through, 0 spurious EXP_INT_N wakes)
    s3.place_two_pin_vert("R", "R69", "100k", 275, 130, "GNSS_1PPS", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R70", "100k", 288, 130, "LCD_TE", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R71", "100k", 301, 130, "MODEM_STATUS", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R72", "100k", 314, 130, "+3V3", "MODEM_RI_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R73", "100k", 327, 130, "LCD_RST_N", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R74", "100k", 340, 130, "TP_RST_N", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R75", "100k", 371, 130, "+3V3", "I2C_MUX_RST_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R76", "100k", 384, 130, "U26_SPARE_PD", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    # U25 TCA9548ARGER VQFN-24-EP 0.90mm H (Ch0=U12 0x5A, Ch1=OV5640 SCCB 0x3C, Ch2=TP1 FT3168 0x38 / CST820 0x15; RESET# on U26 P1.0)
    u25 = s3.add_sym("TCA9548ARGER", "U25", "TCA9548ARGER", 305, 195, lcsc="C555456", mpn="TCA9548ARGER", mfr="TI")
    s3.bind_all(u25, {
        "21": "+3V3", "24": "I2C_MUX_RST_N", "9": "GND", "25": "GND", "22": "GND", "23": "GND", "18": "GND",
        "19": "I2C_SCL", "20": "I2C_SDA",
        "1": "I2C_SDA_HAP", "2": "I2C_SCL_HAP",
        "3": "I2C_SDA_CAM", "4": "I2C_SCL_CAM",
        "5": "I2C_SDA_TP",  "6": "I2C_SCL_TP",
    })
    s3.place_two_pin_vert("C", "C45", "100nF", 275, 165, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s3.place_two_pin_vert("R", "R33", "4.7k", 345, 165, "+3V3", "I2C_SDA_HAP", "charm:R_0402_1005Metric", lcsc="C25900")
    s3.place_two_pin_vert("R", "R34", "4.7k", 358, 165, "+3V3", "I2C_SCL_HAP", "charm:R_0402_1005Metric", lcsc="C25900")
    # Ch2 TP1 (FT3168 0x38 / CST820 0x15) pull-ups tied to switched +3V3_DISP (0 sleep back-power; Ch1 OV5640 PUs on Sheet 6 to +2V8_CAM)
    s3.place_two_pin_vert("R", "R35", "4.7k", 345, 200, "+3V3_DISP", "I2C_SDA_TP", "charm:R_0402_1005Metric", lcsc="C25900")
    s3.place_two_pin_vert("R", "R36", "4.7k", 358, 200, "+3V3_DISP", "I2C_SCL_TP", "charm:R_0402_1005Metric", lcsc="C25900")

    # Switches SW1 (TALK), SW2 (SNAP), SW4 (POWER + ESD_SW4 TVS), SW3 (PRIVACY SP3T K3-1311S-F1: Pin 3=COM=GND, 1=LOCK, 2=LIVE, 4=MIC_OFF)
    for idx, (sref, net) in enumerate([("SW1", "SW1_TALK_N"), ("SW2", "SW2_SNAP_N"), ("SW4", "SW4_PWR_N")]):
        sw = s3.add_sym("SW_Tact_Side", sref, "EVQP7C01P", 45 + idx * 45, 240, lcsc="C388883", mpn="EVQP7C01P", mfr="Panasonic")
        s3.bind_all(sw, {"1": net, "2": "GND"})
    esd_sw4 = s3.add_sym("PESD5V0S1BL", "ESD_SW4", "PESD5V0S1BL,315", 135, 262, lcsc="C84374", mpn="PESD5V0S1BL,315", mfr="Nexperia")
    s3.bind_all(esd_sw4, {"1": "SW4_PWR_N", "2": "GND"})

    sw3 = s3.add_sym("SW_SP3T_Slide", "SW3", "K3-1311S-F1", 205, 240, lcsc="C2911497", mpn="K3-1311S-F1", mfr="Korean Hroparts")
    s3.bind_all(sw3, {"1": "SW3_LOCK_N", "2": "MIC_LIVE_N", "3": "GND", "4": "SW3_MICOFF_N", "5": "GND"})
    # 100k Basic pull-ups (C25741): 10x lower impedance for PCA9535AHF V_IH,min, Q1 mic-cut gate margin & contact noise immunity (kn-039084 v5 §5)
    s3.place_two_pin_vert("R", "R37", "100k", 245, 240, "+3V3", "SW3_LOCK_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R38", "100k", 258, 240, "+3V3", "SW3_MICOFF_N", "charm:R_0402_1005Metric", lcsc="C25741")
    s3.place_two_pin_vert("R", "R39", "100k", 271, 240, "+3V3", "MIC_LIVE_N", "charm:R_0402_1005Metric", lcsc="C25741")

    # =========================================================================
    # SHEET 4: CELLULAR CAT-1 BIS (U3 EG800Q-NA), TRANSLATORS, S2 HINGED NANO-SIM (J8), ANT1
    # =========================================================================
    s4 = Sheet(children[2][0], children[2][1], children[2][2], "Sheet 4: Quectel EG800Q-NA, SN74AVC4T774/TXU0102, S2 Hinged Nano-SIM (J8 C720512) + ESD & J3 U.FL", "4", lib)
    u3 = s4.add_sym("EG800Q-NA", "U3", "EG800QNALC-N03-SNNSA", 115, 145, lcsc="C20068931", mpn="EG800QNALC-N03-SNNSA", mfr="Quectel")
    eg_map = {
        "42": "MODEM_VBAT", "43": "MODEM_VBAT", "24": "+1V8_CELL",
        "7": "EG_PWRKEY_N", "15": "EG_RESET_N",
        "25": "EG_STATUS", "16": "NC", "83": "NC",
        "18": "EG_UART_TX", "17": "EG_UART_RX", "23": "NC", "22": "NC",
        "20": "EG_RI_N", "19": "NC", "21": "NC", "82": "NC",
        "35": "RF_LTE_MODEM",
        "14": "USIM_VDD", "11": "USIM_DATA", "13": "USIM_CLK", "12": "USIM_RST", "79": "USIM_DET",
        "59": "NC", "60": "NC", "61": "NC",
    }
    for g in [1, 10, 27, 34, 36, 37, 40, 41, 45, 46, 47, 48, 70, 71, 72, 73, 88, 89, 90, 91, 92, 93, 94, 95]:
        eg_map[str(g)] = "GND"
    s4.bind_all(u3, eg_map)

    s4.place_two_pin_vert("C", "C46", "100nF", 40, 60, "MODEM_VBAT", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s4.place_two_pin_vert("C", "C47", "100nF", 53, 60, "MODEM_VBAT", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s4.place_two_pin_vert("C", "C48", "1uF", 66, 60, "+1V8_CELL", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s4.place_two_pin_vert("R", "R40", "100k", 79, 60, "+1V8_CELL", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    # Q3 (PWRKEY), Q4 (RESET_N) 2N7002KN low-side drivers
    q3 = s4.add_sym("2N7002KN", "Q3", "2N7002KN", 45, 110, lcsc="C49009905", mpn="2N7002KN", mfr="Nexperia")
    s4.bind_all(q3, {"1": "MODEM_PWRKEY_CTL", "2": "GND", "3": "EG_PWRKEY_N"})
    s4.place_two_pin_vert("R", "R41", "100k", 25, 115, "MODEM_PWRKEY_CTL", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    q4 = s4.add_sym("2N7002KN", "Q4", "2N7002KN", 45, 150, lcsc="C49009905", mpn="2N7002KN", mfr="Nexperia")
    s4.bind_all(q4, {"1": "MODEM_RST_CTL", "2": "GND", "3": "EG_RESET_N"})
    s4.place_two_pin_vert("R", "R42", "100k", 25, 155, "MODEM_RST_CTL", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    # U17 SN74AVC4T774RSVR UQFN-16 (0.55mm H on F.Cu; 2-wire UART1 translator 1.8V <-> 3.3V; unused Ch3/Ch4 inputs tied to GND)
    u17 = s4.add_sym("SN74AVC4T774RSVR", "U17", "SN74AVC4T774RSVR", 215, 70, lcsc="C779392", mpn="SN74AVC4T774RSVR", mfr="TI")
    s4.bind_all(u17, {
        "14": "+1V8_CELL", "13": "+3V3", "8": "GND", "7": "GND",
        "15": "+1V8_CELL", "1": "EG_UART_TX", "12": "MODEM_RX",
        "16": "GND", "11": "MODEM_TX", "2": "EG_UART_RX",
        "5": "+1V8_CELL", "3": "GND", "10": "NC",
        "6": "+1V8_CELL", "4": "GND", "9": "NC",
    })
    s4.place_two_pin_vert("C", "C49", "100nF", 180, 45, "+1V8_CELL", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s4.place_two_pin_vert("C", "C50", "100nF", 245, 45, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    # R84 weak 100k PU holds MODEM_RX (U1.23) idle-HIGH when U17 is in I_off (+1V8_CELL=0V; P2-DIG-13)
    s4.place_two_pin_vert("R", "R84", "100k", 258, 45, "+3V3", "MODEM_RX", "charm:R_0402_1005Metric", lcsc="C25741")

    # U23 TXU0102DCUR (2-bit RI_N & STATUS 1.8V -> 3.3V) + R83 DNP 100k PU option on U3.25 EG_STATUS (P2-DIG-13)
    u23 = s4.add_sym("TXU0102DCUR", "U23", "TXU0102DCUR", 215, 130, lcsc="C5217871", mpn="TXU0102DCUR", mfr="TI")
    s4.bind_all(u23, {
        "3": "+1V8_CELL", "7": "+3V3", "2": "GND", "6": "+1V8_CELL",
        "5": "EG_RI_N", "4": "EG_STATUS",
        "8": "MODEM_RI_N", "1": "MODEM_STATUS",
    })
    s4.place_two_pin_vert("R", "R83", "100k_DNP", 180, 145, "+1V8_CELL", "EG_STATUS", "charm:R_0402_1005Metric", lcsc="C25741", dnp=True)

    # J8 S2 Hinged 4FF Nano-SIM (XUNPU SMN-305-ARP7 C720512 on B.Cu; WITH CARD: SW->C5 GND active-LOW, AT+QSIMDET=1,0) + ESDALC6V1W5 (7.5pF)
    esd_sim = s4.add_sym("ESDALC6V1W5", "ESD_SIM1", "ESDALC6V1W5", 295, 120, lcsc="C703691", mpn="ESDALC6V1W5", mfr="STMicroelectronics")
    s4.bind_all(esd_sim, {"1": "SIM_DATA_R", "2": "GND", "3": "SIM_CLK_R", "4": "SIM_RST_R", "5": "USIM_VDD"})
    s4.place_two_pin_horiz("R", "R44", "22R", 265, 100, "USIM_DATA", "SIM_DATA_R", "charm:R_0402_1005Metric", lcsc="C25092")
    s4.place_two_pin_horiz("R", "R45", "22R", 265, 112, "USIM_CLK", "SIM_CLK_R", "charm:R_0402_1005Metric", lcsc="C25092")
    s4.place_two_pin_horiz("R", "R46", "22R", 265, 124, "USIM_RST", "SIM_RST_R", "charm:R_0402_1005Metric", lcsc="C25092")
    s4.place_two_pin_vert("R", "R47", "10k", 335, 65, "USIM_VDD", "SIM_DATA_R", "charm:R_0402_1005Metric", lcsc="C25744")
    s4.place_two_pin_vert("C", "C51", "100nF", 348, 65, "USIM_VDD", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s4.place_two_pin_vert("R", "R52", "100k", 361, 65, "+1V8_CELL", "USIM_DET", "charm:R_0402_1005Metric", lcsc="C25741")
    esd_sim2 = s4.add_sym("PESD5V0S1BL", "ESD_SIM2", "PESD5V0S1BL,315", 365, 95, lcsc="C84374", mpn="PESD5V0S1BL,315", mfr="Nexperia")
    s4.bind_all(esd_sim2, {"1": "USIM_DET", "2": "GND"})

    j8 = s4.add_sym("SMN-305-ARP7", "J8", "SMN-305-ARP7", 305, 75, lcsc="C720512", mpn="SMN-305-ARP7", mfr="XUNPU")
    s4.bind_all(j8, {"C1": "USIM_VDD", "C2": "SIM_RST_R", "C3": "SIM_CLK_R", "C5": "GND", "C6": "NC", "C7": "SIM_DATA_R", "SW": "USIM_DET", "GND": "GND"})

    # Populated J3 U.FL shared wideband LTE+GNSS (B2 BW4GFNX39-15B1 39.6x14.5mm, VNA VSWR~2.0 @ 1575MHz) via U31 BGS12P2L6E6327 +38dBm cold-switched SPDT + L5 27nH +-8kV ESD shunt
    s4.place_two_pin_horiz("C", "C52", "100pF", 180, 225, "RF_LTE_MODEM", "RF_LTE_PI1", "charm:C_0402_1005Metric", lcsc="C1546", mpn="0402CG101J500NT", mfr="FH")
    s4.place_two_pin_vert("C", "C53", "1.5pF_DNP", 198, 238, "RF_LTE_PI1", "GND", "charm:C_0402_1005Metric", lcsc="C1552", mpn="0402CG1R5C500NT", mfr="FH", dnp=True)
    s4.place_two_pin_horiz("R", "L4", "0R", 214, 225, "RF_LTE_PI1", "RF_LTE_OUT", "charm:R_0402_1005Metric", lcsc="C17168", mpn="0402WGF0000TCE", mfr="UNI-ROYAL")
    s4.place_two_pin_vert("C", "C54", "1.5pF_DNP", 232, 238, "RF_LTE_OUT", "GND", "charm:C_0402_1005Metric", lcsc="C1552", mpn="0402CG1R5C500NT", mfr="FH", dnp=True)
    u31 = s4.add_sym("BGS12P2L6", "U31", "BGS12P2L6E6327", 272, 225, lcsc="C3312945", mpn="BGS12P2L6E6327", mfr="Infineon")
    s4.bind_all(u31, {
        "3": "RF_LTE_OUT", "1": "RF_GNSS_SW_OUT", "5": "RF_SW_COM",
        "4": "+3V3", "2": "GND", "6": "RF_SW_GNSS",
    })
    s4.place_two_pin_vert("C", "C92", "100pF", 252, 250, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C1546")
    s4.place_two_pin_vert("R", "R68", "10k", 264, 250, "RF_SW_GNSS", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    s4.place_two_pin_vert("C", "C93", "100pF", 276, 250, "RF_SW_GNSS", "GND", "charm:C_0402_1005Metric", lcsc="C1546")
    s4.place_two_pin_horiz("C", "C77", "100pF", 295, 240, "RF_GNSS_SW_OUT", "RF_GNSS_ANT", "charm:C_0402_1005Metric", lcsc="C1546")
    s4.place_two_pin_horiz("C", "C76", "100pF", 300, 220, "RF_SW_COM", "RF_LTE_J3", "charm:C_0402_1005Metric", lcsc="C1546")
    s4.place_two_pin_vert("L", "L5", "27nH", 316, 238, "RF_LTE_J3", "GND", "charm:L_0402_1005Metric", lcsc="C12669", mpn="LQG15HS27NJ02D", mfr="Murata Electronics")
    j3 = s4.add_sym("U_FL_Coax", "J3", "U.FL-R-SMT-1(10)", 335, 220, lcsc="C88373", mpn="U.FL-R-SMT-1(10)", mfr="Hirose", dnp=False)
    s4.bind_all(j3, {"1": "RF_LTE_J3", "2": "GND"})

    # =========================================================================
    # SHEET 5: DISPLAY (J4), AUDIO (U9/SPK1/MK1/Q1), HAPTICS (U12/M1)
    # =========================================================================
    s5 = Sheet(children[3][0], children[3][1], children[3][2], "Sheet 5: 1.78in DO0180FMST08 AMOLED+Touch (J4 C49451423, U25 Ch2), MAX98357A, ICS-43434+Q1 & DRV2605L", "5", lib)
    # J4 Exact DO0180FMST08 34-pin B2B pinout (CHIN-BAN GY071S034 C49451423 / AXE534127 C6863072, 0.77mm/0.80mm H on F.Cu)
    # Verified ws_s3 & ws_rp schematics: Pins 30 & 32 strictly NC; GND only on 3,4,21,27,28,33,35..38
    j4 = s5.add_sym("B2B-34P-0.4", "J4", "GY071S034", 65, 95, lcsc="C49451423", mpn="GY071S034", mfr="CHIN-BAN")
    s5.bind_all(j4, {
        "1": "LCD_RST_N", "2": "LCD_TE", "3": "GND", "4": "GND",
        "5": "OLED_D0", "6": "NC", "7": "OLED_D1", "8": "I2C_SCL_TP",
        "9": "OLED_SCLK", "10": "I2C_SDA_TP", "11": "OLED_CS_N", "12": "TP_INT_N",
        "13": "OLED_D2", "14": "TP_RST_N", "15": "OLED_D3", "16": "+3V3_DISP",
        "17": "OLED_IM1", "18": "+3V3_DISP", "19": "OLED_IM0", "20": "+3V3_DISP",
        "21": "GND", "22": "DSI_PWR_EN_PU", "23": "GND", "24": "+3V3_DISP",
        "25": "GND", "26": "+3V3_DISP", "27": "GND", "28": "GND",
        "29": "GND", "30": "NC", "31": "GND", "32": "NC",
        "33": "GND", "34": "NC",
        "35": "GND", "36": "GND", "37": "GND", "38": "GND",
    })
    s5.place_two_pin_vert("R", "R48", "10k", 110, 115, "+3V3_DISP", "DSI_PWR_EN_PU", "charm:R_0402_1005Metric", lcsc="C25744")
    s5.place_two_pin_vert("R", "R61", "10k", 123, 115, "+3V3_DISP", "TP_INT_N", "charm:R_0402_1005Metric", lcsc="C25744")
    # SH8601A0/CO5300 QSPI strap: IM[2:0]=010 -> J4.17 IM1=1 (R62 10k PU to +3V3_DISP), J4.19 IM0=0 (R63 10k PD to GND)
    s5.place_two_pin_vert("R", "R62", "10k", 136, 115, "+3V3_DISP", "OLED_IM1", "charm:R_0402_1005Metric", lcsc="C25744")
    s5.place_two_pin_vert("R", "R63", "10k", 149, 115, "OLED_IM0", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    s5.place_two_pin_vert("C", "C95", "100nF", 110, 145, "+3V3_DISP", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # U9 MAX98357A + SPK1
    u9 = s5.add_sym("MAX98357A", "U9", "MAX98357AETE+T", 175, 85, lcsc="C910544", mpn="MAX98357AETE+T", mfr="Analog Devices")
    s5.bind_all(u9, {
        "1": "I2S_DOUT", "16": "I2S_BCLK", "14": "I2S_WS",
        "4": "AMP_SD_N", "2": "AMP_GAIN", "7": "+3V3", "8": "+3V3",
        "3": "GND", "11": "GND", "15": "GND", "17": "GND",
        "9": "SPK_P", "10": "SPK_N",
    })
    s5.place_two_pin_vert("R", "R49", "100k", 140, 100, "AMP_SD_N", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s5.place_two_pin_vert("R", "R50", "100k", 140, 120, "+3V3", "AMP_GAIN", "charm:R_0402_1005Metric", lcsc="C25741")
    s5.place_two_pin_vert("C", "C55", "10uF", 160, 50, "+3V3", "GND", "charm:C_0603_1608Metric", lcsc="C96446")
    s5.place_two_pin_vert("C", "C56", "100nF", 173, 50, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    spk1 = s5.add_sym("HDK-150808ZA-8P", "SPK1", "HDK-150808ZA-8P", 225, 85, lcsc="C52164134", mpn="HDK-150808ZA-8P", mfr="Dragonstate", bom="Assembly")
    s5.bind_all(spk1, {"1": "SPK_P", "2": "SPK_N"})

    # MK1 ICS-43434 + Q1 AO3401A privacy mic cut + U32 TXU0102DCUR I_off clock isolator + R77 10k bleed + R51 100k SD PD
    q1 = s5.add_sym("AO3401A", "Q1", "AO3401A", 285, 70, lcsc="C15127", mpn="AO3401A", mfr="Alpha & Omega", bom="SMT (Basic)")
    s5.bind_all(q1, {"1": "MIC_LIVE_N", "2": "+3V3", "3": "+3V3_AUDIO"})
    s5.add_pwr("PWR_FLAG", snap(299.72), snap(35.56))
    s5.wire(snap(299.72), snap(35.56), snap(304.80), snap(35.56))
    s5.add_pwr("+3V3_AUDIO", snap(304.80), snap(35.56))
    s5.place_two_pin_vert("R", "R77", "10k", 302, 65, "+3V3_AUDIO", "GND", "charm:R_0402_1005Metric", lcsc="C25744")
    s5.place_two_pin_vert("C", "C57", "100nF", 315, 65, "+3V3_AUDIO", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    u32 = s5.add_sym("TXU0102DCUR", "U32", "TXU0102DCUR", 305, 145, lcsc="C5217871", mpn="TXU0102DCUR", mfr="TI")
    s5.bind_all(u32, {
        "3": "+3V3", "7": "+3V3_AUDIO", "2": "GND", "6": "+3V3_AUDIO",
        "5": "I2S_BCLK", "4": "I2S_WS",
        "8": "MIC_BCLK_SRC", "1": "MIC_WS",
    })
    s5.place_two_pin_horiz("R", "R_DAMP5", "33R", 345, 125, "MIC_BCLK_SRC", "MIC_BCLK", "charm:R_0402_1005Metric", lcsc="C25105", mpn="0402WGF330JTCE", mfr="UNI-ROYAL")
    s5.place_two_pin_vert("C", "C96", "100nF", 275, 145, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s5.place_two_pin_vert("R", "R78", "100k", 340, 145, "MIC_BCLK", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s5.place_two_pin_vert("R", "R79", "100k", 353, 145, "MIC_WS", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    mk1 = s5.add_sym("ICS-43434", "MK1", "ICS-43434", 345, 85, lcsc="C5656610", mpn="ICS-43434", mfr="TDK InvenSense")
    s5.bind_all(mk1, {"5": "+3V3_AUDIO", "2": "GND", "3": "GND", "4": "MIC_BCLK", "1": "MIC_WS", "6": "MK1_SD_OUT"})
    # U34 TI TXU0101DCKR (C5217868, SC-70-6) I_off unidirectional isolator on I2S_DIN (P1-E1, closes kn-040859 F1 back-power via GPIO42)
    u34 = s5.add_sym("TXU0101DCKR", "U34", "TXU0101DCKR", 375, 195, lcsc="C5217868", mpn="TXU0101DCKR", mfr="TI")
    s5.bind_all(u34, {
        "1": "+3V3_AUDIO", "2": "GND", "3": "MK1_SD_OUT",
        "4": "I2S_DIN", "5": "+3V3_AUDIO", "6": "+3V3",
    })
    s5.place_two_pin_vert("C", "C102", "100nF", 345, 195, "+3V3_AUDIO", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s5.place_two_pin_vert("C", "C103", "100nF", 405, 195, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s5.place_two_pin_vert("R", "R86", "100k", 375, 95, "MK1_SD_OUT", "GND", "charm:R_0402_1005Metric", lcsc="C25741")
    s5.place_two_pin_vert("R", "R51", "100k", 390, 95, "I2S_DIN", "GND", "charm:R_0402_1005Metric", lcsc="C25741")

    # U12 DRV2605LDGST (U25 Ch0 0x5A; LRA closed-loop regs 0x03=0x06, 0x16=0x46, 0x17=0x7E, 0x1A=0xB6, 0x1B=0x90)
    # + M1 LEADER LD0832AA-0099F Sealed Z-Axis Coin LRA (C2682305 loose non-reflow on rear-lid PSA -> 2x 1.60x1.20mm B.Cu wire pads, DNP on SMT CPL)
    u12 = s5.add_sym("DRV2605LDGS", "U12", "DRV2605LDGST", 175, 195, lcsc="C425927", mpn="DRV2605LDGST", mfr="TI")
    s5.bind_all(u12, {
        "10": "+3V3", "5": "+3V3", "8": "GND", "4": "GND",
        "2": "I2C_SCL_HAP", "3": "I2C_SDA_HAP", "1": "DRV_REG", "6": "NC",
        "7": "HAP_OUT_P", "9": "HAP_OUT_N",
    })
    s5.place_two_pin_vert("C", "C58", "1uF", 150, 180, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s5.place_two_pin_vert("C", "C59", "1uF", 210, 210, "DRV_REG", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    m1 = s5.add_sym("LEADER_LD0832_LRA", "M1", "LD0832AA-0099F", 230, 185, lcsc="C2682305", mpn="LD0832AA-0099F", mfr="LEADER", bom="Assembly")
    s5.bind_all(m1, {"1": "HAP_OUT_P", "2": "HAP_OUT_N"})

    # =========================================================================
    # SHEET 6: DIRECT 24P OV5640-FF DVP (J6, +2V8_CAM/+1V5_CAM) & SENSORS (U10 BMI270) — NFC DROPPED (kn-039046)
    # =========================================================================
    s6 = Sheet(children[4][0], children[4][1], children[4][2], "Sheet 6: Direct 24-Pin OV5640-FF DVP (J6 C2856821 Bottom-Contact, +2V8_CAM/+1V5_CAM) & U10 BMI270 6-Axis IMU", "6", lib)
    # J6 24-pin OV5640-FF DVP FPC (XUNPU FPC-05F-24PH15 C2856821 bottom-contact on B.Cu: k -> 25-k remap; DOVDD=+2V8_CAM, AVDD=FB1-filtered +2V8_CAM, DVDD=+1V5_CAM)
    j6 = s6.add_sym("FPC-24P", "J6", "FPC-05F-24PH15", 125, 130, lcsc="C2856821", mpn="FPC-05F-24PH15", mfr="XUNPU")
    s6.bind_all(j6, {
        "1": "NC", "2": "NC", "3": "CAM_D2", "4": "CAM_D1", "5": "CAM_D3",
        "6": "CAM_D0", "7": "CAM_D4", "8": "CAM_PCLK_SRC", "9": "CAM_D5", "10": "GND",
        "11": "CAM_D6", "12": "CAM_XCLK", "13": "CAM_D7", "14": "+2V8_CAM", "15": "+1V5_CAM",
        "16": "CAM_HREF", "17": "CAM_PWDN", "18": "CAM_VSYNC", "19": "CAM_RST_N", "20": "I2C_SCL_CAM",
        "21": "CAM_AVDD_FLT", "22": "I2C_SDA_CAM", "23": "GND", "24": "NC",
        "MP": "GND",
    })
    s6.place_two_pin_horiz("R", "R_DAMP6", "33R", 195, 110, "CAM_PCLK_SRC", "CAM_PCLK", "charm:R_0402_1005Metric", lcsc="C25105", mpn="0402WGF330JTCE", mfr="UNI-ROYAL")
    # U35 TI TXU0102DCUR (C5217871, VSSOP-8) 3.17V -> 2.80V I_off translator for CAM_XCLK (20MHz) & CAM_RST_N into OV5640 DOVDD=+2V8_CAM
    u35 = s6.add_sym("TXU0102DCUR", "U35", "TXU0102DCUR", 240, 175, lcsc="C5217871", mpn="TXU0102DCUR", mfr="TI")
    s6.bind_all(u35, {
        "3": "+3V3", "7": "+2V8_CAM", "2": "GND", "6": "CAM_PWR_EN",
        "5": "CAM_XCLK_MCU", "4": "CAM_RST_MCU",
        "8": "CAM_XCLK", "1": "CAM_RST_N",
    })
    s6.place_two_pin_vert("C", "C104", "100nF", 210, 175, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s6.place_two_pin_vert("C", "C105", "100nF", 270, 175, "+2V8_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s6.place_two_pin_vert("C", "C60", "100nF", 45, 75, "+2V8_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s6.place_two_pin_horiz("L", "FB1", "120R@100MHz", 60, 60, "+2V8_CAM", "CAM_AVDD_FLT", "charm:L_0402_1005Metric", lcsc="C85812")
    s6.place_two_pin_vert("C", "C61", "1uF", 72, 75, "CAM_AVDD_FLT", "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    s6.place_two_pin_vert("C", "C62", "100nF", 86, 75, "+1V5_CAM", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    # SCCB pull-ups tied to switched +2V8_CAM behind U21 TLV75728PDBVR (0uA back-power, 2.80V +-1% <= 3.00V OV5640 max, +87mV V_OH-V_IH margin)
    s6.place_two_pin_vert("R", "R53", "4.7k", 185, 165, "+2V8_CAM", "I2C_SCL_CAM", "charm:R_0402_1005Metric", lcsc="C25900")
    s6.place_two_pin_vert("R", "R54", "4.7k", 198, 165, "+2V8_CAM", "I2C_SDA_CAM", "charm:R_0402_1005Metric", lcsc="C25900")

    # U10 BMI270 6-axis IMU + thermal sensor for FW 43.0C CHG_CE guard (I2C0 0x68, INT1 -> GPIO13, OCSB pin 10 tied to +3V3)
    u10 = s6.add_sym("BMI270", "U10", "BMI270", 300, 80, lcsc="C2836813", mpn="BMI270", mfr="Bosch")
    s6.bind_all(u10, {
        "8": "+3V3", "5": "+3V3", "7": "GND", "6": "GND", "1": "GND", "12": "+3V3", "10": "+3V3",
        "13": "I2C_SCL", "14": "I2C_SDA", "4": "IMU_INT1",
    })
    s6.place_two_pin_vert("C", "C66", "100nF", 275, 55, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")

    # =========================================================================
    # SHEET 7: STANDALONE GNSS (G1: B39162B4327P810 SAW, MAX2659 LNA, AT6558R-5N32, T2016C 26MHz TCXO, 8pF 32K, U33 TXU0202)
    # =========================================================================
    s7 = Sheet(children[5][0], children[5][1], children[5][2], "Sheet 7: G1 Standalone GNSS (B39162B4327P810 Quad SAW, MAX2659ELT+T, AT6558R-5N32, DAPU T2016C 26MHz TCXO, U33 TXU0202)", "7", lib)
    f1 = s7.add_sym("B39162B4327P810", "F1", "B39162B4327P810", 55, 80, lcsc="C2650956", mpn="B39162B4327P810", mfr="Qualcomm")
    s7.bind_all(f1, {"1": "RF_GNSS_ANT", "4": "RF_GNSS_SAW", "2": "GND", "3": "GND", "5": "GND"})
    s7.place_two_pin_horiz("C", "C78", "470pF", 85, 75, "RF_GNSS_SAW", "RF_GNSS_LNA_M", "charm:C_0402_1005Metric", lcsc="C75274")
    s7.place_two_pin_horiz("L", "L7", "6.8nH", 105, 75, "RF_GNSS_LNA_M", "RF_GNSS_LNA_IN", "charm:L_0402_1005Metric", lcsc="C82919")
    u30 = s7.add_sym("MAX2659ELT", "U30", "MAX2659ELT+T", 135, 80, lcsc="C28043", mpn="MAX2659ELT+T", mfr="MAXIM")
    s7.bind_all(u30, {"1": "GND", "2": "GND", "3": "RF_GNSS_LNA_IN", "4": "+3V3_GNSS", "5": "+3V3_GNSS", "6": "RF_GNSS_LNA_OUT"})
    s7.place_two_pin_vert("C", "C80", "33nF", 160, 105, "+3V3_GNSS", "GND", "charm:C_0402_1005Metric", lcsc="C60425")
    s7.place_two_pin_horiz("C", "C79", "100pF", 175, 75, "RF_GNSS_LNA_OUT", "RF_GNSS_AT_M", "charm:C_0402_1005Metric", lcsc="C1546")
    s7.place_two_pin_horiz("L", "L8", "6.2nH", 195, 75, "RF_GNSS_AT_M", "RF_GNSS_RX_IN", "charm:L_0402_1005Metric", lcsc="C668465")

    u29 = s7.add_sym("AT6558R-5N32", "U29", "AT6558R-5N32", 265, 130, lcsc="C500608", mpn="AT6558R-5N32", mfr="ZHONGKEWEI")
    s7.bind_all(u29, {
        "40": "RF_GNSS_RX_IN",
        "39": "GNSS_VDD_RF", "38": "GNSS_VDD_PLL", "1": "GNSS_VDD_ANA",
        "2": "GNSS_VX_OUT", "3": "GNSS_XREF",
        "5": "GNSS_VDD12BK", "6": "+3V3", "7": "+3V3_GNSS",
        "21": "+3V3_GNSS", "22": "GNSS_DX_OUT", "23": "GNSS_VCORE", "24": "GNSS_VDD12BB",
        "11": "GNSS_RTC_O", "12": "GNSS_RTC_I", "41": "GND",
        "19": "GNSS_UART_TX", "18": "GNSS_UART_RX",
        "17": "GNSS_RST_N", "35": "GNSS_1PPS",
    })
    # L9 Sunlord MPL1608S2R2MHT (C98327, 2.2uH 0603 Isat=750mA >= 500mA) + C82 upgraded to 4.7uF 16V X5R 0603 (C19666, Basic; P1-DIG-07)
    s7.place_two_pin_horiz("L", "L9", "2.2uH", 215, 145, "GNSS_DX_OUT", "GNSS_VCORE", "charm:L_0603_1608Metric", lcsc="C98327", mpn="MPL1608S2R2MHT", mfr="Sunlord")
    s7.place_two_pin_vert("C", "C81", "4.7uF", 190, 160, "GNSS_VCORE", "GND", "charm:C_0603_1608Metric", lcsc="C19666")
    s7.place_two_pin_vert("C", "C82", "4.7uF", 40, 215, "+3V3_GNSS", "GND", "charm:C_0603_1608Metric", lcsc="C19666")
    for idx, (cn, net) in enumerate([
        ("C83", "GNSS_VDD12BB"), ("C84", "GNSS_VDD12BK"),
        ("C85", "GNSS_VDD_ANA"), ("C86", "GNSS_VDD_RF"), ("C87", "GNSS_VDD_PLL"),
    ], start=1):
        s7.place_two_pin_vert("C", cn, "1uF", 40 + idx * 14, 215, net, "GND", "charm:C_0402_1005Metric", lcsc="C52923")
    for idx, (cn, net) in enumerate([
        ("C88", "+3V3_GNSS"), ("C89", "+3V3"), ("C90", "GNSS_VX_OUT"),
    ]):
        s7.place_two_pin_vert("C", cn, "100nF", 130 + idx * 14, 215, net, "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    # R81 47k Basic bleed discharges no-QOD +3V3_GNSS rail (tau~268ms across C82+C73=5.7uF; 0uA off, 68uA active; kn-039084 v5 §5)
    s7.place_two_pin_vert("R", "R81", "47k", 180, 215, "+3V3_GNSS", "GND", "charm:R_0402_1005Metric", lcsc="C25792")

    # Y2 DAPU T2016C-A5A9-26.00MHz (C7503005, 26.000MHz 1.70-3.63V +-0.5ppm clipped-sine TCXO 2016-4P; Pin 1 strictly NC/float per DPTC2016 v1.0 p.4)
    y2 = s7.add_sym("DAPU_T2016C_26MHz", "Y2", "T2016C-A5A9-26.00MHz", 55, 155, lcsc="C7503005", mpn="T2016C-A5A9-26.00MHz", mfr="DAPU")
    s7.bind_all(y2, {"1": "NC", "2": "GND", "3": "GNSS_TCXO_OUT", "4": "GNSS_VX_OUT"})
    s7.place_two_pin_horiz("C", "C91", "1nF", 88, 155, "GNSS_TCXO_OUT", "GNSS_XREF", "charm:C_0402_1005Metric", lcsc="C1523")

    # Y3 HCI 3131M-32.768DW08LLL (C48616912, CL=8pF, ESR<=70kOhm < 80kOhm AT6558R max) + C74/C75 DNP per DS-AT6558-R v1.0 §9.5 (P1-DIG-07)
    y3 = s7.add_sym("Crystal_2P", "Y3", "3131M-32.768DW08LLL", 135, 155, fp="charm:Crystal_SMD_3215-2Pin_3.2x1.5mm", lcsc="C48616912", mpn="3131M-32.768DW08LLL", mfr="HCI")
    s7.bind_all(y3, {"1": "GNSS_RTC_O", "2": "GNSS_RTC_I"})
    s7.place_two_pin_vert("C", "C74", "22pF_DNP", 122, 175, "GNSS_RTC_O", "GND", "charm:C_0402_1005Metric", lcsc="C1555", dnp=True)
    s7.place_two_pin_vert("C", "C75", "22pF_DNP", 148, 175, "GNSS_RTC_I", "GND", "charm:C_0402_1005Metric", lcsc="C1555", dnp=True)

    # U33 TI TXU0202DCUR opposing-dir UART isolator w/ I_off (C5186957; replaces R65/R66, eliminates 13.1mA GNSS sleep back-power; PWR-P1-06)
    # OE pin 6 = GNSS_PWR_EN (shares R64 100k PD for <1us Hi-Z); R80 100k holds GNSS_MCU_RXD (U1.7) idle-HIGH when U28 is off
    u33 = s7.add_sym("TXU0202DCUR", "U33", "TXU0202DCUR", 345, 105, lcsc="C5186957", mpn="TXU0202DCUR", mfr="TI")
    s7.bind_all(u33, {
        "3": "+3V3", "7": "+3V3_GNSS", "2": "GND", "6": "GNSS_PWR_EN",
        "5": "GNSS_MCU_TXD", "8": "GNSS_UART_RX",
        "1": "GNSS_UART_TX", "4": "GNSS_MCU_RXD",
    })
    s7.place_two_pin_vert("C", "C98", "100nF", 315, 70, "+3V3", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s7.place_two_pin_vert("C", "C99", "100nF", 375, 70, "+3V3_GNSS", "GND", "charm:C_0402_1005Metric", lcsc="C307331")
    s7.place_two_pin_vert("R", "R80", "100k", 315, 155, "+3V3", "GNSS_MCU_RXD", "charm:R_0402_1005Metric", lcsc="C25741")
    # R67 DNP: AT6558R RSTN has internal pull-up to VBACKUP (+3V3); U26.4 drives open-drain (LOW to reset, input/Hi-Z to release; P2-DIG-11)
    s7.place_two_pin_vert("R", "R67", "10k_DNP", 345, 155, "+3V3_GNSS", "GNSS_RST_N", "charm:R_0402_1005Metric", lcsc="C25744", dnp=True)

    # Remove superseded Rev A vision_sensors_nfc.kicad_sch if present, and write all 7 Rev A.1 schematics
    old_nfc_sch = SHEETS_DIR / "vision_sensors_nfc.kicad_sch"
    if old_nfc_sch.exists():
        old_nfc_sch.unlink()
    (KICAD_DIR / "charm.kicad_sch").write_text(s1.render(child_boxes))
    for sh in [s2, s3, s4, s5, s6, s7]:
        (KICAD_DIR / sh.filename).write_text(sh.render())
    print("Generated 7 hierarchical KiCad Rev A.1 schematics + charm.kicad_pro.")


if __name__ == "__main__":
    main()

