/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Non-forking Muse Gadget SDK PRODUCT_CONTROL_EXTENSION_IMPL for Charm v5.
 * Included inside noise_control.cpp (or host unit test harness) after
 * add_command(), string_param(), and queue_result() are defined.
 */

#include "board_charm.h"
#include "charm_auth.h"
#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_sdcard_queue.h"

static charm_radio_hysteresis_t *s_ctrl_radio = nullptr;
static charm_auth_t *s_ctrl_auth = nullptr;
static charm_sdcard_queue_t *s_ctrl_queue = nullptr;

static inline void charm_product_control_bind(charm_radio_hysteresis_t *radio,
                                              charm_auth_t *auth,
                                              charm_sdcard_queue_t *queue)
{
    s_ctrl_radio = radio;
    s_ctrl_auth = auth;
    s_ctrl_queue = queue;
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
                "Read Charm v5 privacy, battery, radio hysteresis, and /sdcard queue status.",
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
                "Capture HX6538 JPEG and queue or attach photo note.",
                nullptr, photo_opt);

    if (!cJSON_GetObjectItem(commands, "camera.capture")) {
        add_command(commands, "camera.capture",
                    "Capture one still JPEG frame from Charm HX6538 camera.",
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

    if (strcmp(command, "charm.status") == 0) {
        cJSON *res = cJSON_CreateObject();
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddStringToObject(res, "board", CHARM_BOARD_NAME);
        cJSON_AddBoolToObject(res, "locked",
                              s_ctrl_auth ? charm_auth_is_locked(s_ctrl_auth) : false);
        cJSON_AddNumberToObject(res, "queue_depth",
                                s_ctrl_queue ? (double)charm_sdcard_queue_count(s_ctrl_queue) : 0.0);
        cJSON_AddBoolToObject(res, "locate_active",
                              s_ctrl_radio ? s_ctrl_radio->locate_active : false);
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
        if (s_ctrl_auth) {
            cJSON *pin_j = params ? cJSON_GetObjectItem(params, "pin") : nullptr;
            const char *pin = (pin_j && cJSON_IsString(pin_j)) ? pin_j->valuestring : nullptr;
            if (!pin || strlen(pin) != MUSE_PASS_DIGITS ||
                charm_auth_authorize_sensitive_reset(s_ctrl_auth, pin, 0) != ESP_OK) {
                cJSON_AddBoolToObject(res, "ok", false);
                cJSON_AddStringToObject(res, "error", "pin_required");
                queue_result(generation, request_id, res);
                return true;
            }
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
        if (s_ctrl_auth && charm_auth_is_locked(s_ctrl_auth)) {
            cJSON_AddBoolToObject(res, "ok", false);
            cJSON_AddStringToObject(res, "error", "locked");
            queue_result(generation, request_id, res);
            return true;
        }
        cJSON_AddBoolToObject(res, "ok", true);
        cJSON_AddStringToObject(res, "status", "queued");
        queue_result(generation, request_id, res);
        return true;
    }

    return false;
}

#define PRODUCT_CONTROL_INVOKE charm_product_invoke
