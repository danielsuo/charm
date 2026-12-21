# Charm Option B Tier 3 (`v6` / **`1.78"` Stacked `W1` Final Rev A + `G1`**) Firmware Delta (`docs/firmware-v6-delta.md`)

> **Historical Archive Notice (Superseded by Rev A.1b Slim Option B):** This delta note records the initial `v5 → v6` Rev A firmware transition (including legacy NFC notes since dropped in Rev A.1). For the authoritative **Rev A.1b Slim Option B** (`320/300 mAh` `EEMB LP402535-PCM`, `R4=5.1 kΩ` `175 mA` typ / `193 mA` max charge, `CHG_CE` thermal guard, `3550 mV` warm OCV + live `25%` LTE duty gate, closed-loop LRA haptics, **zero NFC**) firmware contract, see [`docs/firmware-architecture.md`](firmware-architecture.md) and [`firmware/components/board_charm_v6/include/board_charm_v6.h`](../firmware/components/board_charm_v6/include/board_charm_v6.h).

_Defines the hardware-to-firmware seam deltas between Option A (`v5` `docs/firmware-architecture.md` / `board_charm.h`) and Final Rev A (`v6 / 1.78" Stacked W1 + S2 - FP1 + G1`, `docs/board-spec-v6-square.md` `v23`). Target toolchain remains ESP-IDF `v6.0.x` + non-forking `facebookincubator/muse-gadget-sdk` `project.cmake`, synced 1:1 with `charm/firmware/components/board_charm_v6/include/board_charm_v6.h` & `charm_gnss`._

---

## 1. Board Header (`board_charm_v6.h`)

