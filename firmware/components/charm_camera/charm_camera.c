/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_camera.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.camera";
static spi_device_handle_t s_cam_spi = NULL;

static void esp_cam_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static bool esp_cam_sync_ready(void *ctx)
{
    charm_exp_t *exp = (charm_exp_t *)ctx;
    uint16_t inputs = 0;
    if (!exp || !exp->initialized || charm_exp_read_inputs(exp, &inputs) != ESP_OK) {
        return true;
    }
    return (inputs & CHARM_EXP_CAM_SYNC) != 0u;
}

static esp_err_t esp_cam_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len)
{
    (void)ctx;
    if (!s_cam_spi || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    spi_transaction_t t = {
        .length = len * 8u,
        .tx_buffer = tx,
        .rx_buffer = rx,
    };
    return spi_device_polling_transmit(s_cam_spi, &t);
}
#endif

esp_err_t charm_camera_esp_transport_init(charm_cam_transport_t *out_transport, charm_exp_t *exp)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!charm_spi3_is_initialized()) {
        esp_err_t err = charm_spi3_init();
        if (err != ESP_OK) {
            return err;
        }
    }
    if (!s_cam_spi) {
        const spi_device_interface_config_t dev_cfg = {
            .clock_speed_hz = CHARM_SPI3_CAM_HZ,
            .mode = 0,
            .spics_io_num = CHARM_GPIO_CAM_CS_N,
            .queue_size = 4,
        };
        esp_err_t err = spi_bus_add_device(CHARM_AUX_SPI_HOST, &dev_cfg, &s_cam_spi);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "spi_bus_add_device failed: %s", esp_err_to_name(err));
            return err;
        }
    }
    out_transport->xfer = esp_cam_xfer;
    out_transport->sync_ready = esp_cam_sync_ready;
    out_transport->delay_ms = esp_cam_delay;
    out_transport->ctx = exp;
    return ESP_OK;
#else
    (void)exp;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_camera_esp_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_cam_spi) {
        spi_bus_remove_device(s_cam_spi);
        s_cam_spi = NULL;
    }
#endif
}

esp_err_t charm_camera_init(charm_camera_t *cam,
                            charm_exp_t *exp,
                            const charm_cam_transport_t *transport)
{
    if (!cam || !exp || !exp->initialized || !transport || !transport->xfer) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(cam, 0, sizeof(*cam));
    cam->exp = exp;
    cam->transport = *transport;
    cam->powered = false;
    cam->flash_on = false;
    cam->initialized = true;
    (void)charm_exp_update_outputs(exp, 0u, CHARM_EXP_CAM_PWR_EN);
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
    esp_err_t err = charm_exp_set_pin(cam->exp, CHARM_EXP_CAM_PWR_EN, on);
    if (err == ESP_OK) {
        cam->powered = on;
        if (on && cam->transport.delay_ms) {
            cam->transport.delay_ms(cam->transport.ctx, 80);
        }
    }
    return err;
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

    esp_err_t err = charm_spi3_acquire(CHARM_SPI3_DEV_CAM, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }

    /* Trigger SSCMA capture command ("AT+SAMPLE=1\r\n") and poll available bytes. */
    static const char capture_cmd[] = "AT+SAMPLE=1\r\n";
    uint8_t cmd_pkt[4 + sizeof(capture_cmd) - 1] = {
        CHARM_SSCMA_SPI_FEAT_CMD,
        CHARM_SSCMA_SPI_CMD_WRITE,
        (uint8_t)((sizeof(capture_cmd) - 1) >> 8),
        (uint8_t)((sizeof(capture_cmd) - 1) & 0xFFu),
    };
    memcpy(&cmd_pkt[4], capture_cmd, sizeof(capture_cmd) - 1);
    err = cam->transport.xfer(cam->transport.ctx, cmd_pkt, NULL, sizeof(cmd_pkt));
    if (err != ESP_OK) {
        goto out;
    }

    uint32_t waited = 0;
    const uint32_t step_ms = 10u;
    uint16_t avail = 0;
    while (waited <= timeout_ms) {
        if (!cam->transport.sync_ready || cam->transport.sync_ready(cam->transport.ctx)) {
            uint8_t poll_tx[4] = {CHARM_SSCMA_SPI_FEAT_CMD, CHARM_SSCMA_SPI_CMD_AVAIL, 0, 0};
            uint8_t poll_rx[4] = {0};
            err = cam->transport.xfer(cam->transport.ctx, poll_tx, poll_rx, sizeof(poll_tx));
            if (err != ESP_OK) {
                goto out;
            }
            avail = (uint16_t)(((uint16_t)poll_rx[2] << 8) | poll_rx[3]);
            if (avail >= 4u) {
                break;
            }
        }
        if (cam->transport.delay_ms) {
            cam->transport.delay_ms(cam->transport.ctx, step_ms);
        }
        waited += step_ms;
    }

    if (avail < 4u) {
        err = ESP_ERR_TIMEOUT;
        goto out;
    }
    size_t frame_len = avail;
    if (frame_len > jpeg_cap || frame_len > CHARM_CAM_MAX_FRAME_BYTES) {
        err = ESP_ERR_NO_MEM;
        goto out;
    }

    uint8_t read_hdr[4] = {
        CHARM_SSCMA_SPI_FEAT_CMD,
        CHARM_SSCMA_SPI_CMD_READ,
        (uint8_t)(avail >> 8),
        (uint8_t)(avail & 0xFFu),
    };
    err = cam->transport.xfer(cam->transport.ctx, read_hdr, NULL, sizeof(read_hdr));
    if (err != ESP_OK) {
        goto out;
    }
    err = cam->transport.xfer(cam->transport.ctx, NULL, jpeg_out, avail);
    if (err != ESP_OK) {
        goto out;
    }
    if (!charm_camera_is_valid_jpeg(jpeg_out, avail)) {
        err = ESP_FAIL;
        goto out;
    }

    *jpeg_len_out = avail;

out:
    (void)charm_spi3_release(CHARM_SPI3_DEV_CAM);
    return err;
}
