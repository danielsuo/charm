/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Implements muse_board_t (__wrap_muse_board_get) and runtime wiring for
 * Charm Rev A (1.78" 368x448 DO0180FMST08 SH8601/CO5300 AMOLED + FT3168/CST820 touch +
 * 32 GB eMMC + Pattern/PIN + BLE proximity + BMI270 motion-hold + OV5640-FF DVP + Nano-SIM hotplug)
 * without modifying third_party/muse-gadget-sdk.
 */

#include "audio_charm.h"
#include "board_charm_v6.h"
#include "charm_auth.h"
#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_display.h"
#include "charm_product_runtime.h"
#include "charm_sdcard_queue.h"
#include "i2c0_devices.h"
#include "power_policy.h"

#include <string.h>

static charm_product_runtime_t s_runtime = {0};

const charm_product_runtime_t *charm_product_runtime_get(void)
{
    return &s_runtime;
}

static void radio_ctrl_lock(const charm_board_radio_ctrl_t *ctrl)
{
    if (ctrl && ctrl->radio_lock) {
        ctrl->radio_lock(ctrl->radio_lock_ctx);
    }
}

static void radio_ctrl_unlock(const charm_board_radio_ctrl_t *ctrl)
{
    if (ctrl && ctrl->radio_unlock) {
        ctrl->radio_unlock(ctrl->radio_lock_ctx);
    }
}

static void duty_ctrl_lock(const charm_board_radio_ctrl_t *ctrl)
{
    if (ctrl && ctrl->duty_lock) {
        ctrl->duty_lock(ctrl->duty_lock_ctx);
    }
}

static void duty_ctrl_unlock(const charm_board_radio_ctrl_t *ctrl)
{
    if (ctrl && ctrl->duty_unlock) {
        ctrl->duty_unlock(ctrl->duty_lock_ctx);
    }
}

void charm_board_radio_ctrl_init(charm_board_radio_ctrl_t *ctrl,
                                 charm_radio_hysteresis_t *radio,
                                 charm_cellular_t *cell,
                                 charm_lte_duty_t *duty,
                                 charm_lte_duty_t *duty_noinit,
                                 const charm_i2c_ops_t *i2c,
                                 const charm_audio_t *audio,
                                 charm_ctx_now_ms_fn_t rtc_now_ms,
                                 void *rtc_now_ms_ctx,
                                 charm_ctx_lock_fn_t radio_lock,
                                 charm_ctx_lock_fn_t radio_unlock,
                                 void *radio_lock_ctx,
                                 charm_ctx_lock_fn_t duty_lock,
                                 charm_ctx_lock_fn_t duty_unlock,
                                 void *duty_lock_ctx)
{
    if (!ctrl) {
        return;
    }
    memset(ctrl, 0, sizeof(*ctrl));
    ctrl->radio = radio;
    ctrl->cell = cell;
    ctrl->duty = duty;
    ctrl->duty_noinit = duty_noinit;
    ctrl->i2c = i2c;
    ctrl->audio = audio;
    ctrl->rtc_now_ms = rtc_now_ms;
    ctrl->rtc_now_ms_ctx = rtc_now_ms_ctx;
    ctrl->radio_lock = radio_lock;
    ctrl->radio_unlock = radio_unlock;
    ctrl->radio_lock_ctx = radio_lock_ctx;
    ctrl->duty_lock = duty_lock;
    ctrl->duty_unlock = duty_unlock;
    ctrl->duty_lock_ctx = duty_lock_ctx;
    ctrl->wifi_connected_shadow = radio ? radio->wifi_connected : false;
    ctrl->initialized = (radio != NULL && duty != NULL);
    if (cell) {
        charm_cellular_set_tx_gate(cell, charm_board_radio_ctrl_lte_tx_allowed, ctrl);
        charm_cellular_set_tx_reserve_hook(cell, charm_board_radio_ctrl_tx_reserve, ctrl);
        charm_cellular_set_tx_flush_hook(cell, charm_board_radio_ctrl_tx_flush, ctrl);
    }
}

static bool radio_ctrl_refresh_safety_i2c(charm_board_radio_ctrl_t *ctrl,
                                          bool under_tx_load,
                                          int64_t rtc_now_ms,
                                          uint16_t *out_vcell_mv,
                                          int16_t *out_temp_c_x10)
{
    if (!ctrl || !ctrl->initialized || !ctrl->i2c) {
        return false;
    }
    charm_fg_reading_t fg = {0};
    bool ok = (charm_fg_read(ctrl->i2c, &fg) == ESP_OK);
    /* Fail-safe to cold threshold (<15.0 C -> 3700 mV OCV / 3250 mV loaded) if U10 temp unavailable,
     * matching charm_power_lte_tx_gate_check_ex(). */
    int16_t temp_c_x10 = 0;
    if (ok) {
        (void)charm_imu_read_temp_c_x10(ctrl->i2c, &temp_c_x10);
    }
    duty_ctrl_lock(ctrl);
    if (ok) {
        ctrl->cached_vcell_mv = fg.vcell_mv;
        ctrl->cached_temp_c_x10 = temp_c_x10;
        ctrl->cached_under_load = under_tx_load;
        ctrl->cached_safety_ms = rtc_now_ms;
        ctrl->cached_safety_valid = true;
    } else {
        ctrl->cached_safety_valid = false;
    }
    duty_ctrl_unlock(ctrl);
    if (ok) {
        if (out_vcell_mv) {
            *out_vcell_mv = fg.vcell_mv;
        }
        if (out_temp_c_x10) {
            *out_temp_c_x10 = temp_c_x10;
        }
    }
    return ok;
}

