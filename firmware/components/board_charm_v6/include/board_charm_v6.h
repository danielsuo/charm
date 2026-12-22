/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Single source of truth for Charm v6 Rev A (1.78" Stacked W1, DO0180FMST08 AMOLED) pinout,
 * dual PCA9535AHF,128 (U15 0x20 + U26 0x21) bitmasks, U25 TCA9548ARGER mux,
 * I2C addresses, and bus timing (synced 1:1 with KiCad schematic & firmware-architecture.md).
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
#define GPIO_NUM_33 33
#define GPIO_NUM_34 34
#define GPIO_NUM_35 35
#define GPIO_NUM_36 36
#define GPIO_NUM_37 37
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
#define UART_NUM_1  1
#define UART_NUM_2  2
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* --------------------------------------------------------------------------
 * Native ESP32-S3FN8 GPIOs (38 usable 3.3V; GPIO26-32 wired Flash + Quad PSRAM)
 * -------------------------------------------------------------------------- */
#define CHARM_GPIO_BOOT_PAD          GPIO_NUM_0   /* Recovery strap pad (PU=1 SPI boot) */
#define CHARM_GPIO_BTN_POWER_N       GPIO_NUM_1   /* SW4 POWER, dedicated native RTC wake, ext 10k PU */
#define CHARM_GPIO_GNSS_RXD          GPIO_NUM_2   /* UART2 RX <- U33 TXU0202DCUR <- U29 AT6558R-5N32 TXD */

/* Display QSPI (SPI2_HOST — dedicated to 1.78" DO0180FMST08 368x448 SH8601/CO5300 AMOLED) */
#define CHARM_GPIO_OLED_D0           GPIO_NUM_4
#define CHARM_GPIO_OLED_D1           GPIO_NUM_5
#define CHARM_GPIO_OLED_D2           GPIO_NUM_6
#define CHARM_GPIO_OLED_D3           GPIO_NUM_7
#define CHARM_GPIO_OLED_CS_N         GPIO_NUM_8   /* ext 10k PU */
#define CHARM_GPIO_OLED_SCLK         GPIO_NUM_9

/* Direct 8-bit DVP Camera (J6 OV5640-FF 5MP via LCD_CAM; SCCB 0x3C on +2V8_CAM behind U25 Ch1, fixed +1V5_CAM DVDD) */
#define CHARM_GPIO_CAM_D0            GPIO_NUM_3   /* Y2 (JTAG strap safe: OV5640 off at boot) */
#define CHARM_GPIO_CAM_D1            GPIO_NUM_10  /* Y3 */
#define CHARM_GPIO_CAM_D2            GPIO_NUM_12  /* Y4 */
#define CHARM_GPIO_CAM_D3            GPIO_NUM_33  /* Y5 (freed by Quad PSRAM) */
#define CHARM_GPIO_CAM_D4            GPIO_NUM_34  /* Y6 (freed by Quad PSRAM) */
#define CHARM_GPIO_CAM_D5            GPIO_NUM_35  /* Y7 (freed by Quad PSRAM) */
#define CHARM_GPIO_CAM_D6            GPIO_NUM_36  /* Y8 (freed by Quad PSRAM) */
#define CHARM_GPIO_CAM_VSYNC         GPIO_NUM_37  /* Freed by Quad PSRAM */
#define CHARM_GPIO_CAM_HREF          GPIO_NUM_44  /* Reclaimed U0RXD */
#define CHARM_GPIO_CAM_D7            GPIO_NUM_46  /* Y9 (Boot strap: R57 10k PD, OV5640 off at boot) */
#define CHARM_GPIO_CAM_PCLK          GPIO_NUM_47  /* 3.3V on ESP32-S3FN8 */
#define CHARM_GPIO_CAM_XCLK          GPIO_NUM_48  /* LEDC 20 MHz */

/* Shared I2C0 & Wired-OR Expander / IMU Wake Interrupts */
#define CHARM_GPIO_EXP_INT_N         GPIO_NUM_11  /* Wired-OR U15 (0x20) + U26 (0x21) INT#, RTC wake */
#define CHARM_GPIO_IMU_INT1          GPIO_NUM_13  /* U10 BMI270 INT1 WoM, RTC wake */
#define CHARM_GPIO_I2C_SCL           GPIO_NUM_14  /* Shared I2C0 400kHz, ext 3.6k PU (R28) */
#define CHARM_GPIO_I2C_SDA           GPIO_NUM_15  /* Shared I2C0 400kHz, ext 3.6k PU (R29) */

/* Cellular Cat-1 bis 2-wire UART1 (via U17 SN74AVC4T774RSVR) & G1 Standalone GNSS UART2 */
#define CHARM_GPIO_MODEM_TX          GPIO_NUM_16  /* 2-wire UART1 TX -> U17 -> EG800Q-NA */
#define CHARM_GPIO_MODEM_RX          GPIO_NUM_17  /* 2-wire UART1 RX <- U17 <- EG800Q-NA */
#define CHARM_GPIO_GNSS_TXD          GPIO_NUM_18  /* UART2 TX -> U33 TXU0202DCUR -> U29 AT6558R-5N32 RXD */
#define CHARM_GPIO_USB_D_N           GPIO_NUM_19  /* USB-C D- (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_USB_D_P           GPIO_NUM_20  /* USB-C D+ (USB Serial/JTAG + OTG) */
#define CHARM_GPIO_STRAPPING_45      GPIO_NUM_45  /* VDD_SPI=3.3V strap: ext 10k PD R56 kept on PCB (spare, never pull HIGH at boot) */

/* Soldered 32 GB eMMC 5.1 (U_EMMC KLMBG2JETD-B041, 1-bit SDMMC @ 40 MHz) */
#define CHARM_GPIO_EMMC_CLK          GPIO_NUM_21
#define CHARM_GPIO_EMMC_CMD          GPIO_NUM_38  /* ext 10k PU */
#define CHARM_GPIO_EMMC_D0           GPIO_NUM_39  /* ext 10k PU */

/* Full-duplex I2S0 (MK1 ICS-43434 + U9 MAX98357A) */
#define CHARM_GPIO_I2S_BCLK          GPIO_NUM_40
#define CHARM_GPIO_I2S_WS            GPIO_NUM_41
#define CHARM_GPIO_I2S_DIN           GPIO_NUM_42  /* R51 100k PD when Q1 cuts MK1 */
#define CHARM_GPIO_I2S_DOUT          GPIO_NUM_43  /* Reclaimed U0TXD */

/* RTC ext1 wake mask for deep sleep (SW1/SW2/TP_INT_N/MODEM_RI_N wake via EXP_INT_N). */
#define CHARM_RTC_WAKE_BASE_MASK ( \
    (1ULL << CHARM_GPIO_BTN_POWER_N) | \
    (1ULL << CHARM_GPIO_EXP_INT_N) | \
    (1ULL << CHARM_GPIO_IMU_INT1))