Key pin & driver changes vs `v5` (and `Opt 2D`):
- **SoC & Quad PSRAM (`ESP32-S3FN8` + `APS6404L-3SQR-ZR` — `0` Delta from Opt 2D):** Keeps `ESP32-S3FN8` (`8 MB` internal QSPI Flash, `partitions_muse_8mb.csv`) + external `8 MB` (`64 Mbit`) `3.3 V` Quad PSRAM (`CONFIG_SPIRAM_MODE_QUAD=y`, `CONFIG_SPIRAM_SPEED_80M=y`). Freeing `GPIO33–37` at `3.3 V` plus dropping `UART1 RTS/CTS` (`2-wire` `TX/RX`) provides **`38` usable GPIOs**: `GPIO1 = CHARM_GPIO_BTN_POWER_N` (dedicated native RTC wake), `12` `OV5640-FF` DVP pins, and **`UART_NUM_2` (`GPIO2` `GNSS_RXD`, `GPIO18` `GNSS_TXD`)** reclaimed from dropped `FP1` `SPI3_HOST` (`GPIO45` retains its `10 kΩ` `R56` PD strapping resistor).
- **Display `SPI2_HOST` (`DO0180FMST08` `1.78"` `368 × 448` QSPI AMOLED, `SH8601` / `CO5300AF-05`):** Dedicated `SPI2_HOST` (`D0..D3` `GPIO4..7` on `J4` Pins `5, 7, 13, 15`, `CS` `GPIO8` on `J4` Pin `11`, `SCLK` `GPIO9` on `J4` Pin `9`). **Display IC auto-probe / variant:** Waveshare `RP2350-Touch-AMOLED-1.8-EN` / `ESP32-S3-Touch-AMOLED-1.8-EN` (V1) ships `SH8601` (`x_gap=0`) + `FT3168` (`0x38`), while `ESP32-C6-1.8` / RP2350 rev `2026-11-24+` ships `CO5300AF-05` (`x_gap=16`) + `CST820` (`0x15`); `J4` Pin `2` exposes `LCD_TE` on **`U15 P1.2` (`CHARM_EXP_LCD_TE`)**.
- **Direct 8-Bit DVP Camera (`OV5640-FF` `5 MP` via `LCD_CAM`, Zero `HX6538-A`, `CONFIG_OV2640_SUPPORT=n`):** Native `espressif/esp32-camera` (`OV5640` only; `OV2640` disabled since `+1V5_CAM = 1.50 V > 1.32 V`) on `LCD_CAM` (`D0..D7` on `GPIO3,10,12,33..36,46`, `XCLK` `GPIO48`, `PCLK` `GPIO47`, `VSYNC` `GPIO37`, `HREF` `GPIO44`) with `CAM_PWDN` (`U26 P0.4`) & `CAM_RST_N` (`U26 P0.5`), bottom-contact `J6` (`k -> 25-k`), powered at `3.0 V` `DOVDD` + RC-filtered `AVDD` (`U21 RT9013-30GB`) sequenced before `1.5 V` `DVDD` (`U27 RT9013-15GB`). `SCCB` (`0x3C`) sits behind **`U25` `TCA9548ARGER` Channel 1 (`0x70` -> write `0x02`)** with `4.7 kΩ` pull-ups to `+3V0_CAM` so unpowered `CAM1` never back-powers `I2C0`.
- **Touch (`CST820` `0x15` / `FT3168` `0x38`) Isolation (`U25 Ch2`):** `TP1` (`DO0180FMST08` on `J4` Pins `8/10/12/14`) sits behind **`U25` `TCA9548ARGER` Channel 2 (`0x70` -> write `0x04`)** with `4.7 kΩ` `R35/R36` pull-ups to switched `+3V3_DISP` (`U24`) so sleeping `DISP1` (`DISP_PWR_EN = 0`) never clamps `I2C0`! Firmware probes `0x15` (`CST820`, `espressif/esp_lcd_touch_cst816s`) first and falls back to `0x38` (`FT3168`, `espressif/esp_lcd_touch_ft5x06`).
- **Storage (`SDMMC_HOST_SLOT_1` 1-bit):** Replaces `SDSPI` microSD with soldered **`32 GB` eMMC (`U_EMMC` `KLMBG2JETD-B041`)** on `GPIO21` (`CLK`), `GPIO38` (`CMD`), `GPIO39` (`D0`) at `40 MHz` (`5 MB/s`).
- **Native USB-Serial/JTAG console:** `GPIO19/20` handles console & flashing; `GPIO43/44` are reclaimed for `I2S_DOUT` and `CAM_HREF`.
- **Dual I2C Expanders (`U15 @ 0x20` + `U26 @ 0x21`, wired-OR `INT# -> GPIO11`):**
  - `SW4_PWR_N` stays on **dedicated native RTC-wake `GPIO1`** (`10 kΩ` PU).
  - `U15 P0.7` gates `+3V3_GNSS` (`U28 TPS22916BYFPR`) and `U15 P1.1` receives `GNSS_1PPS`.
  - `SW1_TALK_N` (`U26 P0.0`), `SW2_SNAP_N` (`U26 P0.1`), `MODEM_PWRKEY_CTL` (`U26 P0.2`), `GNSS_RST_N` (`U26 P0.3`), `CAM_PWDN` (`U26 P0.4`), `CAM_RST_N` (`U26 P0.5`), and `RF_SW_GNSS` (`U26 P0.6`, `U31` RF SPDT `0=LTE RF1`, `1=GNSS RF2`) live on `U26`; `SW1`/`SW2` wake via open-drain wired-OR `GPIO11` (`EXP_INT_N`).
- **Hardware Security & Unlock (`-FP1`, `0` `ATECC608B`):**
  - `FP1` (`SPI3_HOST`) and `ATECC608B` are removed in Final Rev A.
  - Device integrity uses **`ESP32-S3FN8` hardware Secure Boot v2 + Flash Encryption** (protecting NVS credentials & salted pattern hashes) plus **`charm_auth` + `charm_pattern_ui` (`3×3` Android-style touchscreen swipe pattern, 5-try backoff, 4-digit touch PIN fallback) + bonded BLE LE Secure Connections proximity auto-unlock (`-72 dBm` unlock / `-82 dBm` lock / `10 s` debounce) + `U10` `BMI270` IMU motion-hold (`300 s` stillness timeout)**. `SW3` `LOCK` (`U15 P1.4`) overrides BLE auto-unlock and hardware-cuts `MK1` via `Q1`.

