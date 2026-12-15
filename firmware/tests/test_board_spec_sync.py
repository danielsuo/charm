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
    "CHARM_BATTERY_NOMINAL_MAH": "290u",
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
        "HC-1.0-2PLT", "C2845370", "Z3OC1T8219731", "C2894731", "YTC1P-6030-01", "C5221285", "TY552325",
    ):
        assert krypton_part in doc_text, f"Missing Krypton/W1-ZS-290 Rev A part {krypton_part} in spec"
for bom_text in (BOM, BOM_V6):
    assert "ESP32-S3FN8" in bom_text and "APS6404L-3SQR-ZR" in bom_text
    assert "OV5640" in bom_text and "U26" in bom_text and "U32" in bom_text
    assert "SMN-305-ARP7" in bom_text and "SN74AVC4T774RSVR" in bom_text
    import csv, io
    bom_rows = list(csv.DictReader(io.StringIO(bom_text)))
    bom_lcscs = {r["LCSC"].strip() for r in bom_rows}
    bom_mpns = {r["MPN"].strip() for r in bom_rows}
    for retired in ("TXU0204", "FPC1540", "C135223", "C16133", "C48677", "C20885029", "C76797", "FXUB16.07.0150AQ", "AICF002", "C22467619", "RT9013-28GB", "C2894728", "C0820B006F"):
        assert retired not in bom_lcscs and retired not in bom_mpns, f"Retired pre-W1-ZS-290 part {retired} still active in BOM"
    for krypton_bom in (
        "AT6558R-5N32", "C500608", "BGS12P2L6E6327", "C3312945",
        "TA0757A", "C498204", "MAX2659ELT+T", "C28043",
        "1T026000VX", "C47018482", "BW4GFNX39-15B1", "C496569", "BLM15AG121SN1D", "C85812",
        "S201640M9PF10PPM", "C7420784", "T520B107M010ATE070", "C600583",
        "ESDALC6V1W5", "C703691", "PESD5V0S1BL", "C84374",
        "1462360111", "C17350773", "MPL1608S2R2MHT", "C98327",
        "RT9013-30GB", "C130823", "NCP15XH103F03RC", "C77131", "LQG15HS27NJ02D", "C12669",
        "HC-1.0-2PLT", "C2845370", "Z3OC1T8219731", "C2894731", "YTC1P-6030-01", "C5221285", "TY552325",
    ):
        assert krypton_bom in bom_text, f"Missing Krypton/W1-ZS-290 BOM item {krypton_bom}"
for doc_text in (SPEC, SPEC_V6):
    for num_str in [str(i) for i in range(0, 22)] + [str(i) for i in range(33, 49)]:
        assert f"`GPIO{num_str}`" in doc_text, f"Missing GPIO{num_str} in board spec"
BOARD_C = (ROOT / "firmware/components/board_charm_v6/board_charm_v6.c").read_text()
assert "charm_haptics_init(&s_board.i2c0_ops, false)" in BOARD_C, "M1 Z3OC1T8219731 is 3V SMD ERM (lra_mode=false)"
assert "muse-gadget-sdk" in NOTICE and "esp_lcd_co5300" in NOTICE and "esp_lcd_sh8601" in NOTICE and "esp_lcd_touch_cst816s" in NOTICE and "esp_lcd_touch_ft5x06" in NOTICE and "esp32-camera" in NOTICE
assert "FreeInkDisplay" not in NOTICE and "cst9220" not in NOTICE
assert "1.78\"" in GUIDE and "368x448" in GUIDE and "OV5640" in GUIDE and "Nano-SIM" in GUIDE
FW_ARCH = (ROOT / "docs/firmware-architecture.md").read_text()
MUSE_BOARD_C = (ROOT / "firmware/components/charm_product_control/charm_board_muse.c").read_text()
DISP_H = (ROOT / "firmware/components/charm_display/include/charm_display.h").read_text()
DISP_C = (ROOT / "firmware/components/charm_display/charm_display.c").read_text()
assert "1.78f" in MUSE_BOARD_C and "DO0180FMST08" in FW_ARCH and "TY552325" in FW_ARCH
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
assert len(bom_smt_refs) == 234 and bom_smt_refs == quotes_smt_refs, (
    f"BOM/Quotes SMT drift: bom={len(bom_smt_refs)} quotes={len(quotes_smt_refs)} "
    f"diff={bom_smt_refs ^ quotes_smt_refs}"
)
assert {"SPK1", "L_NFC1", "B2", "DISP1", "CAM1", "BT1"} <= quotes_loose_refs
assert {"J_BT1", "M1", "J_NFC1", "J_NFC2"} <= bom_smt_refs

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
    # W1-ZS-290 Zero-Solder netlist polarity & mating locks
    assert pnet[("J_BT1", "1")] == "+VBAT" and pnet[("J_BT1", "2")] == "GND" and pnet[("J_BT1", "MP")] == "GND"
    assert pnet[("M1", "1")] == "HAP_OUT_P" and pnet[("M1", "2")] == "HAP_OUT_N" and pnet[("M1", "MP")] == "GND"
    assert pnet[("J_NFC1", "1")] == "NFC_AC0" and pnet[("J_NFC2", "1")] == "NFC_AC1"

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

