# Charm Option B (`v6` Square OLED — Opt 2D Rev A Baseline) Firmware Delta (`docs/firmware-v6-delta.md`)

_Defines the hardware-to-firmware seam deltas between Option A (`v5` `docs/firmware-architecture.md` / `board_charm.h`) and Option B Tier 3 (`v6 / Opt 2D` `docs/board-spec-v6-square.md`). Target toolchain remains ESP-IDF `v6.0.x` + non-forking `facebookincubator/muse-gadget-sdk` `project.cmake`._

---

## 1. Board Header (`board_charm_v6.h`)

Key pin & driver changes vs `v5` (and `v19`):
- **SoC & Quad PSRAM (`ESP32-S3FN8` + `APS6404L-3SQR-ZR`):** Replaces `ESP32-S3-PICO-1-N8R8` Octal PSRAM with `ESP32-S3FN8` (`8 MB` internal QSPI Flash, `partitions_muse_8mb.csv`) + external `8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM (`CONFIG_SPIRAM_MODE_QUAD=y`, `CONFIG_SPIRAM_SPEED_80M=y`). Freeing `GPIO33–37` at `3.3 V` plus dropping `UART1 RTS/CTS` (`2-wire` `TX/RX`) provides **`38` usable GPIOs**: `GPIO1 = SW4_PWR_N` (dedicated native RTC wake), `12` `OV2640` DVP pins, and dedicated `SPI3_HOST` (`GPIO2` `MOSI`, `GPIO18` `MISO`, `GPIO45` `SCLK` `10 kΩ` PD) for `FP1` with zero `SPI2` bus sharing!
- **Display `SPI2_HOST` (`CO5300` QSPI):** Dedicated `SPI2_HOST` (`D0..D3` `GPIO4..7`, `CS` `GPIO8`, `SCLK` `GPIO9`), completely isolated from `FP1`.
- **Direct 8-Bit DVP Camera (`OV2640` via `LCD_CAM`, Zero `HX6538-A`):** Eliminates `camera_sscma.c` / `HX6538-A` in favor of native `espressif/esp32-camera` (`OV2640`) on `LCD_CAM` (`D0..D7` on `GPIO3,10,12,33..36,46`, `XCLK` `GPIO48`, `PCLK` `GPIO47`, `VSYNC` `GPIO37`, `HREF` `GPIO44`) with `CAM_PWDN` (`U26 P0.4`) & `CAM_RST_N` (`U26 P0.5`). `SCCB` (`0x30`) sits behind **`U25` `TCA9548APWR` Channel 1 (`0x70` -> write `0x02`)** so unpowered `OV2640` (`CAM_PWR_EN = 0`) never back-powers or clamps `I2C0`.
- **Storage (`SDMMC_HOST_SLOT_1` 1-bit):** Replaces `SDSPI` microSD (`J4`) with soldered **`32 GB` eMMC (`U_EMMC` `KLMBG2JETD-B041`)** on `GPIO21` (`CLK`), `GPIO38` (`CMD`), `GPIO39` (`D0`) at `40 MHz` (`5 MB/s`).
- **Native USB-Serial/JTAG console:** `GPIO19/20` handles console & flashing; `GPIO43/44` are reclaimed for `I2S_DOUT` and `CAM_HREF`.
- **Dual I2C Expanders (`U15 @ 0x20` + `U26 @ 0x21`, wired-OR `INT# -> GPIO11`):**
  - `SW4_PWR_N` stays on **dedicated native RTC-wake `GPIO1`** (`10 kΩ` PU).
  - `SW1_TALK_N` (`U26 P0.0`), `SW2_SNAP_N` (`U26 P0.1`), `MODEM_PWRKEY_CTL` (`U26 P0.2`), `FP_CS_N` (`U26 P0.3`), `CAM_PWDN` (`U26 P0.4`), and `CAM_RST_N` (`U26 P0.5`) live on `U26`; `SW1`/`SW2` wake via open-drain wired-OR `GPIO11` (`EXP_INT_N`).

