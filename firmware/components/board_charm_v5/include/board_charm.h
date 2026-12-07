/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Single source of truth for Charm v5 hardware pinout, U15 PCA9535PW bitmasks,
 * I2C addresses, and bus timing (1:1 with docs/board-spec.md v5 and
 * docs/firmware-architecture.md).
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
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* --------------------------------------------------------------------------
 * Native ESP32-S3-WROOM-1-N16R8 GPIOs (GPIO35-37 reserved for Octal PSRAM)
 * -------------------------------------------------------------------------- */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0   /* Recovery strap pad (PU=1 SPI boot) */
#define CHARM_GPIO_BTN_TALK_N        GPIO_NUM_1   /* SW1 TALK, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_SNAP_N        GPIO_NUM_2   /* SW2 SNAP, RTC wake, ext 10k PU */
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_3   /* SW4 POWER, RTC wake, JTAG strap=1 */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_4   /* U15 PCA9535PW INT#, RTC wake, 10k PU */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_5   /* U10 LSM6DS3TR-C INT1, RTC wake */
#define CHARM_GPIO_TP_INT_N          GPIO_NUM_6   /* TP1 FT6336U INT#, RTC wake, 10k PU */
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_7   /* Shared I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_8   /* Shared I2C0 400kHz, ext 4.7k PU */
#define CHARM_GPIO_EPD_BUSY          GPIO_NUM_9   /* EPD1 UC8253 BUSY# (active LOW) */
#define CHARM_GPIO_EPD_CS_N          GPIO_NUM_10  /* SPI2 CS0 -> EPD1 CS#, 10k PU */
#define CHARM_GPIO_SPI2_MOSI         GPIO_NUM_11  /* Shared SPI2_HOST MOSI */
#define CHARM_GPIO_SPI2_SCLK         GPIO_NUM_12  /* Shared SPI2_HOST SCLK */
#define CHARM_GPIO_SPI2_MISO         GPIO_NUM_13  /* Shared SPI2_HOST MISO (SD + HX6538) */
#define CHARM_GPIO_EPD_DC            GPIO_NUM_14  /* EPD1 D/C# */
#define CHARM_GPIO_SD_CS_N           GPIO_NUM_15  /* SPI2 CS1 -> J4 microSD CS#, 10k PU */
#define CHARM_GPIO_CAM_CS_N          GPIO_NUM_16  /* SPI2 CS2 -> U16 HX6538 CS#, 10k PU */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_17  /* UART1 TX -> U17 TXU0204 -> U3 RXD */
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_18  /* UART1 RX <- U17 TXU0204 <- U3 TXD */
#define CHARM_GPIO_USB_D_N           GPIO_NUM_19  /* USB-C D- (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_USB_D_P           GPIO_NUM_20  /* USB-C D+ (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_FL_PWM            GPIO_NUM_21  /* LEDC 25kHz -> U14 TLV9001S, 100k PD */
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_38  /* Shared I2S0 BCLK (MK1 + U9) */
#define CHARM_GPIO_I2S_WS            GPIO_NUM_39  /* Shared I2S0 WS (MK1 + U9) */
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_40  /* I2S0 DIN <- MK1 (10k PD when Q1 off) */
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_41  /* I2S0 DOUT -> U9 MAX98357A */
#define CHARM_GPIO_MODEM_RTS         GPIO_NUM_42  /* UART1 RTS -> U17 -> U3 CTS */
#define CHARM_GPIO_UART0_TX          GPIO_NUM_43  /* Debug test pad TP_UART0_TX */
#define CHARM_GPIO_UART0_RX          GPIO_NUM_44  /* Debug test pad TP_UART0_RX */
#define CHARM_GPIO_MODEM_CTS         GPIO_NUM_45  /* UART1 CTS <- U17 <- U3 RTS (10k PD strap) */
#define CHARM_GPIO_MODEM_PWRKEY_CTL  GPIO_NUM_46  /* Q3 gate -> U3 PWRKEY (100k PD strap) */
#define CHARM_GPIO_FP_TX             GPIO_NUM_47  /* UART2 TX -> R502-A RXD (0V when FP off) */
#define CHARM_GPIO_FP_RX             GPIO_NUM_48  /* UART2 RX <- R502-A TXD */

/* RTC ext1 wake mask for deep sleep (touch TP_INT_N added only when armed). */
#define CHARM_RTC_WAKE_BASE_MASK ( \
    (1ULL << CHARM_GPIO_BTN_TALK_N) | \
    (1ULL << CHARM_GPIO_BTN_SNAP_N) | \
    (1ULL << CHARM_GPIO_BTN_POWER_N) | \
    (1ULL << CHARM_GPIO_EXP_INT_N) | \
    (1ULL << CHARM_GPIO_IMU_INT1))
