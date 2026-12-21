# Charm Firmware Architecture (`ESP32-S3FN8` + Quad PSRAM, `L1a-S1` Canonical)

_Derived from `docs/board-spec.md` (`L1a-S1` Square AMOLED) and `docs/firmware-v6-delta.md`. Target hardware: `ESP32-S3FN8` (`8 MB` internal QSPI flash + `8 MB` external `APS6404L-3SQR-ZR` Quad PSRAM, `CONFIG_SPIRAM_MODE_QUAD=y`, freeing `GPIO33–37` at `3.3 V` for `38` usable GPIOs)._

## 1. Upstream SDK, Non-Forking Product Integration & Partition Table

- **Primary SDK:** [`facebookincubator/muse-gadget-sdk`](https://github.com/facebookincubator/muse-gadget-sdk) (pinned at `1ed2f5a`, Apache-2.0, **ESP-IDF `v6.0.3`**).
  - **Real upstream integration contracts (verified against `1ed2f5a`):**
    - `esp32/cmake/project.cmake` (non-forking enclosing-project include; sets `EXTRA_COMPONENT_DIRS` to SDK `main/` + `components/` and accepts `PRODUCT_CONTROL_COMPONENT`, `PRODUCT_CONTROL_EXTENSION_HEADER`, `PRODUCT_CONTROL_EXTENSION_IMPL`).
    - `esp32/cmake/esp_lvgl_adapter_fix.cmake` (patches `espressif/esp_lvgl_adapter 0.6.4` pause handshake race at build time without modifying managed files).
    - `esp32/components/muse/muse_board.h` (`muse_board_t` contract + `muse_board_get()`, button edges `MUSE_BTN_*`, overridden cleanly via `-Wl,--wrap=muse_board_get`).
    - `esp32/components/muse/boards/muse_lcd_bands.h` (`muse_lcd_bands_register`, `muse_lcd_bands_frame`, `muse_lcd_bands_windows`, `muse_lcd_bands_writes`, `muse_lcd_bands_stack_free` — 4-band PSRAM draw buffer with 2 fixed internal DMA bounce buffers).
    - `esp32/components/camera/camera.h` (`camera_driver_t`, `camera_register()`, `camera_capture()`, `camera_release()` — Charm registers its native `OV5640-FF` 5 MP / `OV2640` fallback 8-bit DVP driver).
    - `esp32/components/muse/muse_passcode_core.h` (`muse_passcode_core.c` / `muse_passcode_ui.c` 4-digit PIN lock + exponential backoff).
- **Display, Touch & Camera Managed Components (ESP Component Registry):**
  - `espressif/esp_lcd_sh8601: "~2.0.1"` + `espressif/esp_lcd_co5300: "^2.2.0"` (auto-probes `1.78"` `DO0180FMST08` `368 × 448` QSPI `RGB565` AMOLED behind `U25 Ch2` — V1 `SH8601` + `FT3168` `0x38` with `x_gap=0` or V2 `CO5300` + `CST820` `0x15` with `x_gap=16`; 4-column / 2-row window rounder, DCS `0x51` brightness, `SLPIN`/`SLPOUT` `0x10`/`0x11`).
  - `espressif/esp_lcd_touch_ft5x06: "^1.1.0"` + `espressif/esp_lcd_touch_cst816s: "==1.1.2"` (drives `FT3168` at `I2C0 0x38` hibernate `0xA5 0x03` or `CST820` at `I2C0 0x15` standby `0xE5 0x03` behind `U25` Ch2 `0x04`; `CONFIG_ESP_LCD_TOUCH_CST816S_DISABLE_READ_ID=y`).
  - `espressif/esp_lvgl_adapter: "0.6.4"` + `lvgl/lvgl: "9.5.0"`.
  - `espressif/esp32-camera: "^2.2.0"` (`OV5640-FF` `0x3C` `FRAMESIZE_5MP` `2592 × 1944` + `OV2640` `0x30` fallback 8-bit `LCD_CAM` DVP hardware JPEG capture `<= 1 MiB` into Quad PSRAM).
- **Flash Partition Table (`partitions_muse_8mb.csv`, `8 MB`) & `32 GB` eMMC:**
  - `ESP32-S3FN8` (`8 MB` internal QSPI flash) uses `partitions_muse_8mb.csv` (`firmware/partitions_charm.csv` synced 1:1): `nvs` (`48 KB`), `otadata` (`8 KB`), `phy_init` (`4 KB`), `ota_0` (`0x3E0000` = `3.875 MB`), `ota_1` (`0x3E0000` = `3.875 MB`), `prod_data` (`4 KB`), `prod_bak` (`4 KB`).
  - Internal flash omits LittleFS app/queue partitions; soldered **`32 GB` eMMC 5.1 (`U_EMMC` `KLMBG2JETD-B041`)** mounts at `/sdcard` over **`1-bit` SDMMC (`SDMMC_HOST_SLOT_1`, `GPIO21/38/39` @ `40 MHz`)** for offline camera/voice media spooling (`charm_sdcard_queue.c`).
- **Licensing obligation:** Retaining Apache-2.0 components requires keeping upstream copyright headers and shipping a top-level `NOTICE` file.

## 2. Non-Forking Repository Layout & `board_charm_v6.h` Pin Contract

Per `muse-gadget-sdk/esp32/docs/product-integration.md`, `firmware/` wraps the upstream SDK as a git submodule (zero SDK edits) and passes `PRODUCT_CONTROL_*` before `include(.../esp32/cmake/project.cmake)`:

```text
firmware/
├── CMakeLists.txt
├── sdkconfig.defaults              # ESP32-S3FN8, 8MB QIO flash, 8MB Quad PSRAM @ 80MHz, partitions_muse_8mb.csv
├── third_party/muse-gadget-sdk/    # Git submodule @ 1ed2f5a (unmodified)
└── components/
    ├── charm_product_control/      # __wrap_muse_board_get + PRODUCT_CONTROL_EXTENSION_HEADER/IMPL
    ├── board_charm_v6/             # 38-GPIO pinout, dual PCA9535AHF (U15+U26), I2C0+U25+BMI270, eMMC, audio, sleep
    │   ├── include/board_charm_v6.h
    │   ├── include/board_charm.h   # Compatibility alias including board_charm_v6.h
    │   ├── board_charm_v6.c        # Pin init, I2C0 init, U15+U26 shadow regs
    │   ├── expander_pca9535.c      # Atomic bitmask R/W + wired-OR EXP_INT_N (GPIO11) demux across U15 (0x20) & U26 (0x21)
    │   ├── i2c0_devices.c          # MAX17048, BMI270, U25 TCA9548A (Ch0 DRV2605L LRA / Ch1 OV5640 / Ch2 FT3168|CST820; NFC removed in Rev A.1)
    │   ├── storage_emmc.c          # 1-bit SDMMC_HOST_SLOT_1 mount at /sdcard for 32 GB KLMBG2JETD-B041
    │   └── power_policy.c          # Rail gating, VBUS/fuel gauge, deep sleep EXT1 wakeup
    ├── charm_display/              # 1.78" DO0180FMST08 (SH8601+FT3168 0x38 V1 / CO5300+CST820 0x15 V2 behind U25 Ch2) + 3x3 pattern UI
    ├── charm_camera/               # Native OV5640-FF 5MP / OV2640 8-bit DVP (LCD_CAM) + U25 Ch1 SCCB (0x3C/0x30) + /sdcard spool
    ├── charm_cellular/             # EG800Q-NA Cat-1 bis 2-wire UART1 (U17 SN74AVC4T774RSVR) + J8 XUNPU SMN-305-ARP7 Nano-SIM PPPoS
    ├── charm_gnss/                 # G1 AT6558R-5N32 standalone GNSS (UART2 GPIO2/18, U15 P0.7 +3V3_GNSS, U15 P1.1 1PPS, U26 P0.3 RST_N)
    └── charm_auth/                 # SW3 LOCK/LIVE/MIC-OFF + 3x3 pattern + PIN fallback + BLE proximity + BMI270 motion-hold
```

### `board_charm_v6.h` Pin Header Contract (`38` usable `3.3 V` GPIOs; `GPIO26–32` wired to Flash + Quad PSRAM)

```c
#pragma once
/* Buttons & Wake (GPIO1 dedicated Power RTC wake; GPIO11 wired-OR U15+U26 INT#) */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_1   /* SW4 POWER, dedicated native RTC wake, ext 10k PU */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_11  /* Wired-OR open-drain U15 (0x20) + U26 (0x21) INT#, RTC wake */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_13  /* U10 BMI270 INT1 WoM, RTC wake */

/* Display QSPI (Dedicated SPI2_HOST — 1.78" DO0180FMST08 368x448 SH8601/CO5300 AMOLED) */
#define CHARM_GPIO_OLED_D0           GPIO_NUM_4
#define CHARM_GPIO_OLED_D1           GPIO_NUM_5
#define CHARM_GPIO_OLED_D2           GPIO_NUM_6
#define CHARM_GPIO_OLED_D3           GPIO_NUM_7
#define CHARM_GPIO_OLED_CS_N         GPIO_NUM_8
#define CHARM_GPIO_OLED_SCLK         GPIO_NUM_9

/* G1 Standalone GNSS (AT6558R-5N32 on UART2, freed FP1 pins) & Strapping */
#define CHARM_GPIO_GNSS_RXD          GPIO_NUM_2   /* UART2 RX <- AT6558R-5N32 TXD */
#define CHARM_GPIO_GNSS_TXD          GPIO_NUM_18  /* UART2 TX -> AT6558R-5N32 RXD */
#define CHARM_GPIO_STRAPPING_45      GPIO_NUM_45  /* Strapping VDD_SPI=3.3V: ext 10k PD kept */

/* Direct 8-bit DVP Camera (J6 OV5640-FF 5MP via LCD_CAM; OV2640 disabled; SCCB on +2V8_CAM behind U25 Ch1) */
#define CHARM_GPIO_CAM_D0            GPIO_NUM_3   /* Y2 (JTAG strap safe: OV2640 off at boot) */
#define CHARM_GPIO_CAM_D1            GPIO_NUM_10  /* Y3 */
#define CHARM_GPIO_CAM_D2            GPIO_NUM_12  /* Y4 */
#define CHARM_GPIO_CAM_D3            GPIO_NUM_33  /* Y5 (freed by Quad PSRAM) */
#define CHARM_GPIO_CAM_D4            GPIO_NUM_34  /* Y6 */
#define CHARM_GPIO_CAM_D5            GPIO_NUM_35  /* Y7 */
#define CHARM_GPIO_CAM_D6            GPIO_NUM_36  /* Y8 */
#define CHARM_GPIO_CAM_D7            GPIO_NUM_46  /* Y9 (Boot strap: 10k PD, OV2640 off at boot) */
#define CHARM_GPIO_CAM_VSYNC         GPIO_NUM_37
#define CHARM_GPIO_CAM_HREF          GPIO_NUM_44  /* Reclaimed U0RXD */
#define CHARM_GPIO_CAM_PCLK          GPIO_NUM_47  /* 3.3V on ESP32-S3FN8 */
#define CHARM_GPIO_CAM_XCLK          GPIO_NUM_48  /* LEDC 20 MHz */

/* Shared I2C0 (400 kHz, GPIO14/15) */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_14
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_15

/* Cellular Cat-1 bis 2-wire UART1 (Quectel EG800Q-NA via SN74AVC4T774/TXU0102; RTS/CTS dropped) */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_16
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_17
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

/* U15 PCA9535AHF,128 (0x20) Expander Bit Masks */
#define CHARM_EXP_LCD_RST_N          (1u << 0)   /* P0.0 Out: DISP1 DO0180FMST08 RESET# (J4 Pin 1) */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out: TP1 FT3168/CST820 RESET# (J4 Pin 14) */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out: U18/U21/U27 (+3V3_CAM / 2.8V DOVDD / 1.5V DVDD) */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In : U5 BQ24074 CHG#, 100k PU */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out: U8 EN + U13 ON, 100k PD (J8 XUNPU SMN-305-ARP7) */
#define CHARM_EXP_DISP_PWR_EN        (1u << 5)   /* P0.5 Out: U24 TPS22916 +3V3_DISP gate (J4 VCI/VDDIO/DSI_PWR_EN/IM1:0) */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out: Q4 gate -> U3 RESET_N */
#define CHARM_EXP_GNSS_PWR_EN        (1u << 7)   /* P0.7 Out: U28 TPS22916CNYFPR +3V3_GNSS gate + U33 TXU0202DCUR OE */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out: U9 MAX98357A SD_MODE# */
#define CHARM_EXP_GNSS_1PPS          (1u << 9)   /* P1.1 In : U29 AT6558R-5N32 1PPS pulse */
#define CHARM_EXP_LCD_TE             (1u << 10)  /* P1.2 In : DISP1 DO0180FMST08 LCD_TE (J4 Pin 2) */
#define CHARM_EXP_TP_INT_N           (1u << 11)  /* P1.3 In : TP1 FT3168/CST820 INT# (J4 Pin 12) */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In : SW3 Pos1 LOCK */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In : SW3 Pos3 MIC-OFF */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In : U3 RI (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In : U3 STATUS (via U23 TXU0102) */

/* U26 PCA9535AHF,128 (0x21) Expander Bit Masks */
#define CHARM_EXP2_SW1_TALK_N        (1u << 0)   /* P0.0 In : SW1 TALK (10k PU -> U26 INT#) */
#define CHARM_EXP2_SW2_SNAP_N        (1u << 1)   /* P0.1 In : SW2 SNAP (10k PU -> U26 INT#) */
#define CHARM_EXP2_MODEM_PWRKEY_CTL  (1u << 2)   /* P0.2 Out: Q3 -> U3 PWRKEY */
#define CHARM_EXP2_GNSS_RST_N        (1u << 3)   /* P0.3 OD : AT6558R-5N32 RST_N (active-LOW open-drain, R67 DNP; Hi-Z in sleep/run) */
#define CHARM_EXP2_CAM_PWDN          (1u << 4)   /* P0.4 Out: J6 OV5640 PWDN (10k PD) */
#define CHARM_EXP2_CAM_RST_N         (1u << 5)   /* P0.5 Out: J6 OV5640 RESET# (10k PD) */
#define CHARM_EXP2_RF_SW_GNSS        (1u << 6)   /* P0.6 Out: U31 BGS12P2L6E6327 CTRL (0=LTE RF1, 1=GNSS RF2, 10k PD R68) */
#define CHARM_EXP2_USB_PGOOD_N       (1u << 7)   /* P0.7 In : U5 BQ24074 PGOOD# (active-LOW VBUS good, R9 100k PU) */
#define CHARM_EXP2_I2C_MUX_RST_N     (1u << 8)   /* P1.0 Out: U25 TCA9548A RESET# (active-LOW, R75 100k PU; boot=1) */
#define CHARM_EXP2_CHG_CE            (1u << 9)   /* P1.1 Out: U5 BQ24074 /CE (net CHG_CE, R82 100k PD; 0=charge, 1=inhibit >=43C) */
```

## 3. Shared Bus & Hardware Arbitration (`board_charm_v6`)

### 3.1 Dedicated `SPI2_HOST` (`DISP1`), Direct `LCD_CAM` (`OV5640-FF`) & `1-bit` eMMC
- **`SPI2_HOST` (QSPI, `GPIO4–9`):** Dedicated exclusively to `DISP1` (`1.78"` `DO0180FMST08` `368×448` AMOLED @ `40 MHz`, `R_DAMP2 = 33 Ω` series clock damping, auto-probed V1 `SH8601` `x_gap=0` or V2 `CO5300` `x_gap=16`) with `muse_lcd_bands_register(disp_cfg, 112, 368 * 8 * 2)` (`4` bands in PSRAM, `2` fixed `5.75 KB` internal DMA buffers, `CONFIG_SPIRAM_XIP_FROM_PSRAM=n`) and `round_area` (`x1 &= ~3`, `x2 |= 3`, `y1 &= ~1`, `y2 |= 1`), plus `U15 P1.2` (`CHARM_EXP_LCD_TE`).
- **`LCD_CAM` 8-bit DVP (`OV5640-FF` 5 MP):** Dedicated `GPIO3,10,12,33..37,44,46..48` (`R_DAMP1 = 47 Ω` on `CAM_XCLK`, `R_DAMP6 = 33 Ω` on `CAM_PCLK`) capturing hardware JPEG (`2592×1944` `FRAMESIZE_5MP`) directly into `8 MB` Quad PSRAM (`<= 1 MiB` buffer).
- **`SDMMC_HOST_SLOT_1` (`1-bit`, `GPIO21/38/39`):** Dedicated to `U_EMMC1` (`KLMBG2JETD-B041`, `32 GB`, all 153 NSMD balls populated, `R_DAMP3 = 33 Ω` on `EMMC_CLK`, `40 MHz`) mounted at `/sdcard` for offline voice/photo spooling (`charm_sdcard_queue.c`).

### 3.2 `I2C0` (`400 kHz`, `GPIO14/15`), `U25 TCA9548ARGER` Mux & Dual-Expander (`U15` + `U26`) Demux
- Direct `I2C0` (`R28/R29 = 3.6 kΩ` `C25891`) hosts `U15` (`PCA9535AHF` `0x20`), `U26` (`PCA9535AHF` `0x21`), `U6` (`MAX17048G` `0x36`), `U10` (`BMI270` `0x68` 6-axis IMU + on-chip temp sensor), and `U25` (`TCA9548ARGER` `0x70`). NFC was removed completely in Rev A.1 (`0x53`/`0x57` unused).
- **Disjoint-channel `U25` isolation & serialization:** `U12` (`DRV2605LDGST` `C425927`, `0x5A`, driving loose rear-lid coin LRA `M1` `LEADER LD0832AA-0099F` `C2682305` in closed-loop LRA mode: `0x03=0x06, 0x16=0x46, 0x17=0x7E, 0x1A=0xB6, 0x1B=0x90`) sits on `U25 Ch0` (`SD0/SC0`, `0x01`), `OV5640-FF` `SCCB` (`0x3C`, `4.7 kΩ` PU to switched `+2V8_CAM` `2.80 V` `AVDD+DOVDD` via `U21` `TLV75728PDBVR`, `1.50 V` `DVDD` via `U27` `TLV75515PDBVR`; `OV2640` disabled) sits on `U25 Ch1` (`SD1/SC1`, `0x02`), and `TP1` (`FT3168` `0x38` or `CST820` `0x15`, `2 × 4.7 kΩ` PU to `+3V3_DISP`) sits on `U25 Ch2` (`SD2/SC2`, `0x04`). Only one channel is ever closed at a time under `s_i2c0.lock` via `charm_i2c0_run_with_mux()`, eliminating unpowered camera/display `I2C0` clamping and bus loading.
- **`U15` (`0x20`) + `U26` (`0x21`) wired-OR `INT#` (`GPIO11`):** Both open-drain `INT#` pins tie to `GPIO11` (`EXP_INT_N`); `charm_exp_pair_poll()` reads both `U15` and `U26` input registers to clear interrupts and emit `SW1_TALK_N`, `SW2_SNAP_N`, `TP_INT_N`, `SW3_*`, `CHG_STAT_N`, and `MODEM_RI_N` edges.

## 4. Power, Battery (`EEMB LP402535-PCM` `320/300 mAh`), Radio (`EG800Q-NA`), Security & Privacy State Machines

- **Rev A.1b Slim Option B `EEMB LP402535-PCM` Battery (`CHARM_BATTERY_NOMINAL_MAH = 320`, `CHARM_BATTERY_MIN_MAH = 300`), Charger Thermal Guard & Cold-Pack Arbiter:** `EEMB LP402535-PCM` (`320 mAh` nom / `300 mAh` min, `4.0 × 25.0 × 35.0 mm` nom / `4.30 × 25.5 × 37.0 mm` max / `4.73 mm` EOL `+10%`, UL 1642 / IEC 62133-2 `MH20555`) mating `J_BT1` (`JST BM03B-ACHSS-GAN-ETF` `C5118705`, `Pin 1=GND`, `Pin 2=BQ_TS` pouch NTC `RT1` `MF52B103F3950L100` `C5439719` [`R7` DNP], `Pin 3=+VBAT`), monitored by `U6` (`MAX17048G+T10` `0x36`) and charged by `U5` (`BQ24074RGTR`, `EN1=+VSYS, EN2=GND` `USB500` mode enforcing internal `450–500 mA` input limit + `4.50 V` `VIN-DPM` [`R3=3.4 kΩ` `456 mA` retained/inactive in `USB500`], `R4=5.1 kΩ` `C25905` → `174.5 mA` typ / `193.1 mA` max [`0.55C` nom / `0.644C` min-cap max], `CHG#` on `U15 P0.3`, `PGOOD#` on `U26 P0.7`, `/CE` on `U26 P1.1 CHG_CE` + `R82=100 kΩ` PD). Firmware reads `U10` `BMI270` `0x22..0x23` (`1/512 K/LSB`, `0x0000 = 23.0°C`, `charm_imu_read_temp_c_x10()`) inside `charm_power_sample_status2()` and the `5 s` runtime poll in `charm_board_muse.c` (plus a `45 s` RTC wake when entering deep sleep on VBUS) to assert `CHG_CE=1` at `≥ 43.0°C` and clear `CHG_CE=0` at `≤ 40.0°C` (`charm_power_update_chg_thermal_inhibit()`), and attaches `charm_cellular_set_tx_gate()` (`charm_power_lte_tx_gate_check()` + `charm_power_lte_tx_allowed()`, plus `charm_radio_policy.c` symmetric `AT+CFUN=4`/`AT+CFUN=1` gate quiesce/recovery and `power_off` fallback) to gate LTE wake/power-on and radio-policy ticks when battery is absent (`< 2.50 V`), Wi-Fi or `U9` speaker amp is active, rolling 60 s PPP uplink TX duty (`charm_power_lte_duty_update()`, fed live from PPP uplink TX activity in `charm_board_muse.c` — never idle/attach time) exceeds `25%` (`> 25%`, `≤ 25%` allowed), or unloaded `V_OCV < 3550 mV` (`≥ 15.0°C`, guaranteeing `V_SYS ≥ 2.80 V` at 4-corner LTE burst sag) / `< 3700 mV` (`< 15.0°C`; fail-safe cold floor if temp not yet valid). `U7` (`TPS63020DSJR`, `R10=1.0 MΩ` `C1883577` / `R11=187 kΩ` `C852576` `±0.1%`, `R_ISO1` `0 Ω` 0603 `C21189`) regulates `+3V3` to `3.174 V` nominal (`≤ 3.338 V` PFM max `< 3.40 V` `U31` abs max).

- **Cellular Radio Hysteresis (`charm_cellular` + `charm_radio_policy.c`):** `R_ISO2‖R_ISO3` (`2 × 0 Ω` 0805 `C17477` on `+VSYS → VSYS_U8`, `0 mV` post-FB drop) + `U8` (`TPS63020` `3.833 V` `MODEM_3V8_PRE`) + `U13` (`TPS22965` `4 A`) + `5 × 100 µF 10 V T520` polymer `CBULK1..5` + `U3` (`EG800Q-NA` Cat-1 bis; prefer `≥ 824 MHz` bands B2/B4/B66/B25/B5/B26 w/ B12/B13 fallback) + **`J8` (`XUNPU SMN-305-ARP7` Nano-SIM internal hinged w/ `R52` `100 kΩ` PU to `+1V8_CELL` -> `U3` Pin 79 `USIM_DET`, active-LOW close-to-`GND`, `22 Ω` series, `ESDALC6V1W5` `<=10 pF` + `PESD5V0S1BL` TVS)** stay **hard-OFF (`U15 P0.4 = 0`) while Wi-Fi is associated**. After `120 s` offline, assert `U15 P0.4 MODEM_EN = 1` (`100 ms` `CBULK` soft-start), pulse `U26 P0.2 MODEM_PWRKEY_CTL` (`600 ms`), poll `U15 P1.7 MODEM_STATUS` (`R83` DNP `100 kΩ` PU option), emit **`AT+QSIMDET=1,0`** (active-LOW Nano-SIM hotplug detect) + multi-IMSI APN (`CONFIG_CHARM_CELLULAR_DEFAULT_APN`, default `"iot.1nce.net"`), validate `AT+CEREG?` stat `{1, 5}`, and attach `esp_modem` PPPoS (`115200 -> 460800 bps`, 2-wire `TX/RX` via `U17` `SN74AVC4T774RSVR` + `R84` `100 kΩ` `MODEM_RX` idle-HIGH PU). After `300 s` stable Wi-Fi, drain `/sdcard` spool, send `AT+QPOWD=1` + poll `MODEM_STATUS == 0` (`<= 12 s`), and drop `MODEM_EN = 0`.
- **G1 Standalone GNSS (`charm_gnss`):** `U29` (`AT6558R-5N32` quad-constellation GPS+BDS+GLO+GAL, `C500608`, `VDD_BK=+3V3` hot-start, `C82=4.7 µF 16V` `C19666`) + `Y2` (`DAPU T2016C-A5A9-26.00MHz` `±0.5 ppm` `26 MHz` TCXO, `C7503005`, Pin 1 NC/float) + `Y3` (`3131M-32.768DW08LLL` `8 pF` `32.768 kHz`, `C48616912`, `C74/C75` DNP) + `F1` (`Qualcomm B39162B4327P810` `1559–1606 MHz` SAW, `C2650956`) + `U30` (`MAX2659ELT+T` LNA, `C28043`) + **`U33` (`TI TXU0202DCUR` `C5186957` `I_off` GNSS UART isolator, `OE=GNSS_PWR_EN` sharing `R64` `100 kΩ` PD, `R80=100 kΩ` `GNSS_MCU_RXD` PU, `R81=47 kΩ` `+3V3_GNSS` bleed)** share `J3` `U.FL` (`B2` `Bat Wireless BW4GFNX39-15B1` `C496569` `39.6 × 14.5 × 0.20 mm` wideband LTE+GNSS FPC) through cold-switched **`U31` (`Infineon BGS12P2L6E6327` RF SPDT, `C3312945`, `L5` `27 nH` RF ESD shunt)**, gated by `U28` (`TPS22916CNYFPR` `C2655476` on `U15 P0.7`). Boot/sleep defaults `+3V3_GNSS` OFF (`0 µA` UART leak via `U33`), `U26 P0.3 GNSS_RST_N` open-drain Hi-Z (`R67` DNP, `0 µA` sleep leak), and `U26 P0.6 RF_SW_GNSS = 0` (`RF1` LTE via `R68` `10 kΩ` PD); `charm_gnss_power_on()` pulls open-drain `GNSS_RST_N` LOW, enables `+3V3_GNSS`, releases `GNSS_RST_N` to Hi-Z (`charm_exp_set_open_drain_low()`), sends CASIC `$PCAS04,7` and `$PCAS01,5`, and enforces `AT+CFUN=4` cold-switch interlock before `RF_SW_GNSS = 1`.
- **Unlock & Proximity Security (`charm_auth` + `charm_pattern_ui`):** Primary `3×3` Android-style swipe pattern (`charm_pattern.c`, salted SHA-256 + 5-try backoff, rendered on `368×448` AMOLED via `charm_pattern_ui.c`), `muse_passcode_core.c` 4-digit touch PIN fallback, bonded BLE LE Secure Connections + MITM proximity auto-unlock (`-72 dBm` unlock / `-82 dBm` lock / `10 s` debounce), and `BMI270` IMU motion-hold (`300 s` stillness timeout when BLE not nearby).
- **Privacy (`SW3` + `charm_privacy_lock.c`):** `MIC-OFF` (`U15 P1.5 = 0`) and `LOCK` (`U15 P1.4 = 0`) hardware-cut `MK1` via `Q1`; `LOCK` also locks UI/buttons and overrides BLE proximity auto-unlock.
- **Deep Sleep (`power_policy.c`):** Active `ext1` wake pins `GPIO1` (`SW4 POWER`), `GPIO11` (`EXP_INT_N` -> `SW1 TALK`, `SW2 SNAP`, `TP_INT_N`, `MODEM_RI_N`), and `GPIO13` (`BMI270` `INT1` active-LOW `0x08u` matching `ESP_EXT1_WAKEUP_ANY_LOW`). When `keep_touch_wake=true`, `DISP_PWR_EN`, `LCD_RST_N` (`SH8601`/`CO5300` in `SLPIN`), and `TP_RST_N` stay preserved; when `false`, all display/touch rails drop together alongside `AMP_SD_N`, `CAM_PWR_EN`, `U26` outputs (`0x0000`), and `BMI270`/`DRV2605L` standby.

## 5. Host & CI Verification

1. **ASan/UBSan CTest suite (`firmware/tests/`):** `test_board_drivers`, `test_subsystems`, `test_auth_and_product`, `test_sdk_contracts`, and `test_board_spec_sync.py`.
2. **Upstream Muse SDK hook suite:** `firmware/third_party/muse-gadget-sdk/esp32/tests/test_product_hooks.py`.
3. **ESP-IDF `v6.0.3` build (`.github/workflows/ci.yml`):** Full `idf.py set-target esp32s3 && idf.py build` on `main`, `step3-firmware`, and `step3-v6-firmware`.
