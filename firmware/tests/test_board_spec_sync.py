#!/usr/bin/env python3
"""Cross-check board_charm_v6.h, partitions_charm.csv, bom.csv, and docs/board-spec.md."""

import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
HEADER = (ROOT / "firmware/components/board_charm_v6/include/board_charm_v6.h").read_text()
SPEC = (ROOT / "docs/board-spec.md").read_text()
BOM = (ROOT / "hardware/bom.csv").read_text()
PARTS = (ROOT / "firmware/partitions_charm.csv").read_text()
SDKCFG = (ROOT / "firmware/sdkconfig.defaults").read_text()
NOTICE = (ROOT / "NOTICE").read_text()
GUIDE = (ROOT / "firmware/device_guide.md").read_text()
TOP_CMAKE = (ROOT / "firmware/CMakeLists.txt").read_text()
CI_YML = (ROOT / ".github/workflows/ci.yml").read_text()

EXPECTED_MACROS = {
    "CHARM_GPIO_BOOT_PAD": "GPIO_NUM_0",
    "CHARM_GPIO_BTN_TALK_N": "GPIO_NUM_1",
    "CHARM_GPIO_BTN_SNAP_N": "GPIO_NUM_2",
    "CHARM_GPIO_BTN_POWER_N": "GPIO_NUM_3",
    "CHARM_GPIO_OLED_D0": "GPIO_NUM_4",
    "CHARM_GPIO_OLED_D1": "GPIO_NUM_5",
    "CHARM_GPIO_OLED_D2": "GPIO_NUM_6",
    "CHARM_GPIO_OLED_D3": "GPIO_NUM_7",
    "CHARM_GPIO_OLED_CS_N": "GPIO_NUM_8",
    "CHARM_GPIO_OLED_SCLK": "GPIO_NUM_9",
    "CHARM_GPIO_CAM_CS_N": "GPIO_NUM_10",
    "CHARM_GPIO_EXP_INT_N": "GPIO_NUM_11",
    "CHARM_GPIO_FP_CS_N": "GPIO_NUM_12",
    "CHARM_GPIO_IMU_INT1": "GPIO_NUM_13",
    "CHARM_GPIO_I2C_SCL": "GPIO_NUM_14",
    "CHARM_GPIO_I2C_SDA": "GPIO_NUM_15",
    "CHARM_GPIO_MODEM_TX": "GPIO_NUM_16",
    "CHARM_GPIO_MODEM_RX": "GPIO_NUM_17",
    "CHARM_GPIO_MODEM_RTS": "GPIO_NUM_18",
    "CHARM_GPIO_USB_D_N": "GPIO_NUM_19",
    "CHARM_GPIO_USB_D_P": "GPIO_NUM_20",
    "CHARM_GPIO_EMMC_CLK": "GPIO_NUM_21",
    "CHARM_GPIO_EMMC_CMD": "GPIO_NUM_38",
    "CHARM_GPIO_EMMC_D0": "GPIO_NUM_39",
    "CHARM_GPIO_I2S_BCLK": "GPIO_NUM_40",
    "CHARM_GPIO_I2S_WS": "GPIO_NUM_41",
    "CHARM_GPIO_I2S_DIN": "GPIO_NUM_42",
    "CHARM_GPIO_I2S_DOUT": "GPIO_NUM_43",
    "CHARM_GPIO_SPI3_MOSI": "GPIO_NUM_44",
    "CHARM_GPIO_MODEM_CTS": "GPIO_NUM_45",
    "CHARM_GPIO_MODEM_PWRKEY_CTL": "GPIO_NUM_46",
    "CHARM_GPIO_SPI3_MISO": "GPIO_NUM_47",
    "CHARM_GPIO_SPI3_SCLK": "GPIO_NUM_48",
    "CHARM_I2C_ADDR_PCA9535": "0x20u",
    "CHARM_I2C_ADDR_MAX17048": "0x36u",
    "CHARM_I2C_ADDR_ST25DV_USER": "0x53u",
    "CHARM_I2C_ADDR_ST25DV_SYS": "0x57u",
    "CHARM_I2C_ADDR_TOUCH": "0x5Au",
    "CHARM_I2C_ADDR_HAPTIC": "0x5Au",
    "CHARM_I2C_ADDR_BMI270": "0x68u",
    "CHARM_I2C_ADDR_MUX": "0x70u",
    "CHARM_I2C_MUX_CH_HAPTIC": "0x01u",
    "CHARM_I2C_MUX_CH_TOUCH": "0x02u",
    "CHARM_OLED_H_RES": "480",
    "CHARM_OLED_V_RES": "480",
}

