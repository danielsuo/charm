/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Charm v6 power policy, rail gating, VBUS detection, and deep-sleep wakeup config.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_WAKE_UNKNOWN = 0,
    CHARM_WAKE_COLD_BOOT = 1,
    CHARM_WAKE_PWR_BTN = 2,
    CHARM_WAKE_TOUCH = 3,
    CHARM_WAKE_EXPANDER_OR_MODEM = 4,
    CHARM_WAKE_TIMER = 5,
    CHARM_WAKE_IMU = 6,
} charm_wake_reason_t;

typedef struct {
    bool usb_vbus_present;      /* Active-low U5 PGOOD# on U26 P0.7 (or explicit vbus_level) */
    bool chg_active;            /* Active-low U5 CHG# on U15 P0.3 asserted */
    bool chg_done_or_suspended; /* VBUS good (PGOOD#=0) && CHG#=1 (terminated or TS thermal pause) */
    bool low_battery;           /* Fuel gauge <= 3.40 V or <= 5% */
    bool critical_battery;      /* Fuel gauge <= 3.25 V */
    bool board_temp_valid;      /* True when U10 BMI270 0x22..0x23 temperature sample is valid */
    bool chg_thermal_inhibited; /* True when U26 P1.1 CHG_CE is asserted HIGH (>=43.0 C until <=40.0 C) */
    int16_t board_temp_c_x10;   /* U10 BMI270 board temperature in deci-C */
    uint16_t vcell_mv;
    uint8_t soc_pct;
} charm_power_status_t;

#define CHARM_LTE_DUTY_RTC_MAGIC   0x43484C54u /* "CHLT" */

/* Active +3V3_DISP bleed wait parameters: R24 (10 kOhm) to GPIO8 (OLED_CS_N) driven LOW
 * discharges ~20.3 uF bulk capacitance with tau ~203 ms; 500 ms (~2.5 tau) bounds settle below V_IL. */
#define CHARM_DISP_BLEED_POLL_MS   10u
#define CHARM_DISP_BLEED_MAX_MS    500u
#define CHARM_DISP_BLEED_MAX_POLLS (CHARM_DISP_BLEED_MAX_MS / CHARM_DISP_BLEED_POLL_MS)

/* 60-second rolling LTE uplink duty-cycle accumulator (1 s resolution, <= 25% cap on 1C LiPo).
 * Stored in RTC_DATA_ATTR across deep sleep; reinitialized on cold boot / POR / brownout. */
typedef struct {
    uint32_t rtc_magic;       /* CHARM_LTE_DUTY_RTC_MAGIC when valid across deep sleep */
    int64_t last_sec;         /* Monotonic RTC second of the most recent update */
    uint64_t active_mask_60s; /* bits [59:0]: 1 if LTE RF TX was active in second (last_sec - i) */
    bool initialized;
} charm_lte_duty_t;

/* Optional GPIO bleed-driver hook for host tests (drive_low=true drives GPIO8 LOW;
 * drive_low=false restores GPIO_MODE_DISABLE). On ESP_PLATFORM defaults to real GPIO8. */
typedef void (*charm_power_disp_bleed_fn_t)(gpio_num_t pin, bool drive_low, void *ctx);
void charm_power_set_disp_bleed_hook(charm_power_disp_bleed_fn_t fn, void *ctx);

/* Pure helpers testable on host without hardware. */
bool charm_power_is_low_bat(uint16_t vcell_mv, uint8_t soc_pct);
bool charm_power_is_critical_bat(uint16_t vcell_mv);

/* Rev A.1 U5 BQ24074 /CE (U26 P1.1 CHG_CE) thermal inhibit (>=43.0 C inhibit, <=40.0 C resume, U10 BMI270 + U1 temp). */
esp_err_t charm_power_update_chg_thermal_inhibit(charm_exp_t *exp2, int16_t temp_c_x10,
                                                 bool *inout_inhibited);

/* Rev A.1 Radio & Cold-Pack Arbiter: permits <= 25% 60 s uplink duty and blocks LTE TX if battery absent,
 * Wi-Fi TX / loud speaker active, duty_60s_pct > 25%, or unloaded V_OCV < 3550 mV (>=15.0 C) / < 3700 mV (<15.0 C). */
bool charm_power_lte_tx_allowed(uint16_t v_ocv_mv, int16_t temp_c_x10,
                                bool battery_present, bool wifi_or_loud_audio_active,
                                uint8_t duty_60s_pct);
/* Initialize on cold boot/POR/brownout or advance elapsed deep-sleep seconds on deep-sleep wake. */
void charm_power_lte_duty_boot(charm_lte_duty_t *duty, bool deep_sleep_wake, int64_t rtc_now_ms);
/* Merge a 60-second active-TX bitmask (bit i = second now_ms/1000 - i) and return ceil % duty. */
uint8_t charm_power_lte_duty_merge_mask(charm_lte_duty_t *duty, int64_t now_ms,
                                        uint64_t active_mask_60s);
uint8_t charm_power_lte_duty_update(charm_lte_duty_t *duty, int64_t now_ms, bool lte_tx_active);
bool charm_power_lte_tx_gate_check(const charm_i2c_ops_t *i2c,
                                   bool wifi_or_loud_audio_active,
                                   uint8_t duty_60s_pct);

/* Periodic RTC wake interval (s) while VBUS is present in deep sleep so the 43.0/40.0 C
 * U26 P1.1 CHG_CE thermal inhibit stays active and clears cleanly once the pack cools. */
#define CHARM_POWER_VBUS_SLEEP_WAKE_SEC 45u
uint32_t charm_power_sleep_wake_sec(uint32_t requested_sec, bool usb_vbus_present);

/* Read VBUS (U26 P0.7 USB_PGOOD_N), U15 CHG_STAT_N, U6 MAX17048G, and U10 BMI270 temp -> U26 P1.1 CHG_CE hysteresis. */
esp_err_t charm_power_sample_status2(charm_exp_t *exp, charm_exp_t *exp2,
                                     const charm_i2c_ops_t *i2c,
                                     charm_power_status_t *out);
esp_err_t charm_power_sample_status(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                                    bool vbus_level, charm_power_status_t *out);

/* Prepare all switched rails, IMU, haptics, and wakeup GPIOs for deep sleep. */
esp_err_t charm_power_prepare_deep_sleep2(charm_exp_t *exp, charm_exp_t *exp2,
                                          const charm_i2c_ops_t *i2c,
                                          bool enable_imu_wake, bool keep_touch_wake);
esp_err_t charm_power_prepare_deep_sleep(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                                         bool enable_imu_wake, bool keep_touch_wake);

/* Enter ESP32-S3 deep sleep (configures EXT1 on buttons + EXP_INT_N + IMU_INT1). */
esp_err_t charm_power_enter_deep_sleep(uint32_t timer_wakeup_sec, bool keep_touch_wake);
charm_wake_reason_t charm_power_get_wake_reason(void);

#ifdef __cplusplus
}
#endif
