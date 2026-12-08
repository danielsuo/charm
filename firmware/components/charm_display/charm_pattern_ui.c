/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_pattern_ui.h"

#include <stdio.h>
#include <string.h>

#if defined(ESP_PLATFORM)
static void charm_secure_zero(void *ptr, size_t len)
{
    volatile unsigned char *p = (volatile unsigned char *)ptr;
    while (len-- > 0u) {
        *p++ = 0u;
    }
}

static void ui_auth_lock(const charm_pattern_ui_t *ui)
{
    if (ui && ui->lock_fn) {
        ui->lock_fn(ui->lock_ctx);
    }
}

static void ui_auth_unlock(const charm_pattern_ui_t *ui)
{
    if (ui && ui->unlock_fn) {
        ui->unlock_fn(ui->lock_ctx);
    }
}

static void update_pin_dots_label(charm_pattern_ui_t *ui)
{
    if (!ui->pin_dots_lbl) {
        return;
    }
    char disp[MUSE_PASS_DIGITS * 2 + 1] = {0};
    size_t pos = 0u;
    for (uint8_t i = 0u; i < MUSE_PASS_DIGITS; i++) {
        if (i > 0u) {
            disp[pos++] = ' ';
        }
        disp[pos++] = (i < ui->pin_len) ? '*' : '_';
    }
    disp[pos] = '\0';
    lv_label_set_text(ui->pin_dots_lbl, disp);
}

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
        lv_obj_remove_flag(ui->lines[i], LV_OBJ_FLAG_HIDDEN);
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
        lv_obj_remove_flag(ui->lines[idx], LV_OBJ_FLAG_HIDDEN);
    }
}

void charm_pattern_ui_reset_stroke(charm_pattern_ui_t *ui)
{
    if (!ui) {
        return;
    }
    charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
    charm_secure_zero(ui->pin_buf, sizeof(ui->pin_buf));
    ui->pin_len = 0u;
    if (ui->root) {
        update_visuals(ui, false);
        update_pin_dots_label(ui);
    }
}

void charm_pattern_ui_set_pin_mode(charm_pattern_ui_t *ui, bool pin_mode)
{
    if (!ui || !ui->root) {
        return;
    }
    ui->pin_mode = pin_mode;
    charm_pattern_ui_reset_stroke(ui);

    bool show_pin = ui->pin_mode;
    for (size_t i = 0; i < CHARM_PATTERN_NODES; i++) {
        if (show_pin) {
            lv_obj_add_flag(ui->dots[i], LV_OBJ_FLAG_HIDDEN);
        } else {
            lv_obj_remove_flag(ui->dots[i], LV_OBJ_FLAG_HIDDEN);
        }
    }
    if (show_pin) {
        for (size_t i = 0; i < CHARM_PATTERN_MAX_LEN; i++) {
            lv_obj_add_flag(ui->lines[i], LV_OBJ_FLAG_HIDDEN);
        }
    }
    if (ui->pin_btn) {
        if (show_pin) {
            lv_obj_add_flag(ui->pin_btn, LV_OBJ_FLAG_HIDDEN);
        } else {
            bool pin_on = false;
            ui_auth_lock(ui);
            pin_on = (ui->auth && ui->auth->pass.rec.on != 0u);
            ui_auth_unlock(ui);
            if (pin_on) {
                lv_obj_remove_flag(ui->pin_btn, LV_OBJ_FLAG_HIDDEN);
            } else {
                lv_obj_add_flag(ui->pin_btn, LV_OBJ_FLAG_HIDDEN);
            }
        }
    }
    if (ui->pin_dots_lbl) {
        if (show_pin) {
            lv_obj_remove_flag(ui->pin_dots_lbl, LV_OBJ_FLAG_HIDDEN);
        } else {
            lv_obj_add_flag(ui->pin_dots_lbl, LV_OBJ_FLAG_HIDDEN);
        }
    }
    if (ui->pin_pad) {
        if (show_pin) {
            lv_obj_remove_flag(ui->pin_pad, LV_OBJ_FLAG_HIDDEN);
        } else {
            lv_obj_add_flag(ui->pin_pad, LV_OBJ_FLAG_HIDDEN);
        }
    }
    charm_pattern_ui_refresh(ui);
}

