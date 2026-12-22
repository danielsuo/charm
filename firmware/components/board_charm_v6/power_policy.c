/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "power_policy.h"

#include <limits.h>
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
    /* Rev A.1d (P1-FW-1): Retry once on transient I2C NACK, then verify hardware OUTPUT latch
     * matches desired CHG_CE (re-flushing shadow if the hardware latch drifted). */
    esp_err_t err = charm_exp_set_pin(exp2, CHARM_EXP2_CHG_CE, next);
    if (err != ESP_OK) {
        err = charm_exp_set_pin(exp2, CHARM_EXP2_CHG_CE, next);
    }
    if (err == ESP_OK) {
        uint16_t hw_out = 0u;
        err = charm_exp_read_outputs(exp2, &hw_out);
        if (err == ESP_OK && (((hw_out & CHARM_EXP2_CHG_CE) != 0u) != next)) {
            err = charm_exp_force_write_outputs(exp2);
            if (err != ESP_OK) {
                err = charm_exp_force_write_outputs(exp2);
            }
            if (err == ESP_OK) {
                err = charm_exp_read_outputs(exp2, &hw_out);
                if (err == ESP_OK && (((hw_out & CHARM_EXP2_CHG_CE) != 0u) != next)) {
                    err = ESP_FAIL;
                }
            }
        }
    }
    if (err == ESP_OK) {
        *inout_inhibited = next;
    }
    return err;
}

bool charm_power_lte_tx_allowed(uint16_t v_ocv_mv, int16_t temp_c_x10,
                                bool battery_present, bool wifi_or_loud_audio_active,
                                uint8_t duty_60s_pct)
{
    /* Rev A.1c (P2-2): strict '< 25%' check so reaching 15/60 s (25%) blocks admitting a 16th second. */
    if (!battery_present || wifi_or_loud_audio_active ||
        duty_60s_pct >= CHARM_LTE_TX_MAX_DUTY_PCT) {
        return false;
    }
    uint16_t min_ocv = (temp_c_x10 >= CHARM_LTE_TX_COLD_THRESH_C_X10)
                           ? CHARM_LTE_TX_MIN_OCV_WARM_MV
                           : CHARM_LTE_TX_MIN_OCV_COLD_MV;
    return v_ocv_mv >= min_ocv;
}

bool charm_power_lte_tx_allowed_ex(uint16_t vcell_mv, bool vcell_under_tx_load,
                                   int16_t temp_c_x10, bool battery_present,
                                   bool wifi_or_loud_audio_active,
                                   uint32_t active_ms_60s, bool in_cooldown)
{
    if (!battery_present || wifi_or_loud_audio_active || in_cooldown ||
        active_ms_60s >= CHARM_LTE_TX_MAX_ACTIVE_MS) {
        return false;
    }
    uint16_t min_v = 0u;
    if (vcell_under_tx_load) {
        min_v = (temp_c_x10 >= CHARM_LTE_TX_COLD_THRESH_C_X10)
                    ? CHARM_LTE_TX_MIN_LOADED_WARM_MV
                    : CHARM_LTE_TX_MIN_LOADED_COLD_MV;
    } else {
        min_v = (temp_c_x10 >= CHARM_LTE_TX_COLD_THRESH_C_X10)
                    ? CHARM_LTE_TX_MIN_OCV_WARM_MV
                    : CHARM_LTE_TX_MIN_OCV_COLD_MV;
    }
    return vcell_mv >= min_v;
}

#define CHARM_LTE_DUTY_WINDOW_MASK          ((UINT64_C(1) << CHARM_LTE_DUTY_BUCKETS) - UINT64_C(1))
#define CHARM_LTE_DUTY_MASK60               ((UINT64_C(1) << 60) - UINT64_C(1))
#define CHARM_LTE_DUTY_MAX_FUTURE_LEAD_SEC  ((CHARM_LTE_TX_MAX_ACTIVE_MS / 1000u) + 1u)

static uint32_t fnv1a_mix(uint32_t h, const void *data, size_t len)
{
    const uint8_t *p = (const uint8_t *)data;
    for (size_t i = 0; i < len; i++) {
        h ^= (uint32_t)p[i];
        h *= 16777619u;
    }
    return h;
}

static uint8_t duty_raw_init_byte(const charm_lte_duty_t *d)
{
    /* Read underlying byte via memcpy to avoid C11 _Bool UB on uninitialized RTC_NOINIT_ATTR RAM. */
    uint8_t b = 0u;
    memcpy(&b, &d->initialized, sizeof(b));
    return b;
}