void charm_board_radio_ctrl_set_wifi_state(charm_board_radio_ctrl_t *ctrl, bool wifi_up)
{
    if (!ctrl || !ctrl->initialized) {
        return;
    }
    /* Mutate only the mutex-guarded shadow here; ctrl->radio->wifi_connected is owned solely by
     * charm_radio_hysteresis_tick() under s_radio_exec_mu to eliminate cross-task data races. */
    radio_ctrl_lock(ctrl);
    ctrl->wifi_connected_shadow = wifi_up;
    radio_ctrl_unlock(ctrl);
}

bool charm_board_radio_ctrl_wifi_connected(charm_board_radio_ctrl_t *ctrl)
{
    if (!ctrl || !ctrl->initialized) {
        return false;
    }
    radio_ctrl_lock(ctrl);
    bool up = ctrl->wifi_connected_shadow;
    radio_ctrl_unlock(ctrl);
    return up;
}

uint32_t charm_board_radio_ctrl_sample_duty_ms(charm_board_radio_ctrl_t *ctrl)
{
    if (!ctrl || !ctrl->initialized || !ctrl->duty) {
        return 0u;
    }
    int64_t rtc_now_ms = ctrl->rtc_now_ms ? ctrl->rtc_now_ms(ctrl->rtc_now_ms_ctx) : 0;
    uint16_t drained_ms[CHARM_LTE_UPLINK_BUCKETS];
    uint16_t drained_eo[CHARM_LTE_UPLINK_BUCKETS];
    int64_t anchor_ms = rtc_now_ms;
    if (ctrl->cell && ctrl->cell->initialized) {
        (void)charm_cellular_drain_uplink_tx_buckets_ex(ctrl->cell, rtc_now_ms,
                                                        drained_ms, drained_eo, &anchor_ms);
    } else {
        memset(drained_ms, 0, sizeof(drained_ms));
        memset(drained_eo, 0, sizeof(drained_eo));
    }
    duty_ctrl_lock(ctrl);
    uint32_t active_ms = charm_power_lte_duty_merge_buckets_ex(
        ctrl->duty, anchor_ms, drained_ms, drained_eo);
    charm_power_lte_duty_sync_backup(ctrl->duty, ctrl->duty_noinit);
    duty_ctrl_unlock(ctrl);
    return active_ms;
}

void charm_board_radio_ctrl_tx_flush(void *ctx)
{
    (void)charm_board_radio_ctrl_sample_duty_ms((charm_board_radio_ctrl_t *)ctx);
}

bool charm_board_radio_ctrl_tx_reserve(void *ctx, int64_t start_ms,
                                       uint32_t add_ms, int64_t now_ms)
{
    charm_board_radio_ctrl_t *ctrl = (charm_board_radio_ctrl_t *)ctx;
    if (!ctrl || !ctrl->initialized || !ctrl->duty) {
        return false;
    }
    /* Non-blocking pre-TX admission gate for lwIP PPP output: zero I2C transactions. */
    bool wifi_up = charm_board_radio_ctrl_wifi_connected(ctrl);
    bool audio_up = (ctrl->audio && ctrl->audio->initialized &&
                     __atomic_load_n(&ctrl->audio->amp_enabled, __ATOMIC_ACQUIRE));
    if (wifi_up || audio_up) {
        return false;
    }
    int64_t eff_now_ms = (now_ms >= 0) ? now_ms : 0;
    bool allowed = false;
    duty_ctrl_lock(ctrl);
    bool cache_fresh = ctrl->cached_safety_valid &&
                       (eff_now_ms >= ctrl->cached_safety_ms) &&
                       ((eff_now_ms - ctrl->cached_safety_ms) <= CHARM_RADIO_SAFETY_CACHE_MAX_AGE_MS);
    if (cache_fresh &&
        charm_power_lte_tx_allowed_ex(ctrl->cached_vcell_mv, ctrl->cached_under_load,
                                      ctrl->cached_temp_c_x10,
                                      ctrl->cached_vcell_mv >= CHARM_BATTERY_PRESENT_MIN_MV,
                                      false, 0u, false)) {
        allowed = charm_power_lte_duty_try_reserve_tx_ms(
            ctrl->duty, start_ms, add_ms, eff_now_ms, NULL);
        charm_power_lte_duty_sync_backup(ctrl->duty, ctrl->duty_noinit);
    }
    duty_ctrl_unlock(ctrl);
    return allowed;
}

bool charm_board_radio_ctrl_lte_tx_allowed(void *ctx)
{
    charm_board_radio_ctrl_t *ctrl = (charm_board_radio_ctrl_t *)ctx;
    if (!ctrl || !ctrl->initialized || !ctrl->i2c) {
        return false;
    }
    bool wifi_up = charm_board_radio_ctrl_wifi_connected(ctrl);
    bool audio_up = (ctrl->audio && ctrl->audio->initialized &&
                     __atomic_load_n(&ctrl->audio->amp_enabled, __ATOMIC_ACQUIRE));
    bool wifi_or_audio = wifi_up || audio_up;
    int64_t rtc_now_ms = ctrl->rtc_now_ms ? ctrl->rtc_now_ms(ctrl->rtc_now_ms_ctx) : 0;
    uint32_t active_ms = charm_board_radio_ctrl_sample_duty_ms(ctrl);
    bool in_cooldown = false;
    duty_ctrl_lock(ctrl);
    in_cooldown = charm_power_lte_duty_in_cooldown(ctrl->duty, rtc_now_ms);
    duty_ctrl_unlock(ctrl);
    bool under_tx_load = ctrl->cell && charm_cellular_is_uplink_tx_active(ctrl->cell, rtc_now_ms);
    uint16_t vcell_mv = 0u;
    int16_t temp_c_x10 = 0;
    if (!radio_ctrl_refresh_safety_i2c(ctrl, under_tx_load, rtc_now_ms, &vcell_mv, &temp_c_x10)) {
        return false;
    }
    bool battery_present = (vcell_mv >= CHARM_BATTERY_PRESENT_MIN_MV);
    return charm_power_lte_tx_allowed_ex(vcell_mv, under_tx_load, temp_c_x10,
                                         battery_present, wifi_or_audio,
                                         active_ms, in_cooldown);
}

