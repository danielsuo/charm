/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Bridges J6 OV5640-FF 5 MP (2592x1944 JPEG) / OV2640 fallback 8-bit DVP camera
 * into upstream muse-gadget-sdk camera_register() without modifying third_party/muse-gadget-sdk.
 */

#include "charm_camera.h"

#if defined(ESP_PLATFORM)
#include <stdlib.h>

#include "camera.h"
#include "esp_heap_caps.h"
#include "esp_log.h"

static const char *TAG = "charm.cam_muse";
static charm_cam_transport_t s_cam_tr;
static charm_camera_t s_cam;

static esp_err_t charm_muse_capture(camera_frame_t *out)
{
    if (!out || !s_cam.initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t *buf = (uint8_t *)heap_caps_malloc(
        CHARM_CAM_MAX_FRAME_BYTES, MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!buf) {
        buf = (uint8_t *)malloc(CHARM_CAM_MAX_FRAME_BYTES);
    }
    if (!buf) {
        return ESP_ERR_NO_MEM;
    }

    size_t jpeg_len = 0;
    esp_err_t err = charm_camera_capture_jpeg(
        &s_cam, buf, CHARM_CAM_MAX_FRAME_BYTES, &jpeg_len, 2500);
    (void)charm_camera_set_power(&s_cam, false);
    if (err != ESP_OK) {
        free(buf);
        return err;
    }

    uint16_t w = CHARM_CAM_MAX_WIDTH;
    uint16_t h = CHARM_CAM_MAX_HEIGHT;
    charm_camera_last_frame_info(&w, &h, NULL);
    out->jpeg = buf;
    out->len = jpeg_len;
    out->width = w;
    out->height = h;
    out->priv = buf;
    return ESP_OK;
}

static void charm_muse_release(camera_frame_t *frame)
{
    if (frame && frame->priv) {
        free(frame->priv);
        frame->priv = NULL;
        frame->jpeg = NULL;
        frame->len = 0;
    }
}

static const camera_driver_t s_charm_cam_drv = {
    .name = "ov5640-dvp",
    .max_width = CHARM_CAM_MAX_WIDTH,
    .max_height = CHARM_CAM_MAX_HEIGHT,
    .init = NULL,
    .capture = charm_muse_capture,
    .release = charm_muse_release,
    .stream_start = NULL,
    .stream_stop = NULL,
};

esp_err_t charm_camera_register_muse(charm_exp_t *exp, charm_exp_t *exp2)
{
    if (!exp || !exp->initialized || !exp2 || !exp2->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t err = charm_camera_esp_transport_init(&s_cam_tr, exp, exp2);
    if (err != ESP_OK) {
        return err;
    }
    err = charm_camera_init(&s_cam, exp, exp2, &s_cam_tr);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "charm_camera_init(OV5640/OV2640) failed: %s", esp_err_to_name(err));
        return err;
    }
    camera_register(&s_charm_cam_drv);
    return ESP_OK;
}
#endif
