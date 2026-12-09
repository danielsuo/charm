#!/usr/bin/env python3
"""Cross-check board_charm_v6.h, partitions_charm.csv, bom.csv, and docs/board-spec.md."""

import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HEADER = (ROOT / "firmware/components/board_charm_v6/include/board_charm_v6.h").read_text()
SPEC = (ROOT / "docs/board-spec.md").read_text()
SPEC_V6 = (ROOT / "docs/board-spec-v6-square.md").read_text()
BOM = (ROOT / "hardware/bom.csv").read_text()
BOM_V6 = (ROOT / "hardware/bom-v6-square.csv").read_text()
PARTS = (ROOT / "firmware/partitions_charm.csv").read_text()
SDKCFG = (ROOT / "firmware/sdkconfig.defaults").read_text()
NOTICE = (ROOT / "NOTICE").read_text()
GUIDE = (ROOT / "firmware/device_guide.md").read_text()
TOP_CMAKE = (ROOT / "firmware/CMakeLists.txt").read_text()
CI_YML = (ROOT / ".github/workflows/ci.yml").read_text()

EXPECTED_MACROS = {
    "CHARM_GPIO_BOOT_PAD": "GPIO_NUM_0",
    "CHARM_GPIO_BTN_POWER_N": "GPIO_NUM_1",
    "CHARM_GPIO_GNSS_RXD": "GPIO_NUM_2",
    "CHARM_GPIO_CAM_D0": "GPIO_NUM_3",
    "CHARM_GPIO_OLED_D0": "GPIO_NUM_4",
    "CHARM_GPIO_OLED_D1": "GPIO_NUM_5",
    "CHARM_GPIO_OLED_D2": "GPIO_NUM_6",
    "CHARM_GPIO_OLED_D3": "GPIO_NUM_7",
    "CHARM_GPIO_OLED_CS_N": "GPIO_NUM_8",
    "CHARM_GPIO_OLED_SCLK": "GPIO_NUM_9",
    "CHARM_GPIO_CAM_D1": "GPIO_NUM_10",
    "CHARM_GPIO_EXP_INT_N": "GPIO_NUM_11",
    "CHARM_GPIO_CAM_D2": "GPIO_NUM_12",
    "CHARM_GPIO_IMU_INT1": "GPIO_NUM_13",
    "CHARM_GPIO_I2C_SCL": "GPIO_NUM_14",
    "CHARM_GPIO_I2C_SDA": "GPIO_NUM_15",
    "CHARM_GPIO_MODEM_TX": "GPIO_NUM_16",
    "CHARM_GPIO_MODEM_RX": "GPIO_NUM_17",
    "CHARM_GPIO_GNSS_TXD": "GPIO_NUM_18",
    "CHARM_GPIO_USB_D_N": "GPIO_NUM_19",
    "CHARM_GPIO_USB_D_P": "GPIO_NUM_20",
    "CHARM_GPIO_EMMC_CLK": "GPIO_NUM_21",
    "CHARM_GPIO_CAM_D3": "GPIO_NUM_33",
    "CHARM_GPIO_CAM_D4": "GPIO_NUM_34",
    "CHARM_GPIO_CAM_D5": "GPIO_NUM_35",
    "CHARM_GPIO_CAM_D6": "GPIO_NUM_36",
    "CHARM_GPIO_CAM_VSYNC": "GPIO_NUM_37",
    "CHARM_GPIO_EMMC_CMD": "GPIO_NUM_38",
    "CHARM_GPIO_EMMC_D0": "GPIO_NUM_39",
    "CHARM_GPIO_I2S_BCLK": "GPIO_NUM_40",
    "CHARM_GPIO_I2S_WS": "GPIO_NUM_41",
    "CHARM_GPIO_I2S_DIN": "GPIO_NUM_42",
    "CHARM_GPIO_I2S_DOUT": "GPIO_NUM_43",
    "CHARM_GPIO_CAM_HREF": "GPIO_NUM_44",
    "CHARM_GPIO_CAM_D7": "GPIO_NUM_46",
    "CHARM_GPIO_CAM_PCLK": "GPIO_NUM_47",
    "CHARM_GPIO_CAM_XCLK": "GPIO_NUM_48",
    "CHARM_I2C_ADDR_PCA9535": "0x20u",
    "CHARM_I2C_ADDR_PCA9535_2": "0x21u",
    "CHARM_I2C_ADDR_CAM_OV2640": "0x30u",
    "CHARM_I2C_ADDR_MAX17048": "0x36u",
    "CHARM_I2C_ADDR_CAM_OV5640": "0x3Cu",
    "CHARM_I2C_ADDR_CAM": "CHARM_I2C_ADDR_CAM_OV5640",
    "CHARM_I2C_ADDR_ST25DV_USER": "0x53u",
    "CHARM_I2C_ADDR_ST25DV_SYS": "0x57u",
    "CHARM_I2C_ADDR_TOUCH_CST820": "0x15u",
    "CHARM_I2C_ADDR_TOUCH_FT3168": "0x38u",
    "CHARM_I2C_ADDR_TOUCH": "CHARM_I2C_ADDR_TOUCH_CST820",
    "CHARM_I2C_ADDR_HAPTIC": "0x5Au",
    "CHARM_I2C_ADDR_BMI270": "0x68u",
    "CHARM_I2C_ADDR_MUX": "0x70u",
    "CHARM_I2C_MUX_CH_HAPTIC": "0x01u",
    "CHARM_I2C_MUX_CH_CAM": "0x02u",
    "CHARM_I2C_MUX_CH_TOUCH": "0x04u",
    "CHARM_OLED_H_RES": "368",
    "CHARM_OLED_V_RES": "448",
    "CHARM_OLED_CO5300_X_GAP": "16",
    "CHARM_EXP_LCD_TE": "(1u",
    "CHARM_EXP_GNSS_PWR_EN": "(1u",
    "CHARM_EXP_GNSS_1PPS": "(1u",
    "CHARM_EXP2_GNSS_RST_N": "(1u",
    "CHARM_EXP2_RF_SW_GNSS": "(1u",
    "CHARM_BATTERY_NOMINAL_MAH": "380u",
}