# 8. Wave-2 8L PCB (JLC08101H-3313 1.00mm ENIG), RF/ANT2, 0/0/0 DRC & JLCPCB Fab-Pack parity gates
import json, zipfile
FAB_DIR = ROOT / "hardware/kicad/fab"
GBR_DIR = FAB_DIR / "gerbers"
PRO_JSON = json.loads((ROOT / "hardware/kicad/charm.kicad_pro").read_text())
PCB_TEXT = (ROOT / "hardware/kicad/charm.kicad_pcb").read_text()

# 8a. Strict, unwaivered JLCPCB 8L free-tier DRC rules (0 exclusions) + 0/0 ERC & 0/0/0 DRC receipts
pro_ds = PRO_JSON["board"]["design_settings"]
pro_rules = pro_ds["rules"]
assert pro_ds.get("drc_exclusions", []) == [], f"Unexpected DRC exclusions: {pro_ds.get('drc_exclusions')}"
assert pro_rules["min_clearance"] >= 0.09 and pro_rules["min_track_width"] >= 0.09
assert pro_rules["min_via_diameter"] >= 0.35 and pro_rules["min_through_hole_diameter"] >= 0.20
assert pro_rules["min_via_annular_width"] >= 0.075
assert pro_rules["min_hole_clearance"] >= 0.25 and pro_rules["min_hole_to_hole"] >= 0.25
assert pro_rules["min_copper_edge_clearance"] >= 0.25
erc_j = json.loads((FAB_DIR / "erc_report.json").read_text())
drc_j = json.loads((FAB_DIR / "drc_report.json").read_text())
assert sum(len(s.get("violations", [])) for s in erc_j.get("sheets", [])) == 0
assert drc_j.get("violations") == [] and drc_j.get("unconnected_items") == [] and drc_j.get("schematic_parity", []) == []

