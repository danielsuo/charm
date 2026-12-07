/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_display.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/ledc.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.display";
static spi_device_handle_t s_epd_spi = NULL;
static bool s_ledc_ready = false;

static void esp_epd_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static void esp_epd_set_rst(void *ctx, bool high)
{
    charm_exp_t *exp = (charm_exp_t *)ctx;
    if (exp && exp->initialized) {
        (void)charm_exp_set_pin(exp, CHARM_EXP_EPD_RST_N, high);
    }
}

static esp_err_t esp_epd_wait_busy(void *ctx, uint32_t timeout_ms)
{
    (void)ctx;
    TickType_t deadline = xTaskGetTickCount() + pdMS_TO_TICKS(timeout_ms);
    /* UC8253 BUSY#: LOW while busy, HIGH when idle. */
    while (gpio_get_level(CHARM_GPIO_EPD_BUSY) == 0) {
        if (xTaskGetTickCount() >= deadline) {
            return ESP_ERR_TIMEOUT;
        }
        vTaskDelay(pdMS_TO_TICKS(10));
    }
    return ESP_OK;
}

static esp_err_t esp_epd_tx(uint8_t dc_level, const uint8_t *buf, size_t len)
{
    if (!s_epd_spi || !buf || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    gpio_set_level(CHARM_GPIO_EPD_DC, dc_level);
    spi_transaction_t t = {
        .length = len * 8u,
        .tx_buffer = buf,
    };
    return spi_device_polling_transmit(s_epd_spi, &t);
}

static esp_err_t esp_epd_write_cmd(void *ctx, uint8_t cmd)
{
    (void)ctx;
    return esp_epd_tx(0, &cmd, 1);
}

static esp_err_t esp_epd_write_data(void *ctx, const uint8_t *data, size_t len)
{
    (void)ctx;
    return esp_epd_tx(1, data, len);
}
#endif

/* UC8253 command set (aligned with FreeInkDisplay UC8253 driver). */
#define UC8253_CMD_PSR         0x00u
#define UC8253_CMD_PWR         0x01u
#define UC8253_CMD_POF         0x02u
#define UC8253_CMD_PON         0x04u
#define UC8253_CMD_BTST        0x06u
#define UC8253_CMD_DSLP        0x07u
#define UC8253_CMD_DTM1        0x10u
#define UC8253_CMD_DRF         0x12u
#define UC8253_CMD_DTM2        0x13u
#define UC8253_CMD_CDI         0x50u
#define UC8253_CMD_TRES        0x61u
#define UC8253_CMD_PWS         0xE3u

esp_err_t charm_display_esp_transport_init(charm_epd_transport_t *out_transport, charm_exp_t *exp)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    (void)exp;
    if (!charm_spi2_is_initialized()) {
        esp_err_t err = charm_spi2_init();
        if (err != ESP_OK) {
            return err;
        }
    }
    const gpio_config_t out_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_EPD_DC),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&out_cfg);

    const gpio_config_t busy_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_EPD_BUSY),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&busy_cfg);

#if !defined(CONFIG_MUSE_UI_FREEINK)
    if (!s_epd_spi) {
        const spi_device_interface_config_t dev_cfg = {
            .clock_speed_hz = CHARM_SPI2_EPD_HZ,
            .mode = 0,
            .spics_io_num = CHARM_GPIO_EPD_CS_N,
            .queue_size = 4,
        };
        esp_err_t err = spi_bus_add_device(SPI2_HOST, &dev_cfg, &s_epd_spi);
        if (err != ESP_OK) {
            return err;
        }
    }
#endif

    if (!s_ledc_ready) {
        const ledc_timer_config_t tcfg = {
            .speed_mode = LEDC_LOW_SPEED_MODE,
            .duty_resolution = LEDC_TIMER_10_BIT,
            .timer_num = LEDC_TIMER_0,
            .freq_hz = CHARM_FL_PWM_HZ,
            .clk_cfg = LEDC_AUTO_CLK,
        };
        if (ledc_timer_config(&tcfg) == ESP_OK) {
            const ledc_channel_config_t ccfg = {
                .gpio_num = CHARM_GPIO_FL_PWM,
                .speed_mode = LEDC_LOW_SPEED_MODE,
                .channel = LEDC_CHANNEL_0,
                .timer_sel = LEDC_TIMER_0,
                .duty = 0,
                .hpoint = 0,
            };
            if (ledc_channel_config(&ccfg) == ESP_OK) {
                s_ledc_ready = true;
            }
        }
    }

    out_transport->write_cmd = esp_epd_write_cmd;
    out_transport->write_data = esp_epd_write_data;
    out_transport->set_rst_n = esp_epd_set_rst;
    out_transport->wait_busy = esp_epd_wait_busy;
    out_transport->delay_ms = esp_epd_delay;
    out_transport->ctx = exp;
    return ESP_OK;