```c
// board_charm_v6.h — 1.78" Stacked W1 Final Rev A + G1 (ESP32-S3FN8 + APS6404L-3SQR-ZR; GPIO33-37 free @ 3.3V)
#pragma once

// Buttons & Wake (GPIO1 dedicated Power RTC wake; GPIO11 wired-OR U15+U26 INT#)
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_1   // SW4 POWER, dedicated native RTC wake, 10k PU
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_11  // Wired-OR open-drain U15 (0x20) + U26 (0x21) INT#
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_13  // U10 BMI270 WoM RTC wake

// Display QSPI (Dedicated SPI2_HOST — J4 GY071S034 -> DO0180FMST08 368x448 AMOLED)
#define CHARM_OLED_SPI_HOST          SPI2_HOST
#define CHARM_GPIO_OLED_D0           GPIO_NUM_4   // J4 Pin 5  OLED_D0
#define CHARM_GPIO_OLED_D1           GPIO_NUM_5   // J4 Pin 7  OLED_D1
#define CHARM_GPIO_OLED_D2           GPIO_NUM_6   // J4 Pin 13 OLED_D2
#define CHARM_GPIO_OLED_D3           GPIO_NUM_7   // J4 Pin 15 OLED_D3
#define CHARM_GPIO_OLED_CS_N         GPIO_NUM_8   // J4 Pin 11 OLED_CS_N (10k PU)
#define CHARM_GPIO_OLED_SCLK         GPIO_NUM_9   // J4 Pin 9  OLED_SCLK
#define CHARM_OLED_H_RES             368
#define CHARM_OLED_V_RES             448

// G1 Standalone GNSS (UART_NUM_2 -> U29 AT6558R-5N32 on freed FP1 pins; GPIO45 strapping kept LOW)
#define CHARM_GNSS_UART_PORT         UART_NUM_2
#define CHARM_GPIO_GNSS_RXD          GPIO_NUM_2   // UART2 RX <- AT6558R-5N32 TXD (22R R65)
#define CHARM_GPIO_GNSS_TXD          GPIO_NUM_18  // UART2 TX -> AT6558R-5N32 RXD (22R R66)
#define CHARM_GPIO_STRAPPING_45      GPIO_NUM_45  // VDD_SPI=3.3V strap: ext 10k PD R56 kept on PCB
#define CHARM_GNSS_BAUD_INIT         9600
#define CHARM_GNSS_BAUD_FAST         115200

// Direct 8-bit DVP Camera (J6 OV5640-FF via ESP32-S3 LCD_CAM; SCCB behind U25 Ch1)
#define CHARM_GPIO_CAM_D0            GPIO_NUM_3   // Y2 (JTAG strap safe: OV5640 off at boot)
#define CHARM_GPIO_CAM_D1            GPIO_NUM_10  // Y3
#define CHARM_GPIO_CAM_D2            GPIO_NUM_12  // Y4
#define CHARM_GPIO_CAM_D3            GPIO_NUM_33  // Y5
#define CHARM_GPIO_CAM_D4            GPIO_NUM_34  // Y6
#define CHARM_GPIO_CAM_D5            GPIO_NUM_35  // Y7
#define CHARM_GPIO_CAM_D6            GPIO_NUM_36  // Y8
#define CHARM_GPIO_CAM_D7            GPIO_NUM_46  // Y9 (10k PD strapping pin; OV5640 off at boot -> 0)
#define CHARM_GPIO_CAM_VSYNC         GPIO_NUM_37
#define CHARM_GPIO_CAM_HREF          GPIO_NUM_44
#define CHARM_GPIO_CAM_PCLK          GPIO_NUM_47
#define CHARM_GPIO_CAM_XCLK          GPIO_NUM_48
#define CHARM_CAM_XCLK_HZ            20000000u

// Shared I2C0 (400 kHz — 0 conflicts)
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_14
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_15
#define CHARM_I2C_ADDR_PCA9535       0x20u // U15 PCA9535AHF,128 #1 (A0=0)
#define CHARM_I2C_ADDR_PCA9535_2     0x21u // U26 PCA9535AHF,128 #2 (A0=1)
#define CHARM_I2C_ADDR_FUEL_GAUGE    0x36u // U6 MAX17048G+T10 (502530 350-400mAh LiPo)
#define CHARM_I2C_ADDR_NFC_USER      0x53u // U11 ST25DV04KC user memory
#define CHARM_I2C_ADDR_NFC_SYS       0x57u // U11 ST25DV04KC system memory
#define CHARM_I2C_ADDR_IMU           0x68u // U10 BMI270
#define CHARM_I2C_ADDR_MUX           0x70u // U25 TCA9548ARGER (all ch off at POR)
#define CHARM_I2C_ADDR_HAPTIC        0x5Au // U12 DRV2605L behind U25 SD0/SC0 (ch 0 = 0x01)
#define CHARM_I2C_ADDR_OV5640        0x3Cu // J6 OV5640-FF SCCB behind U25 SD1/SC1 (ch 1 = 0x02; OV2640 alt = 0x30)
#define CHARM_I2C_ADDR_TOUCH_FT3168  0x38u // TP1 FT3168 behind U25 SD2/SC2 (ch 2 = 0x04; V1 Waveshare RP2350/S3-1.8)
#define CHARM_I2C_ADDR_TOUCH_CST820  0x15u // TP1 CST820 behind U25 SD2/SC2 (ch 2 = 0x04; C6-1.8 / RP2350 rev 2026-11-24+)

// Cellular Cat-1 bis 2-wire UART1 (Quectel EG800Q-NA via U17 SN74AVC4T774RSVR; RTS/CTS dropped)
#define CHARM_MODEM_UART_PORT        UART_NUM_1
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_16
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_17

// Native USB-C
#define CHARM_GPIO_USB_D_N           GPIO_NUM_19
#define CHARM_GPIO_USB_D_P           GPIO_NUM_20

// Soldered 32GB eMMC (SDMMC 1-bit @ 40 MHz)
#define CHARM_GPIO_EMMC_CLK          GPIO_NUM_21
#define CHARM_GPIO_EMMC_CMD          GPIO_NUM_38
#define CHARM_GPIO_EMMC_D0           GPIO_NUM_39

// Full-duplex I2S0 (ICS-43434 + MAX98357A)
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_40
#define CHARM_GPIO_I2S_WS            GPIO_NUM_41
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_42
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_43

// U15 PCA9535AHF,128 (0x20) bit masks
#define CHARM_EXP_LCD_RST_N          (1u << 0)   // P0.0 (J4 Pin 1)
#define CHARM_EXP_TP_RST_N           (1u << 1)   // P0.1 (J4 Pin 14)
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   // P0.2
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   // P0.3
#define CHARM_EXP_MODEM_EN           (1u << 4)   // P0.4
#define CHARM_EXP_DISP_PWR_EN        (1u << 5)   // P0.5 (gates U24 +3V3_DISP)
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   // P0.6
#define CHARM_EXP_GNSS_PWR_EN        (1u << 7)   // P0.7 (gates U28 +3V3_GNSS)
#define CHARM_EXP_AMP_SD_N           (1u << 8)   // P1.0
#define CHARM_EXP_GNSS_1PPS          (1u << 9)   // P1.1 (U29 AT6558R 1PPS)
#define CHARM_EXP_LCD_TE             (1u << 10)  // P1.2 (J4 Pin 2 DO0180FMST08 TE)
#define CHARM_EXP_TP_INT_N           (1u << 11)  // P1.3 (J4 Pin 12 TP_INT_N)
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  // P1.4
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  // P1.5
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  // P1.6
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  // P1.7

// U26 PCA9535AHF,128 (0x21) bit masks
#define CHARM_EXP2_SW1_TALK_N        (1u << 0)   // P0.0 (10k PU -> U26 INT# -> GPIO11)
#define CHARM_EXP2_SW2_SNAP_N        (1u << 1)   // P0.1 (10k PU -> U26 INT# -> GPIO11)
#define CHARM_EXP2_MODEM_PWRKEY_CTL  (1u << 2)   // P0.2 (100k PD -> Q3)
#define CHARM_EXP2_GNSS_RST_N        (1u << 3)   // P0.3 (U29 AT6558R nRST, 10k PU to +3V3_GNSS)
#define CHARM_EXP2_CAM_PWDN          (1u << 4)   // P0.4 (10k PD -> J6 OV5640 PWDN)
#define CHARM_EXP2_CAM_RST_N         (1u << 5)   // P0.5 (10k PD -> J6 OV5640 RESET#)
#define CHARM_EXP2_RF_SW_GNSS        (1u << 6)   // P0.6 (U31 BGS12P2L6E6327 CTRL: 0=LTE RF1, 1=GNSS RF2)
```