static uint32_t duty_compute_checksum(const charm_lte_duty_t *d)
{
    uint32_t h = 2166136261u;
    uint8_t init_b = (duty_raw_init_byte(d) == 1u) ? 1u : 0u;
    h = fnv1a_mix(h, &d->rtc_magic, sizeof(d->rtc_magic));
    h = fnv1a_mix(h, &d->last_sec, sizeof(d->last_sec));
    h = fnv1a_mix(h, &d->last_obs_sec, sizeof(d->last_obs_sec));
    h = fnv1a_mix(h, &d->cooldown_until_ms, sizeof(d->cooldown_until_ms));
    h = fnv1a_mix(h, &d->active_mask_60s, sizeof(d->active_mask_60s));
    h = fnv1a_mix(h, d->bucket_ms, sizeof(d->bucket_ms));
    h = fnv1a_mix(h, d->bucket_end_off, sizeof(d->bucket_end_off));
    h = fnv1a_mix(h, &init_b, sizeof(init_b));
    return h;
}

static bool duty_is_valid_strict(const charm_lte_duty_t *d)
{
    return d &&
           d->rtc_magic == CHARM_LTE_DUTY_RTC_MAGIC &&
           duty_raw_init_byte(d) == 1u &&
           d->last_obs_sec >= 0 &&
           d->last_sec >= d->last_obs_sec &&
           d->rtc_checksum == duty_compute_checksum(d);
}

static uint32_t duty_window_active_ms_at(const charm_lte_duty_t *duty, int64_t query_ms)
{
    int64_t q_ms = (query_ms >= 0) ? query_ms : 0;
    int64_t q_sec = q_ms / 1000;
    uint32_t rem_ms = (uint32_t)(q_ms % 1000);
    uint32_t total_ms = 0u;
    for (unsigned i = 0u; i < CHARM_LTE_DUTY_BUCKETS; i++) {
        uint16_t b_ms = duty->bucket_ms[i];
        if (b_ms == 0u) {
            continue;
        }
        if (b_ms > 1000u) {
            b_ms = 1000u;
        }
        int64_t b_sec = duty->last_sec - (int64_t)i;
        if (b_sec > q_sec) {
            /* Future-booked PA tail already committed: include conservatively. */
            total_ms += (uint32_t)b_ms;
            continue;
        }
        uint64_t age = (uint64_t)q_sec - (uint64_t)b_sec;
        if (age < 60u) {
            total_ms += (uint32_t)b_ms;
        } else if (age == 60u) {
            /* Partially overlapping oldest second [b_sec*1000, (b_sec+1)*1000):
             * exact overlap with [q_ms - 60000, q_ms) is bounded above by
             * min(bucket_ms, max(0, bucket_end_off - rem_ms)). */
            uint16_t end_off = duty->bucket_end_off[i];
            if (end_off > 1000u) {
                end_off = 1000u;
            }
            if (end_off > rem_ms) {
                uint32_t tail_cap = (uint32_t)end_off - rem_ms;
                total_ms += ((uint32_t)b_ms < tail_cap) ? (uint32_t)b_ms : tail_cap;
            }
        }
    }
    return total_ms;
}

static uint32_t duty_recompute_and_seal_at(charm_lte_duty_t *duty, int64_t query_ms)
{
    uint64_t mask = 0u;
    for (unsigned i = 0u; i < CHARM_LTE_DUTY_BUCKETS; i++) {
        if (duty->bucket_ms[i] > 1000u) {
            duty->bucket_ms[i] = 1000u;
        }
        if (duty->bucket_ms[i] == 0u) {
            duty->bucket_end_off[i] = 0u;
        } else {
            if (duty->bucket_end_off[i] < duty->bucket_ms[i]) {
                duty->bucket_end_off[i] = 1000u; /* Conservative if end_off unknown/corrupt */
            } else if (duty->bucket_end_off[i] > 1000u) {
                duty->bucket_end_off[i] = 1000u;
            }
            mask |= (UINT64_C(1) << i);
        }
    }
    duty->active_mask_60s = mask;
    duty->rtc_magic = CHARM_LTE_DUTY_RTC_MAGIC;
    duty->initialized = true;
    duty->rtc_checksum = duty_compute_checksum(duty);
    return duty_window_active_ms_at(duty, query_ms);
}

static uint32_t duty_recompute_and_seal(charm_lte_duty_t *duty)
{
    int64_t q_ms = (duty->last_sec <= (INT64_MAX / 1000)) ? (duty->last_sec * 1000) : INT64_MAX;
    return duty_recompute_and_seal_at(duty, q_ms);
}

static void duty_reset_clean(charm_lte_duty_t *duty, int64_t sec, int64_t cooldown_until_ms)
{
    memset(duty, 0, sizeof(*duty));
    duty->rtc_magic = CHARM_LTE_DUTY_RTC_MAGIC;
    duty->last_sec = sec;
    duty->last_obs_sec = sec;
    duty->cooldown_until_ms = cooldown_until_ms;
    duty->initialized = true;
    duty->rtc_checksum = duty_compute_checksum(duty);
}