#else
    (void)exp;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_display_esp_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_epd_spi) {
        spi_bus_remove_device(s_epd_spi);
        s_epd_spi = NULL;
    }
#endif
}

static void epd_hw_reset(const charm_display_t *disp)
{
    if (disp->transport.set_rst_n) {
        disp->transport.set_rst_n(disp->transport.ctx, false);
        if (disp->transport.delay_ms) {
            disp->transport.delay_ms(disp->transport.ctx, 10);
        }
        disp->transport.set_rst_n(disp->transport.ctx, true);
        if (disp->transport.delay_ms) {
            disp->transport.delay_ms(disp->transport.ctx, 10);
        }
    }
}

static esp_err_t epd_cmd_and_data(const charm_display_t *disp, uint8_t cmd,
                                  const uint8_t *data, size_t len)
{
    esp_err_t err = disp->transport.write_cmd(disp->transport.ctx, cmd);
    if (err == ESP_OK && data && len > 0) {
        err = disp->transport.write_data(disp->transport.ctx, data, len);
    }
    return err;
}

static esp_err_t epd_wake_and_configure(charm_display_t *disp, charm_epd_refresh_mode_t mode)
{
    epd_hw_reset(disp);
    if (disp->transport.wait_busy) {
        esp_err_t err = disp->transport.wait_busy(disp->transport.ctx, 2000);
        if (err != ESP_OK) {
            return err;
        }
    }

    const uint8_t psr = 0x1Fu;
    esp_err_t err = epd_cmd_and_data(disp, UC8253_CMD_PSR, &psr, 1);
    if (err == ESP_OK) {
        /* UC8253 native controller orientation is 240 (HRES) x 416 (VRES). */
        const uint8_t tres[3] = {
            (uint8_t)CHARM_EPD_HEIGHT,          /* 240 (0xF0) */
            (uint8_t)(CHARM_EPD_WIDTH >> 8),    /* 1   (0x01) */
            (uint8_t)(CHARM_EPD_WIDTH & 0xFFu), /* 160 (0xA0) -> 416 */
        };
        err = epd_cmd_and_data(disp, UC8253_CMD_TRES, tres, sizeof(tres));
    }
    if (err == ESP_OK) {
        const uint8_t cdi = (mode == CHARM_EPD_REFRESH_FAST) ? 0xD7u : 0x97u;
        err = epd_cmd_and_data(disp, UC8253_CMD_CDI, &cdi, 1);
    }
    if (err == ESP_OK) {
        const uint8_t pws = (mode == CHARM_EPD_REFRESH_FAST) ? 0x22u : 0x00u;
        err = epd_cmd_and_data(disp, UC8253_CMD_PWS, &pws, 1);
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_PON);
    }
    if (err == ESP_OK && disp->transport.wait_busy) {
        err = disp->transport.wait_busy(disp->transport.ctx, 2000);
    }
    disp->sleeping = false;
    return err;
}

esp_err_t charm_display_init(charm_display_t *disp,
                             charm_exp_t *exp,
                             const charm_epd_transport_t *transport)
{
    if (!disp || !transport || !transport->write_cmd || !transport->write_data) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(disp, 0, sizeof(*disp));
    disp->exp = exp;
    disp->transport = *transport;
    disp->frontlight_pct = 0;
    disp->initialized = true;
    disp->sleeping = true;
    if (exp && exp->initialized) {
        (void)charm_exp_set_pin(exp, CHARM_EXP_FL_EN, false);
    }
    return ESP_OK;
}

void charm_display_deinit(charm_display_t *disp)
{
    if (!disp) {
        return;
    }
    if (disp->initialized) {
        (void)charm_display_set_frontlight(disp, 0);
        (void)charm_display_sleep(disp);
    }
    disp->initialized = false;
}

esp_err_t charm_display_push_frame(charm_display_t *disp,
                                   const uint8_t *fb_1bpp,
                                   size_t len,
                                   charm_epd_refresh_mode_t mode)
{
    if (!disp || !disp->initialized || !fb_1bpp || len != CHARM_EPD_FB_BYTES) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t err = charm_spi2_acquire(CHARM_SPI2_DEV_EPD, 2000);
    if (err != ESP_OK) {
        return err;
    }

    err = epd_wake_and_configure(disp, mode);
    if (err == ESP_OK) {
        uint8_t ram_portrait[CHARM_EPD_FB_BYTES];
        charm_display_rotate_416x240_to_uc8253(fb_1bpp, ram_portrait);
        err = epd_cmd_and_data(disp, UC8253_CMD_DTM2, ram_portrait, sizeof(ram_portrait));
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_DRF);
    }
    if (err == ESP_OK && disp->transport.wait_busy) {
        err = disp->transport.wait_busy(disp->transport.ctx, 5000);
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_POF);
        if (err == ESP_OK && disp->transport.wait_busy) {
            err = disp->transport.wait_busy(disp->transport.ctx, 2000);
        }
    }

    (void)charm_spi2_release(CHARM_SPI2_DEV_EPD);
    return err;
}