---

## 2. Display (`DO0180FMST08` `SH8601`/`CO5300AF-05` QSPI + `FT3168`/`CST820` + `muse_board_t`)

- **Managed Components (`muse/idf_component.yml`, aligned to upstream `muse-gadget-sdk`):**
  - `esp_lcd_sh8601` + `esp_lcd_co5300` (with `muse_lcd_bands_set_gap(16, 0)` for `CO5300AF-05` `x_gap=16` vs `0` for `SH8601` on `SPI2_HOST`, `368 × 448`, `RGB565` or `RGB888`, matching Waveshare `RP2350-Touch-AMOLED-1.8-EN` / `ESP32-S3-Touch-AMOLED-1.8-EN` V1 and `ESP32-C6-1.8` / RP2350 rev `2026-11-24+`)
  - Touch auto-probe on `U25 Ch2` (`0x15` `CST820` via `espressif/esp_lcd_touch_cst816s` first, fallback `0x38` `FT3168` via `espressif/esp_lcd_touch_ft5x06`)
  - `espressif/esp_lvgl_adapter: "0.6.4"` + `lvgl/lvgl: "9.5.0"`
  - `espressif/bmi270_sensor: "==0.4.1"` (`CONFIG_MUSE_BMI270_DRIVER=y`)
- **Power-On & Reset Sequencing:**
  1. Assert `CHARM_EXP_DISP_PWR_EN = 1` (`U24` turns on `+3V3_DISP` to `J4` Pin `24 VCI`, Pin `26 VDDIO`, `R48` `DSI_PWR_EN`, `R62/R63` `IM1:0`, `R61` `TP_INT_N`, and `U25 Ch2` `R35/R36` pull-ups), wait `10 ms`.
  2. Pulse `CHARM_EXP_LCD_RST_N = 0 -> 1` and `CHARM_EXP_TP_RST_N = 0 -> 1` (`20 ms` low, `300 ms` settle).
  3. Initialize `SPI2_HOST` in QSPI mode (`40 MHz` default, `RGB565`, **`368 × 448`**, `frame_x_align = 4`), optionally reading `CHARM_EXP_LCD_TE` (`U15 P1.2`) for tear-free sync.
  4. Brightness uses MIPI DCS command `0x51` (`set_brightness` hook — zero LEDC PWM pin needed).