charm_radio_state_t charm_board_radio_ctrl_tick(charm_board_radio_ctrl_t *ctrl,
                                                bool wifi_up,
                                                int64_t now_ms)
{
    if (!ctrl || !ctrl->initialized || !ctrl->radio) {
        return CHARM_RADIO_WIFI_ONLY;
    }
    charm_board_radio_ctrl_set_wifi_state(ctrl, wifi_up);
    (void)charm_board_radio_ctrl_sample_duty_ms(ctrl);
    int64_t rtc_now_ms = ctrl->rtc_now_ms ? ctrl->rtc_now_ms(ctrl->rtc_now_ms_ctx) : now_ms;
    bool under_tx_load = ctrl->cell && charm_cellular_is_uplink_tx_active(ctrl->cell, rtc_now_ms);
    (void)radio_ctrl_refresh_safety_i2c(ctrl, under_tx_load, rtc_now_ms, NULL, NULL);
    /* Rev A.1d (P1-FW-3): Always pass retained-RTC rtc_now_ms for uplink TX activity checks. */
    charm_radio_state_t st = charm_radio_hysteresis_tick_ex(
        ctrl->radio, wifi_up, now_ms, rtc_now_ms, ctrl->cell);
    radio_ctrl_lock(ctrl);
    ctrl->wifi_connected_shadow = wifi_up;
    ctrl->last_tick_ms = now_ms;
    ctrl->has_ticked = true;
    radio_ctrl_unlock(ctrl);
    return st;
}

#if defined(ESP_PLATFORM)
#include <stdlib.h>

#include "boards/muse_lcd_bands.h"
#include "charm_gnss.h"
#include "charm_pattern_ui.h"
#include "esp_attr.h"
#include "esp_log.h"
#include "esp_rtc_time.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "expander_pca9535.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "i2c0_devices.h"
#include "muse_ble.h"
#include "muse_board.h"
#include "muse_ui.h"
#include "psa/crypto.h"
#include "storage_emmc.h"
#if CONFIG_BT_NIMBLE_ENABLED
#include "host/ble_gap.h"
#include "host/ble_hs.h"
#endif

extern bool __real_muse_wifi_connected(void);

static const char *TAG = "charm.muse_board";

static muse_gpio_button_t s_btn_exp_int;
static muse_gpio_button_t s_btn_power;
static charm_exp_btn_debounce_t s_exp2_btn_db = {0};

static charm_auth_t s_auth;
static SemaphoreHandle_t s_auth_mu = NULL;
static charm_sdcard_queue_t s_queue;
static charm_modem_transport_t s_modem_tr;
static charm_cellular_t s_cellular;
static charm_radio_hysteresis_t s_radio;
static charm_board_radio_ctrl_t s_radio_ctrl = {0};
static SemaphoreHandle_t s_radio_mu = NULL;
static SemaphoreHandle_t s_radio_exec_mu = NULL;
static TaskHandle_t s_radio_task = NULL;
static volatile bool s_radio_task_run = false;
static int64_t s_last_radio_fallback_tick_ms = 0;
static charm_gnss_transport_t s_gnss_tr;
static charm_gnss_t s_gnss;
static SemaphoreHandle_t s_gnss_mu = NULL;
static int64_t s_last_gnss_poll_ms = 0;
static int64_t s_last_thermal_poll_ms = 0;
static RTC_DATA_ATTR charm_lte_duty_t s_lte_duty = {0};
static RTC_NOINIT_ATTR charm_lte_duty_t s_lte_duty_noinit;
static SemaphoreHandle_t s_lte_duty_mu = NULL;

static int64_t charm_esp_rtc_now_ms(void)
{
    return (int64_t)(esp_rtc_get_time_us() / 1000ULL);
}

static int64_t charm_esp_rtc_now_ms_cb(void *ctx)
{
    (void)ctx;
    return charm_esp_rtc_now_ms();
}

static void charm_radio_mu_lock(void *ctx)
{
    (void)ctx;
    if (s_radio_mu) {
        xSemaphoreTake(s_radio_mu, portMAX_DELAY);
    }
}

static void charm_radio_mu_unlock(void *ctx)
{
    (void)ctx;
    if (s_radio_mu) {
        xSemaphoreGive(s_radio_mu);
    }
}

static void charm_lte_duty_mu_lock(void *ctx)
{
    (void)ctx;
    if (s_lte_duty_mu) {
        xSemaphoreTake(s_lte_duty_mu, portMAX_DELAY);
    }
}

static void charm_lte_duty_mu_unlock(void *ctx)
{
    (void)ctx;
    if (s_lte_duty_mu) {
        xSemaphoreGive(s_lte_duty_mu);
    }
}

static charm_boot_reason_t charm_map_reset_reason(esp_reset_reason_t r)
{
    if (r == ESP_RST_DEEPSLEEP) {
        return CHARM_BOOT_DEEP_SLEEP;
    }
    if (r == ESP_RST_BROWNOUT) {
        return CHARM_BOOT_BROWNOUT;
    }
    if (r == ESP_RST_POWERON) {
        return CHARM_BOOT_COLD_OR_POR;
    }
    return CHARM_BOOT_SW_OR_WDT;
}

static int64_t charm_esp_now_ms(void);