/* --------------------------------------------------------------------------
 * U15 PCA9535AHF,128 (0x20) 16-bit I2C Expander Bit Masks
 * -------------------------------------------------------------------------- */
#define CHARM_EXP_LCD_RST_N          (1u << 0)   /* P0.0 Out: DISP1 DO0180FMST08 RESET# (J4 Pin 1) */
#define CHARM_EXP_TP_RST_N           (1u << 1)   /* P0.1 Out: TP1 FT3168/CST820 RESET# (J4 Pin 14) */
#define CHARM_EXP_CAM_PWR_EN         (1u << 2)   /* P0.2 Out: U18 TPS22916CNYFPR + U21 TLV75728P (+2V8_CAM AVDD+DOVDD) + U27 TLV75515P (+1V5_CAM DVDD) */
#define CHARM_EXP_CHG_STAT_N         (1u << 3)   /* P0.3 In : U5 BQ24074 CHG#, 100k PU */
#define CHARM_EXP_MODEM_EN           (1u << 4)   /* P0.4 Out: U8 EN + U13 ON, 100k PD (S2 J8 Nano-SIM) */
#define CHARM_EXP_DISP_PWR_EN        (1u << 5)   /* P0.5 Out: U24 TPS22916CNYFPR +3V3_DISP gate (J4 VCI/VDDIO/DSI_PWR_EN/IM1:0) */
#define CHARM_EXP_MODEM_RST_CTL      (1u << 6)   /* P0.6 Out: Q4 gate -> U3 RESET_N, 100k PD */
#define CHARM_EXP_GNSS_PWR_EN        (1u << 7)   /* P0.7 Out: U28 TPS22916CNYFPR +3V3_GNSS gate + U33 TXU0202DCUR OE, R64 100k PD */
#define CHARM_EXP_AMP_SD_N           (1u << 8)   /* P1.0 Out: U9 MAX98357A SD_MODE#, 100k PD */
#define CHARM_EXP_GNSS_1PPS          (1u << 9)   /* P1.1 In : U29 AT6558R-5N32 1PPS pulse */
#define CHARM_EXP_LCD_TE             (1u << 10)  /* P1.2 In : DISP1 DO0180FMST08 LCD_TE (J4 Pin 2) */
#define CHARM_EXP_TP_INT_N           (1u << 11)  /* P1.3 In : TP1 FT3168/CST820 INT# (J4 Pin 12, 10k PU to +3V3_DISP) */
#define CHARM_EXP_SW3_LOCK_N         (1u << 12)  /* P1.4 In : SW3 Pos1 LOCK, 100k PU */
#define CHARM_EXP_SW3_MICOFF_N       (1u << 13)  /* P1.5 In : SW3 Pos3 MIC-OFF, 100k PU */
#define CHARM_EXP_MODEM_RI_N         (1u << 14)  /* P1.6 In : U3 RI (via U23 TXU0102) */
#define CHARM_EXP_MODEM_STATUS       (1u << 15)  /* P1.7 In : U3 STATUS (via U23 TXU0102) */

