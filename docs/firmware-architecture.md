# Charm Firmware Architecture (`ESP32-S3-PICO-1-N8R8`, `v6` Canonical)

_Derived from `docs/board-spec.md` (`v6` / Option B Tier 3 Square AMOLED) and the Step-1 SDK audit (`aux://kn-021975`). Target hardware: `ESP32-S3-PICO-1-N8R8` (`8 MB` QSPI flash + `8 MB` octal PSRAM, `GPIO33–37` reserved)._

## 1. Upstream SDK, Non-Forking Product Integration & Partition Table

- **Primary SDK:** [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (pinned at `1ed2f5a`, Apache-2.0, **ESP-IDF `v6.0.3`**).
  - **Real upstream integration contracts (verified against `1ed2f5a`):**
    - `esp32/cmake/project.cmake` (non-forking enclosing-project include; sets `EXTRA_COMPONENT_DIRS` to SDK `main/` + `components/` and accepts `PRODUCT_CONTROL_COMPONENT`, `PRODUCT_CONTROL_EXTENSION_HEADER`, `PRODUCT_CONTROL_EXTENSION_IMPL`).
    - `esp32/cmake/esp_lvgl_adapter_fix.cmake` (patches `espressif/esp_lvgl_adapter 0.6.4` pause handshake race at build time without modifying managed files).
    - `esp32/components/muse/muse_board.h` (`muse_board_t` contract + `muse_board_get()`, button edges `MUSE_BTN_*`, overridden cleanly via `-Wl,--wrap=muse_board_get`).
    - `esp32/components/muse/boards/muse_lcd_bands.h` (`muse_lcd_bands_register`, `muse_lcd_bands_frame`, `muse_lcd_bands_windows`, `muse_lcd_bands_writes`, `muse_lcd_bands_stack_free` — 4-band PSRAM draw buffer with 2 fixed internal DMA bounce buffers).
    - `esp32/components/camera/camera_sscma.h` (`Himax HX6538` WiseEye2 SPI bridge, `.reset = NULL` for power-up RC POR).
    - `esp32/components/muse/muse_passcode_core.h` (`muse_passcode_core.c` / `muse_passcode_ui.c` 4-digit PIN lock + exponential backoff).
- **Display & Touch Managed Components (ESP Component Registry):**
  - `espressif/esp_lcd_co5300: "^2.2.0"` (`480 × 480` QSPI `RGB565` AMOLED, 4-column / 2-row window rounder, DCS `0x51` brightness, `SLPIN`/`SLPOUT` `0x10`/`0x11`).
  - `waveshare/esp_lcd_touch_cst9217: "^1.0.4"` (drives `CST9220` at `I2C0 0x5A` per upstream `waveshare-s3-216.md`, deep-sleep `0xD1 0x05`).
  - `espressif/esp_lvgl_adapter: "0.6.4"` + `lvgl/lvgl: "9.5.0"`.
- **Flash Partition Table (`partitions_charm.csv`, `8 MB`) & `32 GB` eMMC:**
  - `ESP32-S3-PICO-1-N8R8` (`8 MB` QSPI flash) uses `firmware/partitions_charm.csv`: `nvs` (`48 KB`), `otadata` (`8 KB`), `phy_init` (`4 KB`), `ota_0` (`3 MB`), `ota_1` (`3 MB`), `prod_data` (`4 KB`), `prod_bak` (`4 KB`), `apps` (`512 KB` LittleFS), `files` (`512 KB` LittleFS), and `mg_queue` (`0xD0000` = `832 KB`).
  - Soldered **`32 GB` eMMC 5.1 (`U_EMMC` `KLMBG2JETD-B041`)** mounts at `/sdcard` over **`1-bit` SDMMC (`SDMMC_HOST_SLOT_1`, `GPIO21/38/39` @ `40 MHz`)** for large offline camera/voice media spooling (`charm_sdcard_queue.c`).
- **Licensing obligation:** Retaining Apache-2.0 components requires keeping upstream copyright headers and shipping a top-level `NOTICE` file.

## 2. Non-Forking Repository Layout & `board_charm_v6.h` Pin Contract

Per `muse-gadget-sdk/esp32/docs/product-integration.md`, `firmware/` wraps the upstream SDK as a git submodule (zero SDK edits) and passes `PRODUCT_CONTROL_*` before `include(.../esp32/cmake/project.cmake)`:

```text
firmware/
├── CMakeLists.txt
├── sdkconfig.defaults              # ESP32-S3-PICO-1-N8R8, 8MB QIO flash, 8MB Octal PSRAM, partitions_charm.csv
├── third_party/muse-gadget-sdk/    # Git submodule @ 1ed2f5a (unmodified)
└── components/
    ├── charm_product_control/      # __wrap_muse_board_get + PRODUCT_CONTROL_EXTENSION_HEADER/IMPL
    ├── board_charm_v6/             # Board pinout, PCA9535AHF, SPI3, I2C0+TCA9548A+BMI270, eMMC, audio, deep sleep
    │   ├── include/board_charm_v6.h
    │   ├── include/board_charm.h   # Compatibility alias including board_charm_v6.h
    │   ├── board_charm_v6.c        # Pin init, SPI3_HOST init, I2C0 init, U15 shadow reg
    │   ├── expander_pca9535.c      # Atomic bitmask R/W + EXP_INT_N (GPIO11) demux
    │   ├── spi3_bus.c              # Recursive mutex arbitrating HX6538 CAM1 (GPIO10) & FP1 (GPIO12)
    │   ├── i2c0_devices.c          # MAX17048, BMI270, ST25DV04KC, U25 TCA9548A (Ch0 DRV2605L / Ch1 CST9220 @ 0x5A)
    │   ├── storage_emmc.c          # 1-bit SDMMC_HOST_SLOT_1 mount at /sdcard for 32 GB KLMBG2JETD-B041
    │   └── power_policy.c          # Rail gating, VBUS/fuel gauge, deep sleep EXT1 wakeup
    ├── charm_display/              # CO5300 QSPI (SPI2_HOST) + CST9220/9217 + muse_lcd_bands_register
    ├── charm_camera/               # HX6538 SSCMA over SPI3_HOST + /sdcard eMMC spool queue
    ├── charm_cellular/             # EG800Q-NA Cat-1 bis esp_modem PPPoS default (SIM7080G selectable)
    ├── charm_fingerprint/          # Top-edge bare SPI FP1 strip (SPI3_HOST, CS=GPIO12, P0.7/P1.1)
    └── charm_auth/                 # SW3 LOCK/LIVE/MIC-OFF + FP1 + muse_passcode_core.c PIN fallback
```

### `board_charm_v6.h` Pin Header Contract (`33` usable GPIOs; `GPIO33–37` reserved for Octal PSRAM)

```c
#pragma once
/* Buttons (RTC wake capable) */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0
#define CHARM_GPIO_BTN_TALK_N        GPIO_NUM_1   /* SW1 TALK, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_SNAP_N        GPIO_NUM_2   /* SW2 SNAP, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_3   /* SW4 POWER, RTC wake, JTAG strap=1 */

/* Display QSPI (SPI2_HOST — dedicated to CO5300 480x480 AMOLED) */
#define CHARM_GPIO_OLED_D0           GPIO_NUM_4
#define CHARM_GPIO_OLED_D1           GPIO_NUM_5
#define CHARM_GPIO_OLED_D2           GPIO_NUM_6
#define CHARM_GPIO_OLED_D3           GPIO_NUM_7
#define CHARM_GPIO_OLED_CS_N         GPIO_NUM_8
#define CHARM_GPIO_OLED_SCLK         GPIO_NUM_9

/* Shared SPI3_HOST (HX6538-A SSCMA camera + Top-edge FP1 SPI strip) */
#define CHARM_GPIO_CAM_CS_N          GPIO_NUM_10  /* SPI3 CS0 -> HX6538-A */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_11  /* U15 PCA9535AHF INT#, RTC wake */
#define CHARM_GPIO_FP_CS_N           GPIO_NUM_12  /* SPI3 CS1 -> FP1 SPI strip */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_13  /* U10 BMI270 INT1 WoM, RTC wake */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_14  /* Shared I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_15  /* Shared I2C0 400kHz, ext 4.7k PU */

/* Cellular Cat-1 bis UART1 (Quectel EG800Q-NA via TXU0204/TXU0102) */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_16
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_17
#define CHARM_GPIO_MODEM_RTS         GPIO_NUM_18
#define CHARM_GPIO_USB_D_N           GPIO_NUM_19  /* USB-C D- (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_USB_D_P           GPIO_NUM_20  /* USB-C D+ (USB Serial/JTAG + OTG) */

/* Soldered 32GB eMMC (SDMMC 1-bit @ 40 MHz) */
#define CHARM_GPIO_EMMC_CLK          GPIO_NUM_21
#define CHARM_GPIO_EMMC_CMD          GPIO_NUM_38
#define CHARM_GPIO_EMMC_D0           GPIO_NUM_39

/* Full-duplex I2S0 (ICS-43434 + MAX98357A) */
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_40
#define CHARM_GPIO_I2S_WS            GPIO_NUM_41
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_42
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_43  /* Reclaimed U0TXD */

/* Shared SPI3_HOST & Modem Strapping/Flow */
#define CHARM_GPIO_SPI3_MOSI         GPIO_NUM_44  /* Reclaimed U0RXD */
#define CHARM_GPIO_MODEM_CTS         GPIO_NUM_45  /* Strapping VDD_SPI: ext 10k PD */
#define CHARM_GPIO_MODEM_PWRKEY_CTL  GPIO_NUM_46  /* Strapping LOG_MSG: ext 100k PD -> Q3 */
#define CHARM_GPIO_SPI3_MISO         GPIO_NUM_47
#define CHARM_GPIO_SPI3_SCLK         GPIO_NUM_48

/* U15 PCA9535AHF,128 (0x20) Expander Bit Masks */
#define CHARM_EXP_LCD_RST_N          (1u << 0)   /* P0.0 Out: CO5300 RESET# */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out: CST9220 RESET# */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out: U18/U20/U21/U22, 100k PD */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In : U5 BQ24074 CHG#, 100k PU */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out: U8 EN + U13 ON, 100k PD */
#define CHARM_EXP_DISP_PWR_EN        (1u << 5)   /* P0.5 Out: U24 TPS22916 DISP1 3.3V gate */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out: Q4 gate -> U3 RESET_N */
#define CHARM_EXP_FP_PWR_EN          (1u << 7)   /* P0.7 Out: Q6->Q5 -> FP1 VCC */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out: U9 MAX98357A SD_MODE# */
#define CHARM_EXP_FP_IRQ_N           (1u << 9)   /* P1.1 In : J7 FP1 finger detect / IRQ */
#define CHARM_EXP_CAM_SYNC           (1u << 10)  /* P1.2 In : U16 HX6538 GPIO_INT */
#define CHARM_EXP_TP_INT_N           (1u << 11)  /* P1.3 In : TP1 CST9220 INT# */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In : SW3 Pos1 LOCK */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In : SW3 Pos3 MIC-OFF */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In : U3 RI (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In : U3 STATUS (via U23 TXU0102) */
```

## 3. Shared Bus & Hardware Arbitration (`board_charm_v6`)

### 3.1 Dedicated `SPI2_HOST` QSPI (`DISP1`) vs Shared `SPI3_HOST` (`CAM1` + `FP1`)
- **`SPI2_HOST` (QSPI, `GPIO4–9`):** Dedicated exclusively to `DISP1` (`CO5300` `480×480` AMOLED @ `40 MHz`) with `muse_lcd_bands_register(disp_cfg, 120, 480 * 8 * 2)` (`4` bands in PSRAM, `2` fixed `7.5 KB` internal DMA buffers) and `round_area` (`x1 &= ~3`, `x2 |= 3`, `y1 &= ~1`, `y2 |= 1`).
- **`SPI3_HOST` (Shared, `GPIO44/47/48`):** `board_charm_v6.c` initializes `SPI3_HOST` once and `spi3_bus.c` serializes `CHARM_SPI3_DEV_CAM` (`GPIO10` `CAM_CS_N`, `12 MHz` `HX6538-A`) and `CHARM_SPI3_DEV_FP` (`GPIO12` `FP_CS_N`, top-edge bare SPI strip `FP1`) via a recursive mutex.
- **`SDMMC_HOST_SLOT_1` (`1-bit`, `GPIO21/38/39`):** Dedicated to `U_EMMC` (`KLMBG2JETD-B041`, `32 GB`, `40 MHz`) mounted at `/sdcard` for offline voice/photo spooling (`charm_sdcard_queue.c`).

### 3.2 `I2C0` (`400 kHz`, `GPIO14/15`), `U25 TCA9548APWR` Mux & `U15` Interrupt Demux
- Direct `I2C0` hosts `U6` (`MAX17048G` `0x36`), `U10` (`BMI270` `0x68`), `U11` (`ST25DV04KC` `0x53/0x57`), `U15` (`PCA9535AHF,128` `0x20`), and `U25` (`TCA9548APWR` `0x70`).
- **Address `0x5A` disjoint-channel isolation & serialization:** `U12` (`DRV2605LDGST` ERM haptic driver, `0x5A`) sits behind `U25` channel 0 (`SD0`/`SC0`, `0x01`), and `TP1` (`CST9220`, `0x5A`) sits behind `U25` channel 1 (`SD1`/`SC1`, `0x02`). Because `TCA9548APWR` is a bidirectional pass-FET bus switch, only one channel is ever closed at a time: `charm_i2c0_run_with_mux()` holds `s_i2c0.lock` across `{mux_select(ch) -> device ops -> mux_select(default_mask)}`, and `charm_display.c` wraps `s_tp->read_data` through `charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_TOUCH, ...)` so LVGL touch polling and haptic bursts never race or collide.
- **`U15` (`PCA9535AHF,128`, true Hi-Z POR)** aggregates `CHG_STAT_N`, `FP_IRQ_N`, `TP_INT_N`, `SW3_LOCK_N`, `SW3_MICOFF_N`, and `MODEM_RI_N` onto `GPIO11` (`EXP_INT_N`).

## 4. Power, Radio (`EG800Q-NA`), Fingerprint (`FP1`) & Privacy State Machines

- **Cellular Radio Hysteresis (`charm_cellular` + `charm_radio_policy.c`):** `U8` (`TPS63020` `3.8 V`) + `U13` (`TPS22965` `4 A`) + `U3` (`EG800Q-NA` Cat-1 bis) stay **hard-OFF (`U15 P0.4 = 0`) while Wi-Fi is associated**. After `120 s` offline, assert `MODEM_EN = 1`, pulse `GPIO46` (`PWRKEY` `600 ms`), poll `MODEM_STATUS` (`P1.7`), and attach `esp_modem` PPPoS (`115200 -> 921600 bps`, 4-wire RTS/CTS). After `300 s` stable Wi-Fi, drain `/sdcard` spool, send `AT+QPOWD` (`SIM7080G` fallback uses `AT+CPOWD=1`), and drop `MODEM_EN = 0`.
- **Fingerprint (`charm_fingerprint`):** Top-edge bare SPI strip on `SPI3_HOST` (`GPIO12`), power-gated via `U15 P0.7 FP_PWR_EN` (`Q5`/`Q6`, `>= 2.0 s` off-to-on cooldown guard) with `FP_IRQ_N` on `P1.1`; drives `charm_auth` unified unlock alongside `muse_passcode_core.c` 4-digit touch PIN fallback.
- **Privacy (`SW3` + `charm_privacy_lock.c`):** `MIC-OFF` (`P1.5 = 0`) and `LOCK` (`P1.4 = 0`) hardware-cut `MK1` via `Q1`; `LOCK` also locks UI/buttons via `muse_passcode_core.c`.
- **Deep Sleep (`power_policy.c`):** Active `ext1` wake pins `GPIO1` (`SW1`), `GPIO2` (`SW2`), `GPIO3` (`SW4`), `GPIO11` (`EXP_INT_N`), `GPIO13` (`BMI270` `INT1` active-LOW `0x08u` matching `ESP_EXT1_WAKEUP_ANY_LOW`). When `keep_touch_wake=true`, `DISP_PWR_EN`, `LCD_RST_N` (`CO5300` in `SLPIN`), and `TP_RST_N` stay preserved; when `false`, all display/touch rails (`DISP_PWR_EN`, `LCD_RST_N`, `TP_RST_N`) drop together alongside `AMP_SD_N`, `CAM_PWR_EN`, `FP_PWR_EN`, and `BMI270`/`DRV2605L` standby.

## 5. Host & CI Verification

1. **ASan/UBSan CTest suite (`firmware/tests/`):** `test_board_drivers`, `test_subsystems`, `test_auth_and_product`, `test_sdk_contracts`, and `test_board_spec_sync.py`.
2. **Upstream Muse SDK hook suite:** `firmware/third_party/muse-gadget-sdk/esp32/tests/test_product_hooks.py`.
3. **ESP-IDF `v6.0.3` build (`.github/workflows/ci.yml`):** Full `idf.py set-target esp32s3 && idf.py build` on `main`, `step3-firmware`, and `step3-v6-firmware`.