static void charm_radio_supervisor_task(void *arg)
{
    (void)arg;
    while (s_radio_task_run) {
        bool wifi_up = __real_muse_wifi_connected();
        int64_t rtc_now_ms = charm_esp_rtc_now_ms();
        if (s_radio_exec_mu) {
            xSemaphoreTake(s_radio_exec_mu, portMAX_DELAY);
        }
        if (s_radio_task_run && s_radio_ctrl.initialized) {
            (void)charm_board_radio_ctrl_tick(&s_radio_ctrl, wifi_up, rtc_now_ms);
        }
        if (s_radio_exec_mu) {
            xSemaphoreGive(s_radio_exec_mu);
        }
        vTaskDelay(pdMS_TO_TICKS(500));
    }
    s_radio_task = NULL;
    vTaskDelete(NULL);
}

static void charm_runtime_gnss_lock(void)
{
    if (s_gnss_mu) {
        xSemaphoreTake(s_gnss_mu, portMAX_DELAY);
    }
}

static void charm_runtime_gnss_unlock(void)
{
    if (s_gnss_mu) {
        xSemaphoreGive(s_gnss_mu);
    }
}

static esp_err_t charm_runtime_pre_lte_power_on(void *ctx)
{
    (void)ctx;
    /* Cold-switch interlock (P1-FW-4): latch lte_tx_active=true and park U31 on LTE RF1 (CTRL=0) + 5 ms settle
     * BEFORE U3 EG800Q-NA MODEM_EN or AT+CFUN=1 can energize the +23 dBm LTE PA.
     * Fail closed if U26 is unavailable or I2C write fails. */
    esp_err_t err = ESP_ERR_INVALID_STATE;
    charm_runtime_gnss_lock();
    if (s_gnss.initialized) {
        err = charm_gnss_sync_rf_switch(&s_gnss, true);
    } else {
        charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
        if (exp2 && exp2->initialized) {
            err = charm_exp_set_pin(exp2, CHARM_EXP2_RF_SW_GNSS, false);
            if (err == ESP_OK) {
                vTaskDelay(pdMS_TO_TICKS(5));
            }
        }
    }
    charm_runtime_gnss_unlock();
    return err;
}

static void charm_auth_mu_lock(void *ctx)
{
    (void)ctx;
    if (s_auth_mu) {
        xSemaphoreTake(s_auth_mu, portMAX_DELAY);
    }
}

static void charm_auth_mu_unlock(void *ctx)
{
    (void)ctx;
    if (s_auth_mu) {
        xSemaphoreGive(s_auth_mu);
    }
}

static void charm_runtime_auth_lock(void)
{
    charm_auth_mu_lock(NULL);
}

static void charm_runtime_auth_unlock(void)
{
    charm_auth_mu_unlock(NULL);
}

static void charm_lvgl_lock_sync(const char *arg);

static void charm_runtime_request_ui_sync(void)
{
    (void)muse_ui_run_in_lvgl(charm_lvgl_lock_sync, "sync");
}

#if CONFIG_BT_NIMBLE_ENABLED
static uint16_t s_ble_conn_handle = BLE_HS_CONN_HANDLE_NONE;
static bool s_ble_link_secure = false;

int __real_muse_ble_gap_event(struct ble_gap_event *ev);

int __wrap_muse_ble_gap_event(struct ble_gap_event *ev)
{
    bool notify_lock_ui = false;
    bool locked_now = false;
    if (ev) {
        switch (ev->type) {
        case BLE_GAP_EVENT_CONNECT:
            if (ev->connect.status == 0) {
                charm_auth_mu_lock(NULL);
                if (s_ble_conn_handle == BLE_HS_CONN_HANDLE_NONE) {
                    s_ble_conn_handle = ev->connect.conn_handle;
                    s_ble_link_secure = false;
                }
                charm_auth_mu_unlock(NULL);
            }
            break;
        case BLE_GAP_EVENT_DISCONNECT: {
            charm_auth_mu_lock(NULL);
            if (ev->disconnect.conn.conn_handle == s_ble_conn_handle) {
                s_ble_conn_handle = BLE_HS_CONN_HANDLE_NONE;
                s_ble_link_secure = false;
                if (s_auth.initialized) {
                    charm_auth_ble_update(&s_auth, false, -127, esp_timer_get_time() / 1000);
                    locked_now = charm_auth_is_locked(&s_auth);
                    notify_lock_ui = true;
                }
            }
            charm_auth_mu_unlock(NULL);
            if (notify_lock_ui) {
                (void)muse_ui_run_in_lvgl(charm_lvgl_lock_sync, locked_now ? "lock" : "unlock");
            }
            break;
        }
        case BLE_GAP_EVENT_ENC_CHANGE: {
            struct ble_gap_conn_desc d;
            bool secure = false;
            if (ev->enc_change.status == 0 &&
                ble_gap_conn_find(ev->enc_change.conn_handle, &d) == 0) {
                secure = d.sec_state.encrypted && d.sec_state.authenticated && d.sec_state.bonded;
            }
            charm_auth_mu_lock(NULL);
            if (ev->enc_change.conn_handle == s_ble_conn_handle) {
                s_ble_link_secure = secure;
            }
            charm_auth_mu_unlock(NULL);
            break;
        }
        default:
            break;
        }
    }
    return __real_muse_ble_gap_event(ev);
}
#endif

static int64_t s_last_ble_poll_ms = 0;
static int64_t s_last_imu_poll_ms = 0;
static charm_imu_sample_t s_prev_imu = {0};
static bool s_have_prev_imu = false;

static int64_t charm_esp_now_ms(void)
{
    return esp_timer_get_time() / 1000;
}

static bool charm_psa_sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    size_t got = 0;
    return psa_crypto_init() == PSA_SUCCESS &&
           psa_hash_compute(PSA_ALG_SHA_256, data, len, out, 32, &got) == PSA_SUCCESS &&
           got == 32;
}