#define CHARM_EXP_OUTPUT_MASK ( \
    CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N | CHARM_EXP_CAM_PWR_EN | \
    CHARM_EXP_MODEM_EN | CHARM_EXP_DISP_PWR_EN | CHARM_EXP_MODEM_RST_CTL | \
    CHARM_EXP_GNSS_PWR_EN | CHARM_EXP_AMP_SD_N)

#define CHARM_EXP_INPUT_MASK ((uint16_t)(~CHARM_EXP_OUTPUT_MASK))
/* Periodic status inputs excluded from button/wake edge dispatch (TE kept OFF via 0x34). */
#define CHARM_EXP_NOISY_INPUT_MASK   (CHARM_EXP_GNSS_1PPS | CHARM_EXP_LCD_TE)
#define CHARM_EXP_BOOT_OUTPUT_STATE  0x0000u

/* --------------------------------------------------------------------------
 * U26 PCA9535AHF,128 (0x21) Secondary 16-bit I2C Expander Bit Masks
 * -------------------------------------------------------------------------- */
#define CHARM_EXP2_SW1_TALK_N        (1u << 0)   /* P0.0 In : SW1 TALK button, R21 10k PU -> U26 INT# */
#define CHARM_EXP2_SW2_SNAP_N        (1u << 1)   /* P0.1 In : SW2 SNAP button, R22 10k PU -> U26 INT# */
#define CHARM_EXP2_MODEM_PWRKEY_CTL  (1u << 2)   /* P0.2 Out: Q3 -> U3 PWRKEY, 100k PD */
#define CHARM_EXP2_GNSS_RST_N        (1u << 3)   /* P0.3 OD : U29 AT6558R-5N32 RST_N (active-LOW open-drain, R67 DNP; Hi-Z in sleep/run) */
#define CHARM_EXP2_CAM_PWDN          (1u << 4)   /* P0.4 Out: J6 OV5640-FF PWDN (0=Norm, 1=Sleep, 10k PD) */
#define CHARM_EXP2_CAM_RST_N         (1u << 5)   /* P0.5 Out: J6 OV5640-FF RESET# (0=Reset, 1=Norm, 10k PD) */
#define CHARM_EXP2_RF_SW_GNSS        (1u << 6)   /* P0.6 Out: U31 BGS12P2L6E6327 CTRL (0=LTE RF1, 1=GNSS RF2, 10k PD) */
#define CHARM_EXP2_USB_PGOOD_N       (1u << 7)   /* P0.7 In : U5 BQ24074 PGOOD# (active-LOW VBUS good, R9 100k PU) */
#define CHARM_EXP2_I2C_MUX_RST_N     (1u << 8)   /* P1.0 Out: U25 TCA9548A RESET# (active-LOW, R75 100k PU; boot=1) */
#define CHARM_EXP2_CHG_CE            (1u << 9)   /* P1.1 Out: U5 BQ24074 /CE (net CHG_CE, R82 100k PD; 0=charge, 1=inhibit >=43C) */