- **Upstream `muse_board_t` C Vtable & Banded Framebuffer (`muse_board.h` / `muse_lcd_bands.c`):**
  - Implement `muse_board_get()` returning a `muse_board_t` struct matching `board_waveshare_s3_216.c` & `board_esp_mosaico.c`:
    - Lifecycle & power: `.init`, `.safe_init`, `.safe_key`, `.safe_display_off`, `.read_power`, `.power_off`
    - Display & LVGL: `.display_start`, `.display_lock`, `.display_unlock`, `.set_brightness`, `.panel_sleep`, `.display_pause`, plus `muse_lcd_bands_register(disp_cfg, 112, 368 * 8 * 2)` (`DRAW_BUF_LINES = 112`, 4 bands of `368×112` in internal DMA SRAM) wired to `.draw_frame = muse_lcd_bands_frame`, `.draw_windows = muse_lcd_bands_windows`, `.panel_writes = muse_lcd_bands_writes`, `.panel_stack_free = muse_lcd_bands_stack_free`
    - Audio & buttons: `.audio_init`, `.poll_buttons`, `.wait_buttons`
- **`U25` (`TCA9548ARGER` @ `0x70`) Mux Seams (`0` I2C Back-Power Leakage):** Under a shared `I2C0` mutex:
  - Haptic writes select `U25` Channel 0 (`0x01` -> `0x70`), write `U12` (`0x5A`), and deselect (`0x00` -> `0x70`).
  - Camera `SCCB` init/register writes assert `CHARM_EXP_CAM_PWR_EN = 1`, drive `CHARM_EXP2_CAM_PWDN = 0` + `CHARM_EXP2_CAM_RST_N = 1`, select `U25` Channel 1 (`0x02` -> `0x70`), configure `OV5640-FF` (`0x3C`, or `OV2640` `0x30`), and deselect (`0x00` -> `0x70`).
  - Touch reads triggered by `CHARM_EXP_TP_INT_N` (`U15 P1.3` -> `GPIO11`) select `U25` Channel 2 (`0x04` -> `0x70`), read `TP1` (`FT3168` `0x38` or `CST820` `0x15`), and deselect (`0x00` -> `0x70`).