static charm_pattern_ui_t s_pattern_ui = {0};
static bool s_last_auth_locked = false;

static void on_pattern_ui_done(bool success, void *ctx)
{
    (void)ctx;
    if (success && s_pattern_ui.root) {
        charm_pattern_ui_reset_stroke(&s_pattern_ui);
        lv_obj_add_flag(s_pattern_ui.root, LV_OBJ_FLAG_HIDDEN);
    }
}

static void charm_lvgl_lock_sync(const char *arg)
{
    (void)arg;
    bool inited = false;
    bool locked = false;
    bool pattern_on = false;
    bool pin_on = false;

    charm_auth_mu_lock(NULL);
    inited = s_auth.initialized;
    if (inited) {
        locked = charm_auth_is_locked(&s_auth);
        pattern_on = (s_auth.pattern.rec.on != 0u);
        pin_on = (s_auth.pass.rec.on != 0u);
    }
    charm_auth_mu_unlock(NULL);

    if (!inited) {
        return;
    }
    if (locked && (pattern_on || pin_on)) {
        if (!s_pattern_ui.root) {
            (void)charm_pattern_ui_create(&s_pattern_ui, lv_layer_top(), &s_auth,
                                          CHARM_PATTERN_UI_UNLOCK, charm_esp_now_ms,
                                          on_pattern_ui_done, NULL, NULL,
                                          charm_auth_mu_lock, charm_auth_mu_unlock, NULL);
        }
        if (s_pattern_ui.root) {
            charm_pattern_ui_reset_stroke(&s_pattern_ui);
            charm_pattern_ui_set_pin_mode(&s_pattern_ui, !pattern_on && pin_on);
            lv_obj_remove_flag(s_pattern_ui.root, LV_OBJ_FLAG_HIDDEN);
        }
    } else if (s_pattern_ui.root) {
        charm_pattern_ui_reset_stroke(&s_pattern_ui);
        lv_obj_add_flag(s_pattern_ui.root, LV_OBJ_FLAG_HIDDEN);
    }
}

static bool imu_sample_is_moving(const charm_imu_sample_t *cur)
{
    if (!cur) {
        return false;
    }
    if (!s_have_prev_imu) {
        s_prev_imu = *cur;
        s_have_prev_imu = true;
        return true;
    }
    int32_t d_acc = abs(cur->accel_mg[0] - s_prev_imu.accel_mg[0]) +
                    abs(cur->accel_mg[1] - s_prev_imu.accel_mg[1]) +
                    abs(cur->accel_mg[2] - s_prev_imu.accel_mg[2]);
    int32_t g_mag = abs(cur->gyro_mdps[0]) + abs(cur->gyro_mdps[1]) + abs(cur->gyro_mdps[2]);
    s_prev_imu = *cur;
    return d_acc > 120 || g_mag > 15000;
}

static void poll_auth_sensors(int64_t now_ms)
{
    charm_auth_mu_lock(NULL);
    bool inited = s_auth.initialized;
    charm_auth_mu_unlock(NULL);
    if (!inited) {
        return;
    }
#if CONFIG_BT_NIMBLE_ENABLED
    if ((now_ms - s_last_ble_poll_ms) >= 500) {
        s_last_ble_poll_ms = now_ms;
        uint16_t conn_h = BLE_HS_CONN_HANDLE_NONE;
        bool link_sec = false;
        charm_auth_mu_lock(NULL);
        conn_h = s_ble_conn_handle;
        link_sec = s_ble_link_secure;
        charm_auth_mu_unlock(NULL);

        if (conn_h != BLE_HS_CONN_HANDLE_NONE && link_sec) {
            int8_t rssi = -127;
            if (ble_gap_conn_rssi(conn_h, &rssi) == 0) {
                charm_auth_mu_lock(NULL);
                charm_auth_ble_update(&s_auth, true, rssi, now_ms);
                charm_auth_mu_unlock(NULL);
            }
        } else {
            charm_auth_mu_lock(NULL);
            charm_auth_ble_update(&s_auth, false, -127, now_ms);
            charm_auth_mu_unlock(NULL);
        }
    }
#endif
    if ((now_ms - s_last_imu_poll_ms) >= 1000) {
        s_last_imu_poll_ms = now_ms;
        const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
        charm_imu_sample_t imu = {0};
        if (i2c && charm_imu_read(i2c, &imu) == ESP_OK) {
            bool moving = imu_sample_is_moving(&imu);
            charm_auth_mu_lock(NULL);
            charm_auth_imu_tick(&s_auth, moving, now_ms);
            charm_auth_mu_unlock(NULL);
        }
    }
    charm_auth_mu_lock(NULL);
    bool locked_now = charm_auth_is_locked(&s_auth);
    charm_auth_mu_unlock(NULL);
    if (locked_now != s_last_auth_locked) {
        if (muse_ui_run_in_lvgl(charm_lvgl_lock_sync, locked_now ? "lock" : "unlock")) {
            s_last_auth_locked = locked_now;
        }
    }
}