/* GNSS_RST_N is emulated open-drain (Hi-Z input unless actively driving LOW) to avoid 32-64 uA sleep drain into U29 internal RSTN PU. */
#define CHARM_EXP2_OPEN_DRAIN_MASK   CHARM_EXP2_GNSS_RST_N

#define CHARM_EXP2_OUTPUT_MASK ( \
    CHARM_EXP2_MODEM_PWRKEY_CTL | \
    CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N | \
    CHARM_EXP2_RF_SW_GNSS | CHARM_EXP2_I2C_MUX_RST_N | \
    CHARM_EXP2_CHG_CE)

#define CHARM_EXP2_INPUT_MASK ((uint16_t)(~CHARM_EXP2_OUTPUT_MASK))
/* Keep U25 TCA9548A RESET# deasserted HIGH (0 uA across R75 100k PU) and CHG_CE LOW (charge enabled, 0 uA across R82); P1.2..P1.7 held LOW by R76 100k PD. */
#define CHARM_EXP2_BOOT_OUTPUT_STATE CHARM_EXP2_I2C_MUX_RST_N

/* Rev A.1b BQ24074 (U5, SLUS810N p.8-10): EN1=+VSYS, EN2=GND selects USB500 mode (internal 450-500 mA IIN limit + 4.50 V VIN-DPM;
 * R3=3.4k C4940 on ILIM pin 12 is retained/inactive in USB500 and sets 456 mA typ only when EN2=HI, EN1=LO);
 * R4=5.1k C25905 -> 174.5 mA typ / 193.1 mA max (0.55C nom / 0.644C min-cap on 320/300 mAh LP402535-PCM); TS -> J_BT1.2 (RT1 MF52B103F3950L100 C5439719, R7 DNP);
 * U5.4 /CE -> U26 P1.1 (CHG_CE, R82 100k PD; inhibit >=43.0 C / resume <=40.0 C via U10 BMI270). */
#define CHARM_BQ24074_ICHG_MA            175u
#define CHARM_BQ24074_ICHG_MAX_MA        193u
#define CHARM_BQ24074_USB500_MIN_MA      450u
#define CHARM_BQ24074_USB500_MAX_MA      500u  /* Active input limit in Rev A.1 USB500 (EN1=HI, EN2=LO) */
#define CHARM_BQ24074_RILIM_MA           456u  /* R3=3.4k (K_ILIM/R3), inactive while EN1=HI, EN2=LO */
#define CHARM_BQ24074_VINDPM_MV          4500u
#define CHARM_CHG_THERMAL_INHIBIT_C_X10  430   /* 43.0 C: drive U26 P1.1 CHG_CE HIGH */
#define CHARM_CHG_THERMAL_RESUME_C_X10   400   /* 40.0 C: drive U26 P1.1 CHG_CE LOW (3.0 C hysteresis) */