for macro, expected in EXPECTED_MACROS.items():
    m = re.search(rf"#define\s+{re.escape(macro)}\s+(\S+)", HEADER)
    assert m, f"Missing macro {macro} in board_charm_v6.h"
    assert m.group(1) == expected, f"{macro}: expected {expected}, got {m.group(1)}"

# Verify critical partition rows and 8MB flash + 2MB Quad PSRAM sizing (ESP32-S3FN8 + external Quad PSRAM)
for required_part in ["nvs,", "otadata,", "phy_init,", "ota_0,", "ota_1,", "prod_data,", "prod_bak,"]:
    assert required_part in PARTS, f"Missing partition {required_part}"
assert "CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y" in SDKCFG
assert "CONFIG_SPIRAM=y" in SDKCFG
assert "CONFIG_SPIRAM_MODE_QUAD=y" in SDKCFG
assert "CONFIG_SPIRAM_MODE_OCT=y" not in SDKCFG
assert "CONFIG_CHARM_MODEM_CAT1BIS=y" in SDKCFG
assert 'CONFIG_CHARM_CELLULAR_DEFAULT_APN="iot.1nce.net"' in SDKCFG
assert "CONFIG_CHARM_CELLULAR_SIM_DET_HOTPLUG=y" in SDKCFG
assert "CONFIG_OV5640_SUPPORT=y" in SDKCFG
assert "CONFIG_OV2640_SUPPORT=n" in SDKCFG and "CONFIG_OV2640_SUPPORT=y" not in SDKCFG
assert "CONFIG_ESP_LCD_TOUCH_CST816S_DISABLE_READ_ID=y" in SDKCFG
assert "CONFIG_LWIP_PPP_SUPPORT=y" in SDKCFG
assert "CONFIG_CHARM_GNSS_ENABLED=y" in SDKCFG
assert ("SH8601" in SPEC or "CO5300" in SPEC) and ("FT3168" in SPEC or "CST820" in SPEC)
assert "PCA9535" in SPEC and "TCA9548" in SPEC
assert "SD0/SC0" in SPEC and "SD1/SC1" in SPEC and "SD2/SC2" in SPEC
assert "BMI270" in SPEC and "EG800Q-NA" in SPEC and "KLMBG2JETD-B041" in SPEC and "OV5640" in SPEC
assert "TCA9548ARGER" in BOM and "SD1/SC1" in BOM and "SD2/SC2" in BOM
assert "ESP32-S3FN8" in BOM and "KLMBG2JETD-B041" in BOM and "OV5640" in BOM
assert "C31150506" not in BOM and "WLCSP65" not in BOM and "Himax" not in BOM and "HX6538" not in NOTICE
assert SPEC == SPEC_V6, "docs/board-spec.md and docs/board-spec-v6-square.md drifted"
assert BOM == BOM_V6, "hardware/bom.csv and hardware/bom-v6-square.csv drifted"
for doc_text in (SPEC, SPEC_V6):
    assert "ESP32-S3FN8" in doc_text and "APS6404L-3SQR-ZR" in doc_text
    assert "0x21" in doc_text and "OV5640" in doc_text
    assert "SMN-305-ARP7" in doc_text and "AT+QSIMDET=1,0" in doc_text and "AT+QSIMDET=1,1" not in doc_text
    for krypton_part in (
        "AT6558R-5N32", "BGS12P2L6E6327", "TA0757A", "MAX2659ELT+T",
        "1T026000VX", "C47018482", "BW4GFNX39-15B1", "C496569", "BLM15AG121SN1D", "C85812",
        "S201640M9PF10PPM", "C7420784", "T520B107M010ATE070", "C600583",
        "ESDALC6V1W5", "C703691", "1462360111", "C17350773",
        "MPL1608S2R2MHT", "C98327", "RT9013-30GB", "C130823", "NCP15XH103F03RC", "C77131",
    ):
        assert krypton_part in doc_text, f"Missing Krypton Rev A part {krypton_part} in spec"