static void duty_advance_to_sec(charm_lte_duty_t *duty, int64_t sec)
{
    if (sec <= duty->last_sec) {
        return;
    }
    uint64_t delta = (uint64_t)sec - (uint64_t)duty->last_sec;
    if (delta >= CHARM_LTE_DUTY_BUCKETS) {
        memset(duty->bucket_ms, 0, sizeof(duty->bucket_ms));
        memset(duty->bucket_end_off, 0, sizeof(duty->bucket_end_off));
        duty->active_mask_60s = 0u;
    } else {
        unsigned d = (unsigned)delta;
        for (int i = (int)CHARM_LTE_DUTY_BUCKETS - 1; i >= (int)d; i--) {
            duty->bucket_ms[i] = duty->bucket_ms[i - (int)d];
            duty->bucket_end_off[i] = duty->bucket_end_off[i - (int)d];
        }
        for (unsigned i = 0u; i < d; i++) {
            duty->bucket_ms[i] = 0u;
            duty->bucket_end_off[i] = 0u;
        }
        duty->active_mask_60s = (duty->active_mask_60s << d) & CHARM_LTE_DUTY_WINDOW_MASK;
    }
    duty->last_sec = sec;
}

static int64_t saturating_add_ms(int64_t base_ms, uint32_t add_ms)
{
    if (base_ms > INT64_MAX - (int64_t)add_ms) {
        return INT64_MAX;
    }
    return base_ms + (int64_t)add_ms;
}

static charm_power_disp_bleed_fn_t s_disp_bleed_hook = NULL;
static void *s_disp_bleed_hook_ctx = NULL;

void charm_power_set_disp_bleed_hook(charm_power_disp_bleed_fn_t fn, void *ctx)
{
    s_disp_bleed_hook = fn;
    s_disp_bleed_hook_ctx = ctx;
}

static void power_set_disp_bleed(bool drive_low)
{
    if (s_disp_bleed_hook) {
        s_disp_bleed_hook(CHARM_GPIO_OLED_CS_N, drive_low, s_disp_bleed_hook_ctx);
        return;
    }
#if defined(ESP_PLATFORM)
    if (drive_low) {
        /* Set output level LOW before enabling output driver so R24 (10 kOhm) sinks +3V3_DISP to GND. */
        (void)gpio_set_level(CHARM_GPIO_OLED_CS_N, 0);
        (void)gpio_set_direction(CHARM_GPIO_OLED_CS_N, GPIO_MODE_OUTPUT);
    } else {
        /* Release GPIO8 back to Hi-Z before entering ext1 ANY_LOW deep sleep. */
        (void)gpio_set_direction(CHARM_GPIO_OLED_CS_N, GPIO_MODE_DISABLE);
    }
#else
    (void)drive_low;
#endif
}

void charm_power_lte_duty_sync_backup(const charm_lte_duty_t *duty, charm_lte_duty_t *noinit_backup)
{
    if (!duty || !noinit_backup) {
        return;
    }
    *noinit_backup = *duty;
}

bool charm_power_lte_duty_in_cooldown(const charm_lte_duty_t *duty, int64_t now_ms)
{
    if (!duty || !duty->initialized || duty->cooldown_until_ms <= 0) {
        return false;
    }
    return now_ms < duty->cooldown_until_ms;
}

static void duty_rebase_on_clock_reset(charm_lte_duty_t *duty, int64_t now_clamped, int64_t sec)
{
    /* On ESP32-S3 (TRM Table 3-2), RTC_BROWN_OUT_RST and RTC_RWDT_RST reset RTC_CNTL_TIME
     * toward 0 while preserving RTC slow SRAM. Rebase any unexpired cooldown relative to
     * old observed time (last_obs_sec) onto now_clamped (clamped to [0, BROWNOUT_COOLDOWN])
     * so a stale high-uptime cooldown_until_ms can never lock out LTE TX for hours/days,
     * AND preserve pre-reset future reservation lead (last_sec - last_obs_sec) so pre-reset
     * buckets never shift backward and evict early. */
    int64_t obs_ref_sec = (duty->last_obs_sec >= 0 && duty->last_obs_sec <= duty->last_sec)
                              ? duty->last_obs_sec
                              : duty->last_sec;
    int64_t old_obs_ms =
        (obs_ref_sec <= (INT64_MAX / 1000)) ? (obs_ref_sec * 1000) : INT64_MAX;
    if (duty->cooldown_until_ms <= old_obs_ms) {
        duty->cooldown_until_ms = 0;
    } else {
        uint64_t rem_ms = (uint64_t)(duty->cooldown_until_ms - old_obs_ms);
        if (rem_ms > (uint64_t)CHARM_LTE_BROWNOUT_COOLDOWN_MS) {
            rem_ms = (uint64_t)CHARM_LTE_BROWNOUT_COOLDOWN_MS;
        }
        duty->cooldown_until_ms = saturating_add_ms(now_clamped, (uint32_t)rem_ms);
    }
    uint64_t future_lead = (duty->last_sec > obs_ref_sec)
                               ? (uint64_t)(duty->last_sec - obs_ref_sec)
                               : 0u;
    if (future_lead > CHARM_LTE_DUTY_MAX_FUTURE_LEAD_SEC) {
        future_lead = CHARM_LTE_DUTY_MAX_FUTURE_LEAD_SEC;
    }
    duty->last_obs_sec = sec;
    duty->last_sec = (sec <= INT64_MAX - (int64_t)future_lead)
                         ? (sec + (int64_t)future_lead)
                         : INT64_MAX;
}

