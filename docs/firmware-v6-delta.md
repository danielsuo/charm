# Charm Option B (`v6` Square OLED) Firmware Delta (`docs/firmware-v6-delta.md`)

_Defines the hardware-to-firmware seam deltas between Option A (`v5` `docs/firmware-architecture.md` / `board_charm.h`) and Option B Tier 3 (`v6` `docs/board-spec-v6-square.md`). Target toolchain remains ESP-IDF `v6.0.x` + non-forking `facebookincubator/muse-gadget-sdk` `project.cmake`._

---

## 1. Board Header (`board_charm_v6.h`)

Key pin changes vs `v5`:
- **Display (`SPI2_HOST` QSPI):** Moves from `UC8253` 1-bit SPI + `EPD_DC`/`EPD_BUSY` to **`CO5300` QSPI** (`D0..D3` on `GPIO4..7`, `CS` `GPIO8`, `SCLK` `GPIO9`), removing `EPD_BUSY`, `EPD_DC`, and `FL_PWM` (`GPIO21`).
- **Storage (`SDMMC_HOST_SLOT_1` 1-bit):** Replaces `SDSPI` microSD (`J4`) with soldered **`32 GB` eMMC (`U_EMMC` `KLMBG2JETD-B041`)** on `GPIO21` (`CLK`), `GPIO38` (`CMD`), `GPIO39` (`D0`) at `40 MHz` (`5 MB/s`), freeing `SPI2_HOST` exclusively for `DISP1` QSPI DMA.
- **Vision & Fingerprint (`SPI3_HOST`):** `HX6538-A` camera bridge (`camera_sscma.c`) + top-edge `FP1` SPI strip share `SPI3_HOST` (`MOSI` `GPIO44`, `MISO` `GPIO47`, `SCLK` `GPIO48`, `CAM_CS_N` `GPIO10`, `FP_CS_N` `GPIO12`). *(Default `v6` uses the bare SPI edge strip on shared `SPI3`; substituting an off-the-shelf UART module requires dedicating two non-SPI GPIOs to `UART2`.)*
- **Native USB-Serial/JTAG console:** `GPIO19/20` handles console & flashing; `GPIO43/44` are reclaimed for `I2S_DOUT` and `SPI3_MOSI`.
- **Expander (`U15` `PCA9535AHF,128` @ `0x20`, `INT# -> GPIO11`):** `P0.5` becomes `DISP_PWR_EN` (`U24 TPS22916BYFPR`), `P1.3` becomes `TP_INT_N` (`CST9220`), `P1.1` becomes `FP_IRQ_N`.