for bom_text in (BOM, BOM_V6):
    assert "ESP32-S3FN8" in bom_text and "APS6404L-3SQR-ZR" in bom_text
    assert "OV5640" in bom_text and "U26" in bom_text and "U32" in bom_text
    assert "SMN-305-ARP7" in bom_text and "SN74AVC4T774RSVR" in bom_text
    import csv, io
    bom_rows = list(csv.DictReader(io.StringIO(bom_text)))
    bom_lcscs = {r["LCSC"].strip() for r in bom_rows}
    bom_mpns = {r["MPN"].strip() for r in bom_rows}
    for retired in ("TXU0204", "FPC1540", "C135223", "C16133", "C48677", "C20885029", "C76797", "FXUB16.07.0150AQ", "AICF002", "C22467619", "RT9013-28GB"):
        assert retired not in bom_lcscs and retired not in bom_mpns, f"Retired pre-Krypton part {retired} still active in BOM"
    for krypton_bom in (
        "AT6558R-5N32", "C500608", "BGS12P2L6E6327", "C3312945",
        "TA0757A", "C498204", "MAX2659ELT+T", "C28043",
        "1T026000VX", "C47018482", "BW4GFNX39-15B1", "C496569", "BLM15AG121SN1D", "C85812",
        "S201640M9PF10PPM", "C7420784", "T520B107M010ATE070", "C600583",
        "ESDALC6V1W5", "C703691", "PESD5V0S1BL", "C84374",
        "1462360111", "C17350773", "MPL1608S2R2MHT", "C98327",
        "RT9013-30GB", "C130823", "NCP15XH103F03RC", "C77131", "LQG15HS27NJ02D", "C12669",
    ):
        assert krypton_bom in bom_text, f"Missing Krypton BOM item {krypton_bom}"
for doc_text in (SPEC, SPEC_V6):
    for num_str in [str(i) for i in range(0, 22)] + [str(i) for i in range(33, 49)]:
        assert f"`GPIO{num_str}`" in doc_text, f"Missing GPIO{num_str} in board spec"