#define CHARM_RTC_WAKE_TOUCH_MASK (1ULL << CHARM_GPIO_TP_INT_N)

/* --------------------------------------------------------------------------
 * U15 PCA9535PW (0x20) 16-bit I2C Expander Bit Masks
 * -------------------------------------------------------------------------- */
#define CHARM_EXP_EPD_RST_N          (1u << 0)   /* P0.0 Out: EPD1 RES# */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out: TP1 FT6336U RST# */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out: U18/U20/U21, 100k PD */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In : U5 BQ24074 CHG#, 100k PU */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out: U8 EN + U13 ON, 100k PD */
#define CHARM_EXP_FL_EN              (1u << 5)   /* P0.5 Out: U14 TLV9001S SHDN#, 100k PD */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out: Q4 gate -> U3 RESET, 100k PD */
#define CHARM_EXP_FP_PWR_EN          (1u << 7)   /* P0.7 Out: Q6->Q5 -> FP1 VCC, 100k PD */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out: U9 MAX98357A SD_MODE#, 100k PD */
#define CHARM_EXP_FP_WAKEUP_N        (1u << 9)   /* P1.1 In : J7 R502-A WAKEUP, 100k PU */
#define CHARM_EXP_CAM_SYNC           (1u << 10)  /* P1.2 In : U16 HX6538 GPIO_INT */
#define CHARM_EXP_SD_CD_N            (1u << 11)  /* P1.3 In : J4 microSD SD_CD, 100k PU */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In : SW3 Pos1 LOCK, 100k PU */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In : SW3 Pos3 MIC-OFF, 100k PU */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In : U3 RI (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In : U3 STATUS (via U23 TXU0102) */

#define CHARM_EXP_OUTPUT_MASK ( \
    CHARM_EXP_EPD_RST_N | CHARM_EXP_TP_RST_N | CHARM_EXP_CAM_PWR_EN | \
    CHARM_EXP_MODEM_EN | CHARM_EXP_FL_EN | CHARM_EXP_MODEM_RST_CTL | \
    CHARM_EXP_FP_PWR_EN | CHARM_EXP_AMP_SD_N)

#define CHARM_EXP_INPUT_MASK ((uint16_t)(~CHARM_EXP_OUTPUT_MASK))
#define CHARM_EXP_BOOT_OUTPUT_STATE  0x0000u

/* --------------------------------------------------------------------------
 * Shared I2C0 Addresses (400 kHz on GPIO7/GPIO8)
 * -------------------------------------------------------------------------- */
#define CHARM_BOARD_NAME             "charm-v5"
#define CHARM_I2C_PORT               0
#define CHARM_I2C_FREQ_HZ            400000u
#define CHARM_AUDIO_SAMPLE_RATE_HZ   16000u
#define CHARM_CAM_MAX_FRAME_BYTES    153600u    /* 150 KB max JPEG */
#define CHARM_I2C_ADDR_PCA9535       0x20u
#define CHARM_I2C_ADDR_MAX17048      0x36u
#define CHARM_I2C_ADDR_FT6336U       0x38u
#define CHARM_I2C_ADDR_ST25DV_USER   0x53u
#define CHARM_I2C_ADDR_ST25DV_SYS    0x57u
#define CHARM_I2C_ADDR_DRV2605L      0x5Au
#define CHARM_I2C_ADDR_LSM6DS3       0x6Au

/* --------------------------------------------------------------------------
 * SPI2, Display, Frontlight, Radio, Auth & Power Parameters
 * -------------------------------------------------------------------------- */
#define CHARM_EPD_WIDTH              416
#define CHARM_EPD_HEIGHT             240
#define CHARM_SPI2_EPD_HZ            10000000u  /* 10 MHz UC8253 */
#define CHARM_SPI2_SD_KHZ            20000u     /* 20 MHz SDSPI */
#define CHARM_SPI2_CAM_HZ            12000000u  /* 12 MHz HX6538 SSCMA */

#define CHARM_FL_PWM_HZ              25000u
#define CHARM_FL_PWM_RES_BITS        10u        /* 0..1023 duty */
#define CHARM_FL_MAX_CURRENT_MA      56u        /* 0.124V / 2.2 ohm <= 60mA FT21 max */

#define CHARM_MODEM_UART_PORT        1          /* UART_NUM_1 */
#define CHARM_MODEM_BAUD_INIT        115200
#define CHARM_MODEM_BAUD_FAST        921600
#define CHARM_FP_UART_PORT           2          /* UART_NUM_2 */
#define CHARM_FP_BAUD                57600
#define CHARM_FP_MIN_OFF_MS          2000u      /* R502-A >= 2.0 s off-to-on rule */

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

#ifdef __cplusplus
}
#endif