```c
// board_charm_v6.h — ESP32-S3FN8 + APS6404L-3SQR-ZR (Quad PSRAM; GPIO33-37 free @ 3.3V)
#pragma once

// Buttons & Wake (GPIO1 dedicated Power RTC wake; GPIO11 wired-OR U15+U26 INT#)
#define CHARM_GPIO_BOOT_PAD          0
#define CHARM_GPIO_SW4_PWR_N         1   // Dedicated native RTC wake (POWER)
#define CHARM_GPIO_EXP_INT_N         11  // Wired-OR open-drain U15 (0x20) + U26 (0x21) INT#
#define CHARM_GPIO_IMU_INT1          13  // U10 BMI270 WoM RTC wake

// Display QSPI (Dedicated SPI2_HOST — CO5300 480x480 AMOLED)
#define CHARM_OLED_SPI_HOST          SPI2_HOST
#define CHARM_GPIO_OLED_D0           4
#define CHARM_GPIO_OLED_D1           5
#define CHARM_GPIO_OLED_D2           6
#define CHARM_GPIO_OLED_D3           7
#define CHARM_GPIO_OLED_CS_N         8   // 10k PU
#define CHARM_GPIO_OLED_SCLK         9
#define CHARM_OLED_H_RES             480
#define CHARM_OLED_V_RES             480

// Top-edge FP1 (Dedicated SPI3_HOST; FP_CS_N on U26 P0.3)
#define CHARM_FP_SPI_HOST            SPI3_HOST
#define CHARM_GPIO_SPI3_MOSI         2
#define CHARM_GPIO_SPI3_MISO         18  // 10k PU (freed by dropping UART1 RTS/CTS)
#define CHARM_GPIO_SPI3_SCLK         45  // 10k PD strapping pin (VDD_SPI = 3.3V; Mode 0 idles 0)

// Direct 8-bit DVP Camera (J6 OV2640 via ESP32-S3 LCD_CAM; SCCB behind U25 Ch1)
#define CHARM_GPIO_CAM_D0            3   // Y2 (JTAG strap safe: OV2640 off at boot)
#define CHARM_GPIO_CAM_D1            10  // Y3
#define CHARM_GPIO_CAM_D2            12  // Y4
#define CHARM_GPIO_CAM_D3            33  // Y5
#define CHARM_GPIO_CAM_D4            34  // Y6
#define CHARM_GPIO_CAM_D5            35  // Y7
#define CHARM_GPIO_CAM_D6            36  // Y8
#define CHARM_GPIO_CAM_D7            46  // Y9 (10k PD strapping pin; OV2640 off at boot -> 0)
#define CHARM_GPIO_CAM_VSYNC         37
#define CHARM_GPIO_CAM_HREF          44
#define CHARM_GPIO_CAM_PCLK          47
#define CHARM_GPIO_CAM_XCLK          48
#define CHARM_CAM_XCLK_FREQ_HZ       20000000

// Shared I2C0 (400 kHz — 0 conflicts)
#define CHARM_GPIO_I2C_SCL           14
#define CHARM_GPIO_I2C_SDA           15
#define CHARM_I2C_ADDR_EXP1          0x20  // U15 PCA9535AHF,128 #1 (A0=0)
#define CHARM_I2C_ADDR_EXP2          0x21  // U26 PCA9535AHF,128 #2 (A0=1)
#define CHARM_I2C_ADDR_FUEL_GAUGE    0x36  // U6 MAX17048G+T10
#define CHARM_I2C_ADDR_NFC_USER      0x53  // U11 ST25DV04KC user memory
#define CHARM_I2C_ADDR_NFC_SYS       0x57  // U11 ST25DV04KC system memory
#define CHARM_I2C_ADDR_TOUCH         0x5A  // TP1 CST9220 behind U25 SD2/SC2 (ch 2 = 0x04)
#define CHARM_I2C_ADDR_IMU           0x68  // U10 BMI270
#define CHARM_I2C_ADDR_MUX           0x70  // U25 TCA9548APWR (all ch off at POR)
#define CHARM_I2C_ADDR_HAPTIC        0x5A  // U12 DRV2605L behind U25 SD0/SC0 (ch 0 = 0x01)
#define CHARM_I2C_ADDR_OV2640        0x30  // J6 OV2640 SCCB behind U25 SD1/SC1 (ch 1 = 0x02)
#define CHARM_I2C_MUX_CH_HAPTIC      0x01
#define CHARM_I2C_MUX_CH_CAM         0x02
#define CHARM_I2C_MUX_CH_TOUCH       0x04

// Cellular Cat-1 bis 2-wire UART1 (Quectel EG800Q-NA via U17 TXU0204PWR; RTS/CTS dropped)
#define CHARM_MODEM_UART_NUM         UART_NUM_1
#define CHARM_GPIO_MODEM_TX          16
#define CHARM_GPIO_MODEM_RX          17

// Native USB-C
#define CHARM_GPIO_USB_DN            19
#define CHARM_GPIO_USB_DP            20

// Soldered 32GB eMMC (SDMMC 1-bit @ 40 MHz)
#define CHARM_GPIO_EMMC_CLK          21
#define CHARM_GPIO_EMMC_CMD          38
#define CHARM_GPIO_EMMC_D0           39

// Full-duplex I2S0 (ICS-43434 + MAX98357A)
#define CHARM_GPIO_I2S_BCLK          40
#define CHARM_GPIO_I2S_WS            41
#define CHARM_GPIO_I2S_DIN           42
#define CHARM_GPIO_I2S_DOUT          43

// U15 PCA9535AHF,128 (0x20) bit masks
#define CHARM_EXP1_LCD_RST_N         (1U << 0)   // P0.0
#define CHARM_EXP1_TP_RST_N          (1U << 1)   // P0.1
#define CHARM_EXP1_CAM_PWR_EN        (1U << 2)   // P0.2
#define CHARM_EXP1_CHG_STAT_N        (1U << 3)   // P0.3
#define CHARM_EXP1_MODEM_EN          (1U << 4)   // P0.4
#define CHARM_EXP1_DISP_PWR_EN       (1U << 5)   // P0.5 (replaces FL_EN)
#define CHARM_EXP1_MODEM_RST_CTL     (1U << 6)   // P0.6
#define CHARM_EXP1_FP_PWR_EN         (1U << 7)   // P0.7
#define CHARM_EXP1_AMP_SD_N          (1U << 8)   // P1.0
#define CHARM_EXP1_FP_IRQ_N          (1U << 9)   // P1.1
#define CHARM_EXP1_SPARE_12          (1U << 10)  // P1.2 (spare)
#define CHARM_EXP1_TP_INT_N          (1U << 11)  // P1.3
#define CHARM_EXP1_SW3_LOCK_N        (1U << 12)  // P1.4
#define CHARM_EXP1_SW3_MICOFF_N      (1U << 13)  // P1.5
#define CHARM_EXP1_MODEM_RI_N        (1U << 14)  // P1.6
#define CHARM_EXP1_MODEM_STATUS      (1U << 15)  // P1.7

// U26 PCA9535AHF,128 (0x21) bit masks
#define CHARM_EXP2_SW1_TALK_N        (1U << 0)   // P0.0 (10k PU -> U26 INT# -> GPIO11)
#define CHARM_EXP2_SW2_SNAP_N        (1U << 1)   // P0.1 (10k PU -> U26 INT# -> GPIO11)
#define CHARM_EXP2_MODEM_PWRKEY_CTL  (1U << 2)   // P0.2 (100k PD -> Q3)
#define CHARM_EXP2_FP_CS_N           (1U << 3)   // P0.3 (10k PU -> J7 FP1 CS#)
#define CHARM_EXP2_CAM_PWDN          (1U << 4)   // P0.4 (10k PD -> J6 OV2640 PWDN)
#define CHARM_EXP2_CAM_RST_N         (1U << 5)   // P0.5 (10k PD -> J6 OV2640 RESET#)
```