# 8b. JLC08101H-3313 8L stackup (78.4um 1080/3313 outer prepregs) + 100% 0.35/0.20mm vias + 15/15 0.115mm 50-ohm RF CPWG + 0-copper ANT2 8L keepout
assert "(thickness 0.0784)" in PCB_TEXT and PCB_TEXT.count("(thickness 0.0784)") == 2
via_dims = [(float(m.group(1)), float(m.group(2))) for m in re.finditer(r"\(via\s+\(at [0-9.-]+ [0-9.-]+\)\s+\(size ([0-9.]+)\)\s+\(drill ([0-9.]+)\)", PCB_TEXT)]
assert len(via_dims) >= 500 and all(sz == 0.35 and dr == 0.2 for sz, dr in via_dims), f"Non-free-tier via found in {set(via_dims)}"
pcb_net_map = {int(m.group(1)): m.group(2) for m in re.finditer(r'^\s*\(net (\d+) "([^"]*)"\)', PCB_TEXT, re.M)}
rf_cpwg_nets = {
    "RF_2G4_ANT", "RF_2G4_MCU", "RF_GNSS_ANT", "RF_GNSS_AT_M", "RF_GNSS_LNA_IN",
    "RF_GNSS_LNA_M", "RF_GNSS_LNA_OUT", "RF_GNSS_RX_IN", "RF_GNSS_SAW", "RF_GNSS_SW_OUT",
    "RF_LTE_J3", "RF_LTE_MODEM", "RF_LTE_OUT", "RF_LTE_PI1", "RF_SW_COM",
}
rf_seen = set()
seg_cnt = 0
for m in re.finditer(
    r'\(segment\s+\(start ([0-9.-]+) ([0-9.-]+)\)\s+\(end ([0-9.-]+) ([0-9.-]+)\)\s+\(width ([0-9.]+)\)\s+\(layer "([^"]+)"\)\s+\(net "([^"]*)"\)',
    PCB_TEXT,
):
    seg_cnt += 1
    x1, y1, x2, y2, w, _ly, nn = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5)), m.group(6), m.group(7)
    assert w >= 0.09, f"Sub-0.09mm segment on {nn}: {w}"
    if nn in rf_cpwg_nets:
        assert abs(w - 0.115) < 0.002, f"RF net {nn} width {w} != 0.115mm (50-ohm CPWG on JLC08101H-3313)"
        rf_seen.add(nn)
    if nn != "RF_2G4_ANT":
        assert not ((x1 > 28.35 and y1 < 6.40) or (x2 > 28.35 and y2 < 6.40)), f"Track {nn} intrudes ANT2 8L keepout at ({x1},{y1})->({x2},{y2})"
assert seg_cnt >= 3000 and rf_seen == rf_cpwg_nets, f"Missing RF CPWG nets: {rf_cpwg_nets - rf_seen}"
for m in re.finditer(r"\(via\s+\(at ([0-9.-]+) ([0-9.-]+)\)", PCB_TEXT):
    vx, vy = float(m.group(1)), float(m.group(2))
    assert not (vx > 28.35 and vy < 6.40), f"Via intrudes ANT2 8L keepout at ({vx},{vy})"

# 8c. JLCPCB Fab-Pack: 234 CPL == 234 Fab BOM == 234 Master BOM, 81 LCSCs, separated PTH/NPTH (>=0.20mm + 4 J1 oval slots), 35.10x44.80mm Edge.Cuts, segmented paste, STEP
cpl_rows = list(csv.DictReader((FAB_DIR / "charm_jlcpcb_cpl.csv").open()))
fbom_rows = list(csv.DictReader((FAB_DIR / "charm_jlcpcb_bom.csv").open()))
cpl_set = {r["Designator"] for r in cpl_rows}
fbom_set = {r for row in fbom_rows for r in row["Designator"].split(",")}
assert len(cpl_rows) == 234 and cpl_set == fbom_set == bom_smt_refs, f"CPL/BOM drift: {cpl_set ^ bom_smt_refs}"
assert len({r["LCSC Part #"] for r in fbom_rows}) == 81
pth_txt = (GBR_DIR / "charm-PTH.drl").read_text()
npth_txt = (GBR_DIR / "charm-NPTH.drl").read_text()
pth_tools = [float(m.group(1)) for m in re.finditer(r"^T\d+C([0-9.]+)", pth_txt, re.M)]
assert min(pth_tools) >= 0.200 and pth_txt.count("M15") == 4
assert sum(1 for ln in npth_txt.splitlines() if ln.startswith("X")) == 9
with zipfile.ZipFile(FAB_DIR / "charm_rev_a_gerbers.zip") as zf:
    znames = set(zf.namelist())
    for req in ("charm-F_Cu.gtl", "charm-In1_Cu.g1", "charm-In2_Cu.g2", "charm-In3_Cu.g3",
                "charm-In4_Cu.g4", "charm-In5_Cu.g5", "charm-In6_Cu.g6", "charm-B_Cu.gbl",
                "charm-F_Mask.gts", "charm-B_Mask.gbs", "charm-F_Paste.gtp", "charm-B_Paste.gbp",
                "charm-F_Silkscreen.gto", "charm-B_Silkscreen.gbo", "charm-Edge_Cuts.gm1",
                "charm-PTH.drl", "charm-NPTH.drl"):
        assert req in znames, f"Missing {req} in gerbers.zip"