static esp_err_t charm_muse_init(void)
{
    esp_err_t err = board_charm_init();
    if (err != ESP_OK) {
        return err;
    }
    if (!s_auth_mu) {
        s_auth_mu = xSemaphoreCreateMutex();
    }
    if (!s_gnss_mu) {
        s_gnss_mu = xSemaphoreCreateMutex();
    }
    if (!s_lte_duty_mu) {
        s_lte_duty_mu = xSemaphoreCreateMutex();
    }
    if (!s_radio_mu) {
        s_radio_mu = xSemaphoreCreateMutex();
    }
    if (!s_radio_exec_mu) {
        s_radio_exec_mu = xSemaphoreCreateMutex();
    }
    /* F3: Preserve s_lte_duty across deep sleep (RTC_DATA_ATTR) AND across brown-out/SW/WDT resets
     * (checksummed RTC_NOINIT_ATTR backup with 60 s brown-out cooldown); zero only on verified POR. */
    charm_power_lte_duty_boot_ex(&s_lte_duty, &s_lte_duty_noinit,
                                 charm_map_reset_reason(esp_reset_reason()),
                                 charm_esp_rtc_now_ms());

    (void)muse_gpio_button_init(&s_btn_exp_int, CHARM_GPIO_EXP_INT_N);
    (void)muse_gpio_button_init(&s_btn_power, CHARM_GPIO_BTN_POWER_N);
    memset(&s_exp2_btn_db, 0, sizeof(s_exp2_btn_db));

    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();

    /* Immediately refresh live U10 temperature -> U26 P1.1 CHG_CE (fail-safe inhibited on I2C fault)
     * on every boot and deep-sleep wake before starting subsystems. */
    charm_power_status_t boot_pwr = {0};
    (void)charm_power_sample_status2(exp, exp2, i2c, &boot_pwr);

    charm_pattern_rec_t pat_rec = {0};
    muse_pass_rec_t pin_rec = {0};
    charm_pattern_load_t pat_load = charm_pattern_nvs_load(&pat_rec);
    charm_pattern_load_t pin_load = charm_pin_nvs_load(&pin_rec);
    (void)charm_auth_init(&s_auth,
                          (pat_load == CHARM_PATTERN_LOAD_OK) ? &pat_rec : NULL,
                          pat_load == CHARM_PATTERN_LOAD_UNREADABLE,
                          (pin_load == CHARM_PATTERN_LOAD_OK) ? &pin_rec : NULL,
                          pin_load == CHARM_PATTERN_LOAD_UNREADABLE,
                          charm_esp_now_ms(),
                          charm_psa_sha256);
    memset(&pat_rec, 0, sizeof(pat_rec));
    memset(&pin_rec, 0, sizeof(pin_rec));

    if (exp && exp->initialized && exp2 && exp2->initialized) {
        charm_privacy_policy_t pol = charm_privacy_policy(CHARM_PRIVACY_LOCK);
        (void)charm_privacy_poll(exp, &pol);
        charm_auth_apply_privacy(&s_auth, pol.mode);
        if (audio) {
            charm_audio_set_mic_muted(audio, !pol.mic_allowed);
        }

        if (charm_camera_register_muse(exp, exp2) != ESP_OK) {
            ESP_LOGW(TAG, "OV5640-FF DVP Muse camera registration unavailable");
        }
        (void)charm_sdcard_queue_init(&s_queue, "/sdcard/charm_q", 128u);

        charm_radio_hysteresis_init(&s_radio);
        if (charm_cellular_uart1_transport_init(&s_modem_tr, exp2, CHARM_MODEM_BAUD_INIT) == ESP_OK) {
            (void)charm_cellular_init(&s_cellular, exp,
                                      charm_modem_profile_default(),
                                      &s_modem_tr,
                                      CONFIG_CHARM_CELLULAR_DEFAULT_APN);
            charm_cellular_set_pre_power_on_hook(&s_cellular, charm_runtime_pre_lte_power_on, NULL);
        }
        charm_board_radio_ctrl_init(&s_radio_ctrl, &s_radio, &s_cellular,
                                    &s_lte_duty, &s_lte_duty_noinit,
                                    i2c, audio,
                                    charm_esp_rtc_now_ms_cb, NULL,
                                    charm_radio_mu_lock, charm_radio_mu_unlock, NULL,
                                    charm_lte_duty_mu_lock, charm_lte_duty_mu_unlock, NULL);
        charm_cellular_bind_hysteresis(&s_radio);
        charm_radio_bind_sdk_hook(&s_radio, &s_cellular);
        if (!s_radio_task) {
            s_radio_task_run = true;
            if (xTaskCreate(charm_radio_supervisor_task, "charm_radio", 4096,
                            NULL, 4, &s_radio_task) != pdPASS) {
                s_radio_task = NULL;
                s_radio_task_run = false;
                ESP_LOGW(TAG, "charm_radio task create failed; using poll_buttons fallback");
            }
        }

#if CONFIG_CHARM_GNSS_ENABLED
        if (charm_gnss_uart2_transport_init(&s_gnss_tr, CONFIG_CHARM_GNSS_BAUD_INIT) == ESP_OK &&
            charm_gnss_init(&s_gnss, exp, exp2, &s_gnss_tr) == ESP_OK) {
#if CONFIG_CHARM_GNSS_AUTO_START
            (void)charm_gnss_power_on(&s_gnss,
                                      (uint8_t)CONFIG_CHARM_GNSS_CONSTELLATION_MASK,
                                      (uint32_t)CONFIG_CHARM_GNSS_BAUD_FAST);
#endif
        }
#endif
    }

    s_runtime.radio = &s_radio;
    s_runtime.auth = &s_auth;
    s_runtime.queue = &s_queue;
    s_runtime.cam = NULL; /* Registered via camera_register() */
    s_runtime.gnss = &s_gnss;
    s_runtime.now_ms = charm_esp_now_ms;
    s_runtime.auth_lock = charm_runtime_auth_lock;
    s_runtime.auth_unlock = charm_runtime_auth_unlock;
    s_runtime.request_ui_sync = charm_runtime_request_ui_sync;
    s_runtime.gnss_lock = charm_runtime_gnss_lock;
    s_runtime.gnss_unlock = charm_runtime_gnss_unlock;
    return ESP_OK;
}