void charm_pattern_ui_refresh(charm_pattern_ui_t *ui)
{
    if (!ui || !ui->root || !ui->auth) {
        return;
    }
    int64_t now = ui->now_ms ? ui->now_ms() : 0;
    bool nearby = false;
    bool pattern_on = false;
    bool pin_on = false;
    int64_t wait_ms = 0;

    ui_auth_lock(ui);
    nearby = ui->auth->ble.nearby;
    pattern_on = (ui->auth->pattern.rec.on != 0u);
    pin_on = (ui->auth->pass.rec.on != 0u);
    wait_ms = ui->pin_mode ? muse_pass_wait_left_ms(&ui->auth->pass, now)
                           : charm_pattern_wait_left_ms(&ui->auth->pattern, now);
    ui_auth_unlock(ui);

    if (ui->mode == CHARM_PATTERN_UI_UNLOCK && !pattern_on && pin_on && !ui->pin_mode) {
        charm_pattern_ui_set_pin_mode(ui, true);
        return;
    }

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
    } else if (ui->pin_mode) {
        lv_label_set_text(ui->title_lbl, "Enter PIN");
        lv_label_set_text(ui->sub_lbl, nearby ? "Phone nearby" : "Enter 4-digit PIN");
    } else {
        lv_label_set_text(ui->title_lbl, "Draw Pattern");
        lv_label_set_text(ui->sub_lbl,
                          nearby ? "Phone nearby" : "Swipe 4+ dots to unlock");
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
            charm_pattern_ui_reset_stroke(ui);
            charm_pattern_ui_refresh(ui);
            return;
        }
        if (len != ui->enroll_first_len || memcmp(ui->enroll_first, nodes, len) != 0) {
            ui->enroll_confirm = false;
            ui->enroll_first_len = 0u;
            charm_secure_zero(ui->enroll_first, sizeof(ui->enroll_first));
            charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
            lv_label_set_text(ui->sub_lbl, "Patterns did not match");
            update_visuals(ui, true);
            return;
        }
        charm_secure_zero(ui->enroll_first, sizeof(ui->enroll_first));
        ui->enroll_first_len = 0u;
        ui->enroll_confirm = false;

        uint8_t salt[CHARM_PATTERN_SALT_LEN] = {0};
        if (!charm_pattern_nvs_salt(salt)) {
            charm_secure_zero(salt, sizeof(salt));
            charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
            lv_label_set_text(ui->sub_lbl, "Cannot save pattern");
            update_visuals(ui, true);
            return;
        }
        charm_pattern_rec_t rec_copy = {0};
        bool ok = false;
        ui_auth_lock(ui);
        ok = charm_pattern_set(&ui->auth->pattern, nodes, len, salt, ui->auth->sha256_fn);
        if (ok) {
            rec_copy = ui->auth->pattern.rec;
        }
        ui_auth_unlock(ui);
        charm_secure_zero(salt, sizeof(salt));

        if (!ok || !charm_pattern_nvs_save(&rec_copy)) {
            charm_secure_zero(&rec_copy, sizeof(rec_copy));
            charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
            lv_label_set_text(ui->sub_lbl, "Cannot save pattern");
            update_visuals(ui, true);
            return;
        }
        charm_secure_zero(&rec_copy, sizeof(rec_copy));
        ui_auth_lock(ui);
        ui->auth->pattern.dirty = false;
        ui_auth_unlock(ui);

        charm_pattern_ui_reset_stroke(ui);
        if (ui->on_done) {
            ui->on_done(true, ui->ctx);
        }
        return;
    }

    charm_pattern_rec_t rec_copy = {0};
    bool need_save = false;
    ui_auth_lock(ui);
    charm_pattern_result_t res = charm_auth_try_pattern(ui->auth, nodes, len, now);
    if (ui->auth->pattern.dirty) {
        rec_copy = ui->auth->pattern.rec;
        need_save = true;
    }
    ui_auth_unlock(ui);

    if (need_save && charm_pattern_nvs_save(&rec_copy)) {
        ui_auth_lock(ui);
        ui->auth->pattern.dirty = false;
        ui_auth_unlock(ui);
    }
    charm_secure_zero(&rec_copy, sizeof(rec_copy));

    if (res == CHARM_PATTERN_RIGHT) {
        charm_pattern_ui_reset_stroke(ui);
        if (ui->on_done) {
            ui->on_done(true, ui->ctx);
        }
        return;
    }
    charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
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
    if (!ui || ui->pin_mode) {
        return;
    }
    lv_indev_t *indev = lv_indev_active();
    if (!indev) {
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
        charm_secure_zero(seq, sizeof(seq));
    }
}

