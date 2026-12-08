/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Non-forking Muse Gadget SDK PRODUCT_CONTROL_EXTENSION_IMPL for Charm v6.
 * Included inside noise_control.cpp (or host unit test harness) after
 * add_command(), string_param(), and queue_result() are defined.
 */

#include <stdlib.h>
#include <string.h>

#include "board_charm.h"
#include "charm_auth.h"
#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_gnss.h"
#include "charm_sdcard_queue.h"
#include "charm_product_runtime.h"

#if defined(ESP_PLATFORM)
extern "C" {
#include "camera.h"
}
#include "esp_timer.h"
#endif

static charm_radio_hysteresis_t *s_ctrl_radio = nullptr;
static charm_auth_t *s_ctrl_auth = nullptr;
static charm_sdcard_queue_t *s_ctrl_queue = nullptr;
static charm_camera_t *s_ctrl_cam = nullptr;
static charm_gnss_t *s_ctrl_gnss = nullptr;
static charm_now_ms_fn_t s_ctrl_now_ms = nullptr;
static charm_void_fn_t s_ctrl_auth_lock = nullptr;
static charm_void_fn_t s_ctrl_auth_unlock = nullptr;
static charm_void_fn_t s_ctrl_request_ui_sync = nullptr;
static charm_void_fn_t s_ctrl_gnss_lock = nullptr;
static charm_void_fn_t s_ctrl_gnss_unlock = nullptr;

static inline void charm_ctrl_sync_runtime(void)
{
    if (!s_ctrl_auth && !s_ctrl_radio && !s_ctrl_queue && !s_ctrl_cam && !s_ctrl_gnss) {
        const charm_product_runtime_t *rt = charm_product_runtime_get();
        if (rt) {
            s_ctrl_radio = static_cast<charm_radio_hysteresis_t *>(rt->radio);
            s_ctrl_auth = static_cast<charm_auth_t *>(rt->auth);
            s_ctrl_queue = static_cast<charm_sdcard_queue_t *>(rt->queue);
            s_ctrl_cam = static_cast<charm_camera_t *>(rt->cam);
            s_ctrl_gnss = static_cast<charm_gnss_t *>(rt->gnss);
            if (rt->now_ms) {
                s_ctrl_now_ms = rt->now_ms;
            }
            if (rt->auth_lock) {
                s_ctrl_auth_lock = rt->auth_lock;
            }
            if (rt->auth_unlock) {
                s_ctrl_auth_unlock = rt->auth_unlock;
            }
            if (rt->request_ui_sync) {
                s_ctrl_request_ui_sync = rt->request_ui_sync;
            }
            if (rt->gnss_lock) {
                s_ctrl_gnss_lock = rt->gnss_lock;
            }
            if (rt->gnss_unlock) {
                s_ctrl_gnss_unlock = rt->gnss_unlock;
            }
        }
    }
}

static inline void charm_ctrl_auth_lock(void)
{
    if (s_ctrl_auth_lock) {
        s_ctrl_auth_lock();
    }
}

static inline void charm_ctrl_auth_unlock(void)
{
    if (s_ctrl_auth_unlock) {
        s_ctrl_auth_unlock();
    }
}

static inline void charm_ctrl_gnss_lock(void)
{
    if (s_ctrl_gnss_lock) {
        s_ctrl_gnss_lock();
    }
}

static inline void charm_ctrl_gnss_unlock(void)
{
    if (s_ctrl_gnss_unlock) {
        s_ctrl_gnss_unlock();
    }
}

static inline int64_t charm_ctrl_now_ms(void)
{
    charm_ctrl_sync_runtime();
    if (s_ctrl_now_ms) {
        return s_ctrl_now_ms();
    }
#if defined(ESP_PLATFORM)
    return esp_timer_get_time() / 1000;
#else
    return 1000;
#endif
}

static inline void charm_product_control_bind(charm_radio_hysteresis_t *radio,
                                              charm_auth_t *auth,
                                              charm_sdcard_queue_t *queue,
                                              charm_camera_t *cam,
                                              charm_now_ms_fn_t now_ms_fn)
{
    s_ctrl_radio = radio;
    s_ctrl_auth = auth;
    s_ctrl_queue = queue;
    s_ctrl_cam = cam;
    s_ctrl_now_ms = now_ms_fn;
    if (!auth) {
        s_ctrl_gnss = nullptr;
        s_ctrl_gnss_lock = nullptr;
        s_ctrl_gnss_unlock = nullptr;
    }
}

