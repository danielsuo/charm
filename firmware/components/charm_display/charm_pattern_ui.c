/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_pattern_ui.h"

#include <stdio.h>
#include <string.h>

#if defined(ESP_PLATFORM)
static void update_visuals(charm_pattern_ui_t *ui, bool error_tint)
{
    uint32_t dot_col = error_tint ? 0xFF5252u : 0x64B5F6u;
    uint32_t idle_col = 0x556070u;

    for (size_t i = 0; i < CHARM_PATTERN_NODES; i++) {
        bool active = (ui->stroke.used_mask & (uint16_t)(1u << i)) != 0u;
        lv_obj_set_style_bg_color(ui->dots[i], lv_color_hex(active ? dot_col : idle_col), 0);
        lv_obj_set_style_border_color(ui->dots[i], lv_color_hex(active ? dot_col : 0x8A94A6u), 0);
    }

    for (size_t i = 0; i < CHARM_PATTERN_MAX_LEN; i++) {
        lv_obj_add_flag(ui->lines[i], LV_OBJ_FLAG_HIDDEN);
    }

    for (size_t i = 0; i + 1u < ui->stroke.len && i < CHARM_PATTERN_MAX_LEN; i++) {
        uint8_t a = ui->stroke.nodes[i];
        uint8_t b = ui->stroke.nodes[i + 1u];
        ui->line_pts[i][0].x = (lv_value_precise_t)ui->geom.node_x[a];
        ui->line_pts[i][0].y = (lv_value_precise_t)ui->geom.node_y[a];
        ui->line_pts[i][1].x = (lv_value_precise_t)ui->geom.node_x[b];
        ui->line_pts[i][1].y = (lv_value_precise_t)ui->geom.node_y[b];
        lv_line_set_points(ui->lines[i], ui->line_pts[i], 2);
        lv_obj_set_style_line_color(ui->lines[i], lv_color_hex(dot_col), 0);
        lv_obj_clear_flag(ui->lines[i], LV_OBJ_FLAG_HIDDEN);
    }

    if (ui->stroke.down && ui->stroke.len > 0u && ui->stroke.len <= CHARM_PATTERN_MAX_LEN) {
        size_t idx = ui->stroke.len - 1u;
        uint8_t last = ui->stroke.nodes[idx];
        ui->line_pts[idx][0].x = (lv_value_precise_t)ui->geom.node_x[last];
        ui->line_pts[idx][0].y = (lv_value_precise_t)ui->geom.node_y[last];
        ui->line_pts[idx][1].x = (lv_value_precise_t)ui->stroke.cur_x;
        ui->line_pts[idx][1].y = (lv_value_precise_t)ui->stroke.cur_y;
        lv_line_set_points(ui->lines[idx], ui->line_pts[idx], 2);
        lv_obj_set_style_line_color(ui->lines[idx], lv_color_hex(0x90CAF9u), 0);
        lv_obj_clear_flag(ui->lines[idx], LV_OBJ_FLAG_HIDDEN);
    }
}

void charm_pattern_ui_refresh(charm_pattern_ui_t *ui)
{
    if (!ui || !ui->root || !ui->auth) {
        return;
    }
    int64_t now = ui->now_ms ? ui->now_ms() : 0;
    int64_t wait_ms = charm_pattern_wait_left_ms(&ui->auth->pattern, now);
    if (ui->mode == CHARM_PATTERN_UI_ENROLL) {
        lv_label_set_text(ui->title_lbl,
                          ui->enroll_confirm ? "Confirm Pattern" : "Set Unlock Pattern");
        lv_label_set_text(ui->sub_lbl,
                          ui->enroll_confirm ? "Draw same pattern again"
                                             : "Connect at least 4 dots");
    } else if (wait_ms > 0) {
        int secs = (int)((wait_ms + 999) / 1000);
        char msg[48];
        snprintf(msg, sizeof(msg), "Try again in %d s", secs);
        lv_label_set_text(ui->title_lbl, "Locked");
        lv_label_set_text(ui->sub_lbl, msg);
    } else {
        lv_label_set_text(ui->title_lbl, "Draw Pattern");
        lv_label_set_text(ui->sub_lbl,
                          ui->auth->ble.nearby ? "Phone nearby" : "Swipe 4+ dots to unlock");
    }
}