```c
// board_charm_v6.h — ESP32-S3-PICO-1-N8R8 (GPIO33-37 reserved for Octal PSRAM)
#pragma once

// Buttons (RTC wake capable)
#define CHARM_GPIO_BOOT_PAD          0
#define CHARM_GPIO_SW1_TALK_N        1
#define CHARM_GPIO_SW2_SNAP_N        2
#define CHARM_GPIO_SW4_PWR_N         3

// Display QSPI (SPI2_HOST — CO5300 480x480 AMOLED)
#define CHARM_OLED_SPI_HOST          SPI2_HOST
#define CHARM_GPIO_OLED_D0           4
#define CHARM_GPIO_OLED_D1           5
#define CHARM_GPIO_OLED_D2           6
#define CHARM_GPIO_OLED_D3           7
#define CHARM_GPIO_OLED_CS_N         8
#define CHARM_GPIO_OLED_SCLK         9
#define CHARM_OLED_H_RES             480
#define CHARM_OLED_V_RES             480

// Shared SPI3_HOST (HX6538-A SSCMA camera + Top-edge FP1 SPI strip)
#define CHARM_AUX_SPI_HOST           SPI3_HOST
#define CHARM_GPIO_CAM_CS_N          10
#define CHARM_GPIO_FP_CS_N           12
#define CHARM_GPIO_SPI3_MOSI         44
#define CHARM_GPIO_SPI3_MISO         47
#define CHARM_GPIO_SPI3_SCLK         48

// Shared I2C0 (400 kHz: TP1 CST9220 0x5A, MAX17048 0x36, BMI270 0x68, ST25DV04KC 0x53/57, PCA9535A 0x20, TCA9548A 0x70 -> DRV2605L 0x5A on Ch0)
#define CHARM_GPIO_EXP_INT_N         11
#define CHARM_GPIO_IMU_INT1          13
#define CHARM_GPIO_I2C_SCL           14
#define CHARM_GPIO_I2C_SDA           15
#define CHARM_I2C_ADDR_TOUCH         0x5A  // Direct on I2C0
#define CHARM_I2C_ADDR_MUX           0x70  // U25 TCA9548APWR (all ch off at POR)
#define CHARM_I2C_ADDR_HAPTIC        0x5A  // U12 DRV2605L behind U25 SD0/SC0 (ch 0)

// Cellular Cat-1 bis UART1 (Quectel EG800Q-NA via TXU0204/TXU0102)
#define CHARM_MODEM_UART_NUM         UART_NUM_1
#define CHARM_GPIO_MODEM_TX          16
#define CHARM_GPIO_MODEM_RX          17
#define CHARM_GPIO_MODEM_RTS         18
#define CHARM_GPIO_MODEM_CTS         45  // 10k PD strapping pin
#define CHARM_GPIO_MODEM_PWRKEY_CTL  46  // 100k PD strapping pin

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
#define CHARM_EXP_LCD_RST_N          (1U << 0)   // P0.0
#define CHARM_EXP_TP_RST_N           (1U << 1)   // P0.1
#define CHARM_EXP_CAM_PWR_EN         (1U << 2)   // P0.2
#define CHARM_EXP_CHG_STAT_N         (1U << 3)   // P0.3
#define CHARM_EXP_MODEM_EN           (1U << 4)   // P0.4
#define CHARM_EXP_DISP_PWR_EN        (1U << 5)   // P0.5 (replaces FL_EN)
#define CHARM_EXP_MODEM_RST_CTL      (1U << 6)   // P0.6
#define CHARM_EXP_FP_PWR_EN          (1U << 7)   // P0.7
#define CHARM_EXP_AMP_SD_N           (1U << 8)   // P1.0
#define CHARM_EXP_FP_IRQ_N           (1U << 9)   // P1.1
#define CHARM_EXP_CAM_SYNC           (1U << 10)  // P1.2
#define CHARM_EXP_TP_INT_N           (1U << 11)  // P1.3 (replaces SD_CD_N)
#define CHARM_EXP_SW3_LOCK_N         (1U << 12)  // P1.4
#define CHARM_EXP_SW3_MICOFF_N       (1U << 13)  // P1.5
#define CHARM_EXP_MODEM_RI_N         (1U << 14)  // P1.6
#define CHARM_EXP_MODEM_STATUS       (1U << 15)  // P1.7
```

---

## 2. Display (`esp_lcd_co5300` + `CST9220` + `muse_board_t` / `muse_lcd_bands.c`)

- **Managed Components (`muse/idf_component.yml`, aligned to upstream `muse-gadget-sdk`):**
  - `espressif/esp_lcd_co5300: "^2.2.0"`
  - `espressif/esp_lcd_touch_cst9220: "^0.1"` *(used by `board_esp_mosaico.c`; or `waveshare/esp_lcd_touch_cst9217: "^1.0.4"` for `waveshare_s3_216`)*
  - `espressif/esp_lvgl_adapter: "0.6.4"` + `lvgl/lvgl: "9.5.0"`
  - `espressif/bmi270_sensor: "==0.4.1"` (`CONFIG_MUSE_BMI270_DRIVER=y`)
- **Power-On & Reset Sequencing:**
  1. Assert `CHARM_EXP_DISP_PWR_EN = 1` (`U24` turns on `VCC3V3`), wait `10 ms`.
  2. Pulse `CHARM_EXP_LCD_RST_N = 0 -> 1` (`20 ms` low, `120 ms` recovery) and `CHARM_EXP_TP_RST_N = 0 -> 1`.
  3. Initialize `SPI2_HOST` in QSPI mode (`40 MHz` default, `RGB565`, `480 × 480`, `frame_x_align = 4` per `CO5300` in `board_esp_mosaico.c`).
  4. Brightness uses MIPI DCS command `0x51` (`set_brightness` hook — zero LEDC PWM pin needed).