esp_err_t charm_display_clear(charm_display_t *disp, uint8_t fill_byte)
{
    if (!disp || !disp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t row[CHARM_EPD_WIDTH / 8u];
    memset(row, fill_byte, sizeof(row));

    esp_err_t err = charm_spi2_acquire(CHARM_SPI2_DEV_EPD, 2000);
    if (err != ESP_OK) {
        return err;
    }
    err = epd_wake_and_configure(disp, CHARM_EPD_REFRESH_FULL);
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_DTM1);
        for (uint16_t y = 0; y < CHARM_EPD_HEIGHT && err == ESP_OK; y++) {
            err = disp->transport.write_data(disp->transport.ctx, row, sizeof(row));
        }
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_DTM2);
        for (uint16_t y = 0; y < CHARM_EPD_HEIGHT && err == ESP_OK; y++) {
            err = disp->transport.write_data(disp->transport.ctx, row, sizeof(row));
        }
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_DRF);
    }
    if (err == ESP_OK && disp->transport.wait_busy) {
        err = disp->transport.wait_busy(disp->transport.ctx, 5000);
    }
    if (err == ESP_OK) {
        err = disp->transport.write_cmd(disp->transport.ctx, UC8253_CMD_POF);
    }
    (void)charm_spi2_release(CHARM_SPI2_DEV_EPD);
    return err;
}

esp_err_t charm_display_sleep(charm_display_t *disp)
{
    if (!disp || !disp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (disp->sleeping) {
        return ESP_OK;
    }
    esp_err_t err = charm_spi2_acquire(CHARM_SPI2_DEV_EPD, 1000);
    if (err != ESP_OK) {
        return err;
    }
    const uint8_t dslp_key = 0xA5u;
    err = epd_cmd_and_data(disp, UC8253_CMD_DSLP, &dslp_key, 1);
    if (err == ESP_OK) {
        disp->sleeping = true;
    }
    (void)charm_spi2_release(CHARM_SPI2_DEV_EPD);
    return err;
}

esp_err_t charm_display_set_frontlight(charm_display_t *disp, uint8_t duty_pct)
{
    if (!disp || !disp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t clamped = (duty_pct > 100u) ? 100u : duty_pct;
    if (disp->exp && disp->exp->initialized) {
        esp_err_t err = charm_exp_set_pin(disp->exp, CHARM_EXP_FL_EN, clamped > 0u);
        if (err != ESP_OK) {
            return err;
        }
    }
#if defined(ESP_PLATFORM)
    if (s_ledc_ready) {
        uint32_t duty = ((uint32_t)clamped * 1023u) / 100u;
        ledc_set_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0, duty);
        ledc_update_duty(LEDC_LOW_SPEED_MODE, LEDC_CHANNEL_0);
    }
#endif
    disp->frontlight_pct = clamped;
    return ESP_OK;
}

void charm_display_draw_pixel(uint8_t *fb_1bpp, uint16_t x, uint16_t y, bool black)
{
    if (!fb_1bpp || x >= CHARM_EPD_WIDTH || y >= CHARM_EPD_HEIGHT) {
        return;
    }
    size_t idx = (size_t)y * (CHARM_EPD_WIDTH / 8u) + (x / 8u);
    uint8_t bit = (uint8_t)(0x80u >> (x & 7u));
    if (black) {
        fb_1bpp[idx] &= (uint8_t)~bit;
    } else {
        fb_1bpp[idx] |= bit;
    }
}

void charm_display_rotate_416x240_to_uc8253(const uint8_t *fb_landscape,
                                            uint8_t *ram_portrait)
{
    if (!fb_landscape || !ram_portrait) {
        return;
    }
    const uint16_t fb_wb = CHARM_EPD_WIDTH / 8u;   /* 52 bytes/row */
    const uint16_t ctrl_w = CHARM_EPD_HEIGHT;      /* 240 */
    const uint16_t ctrl_h = CHARM_EPD_WIDTH;       /* 416 */
    const uint16_t ctrl_wb = ctrl_w / 8u;          /* 30 bytes/row */

    memset(ram_portrait, 0, (size_t)ctrl_wb * ctrl_h);
    for (uint16_t cy = 0; cy < ctrl_h; cy++) {
        uint16_t src_x = cy;
        for (uint16_t cx = 0; cx < ctrl_w; cx++) {
            uint16_t src_y = (uint16_t)((CHARM_EPD_HEIGHT - 1u) - cx);
            uint8_t src_byte = fb_landscape[(size_t)src_y * fb_wb + (src_x >> 3)];
            if (src_byte & (uint8_t)(0x80u >> (src_x & 7u))) {
                ram_portrait[(size_t)cy * ctrl_wb + (cx >> 3)] |=
                    (uint8_t)(0x80u >> (cx & 7u));
            }
        }
    }
}