/* Rev A.1 regulated rails: U7 TPS63020 R10=1.0M/R11=187k 0.1% -> 3.174V nom (3.137-3.211V PWM, <=3.338V PFM < U31 3.40V);
 * U21 TLV75728PDBVR -> 2.80V (+2V8_CAM AVDD+DOVDD); U27 TLV75515PDBVR -> 1.50V (+1V5_CAM DVDD). */
#define CHARM_RAIL_3V3_NOM_MV            3174u
#define CHARM_RAIL_CAM_2V8_MV            2800u
#define CHARM_RAIL_CAM_1V5_MV            1500u

/* --------------------------------------------------------------------------
 * Shared I2C0 Addresses (400 kHz on GPIO14 SCL / GPIO15 SDA; R28/R29 = 3.6k C25891; NFC dropped in Rev A.1)
 * -------------------------------------------------------------------------- */
#define CHARM_BOARD_NAME             "charm-v6"
#define CHARM_I2C_PORT               0
#define CHARM_I2C_FREQ_HZ            400000u
#define CHARM_AUDIO_SAMPLE_RATE_HZ   16000u
#define CHARM_CAM_MAX_FRAME_BYTES    (1024u * 1024u) /* 1 MiB max JPEG (OV5640-FF 5MP) */
#define CHARM_I2C_ADDR_TOUCH_CST820  0x15u      /* TP1 CST820 (V2 CO5300AF-05) behind U25 Ch2 (SD2/SC2) */
#define CHARM_I2C_ADDR_TOUCH_FT3168  0x38u      /* TP1 FT3168 (V1 SH8601) behind U25 Ch2 (SD2/SC2) */
#define CHARM_I2C_ADDR_TOUCH         CHARM_I2C_ADDR_TOUCH_CST820
#define CHARM_I2C_ADDR_PCA9535       0x20u
#define CHARM_I2C_ADDR_PCA9535_2     0x21u
#define CHARM_I2C_ADDR_MAX17048      0x36u
#define CHARM_I2C_ADDR_CAM_OV5640    0x3Cu      /* J6 OV5640-FF 5MP SCCB behind U25 Ch1 (fixed +1V5_CAM DVDD) */
#define CHARM_I2C_ADDR_CAM           CHARM_I2C_ADDR_CAM_OV5640
#define CHARM_I2C_ADDR_HAPTIC        0x5Au      /* U12 DRV2605L behind U25 Ch0 (SD0/SC0) */
#define CHARM_I2C_ADDR_DRV2605L      CHARM_I2C_ADDR_HAPTIC
#define CHARM_I2C_ADDR_BMI270        0x68u      /* U10 BMI270 6-axis IMU + on-chip temp (0x22..0x23, 1/512 K/LSB, 0x0000=23 C) */
#define CHARM_I2C_ADDR_MUX           0x70u      /* U25 TCA9548ARGER (all ch off at POR) */
#define CHARM_I2C_MUX_CH_HAPTIC      0x01u      /* U25 channel 0 (SD0/SC0 -> DRV2605L) */
#define CHARM_I2C_MUX_CH_CAM         0x02u      /* U25 channel 1 (SD1/SC1 -> OV5640-FF SCCB) */
#define CHARM_I2C_MUX_CH_TOUCH       0x04u      /* U25 channel 2 (SD2/SC2 -> FT3168 0x38 / CST820 0x15) */
#define CHARM_I2C_MUX_CH_NONE        0x00u