static inline void charm_product_control_bind_gnss(charm_gnss_t *gnss,
                                                   charm_void_fn_t lock_fn,
                                                   charm_void_fn_t unlock_fn)
{
    s_ctrl_gnss = gnss;
    s_ctrl_gnss_lock = lock_fn;
    s_ctrl_gnss_unlock = unlock_fn;
}

static cJSON *charm_bool_param(const char *description)
{
    cJSON *param = cJSON_CreateObject();
    cJSON_AddStringToObject(param, "type", "boolean");
    if (description) {
        cJSON_AddStringToObject(param, "description", description);
    }
    return param;
}

static void charm_product_register_commands(cJSON *commands)
{
    if (!commands) {
        return;
    }
    add_command(commands, "charm.status",
                "Read Charm v6 privacy, battery, radio hysteresis, GNSS, and /sdcard eMMC queue status.",
                nullptr, nullptr);

    add_command(commands, "charm.gnss_status",
                "Read Charm v6 G1 standalone AT6558R-5N32 GNSS fix and telemetry status.",
                nullptr, nullptr);

    add_command(commands, "charm.auth_lock",
                "Immediately lock Charm v6 device and present LVGL unlock screen.",
                nullptr, nullptr);

    cJSON *locate_opt = cJSON_CreateObject();
    cJSON_AddItemToObject(locate_opt, "active",
                          charm_bool_param("Turn lost-device locate beacon on or off."));
    add_command(commands, "charm.locate",
                "Toggle lost-device audible/visual locate beacon.",
                nullptr, locate_opt);

    cJSON *wipe_req = cJSON_CreateObject();
    cJSON_AddItemToObject(wipe_req, "pin",
                          string_param("4-digit device PIN required to arm remote wipe."));
    add_command(commands, "charm.wipe",
                "Arm PIN-gated remote wipe over cellular/Wi-Fi.",
                wipe_req, nullptr);

    cJSON *photo_opt = cJSON_CreateObject();
    cJSON_AddItemToObject(photo_opt, "prompt",
                          string_param("Optional note or prompt attached to captured photo."));
    add_command(commands, "charm.photo_note",
                "Capture OV5640-FF 5MP (or OV2640 fallback) JPEG and queue or attach photo note.",
                nullptr, photo_opt);

    if (!cJSON_GetObjectItem(commands, "camera.capture")) {
        add_command(commands, "camera.capture",
                    "Capture one still JPEG frame from Charm OV5640/OV2640 camera.",
                    nullptr, nullptr);
    }
}