static void duty_advance_or_rebase(charm_lte_duty_t *duty, int64_t now_clamped, int64_t sec)
{
    if (sec < duty->last_sec) {
        uint64_t diff = (uint64_t)duty->last_sec - (uint64_t)sec;
        if (sec >= duty->last_obs_sec || diff <= CHARM_LTE_DUTY_MAX_FUTURE_LEAD_SEC) {
            /* Monotonic wake/reset while a future-booked reservation horizon is ahead of now,
             * OR a genuine low-uptime (<= 16 s) RTC reset: keep duty->last_sec intact so no
             * bucket ever back-shifts or evicts early (exact on monotonic RTC, fail-closed on
             * low-uptime reset). */
            duty->last_obs_sec = sec;
            if (duty->cooldown_until_ms <= now_clamped) {
                duty->cooldown_until_ms = 0;
            } else {
                int64_t max_cd = saturating_add_ms(now_clamped, CHARM_LTE_BROWNOUT_COOLDOWN_MS);
                if (duty->cooldown_until_ms > max_cd) {
                    duty->cooldown_until_ms = max_cd;
                }
            }
        } else {
            duty_rebase_on_clock_reset(duty, now_clamped, sec);
        }
    } else {
        duty_advance_to_sec(duty, sec);
        duty->last_obs_sec = sec;
        if (duty->cooldown_until_ms <= now_clamped) {
            duty->cooldown_until_ms = 0;
        }
    }
}

void charm_power_lte_duty_boot(charm_lte_duty_t *duty, bool deep_sleep_wake, int64_t rtc_now_ms)
{
    if (!duty) {
        return;
    }
    int64_t now_clamped = (rtc_now_ms >= 0) ? rtc_now_ms : 0;
    int64_t sec = now_clamped / 1000;
    if (!deep_sleep_wake || !duty->initialized || duty->rtc_magic != CHARM_LTE_DUTY_RTC_MAGIC) {
        duty_reset_clean(duty, sec, 0);
        return;
    }
    duty_advance_or_rebase(duty, now_clamped, sec);
    (void)duty_recompute_and_seal_at(duty, now_clamped);
}

void charm_power_lte_duty_boot_ex(charm_lte_duty_t *duty, charm_lte_duty_t *noinit_backup,
                                  charm_boot_reason_t reason, int64_t rtc_now_ms)
{
    if (!duty) {
        return;
    }
    int64_t now_clamped = (rtc_now_ms >= 0) ? rtc_now_ms : 0;
    int64_t sec = now_clamped / 1000;
    bool duty_ok = duty_is_valid_strict(duty);
    bool backup_ok = duty_is_valid_strict(noinit_backup);

    if (reason == CHARM_BOOT_DEEP_SLEEP) {
        if (!duty_ok && backup_ok) {
            *duty = *noinit_backup;
            duty_ok = true;
        }
        if (!duty_ok) {
            duty_reset_clean(duty, sec,
                             saturating_add_ms(now_clamped, CHARM_LTE_COLD_BOOT_COOLDOWN_MS));
        } else {
            duty_advance_or_rebase(duty, now_clamped, sec);
            (void)duty_recompute_and_seal(duty);
        }
    } else if (reason == CHARM_BOOT_BROWNOUT) {
        /* Restore surviving NOINIT window if intact, AND ALWAYS enforce mandatory 60 s brown-out
         * cooldown so a 1.4 A LTE burst cannot trigger an infinite brown-out reset loop. */
        int64_t min_cd = saturating_add_ms(now_clamped, CHARM_LTE_BROWNOUT_COOLDOWN_MS);
        if (backup_ok) {
            *duty = *noinit_backup;
            duty_advance_or_rebase(duty, now_clamped, sec);
            if (duty->cooldown_until_ms < min_cd) {
                duty->cooldown_until_ms = min_cd;
            }
            (void)duty_recompute_and_seal(duty);
        } else {
            duty_reset_clean(duty, sec, min_cd);
        }
    } else if (reason == CHARM_BOOT_SW_OR_WDT) {
        /* Preserve duty window across non-deep-sleep SW/WDT/panic resets via NOINIT backup. */
        if (backup_ok) {
            *duty = *noinit_backup;
            duty_advance_or_rebase(duty, now_clamped, sec);
            (void)duty_recompute_and_seal(duty);
        } else {
            duty_reset_clean(duty, sec,
                             saturating_add_ms(now_clamped, CHARM_LTE_COLD_BOOT_COOLDOWN_MS));
        }
    } else {
        /* CHARM_BOOT_COLD_OR_POR: apply conservative startup holdoff so even a PCM-trip full-POR
         * brown-out cannot immediately re-hammer LTE. */
        duty_reset_clean(duty, sec,
                         saturating_add_ms(now_clamped, CHARM_LTE_COLD_BOOT_COOLDOWN_MS));
    }

    charm_power_lte_duty_sync_backup(duty, noinit_backup);
}