/* U12 DRV2605LDGST (C425927) locked Rev A.1 closed-loop LRA registers for M1 LEADER LD0832AA-0099F (C2682305, 1.8 Vrms, 235 Hz). */
#define CHARM_DRV2605L_LRA_LIB           0x06u  /* Reg 0x03: LRA ROM waveform library */
#define CHARM_DRV2605L_LRA_RATED_VOLT    0x46u  /* Reg 0x16: 1.79 Vrms closed-loop @ f0=235 Hz, t_SAMPLE=300 us */
#define CHARM_DRV2605L_LRA_OD_CLAMP      0x7Eu  /* Reg 0x17: 2.69 Vpk closed-loop overdrive clamp */
#define CHARM_DRV2605L_LRA_FEEDBACK      0xB6u  /* Reg 0x1A: N_ERM_LRA=1 (LRA), FB_BRAKE=4x, LOOP_GAIN=med, BEMF_GAIN=2 */
#define CHARM_DRV2605L_LRA_CONTROL1      0x90u  /* Reg 0x1B: STARTUP_BOOST=1, DRIVE_TIME=16 (2.1 ms ~ 1/(2*235 Hz)) */

/* --------------------------------------------------------------------------
 * Display QSPI (SPI2), eMMC, Radio, Auth & Power Params
 * -------------------------------------------------------------------------- */
#define CHARM_OLED_SPI_HOST          SPI2_HOST
#define CHARM_OLED_H_RES             368
#define CHARM_OLED_V_RES             448
#define CHARM_OLED_CO5300_X_GAP      16         /* V2 CO5300AF-05 (CST820) starts 16 cols in; V1 SH8601 = 0 */
#define CHARM_OLED_QSPI_HZ           40000000u  /* 40 MHz SH8601/CO5300 QSPI (DO0180FMST08) */

#define CHARM_CAM_XCLK_HZ            20000000u  /* 20 MHz OV5640-FF LEDC XCLK */

#define CHARM_EMMC_SDMMC_KHZ         40000u     /* 40 MHz 1-bit SDMMC */
#define CHARM_EMMC_MOUNT_POINT       "/sdcard"

#define CHARM_MODEM_UART_PORT        UART_NUM_1
#define CHARM_MODEM_BAUD_INIT        115200
#define CHARM_MODEM_BAUD_FAST        460800

#define CHARM_GNSS_UART_PORT         UART_NUM_2
#define CHARM_GNSS_UART_RX_GPIO      CHARM_GPIO_GNSS_RXD
#define CHARM_GNSS_UART_TX_GPIO      CHARM_GPIO_GNSS_TXD
#define CHARM_GNSS_BAUD_INIT         9600
#define CHARM_GNSS_BAUD_FAST         115200

#define CHARM_WIFI_OUTAGE_WAKE_MS    (120u * 1000u)  /* 2 min offline -> wake modem */
#define CHARM_WIFI_STABLE_OFF_MS     (300u * 1000u)  /* 5 min Wi-Fi stable -> modem OFF */
#define CHARM_BATTERY_CELL_MODEL         "LP402535-PCM"
#define CHARM_BATTERY_NOMINAL_MAH        320u       /* Rev A.1b Slim Option B EEMB LP402535-PCM (320 mAh nom / 300 mAh min, 4.0/4.30/4.73mm EOL, UL1642+62133-2) + RT1 NTC on J_BT1 */
#define CHARM_BATTERY_MIN_MAH            300u
#define CHARM_BATTERY_MAX_MAH            320u
#define CHARM_BATTERY_SHUTDOWN_MV        3250