---

## 3. Cellular Cat-1 bis (`EG800Q-NA` + `J8` Nano-SIM) & `G1` Standalone GNSS (`charm_gnss`)

- **Cellular (`EG800Q-NA` + `U17` `SN74AVC4T774RSVR` + `J8` `SMN-305-ARP7`):**
  - `esp_modem` DCE configured for **Quectel EG800Q (`2-wire` `UART1` `TX/RX` @ `115200–460800 bps` via `U17` `SN74AVC4T774RSVR`; `RTS/CTS` dropped)**. `U3` USIM interface connects to **`J8` (`XUNPU SMN-305-ARP7` internal hinged 4FF Nano-SIM)** with active-LOW `J8 S/W -> U3 Pin 79 USIM_DET` (`100 kΩ` `R52` PU to `+1V8_CELL`, closes to `C5 GND` with card inserted -> **`AT+QSIMDET=1,0`**), `ESDALC6V1W5` (`<=10 pF`) ESD, `350 ms` hard-reset pulse, `AT+QPOWD=1` + `MODEM_STATUS` shutdown poll, `AT+CEREG?` `{1, 5}` validation, and `AT+CFUN=4` cold-switch interlock on `U31`.
  - **Power-On Sequence:** Assert `CHARM_EXP_MODEM_EN = 1` (`U8` `3.8 V` + `U13` `TPS22965`), hold `CHARM_EXP2_MODEM_PWRKEY_CTL = 1` (`U26 P0.2` -> `Q3`) for `500–800 ms`, release, and poll `CHARM_EXP_MODEM_STATUS == 1` (`~2.5 s`).
  - **Radio & Coexistence Policy:** Retain **cellular hard-OFF on stable Wi-Fi** (`2 min` absent hysteresis to boot `EG800Q-NA`, `5 min` stable Wi-Fi to issue `AT+QPOWD` + drop `MODEM_EN`). When away from Wi-Fi, use `AT+QSCLK=1` light sleep (`4.5 mA` idle / `0.06 mA` `CFUN=0`) with `MODEM_RI_N` (`U15 P1.6`) waking ESP32-S3.