for pfn in ("charm-F_Paste.gtp", "charm-B_Paste.gbp"):
    for m in re.finditer(r"%ADD\d+R,([0-9.]+)X([0-9.]+)\*%", (GBR_DIR / pfn).read_text()):
        assert not (float(m.group(1)) > 2.2 and float(m.group(2)) > 2.2), f"Unsegmented EPAD paste in {pfn}: {m.groups()}"
assert (FAB_DIR / "charm_rev_a.step").read_text(errors="ignore").startswith("ISO-10303-21;")

# 8d. High-current PDN integrity (P0-08), coupled 90-ohm USB diff-pair SI, and dual monolithic inner GND plane hygiene gates (In1.Cu & In6.Cu)
pdn_hi_nets = {"+VBAT", "+VSYS", "MODEM_3V8_PRE", "MODEM_VBAT", "+VBUS"}
in1_non_gnd = 0
in6_non_gnd = 0
usb_lens = {"USB_D_P": 0.0, "USB_D_N": 0.0}
usb_layers = {"USB_D_P": set(), "USB_D_N": set()}
usb_segs = {"USB_D_P": [], "USB_D_N": []}
usb_vias = {"USB_D_P": 0, "USB_D_N": 0}
pdn_vias = {n: [] for n in pdn_hi_nets}
pdn_segs = {n: [] for n in pdn_hi_nets}
for m in re.finditer(
    r'\(segment\s+\(start ([0-9.-]+) ([0-9.-]+)\)\s+\(end ([0-9.-]+) ([0-9.-]+)\)\s+\(width ([0-9.]+)\)\s+\(layer "([^"]+)"\)\s+\(net "([^"]*)"\)',
    PCB_TEXT,
):
    x1, y1, x2, y2, w, ly, nn = float(m.group(1)), float(m.group(2)), float(m.group(3)), float(m.group(4)), float(m.group(5)), m.group(6), m.group(7)
    if ly == "In1.Cu" and nn != "GND":
        in1_non_gnd += 1
    if ly == "In6.Cu" and nn != "GND":
        in6_non_gnd += 1
    if nn in usb_lens:
        usb_lens[nn] += ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        usb_layers[nn].add(ly)
        usb_segs[nn].append((ly, x1, y1, x2, y2))
    if nn in pdn_segs:
        pdn_segs[nn].append((ly, x1, y1, x2, y2, w))
for m in re.finditer(r'\(via\s+\(at ([0-9.-]+) ([0-9.-]+)\)\s+\(size [0-9.]+\)\s+\(drill [0-9.]+\).*?\(net "([^"]*)"\)', PCB_TEXT, re.S):
    vx, vy, nn = float(m.group(1)), float(m.group(2)), m.group(3)
    if nn in pdn_vias:
        pdn_vias[nn].append((vx, vy))
    if nn in usb_vias:
        usb_vias[nn] += 1

# Verify BOTH In1.Cu and In6.Cu are 100% pure monolithic GND planes (0 non-GND segments on either plane)
assert in1_non_gnd == 0, f"In1.Cu solid GND plane violated by {in1_non_gnd} non-GND segments"
assert in6_non_gnd == 0, f"In6.Cu solid GND plane violated by {in6_non_gnd} non-GND segments"