static bool charm_muse_safe_key(void)
{
    return muse_gpio_safe_key(CHARM_GPIO_BTN_POWER_N, false);
}

static esp_err_t charm_muse_audio_init(esp_codec_dev_handle_t *spk,
                                       esp_codec_dev_handle_t *mic)
{
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    return charm_audio_muse_codec_init(audio, spk, mic);
}

static void charm_muse_audio_power(bool on)
{
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    if (audio && audio->initialized) {
        (void)charm_audio_set_amp_enabled(audio, on);
    }
}

static unsigned charm_muse_poll_buttons(void)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    /* Rev A.1d (P2-FW-2): Fail-closed privacy default; apply LOCK + mic mute even on U15 I2C fault. */
    charm_privacy_policy_t pol = charm_privacy_policy(CHARM_PRIVACY_LOCK);
    if (exp && exp->initialized) {
        (void)charm_privacy_poll(exp, &pol);
    }
    charm_auth_mu_lock(NULL);
    charm_auth_apply_privacy(&s_auth, pol.mode);
    charm_auth_mu_unlock(NULL);
    if (audio) {
        charm_audio_set_mic_muted(audio, !pol.mic_allowed);
    }

    int64_t now_ms = charm_esp_now_ms();
    poll_auth_sensors(now_ms);
    if ((now_ms - s_last_gnss_poll_ms) >= 200) {
        s_last_gnss_poll_ms = now_ms;
        bool wifi_up = __real_muse_wifi_connected();
        charm_board_radio_ctrl_set_wifi_state(&s_radio_ctrl, wifi_up);
        (void)charm_board_radio_ctrl_sample_duty_ms(&s_radio_ctrl);
        if (!s_radio_task && s_radio_ctrl.initialized &&
            (now_ms - s_last_radio_fallback_tick_ms) >= 1000) {
            s_last_radio_fallback_tick_ms = now_ms;
            int64_t rtc_now_ms = charm_esp_rtc_now_ms();
            if (s_radio_exec_mu) {
                xSemaphoreTake(s_radio_exec_mu, portMAX_DELAY);
            }
            (void)charm_board_radio_ctrl_tick(&s_radio_ctrl, wifi_up, rtc_now_ms);
            if (s_radio_exec_mu) {
                xSemaphoreGive(s_radio_exec_mu);
            }
        }
        charm_runtime_gnss_lock();
        if (s_gnss.initialized) {
            /* Sample LTE RF activity INSIDE s_gnss_mu so charm_radio's pre_power_on() (which
             * publishes state=POWERING_ON / !rf_quiesced before taking s_gnss_mu) cannot race U31. */
            bool lte_active = charm_cellular_is_rf_tx_active(&s_cellular);
            (void)charm_gnss_sync_rf_switch(&s_gnss, lte_active);
            if (s_gnss.powered) {
                (void)charm_gnss_poll(&s_gnss, 0u, now_ms);
            }
        }
        charm_runtime_gnss_unlock();
    }
    if ((now_ms - s_last_thermal_poll_ms) >= 5000 && exp2 && exp2->initialized) {
        s_last_thermal_poll_ms = now_ms;
        const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
        int16_t temp_c_x10 = 0;
        bool inh = ((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CHG_CE) != 0u);
        if (i2c && charm_imu_read_temp_c_x10(i2c, &temp_c_x10) == ESP_OK) {
            (void)charm_power_update_chg_thermal_inhibit(exp2, temp_c_x10, &inh);
        } else {
            /* Fail-safe: U10 temperature read fault inhibits charging (CHG_CE = 1). */
            (void)charm_power_update_chg_thermal_inhibit(exp2, CHARM_CHG_THERMAL_INHIBIT_C_X10, &inh);
        }
    }

    (void)muse_gpio_button_poll(&s_btn_exp_int);

    unsigned talk_edges = 0;
    unsigned snap_edges = 0;
    uint16_t pressed_edges = 0;
    uint16_t released_edges = 0;
    if (exp2 && exp2->initialized &&
        charm_exp_buttons_poll(exp2, &s_exp2_btn_db,
                               CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                               &pressed_edges, &released_edges) == ESP_OK) {
        if (pressed_edges & CHARM_EXP2_SW1_TALK_N) {
            talk_edges |= MUSE_BTN_TALK_PRESS;
        }
        if (released_edges & CHARM_EXP2_SW1_TALK_N) {
            talk_edges |= MUSE_BTN_TALK_RELEASE;
        }
        if (pressed_edges & CHARM_EXP2_SW2_SNAP_N) {
            snap_edges |= MUSE_BTN_TALK_PRESS;
        }
        if (released_edges & CHARM_EXP2_SW2_SNAP_N) {
            snap_edges |= MUSE_BTN_TALK_RELEASE;
        }
    }

    unsigned pwr_edges = muse_gpio_button_poll(&s_btn_power);

    charm_auth_mu_lock(NULL);
    bool auth_locked = s_auth.initialized && charm_auth_is_locked(&s_auth);
    charm_auth_mu_unlock(NULL);
    if (auth_locked && ((talk_edges & MUSE_BTN_TALK_PRESS) || (snap_edges & MUSE_BTN_TALK_PRESS))) {
        (void)muse_ui_run_in_lvgl(charm_lvgl_lock_sync, "btn");
    }

    unsigned out = 0;
    if (!auth_locked && pol.talk_allowed) {
        out |= talk_edges;
    }
    if (!auth_locked && pol.snap_allowed) {
        if (snap_edges & MUSE_BTN_TALK_PRESS) {
            out |= MUSE_BTN_AUX_PRESS;
        }
        if (snap_edges & MUSE_BTN_TALK_RELEASE) {
            out |= MUSE_BTN_AUX_RELEASE;
        }
    }
    if (pwr_edges & MUSE_BTN_TALK_PRESS) {
        out |= MUSE_BTN_POWER_PRESS;
    }
    if (pwr_edges & MUSE_BTN_TALK_RELEASE) {
        out |= MUSE_BTN_POWER_RELEASE;
    }
    return out;
}