---

## 2. Display (`esp_lcd_co5300` + `CST9220` + `muse_board_t` / `muse_lcd_bands.c`)

- **Managed Components (`muse/idf_component.yml`, aligned to upstream `muse-gadget-sdk`):**
  - `espressif/esp_lcd_co5300: "^2.2.0"`
  - `espressif/esp_lcd_touch_cst9220: "^0.1"` *(used by `board_esp_mosaico.c`; or `waveshare/esp_lcd_touch_cst9217: "^1.0.4"` for `waveshare_s3_216`)*
  - `espressif/esp_lvgl_adapter: "0.6.4"` + `lvgl/lvgl: "9.5.0"`
  - `espressif/bmi270_sensor: "==0.4.1"` (`CONFIG_MUSE_BMI270_DRIVER=y`)
- **Power-On & Reset Sequencing:**
  1. Assert `CHARM_EXP1_DISP_PWR_EN = 1` (`U24` turns on `VCC3V3`), wait `10 ms`.
  2. Pulse `CHARM_EXP1_LCD_RST_N = 0 -> 1` (`20 ms` low, `120 ms` recovery) and `CHARM_EXP1_TP_RST_N = 0 -> 1`.
  3. Initialize `SPI2_HOST` in QSPI mode (`40 MHz` default, `RGB565`, `480 × 480`, `frame_x_align = 4` per `CO5300` in `board_esp_mosaico.c`).
  4. Brightness uses MIPI DCS command `0x51` (`set_brightness` hook — zero LEDC PWM pin needed).