static void handle_stroke_done(charm_pattern_ui_t *ui, const uint8_t *nodes, size_t len)
{
    int64_t now = ui->now_ms ? ui->now_ms() : 0;
    if (len < CHARM_PATTERN_MIN_LEN) {
        if (len > 0u) {
            lv_label_set_text(ui->sub_lbl, "Connect at least 4 dots");
            update_visuals(ui, true);
        } else {
            update_visuals(ui, false);
        }
        return;
    }

    if (ui->mode == CHARM_PATTERN_UI_ENROLL) {
        if (!ui->enroll_confirm) {
            memcpy(ui->enroll_first, nodes, len);
            ui->enroll_first_len = (uint8_t)len;
            ui->enroll_confirm = true;
            memset(&ui->stroke, 0, sizeof(ui->stroke));
            update_visuals(ui, false);
            charm_pattern_ui_refresh(ui);
            return;
        }
        if (len != ui->enroll_first_len || memcmp(ui->enroll_first, nodes, len) != 0) {
            ui->enroll_confirm = false;
            ui->enroll_first_len = 0u;
            lv_label_set_text(ui->sub_lbl, "Patterns did not match");
            update_visuals(ui, true);
            return;
        }
        uint8_t salt[CHARM_PATTERN_SALT_LEN] = {0};
        if (!charm_pattern_nvs_salt(salt) ||
            !charm_pattern_set(&ui->auth->pattern, nodes, len, salt, ui->auth->sha256_fn) ||
            !charm_pattern_nvs_save(&ui->auth->pattern.rec)) {
            memset(salt, 0, sizeof(salt));
            lv_label_set_text(ui->sub_lbl, "Cannot save pattern");
            update_visuals(ui, true);
            return;
        }
        memset(salt, 0, sizeof(salt));
        ui->auth->pattern.dirty = false;
        update_visuals(ui, false);
        if (ui->on_done) {
            ui->on_done(true, ui->ctx);
        }
        return;
    }

    charm_pattern_result_t res = charm_auth_try_pattern(ui->auth, nodes, len, now);
    if (ui->auth->pattern.dirty && charm_pattern_nvs_save(&ui->auth->pattern.rec)) {
        ui->auth->pattern.dirty = false;
    }
    if (res == CHARM_PATTERN_RIGHT) {
        update_visuals(ui, false);
        if (ui->on_done) {
            ui->on_done(true, ui->ctx);
        }
        return;
    }
    update_visuals(ui, true);
    if (res == CHARM_PATTERN_WAIT || res == CHARM_PATTERN_WAITING) {
        charm_pattern_ui_refresh(ui);
    } else {
        lv_label_set_text(ui->sub_lbl, "Wrong pattern");
    }
}

static void root_touch_cb(lv_event_t *e)
{
    charm_pattern_ui_t *ui = (charm_pattern_ui_t *)lv_event_get_user_data(e);
    lv_indev_t *indev = lv_indev_active();
    if (!ui || !indev) {
        return;
    }
    lv_point_t pt;
    lv_indev_get_point(indev, &pt);
    lv_event_code_t code = lv_event_get_code(e);

    if (code == LV_EVENT_PRESSED) {
        charm_pattern_stroke_down(&ui->stroke, &ui->geom, pt.x, pt.y);
        update_visuals(ui, false);
    } else if (code == LV_EVENT_PRESSING) {
        charm_pattern_stroke_move(&ui->stroke, &ui->geom, pt.x, pt.y);
        update_visuals(ui, false);
    } else if (code == LV_EVENT_RELEASED || code == LV_EVENT_PRESS_LOST) {
        uint8_t seq[CHARM_PATTERN_MAX_LEN] = {0};
        size_t len = charm_pattern_stroke_up(&ui->stroke, seq);
        handle_stroke_done(ui, seq, len);
        memset(seq, 0, sizeof(seq));
    }
}

static void pin_btn_cb(lv_event_t *e)
{
    charm_pattern_ui_t *ui = (charm_pattern_ui_t *)lv_event_get_user_data(e);
    if (ui && ui->on_pin_fallback) {
        ui->on_pin_fallback(ui->ctx);
    }
}