BOARD_C = (ROOT / "firmware/components/board_charm_v6/board_charm_v6.c").read_text()
assert "charm_haptics_init(&s_board.i2c0_ops, false)" in BOARD_C, "M1 C0820B006F is 3V ERM (lra_mode=false)"
assert "muse-gadget-sdk" in NOTICE and "esp_lcd_co5300" in NOTICE and "esp_lcd_sh8601" in NOTICE and "esp_lcd_touch_cst816s" in NOTICE and "esp_lcd_touch_ft5x06" in NOTICE and "esp32-camera" in NOTICE
assert "FreeInkDisplay" not in NOTICE and "cst9220" not in NOTICE
assert "1.78\"" in GUIDE and "368x448" in GUIDE and "OV5640" in GUIDE and "Nano-SIM" in GUIDE
FW_ARCH = (ROOT / "docs/firmware-architecture.md").read_text()
MUSE_BOARD_C = (ROOT / "firmware/components/charm_product_control/charm_board_muse.c").read_text()
DISP_H = (ROOT / "firmware/components/charm_display/include/charm_display.h").read_text()
DISP_C = (ROOT / "firmware/components/charm_display/charm_display.c").read_text()
assert "1.78f" in MUSE_BOARD_C and "DO0180FMST08" in FW_ARCH and "502530" in FW_ARCH
for old_panel in ("CFAL368448", "CH13620", "CST816D"):
    assert old_panel not in HEADER and old_panel not in FW_ARCH and old_panel not in DISP_H and old_panel not in DISP_C and old_panel not in GUIDE and old_panel not in NOTICE and old_panel not in SDKCFG and old_panel not in MUSE_BOARD_C, f"Stale {old_panel} found"

# 1. Zero duplicate GPIO assignments across CHARM_GPIO_* and GPIO26..32 reserved for Flash + Quad PSRAM
gpio_matches = re.findall(r"#define\s+(CHARM_GPIO_\w+)\s+GPIO_NUM_(\d+)", HEADER)
seen_gpios = {}
for name, num in gpio_matches:
    gpio_int = int(num)
    assert not (26 <= gpio_int <= 32), f"Reserved Flash/Quad-PSRAM GPIO_NUM_{num} assigned to {name}"
    assert num not in seen_gpios, f"Duplicate GPIO_NUM_{num}: {seen_gpios[num]} and {name}"
    seen_gpios[num] = name
assert len(seen_gpios) == 38, f"Expected 38 usable GPIOs, got {len(seen_gpios)}"

# 2. Both U15 (0x20) and U26 (0x21) PCA9535 OUTPUT_MASK + INPUT_MASK macros present
m_out = re.search(r"#define\s+CHARM_EXP_OUTPUT_MASK\s+\(([^)]+)\)", HEADER)
m_in = re.search(r"#define\s+CHARM_EXP_INPUT_MASK\s+\(([^)]+)\)", HEADER)
assert m_out and m_in, "Missing CHARM_EXP_OUTPUT_MASK or CHARM_EXP_INPUT_MASK"
m2_out = re.search(r"#define\s+CHARM_EXP2_OUTPUT_MASK\s+\(([^)]+)\)", HEADER)
m2_in = re.search(r"#define\s+CHARM_EXP2_INPUT_MASK\s+\(([^)]+)\)", HEADER)
assert m2_out and m2_in, "Missing CHARM_EXP2_OUTPUT_MASK or CHARM_EXP2_INPUT_MASK"
assert "CHARM_EXP2_BOOT_OUTPUT_STATE CHARM_EXP2_I2C_MUX_RST_N" in HEADER
assert "CHARM_EXP2_USB_PGOOD_N" in HEADER and "CHARM_EXP2_I2C_MUX_RST_N" in HEADER
assert "CHARM_BQ24074_ICHG_MA        228u" in HEADER and "CHARM_BQ24074_ILIM_MA        456u" in HEADER
assert "Bosch Sensortec" in NOTICE, "BMI270 config blob BSD-3 attribution missing from NOTICE"
assert "AT+QSIMDET=1,0" in (ROOT / "firmware/components/charm_cellular/charm_modem_profiles.c").read_text()
assert "AT+QSIMDET=1,1" not in (ROOT / "firmware/components/charm_cellular/charm_modem_profiles.c").read_text()

