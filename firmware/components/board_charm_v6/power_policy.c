/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "power_policy.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/rtc_io.h"
#include "esp_log.h"
#include "esp_sleep.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.power";
#endif

#define CHARM_BAT_LOW_MV       3400u
#define CHARM_BAT_LOW_SOC_PCT  5u
#define CHARM_BAT_CRIT_MV      CHARM_BATTERY_SHUTDOWN_MV

bool charm_power_is_low_bat(uint16_t vcell_mv, uint8_t soc_pct)
{
    return (vcell_mv > 0u && vcell_mv <= CHARM_BAT_LOW_MV) || (soc_pct <= CHARM_BAT_LOW_SOC_PCT);
}

bool charm_power_is_critical_bat(uint16_t vcell_mv)
{
    return (vcell_mv > 0u && vcell_mv <= CHARM_BAT_CRIT_MV);
}

esp_err_t charm_power_update_chg_thermal_inhibit(charm_exp_t *exp2, int16_t temp_c_x10,
                                                 bool *inout_inhibited)
{
    if (!exp2 || !exp2->initialized || !inout_inhibited) {
        return ESP_ERR_INVALID_ARG;
    }
    bool next = *inout_inhibited;
    if (temp_c_x10 >= CHARM_CHG_THERMAL_INHIBIT_C_X10) {
        next = true;
    } else if (temp_c_x10 <= CHARM_CHG_THERMAL_RESUME_C_X10) {
        next = false;
    }
    esp_err_t err = charm_exp_set_pin(exp2, CHARM_EXP2_CHG_CE, next);
    if (err == ESP_OK) {
        *inout_inhibited = next;
    }
    return err;
}

bool charm_power_lte_tx_allowed(uint16_t v_ocv_mv, int16_t temp_c_x10,
                                bool battery_present, bool wifi_or_loud_audio_active,
                                uint8_t duty_60s_pct)
{
    if (!battery_present || wifi_or_loud_audio_active ||
        duty_60s_pct > CHARM_LTE_TX_MAX_DUTY_PCT) {
        return false;
    }
    uint16_t min_ocv = (temp_c_x10 >= CHARM_LTE_TX_COLD_THRESH_C_X10)
                           ? CHARM_LTE_TX_MIN_OCV_WARM_MV
                           : CHARM_LTE_TX_MIN_OCV_COLD_MV;
    return v_ocv_mv >= min_ocv;
}

#define CHARM_LTE_DUTY_WINDOW_MASK ((UINT64_C(1) << 60) - UINT64_C(1))

uint8_t charm_power_lte_duty_update(charm_lte_duty_t *duty, int64_t now_ms, bool lte_tx_active)
{
    if (!duty) {
        return 0u;
    }
    int64_t sec = (now_ms >= 0) ? (now_ms / 1000) : 0;
    if (!duty->initialized) {
        duty->initialized = true;
        duty->last_sec = sec;
        duty->active_mask_60s = 0u;
    } else if (sec > duty->last_sec) {
        int64_t delta = sec - duty->last_sec;
        duty->active_mask_60s = (delta >= 60)
                                    ? 0u
                                    : ((duty->active_mask_60s << (unsigned)delta) & CHARM_LTE_DUTY_WINDOW_MASK);
        duty->last_sec = sec;
    }
    if (lte_tx_active) {
        duty->active_mask_60s |= UINT64_C(1);
    }
    uint32_t active_secs = (uint32_t)__builtin_popcountll(duty->active_mask_60s & CHARM_LTE_DUTY_WINDOW_MASK);
    /* Ceil-round (active_secs / 60) * 100 so 15/60 s -> 25% (allowed) and 16/60 s -> 27% (blocked). */
    return (uint8_t)((active_secs * 100u + 59u) / 60u);
}

bool charm_power_lte_tx_gate_check(const charm_i2c_ops_t *i2c,
                                   bool wifi_or_loud_audio_active,
                                   uint8_t duty_60s_pct)
{
    if (!i2c) {
        return false;
    }
    charm_fg_reading_t fg = {0};
    if (charm_fg_read(i2c, &fg) != ESP_OK) {
        return false; /* Fail-safe: block LTE TX when U6 MAX17048 is unreachable / pack absent. */
    }
    bool battery_present = (fg.vcell_mv >= CHARM_BATTERY_PRESENT_MIN_MV);
    /* Fail-safe to cold threshold (<15.0 C -> 3700 mV floor) if U10 BMI270 temp is not yet valid. */
    int16_t temp_c_x10 = 0;
    (void)charm_imu_read_temp_c_x10(i2c, &temp_c_x10);
    return charm_power_lte_tx_allowed(fg.vcell_mv, temp_c_x10, battery_present,
                                      wifi_or_loud_audio_active, duty_60s_pct);
}

