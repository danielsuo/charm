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
    bool usb_vbus_valid;        /* True when usb_vbus_present was confirmed by a valid read/input */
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

#define CHARM_LTE_DUTY_RTC_MAGIC   0x43484C56u /* "CHLV" (61-bucket + end_off + last_obs_sec layout) */
#define CHARM_LTE_DUTY_BUCKETS     61u         /* 60 full seconds + partially overlapping oldest second */

/* Active +3V3_DISP bleed wait parameters: R24 (10 kOhm) to GPIO8 (OLED_CS_N) driven LOW
 * discharges ~20.3 uF bulk capacitance with tau ~203 ms; 500 ms (~2.5 tau) bounds settle below V_IL. */
#define CHARM_DISP_BLEED_POLL_MS   10u
#define CHARM_DISP_BLEED_MAX_MS    500u
#define CHARM_DISP_BLEED_MAX_POLLS (CHARM_DISP_BLEED_MAX_MS / CHARM_DISP_BLEED_POLL_MS)

typedef enum {
    CHARM_BOOT_COLD_OR_POR = 0,
    CHARM_BOOT_DEEP_SLEEP = 1,
    CHARM_BOOT_BROWNOUT = 2,
    CHARM_BOOT_SW_OR_WDT = 3,
} charm_boot_reason_t;

/* 60-second rolling LTE RF TX duty-cycle accumulator (strict <= 15,000 ms / 60,000 ms = 25.0%
 * cap on 2.0C-rated 320/300 mAh EEMB LP402535-PCM, ZJQM-RD-SPC-H3735).
 * Stored in RTC_DATA_ATTR across deep sleep and mirrored to RTC_NOINIT_ATTR with integrity
 * checksum to survive brown-out / SW / WDT resets; brown-out & POR apply a mandatory cooldown. */
typedef struct {
    uint32_t rtc_magic;        /* CHARM_LTE_DUTY_RTC_MAGIC when valid across deep sleep / NOINIT */
    uint32_t rtc_checksum;     /* FNV-1a integrity check over state fields (rejects corrupt NOINIT RAM) */
    int64_t last_sec;          /* Monotonic RTC second anchor of bucket 0 (may include future-booked PA tail) */
    int64_t last_obs_sec;      /* Latest observed monotonic RTC now_ms/1000 (separates future horizon from reset) */
    int64_t cooldown_until_ms; /* Monotonic RTC ms until which LTE TX is held off (brown-out / POR guard) */
    uint64_t active_mask_60s;  /* bits [60:0]: 1 if bucket_ms[i] > 0 in second (last_sec - i) */
    uint16_t bucket_ms[CHARM_LTE_DUTY_BUCKETS];      /* Active LTE RF TX duration (0..1000 ms) for (last_sec - i) */
    uint16_t bucket_end_off[CHARM_LTE_DUTY_BUCKETS]; /* Latest active end offset (0..1000 ms) within (last_sec - i) */
    bool initialized;
} charm_lte_duty_t;

/* Optional GPIO bleed-driver hook for host tests (drive_low=true drives GPIO8 LOW;
 * drive_low=false restores GPIO_MODE_DISABLE). On ESP_PLATFORM defaults to real GPIO8. */
typedef void (*charm_power_disp_bleed_fn_t)(gpio_num_t pin, bool drive_low, void *ctx);
void charm_power_set_disp_bleed_hook(charm_power_disp_bleed_fn_t fn, void *ctx);

/* Pure helpers testable on host without hardware. */
bool charm_power_is_low_bat(uint16_t vcell_mv, uint8_t soc_pct);
bool charm_power_is_critical_bat(uint16_t vcell_mv);

/* Rev A.1c U5 BQ24074 /CE (U26 P1.1 CHG_CE) thermal inhibit (>=43.0 C inhibit, <=40.0 C resume, U10 BMI270;
 * IMU read failure fails safe to inhibit). */
esp_err_t charm_power_update_chg_thermal_inhibit(charm_exp_t *exp2, int16_t temp_c_x10,
                                                 bool *inout_inhibited);

/* Rev A.1c Radio & Cold-Pack Arbiter:
 *  - charm_power_lte_tx_allowed(): unloaded OCV gate with strict duty_60s_pct < 25% (blocks at 15/60 s = 25%
 *    so a 16th second is never admitted).
 *  - charm_power_lte_tx_allowed_ex(): exact millisecond budget (active_ms_60s < 15,000 ms), brown-out cooldown
 *    holdoff, and explicit unloaded-OCV (3550/3700 mV) vs active-TX loaded-VCELL (3200/3250 mV) voltage floor. */
