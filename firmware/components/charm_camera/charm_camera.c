/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_camera.h"

#include <string.h>

static uint16_t s_last_width = CHARM_CAM_MAX_WIDTH;
static uint16_t s_last_height = CHARM_CAM_MAX_HEIGHT;
static uint16_t s_last_pid = 0;

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "esp_camera.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "i2c0_devices.h"

static const char *TAG = "charm.camera";

static void esp_cam_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static esp_err_t cam_init_mux_cb(void *ctx)
{
    return esp_camera_init((const camera_config_t *)ctx);
}

static esp_err_t cam_deinit_mux_cb(void *ctx)
{
    (void)ctx;
    return esp_camera_deinit();
}

static esp_err_t esp_cam_capture_jpeg(void *ctx,
                                      uint8_t *jpeg_out,
                                      size_t jpeg_cap,
                                      size_t *jpeg_len_out,
                                      uint32_t timeout_ms)
{
    (void)ctx;
    (void)timeout_ms;
    camera_config_t cfg = {
        .pin_pwdn = -1,   /* U26 P0.4 CHARM_EXP2_CAM_PWDN */
        .pin_reset = -1,  /* U26 P0.5 CHARM_EXP2_CAM_RST_N */
        .pin_xclk = CHARM_GPIO_CAM_XCLK,
        .pin_sccb_sda = -1,
        .pin_sccb_scl = -1,
        .sccb_i2c_port = CHARM_I2C_PORT,
        .pin_d7 = CHARM_GPIO_CAM_D7,
        .pin_d6 = CHARM_GPIO_CAM_D6,
        .pin_d5 = CHARM_GPIO_CAM_D5,
        .pin_d4 = CHARM_GPIO_CAM_D4,
        .pin_d3 = CHARM_GPIO_CAM_D3,
        .pin_d2 = CHARM_GPIO_CAM_D2,
        .pin_d1 = CHARM_GPIO_CAM_D1,
        .pin_d0 = CHARM_GPIO_CAM_D0,
        .pin_vsync = CHARM_GPIO_CAM_VSYNC,
        .pin_href = CHARM_GPIO_CAM_HREF,
        .pin_pclk = CHARM_GPIO_CAM_PCLK,
        .xclk_freq_hz = (int)CHARM_CAM_XCLK_HZ,
        .ledc_timer = LEDC_TIMER_0,
        .ledc_channel = LEDC_CHANNEL_0,
        .pixel_format = PIXFORMAT_JPEG,
        .frame_size = FRAMESIZE_5MP, /* OV5640-FF 2592x1944; auto-clamped for OV2640 fallback */
        .jpeg_quality = 14,
        .fb_count = 1,
        .fb_location = CAMERA_FB_IN_PSRAM,
        .grab_mode = CAMERA_GRAB_WHEN_EMPTY,
        .jpeg_buffer_size = CHARM_CAM_MAX_FRAME_BYTES,
    };

    esp_err_t err = charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_CAM, cam_init_mux_cb, &cfg);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "esp_camera_init(OV5640/OV2640) failed: %s", esp_err_to_name(err));
        return err;
    }

    sensor_t *sensor = esp_camera_sensor_get();
    s_last_pid = sensor ? sensor->id.PID : 0;
    ESP_LOGI(TAG, "DVP sensor probed PID=0x%04x", (unsigned)s_last_pid);

    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) {
        err = ESP_ERR_TIMEOUT;
    } else if (fb->len > jpeg_cap || fb->len > CHARM_CAM_MAX_FRAME_BYTES) {
        err = ESP_ERR_NO_MEM;
    } else {
        memcpy(jpeg_out, fb->buf, fb->len);
        *jpeg_len_out = fb->len;
        s_last_width = (uint16_t)fb->width;
        s_last_height = (uint16_t)fb->height;
        err = ESP_OK;
    }
    if (fb) {
        esp_camera_fb_return(fb);
    }
    (void)charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_CAM, cam_deinit_mux_cb, NULL);
    return err;
}
#endif

void charm_camera_last_frame_info(uint16_t *w_out, uint16_t *h_out, uint16_t *pid_out)
{
    if (w_out) {
        *w_out = s_last_width;
    }
    if (h_out) {
        *h_out = s_last_height;
    }
    if (pid_out) {
        *pid_out = s_last_pid;
    }
}

esp_err_t charm_camera_esp_transport_init(charm_cam_transport_t *out_transport,
                                          charm_exp_t *exp,
                                          charm_exp_t *exp2)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    (void)exp;
    (void)exp2;
    out_transport->capture_jpeg = esp_cam_capture_jpeg;
    out_transport->delay_ms = esp_cam_delay;
    out_transport->ctx = NULL;
    return ESP_OK;
#else
    (void)exp;
    (void)exp2;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_camera_esp_transport_deinit(void)
{
}