static void charm_muse_wait_buttons(int timeout_ms)
{
    int capped_ms = charm_exp_buttons_wait_timeout_ms(&s_exp2_btn_db, timeout_ms);
    muse_gpio_button_t *const lines[] = {&s_btn_exp_int, &s_btn_power};
    muse_gpio_buttons_wait(lines, 2, capped_ms);
}

static esp_err_t charm_muse_read_power(muse_power_t *out)
{
    if (!out) {
        return ESP_ERR_INVALID_ARG;
    }
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    charm_power_status_t st = {0};
    esp_err_t err = charm_power_sample_status2(exp, exp2, i2c, &st);
    if (err != ESP_OK) {
        return err;
    }
    out->usb = st.usb_vbus_present || st.chg_active;
    out->battery_mv = (int)st.vcell_mv;
    out->battery_pct = (int)st.soc_pct;
    out->charging = st.chg_active;
    out->charge_done = st.chg_done_or_suspended && st.soc_pct >= 98u;
    return ESP_OK;
}

static void charm_muse_buzz(int ms, int pct)
{
    (void)pct;
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    if (!i2c) {
        return;
    }
    if (ms <= 0) {
        (void)charm_haptics_standby(i2c);
    } else {
        (void)charm_haptics_play_effect(i2c, 1u);
    }
}

static esp_err_t charm_muse_power_off(void)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    /* NEW-FW-03c / P1-1: Stop radio supervisor cleanly, flush pending LTE duty buckets into RTC RAM
     * and RTC_NOINIT backup, then gracefully power off LTE modem, GNSS, AMOLED, and sleep eMMC (CMD5). */
    s_radio_task_run = false;
    if (s_radio_exec_mu) {
        xSemaphoreTake(s_radio_exec_mu, portMAX_DELAY);
    }
    (void)charm_board_radio_ctrl_sample_duty_ms(&s_radio_ctrl);
    if (s_cellular.initialized && s_cellular.state != CHARM_MODEM_STATE_OFF) {
        (void)charm_cellular_power_off(&s_cellular);
    }
    if (s_radio_exec_mu) {
        xSemaphoreGive(s_radio_exec_mu);
    }
    charm_runtime_gnss_lock();
    if (s_gnss.initialized && s_gnss.powered) {
        (void)charm_gnss_power_off(&s_gnss);
    }
    charm_runtime_gnss_unlock();
    charm_display_safe_off();
    (void)charm_emmc_sleep_and_unmount();
    /* NEW-FW-03a / P1-FW-1: Refresh live U10 temperature -> U26 P1.1 CHG_CE right before sleep entry,
     * and keep a 45 s periodic RTC wake whenever USB VBUS (U5 PGOOD# on U26 P0.7) is present, unreadable,
     * or pre-sleep thermal prepare returned an error. */
    charm_power_status_t sleep_st = {0};
    bool vbus = false;
    bool vbus_valid = false;
    if (charm_power_sample_status2(exp, exp2, i2c, &sleep_st) == ESP_OK) {
        vbus = sleep_st.usb_vbus_present;
        vbus_valid = sleep_st.usb_vbus_valid;
    } else if (board_charm_read_usb_vbus(&vbus) == ESP_OK) {
        vbus_valid = true;
    }
    esp_err_t prep_err = charm_power_prepare_deep_sleep2(exp, exp2, i2c, false, false);
    uint32_t wake_s = charm_power_sleep_wake_sec_checked(0u, vbus, vbus_valid, prep_err == ESP_OK);
    return charm_power_enter_deep_sleep(wake_s, false);
}

static const muse_board_t s_charm_board = {
    .name = "Charm v6",
    .width = CHARM_OLED_H_RES,
    .height = CHARM_OLED_V_RES,
    .round = false,
    .no_ring = true,
    .touch = true,
    .touch_talk = true,
    .diagonal_in = 1.78f,
    .panel_w_mm = 28.70,
    .talk_button = "TALK",
    .aux_button = "SNAP",
    .power_button = "POWER",
    .frame_ms = 40,
    .frame_x_align = 4,
    .init = charm_muse_init,
    .safe_key = charm_muse_safe_key,
    .display_start = charm_display_start,
    .display_lock = charm_display_lock,
    .display_unlock = charm_display_unlock,
    .set_brightness = charm_display_set_brightness,
    .safe_display_off = charm_display_safe_off,
    .panel_sleep = charm_display_panel_sleep,
    .display_pause = charm_display_pause,
    .draw_frame = muse_lcd_bands_frame,
    .draw_windows = muse_lcd_bands_windows,
    .panel_writes = muse_lcd_bands_writes,
    .panel_stack_free = muse_lcd_bands_stack_free,
    .audio_init = charm_muse_audio_init,
    .set_mic_gain = charm_audio_muse_set_mic_gain,
    .audio_power = charm_muse_audio_power,
    .mic_slot = 0,
    .i2s_ready_at_init = true,
    .poll_buttons = charm_muse_poll_buttons,
    .wait_buttons = charm_muse_wait_buttons,
    .read_power = charm_muse_read_power,
    .charged = MUSE_CHARGED_DONE,
    .power_off = charm_muse_power_off,
    .battery_shutdown_mv = CHARM_BATTERY_SHUTDOWN_MV,
    .buzz = charm_muse_buzz,
};

const muse_board_t *__wrap_muse_board_get(void)
{
    return &s_charm_board;
}
#endif