uint32_t charm_power_lte_duty_record_tx_ms(charm_lte_duty_t *duty, int64_t start_ms,
                                           uint32_t duration_ms, int64_t now_ms)
{
    if (!duty) {
        return 0u;
    }
    int64_t now_clamped = (now_ms >= 0) ? now_ms : 0;
    if (duration_ms == 0u || start_ms < 0) {
        return charm_power_lte_duty_active_ms(duty, now_clamped);
    }
    if (duration_ms > CHARM_LTE_TX_WINDOW_MS) {
        duration_ms = CHARM_LTE_TX_WINDOW_MS;
    }
    int64_t end_ms = saturating_add_ms(start_ms, duration_ms);
    int64_t anchor_ms = now_clamped;
    if (end_ms > 0 && (end_ms - 1) > anchor_ms) {
        anchor_ms = end_ms - 1;
    }
    int64_t obs_sec = now_clamped / 1000;
    int64_t anchor_sec = anchor_ms / 1000;
    if (!duty->initialized || duty->rtc_magic != CHARM_LTE_DUTY_RTC_MAGIC) {
        duty_reset_clean(duty, anchor_sec, 0);
        duty->last_obs_sec = obs_sec;
    } else {
        duty_advance_to_sec(duty, anchor_sec);
        if (obs_sec > duty->last_obs_sec) {
            duty->last_obs_sec = obs_sec;
        }
    }

    int64_t cur = start_ms;
    while (cur < end_ms) {
        int64_t cur_sec = cur / 1000;
        int64_t next_boundary = (cur_sec < (INT64_MAX / 1000)) ? ((cur_sec + 1) * 1000) : INT64_MAX;
        int64_t seg_end = (end_ms < next_boundary) ? end_ms : next_boundary;
        uint32_t seg_ms = (uint32_t)(seg_end - cur);
        uint16_t end_off = (uint16_t)(seg_end - (cur_sec * 1000));
        if (cur_sec <= duty->last_sec) {
            uint64_t age = (uint64_t)duty->last_sec - (uint64_t)cur_sec;
            if (age < CHARM_LTE_DUTY_BUCKETS) {
                uint32_t sum = (uint32_t)duty->bucket_ms[age] + seg_ms;
                duty->bucket_ms[age] = (sum > 1000u) ? 1000u : (uint16_t)sum;
                if (end_off > duty->bucket_end_off[age]) {
                    duty->bucket_end_off[age] = (end_off > 1000u) ? 1000u : end_off;
                }
            }
        }
        cur = seg_end;
    }
    int64_t eval_ms = (end_ms > now_clamped) ? end_ms : now_clamped;
    return duty_recompute_and_seal_at(duty, eval_ms);
}

bool charm_power_lte_duty_try_reserve_tx_ms(charm_lte_duty_t *duty, int64_t start_ms,
                                            uint32_t duration_ms, int64_t now_ms,
                                            uint32_t *out_active_ms)
{
    if (!duty) {
        if (out_active_ms) {
            *out_active_ms = 0u;
        }
        return false;
    }
    int64_t now_clamped = (now_ms >= 0) ? now_ms : 0;
    if (charm_power_lte_duty_in_cooldown(duty, now_clamped)) {
        if (out_active_ms) {
            *out_active_ms = charm_power_lte_duty_active_ms(duty, now_clamped);
        }
        return false;
    }
    if (duration_ms == 0u) {
        uint32_t cur_ms = charm_power_lte_duty_active_ms(duty, now_clamped);
        if (out_active_ms) {
            *out_active_ms = cur_ms;
        }
        return cur_ms < CHARM_LTE_TX_MAX_ACTIVE_MS;
    }
    if (start_ms < 0 || duration_ms > CHARM_LTE_TX_MAX_ACTIVE_MS) {
        if (out_active_ms) {
            *out_active_ms = charm_power_lte_duty_active_ms(duty, now_clamped);
        }
        return false;
    }
    /* Tentatively record [start_ms, start_ms + duration_ms) into a stack copy and check the
     * rolling 60,000 ms upper bound at max(now_ms, end_ms). Because adding a contiguous active
     * interval is monotonically non-decreasing in rolling sum over [start_ms, end_ms], checking
     * <= 15,000 ms at end_ms guarantees <= 15,000 ms at every millisecond phase. */
    charm_lte_duty_t cand = *duty;
    uint32_t projected = charm_power_lte_duty_record_tx_ms(&cand, start_ms, duration_ms, now_clamped);
    if (projected > CHARM_LTE_TX_MAX_ACTIVE_MS) {
        if (out_active_ms) {
            *out_active_ms = charm_power_lte_duty_active_ms(duty, now_clamped);
        }
        return false;
    }
    *duty = cand;
    if (out_active_ms) {
        *out_active_ms = projected;
    }
    return true;
}

