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
assert "CONFIG_OV2640_SUPPORT=y" in SDKCFG
assert "CONFIG_ESP_LCD_TOUCH_CST816S_DISABLE_READ_ID=y" in SDKCFG
assert "CONFIG_LWIP_PPP_SUPPORT=y" in SDKCFG
assert "CONFIG_CHARM_GNSS_ENABLED=y" in SDKCFG
assert ("SH8601" in SPEC or "CO5300" in SPEC) and ("FT3168" in SPEC or "CST820" in SPEC)
assert "PCA9535" in SPEC and "TCA9548" in SPEC
assert "SD0/SC0" in SPEC and "SD1/SC1" in SPEC and "SD2/SC2" in SPEC
assert "BMI270" in SPEC and "EG800Q-NA" in SPEC and "KLMBG2JETD-B041" in SPEC and ("OV5640" in SPEC or "OV2640" in SPEC)
assert "TCA9548ARGER" in BOM and "SD1/SC1" in BOM and "SD2/SC2" in BOM
assert "ESP32-S3FN8" in BOM and "KLMBG2JETD-B041" in BOM and ("OV5640" in BOM or "OV2640" in BOM)
assert "C31150506" not in BOM and "WLCSP65" not in BOM and "Himax" not in BOM and "HX6538" not in NOTICE
for doc_text in (SPEC, SPEC_V6):
    assert "ESP32-S3FN8" in doc_text and "APS6404L-3SQR-ZR" in doc_text
    assert "0x21" in doc_text and ("OV5640" in doc_text or "OV2640" in doc_text)
    assert "SMN-305-ARP7" in doc_text
    for g1_part in ("AT6558R-5N32", "BGS12P2L6E6327", "TA0757A", "MAX2659ELT+T", "1XXD26000MAA", "FXUB16.07.0150AQ"):
        assert g1_part in doc_text, f"Missing G1 part {g1_part} in spec"
for bom_text in (BOM, BOM_V6):
    assert "ESP32-S3FN8" in bom_text and "APS6404L-3SQR-ZR" in bom_text
    assert ("OV5640" in bom_text or "OV2640" in bom_text) and "U26" in bom_text
    assert "SMN-305-ARP7" in bom_text and "SN74AVC4T774RSVR" in bom_text
    assert "TXU0204" not in bom_text and "FPC1540" not in bom_text
    for g1_bom in ("AT6558R-5N32", "C500608", "BGS12P2L6E6327", "C3312945", "TA0757A", "C498204", "MAX2659ELT+T", "C28043", "1XXD26000MAA", "C135223", "FXUB16.07.0150AQ"):
        assert g1_bom in bom_text, f"Missing G1 BOM item {g1_bom}"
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
assert "CHARM_EXP2_BOOT_OUTPUT_STATE 0x0000u" in HEADER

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
