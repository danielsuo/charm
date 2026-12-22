/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared runtime handle bridge between charm_board_muse.c and
 * product_control_extension.inc (compiled inside noise_control.cpp).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "audio_charm.h"
#include "charm_cellular.h"
#include "power_policy.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef int64_t (*charm_now_ms_fn_t)(void);
typedef void (*charm_void_fn_t)(void);
typedef int64_t (*charm_ctx_now_ms_fn_t)(void *ctx);
typedef void (*charm_ctx_lock_fn_t)(void *ctx);

typedef struct charm_product_runtime {
    void *radio;
    void *auth;
    void *queue;
    void *cam;
    void *gnss;
    charm_now_ms_fn_t now_ms;
    charm_void_fn_t auth_lock;
    charm_void_fn_t auth_unlock;
    charm_void_fn_t request_ui_sync;
    charm_void_fn_t gnss_lock;
    charm_void_fn_t gnss_unlock;
} charm_product_runtime_t;

/* Maximum staleness of cached I2C battery/thermal safety snapshot used by non-blocking
 * lwIP PPP TX admission (refreshed every 500 ms by supervisor task, 1000 ms fallback). */
#define CHARM_RADIO_SAFETY_CACHE_MAX_AGE_MS 2500

/* Production radio hysteresis + F3 LTE duty controller (shared by ESP_PLATFORM runtime and host tests).
 * Lock discipline: radio_lock and duty_lock are leaf locks, never nested and never held across AT I/O. */
typedef struct charm_board_radio_ctrl {
    charm_radio_hysteresis_t *radio;
    charm_cellular_t *cell;
    charm_lte_duty_t *duty;
    charm_lte_duty_t *duty_noinit;
    const charm_i2c_ops_t *i2c;
    const charm_audio_t *audio;
    charm_ctx_now_ms_fn_t rtc_now_ms;
    void *rtc_now_ms_ctx;
    charm_ctx_lock_fn_t radio_lock;
    charm_ctx_lock_fn_t radio_unlock;
    void *radio_lock_ctx;
    charm_ctx_lock_fn_t duty_lock;
    charm_ctx_lock_fn_t duty_unlock;
    void *duty_lock_ctx;
    bool wifi_connected_shadow;
    uint16_t cached_vcell_mv;
    int16_t cached_temp_c_x10;
    int64_t cached_safety_ms;
    bool cached_under_load;
    bool cached_safety_valid;
    int64_t last_tick_ms;
    bool has_ticked;
    bool initialized;
} charm_board_radio_ctrl_t;

const charm_product_runtime_t *charm_product_runtime_get(void);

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
                                 void *duty_lock_ctx);
void charm_board_radio_ctrl_set_wifi_state(charm_board_radio_ctrl_t *ctrl, bool wifi_up);
bool charm_board_radio_ctrl_wifi_connected(charm_board_radio_ctrl_t *ctrl);
uint32_t charm_board_radio_ctrl_sample_duty_ms(charm_board_radio_ctrl_t *ctrl);
bool charm_board_radio_ctrl_lte_tx_allowed(void *ctx);
bool charm_board_radio_ctrl_tx_reserve(void *ctx, int64_t start_ms,
                                       uint32_t add_ms, int64_t now_ms);
void charm_board_radio_ctrl_tx_flush(void *ctx);
charm_radio_state_t charm_board_radio_ctrl_tick(charm_board_radio_ctrl_t *ctrl,
                                                bool wifi_up,
                                                int64_t now_ms);

#ifdef __cplusplus
}
#endif