uint32_t charm_power_lte_duty_merge_buckets_ex(charm_lte_duty_t *duty, int64_t now_ms,
                                               const uint16_t buckets_ms[CHARM_LTE_DUTY_BUCKETS],
                                               const uint16_t buckets_end_off[CHARM_LTE_DUTY_BUCKETS])
{
    if (!duty) {
        return 0u;
    }
    int64_t now_clamped = (now_ms >= 0) ? now_ms : 0;
    int64_t sec = now_clamped / 1000;
    if (!duty->initialized || duty->rtc_magic != CHARM_LTE_DUTY_RTC_MAGIC) {
        duty_reset_clean(duty, sec, 0);
    } else {
        duty_advance_to_sec(duty, sec);
        if (sec > duty->last_obs_sec) {
            duty->last_obs_sec = sec;
        }
    }
    uint64_t offset = (duty->last_sec > sec) ? ((uint64_t)duty->last_sec - (uint64_t)sec) : 0u;
    if (buckets_ms) {
        for (unsigned i = 0u; i < CHARM_LTE_DUTY_BUCKETS; i++) {
            uint64_t dst = (uint64_t)i + offset;
            if (buckets_ms[i] > 0u && dst < CHARM_LTE_DUTY_BUCKETS) {
                uint32_t sum = (uint32_t)duty->bucket_ms[dst] + (uint32_t)buckets_ms[i];
                duty->bucket_ms[dst] = (sum > 1000u) ? 1000u : (uint16_t)sum;
                uint16_t eo = buckets_end_off ? buckets_end_off[i] : 1000u;
                if (eo == 0u || eo > 1000u) {
                    eo = 1000u;
                }
                if (eo > duty->bucket_end_off[dst]) {
                    duty->bucket_end_off[dst] = eo;
                }
            }
        }
    }
    return duty_recompute_and_seal_at(duty, now_clamped);
}

uint32_t charm_power_lte_duty_merge_buckets(charm_lte_duty_t *duty, int64_t now_ms,
                                            const uint16_t buckets_ms[60])
{
    if (!buckets_ms) {
        return charm_power_lte_duty_merge_buckets_ex(duty, now_ms, NULL, NULL);
    }
    uint16_t ext[CHARM_LTE_DUTY_BUCKETS];
    memcpy(ext, buckets_ms, 60u * sizeof(uint16_t));
    ext[60] = 0u;
    return charm_power_lte_duty_merge_buckets_ex(duty, now_ms, ext, NULL);
}

uint32_t charm_power_lte_duty_active_ms(charm_lte_duty_t *duty, int64_t now_ms)
{
    return charm_power_lte_duty_merge_buckets_ex(duty, now_ms, NULL, NULL);
}

uint8_t charm_power_lte_duty_merge_mask(charm_lte_duty_t *duty, int64_t now_ms,
                                        uint64_t active_mask_60s)
{
    if (!duty) {
        return 0u;
    }
    int64_t now_clamped = (now_ms >= 0) ? now_ms : 0;
    int64_t sec = now_clamped / 1000;
    if (!duty->initialized || duty->rtc_magic != CHARM_LTE_DUTY_RTC_MAGIC) {
        duty_reset_clean(duty, sec, 0);
    } else {
        duty_advance_to_sec(duty, sec);
        if (sec > duty->last_obs_sec) {
            duty->last_obs_sec = sec;
        }
    }
    uint64_t offset = (duty->last_sec > sec) ? ((uint64_t)duty->last_sec - (uint64_t)sec) : 0u;
    uint64_t m = active_mask_60s & CHARM_LTE_DUTY_MASK60;
    for (unsigned i = 0u; i < 60u; i++) {
        uint64_t dst = (uint64_t)i + offset;
        if ((m & (UINT64_C(1) << i)) != 0u && dst < CHARM_LTE_DUTY_BUCKETS) {
            duty->bucket_ms[dst] = 1000u;
            duty->bucket_end_off[dst] = 1000u;
        }
    }
    uint32_t total_ms = duty_recompute_and_seal_at(duty, now_clamped);
    /* Ceil-round (total_ms / 60000) * 100 so 14 s -> 24% (allowed) and 15 s -> 25% (blocked). */
    return (uint8_t)((total_ms * 100u + 59999u) / 60000u);
}

uint8_t charm_power_lte_duty_update(charm_lte_duty_t *duty, int64_t now_ms, bool lte_tx_active)
{
    return charm_power_lte_duty_merge_mask(duty, now_ms, lte_tx_active ? UINT64_C(1) : 0u);
}

