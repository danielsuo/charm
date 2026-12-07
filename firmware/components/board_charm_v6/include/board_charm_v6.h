/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Single source of truth for Charm v6 (Option B Tier 3 Square AMOLED) pinout,
 * U15 PCA9535AHF,128 bitmasks, U25 TCA9548APWR mux, I2C addresses, and bus timing
 * (1:1 with docs/board-spec.md v6 and docs/firmware-architecture.md).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "charm_i2c_ops.h"

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/i2c_types.h"
#include "driver/spi_common.h"
#include "driver/uart.h"
#else
/* Host unit-test fallback types matching ESP-IDF constants. */
typedef int gpio_num_t;
#define GPIO_NUM_NC (-1)
#define GPIO_NUM_0  0
#define GPIO_NUM_1  1
#define GPIO_NUM_2  2
#define GPIO_NUM_3  3
#define GPIO_NUM_4  4
#define GPIO_NUM_5  5
#define GPIO_NUM_6  6
#define GPIO_NUM_7  7
#define GPIO_NUM_8  8
#define GPIO_NUM_9  9
#define GPIO_NUM_10 10
#define GPIO_NUM_11 11
#define GPIO_NUM_12 12
#define GPIO_NUM_13 13
#define GPIO_NUM_14 14
#define GPIO_NUM_15 15
#define GPIO_NUM_16 16
#define GPIO_NUM_17 17
#define GPIO_NUM_18 18
#define GPIO_NUM_19 19
#define GPIO_NUM_20 20
#define GPIO_NUM_21 21
#define GPIO_NUM_38 38
#define GPIO_NUM_39 39
#define GPIO_NUM_40 40
#define GPIO_NUM_41 41
#define GPIO_NUM_42 42
#define GPIO_NUM_43 43
#define GPIO_NUM_44 44
#define GPIO_NUM_45 45
#define GPIO_NUM_46 46
#define GPIO_NUM_47 47
#define GPIO_NUM_48 48
#define SPI2_HOST   1
#define SPI3_HOST   2
#define UART_NUM_1  1
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* --------------------------------------------------------------------------
 * Native ESP32-S3-PICO-1-N8R8 GPIOs (33 usable; GPIO33-37 reserved Octal PSRAM)
 * -------------------------------------------------------------------------- */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0   /* Recovery strap pad (PU=1 SPI boot) */
#define CHARM_GPIO_BTN_TALK_N        GPIO_NUM_1   /* SW1 TALK, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_SNAP_N        GPIO_NUM_2   /* SW2 SNAP, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_3   /* SW4 POWER, RTC wake, JTAG strap=1 */

/* Display QSPI (SPI2_HOST — dedicated to CO5300 480x480 AMOLED) */
#define CHARM_GPIO_OLED_D0           GPIO_NUM_4
#define CHARM_GPIO_OLED_D1           GPIO_NUM_5
#define CHARM_GPIO_OLED_D2           GPIO_NUM_6
#define CHARM_GPIO_OLED_D3           GPIO_NUM_7
#define CHARM_GPIO_OLED_CS_N         GPIO_NUM_8   /* ext 10k PU */
#define CHARM_GPIO_OLED_SCLK         GPIO_NUM_9

/* Shared SPI3_HOST & I2C0 / Interrupts */
#define CHARM_GPIO_CAM_CS_N          GPIO_NUM_10  /* SPI3 CS0 -> U16 HX6538-A, 10k PU */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_11  /* U15 PCA9535AHF INT#, RTC wake, 10k PU */
#define CHARM_GPIO_FP_CS_N           GPIO_NUM_12  /* SPI3 CS1 -> J7 FP1 strip, 10k PU */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_13  /* U10 BMI270 INT1 WoM, RTC wake */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_14  /* Shared I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_15  /* Shared I2C0 400kHz, ext 4.7k PU */

/* Cellular Cat-1 bis UART1 (Quectel EG800Q-NA via U17 TXU0204 / U23 TXU0102) */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_16
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_17
#define CHARM_GPIO_MODEM_RTS         GPIO_NUM_18
#define CHARM_GPIO_USB_D_N           GPIO_NUM_19  /* USB-C D- (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_USB_D_P           GPIO_NUM_20  /* USB-C D+ (USB Serial/JTAG + OTG) */