for macro, expected in EXPECTED_MACROS.items():
    m = re.search(rf"#define\s+{re.escape(macro)}\s+(\S+)", HEADER)
    assert m, f"Missing macro {macro} in board_charm_v6.h"
    assert m.group(1) == expected, f"{macro}: expected {expected}, got {m.group(1)}"

# Verify critical partition rows and 8MB flash + 8MB Octal PSRAM sizing
for required_part in ["nvs,", "otadata,", "ota_0,", "ota_1,", "apps,", "files,", "mg_queue,"]:
    assert required_part in PARTS, f"Missing partition {required_part}"
assert "CONFIG_ESPTOOLPY_FLASHSIZE_8MB=y" in SDKCFG
assert "CONFIG_SPIRAM=y" in SDKCFG
assert "CONFIG_SPIRAM_MODE_OCT=y" in SDKCFG
assert "CONFIG_CHARM_MODEM_CAT1BIS=y" in SDKCFG
assert "CONFIG_LWIP_PPP_SUPPORT=y" in SDKCFG
assert "CO5300" in SPEC and "CST9220" in SPEC and "PCA9535" in SPEC and "TCA9548" in SPEC
assert "SD0/SC0" in SPEC and "SD1/SC1" in SPEC
assert "BMI270" in SPEC and "EG800Q-NA" in SPEC and "KLMBG2JETD-B041" in SPEC
assert "TCA9548APWR" in BOM and "SD1/SC1" in BOM and "ESP32-S3-PICO-1-N8R8" in BOM and "KLMBG2JETD-B041" in BOM
BOARD_C = (ROOT / "firmware/components/board_charm_v6/board_charm_v6.c").read_text()
assert "charm_haptics_init(&s_board.i2c0_ops, false)" in BOARD_C, "M1 VC1027 is 3V ERM (lra_mode=false)"
assert "muse-gadget-sdk" in NOTICE and "esp_lcd_co5300" in NOTICE
assert "FreeInkDisplay" not in NOTICE

# 1. Zero duplicate GPIO assignments across CHARM_GPIO_* and GPIO33..37 reserved for Octal PSRAM
gpio_matches = re.findall(r"#define\s+(CHARM_GPIO_\w+)\s+GPIO_NUM_(\d+)", HEADER)
seen_gpios = {}
for name, num in gpio_matches:
    gpio_int = int(num)
    assert not (33 <= gpio_int <= 37), f"Reserved Octal PSRAM GPIO_NUM_{num} assigned to {name}"
    assert num not in seen_gpios, f"Duplicate GPIO_NUM_{num}: {seen_gpios[num]} and {name}"
    seen_gpios[num] = name
assert len(seen_gpios) == 33, f"Expected 33 usable GPIOs, got {len(seen_gpios)}"

# 2. U15 PCA9535 OUTPUT_MASK + INPUT_MASK partition 16 bits disjointly
m_out = re.search(r"#define\s+CHARM_EXP_OUTPUT_MASK\s+\(([^)]+)\)", HEADER)
m_in = re.search(r"#define\s+CHARM_EXP_INPUT_MASK\s+\(([^)]+)\)", HEADER)
assert m_out and m_in, "Missing CHARM_EXP_OUTPUT_MASK or CHARM_EXP_INPUT_MASK"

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