# Verify every high-current 1.5-2.8 A PDN rail has filled copper pour(s), >=6 parallel vias, and low-impedance DC path
def _pt_in_poly(px, py, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > py) != (yj > py)) and (px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside

pdn_zones = {n: [] for n in pdn_hi_nets}
for m in re.finditer(r'\(zone\s+\(net "([^"]+)"\)\s+\(layer "([^"]+)"\)', PCB_TEXT):
    zn, zly = m.group(1), m.group(2)
    if zn not in pdn_zones:
        continue
    # Extract filled_polygon outlines for this zone
    start = m.start()
    depth, pos, in_q = 0, start, False
    while pos < len(PCB_TEXT):
        c = PCB_TEXT[pos]
        if c == '"':
            in_q = not in_q
        elif not in_q:
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    break
        pos += 1
    zblk = PCB_TEXT[start:pos + 1]
    for pm in re.finditer(r'\(filled_polygon\s+\(layer "([^"]+)"\)\s+\(pts\s+([^)]*(?:\)\s*\(xy\s+[^)]*)*)\)', zblk):
        ply = pm.group(1)
        pts = [(float(a), float(b)) for a, b in re.findall(r'\(xy ([0-9.-]+) ([0-9.-]+)\)', pm.group(2))]
        if len(pts) >= 3:
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            pdn_zones[zn].append((ply, (min(xs), min(ys), max(xs), max(ys)), pts))

for pnn in pdn_hi_nets:
    assert pdn_zones[pnn], f"Missing filled copper pour zone for high-current PDN rail {pnn}"
    assert len(pdn_vias[pnn]) >= 6, f"Insufficient parallel stitching vias on {pnn}: {len(pdn_vias[pnn])} < 6"

# Exact Kirchhoff nodal DC resistance check (1oz=0.49 mOhm/sq, 0.5oz=0.98 mOhm/sq, via=2 mOhm, filled pour=1 mOhm)
import math as _math
_R_SQ = {"F.Cu": 0.49, "B.Cu": 0.49, "In1.Cu": 0.98, "In2.Cu": 0.98, "In3.Cu": 0.98, "In4.Cu": 0.98, "In5.Cu": 0.98, "In6.Cu": 0.98}
def _pdn_r_eff(netname, src_xy, dst_xy):
    adj = []
    def _gn():
        adj.append([])
        return len(adj) - 1
    def _ar(u, v, r):
        if u == v:
            return
        r = max(r, 1e-4)
        adj[u].append((v, r))
        adj[v].append((u, r))
    z_nodes = [(ly, bb, pts, _gn()) for ly, bb, pts in pdn_zones[netname]]
    def _conn_z(ly, x, y, nid, is_pv=False):
        offs = [(0.0, 0.0)]
        if is_pv:
            for rad in (0.18, 0.28, 0.38):
                for a in range(8):
                    th = a * _math.pi / 4.0
                    offs.append((rad * _math.cos(th), rad * _math.sin(th)))
        for zly, (x0, y0, x1, y1), pts, znid in z_nodes:
            if zly != ly:
                continue
            for dx, dy in offs:
                px, py = x + dx, y + dy
                if x0 <= px <= x1 and y0 <= py <= y1 and _pt_in_poly(px, py, pts):
                    _ar(nid, znid, 0.5)
                    break
    pts_by_l = {}
    def _add_pt(ly, x, y, is_pv=False):
        lst = pts_by_l.setdefault(ly, [])
        for ox, oy, onid in lst:
            if _math.hypot(x - ox, y - oy) < 0.04:
                if is_pv:
                    _conn_z(ly, x, y, onid, True)
                return onid
        nid = _gn()
        lst.append((x, y, nid))
        _conn_z(ly, x, y, nid, is_pv)
        return nid
    for ly, x1, y1, x2, y2, w in pdn_segs[netname]:
        L = _math.hypot(x2 - x1, y2 - y1)
        r = _R_SQ[ly] * (L / max(w, 0.05))
        u, v = _add_pt(ly, x1, y1), _add_pt(ly, x2, y2)
        _ar(u, v, r)
        for k in (0.25, 0.5, 0.75):
            mx, my = x1 + k * (x2 - x1), y1 + k * (y2 - y1)
            for zly, (bx0, by0, bx1, by1), pts, znid in z_nodes:
                if zly == ly and bx0 <= mx <= bx1 and by0 <= my <= by1 and _pt_in_poly(mx, my, pts):
                    _ar(u, znid, r * k + 0.5)
                    _ar(v, znid, r * (1 - k) + 0.5)
    for ly, x1, y1, x2, y2, w in pdn_segs[netname]:
        L = _math.hypot(x2 - x1, y2 - y1)
        if L < 1e-4:
            continue
        u, v = _add_pt(ly, x1, y1), _add_pt(ly, x2, y2)
        dx, dy = x2 - x1, y2 - y1
        for px, py, pnid in pts_by_l.get(ly, []):
            if pnid in (u, v):
                continue
            t = ((px - x1) * dx + (py - y1) * dy) / (L * L)
            if 0.01 < t < 0.99 and _math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)) < 0.04:
                r = _R_SQ[ly] * (L / max(w, 0.05))
                _ar(u, pnid, r * t)
                _ar(v, pnid, r * (1 - t))
    for vx, vy in pdn_vias[netname]:
        hub = _gn()
        for ly in ("F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"):
            _ar(hub, _add_pt(ly, vx, vy, True), 1.0)
    def _attach(xy_list):
        out = []
        for ly, px, py in xy_list:
            pn = _gn()
            _ar(pn, _add_pt(ly, px, py, True), 0.05)
            _conn_z(ly, px, py, pn, True)
            for ox, oy, onid in pts_by_l.get(ly, []):
                if _math.hypot(px - ox, py - oy) <= 0.35:
                    _ar(pn, onid, 0.05)
            out.append(pn)
        return set(out)
    s_set, d_set = _attach(src_xy), _attach(dst_xy)
    G = [{} for _ in range(len(adj))]
    for u, nbrs in enumerate(adj):
        for v, r in nbrs:
            G[u][v] = G[u].get(v, 0.0) + 1.0 / r
    V = [0.5] * len(adj)
    for s in s_set:
        V[s] = 1.0
    for d in d_set:
        V[d] = 0.0
    free = [u for u in range(len(adj)) if u not in s_set and u not in d_set and G[u]]
    for _ in range(2500):
        mx = 0.0
        for u in free:
            den = sum(G[u].values())
            nv = sum(g * V[v] for v, g in G[u].items()) / den
            if abs(nv - V[u]) > mx:
                mx = abs(nv - V[u])
            V[u] = nv
        if mx < 1e-7:
            break
    I_tot = sum(g * (1.0 - V[v]) for s in s_set for v, g in G[s].items() if v not in s_set)
    return (1.0 / I_tot) if I_tot > 1e-9 else 999.0