/* Soldered 32 GB eMMC 5.1 (U_EMMC KLMBG2JETD-B041, 1-bit SDMMC @ 40 MHz) */
#define CHARM_GPIO_EMMC_CLK          GPIO_NUM_21
#define CHARM_GPIO_EMMC_CMD          GPIO_NUM_38  /* ext 10k PU */
#define CHARM_GPIO_EMMC_D0           GPIO_NUM_39  /* ext 10k PU */

/* Full-duplex I2S0 (MK1 ICS-43434 + U9 MAX98357A) */
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_40
#define CHARM_GPIO_I2S_WS            GPIO_NUM_41
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_42  /* 10k PD when Q1 cuts MK1 */
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_43  /* Reclaimed U0TXD */

/* Shared SPI3_HOST & Modem Strapping/Flow */
#define CHARM_GPIO_SPI3_MOSI         GPIO_NUM_44  /* Reclaimed U0RXD */
#define CHARM_GPIO_MODEM_CTS         GPIO_NUM_45  /* Strapping VDD_SPI: ext 10k PD */
#define CHARM_GPIO_MODEM_PWRKEY_CTL  GPIO_NUM_46  /* Strapping LOG_MSG: ext 100k PD -> Q3 */
#define CHARM_GPIO_SPI3_MISO         GPIO_NUM_47  /* ext 10k PU */
#define CHARM_GPIO_SPI3_SCLK         GPIO_NUM_48

/* RTC ext1 wake mask for deep sleep (TP_INT_N & FP_IRQ_N wake via EXP_INT_N). */
#define CHARM_RTC_WAKE_BASE_MASK ( \
    (1ULL << CHARM_GPIO_BTN_TALK_N) | \
    (1ULL << CHARM_GPIO_BTN_SNAP_N) | \
    (1ULL << CHARM_GPIO_BTN_POWER_N) | \
    (1ULL << CHARM_GPIO_EXP_INT_N) | \
    (1ULL << CHARM_GPIO_IMU_INT1))

/* --------------------------------------------------------------------------
 * U15 PCA9535AHF,128 (0x20) 16-bit I2C Expander Bit Masks
 * -------------------------------------------------------------------------- */
#define CHARM_EXP_LCD_RST_N          (1u << 0)   /* P0.0 Out: DISP1 CO5300 RESET# */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out: TP1 CST9220 RESET# */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out: U18/U20/U21/U22, 100k PD */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In : U5 BQ24074 CHG#, 100k PU */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out: U8 EN + U13 ON, 100k PD */
#define CHARM_EXP_DISP_PWR_EN        (1u << 5)   /* P0.5 Out: U24 TPS22916 DISP1 3.3V gate */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out: Q4 gate -> U3 RESET_N, 100k PD */
#define CHARM_EXP_FP_PWR_EN          (1u << 7)   /* P0.7 Out: Q6->Q5 -> FP1 VCC, 100k PD */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out: U9 MAX98357A SD_MODE#, 100k PD */
#define CHARM_EXP_FP_IRQ_N           (1u << 9)   /* P1.1 In : J7 FP1 finger detect / IRQ */
#define CHARM_EXP_CAM_SYNC           (1u << 10)  /* P1.2 In : U16 HX6538 GPIO_INT */
#define CHARM_EXP_TP_INT_N           (1u << 11)  /* P1.3 In : TP1 CST9220 INT#, 100k PU */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In : SW3 Pos1 LOCK, 100k PU */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In : SW3 Pos3 MIC-OFF, 100k PU */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In : U3 RI (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In : U3 STATUS (via U23 TXU0102) */

#define CHARM_EXP_OUTPUT_MASK ( \
    CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N | CHARM_EXP_CAM_PWR_EN | \
    CHARM_EXP_MODEM_EN | CHARM_EXP_DISP_PWR_EN | CHARM_EXP_MODEM_RST_CTL | \
    CHARM_EXP_FP_PWR_EN | CHARM_EXP_AMP_SD_N)