- **Upstream `muse_board_t` C Vtable & Banded Framebuffer (`muse_board.h` / `muse_lcd_bands.c`):**
  - Implement `muse_board_get()` returning a `muse_board_t` struct matching `board_waveshare_s3_216.c` & `board_esp_mosaico.c`:
    - Lifecycle & power: `.init`, `.safe_init`, `.safe_key`, `.safe_display_off`, `.read_power`, `.power_off`
    - Display & LVGL: `.display_start`, `.display_lock`, `.display_unlock`, `.set_brightness`, `.panel_sleep`, `.display_pause`, plus `muse_lcd_bands_register(disp_cfg, 120, 480 * 8 * 2)` (`DRAW_BUF_LINES = 120`, 4 bands in internal DMA SRAM) wired to `.draw_frame = muse_lcd_bands_frame`, `.draw_windows = muse_lcd_bands_windows`, `.panel_writes = muse_lcd_bands_writes`, `.panel_stack_free = muse_lcd_bands_stack_free`
    - Audio & buttons: `.audio_init`, `.poll_buttons`, `.wait_buttons`
- **Haptic, Camera & Touch `U25` (`TCA9548APWR` @ `0x70`) Mux Seams:** Because `TP1` (`CST9220`) and `U12` (`DRV2605L`) share `0x5A`, `OV2640` (`0x30`) is power-gated when `CAM_PWR_EN = 0`, and `TCA9548APWR` is a passive pass-FET switch, all three sit on disjoint `U25` channels serialized under `s_i2c0.lock`:
  - Haptic writes select `U25` Channel 0 (`0x01` -> `0x70`), write `U12` (`0x5A`), and restore the default mask (`CHARM_I2C_MUX_CH_TOUCH` `0x04` while display is active, `0x00` in sleep).
  - Camera `SCCB` init/register writes assert `CHARM_EXP1_CAM_PWR_EN = 1`, drive `CHARM_EXP2_CAM_PWDN = 0` + `CHARM_EXP2_CAM_RST_N = 1`, select `U25` Channel 1 (`0x02` -> `0x70`), configure `OV2640` (`0x30`), and restore the default mask (`0x04` or `0x00`).
  - Touch reads select `U25` Channel 2 (`0x04` -> `0x70`), read `TP1` (`0x5A`), and keep `s_i2c0.lock` held across the full bracket.