r_vbat = _pdn_r_eff("+VBAT", [("B.Cu", 16.95, 42.02)], [("F.Cu", 14.76, 35.15), ("F.Cu", 14.76, 35.65)])
r_vsys7 = _pdn_r_eff("+VSYS", [("F.Cu", 17.64, 35.15), ("F.Cu", 17.64, 35.65)], [("B.Cu", 15.90, 32.25), ("B.Cu", 15.90, 32.75), ("B.Cu", 15.90, 33.25)])
r_vsys8 = _pdn_r_eff("+VSYS", [("F.Cu", 17.64, 35.15), ("F.Cu", 17.64, 35.65)], [("B.Cu", 23.45, 32.35), ("B.Cu", 23.45, 32.85)])
r_m38 = _pdn_r_eff("MODEM_3V8_PRE", [("B.Cu", 26.35, 32.35), ("B.Cu", 26.35, 32.85)], [("F.Cu", 21.15, 33.25), ("F.Cu", 21.15, 33.75)])
r_mvbat = _pdn_r_eff("MODEM_VBAT", [("F.Cu", 23.05, 33.25), ("F.Cu", 23.05, 33.75)], [("B.Cu", 16.00, 29.05), ("B.Cu", 14.90, 29.05)])
r_vbus = _pdn_r_eff("+VBUS", [("B.Cu", 31.9, 39.08), ("B.Cu", 27.1, 39.08)], [("F.Cu", 16.95, 33.96)])
assert r_vbat <= 30.0, f"+VBAT R_eff too high: {r_vbat:.2f} mOhm"
assert r_vsys7 <= 25.0, f"+VSYS(U5->U7) R_eff too high: {r_vsys7:.2f} mOhm"
assert r_vsys8 <= 30.0, f"+VSYS(U5->U8) R_eff too high: {r_vsys8:.2f} mOhm"
assert r_m38 <= 15.0, f"MODEM_3V8_PRE R_eff too high: {r_m38:.2f} mOhm"
assert r_mvbat <= 30.0, f"MODEM_VBAT R_eff too high: {r_mvbat:.2f} mOhm"
assert (r_m38 + r_mvbat) <= 35.0 and (r_m38 + r_mvbat) * 2.8 <= 100.0, f"Combined U8->U13->U3 PDN exceeds 35 mOhm / 100 mV: {r_m38+r_mvbat:.2f} mOhm ({(r_m38+r_mvbat)*2.8:.1f} mV)"
assert r_vbus <= 25.0, f"+VBUS R_eff too high: {r_vbus:.2f} mOhm"