# 2b. Krypton footprint & BOM/Quotes parity gates
PRETTY = ROOT / "hardware/kicad/libs/charm.pretty"
saw_fp = (PRETTY / "SAW_5P_1.4x1.1mm.kicad_mod").read_text()
assert '(pad "C" smd roundrect (at -0.5875 0.0000)' in saw_fp
assert '(pad "A" smd roundrect (at 0.5875 -0.2875)' in saw_fp
assert '(pad "E" smd roundrect (at 0.5875 0.2875)' in saw_fp
ics_fp = (PRETTY / "InvenSense_ICS-43434_LGA-6.kicad_mod").read_text()
assert '(pad "" np_thru_hole circle (at -0.710 0.000) (size 0.800 0.800) (drill 0.800)' in ics_fp
assert '(pad "3" smd custom (at -1.3725 0.0000)' in ics_fp
assert '(pad "6" smd roundrect (at 1.3640 0.0000)' in ics_fp
st25_fp = (PRETTY / "ST_ST25DV04KC_WLCSP-10.kicad_mod").read_text()
assert '(pad "A1" smd circle (at -0.5195 -0.4000) (size 0.2250 0.2250)' in st25_fp
assert '(pad "B2" smd circle (at -0.1732 -0.2000) (size 0.2250 0.2250)' in st25_fp
assert '(pad "D4" smd circle (at 0.5195 0.2000) (size 0.2250 0.2250)' in st25_fp
tps_fp = (PRETTY / "TI_TPS22916BYFPR_DSBGA-4.kicad_mod").read_text()
assert '(pad "A1" smd circle (at -0.2000 -0.2000) (size 0.2300 0.2300)' in tps_fp
assert '(pad "B2" smd circle (at 0.2000 0.2000) (size 0.2300 0.2300)' in tps_fp
sw3_fp = (PRETTY / "K3-1311S-F1.kicad_mod").read_text()
assert '(pad "3" smd roundrect (at 1.5000 -2.0750)' in sw3_fp
assert '(pad "5" smd roundrect (at -5.3000 0.0000)' in sw3_fp and "(drill 0.900)" in sw3_fp
j1_fp = (PRETTY / "Hanbo_MC-109-C16-EP16.kicad_mod").read_text()
assert "(at -5.620 1.150) (size 1.000 1.500) (drill oval 0.600 1.100)" in j1_fp
assert "(at 5.620 1.150) (size 1.000 1.500) (drill oval 0.600 1.100)" in j1_fp
assert "(at -5.620 5.150) (size 1.000 1.900) (drill oval 0.600 1.500)" in j1_fp
assert "(at 5.620 5.150) (size 1.000 1.900) (drill oval 0.600 1.500)" in j1_fp
# Verify J1 S1 shield slots clear J1_NOTCH (>= 0.45mm) & PCB_X2/Y2 (>= 0.45mm) and MK1 CrtYd clears PCB_Y1
gen_pcb_src = (ROOT / "hardware/kicad/scripts/gen_pcb.py").read_text()
m_pcb = re.search(r"PCB_X1,\s*PCB_Y1,\s*PCB_X2,\s*PCB_Y2\s*=\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)", gen_pcb_src)
m_notch = re.search(r"J1_NOTCH\s*=\s*\(\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\)", gen_pcb_src)
m_j1 = re.search(r'"J1":\s*\(\s*([\d.]+),\s*([\d.]+),\s*"B",\s*180\.0\)', gen_pcb_src)
m_mk1 = re.search(r'"MK1":\s*\(\s*([\d.]+),\s*([\d.]+),\s*"F",\s*270\.0\)', gen_pcb_src)
assert m_pcb and m_notch and m_j1 and m_mk1
pcb_x1, pcb_y1, pcb_x2, pcb_y2 = map(float, m_pcb.groups())
jx1, jy1, jx2, jy2 = map(float, m_notch.groups())
j1_x, j1_y = map(float, m_j1.groups())
mk1_x, mk1_y = map(float, m_mk1.groups())
assert (jx1 - (j1_x - 5.62 + 0.50)) >= 0.45, "J1 left S1 pad intrudes into J1_NOTCH"
assert ((j1_x + 5.62 - 0.50) - jx2) >= 0.45, "J1 right S1 pad intrudes into J1_NOTCH"
assert (pcb_x2 - (j1_x + 5.62 + 0.50)) >= 0.45, "J1 right S1 pad too close to PCB_X2"
assert (pcb_y2 - (j1_y + 5.15 + 0.95)) >= 0.45, "J1 front S1 pad too close to PCB_Y2"
assert (mk1_y - 1.95) >= pcb_y1 + 0.05, f"MK1 F.CrtYd overhangs PCB_Y1: {mk1_y - 1.95:.2f} < {pcb_y1}"
# Verify custom QFN/VSON/DFN thermal EPADs use segmented window-pane F.Paste (no solid F.Paste on EPAD)
for fp_name, ep_num, min_panes in (
    ("QFN-40-1EP_5x5mm_P0.4mm_EP3.4x3.4mm.kicad_mod", "41", 9),
    ("NXP_PCA9535AHF_HWQFN-24.kicad_mod", "25", 4),
    ("TI_TPS63020DSJR_VSON-14.kicad_mod", "15", 6),
    ("TI_TPS22965DSGR_UDFN-8.kicad_mod", "9", 2),
    ("Maxim_MAX17048G_DFN-8.kicad_mod", "9", 2),
):
    txt = (PRETTY / fp_name).read_text()
    ep_lines = [ln for ln in txt.splitlines() if f'(pad "{ep_num}" ' in ln]
    assert len(ep_lines) == 1 and '"F.Paste"' not in ep_lines[0], f"{fp_name} EPAD {ep_num} must omit solid F.Paste"
    pane_count = sum(1 for ln in txt.splitlines() if '(pad "" smd rect' in ln and '(layers "F.Paste")' in ln)
    assert pane_count >= min_panes, f"{fp_name} expected >={min_panes} paste window panes, got {pane_count}"