static void pin_btn_cb(lv_event_t *e)
{
    charm_pattern_ui_t *ui = (charm_pattern_ui_t *)lv_event_get_user_data(e);
    if (!ui) {
        return;
    }
    charm_pattern_ui_reset_stroke(ui);
    if (ui->on_pin_fallback) {
        ui->on_pin_fallback(ui->ctx);
    } else {
        charm_pattern_ui_set_pin_mode(ui, true);
    }
}

static void pin_pad_cb(lv_event_t *e)
{
    charm_pattern_ui_t *ui = (charm_pattern_ui_t *)lv_event_get_user_data(e);
    lv_obj_t *pad = (lv_obj_t *)lv_event_get_target(e);
    if (!ui || !pad || !ui->auth) {
        return;
    }
    uint32_t id = lv_buttonmatrix_get_selected_button(pad);
    const char *txt = lv_buttonmatrix_get_button_text(pad, id);
    if (!txt) {
        return;
    }
    if (strcmp(txt, "Pattern") == 0) {
        bool pattern_on = false;
        ui_auth_lock(ui);
        pattern_on = (ui->auth->pattern.rec.on != 0u);
        ui_auth_unlock(ui);
        if (pattern_on) {
            charm_pattern_ui_set_pin_mode(ui, false);
        }
        return;
    }
    if (strcmp(txt, "Del") == 0) {
        if (ui->pin_len > 0u) {
            ui->pin_buf[--ui->pin_len] = '\0';
            update_pin_dots_label(ui);
        }
        return;
    }
    if (txt[0] >= '0' && txt[0] <= '9' && txt[1] == '\0' && ui->pin_len < MUSE_PASS_DIGITS) {
        ui->pin_buf[ui->pin_len++] = txt[0];
        ui->pin_buf[ui->pin_len] = '\0';
        update_pin_dots_label(ui);
        if (ui->pin_len == MUSE_PASS_DIGITS) {
            int64_t now = ui->now_ms ? ui->now_ms() : 0;
            muse_pass_rec_t pin_copy = {0};
            bool need_save = false;
            ui_auth_lock(ui);
            muse_pass_result_t res = charm_auth_try_pin(ui->auth, ui->pin_buf, now);
            if (ui->auth->pass.dirty) {
                pin_copy = ui->auth->pass.rec;
                need_save = true;
            }
            ui_auth_unlock(ui);
            charm_secure_zero(ui->pin_buf, sizeof(ui->pin_buf));
            ui->pin_len = 0u;
            update_pin_dots_label(ui);

            if (need_save && charm_pin_nvs_save(&pin_copy)) {
                ui_auth_lock(ui);
                ui->auth->pass.dirty = false;
                ui_auth_unlock(ui);
            }
            charm_secure_zero(&pin_copy, sizeof(pin_copy));

            if (res == MUSE_PASS_RIGHT) {
                if (ui->on_done) {
                    ui->on_done(true, ui->ctx);
                }
            } else if (res == MUSE_PASS_WAIT || res == MUSE_PASS_WAITING) {
                charm_pattern_ui_refresh(ui);
            } else {
                lv_label_set_text(ui->sub_lbl, "Wrong PIN");
            }
        }
    }
}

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
                                  void *lock_ctx)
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
    ui->lock_fn = lock_fn;
    ui->unlock_fn = unlock_fn;
    ui->lock_ctx = lock_ctx;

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
    lv_obj_remove_flag(ui->root, LV_OBJ_FLAG_SCROLLABLE);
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
        lv_obj_remove_flag(ui->lines[i], LV_OBJ_FLAG_CLICKABLE);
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
        lv_obj_remove_flag(ui->dots[i], LV_OBJ_FLAG_CLICKABLE);
        lv_obj_remove_flag(ui->dots[i], LV_OBJ_FLAG_SCROLLABLE);
    }

    bool pin_on = false;
    bool pattern_on = false;
    ui_auth_lock(ui);
    pin_on = (auth->pass.rec.on != 0u);
    pattern_on = (auth->pattern.rec.on != 0u);
    ui_auth_unlock(ui);

    ui->pin_btn = lv_button_create(ui->root);
    lv_obj_align(ui->pin_btn, LV_ALIGN_BOTTOM_MID, 0, -24);
    lv_obj_add_event_cb(ui->pin_btn, pin_btn_cb, LV_EVENT_CLICKED, ui);
    lv_obj_t *lbl = lv_label_create(ui->pin_btn);
    lv_label_set_text(lbl, "Use PIN");
    if (!pin_on || mode == CHARM_PATTERN_UI_ENROLL) {
        lv_obj_add_flag(ui->pin_btn, LV_OBJ_FLAG_HIDDEN);
    }

    ui->pin_dots_lbl = lv_label_create(ui->root);
    lv_obj_set_style_text_color(ui->pin_dots_lbl, lv_color_hex(0xFFFFFFu), 0);
    lv_obj_align(ui->pin_dots_lbl, LV_ALIGN_TOP_MID, 0, 96);
    lv_obj_add_flag(ui->pin_dots_lbl, LV_OBJ_FLAG_HIDDEN);
    update_pin_dots_label(ui);

    static const char *const PIN_MAP[] = {
        "1", "2", "3", "\n",
        "4", "5", "6", "\n",
        "7", "8", "9", "\n",
        "Del", "0", "Pattern", ""
    };
    ui->pin_pad = lv_buttonmatrix_create(ui->root);
    lv_buttonmatrix_set_map(ui->pin_pad, PIN_MAP);
    lv_obj_set_size(ui->pin_pad, w - 48, h - 180);
    lv_obj_align(ui->pin_pad, LV_ALIGN_BOTTOM_MID, 0, -20);
    lv_obj_add_event_cb(ui->pin_pad, pin_pad_cb, LV_EVENT_VALUE_CHANGED, ui);
    lv_obj_add_flag(ui->pin_pad, LV_OBJ_FLAG_HIDDEN);

    bool pin_only = (mode == CHARM_PATTERN_UI_UNLOCK && !pattern_on && pin_on);
    charm_pattern_ui_set_pin_mode(ui, pin_only);
    return ui->root;
}

void charm_pattern_ui_destroy(charm_pattern_ui_t *ui)
{
    if (!ui) {
        return;
    }
    charm_secure_zero(ui->enroll_first, sizeof(ui->enroll_first));
    charm_secure_zero(ui->pin_buf, sizeof(ui->pin_buf));
    charm_secure_zero(&ui->stroke, sizeof(ui->stroke));
    if (ui->root) {
        lv_obj_delete(ui->root);
    }
    charm_secure_zero(ui, sizeof(*ui));
}
#endif