/* Rev A.1c Radio & Cold-Pack Arbiter (kn-039084 v5 §1.3 + Rev A.1c EEMB ZJQM-RD-SPC-H3735 audit):
 *  - Mutual exclusion: LTE TX inhibited during concurrent Wi-Fi TX or high-volume U9 speaker audio
 *    (P_in <= 4.22 W -> I_BAT = 0.89-0.94 A typ [3.0 W] / 1.31-1.39 A WC [4.22 W] = 2.8-4.3C on 320 mAh; < 2.0 A J_BT1).
 *  - U6 MAX17048 voltage gate distinguishes unloaded OCV (pre-TX admission: >= 3550 mV warm >= 15.0 C,
 *    >= 3700 mV cold < 15.0 C) from active-TX loaded VCELL (sustain floor: >= 3200 mV warm / >= 3250 mV cold,
 *    accounting for ~200-450 mV cell+PCM IR droop while keeping V_U8 >= 2.80 V and V_term >= 3.00 V).
 *  - Strict <= 15,000 ms / 60,000 ms (<= 15/60 s, 25.0%) rolling LTE RF TX cap on EEMB LP402535-PCM
 *    (ZJQM-RD-SPC-H3735 2026-11-07: 2.0C5A = 640 mA nom / 600 mA min continuous discharge, no published pulse spec;
 *    60 s battery-side RMS = 0.47-0.71 A w/ 0.17 A idle [0.44-0.69 A TX-only] — bench-verify 15 s 0.9/1.4 A pulses
 *    at 10/25/45 C at bring-up). Prefer >= 824 MHz bands (B2/B4/B66/B25/B5/B26) with B12/B13 fallback on B2 BW4GFNX39-15B1.
 *  - F1 B39162B4327P810 (C2650956) widens GNSS passband to full GPS+BDS+GLO+GAL ($PCAS04,7). */
#define CHARM_BATTERY_PRESENT_MIN_MV     2500u      /* Below 2.50 V (PCM UVLO) treated as battery absent/disconnected */
#define CHARM_LTE_TX_MIN_OCV_WARM_MV     3550u      /* Pre-TX unloaded OCV floor (>= 15.0 C) */
#define CHARM_LTE_TX_MIN_OCV_COLD_MV     3700u      /* Pre-TX unloaded OCV floor (< 15.0 C) */
#define CHARM_LTE_TX_MIN_LOADED_WARM_MV  3200u      /* Active-TX loaded VCELL sustain floor (>= 15.0 C, ~350 mV IR droop) */
#define CHARM_LTE_TX_MIN_LOADED_COLD_MV  3250u      /* Active-TX loaded VCELL sustain floor (< 15.0 C, ~450 mV cold IR droop) */
#define CHARM_LTE_TX_COLD_THRESH_C_X10   150        /* 15.0 C cold-pack threshold */
#define CHARM_LTE_TX_MAX_DUTY_PCT        25u        /* Strict <= 25.0% (15 s / 60 s) rolling LTE uplink duty cap */
#define CHARM_LTE_TX_MAX_ACTIVE_MS       15000u     /* Strict <= 15,000 ms active LTE RF TX per 60,000 ms rolling window */
#define CHARM_LTE_TX_WINDOW_MS           60000u     /* 60,000 ms rolling LTE RF TX duty window */
#define CHARM_LTE_BROWNOUT_COOLDOWN_MS   60000u     /* Mandatory 60 s LTE TX holdoff after ESP_RST_BROWNOUT */
#define CHARM_LTE_COLD_BOOT_COOLDOWN_MS  30000u     /* Conservative 30 s LTE TX holdoff on POR / wiped-RTC reset */
#define CHARM_GNSS_DEFAULT_PCAS04_MASK   7u         /* $PCAS04,7: GPS + BDS + GLONASS (+ Galileo via B39162B4327P810) */

esp_err_t board_charm_init(void);
void board_charm_deinit(void);
esp_err_t board_charm_read_usb_vbus(bool *out_present);
bool board_charm_usb_vbus_present(void);
bool board_charm_pwr_btn_pressed(void);
void *board_charm_expander(void);
void *board_charm_expander2(void);
void *board_charm_audio(void);
const void *board_charm_i2c_ops(void);
#if defined(ESP_PLATFORM)
i2c_master_bus_handle_t board_charm_i2c0_bus_handle(void);
#endif

#ifdef __cplusplus
}
#endif