# Verify ESP-IDF FreeRTOS header include for vTaskDelay in i2c0_devices.c
i2c0_c = (ROOT / "firmware/components/board_charm_v6/i2c0_devices.c").read_text()
assert '#include "freertos/task.h"' in i2c0_c, "i2c0_devices.c uses vTaskDelay and must include freertos/task.h"
assert "(at -6.8750 3.0000)" in (PRETTY / "Dragonstate_HDK-150808ZA-8P.kicad_mod").read_text()
assert '(pad "GND" smd roundrect (at -5.8500 -2.9500)' in (PRETTY / "XUNPU_SMN-305-ARP7.kicad_mod").read_text()
assert '(pad "SW" smd roundrect (at -5.8500 5.8500)' in (PRETTY / "XUNPU_SMN-305-ARP7.kicad_mod").read_text()
assert (PRETTY / "Charm_Fiducial_1mm_Mask2mm.kicad_mod").exists()
assert (PRETTY / "D_SOD-882.kicad_mod").exists()
assert "F.SilkS" in (PRETTY / "CP_EIA-3528-21_Kemet-B.kicad_mod").read_text()

# 2c. Structural schematic netlist & BOM/quotes parity gates (J6 k->25-k, J4, SW3, F1, MK1/U32, U5, U29, U31/L5)
import shutil, tempfile, xml.etree.ElementTree as ET
QUOTES_ROWS = list(csv.DictReader((ROOT / "hardware/quotes-v6.csv").open()))
quotes_smt_refs = set()
quotes_loose_refs = set()
for qr in QUOTES_ROWS:
    if qr["Bucket"] == "Bucket2_RevA_JLCPCB" and qr["Category"].startswith("LCSC_"):
        quotes_smt_refs.update(r.strip() for r in qr["RefDes"].split("+"))
    elif qr["Bucket"] == "Bucket3_RevA_Bench" and qr["Category"] not in ("Bench_Shipping_Est",):
        quotes_loose_refs.update(r.strip() for r in qr["RefDes"].split("+"))
bom_all_rows = list(csv.DictReader(io.StringIO(BOM)))
bom_smt_refs = set()
bom_non_smt_refs = set()
for br in bom_all_rows:
    refs = [r.strip() for r in re.split(r"[\s,]+", br["RefDes"]) if r.strip()]
    lcsc = br["LCSC"].strip()
    notes_l = br["Notes"].lower()
    if (
        lcsc.startswith("C")
        and "dnp" not in notes_l
        and "loose" not in notes_l
        and "bench-solder" not in notes_l
        and "pressure-mount" not in notes_l
        and "off-board" not in notes_l
    ):
        bom_smt_refs.update(refs)
    else:
        bom_non_smt_refs.update(refs)