esp_err_t charm_power_sample_status(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                                    bool vbus_level, charm_power_status_t *out)
{
    if (!exp || !i2c || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out, 0, sizeof(*out));
    out->usb_vbus_present = vbus_level;

    uint16_t exp_in = 0;
    esp_err_t err = charm_exp_read_inputs(exp, &exp_in);
    if (err != ESP_OK) {
        return err;
    }
    /* CHG_STAT_N is active-low open-drain on U15 P0.3. */
    out->chg_active = ((exp_in & CHARM_EXP_CHG_STAT_N) == 0u);
    out->chg_done_or_suspended = out->usb_vbus_present && !out->chg_active;

    charm_fg_reading_t fg = {0};
    err = charm_fg_read(i2c, &fg);
    if (err != ESP_OK) {
        return err;
    }
    out->vcell_mv = fg.vcell_mv;
    out->soc_pct = fg.soc_pct;
    out->low_battery = charm_power_is_low_bat(fg.vcell_mv, fg.soc_pct);
    out->critical_battery = charm_power_is_critical_bat(fg.vcell_mv);
    return ESP_OK;
}

esp_err_t charm_power_sample_status2(charm_exp_t *exp, charm_exp_t *exp2,
                                     const charm_i2c_ops_t *i2c,
                                     charm_power_status_t *out)
{
    bool vbus = false;
    if (exp2 && exp2->initialized) {
        uint16_t exp2_in = 0xFFFFu;
        esp_err_t err = charm_exp_read_inputs(exp2, &exp2_in);
        if (err != ESP_OK) {
            return err;
        }
        /* U5 BQ24074 PGOOD# is active-low open-drain on U26 P0.7. */
        vbus = ((exp2_in & CHARM_EXP2_USB_PGOOD_N) == 0u);
    }
    esp_err_t err = charm_power_sample_status(exp, i2c, vbus, out);
    if (err != ESP_OK) {
        return err;
    }
    if (exp2 && exp2->initialized) {
        bool inhibited = ((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CHG_CE) != 0u);
        int16_t temp_c_x10 = 0;
        if (charm_imu_read_temp_c_x10(i2c, &temp_c_x10) == ESP_OK) {
            out->board_temp_valid = true;
            out->board_temp_c_x10 = temp_c_x10;
            bool prev = inhibited;
            (void)charm_power_update_chg_thermal_inhibit(exp2, temp_c_x10, &inhibited);
#if defined(ESP_PLATFORM)
            if (inhibited != prev) {
                ESP_LOGW(TAG, "U5 BQ24074 /CE thermal inhibit %s at %d.%d C",
                         inhibited ? "ASSERTED" : "CLEARED",
                         temp_c_x10 / 10, (temp_c_x10 >= 0 ? temp_c_x10 : -temp_c_x10) % 10);
            }
#else
            (void)prev;
#endif
        }
        out->chg_thermal_inhibited = inhibited;
    }
    return ESP_OK;
}

uint32_t charm_power_sleep_wake_sec(uint32_t requested_sec, bool usb_vbus_present)
{
    if (usb_vbus_present &&
        (requested_sec == 0u || requested_sec > CHARM_POWER_VBUS_SLEEP_WAKE_SEC)) {
        return CHARM_POWER_VBUS_SLEEP_WAKE_SEC;
    }
    return requested_sec;
}