lv_obj_t *charm_pattern_ui_create(charm_pattern_ui_t *ui,
                                  lv_obj_t *parent,
                                  charm_auth_t *auth,
                                  charm_pattern_ui_mode_t mode,
                                  int64_t (*now_ms_fn)(void),
                                  charm_pattern_ui_cb_t on_done,
                                  charm_pattern_ui_pin_cb_t on_pin_fallback,
                                  void *ctx)
{
    if (!ui || !parent || !auth) {
        return NULL;
    }
    memset(ui, 0, sizeof(*ui));
    ui->auth = auth;
    ui->mode = mode;
    ui->now_ms = now_ms_fn;
    ui->on_done = on_done;
    ui->on_pin_fallback = on_pin_fallback;
    ui->ctx = ctx;

    int32_t w = lv_obj_get_width(parent);
    int32_t h = lv_obj_get_height(parent);
    if (w <= 0) {
        w = CHARM_OLED_H_RES;
    }
    if (h <= 0) {
        h = CHARM_OLED_V_RES;
    }
    charm_pattern_geom_init(&ui->geom, (int)w, (int)h);

    ui->root = lv_obj_create(parent);
    lv_obj_set_size(ui->root, w, h);
    lv_obj_set_style_bg_color(ui->root, lv_color_hex(0x0B0E14u), 0);
    lv_obj_set_style_bg_opa(ui->root, LV_OPA_COVER, 0);
    lv_obj_set_style_border_width(ui->root, 0, 0);
    lv_obj_set_style_pad_all(ui->root, 0, 0);
    lv_obj_clear_flag(ui->root, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_remove_flag(ui->root, LV_OBJ_FLAG_GESTURE_BUBBLE);
    lv_obj_add_flag(ui->root, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_add_event_cb(ui->root, root_touch_cb, LV_EVENT_PRESSED, ui);
    lv_obj_add_event_cb(ui->root, root_touch_cb, LV_EVENT_PRESSING, ui);
    lv_obj_add_event_cb(ui->root, root_touch_cb, LV_EVENT_RELEASED, ui);
    lv_obj_add_event_cb(ui->root, root_touch_cb, LV_EVENT_PRESS_LOST, ui);

    ui->title_lbl = lv_label_create(ui->root);
    lv_obj_set_style_text_color(ui->title_lbl, lv_color_hex(0xFFFFFFu), 0);
    lv_obj_align(ui->title_lbl, LV_ALIGN_TOP_MID, 0, 24);

    ui->sub_lbl = lv_label_create(ui->root);
    lv_obj_set_style_text_color(ui->sub_lbl, lv_color_hex(0x9BA7B4u), 0);
    lv_obj_align(ui->sub_lbl, LV_ALIGN_TOP_MID, 0, 56);

    for (size_t i = 0; i < CHARM_PATTERN_MAX_LEN; i++) {
        ui->lines[i] = lv_line_create(ui->root);
        lv_obj_set_style_line_width(ui->lines[i], 6, 0);
        lv_obj_set_style_line_rounded(ui->lines[i], true, 0);
        lv_obj_add_flag(ui->lines[i], LV_OBJ_FLAG_HIDDEN);
        lv_obj_clear_flag(ui->lines[i], LV_OBJ_FLAG_CLICKABLE);
    }

    int32_t dot_d = (int32_t)(ui->geom.dot_r * 2.0f);
    for (size_t i = 0; i < CHARM_PATTERN_NODES; i++) {
        ui->dots[i] = lv_obj_create(ui->root);
        lv_obj_set_size(ui->dots[i], dot_d, dot_d);
        lv_obj_set_pos(ui->dots[i],
                       (int32_t)(ui->geom.node_x[i] - ui->geom.dot_r),
                       (int32_t)(ui->geom.node_y[i] - ui->geom.dot_r));
        lv_obj_set_style_radius(ui->dots[i], LV_RADIUS_CIRCLE, 0);
        lv_obj_set_style_border_width(ui->dots[i], 2, 0);
        lv_obj_clear_flag(ui->dots[i], LV_OBJ_FLAG_CLICKABLE);
        lv_obj_clear_flag(ui->dots[i], LV_OBJ_FLAG_SCROLLABLE);
    }

    if (on_pin_fallback && auth->pass.rec.on) {
        ui->pin_btn = lv_button_create(ui->root);
        lv_obj_align(ui->pin_btn, LV_ALIGN_BOTTOM_MID, 0, -24);
        lv_obj_add_event_cb(ui->pin_btn, pin_btn_cb, LV_EVENT_CLICKED, ui);
        lv_obj_t *lbl = lv_label_create(ui->pin_btn);
        lv_label_set_text(lbl, "Use PIN");
    }

    update_visuals(ui, false);
    charm_pattern_ui_refresh(ui);
    return ui->root;
}

void charm_pattern_ui_destroy(charm_pattern_ui_t *ui)
{
    if (!ui) {
        return;
    }
    if (ui->root) {
        lv_obj_delete(ui->root);
    }
    memset(ui, 0, sizeof(*ui));
}
#endif