static bool charm_product_invoke(const char *command,
                                 cJSON *params,
                                 noise_ctrl_session_generation_t generation,
                                 const char *request_id)
{
    if (!command) {
        return false;
    }
    charm_ctrl_sync_runtime();

    if (strcmp(command, "charm.status") == 0) {
        cJSON *res = cJSON_CreateObject();
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddStringToObject(res, "board", CHARM_BOARD_NAME);
        bool locked = false;
        bool ble_nearby = false;
        bool imu_still_locked = false;
        bool pattern_enabled = false;
        bool pin_enabled = false;
        if (s_ctrl_auth) {
            charm_ctrl_auth_lock();
            locked = charm_auth_is_locked(s_ctrl_auth);
            ble_nearby = s_ctrl_auth->ble.nearby;
            imu_still_locked = s_ctrl_auth->imu.still_locked;
            pattern_enabled = (s_ctrl_auth->pattern.rec.on != 0u);
            pin_enabled = (s_ctrl_auth->pass.rec.on != 0u);
            charm_ctrl_auth_unlock();
        }
        cJSON_AddBoolToObject(res, "locked", locked);
        cJSON_AddBoolToObject(res, "ble_nearby", ble_nearby);
        cJSON_AddBoolToObject(res, "imu_still_locked", imu_still_locked);
        cJSON_AddBoolToObject(res, "pattern_enabled", pattern_enabled);
        cJSON_AddBoolToObject(res, "pin_enabled", pin_enabled);
        cJSON_AddNumberToObject(res, "queue_depth",
                                s_ctrl_queue ? (double)charm_sdcard_queue_count(s_ctrl_queue) : 0.0);
        cJSON_AddBoolToObject(res, "locate_active",
                              s_ctrl_radio ? s_ctrl_radio->locate_active : false);
        bool gnss_powered = false;
        bool gnss_fix_valid = false;
        if (s_ctrl_gnss && s_ctrl_gnss->initialized) {
            charm_ctrl_gnss_lock();
            gnss_powered = s_ctrl_gnss->powered;
            gnss_fix_valid = s_ctrl_gnss->fix.valid;
            charm_ctrl_gnss_unlock();
        }
        cJSON_AddBoolToObject(res, "gnss_powered", gnss_powered);
        cJSON_AddBoolToObject(res, "gnss_fix_valid", gnss_fix_valid);
        queue_result(generation, request_id, res);
        return true;
    }

    if (strcmp(command, "charm.gnss_status") == 0) {
        cJSON *res = cJSON_CreateObject();
        if (!s_ctrl_gnss || !s_ctrl_gnss->initialized) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "gnss_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        charm_ctrl_gnss_lock();
        bool powered = s_ctrl_gnss->powered;
        bool rf_gnss_active = s_ctrl_gnss->rf_gnss_active;
        charm_gnss_state_t st = s_ctrl_gnss->state;
        charm_gnss_fix_t fix = s_ctrl_gnss->fix;
        uint32_t baud = s_ctrl_gnss->baud;
        charm_ctrl_gnss_unlock();

        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddStringToObject(res, "state", charm_gnss_state_str(st));
        cJSON_AddBoolToObject(res, "powered", powered);
        cJSON_AddBoolToObject(res, "rf_gnss_active", rf_gnss_active);
        cJSON_AddBoolToObject(res, "fix_valid", fix.valid);
        cJSON_AddNumberToObject(res, "fix_quality", (double)fix.fix_quality);
        cJSON_AddNumberToObject(res, "sats_used", (double)fix.sats_used);
        cJSON_AddNumberToObject(res, "lat_deg", fix.valid ? fix.lat_deg : 0.0);
        cJSON_AddNumberToObject(res, "lon_deg", fix.valid ? fix.lon_deg : 0.0);
        cJSON_AddNumberToObject(res, "alt_m", fix.valid ? (double)fix.alt_m : 0.0);
        cJSON_AddNumberToObject(res, "hdop", (double)fix.hdop);
        cJSON_AddNumberToObject(res, "baud", (double)baud);
        cJSON_AddNumberToObject(res, "sentences_ok", (double)fix.sentences_ok);
        cJSON_AddNumberToObject(res, "sentences_bad_csum", (double)fix.sentences_bad_csum);
        cJSON_AddNumberToObject(res, "last_fix_ms", (double)fix.last_fix_ms);
        queue_result(generation, request_id, res);
        return true;
    }

    if (strcmp(command, "charm.auth_lock") == 0) {
        cJSON *res = cJSON_CreateObject();
        if (!s_ctrl_auth) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "auth_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        charm_ctrl_auth_lock();
        charm_auth_lock_now(s_ctrl_auth);
        bool locked = charm_auth_is_locked(s_ctrl_auth);
        charm_ctrl_auth_unlock();
        if (s_ctrl_request_ui_sync) {
            s_ctrl_request_ui_sync();
        }
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddBoolToObject(res, "locked", locked);
        queue_result(generation, request_id, res);
        return true;
    }

    if (strcmp(command, "charm.locate") == 0) {
        cJSON *act = params ? cJSON_GetObjectItem(params, "active") : nullptr;
        bool on = (!act || cJSON_IsTrue(act));
        if (s_ctrl_radio) {
            charm_radio_handle_remote_command(s_ctrl_radio, on, false);
        }
        cJSON *res = cJSON_CreateObject();
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddBoolToObject(res, "locate_active", on);
        queue_result(generation, request_id, res);
        return true;
    }

    if (strcmp(command, "charm.wipe") == 0) {
        cJSON *res = cJSON_CreateObject();
        if (!s_ctrl_auth) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "auth_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        cJSON *pin_j = params ? cJSON_GetObjectItem(params, "pin") : nullptr;
        const char *pin = (pin_j && cJSON_IsString(pin_j)) ? pin_j->valuestring : nullptr;
        esp_err_t reset_err = ESP_ERR_INVALID_ARG;
        if (pin && strlen(pin) == MUSE_PASS_DIGITS) {
            charm_ctrl_auth_lock();
            reset_err = charm_auth_authorize_sensitive_reset(
                s_ctrl_auth, pin, nullptr, 0u, charm_ctrl_now_ms());
            charm_ctrl_auth_unlock();
        }
        if (reset_err != ESP_OK) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "pin_required");
            queue_result(generation, request_id, res);
            return true;
        }
        if (s_ctrl_radio) {
            charm_radio_handle_remote_command(s_ctrl_radio, false, true);
        }
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddBoolToObject(res, "wipe_armed", true);
        queue_result(generation, request_id, res);
        return true;
    }

    if (strcmp(command, "charm.photo_note") == 0) {
        cJSON *res = cJSON_CreateObject();
        if (!s_ctrl_auth) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "auth_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        charm_ctrl_auth_lock();
        bool locked = charm_auth_is_locked(s_ctrl_auth);
        charm_ctrl_auth_unlock();
        if (locked) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "locked");
            queue_result(generation, request_id, res);
            return true;
        }
        if (!s_ctrl_queue || !s_ctrl_queue->mounted) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "queue_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        cJSON *prompt_j = params ? cJSON_GetObjectItem(params, "prompt") : nullptr;
        const char *prompt = (prompt_j && cJSON_IsString(prompt_j)) ? prompt_j->valuestring : "";
        size_t jpeg_len = 0;
        uint32_t seq_id = 0;
        esp_err_t cap_err = ESP_ERR_INVALID_STATE;
        if (s_ctrl_cam && s_ctrl_cam->initialized) {
            uint8_t *jpeg = static_cast<uint8_t *>(malloc(CHARM_PHOTO_MAX_BYTES));
            if (!jpeg) {
                cJSON_AddBoolToObject(res, "ok", false);
                cJSON_AddStringToObject(res, "error", "no_mem");
                queue_result(generation, request_id, res);
                return true;
            }
            cap_err = charm_camera_capture_jpeg(
                s_ctrl_cam, jpeg, CHARM_PHOTO_MAX_BYTES, &jpeg_len, 2500);
            if (cap_err == ESP_OK) {
                cap_err = charm_sdcard_queue_push(
                    s_ctrl_queue, CHARM_QUEUE_ITEM_PHOTO_NOTE,
                    static_cast<uint64_t>(charm_ctrl_now_ms()),
                    prompt, jpeg, jpeg_len, &seq_id);
            }
            free(jpeg);
        }
#if defined(ESP_PLATFORM)
        else if (camera_get() != nullptr) {
            camera_frame_t frame = {};
            cap_err = camera_capture(&frame);
            if (cap_err == ESP_OK) {
                jpeg_len = frame.len;
                cap_err = charm_sdcard_queue_push(
                    s_ctrl_queue, CHARM_QUEUE_ITEM_PHOTO_NOTE,
                    static_cast<uint64_t>(charm_ctrl_now_ms()),
                    prompt, frame.jpeg, frame.len, &seq_id);
                camera_release(&frame);
            }
        }
#endif
        else {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "camera_uninitialized");
            queue_result(generation, request_id, res);
            return true;
        }
        if (cap_err != ESP_OK) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "capture_or_queue_failed");
            queue_result(generation, request_id, res);
            return true;
        }
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddStringToObject(res, "status", "queued");
        cJSON_AddNumberToObject(res, "seq_id", static_cast<double>(seq_id));
        cJSON_AddNumberToObject(res, "bytes", static_cast<double>(jpeg_len));
        queue_result(generation, request_id, res);
        return true;
    }

    return false;
}

#define PRODUCT_CONTROL_INVOKE charm_product_invoke