esp_err_t charm_power_prepare_deep_sleep2(charm_exp_t *exp, charm_exp_t *exp2,
                                          const charm_i2c_ops_t *i2c,
                                          bool enable_imu_wake, bool keep_touch_wake)
{
    if (!exp || !i2c) {
        return ESP_ERR_INVALID_ARG;
    }
    charm_i2c0_set_default_mux_mask(keep_touch_wake ? CHARM_I2C_MUX_CH_TOUCH : CHARM_I2C_MUX_CH_NONE);
    (void)charm_haptics_standby(i2c);
    (void)charm_imu_sleep(i2c, enable_imu_wake);
    if (exp2 && exp2->initialized) {
        esp_err_t err2 = charm_exp_prepare_sleep2(exp2);
        if (err2 != ESP_OK) {
            return err2;
        }
    }
    esp_err_t err = charm_exp_prepare_sleep(exp, keep_touch_wake);
    if (err != ESP_OK) {
        return err;
    }
    /* NEW-FW-03b: Dropping DISP_PWR_EN cuts no-QOD U24 (TPS22916CNYFPR, C2655476); +3V3_DISP
     * (~20.3 uF bulk) bleeds passively through R24 (10k) || R48 (10k) = 5.0 kOhm (tau ~101.5 ms,
     * ~70-122 ms to PCA9535 V_IL = 0.95 V), collapsing R61 on U15 P1.3 (TP_INT_N) 1->0 and
     * latching U15 EXP_INT_N LOW on GPIO11. Poll until TP_INT_N settles LOW (bounded at 200 ms)
     * before executing the final clearing INPUT reads on both U15 and U26. */
    uint16_t dummy_in = 0u;
    if (!keep_touch_wake) {
        for (int attempt = 0; attempt < 20; attempt++) {
            if (charm_exp_read_inputs(exp, &dummy_in) == ESP_OK &&
                (dummy_in & CHARM_EXP_TP_INT_N) == 0u) {
                break;
            }
#if defined(ESP_PLATFORM)
            vTaskDelay(pdMS_TO_TICKS(10));
#endif
        }
    }
    (void)charm_exp_read_inputs(exp, &dummy_in);
    if (exp2 && exp2->initialized) {
        (void)charm_exp_read_inputs(exp2, &dummy_in);
    }
    return ESP_OK;
}

esp_err_t charm_power_prepare_deep_sleep(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                                         bool enable_imu_wake, bool keep_touch_wake)
{
    return charm_power_prepare_deep_sleep2(exp, NULL, i2c, enable_imu_wake, keep_touch_wake);
}

esp_err_t charm_power_enter_deep_sleep(uint32_t timer_wakeup_sec, bool keep_touch_wake)
{
#if defined(ESP_PLATFORM)
    (void)keep_touch_wake; /* TP_INT_N routes through U15 EXP_INT_N on GPIO11. */
    /* Keep IMU_INT1 pulled HIGH in RTC sleep even if U10 BMI270 is absent/unarmed. */
    (void)rtc_gpio_pullup_en(CHARM_GPIO_IMU_INT1);
    uint64_t ext1_mask = CHARM_RTC_WAKE_BASE_MASK;
    esp_err_t err = esp_sleep_enable_ext1_wakeup(ext1_mask, ESP_EXT1_WAKEUP_ANY_LOW);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "ext1 wakeup config failed: %s", esp_err_to_name(err));
        return err;
    }
    if (timer_wakeup_sec > 0u) {
        err = esp_sleep_enable_timer_wakeup((uint64_t)timer_wakeup_sec * 1000000ULL);
        if (err != ESP_OK) {
            return err;
        }
    }
    esp_deep_sleep_start();
    return ESP_OK;
#else
    (void)timer_wakeup_sec;
    (void)keep_touch_wake;
    return ESP_OK;
#endif
}

charm_wake_reason_t charm_power_get_wake_reason(void)
{
#if defined(ESP_PLATFORM)
    esp_sleep_wakeup_cause_t cause = esp_sleep_get_wakeup_cause();
    if (cause == ESP_SLEEP_WAKEUP_TIMER) {
        return CHARM_WAKE_TIMER;
    }
    if (cause == ESP_SLEEP_WAKEUP_EXT1) {
        uint64_t status = esp_sleep_get_ext1_wakeup_status();
        if (status & (1ULL << CHARM_GPIO_BTN_POWER_N)) {
            return CHARM_WAKE_PWR_BTN;
        }
        if (status & (1ULL << CHARM_GPIO_IMU_INT1)) {
            return CHARM_WAKE_IMU;
        }
        if (status & (1ULL << CHARM_GPIO_EXP_INT_N)) {
            return CHARM_WAKE_EXPANDER_OR_MODEM;
        }
    }
    return CHARM_WAKE_COLD_BOOT;
#else
    return CHARM_WAKE_COLD_BOOT;
#endif
}