# Verify USB_D_P / USB_D_N stay on matched layers with symmetric vias, <=0.50mm skew, and <=0.35mm median coupling
def _seg_pt_d(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    u = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy + 1e-12)))
    return _math.hypot(px - (x1 + u * dx), py - (y1 + u * dy))
usb_seps = sorted(
    min(_seg_pt_d((x1 + x2) / 2, (y1 + y2) / 2, ox1, oy1, ox2, oy2) for oly, ox1, oy1, ox2, oy2 in usb_segs["USB_D_N"] if oly == ly)
    for ly, x1, y1, x2, y2 in usb_segs["USB_D_P"]
)
usb_med_sep = usb_seps[len(usb_seps) // 2]
assert usb_layers["USB_D_P"] == usb_layers["USB_D_N"], f"USB layer mismatch: {usb_layers}"
assert usb_vias["USB_D_P"] == usb_vias["USB_D_N"] and usb_vias["USB_D_P"] >= 4, f"USB via asymmetry: {usb_vias}"
assert "In1.Cu" not in usb_layers["USB_D_P"] and "In6.Cu" not in usb_layers["USB_D_P"], f"USB on GND plane: {usb_layers}"
assert abs(usb_lens["USB_D_P"] - usb_lens["USB_D_N"]) <= 0.50, f"USB skew > 0.50mm: {usb_lens}"
assert usb_med_sep <= 0.35, f"USB median same-layer coupling > 0.35mm: {usb_med_sep:.3f}mm"

# §8e: 8-layer JLC08101H-3313 1.00 mm thickness + B.Cu ESD_SIM1 Z-clearance + 5-fiducial parity guards
assert re.search(r"\(general\s+\(thickness\s+1(\.0+)?\)", PCB_TEXT), "charm.kicad_pcb (general (thickness 1.0)) missing"
stackup_m = re.search(r"\(stackup\b.*?\n\t\t\)", PCB_TEXT, re.S)
assert stackup_m, "charm.kicad_pcb (stackup ...) missing"
stack_t = sum(float(x) for x in re.findall(r'\(layer\s+"(?:F\.Cu|In[1-6]\.Cu|B\.Cu|dielectric\s+\d+)"[\s\S]*?\(thickness\s+([0-9.]+)\)', stackup_m.group(0)))
assert 0.98 <= stack_t <= 1.03, f"JLC08101H-3313 8L stackup thickness {stack_t:.4f}mm outside 1.00+-0.02mm"
gbrjob_path = ROOT / "hardware" / "kicad" / "fab" / "gerbers" / "charm-job.gbrjob"
if gbrjob_path.exists():
    import json as _json
    gj = _json.loads(gbrjob_path.read_text())
    bt = gj.get("GeneralSpecs", {}).get("BoardThickness")
    assert bt is not None and abs(float(bt) - 1.0) <= 0.02, f"charm-job.gbrjob BoardThickness={bt} != 1.0mm"
esd_sim_blk = re.search(r"\(footprint\s+\"[^\"]+\"\s+\(layer\s+\"([FB]\.Cu)\"\)(?:(?!\(footprint\s).)*?\(property\s+\"Reference\"\s+\"ESD_SIM1\"", PCB_TEXT, re.S)
assert esd_sim_blk and esd_sim_blk.group(1) == "B.Cu", f"ESD_SIM1 (1.10mm H SOT-353-5) must be on B.Cu to clear DISP1 0.90mm Z-limit, found {esd_sim_blk.group(1) if esd_sim_blk else None}"
fid_refs = sorted(re.findall(r"\(property\s+\"Reference\"\s+\"(FID\d+)\"", PCB_TEXT))
assert fid_refs == ["FID1", "FID2", "FID3", "FID4", "FID6"], f"Expected 5 fiducials [FID1,FID2,FID3,FID4,FID6], got {fid_refs}"

# §8f: Gate A regression guards (8L keepouts on all 8 Cu layers, 0 ANT2 zone-fill copper, 0 stale FID5 KO, C57 <=4mm from MK1.5, quotes-v6 8L sync)
_ALL_8_CU = {"F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "In5.Cu", "In6.Cu", "B.Cu"}
_ko_seen = 0
for _zm in re.finditer(r"\(zone\b.*?\n\t\)", PCB_TEXT, re.S):
    _zb = _zm.group(0)
    _nm = re.search(r'\(name\s+"([^"]+)"\)', _zb)
    _zname = _nm.group(1) if _nm else ""
    assert _zname != "FID_MASK_KO_FID5", "Stale FID_MASK_KO_FID5 keepout zone must be removed"
    if _zname.startswith(("RF_KEEPOUT_", "NPTH_KO_")):
        _lm = re.search(r"\(layers\s+([^)]+)\)", _zb)
        _zlayers = set(re.findall(r'"([^"]+)"', _lm.group(1))) if _lm else set()
        assert _zlayers == _ALL_8_CU, f"Keepout {_zname} covers {_zlayers}, must cover all 8 Cu layers {_ALL_8_CU}"
        _ko_seen += 1
    for _fp_ly, _fp_body in re.findall(r'\(filled_polygon\s+\(layer\s+"([^"]+)"\)(.*?)\n\t\t\)', _zb, re.S):
        for _xs, _ys in re.findall(r"\(xy\s+([0-9.-]+)\s+([0-9.-]+)\)", _fp_body):
            assert not (float(_xs) > 28.35 and float(_ys) < 6.40), f"Zone filled_polygon on {_fp_ly} floods RF_KEEPOUT_ANT2 at ({_xs},{_ys})"
assert _ko_seen >= 10, f"Expected >=10 8-layer keepout zones (RF_KEEPOUT_ANT2 + 9 NPTH_KO_*), found {_ko_seen}"

def _fp_at(ref: str) -> tuple[float, float]:
    _m = re.search(
        rf'\(footprint\s+"[^"]+"\s+\(layer\s+"[FB]\.Cu"\).*?\(at\s+([0-9.-]+)\s+([0-9.-]+)(?:\s+[0-9.-]+)?\)(?:(?!\(footprint\s).)*?\(property\s+"Reference"\s+"{re.escape(ref)}"',
        PCB_TEXT, re.S,
    )
    assert _m, f"Footprint {ref} not found in charm.kicad_pcb"
    return float(_m.group(1)), float(_m.group(2))

_c57_xy = _fp_at("C57")
_mk1_xy = _fp_at("MK1")
_c57_mk1_dist = _math.hypot(_c57_xy[0] - _mk1_xy[0], _c57_xy[1] - _mk1_xy[1])
assert _c57_mk1_dist <= 4.0, f"C57 (+3V3_AUDIO bypass) at {_c57_xy} is {_c57_mk1_dist:.2f}mm from MK1 {_mk1_xy} (must be <=4.0mm)"

_qrows = list(csv.DictReader((ROOT / "hardware/quotes-v6.csv").open()))
assert "JLC08101H-3313" in _qrows[0]["SKU_or_Code"], f"quotes-v6.csv primary PCB must use 8L JLC08101H-3313, got {_qrows[0]['SKU_or_Code']}"
assert "JLC08101H-3313" in (ROOT / "docs/quotes-v6.md").read_text(), "docs/quotes-v6.md must document 8L JLC08101H-3313"

print(f"test_board_spec_sync: ALL PASS (8L 1.00mm stack={stack_t:.3f}mm, {_ko_seen}x 8L-KO, C57-MK1={_c57_mk1_dist:.2f}mm, ESD_SIM1=B.Cu, 5 FIDs | PDN5: +VBAT={r_vbat:.1f}, +VSYS7={r_vsys7:.1f}, +VSYS8={r_vsys8:.1f}, M3V8={r_m38:.1f}, MVBAT={r_mvbat:.1f}, U8->U3={r_m38+r_mvbat:.1f}mOhm/{(r_m38+r_mvbat)*2.8:.1f}mV, +VBUS={r_vbus:.1f}mOhm | USB med_sep={usb_med_sep:.3f}mm skew={abs(usb_lens['USB_D_P']-usb_lens['USB_D_N']):.2f}mm)")
