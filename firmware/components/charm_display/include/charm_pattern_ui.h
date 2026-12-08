/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * LVGL 3x3 Android-style swipe pattern lock & enrollment overlay for Charm 368x448 AMOLED.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "charm_auth.h"

#if defined(ESP_PLATFORM)
#include "lvgl.h"
#endif

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_PATTERN_UI_UNLOCK = 0,
    CHARM_PATTERN_UI_ENROLL = 1,
} charm_pattern_ui_mode_t;

typedef void (*charm_pattern_ui_cb_t)(bool success, void *ctx);
typedef void (*charm_pattern_ui_pin_cb_t)(void *ctx);
typedef void (*charm_pattern_ui_mutex_fn_t)(void *lock_ctx);

#if defined(ESP_PLATFORM)
typedef struct {
    lv_obj_t *root;
    lv_obj_t *title_lbl;
    lv_obj_t *sub_lbl;
    lv_obj_t *dots[CHARM_PATTERN_NODES];
    lv_obj_t *lines[CHARM_PATTERN_MAX_LEN];
    lv_point_precise_t line_pts[CHARM_PATTERN_MAX_LEN][2];
    lv_obj_t *pin_btn;
    lv_obj_t *pin_dots_lbl;
    lv_obj_t *pin_pad;
    charm_auth_t *auth;
    charm_pattern_geom_t geom;
    charm_pattern_stroke_t stroke;
    charm_pattern_ui_mode_t mode;
    bool pin_mode;
    char pin_buf[MUSE_PASS_DIGITS + 1];
    uint8_t pin_len;
    uint8_t enroll_first[CHARM_PATTERN_MAX_LEN];
    uint8_t enroll_first_len;
    bool enroll_confirm;
    int64_t (*now_ms)(void);
    charm_pattern_ui_cb_t on_done;
    charm_pattern_ui_pin_cb_t on_pin_fallback;
    void *ctx;
    charm_pattern_ui_mutex_fn_t lock_fn;
    charm_pattern_ui_mutex_fn_t unlock_fn;
    void *lock_ctx;
} charm_pattern_ui_t;

lv_obj_t *charm_pattern_ui_create(charm_pattern_ui_t *ui,
                                  lv_obj_t *parent,
                                  charm_auth_t *auth,
                                  charm_pattern_ui_mode_t mode,
                                  int64_t (*now_ms_fn)(void),
                                  charm_pattern_ui_cb_t on_done,
                                  charm_pattern_ui_pin_cb_t on_pin_fallback,
                                  void *ctx,
                                  charm_pattern_ui_mutex_fn_t lock_fn,
                                  charm_pattern_ui_mutex_fn_t unlock_fn,
                                  void *lock_ctx);
void charm_pattern_ui_reset_stroke(charm_pattern_ui_t *ui);
void charm_pattern_ui_set_pin_mode(charm_pattern_ui_t *ui, bool pin_mode);
void charm_pattern_ui_refresh(charm_pattern_ui_t *ui);
void charm_pattern_ui_destroy(charm_pattern_ui_t *ui);
#endif

#ifdef __cplusplus
}
#endif