esp_err_t charm_camera_init(charm_camera_t *cam,
                            charm_exp_t *exp,
                            charm_exp_t *exp2,
                            const charm_cam_transport_t *transport)
{
    if (!cam || !exp || !exp->initialized || !exp2 || !exp2->initialized ||
        !transport || !transport->capture_jpeg) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(cam, 0, sizeof(*cam));
    cam->exp = exp;
    cam->exp2 = exp2;
    cam->transport = *transport;
    cam->powered = false;
    cam->flash_on = false;
    cam->initialized = true;
    (void)charm_exp_update_outputs(exp, 0u, CHARM_EXP_CAM_PWR_EN);
    (void)charm_exp_update_outputs(exp2, 0u, CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N);
    return ESP_OK;
}

void charm_camera_deinit(charm_camera_t *cam)
{
    if (!cam) {
        return;
    }
    if (cam->initialized) {
        (void)charm_camera_set_power(cam, false);
    }
    cam->initialized = false;
}

esp_err_t charm_camera_set_power(charm_camera_t *cam, bool on)
{
    if (!cam || !cam->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!on) {
#if defined(ESP_PLATFORM)
        /* Tri-state XCLK (GPIO48) and deselect U25 Ch1 before cutting +3V0_CAM/+1V5_CAM. */
        (void)gpio_set_direction(CHARM_GPIO_CAM_XCLK, GPIO_MODE_DISABLE);
#endif
        /* Keep PWDN=0 and RST_N=0 before cutting CAM_PWR_EN to avoid parasitic clamp. */
        esp_err_t err2 = charm_exp_update_outputs(
            cam->exp2, 0u, CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N);
        esp_err_t err1 = charm_exp_set_pin(cam->exp, CHARM_EXP_CAM_PWR_EN, false);
        cam->powered = false;
        return (err2 != ESP_OK) ? err2 : err1;
    }

    /* OV5640 s2.8 power-up: hold PWDN=1 & RST_N=0, enable CAM_PWR_EN (+3V0_CAM AVDD/DOVDD rises
     * before U18 +3V3_CAM -> U27 +1V5_CAM DVDD), release PWDN=0 (>=5ms), then RST_N=1 (>=20ms t4). */
    esp_err_t err = charm_exp_update_outputs(cam->exp2, CHARM_EXP2_CAM_PWDN, CHARM_EXP2_CAM_RST_N);
    if (err == ESP_OK) {
        err = charm_exp_set_pin(cam->exp, CHARM_EXP_CAM_PWR_EN, true);
    }
    if (err != ESP_OK) {
        (void)charm_exp_update_outputs(cam->exp2, 0u, CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N);
        return err;
    }
    if (cam->transport.delay_ms) {
        cam->transport.delay_ms(cam->transport.ctx, 10u);
    }
    err = charm_exp_set_pin(cam->exp2, CHARM_EXP2_CAM_PWDN, false);
    if (err == ESP_OK) {
        if (cam->transport.delay_ms) {
            cam->transport.delay_ms(cam->transport.ctx, 5u);
        }
        err = charm_exp_set_pin(cam->exp2, CHARM_EXP2_CAM_RST_N, true);
    }
    if (err != ESP_OK) {
        (void)charm_exp_update_outputs(cam->exp2, 0u, CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N);
        (void)charm_exp_set_pin(cam->exp, CHARM_EXP_CAM_PWR_EN, false);
        cam->powered = false;
        return err;
    }
    cam->powered = true;
    if (cam->transport.delay_ms) {
        cam->transport.delay_ms(cam->transport.ctx, 25u);
    }
    return ESP_OK;
}

esp_err_t charm_camera_set_flash(charm_camera_t *cam, bool on)
{
    if (!cam || !cam->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    cam->flash_on = on;
    return ESP_OK;
}

bool charm_camera_is_valid_jpeg(const uint8_t *buf, size_t len)
{
    if (!buf || len < 4u) {
        return false;
    }
    return (buf[0] == 0xFFu && buf[1] == 0xD8u &&
            buf[len - 2u] == 0xFFu && buf[len - 1u] == 0xD9u);
}

esp_err_t charm_camera_capture_jpeg(charm_camera_t *cam,
                                    uint8_t *jpeg_out,
                                    size_t jpeg_cap,
                                    size_t *jpeg_len_out,
                                    uint32_t timeout_ms)
{
    if (!cam || !cam->initialized || !jpeg_out || jpeg_cap < 4u || !jpeg_len_out) {
        return ESP_ERR_INVALID_ARG;
    }
    *jpeg_len_out = 0;

    if (!cam->powered) {
        esp_err_t pwr_err = charm_camera_set_power(cam, true);
        if (pwr_err != ESP_OK) {
            return pwr_err;
        }
    }

    size_t len = 0;
    esp_err_t err = cam->transport.capture_jpeg(
        cam->transport.ctx, jpeg_out, jpeg_cap, &len, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }
    if (len < 4u || len > jpeg_cap || len > CHARM_CAM_MAX_FRAME_BYTES) {
        return ESP_ERR_NO_MEM;
    }
    if (!charm_camera_is_valid_jpeg(jpeg_out, len)) {
        return ESP_FAIL;
    }
    *jpeg_len_out = len;
    return ESP_OK;
}