assert len(bom_smt_refs) == 230 and bom_smt_refs == quotes_smt_refs, (
    f"BOM/Quotes SMT drift: bom={len(bom_smt_refs)} quotes={len(quotes_smt_refs)} "
    f"diff={bom_smt_refs ^ quotes_smt_refs}"
)
assert {"SPK1", "M1", "L_NFC1", "B2", "DISP1", "CAM1", "BT1"} <= quotes_loose_refs

if shutil.which("kicad-cli"):
    with tempfile.NamedTemporaryFile(suffix=".xml") as tmp_net:
        subprocess.run(
            ["kicad-cli", "sch", "export", "netlist", "--format", "kicadxml",
             "-o", tmp_net.name, str(ROOT / "hardware/kicad/charm.kicad_sch")],
            check=True, capture_output=True, text=True,
        )
        nroot = ET.parse(tmp_net.name).getroot()
    pnet = {
        (node.attrib["ref"], node.attrib["pin"]): net.attrib["name"]
        for net in nroot.findall("./nets/net")
        for node in net.findall("node")
    }
    # P0-1: J6 bottom-contact FPC-05F-24PH15 k -> 25-k remap (all 24 contacts)
    expected_j6 = {
        "23": "GND", "22": "I2C_SDA_CAM", "21": "CAM_AVDD_FLT", "20": "I2C_SCL_CAM",
        "19": "CAM_RST_N", "18": "CAM_VSYNC", "17": "CAM_PWDN", "16": "CAM_HREF",
        "15": "+1V5_CAM", "14": "+3V0_CAM", "13": "CAM_D7", "12": "CAM_XCLK",
        "11": "CAM_D6", "10": "GND", "9": "CAM_D5", "8": "CAM_PCLK",
        "7": "CAM_D4", "6": "CAM_D0", "5": "CAM_D3", "4": "CAM_D1", "3": "CAM_D2", "MP": "GND",
    }
    for pin, net in expected_j6.items():
        assert pnet[("J6", pin)] == net, f"J6.{pin}: expected {net}, got {pnet.get(('J6', pin))}"
    for nc_pin in ("1", "2", "24"):
        assert pnet[("J6", nc_pin)].startswith("unconnected-"), f"J6.{nc_pin} must be NC"
    # P0-2/P0-3: J4 DO0180FMST08 IM0->GND (QSPI), TP_VDD 16/18/20->+3V3_DISP, 23/25/29/31->GND, 6/30/32/34 NC
    assert pnet[("J4", "19")] == "OLED_IM0" and pnet[("R63", "1")] == "OLED_IM0" and pnet[("R63", "2")] == "GND"
    assert pnet[("J4", "17")] == "OLED_IM1" and pnet[("R62", "1")] == "+3V3_DISP" and pnet[("R62", "2")] == "OLED_IM1"
    for tp_vdd in ("16", "18", "20", "24", "26"):
        assert pnet[("J4", tp_vdd)] == "+3V3_DISP", f"J4.{tp_vdd} must be +3V3_DISP"
    for gpin in ("3", "4", "21", "23", "25", "27", "28", "29", "31", "33"):
        assert pnet[("J4", gpin)] == "GND", f"J4.{gpin} must be GND"
    for nc_pin in ("6", "30", "32", "34"):
        assert pnet[("J4", nc_pin)].startswith("unconnected-"), f"J4.{nc_pin} must be NC"
    # P0-4/5/6 & key P1s: F1, MK1+U32, SW3 (Pin 3=COM), U5 (EN2=+VSYS, PGOOD#), U29.6 (+3V3), U31+C76+L5
    assert pnet[("F1", "C")] == "RF_GNSS_ANT" and pnet[("F1", "A")] == "RF_GNSS_SAW"
    assert pnet[("F1", "B")] == pnet[("F1", "D")] == pnet[("F1", "E")] == "GND"
    assert pnet[("SW3", "3")] == "GND" and pnet[("SW3", "1")] == "SW3_LOCK_N"
    assert pnet[("SW3", "2")] == "MIC_LIVE_N" and pnet[("SW3", "4")] == "SW3_MICOFF_N"
    assert pnet[("MK1", "1")] == "MIC_WS" and pnet[("MK1", "4")] == "MIC_BCLK" and pnet[("MK1", "3")] == "GND"
    assert pnet[("U32", "3")] == "+3V3" and pnet[("U32", "7")] == "+3V3_AUDIO" and pnet[("U32", "6")] == "+3V3_AUDIO"
    assert pnet[("U5", "11")] == "+VSYS" and pnet[("U5", "7")] == "USB_PGOOD_N" and pnet[("U26", "8")] == "USB_PGOOD_N"
    assert pnet[("U26", "10")] == "I2C_MUX_RST_N" and pnet[("U25", "24")] == "I2C_MUX_RST_N"
    assert pnet[("U29", "6")] == "+3V3" and pnet[("L5", "1")] == "RF_LTE_J3" and pnet[("L5", "2")] == "GND"
    assert pnet[("C76", "1")] == "RF_SW_COM" and pnet[("C76", "2")] == "RF_LTE_J3"
    assert pnet[("U27", "1")] == "+3V3_CAM" and pnet[("U21", "5")] == "+3V0_CAM"
    assert pnet[("FB1", "1")] == "+3V0_CAM" and pnet[("FB1", "2")] == "CAM_AVDD_FLT"