- **Upstream `muse_board_t` C Vtable & Banded Framebuffer (`muse_board.h` / `muse_lcd_bands.c`):**
  - Implement `muse_board_get()` returning a `muse_board_t` struct matching `board_waveshare_s3_216.c` & `board_esp_mosaico.c`:
    - Lifecycle & power: `.init`, `.safe_init`, `.safe_key`, `.safe_display_off`, `.read_power`, `.power_off`
    - Display & LVGL: `.display_start`, `.display_lock`, `.display_unlock`, `.set_brightness`, `.panel_sleep`, `.display_pause`, plus `muse_lcd_bands_register(disp_cfg, 120, 480 * 8 * 2)` (`DRAW_BUF_LINES = 120`, 4 bands in internal DMA SRAM) wired to `.draw_frame = muse_lcd_bands_frame`, `.draw_windows = muse_lcd_bands_windows`, `.panel_writes = muse_lcd_bands_writes`, `.panel_stack_free = muse_lcd_bands_stack_free`
    - Audio & buttons: `.audio_init`, `.poll_buttons`, `.wait_buttons`
- **Haptic Mux Seam (`U25 TCA9548APWR` @ `0x70`):** Because `TP1` (`CST9220`) and `U12` (`DRV2605L`) share `0x5A`, `TP1` remains directly on `I2C0` while haptic transactions select `U25` channel 0 (`0x01` written to `0x70`), write `U12` (`0x5A`), and deselect (`0x00` written to `0x70`) under a shared `I2C0` mutex so `TP1` polling never sees `U12`.

---

## 3. Cellular Cat-1 bis Profile (`EG800Q-NA` + `esp_modem`)

- **Driver:** `esp_modem` DCE configured for **Quectel generic/EG800Q (`ESP_MODEM_DEVICE_CUSTOM` or `BG96`/`EC20` AT superset, `UART1` @ `115200 -> 921600 bps`, 4-wire RTS/CTS)**.
- **Power-On Sequence (`EG800Q-NA`):**
  1. Drive `CHARM_EXP_MODEM_EN = 1` (`U8` `3.8 V` + `U13` `TPS22965` slew-limited turn-on).
  2. Hold `CHARM_GPIO_MODEM_PWRKEY_CTL = 1` (`Q3` pulls `PWRKEY` low) for `500–800 ms`, release, and poll `CHARM_EXP_MODEM_STATUS == 1` (`~2.5 s`).
- **Radio & Coexistence Policy:** Retain Option A's **cellular hard-OFF on stable Wi-Fi** (`2 min` absent hysteresis to boot `EG800Q-NA`, `5 min` stable Wi-Fi to issue `AT+QPOWD` + drop `MODEM_EN`). When away from Wi-Fi, use `AT+QSCLK=1` light sleep (`4.5 mA` idle / `0.06 mA` `CFUN=0`) with `MODEM_RI_N` (`U15 P1.6`) waking ESP32-S3 on incoming PPPoS/MQTT traffic; `4-wire` RTS/CTS prevents `921.6 kbps` UART overruns during `10/5 Mbps` bursts.

---

## 4. Partition Table (`partitions_muse_8mb.csv`) & `32 GB` eMMC Mount

- **`ESP32-S3-PICO-1-N8R8` (`8 MB` QSPI flash):** Uses `muse-gadget-sdk/esp32/partitions_muse_8mb.csv`:
  - `nvs` (`48 KB`), `otadata` (`8 KB`), `phy_init` (`4 KB`), `ota_0` (`0x3E0000` = `3.875 MB`), `ota_1` (`0x3E0000` = `3.875 MB`), `prod_data` (`4 KB`), `prod_bak` (`4 KB`).
  - **Delta vs `16 MB` `partitions_muse.csv`:** Internal LittleFS partitions (`apps`, `files`, `mg_queue`) are omitted from SPI flash and mounted instead on **`U_EMMC` (`KLMBG2JETD-B041`, `32 GB`)** via `esp_vfs_fat_sdmmc_mount("/sdcard", &host, &slot_cfg, &mount_cfg)` using `SDMMC_HOST_DEFAULT()` (`slot = SDMMC_HOST_SLOT_1`, `width = 1`, `max_freq_khz = SDMMC_FREQ_HIGHSPEED` `40 MHz`, `flags = 0`).
  - **16 MB SPI Flash Option:** If `CONFIG_MUSE_WASM_APPS` requires internal SPI flash `apps`/`files` partitions from `partitions_muse.csv`, swap `U1` to `ESP32-S3FN8` (`C2913196`) + external `W25Q128JVEIQ` (`C2456297`) at `+48 mm²` PCB area.
