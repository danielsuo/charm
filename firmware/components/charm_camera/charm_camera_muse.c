/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Bridges U16 HX6538 WE2 into upstream muse-gadget-sdk camera_sscma.h +
 * camera_register() without modifying third_party/muse-gadget-sdk.
 */

#include "charm_camera.h"

#if defined(ESP_PLATFORM)
#include "camera.h"
#include "camera_sscma.h"
#include "esp_log.h"
#include "spi3_bus.h"

static const char *TAG = "charm.cam_muse";
static charm_exp_t *s_cam_exp = NULL;
static const camera_driver_t *s_raw_drv = NULL;
static camera_driver_t s_wrapped_drv;

static esp_err_t sscma_power(bool on)
{
    if (!s_cam_exp || !s_cam_exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    return charm_exp_set_pin(s_cam_exp, CHARM_EXP_CAM_PWR_EN, on);
}

static bool sscma_has_data(void)
{
    if (!s_cam_exp || !s_cam_exp->initialized) {
        return false;
    }
    uint16_t inputs = 0;
    if (charm_exp_read_inputs(s_cam_exp, &inputs) != ESP_OK) {
        return false;
    }
    return (inputs & CHARM_EXP_CAM_SYNC) != 0u;
}

static esp_err_t wrapped_capture(camera_frame_t *out)
{
    if (!s_raw_drv || !s_raw_drv->capture) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    esp_err_t err = charm_spi3_acquire(CHARM_SPI3_DEV_CAM, 5000);
    if (err != ESP_OK) {
        return err;
    }
    err = s_raw_drv->capture(out);
    (void)charm_spi3_release(CHARM_SPI3_DEV_CAM);
    return err;
}

static esp_err_t wrapped_stream_start(camera_frame_cb_t on_frame, void *ctx)
{
    if (!s_raw_drv || !s_raw_drv->stream_start) {
        return ESP_ERR_NOT_SUPPORTED;
    }
    esp_err_t err = charm_spi3_acquire(CHARM_SPI3_DEV_CAM, 5000);
    if (err != ESP_OK) {
        return err;
    }
    err = s_raw_drv->stream_start(on_frame, ctx);
    if (err != ESP_OK) {
        (void)charm_spi3_release(CHARM_SPI3_DEV_CAM);
    }
    return err;
}

static void wrapped_stream_stop(void)
{
    if (s_raw_drv && s_raw_drv->stream_stop) {
        s_raw_drv->stream_stop();
    }
    (void)charm_spi3_release(CHARM_SPI3_DEV_CAM);
}

esp_err_t charm_camera_register_muse(charm_exp_t *exp)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    s_cam_exp = exp;
    const camera_sscma_config_t cfg = {
        .name = "hx6538-sscma",
        .host = CHARM_AUX_SPI_HOST,
        .sclk = CHARM_GPIO_SPI3_SCLK,
        .mosi = CHARM_GPIO_SPI3_MOSI,
        .miso = CHARM_GPIO_SPI3_MISO,
        .cs = CHARM_GPIO_CAM_CS_N,
        .power = sscma_power,
        .reset = NULL, /* Power-up RC POR on U16 */
        .has_data = sscma_has_data,
        .resolution = 3,        /* 640x480 stills */
        .stream_resolution = 1, /* 416x416 */
    };
    s_raw_drv = camera_sscma(&cfg);
    if (!s_raw_drv) {
        ESP_LOGE(TAG, "camera_sscma() returned NULL");
        return ESP_FAIL;
    }
    s_wrapped_drv = *s_raw_drv;
    s_wrapped_drv.capture = wrapped_capture;
    s_wrapped_drv.stream_start = wrapped_stream_start;
    s_wrapped_drv.stream_stop = wrapped_stream_stop;
    camera_register(&s_wrapped_drv);
    return ESP_OK;
}
#endif