bool charm_power_lte_tx_gate_check_ex(const charm_i2c_ops_t *i2c,
                                      bool vcell_under_tx_load,
                                      bool wifi_or_loud_audio_active,
                                      uint32_t active_ms_60s,
                                      bool in_cooldown)
{
    if (!i2c) {
        return false;
    }
    charm_fg_reading_t fg = {0};
    if (charm_fg_read(i2c, &fg) != ESP_OK) {
        return false; /* Fail-safe: block LTE TX when U6 MAX17048 is unreachable / pack absent. */
    }
    bool battery_present = (fg.vcell_mv >= CHARM_BATTERY_PRESENT_MIN_MV);
    /* Fail-safe to cold threshold (<15.0 C -> 3700 mV OCV / 3250 mV loaded) if U10 temp unavailable. */
    int16_t temp_c_x10 = 0;
    (void)charm_imu_read_temp_c_x10(i2c, &temp_c_x10);
    return charm_power_lte_tx_allowed_ex(fg.vcell_mv, vcell_under_tx_load, temp_c_x10,
                                         battery_present, wifi_or_loud_audio_active,
                                         active_ms_60s, in_cooldown);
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
    out->usb_vbus_valid = true;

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
    if (!exp || !i2c || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    bool vbus = false;
    bool vbus_valid = false;
    esp_err_t exp2_in_err = ESP_OK;
    if (exp2 && exp2->initialized) {
        uint16_t exp2_in = 0xFFFFu;
        exp2_in_err = charm_exp_read_inputs(exp2, &exp2_in);
        if (exp2_in_err == ESP_OK) {
            /* U5 BQ24074 PGOOD# is active-low open-drain on U26 P0.7. */
            vbus = ((exp2_in & CHARM_EXP2_USB_PGOOD_N) == 0u);
            vbus_valid = true;
        }
    }
    esp_err_t status_err = charm_power_sample_status(exp, i2c, vbus, out);
    /* Preserve actual PGOOD read validity (sample_status memsets out and sets usb_vbus_valid=true). */
    out->usb_vbus_valid = vbus_valid;
    if (!vbus_valid) {
        out->usb_vbus_present = false;
        out->chg_done_or_suspended = false;
    }
    /* Rev A.1d (P1-FW-1): ALWAYS run the U10 BMI270 -> U26 P1.1 CHG_CE thermal/fail-safe guard
     * independently of U26 PGOOD / U6 MAX17048 / U15 read failures, AND propagate any CHG_CE
     * write/verify failure so callers never mistake an un-applied thermal inhibit for ESP_OK. */
    esp_err_t ce_err = ESP_OK;
    if (exp2 && exp2->initialized) {
        bool inhibited = ((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CHG_CE) != 0u);
        int16_t temp_c_x10 = 0;
        if (charm_imu_read_temp_c_x10(i2c, &temp_c_x10) == ESP_OK) {
            out->board_temp_valid = true;
            out->board_temp_c_x10 = temp_c_x10;
            bool prev = inhibited;
            ce_err = charm_power_update_chg_thermal_inhibit(exp2, temp_c_x10, &inhibited);
#if defined(ESP_PLATFORM)
            if (ce_err != ESP_OK) {
                ESP_LOGE(TAG, "U5 BQ24074 /CE thermal update failed at %d.%d C: %s",
                         temp_c_x10 / 10, (temp_c_x10 >= 0 ? temp_c_x10 : -temp_c_x10) % 10,
                         esp_err_to_name(ce_err));
            } else if (inhibited != prev) {
                ESP_LOGW(TAG, "U5 BQ24074 /CE thermal inhibit %s at %d.%d C",
                         inhibited ? "ASSERTED" : "CLEARED",
                         temp_c_x10 / 10, (temp_c_x10 >= 0 ? temp_c_x10 : -temp_c_x10) % 10);
            }
#else
            (void)prev;
#endif
        } else {
            /* Rev A.1c/A.1d: BQ24074 hardware TS hot trip spreads up to 51.0 C (> 45 C cell max);
             * treat an unreadable/invalid U10 BMI270 temperature sensor as HOT and fail-safe inhibit CHG_CE. */
            out->board_temp_valid = false;
            ce_err = charm_power_update_chg_thermal_inhibit(exp2, CHARM_CHG_THERMAL_INHIBIT_C_X10, &inhibited);
#if defined(ESP_PLATFORM)
            ESP_LOGW(TAG, "U10 BMI270 temp unavailable — fail-safe asserting U5 BQ24074 /CE (%s)",
                     esp_err_to_name(ce_err));
#endif
        }
        out->chg_thermal_inhibited = inhibited;
    }
    if (ce_err != ESP_OK) {
        return ce_err;
    }
    if (exp2_in_err != ESP_OK) {
        return exp2_in_err;
    }
    return status_err;
}

uint32_t charm_power_sleep_wake_sec(uint32_t requested_sec, bool usb_vbus_present)
{
    if (usb_vbus_present &&
        (requested_sec == 0u || requested_sec > CHARM_POWER_VBUS_SLEEP_WAKE_SEC)) {
        return CHARM_POWER_VBUS_SLEEP_WAKE_SEC;
    }
    return requested_sec;
}

uint32_t charm_power_sleep_wake_sec_checked(uint32_t requested_sec,
                                            bool usb_vbus_present,
                                            bool usb_vbus_valid,
                                            bool safety_state_ok)
{
    /* Rev A.1d (P1-FW-1): Retain bounded 45 s wake whenever VBUS is present, VBUS state is
     * unknown (U26 read fault), or pre-sleep thermal/rail preparation reported an error. */
    bool need_bounded_wake = usb_vbus_present || !usb_vbus_valid || !safety_state_ok;
    return charm_power_sleep_wake_sec(requested_sec, need_bounded_wake);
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
    /* Rev A.1d (P1-FW-1): Sample U10 BMI270 temperature BEFORE putting IMU to sleep,
     * enforce 43/40 C CHG_CE thermal inhibit (fail-safe hot if U10 unreadable) with retry
     * and hardware OUTPUT readback verification, then park remaining U26 rails for sleep. */
    esp_err_t err2 = ESP_OK;
    if (exp2 && exp2->initialized) {
        bool inhibited = ((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CHG_CE) != 0u);
        int16_t temp_c_x10 = CHARM_CHG_THERMAL_INHIBIT_C_X10;
        if (charm_imu_read_temp_c_x10(i2c, &temp_c_x10) != ESP_OK) {
            temp_c_x10 = CHARM_CHG_THERMAL_INHIBIT_C_X10;
        }
        esp_err_t ce_err = charm_power_update_chg_thermal_inhibit(exp2, temp_c_x10, &inhibited);
        esp_err_t slp_err = charm_exp_prepare_sleep2(exp2);
        if (slp_err != ESP_OK) {
            slp_err = charm_exp_prepare_sleep2(exp2);
        }
        err2 = (ce_err != ESP_OK) ? ce_err : slp_err;
        if (err2 == ESP_OK) {
            uint16_t hw_out = 0u;
            err2 = charm_exp_read_outputs(exp2, &hw_out);
            if (err2 == ESP_OK && (((hw_out & CHARM_EXP2_CHG_CE) != 0u) != inhibited)) {
                err2 = charm_exp_force_write_outputs(exp2);
                if (err2 == ESP_OK) {
                    err2 = charm_exp_read_outputs(exp2, &hw_out);
                    if (err2 == ESP_OK && (((hw_out & CHARM_EXP2_CHG_CE) != 0u) != inhibited)) {
                        err2 = ESP_FAIL;
                    }
                }
            }
        }
    }
    (void)charm_imu_sleep(i2c, enable_imu_wake);
    /* Always execute U15 rail shutdown & +3V3_DISP bleed even if U26 sleep-prep faulted,
     * then propagate any U26/U15 error back to the caller. */
    esp_err_t err = charm_exp_prepare_sleep(exp, keep_touch_wake);
    if (err != ESP_OK) {
        return (err2 != ESP_OK) ? err2 : err;
    }
    /* F2 / NEW-FW-03b: Dropping DISP_PWR_EN cuts no-QOD U24 (TPS22916CNYFPR, C2655476).
     * Neither R24 (10k to OLED_CS_N / GPIO8, floated by charm_display_safe_off) nor R48 (10k to
     * J4.22 DSI_PWR_EN_PU) has a passive path to GND. Drive GPIO8 LOW while polling U15 P1.3
     * (TP_INT_N, R61 PU to +3V3_DISP) so R24 discharges ~20.3 uF bulk (tau ~203 ms, ~245 ms to
     * PCA9535 V_IL = 0.95 V; bounded at 500 ms = ~2.5 tau), then restore GPIO8 to GPIO_MODE_DISABLE
     * before entering ext1 ANY_LOW and executing the final clearing INPUT reads on U15 and U26. */
    uint16_t dummy_in = 0u;
    if (!keep_touch_wake) {
        power_set_disp_bleed(true);
        for (unsigned attempt = 0u; attempt < CHARM_DISP_BLEED_MAX_POLLS; attempt++) {
            if (charm_exp_read_inputs(exp, &dummy_in) == ESP_OK &&
                (dummy_in & CHARM_EXP_TP_INT_N) == 0u) {
                break;
            }
#if defined(ESP_PLATFORM)
            vTaskDelay(pdMS_TO_TICKS(CHARM_DISP_BLEED_POLL_MS));
#endif
        }
        power_set_disp_bleed(false);
    }
    (void)charm_exp_read_inputs(exp, &dummy_in);
    if (exp2 && exp2->initialized) {
        (void)charm_exp_read_inputs(exp2, &dummy_in);
    }
    return err2;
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