# 3. 8MB partition table math (non-overlapping, <= 8MB)
def _parse_part_num(val: str) -> int:
    if val.endswith(("K", "k")):
        return int(val[:-1], 0) * 1024
    if val.endswith(("M", "m")):
        return int(val[:-1], 0) * 1024 * 1024
    return int(val, 0)

flash_limit = 8 * 1024 * 1024
last_end = 0x9000
for line in PARTS.splitlines():
    s = line.strip()
    if not s or s.startswith("#"):
        continue
    cols = [c.strip() for c in s.split(",")]
    assert len(cols) >= 5, f"Malformed partition row: {line}"
    offset = _parse_part_num(cols[3])
    size = _parse_part_num(cols[4])
    assert offset >= last_end, f"Overlapping partition {cols[0]}: 0x{offset:x} < 0x{last_end:x}"
    last_end = offset + size
    assert last_end <= flash_limit, f"Partition {cols[0]} exceeds 8MB: 0x{last_end:x}"

# 4. Device guide size check (1..4096 bytes per SDK device_guide.cmake)
assert 1 <= len(GUIDE.encode("utf-8")) <= 4096, f"device_guide.md invalid length: {len(GUIDE)}"

# 5. Non-forking Muse SDK extension hooks wired in firmware/CMakeLists.txt
assert "PRODUCT_CONTROL_EXTENSION_HEADER" in TOP_CMAKE
assert "PRODUCT_CONTROL_EXTENSION_IMPL" in TOP_CMAKE
assert "CONFIG_HOMEHUB_LED_BACKEND_MUSE=y" in SDKCFG
assert "CONFIG_MUSE_BOARD_WAVESHARE_S3_216=y" in SDKCFG
assert "CONFIG_MUSE_DEVICE_GUIDE=" in SDKCFG
assert "CONFIG_MUSE_UI_FREEINK" not in SDKCFG

# 6. Verify third_party/muse-gadget-sdk is completely unmodified
sdk_dir = ROOT / "firmware/third_party/muse-gadget-sdk"
if (sdk_dir / ".git").exists():
    diff_res = subprocess.run(
        ["git", "-C", str(sdk_dir), "status", "--porcelain"],
        capture_output=True, text=True, check=True,
    )
    assert diff_res.stdout.strip() == "", f"Muse SDK modified! {diff_res.stdout}"

# 7. CI workflow checks both host tests and ESP-IDF v6.0.3 build
assert "ctest" in CI_YML and "espressif/idf:v6.0.3" in CI_YML and "esp32s3" in CI_YML
assert "step3-v6-firmware" in CI_YML

print("test_board_spec_sync: ALL PASS")