#define CHARM_EXP_INPUT_MASK ((uint16_t)(~CHARM_EXP_OUTPUT_MASK))
#define CHARM_EXP_BOOT_OUTPUT_STATE  0x0000u

/* --------------------------------------------------------------------------
 * Shared I2C0 Addresses (400 kHz on GPIO14 SCL / GPIO15 SDA)
 * -------------------------------------------------------------------------- */
#define CHARM_BOARD_NAME             "charm-v6"
#define CHARM_I2C_PORT               0
#define CHARM_I2C_FREQ_HZ            400000u
#define CHARM_AUDIO_SAMPLE_RATE_HZ   16000u
#define CHARM_CAM_MAX_FRAME_BYTES    153600u    /* 150 KB max JPEG */
#define CHARM_I2C_ADDR_PCA9535       0x20u
#define CHARM_I2C_ADDR_MAX17048      0x36u
#define CHARM_I2C_ADDR_ST25DV_USER   0x53u
#define CHARM_I2C_ADDR_ST25DV_SYS    0x57u
#define CHARM_I2C_ADDR_TOUCH         0x5Au      /* TP1 CST9220 behind U25 SD1/SC1 */
#define CHARM_I2C_ADDR_HAPTIC        0x5Au      /* U12 DRV2605L behind U25 SD0/SC0 */
#define CHARM_I2C_ADDR_DRV2605L      CHARM_I2C_ADDR_HAPTIC
#define CHARM_I2C_ADDR_BMI270        0x68u      /* U10 BMI270 6-axis IMU */
#define CHARM_I2C_ADDR_MUX           0x70u      /* U25 TCA9548APWR (all ch off at POR) */
#define CHARM_I2C_MUX_CH_HAPTIC      0x01u      /* U25 channel 0 (SD0/SC0 -> DRV2605L) */
#define CHARM_I2C_MUX_CH_TOUCH       0x02u      /* U25 channel 1 (SD1/SC1 -> CST9220) */
#define CHARM_I2C_MUX_CH_NONE        0x00u

/* --------------------------------------------------------------------------
 * Display QSPI (SPI2), Shared SPI3, eMMC, Radio, Auth & Power Parameters
 * -------------------------------------------------------------------------- */
#define CHARM_OLED_SPI_HOST          SPI2_HOST
#define CHARM_OLED_H_RES             480
#define CHARM_OLED_V_RES             480
#define CHARM_OLED_QSPI_HZ           40000000u  /* 40 MHz CO5300 QSPI */

#define CHARM_AUX_SPI_HOST           SPI3_HOST
#define CHARM_SPI3_CAM_HZ            12000000u  /* 12 MHz HX6538 SSCMA */
#define CHARM_SPI3_FP_HZ             8000000u   /* 8 MHz FPC1540/GF3208-class SPI strip */

#define CHARM_EMMC_SDMMC_KHZ         40000u     /* 40 MHz 1-bit SDMMC */
#define CHARM_EMMC_MOUNT_POINT       "/sdcard"

#define CHARM_MODEM_UART_PORT        UART_NUM_1
#define CHARM_MODEM_BAUD_INIT        115200
#define CHARM_MODEM_BAUD_FAST        921600

#define CHARM_FP_MIN_OFF_MS          2000u      /* >= 2.0 s off-to-on cooldown guard */

#define CHARM_WIFI_OUTAGE_WAKE_MS    (120u * 1000u)  /* 2 min offline -> wake modem */
#define CHARM_WIFI_STABLE_OFF_MS     (300u * 1000u)  /* 5 min Wi-Fi stable -> modem OFF */
#define CHARM_BATTERY_SHUTDOWN_MV    3250

esp_err_t board_charm_init(void);
void board_charm_deinit(void);
bool board_charm_usb_vbus_present(void);
bool board_charm_pwr_btn_pressed(void);
void *board_charm_expander(void);
void *board_charm_audio(void);
const void *board_charm_i2c_ops(void);
#if defined(ESP_PLATFORM)
i2c_master_bus_handle_t board_charm_i2c0_bus_handle(void);
#endif

#ifdef __cplusplus
}
#endif