- **`G1` Standalone Multi-Constellation GNSS (`charm_gnss`, `U29` `AT6558R-5N32` + `U31` `BGS12P2L6E6327`):**
  - **Power & RF Switch Sequencing:** Boot defaults `CHARM_EXP_GNSS_PWR_EN = 0` (`U28` `+3V3_GNSS` OFF, `<1 µA`), `CHARM_EXP2_RF_SW_GNSS = 0` (`U31` `RF1` LTE via `R68` `10 kΩ` PD), and `GPIO2`/`GPIO18` `Hi-Z` (zero ESD back-power into unpowered `U29`). `charm_gnss_power_on()` enables `U28` (`+3V3_GNSS`), configures `UART2` (`9600 -> 115200 bps` via `$PCAS01`), pulses `CHARM_EXP2_GNSS_RST_N` (`U26 P0.3`), configures GPS+BDS+GLONASS (`$PCAS04,7`), and calls `charm_gnss_set_rf_switch(ctx, true)` (`U26 P0.6 = 1` -> `U31` `RF2` GNSS) during active fix acquisition.
  - **Shared-Antenna Arbitration:** `charm_gnss_set_rf_switch(ctx, false)` (`RF1` LTE) is asserted before cellular LTE TX/data bursts, in `charm_gnss_power_off()`, and in `charm_exp_prepare_sleep2()`, keeping `F1` (`TA0757A` `+15 dBm` max) isolated to `-17 dBm` during `+23 dBm` LTE TX. Exposes `charm.gnss_status` (fix state, `satellites`, lat/lon, `1PPS` on `U15 P1.1`, and `rf_gnss_active`).

---

## 4. Partition Table (`partitions_muse_8mb.csv`), Quad PSRAM, `32 GB` eMMC & `5 MP` `OV5640-FF`

- **`ESP32-S3FN8` (`8 MB` QSPI flash) + `APS6404L-3SQR-ZR` (`8 MB` Quad PSRAM):**
  - Uses `muse-gadget-sdk/esp32/partitions_muse_8mb.csv`:
    - `nvs` (`48 KB`), `otadata` (`8 KB`), `phy_init` (`4 KB`), `ota_0` (`0x3E0000` = `3.875 MB`), `ota_1` (`0x3E0000` = `3.875 MB`), `prod_data` (`4 KB`), `prod_bak` (`4 KB`).
  - `sdkconfig.defaults` sets **`CONFIG_SPIRAM=y`**, **`CONFIG_SPIRAM_MODE_QUAD=y`** (never `OCT`), and **`CONFIG_SPIRAM_SPEED_80M=y`**, giving full `8 MB` PSRAM parity while keeping `GPIO33–37` free at `3.3 V` for `OV5640-FF` DVP.
  - **Delta vs `16 MB` `partitions_muse.csv`:** Internal LittleFS partitions (`apps`, `files`, `mg_queue`) are omitted from SPI flash and mounted instead on **`U_EMMC` (`KLMBG2JETD-B041`, `32 GB`)** via `esp_vfs_fat_sdmmc_mount("/sdcard", &host, &slot_cfg, &mount_cfg)` using `SDMMC_HOST_DEFAULT()` (`slot = SDMMC_HOST_SLOT_1`, `width = 1`, `max_freq_khz = SDMMC_FREQ_HIGHSPEED` `40 MHz`, `flags = 0`).
  - **Camera Driver (`OV5640-FF` `5 MP` DVP via `esp32-camera`):** Uses `PIXFORMAT_JPEG` (`FRAMESIZE_5MP` `2592 × 1944` hardware JPEG stills at `~2–4 fps` directly into `8 MB` Quad PSRAM via `LCD_CAM` DMA — note `FRAMESIZE_QSXGA` in `sensor.h` is `2560 × 1920` — or `FRAMESIZE_UXGA`/`FHD` `<= 2 MP` for continuous streaming per `esp_cam_sensor` limits). Note `SCCB` init runs over `U25 Ch1` (`0x3C`) before starting `LCD_CAM` DVP capture.