---

## 3. Cellular Cat-1 bis Profile (`EG800Q-NA` + `esp_modem`)

- **Driver:** `esp_modem` DCE configured for **Quectel generic/EG800Q (`ESP_MODEM_DEVICE_CUSTOM` or `BG96`/`EC20` AT superset, `2-wire` `UART1` `TX/RX` @ `115200–460800 bps`; `RTS/CTS` dropped in Opt 2D to free `GPIO18` & `GPIO45` for `FP1` `SPI3_HOST`)**.
- **Power-On Sequence (`EG800Q-NA`):**
  1. Drive `CHARM_EXP1_MODEM_EN = 1` (`U8` `3.8 V` + `U13` `TPS22965` slew-limited turn-on).
  2. Hold `CHARM_EXP2_MODEM_PWRKEY_CTL = 1` (`U26 P0.2` -> `Q3` pulls `PWRKEY` low) for `500–800 ms`, release, and poll `CHARM_EXP1_MODEM_STATUS == 1` (`~2.5 s`).
- **Radio & Coexistence Policy:** Retain Option A's **cellular hard-OFF on stable Wi-Fi** (`2 min` absent hysteresis to boot `EG800Q-NA`, `5 min` stable Wi-Fi to issue `AT+QPOWD` + drop `MODEM_EN`). When away from Wi-Fi, use `AT+QSCLK=1` light sleep (`4.5 mA` idle / `0.06 mA` `CFUN=0`) with `MODEM_RI_N` (`U15 P1.6`) waking ESP32-S3 on incoming PPPoS/MQTT traffic; `460.8 kbps` `2-wire` UART1 with DMA RX ring handles Cat-1 bis bursts cleanly.

---

## 4. Partition Table (`partitions_muse_8mb.csv`), Quad PSRAM & `32 GB` eMMC Mount

- **`ESP32-S3FN8` (`8 MB` QSPI flash) + `APS6404L-3SQR-ZR` (`8 MB` Quad PSRAM):**
  - Uses `muse-gadget-sdk/esp32/partitions_muse_8mb.csv`:
    - `nvs` (`48 KB`), `otadata` (`8 KB`), `phy_init` (`4 KB`), `ota_0` (`0x3E0000` = `3.875 MB`), `ota_1` (`0x3E0000` = `3.875 MB`), `prod_data` (`4 KB`), `prod_bak` (`4 KB`).
  - `sdkconfig.defaults` sets **`CONFIG_SPIRAM=y`**, **`CONFIG_SPIRAM_MODE_QUAD=y`** (never `OCT`), and **`CONFIG_SPIRAM_SPEED_80M=y`**, giving full `8 MB` PSRAM parity while keeping `GPIO33–37` free at `3.3 V` for `OV2640` DVP.
  - **Delta vs `16 MB` `partitions_muse.csv`:** Internal LittleFS partitions (`apps`, `files`, `mg_queue`) are omitted from SPI flash and mounted instead on **`U_EMMC` (`KLMBG2JETD-B041`, `32 GB`)** via `esp_vfs_fat_sdmmc_mount("/sdcard", &host, &slot_cfg, &mount_cfg)` using `SDMMC_HOST_DEFAULT()` (`slot = SDMMC_HOST_SLOT_1`, `width = 1`, `max_freq_khz = SDMMC_FREQ_HIGHSPEED` `40 MHz`, `flags = 0`).
  - **Camera Driver (`OV2640` DVP via `esp32-camera`):** Uses `PIXFORMAT_JPEG` (`FRAMESIZE_UXGA` / `SVGA` hardware JPEG from `OV2640` directly into PSRAM via `LCD_CAM` DMA) so full `1600×1200` frames fit in `~80–250 KB` without needing `HX6538-A`.