bool charm_power_lte_tx_allowed(uint16_t v_ocv_mv, int16_t temp_c_x10,
                                bool battery_present, bool wifi_or_loud_audio_active,
                                uint8_t duty_60s_pct);
bool charm_power_lte_tx_allowed_ex(uint16_t vcell_mv, bool vcell_under_tx_load,
                                   int16_t temp_c_x10, bool battery_present,
                                   bool wifi_or_loud_audio_active,
                                   uint32_t active_ms_60s, bool in_cooldown);
/* Initialize on cold boot/POR/brownout or advance elapsed deep-sleep seconds on deep-sleep wake. */
void charm_power_lte_duty_boot(charm_lte_duty_t *duty, bool deep_sleep_wake, int64_t rtc_now_ms);
/* Full reset-aware boot with optional RTC_NOINIT_ATTR backup and mandatory brown-out/POR cooldown. */
void charm_power_lte_duty_boot_ex(charm_lte_duty_t *duty, charm_lte_duty_t *noinit_backup,
                                  charm_boot_reason_t reason, int64_t rtc_now_ms);
/* Record an exact active RF TX interval [start_ms, start_ms + duration_ms) and return active ms in 60 s window. */
uint32_t charm_power_lte_duty_record_tx_ms(charm_lte_duty_t *duty, int64_t start_ms,
                                           uint32_t duration_ms, int64_t now_ms);
/* Atomically test-and-reserve a forthcoming RF TX interval [start_ms, start_ms + duration_ms) so the
 * continuous rolling 60,000 ms window never exceeds CHARM_LTE_TX_MAX_ACTIVE_MS (15,000 ms) at any ms phase. */
bool charm_power_lte_duty_try_reserve_tx_ms(charm_lte_duty_t *duty, int64_t start_ms,
                                            uint32_t duration_ms, int64_t now_ms,
                                            uint32_t *out_active_ms);
/* Merge 60 per-second active RF TX millisecond buckets (index i = second now_ms/1000 - i) and return active ms. */
uint32_t charm_power_lte_duty_merge_buckets(charm_lte_duty_t *duty, int64_t now_ms,
                                            const uint16_t buckets_ms[60]);
/* Merge 61 per-second active RF TX buckets with sub-second end offsets and return active ms at now_ms. */
uint32_t charm_power_lte_duty_merge_buckets_ex(charm_lte_duty_t *duty, int64_t now_ms,
                                               const uint16_t buckets_ms[CHARM_LTE_DUTY_BUCKETS],
                                               const uint16_t buckets_end_off[CHARM_LTE_DUTY_BUCKETS]);
/* Advance window to now_ms and return active RF TX milliseconds in the 60 s rolling window. */
uint32_t charm_power_lte_duty_active_ms(charm_lte_duty_t *duty, int64_t now_ms);
/* Mirror checksummed duty state into an optional RTC_NOINIT_ATTR backup. */
void charm_power_lte_duty_sync_backup(const charm_lte_duty_t *duty, charm_lte_duty_t *noinit_backup);
/* True while a mandatory post-brown-out / post-POR LTE TX cooldown is still active. */
bool charm_power_lte_duty_in_cooldown(const charm_lte_duty_t *duty, int64_t now_ms);
/* Merge a 60-second active-TX bitmask (bit i = second now_ms/1000 - i) and return ceil % duty. */
uint8_t charm_power_lte_duty_merge_mask(charm_lte_duty_t *duty, int64_t now_ms,
                                        uint64_t active_mask_60s);
uint8_t charm_power_lte_duty_update(charm_lte_duty_t *duty, int64_t now_ms, bool lte_tx_active);
bool charm_power_lte_tx_gate_check(const charm_i2c_ops_t *i2c,
                                   bool wifi_or_loud_audio_active,
                                   uint8_t duty_60s_pct);
bool charm_power_lte_tx_gate_check_ex(const charm_i2c_ops_t *i2c,
                                      bool vcell_under_tx_load,
                                      bool wifi_or_loud_audio_active,
                                      uint32_t active_ms_60s,
                                      bool in_cooldown);

/* Periodic RTC wake interval (s) while VBUS is present or unknown in deep sleep so the 43.0/40.0 C
 * U26 P1.1 CHG_CE thermal inhibit stays active and clears cleanly once the pack cools. */
#define CHARM_POWER_VBUS_SLEEP_WAKE_SEC 45u
uint32_t charm_power_sleep_wake_sec(uint32_t requested_sec, bool usb_vbus_present);
uint32_t charm_power_sleep_wake_sec_checked(uint32_t requested_sec,
                                            bool usb_vbus_present,
                                            bool usb_vbus_valid,
                                            bool safety_state_ok);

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
