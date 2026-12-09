/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_display.h"

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/spi_master.h"
#include "esp_check.h"
#include "esp_lcd_co5300.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_sh8601.h"
#include "esp_lcd_touch_cst816s.h"
#include "esp_lcd_touch_ft5x06.h"
#include "esp_log.h"
#include "esp_lv_adapter.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "boards/muse_lcd_bands.h"
#include "muse_board.h"
#include "muse_lvgl_hold.h"
#include "muse_mem.h"

static const char *TAG = "charm.display";

static esp_lcd_panel_io_handle_t s_io = NULL;
static esp_lcd_panel_handle_t s_panel = NULL;
static esp_lcd_touch_handle_t s_tp = NULL;
static esp_err_t (*s_orig_tp_read_data)(esp_lcd_touch_handle_t tp) = NULL;

typedef struct {
    i2c_master_bus_handle_t i2c_bus;
    charm_touch_ic_t detected_ic;
} touch_probe_ctx_t;

static esp_err_t touch_probe_ic_cb(void *ctx)
{
    touch_probe_ctx_t *args = (touch_probe_ctx_t *)ctx;
    args->detected_ic = CHARM_TOUCH_IC_NONE;
    if (i2c_master_probe(args->i2c_bus, CHARM_I2C_ADDR_TOUCH_CST820, 100) == ESP_OK) {
        args->detected_ic = CHARM_TOUCH_IC_CST820;
        return ESP_OK;
    }
    if (i2c_master_probe(args->i2c_bus, CHARM_I2C_ADDR_TOUCH_FT3168, 100) == ESP_OK) {
        args->detected_ic = CHARM_TOUCH_IC_FT3168;
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

typedef struct {
    esp_lcd_panel_io_handle_t tp_io;
    const esp_lcd_touch_config_t *tp_cfg;
    charm_touch_ic_t ic;
    esp_lcd_touch_handle_t *out_tp;
} touch_init_ctx_t;

static esp_err_t touch_init_cb(void *ctx)
{
    touch_init_ctx_t *args = (touch_init_ctx_t *)ctx;
    if (args->ic == CHARM_TOUCH_IC_FT3168) {
        return esp_lcd_touch_new_i2c_ft5x06(args->tp_io, args->tp_cfg, args->out_tp);
    }
    return esp_lcd_touch_new_i2c_cst816s(args->tp_io, args->tp_cfg, args->out_tp);
}

static esp_err_t touch_read_data_cb(void *ctx)
{
    return s_orig_tp_read_data((esp_lcd_touch_handle_t)ctx);
}

static esp_err_t charm_touch_read_data_guarded(esp_lcd_touch_handle_t tp)
{
    if (!s_orig_tp_read_data) {
        return ESP_ERR_INVALID_STATE;
    }
    return charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_TOUCH, touch_read_data_cb, tp);
}

static esp_err_t touch_noop_cb(void *ctx)
{
    (void)ctx;
    return ESP_OK;
}

/*
 * SH8601 QSPI initialization table for 1.78" DO0180FMST08 (V1 + FT3168 @ 0x38),
 * matching Waveshare 1.8" 368x448 AMOLED QSPI sequence (x_gap = 0).
 */
static const sh8601_lcd_init_cmd_t s_sh8601_init[] = {
    {0x11, (uint8_t[]){0x00}, 0, 120},                 /* SLPOUT (>=120 ms datasheet wait) */
    {0x3A, (uint8_t[]){0x55}, 1, 0},                   /* COLMOD 16-bit RGB565 (explicit match w/ CO5300) */
    {0x34, (uint8_t[]){0x00}, 0, 0},                   /* TEOFF: keep U15 P1.2 quiet (avoid 60 Hz EXP_INT_N storm) */
    {0x53, (uint8_t[]){0x20}, 1, 10},                  /* WRCTRLD brightness control */
    {0x2A, (uint8_t[]){0x00, 0x00, 0x01, 0x6F}, 4, 0}, /* CASET 0..367 */
    {0x2B, (uint8_t[]){0x00, 0x00, 0x01, 0xBF}, 4, 0}, /* RASET 0..447 */
    {0x51, (uint8_t[]){0x00}, 1, 10},
    {0x29, (uint8_t[]){0x00}, 0, 20},                  /* DISPON (>=20 ms settle) */
    {0x51, (uint8_t[]){0xFF}, 1, 0},
};

/*
 * CO5300 QSPI initialization table for 1.78" DO0180FMST08 (V2 + CST820 @ 0x15),
 * paired with esp_lcd_panel_set_gap(s_panel, CHARM_OLED_CO5300_X_GAP, 0) (16 cols).
 */
static const co5300_lcd_init_cmd_t s_co5300_init[] = {
    {0xFE, (uint8_t[]){0x00}, 1, 0},
    {0xC4, (uint8_t[]){0x80}, 1, 0},
    {0x3A, (uint8_t[]){0x55}, 1, 0},                   /* COLMOD 16-bit RGB565 */
    {0x34, (uint8_t[]){0x00}, 0, 0},                   /* TEOFF: keep U15 P1.2 quiet (avoid 60 Hz EXP_INT_N storm) */
    {0x53, (uint8_t[]){0x20}, 1, 0},
    {0x51, (uint8_t[]){0xFF}, 1, 0},
    {0x63, (uint8_t[]){0xFF}, 1, 0},
    {0x2A, (uint8_t[]){0x00, 0x00, 0x01, 0x6F}, 4, 0}, /* CASET 0..367 */
    {0x2B, (uint8_t[]){0x00, 0x00, 0x01, 0xBF}, 4, 0}, /* RASET 0..447 */
    {0x11, (uint8_t[]){0x00}, 0, 120},                 /* SLPOUT (>=120 ms datasheet wait) */
    {0x29, (uint8_t[]){0x00}, 0, 20},                  /* DISPON (>=20 ms settle) */
};
#endif

void charm_display_round_window(int32_t *x1, int32_t *y1, int32_t *x2, int32_t *y2)
{
    if (!x1 || !y1 || !x2 || !y2) {
        return;
    }
    *x1 &= ~3;
    *x2 |= 3;
    *y1 &= ~1;
    *y2 |= 1;
    if (*x1 < 0) {
        *x1 = 0;
    }
    if (*y1 < 0) {
        *y1 = 0;
    }
    if (*x2 >= CHARM_OLED_H_RES) {
        *x2 = CHARM_OLED_H_RES - 1;
    }
    if (*y2 >= CHARM_OLED_V_RES) {
        *y2 = CHARM_OLED_V_RES - 1;
    }
}

uint16_t charm_display_x_gap_for_touch(charm_touch_ic_t ic)
{
    return (ic == CHARM_TOUCH_IC_CST820) ? (uint16_t)CHARM_OLED_CO5300_X_GAP : 0u;
}

uint8_t charm_display_brightness_to_reg(int pct)
{
    if (pct <= 0) {
        return 0u;
    }
    if (pct >= 100) {
        return 255u;
    }
    return (uint8_t)((pct * 255) / 100);
}

esp_err_t charm_display_set_power_rails(charm_exp_t *exp, bool on)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!on) {
        return charm_exp_update_outputs(exp, 0u,
                                        CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N);
    }
    return charm_exp_set_pin(exp, CHARM_EXP_DISP_PWR_EN, true);
}

esp_err_t charm_display_reset_panel_and_touch(charm_exp_t *exp)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    esp_err_t err = charm_exp_update_outputs(exp, 0u, CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N);
    if (err != ESP_OK) {
        return err;
    }
#if defined(ESP_PLATFORM)
    vTaskDelay(pdMS_TO_TICKS(20));
#endif
    err = charm_exp_update_outputs(exp, CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N, 0u);
#if defined(ESP_PLATFORM)
    if (err == ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(300));
    }
#endif
    return err;
}

#if defined(ESP_PLATFORM)
static void round_area_cb(lv_event_t *e)
{
    lv_area_t *a = lv_event_get_param(e);
    if (!a) {
        return;
    }
    int32_t x1 = a->x1;
    int32_t y1 = a->y1;
    int32_t x2 = a->x2;
    int32_t y2 = a->y2;
    charm_display_round_window(&x1, &y1, &x2, &y2);
    a->x1 = x1;
    a->y1 = y1;
    a->x2 = x2;
    a->y2 = y2;
}

lv_display_t *charm_display_start(lv_indev_t **touch_out)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    if (!exp || !exp->initialized) {
        ESP_LOGE(TAG, "PCA9535 not ready for display power");
        return NULL;
    }
    if (charm_display_set_power_rails(exp, true) != ESP_OK) {
        return NULL;
    }
    vTaskDelay(pdMS_TO_TICKS(10));
    if (charm_display_reset_panel_and_touch(exp) != ESP_OK) {
        return NULL;
    }

    i2c_master_bus_handle_t i2c_bus = board_charm_i2c0_bus_handle();
    charm_touch_ic_t touch_ic = CHARM_TOUCH_IC_NONE;
    if (i2c_bus) {
        touch_probe_ctx_t probe_ctx = {
            .i2c_bus = i2c_bus,
            .detected_ic = CHARM_TOUCH_IC_NONE,
        };
        (void)charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_TOUCH, touch_probe_ic_cb, &probe_ctx);
        touch_ic = probe_ctx.detected_ic;
        charm_touch_set_detected_ic(touch_ic);
    }

    const bool use_co5300 = (touch_ic == CHARM_TOUCH_IC_CST820);
    const spi_bus_config_t bus_cfg = use_co5300
        ? (const spi_bus_config_t)CO5300_PANEL_BUS_QSPI_CONFIG(
              CHARM_GPIO_OLED_SCLK,
              CHARM_GPIO_OLED_D0,
              CHARM_GPIO_OLED_D1,
              CHARM_GPIO_OLED_D2,
              CHARM_GPIO_OLED_D3,
              CHARM_OLED_CHUNK_BYTES)
        : (const spi_bus_config_t)SH8601_PANEL_BUS_QSPI_CONFIG(
              CHARM_GPIO_OLED_SCLK,
              CHARM_GPIO_OLED_D0,
              CHARM_GPIO_OLED_D1,
              CHARM_GPIO_OLED_D2,
              CHARM_GPIO_OLED_D3,
              CHARM_OLED_CHUNK_BYTES);
    esp_err_t err = spi_bus_initialize(CHARM_OLED_SPI_HOST, &bus_cfg, SPI_DMA_CH_AUTO);
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        ESP_LOGE(TAG, "SPI2 QSPI init failed: %s", esp_err_to_name(err));
        return NULL;
    }

    esp_lcd_panel_io_spi_config_t io_cfg = use_co5300
        ? (esp_lcd_panel_io_spi_config_t)CO5300_PANEL_IO_QSPI_CONFIG(CHARM_GPIO_OLED_CS_N, NULL, NULL)
        : (esp_lcd_panel_io_spi_config_t)SH8601_PANEL_IO_QSPI_CONFIG(CHARM_GPIO_OLED_CS_N, NULL, NULL);
    io_cfg.pclk_hz = CHARM_OLED_QSPI_HZ;
    if (esp_lcd_new_panel_io_spi(CHARM_OLED_SPI_HOST, &io_cfg, &s_io) != ESP_OK) {
        return NULL;
    }

    if (use_co5300) {
        co5300_vendor_config_t vendor_cfg = {
            .init_cmds = s_co5300_init,
            .init_cmds_size = sizeof(s_co5300_init) / sizeof(s_co5300_init[0]),
            .flags.use_qspi_interface = 1,
        };
        const esp_lcd_panel_dev_config_t panel_cfg = {
            .reset_gpio_num = GPIO_NUM_NC, /* U15 PCA9535 P0.0 owns LCD_RST_N */
            .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
            .bits_per_pixel = 16,
            .vendor_config = &vendor_cfg,
        };
        if (esp_lcd_new_panel_co5300(s_io, &panel_cfg, &s_panel) != ESP_OK) {
            return NULL;
        }
        const uint16_t x_gap = charm_display_x_gap_for_touch(touch_ic);
        if (esp_lcd_panel_set_gap(s_panel, x_gap, 0) != ESP_OK) {
            return NULL;
        }
        muse_lcd_bands_set_gap((int)x_gap, 0);
        ESP_LOGI(TAG, "DO0180FMST08 V2 detected: CO5300 + CST820 (0x15, x_gap=%u)",
                 (unsigned)x_gap);
    } else {
        sh8601_vendor_config_t vendor_cfg = {
            .init_cmds = s_sh8601_init,
            .init_cmds_size = sizeof(s_sh8601_init) / sizeof(s_sh8601_init[0]),
            .flags.use_qspi_interface = 1,
        };
        const esp_lcd_panel_dev_config_t panel_cfg = {
            .reset_gpio_num = GPIO_NUM_NC, /* U15 PCA9535 P0.0 owns LCD_RST_N */
            .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
            .bits_per_pixel = 16,
            .vendor_config = &vendor_cfg,
        };
        if (esp_lcd_new_panel_sh8601(s_io, &panel_cfg, &s_panel) != ESP_OK) {
            return NULL;
        }
        muse_lcd_bands_set_gap((int)charm_display_x_gap_for_touch(touch_ic), 0);
        ESP_LOGI(TAG, "DO0180FMST08 V1 selected: SH8601%s (x_gap=0)",
                 (touch_ic == CHARM_TOUCH_IC_FT3168) ? " + FT3168 (0x38)" : " display-only");
    }
    if (esp_lcd_panel_reset(s_panel) != ESP_OK ||
        esp_lcd_panel_init(s_panel) != ESP_OK ||
        esp_lcd_panel_disp_on_off(s_panel, true) != ESP_OK) {
        return NULL;
    }

    esp_lv_adapter_config_t adapter_cfg = ESP_LV_ADAPTER_DEFAULT_CONFIG();
    adapter_cfg.task_core_id = MUSE_UI_CORE;
    adapter_cfg.task_priority = MUSE_UI_PRIORITY;
    if (esp_lv_adapter_init(&adapter_cfg) != ESP_OK) {
        return NULL;
    }

    const esp_lv_adapter_display_config_t disp_cfg = {
        .panel = s_panel,
        .panel_io = s_io,
        .profile = {
            .interface = ESP_LV_ADAPTER_PANEL_IF_OTHER,
            .rotation = ESP_LV_ADAPTER_ROTATE_0,
            .hor_res = CHARM_OLED_H_RES,
            .ver_res = CHARM_OLED_V_RES,
        },
        .tear_avoid_mode = ESP_LV_ADAPTER_TEAR_AVOID_MODE_NONE,
    };
    lv_display_t *disp = muse_lcd_bands_register(disp_cfg, CHARM_OLED_DRAW_BUF_LINES, CHARM_OLED_CHUNK_BYTES);
    if (!disp) {
        return NULL;
    }
    lv_display_add_event_cb(disp, round_area_cb, LV_EVENT_INVALIDATE_AREA, NULL);

    if (i2c_bus && touch_ic != CHARM_TOUCH_IC_NONE) {
        const esp_lcd_touch_config_t tp_cfg = {
            .x_max = CHARM_OLED_H_RES - 1,
            .y_max = CHARM_OLED_V_RES - 1,
            .rst_gpio_num = GPIO_NUM_NC,
            .int_gpio_num = GPIO_NUM_NC, /* Routed via U15 P1.3 EXP_INT_N */
            .levels = { .reset = 0, .interrupt = 0 },
        };
        esp_lcd_panel_io_handle_t tp_io = NULL;
        esp_lcd_panel_io_i2c_config_t tp_io_cfg = (touch_ic == CHARM_TOUCH_IC_FT3168)
            ? (esp_lcd_panel_io_i2c_config_t)ESP_LCD_TOUCH_IO_I2C_FT5x06_CONFIG()
            : (esp_lcd_panel_io_i2c_config_t)ESP_LCD_TOUCH_IO_I2C_CST816S_CONFIG();
        tp_io_cfg.scl_speed_hz = CHARM_I2C_FREQ_HZ;
        tp_io_cfg.transaction_timeout_ms = 100;
        touch_init_ctx_t init_ctx = {
            .tp_io = NULL,
            .tp_cfg = &tp_cfg,
            .ic = touch_ic,
            .out_tp = &s_tp,
        };
        if (esp_lcd_new_panel_io_i2c(i2c_bus, &tp_io_cfg, &tp_io) == ESP_OK) {
            init_ctx.tp_io = tp_io;
            charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_TOUCH);
            if (charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_TOUCH, touch_init_cb, &init_ctx) == ESP_OK && s_tp) {
                if (s_tp->read_data) {
                    s_orig_tp_read_data = s_tp->read_data;
                    s_tp->read_data = charm_touch_read_data_guarded;
                }
                const esp_lv_adapter_touch_config_t lv_tp_cfg = ESP_LV_ADAPTER_TOUCH_DEFAULT_CONFIG(disp, s_tp);
                if (touch_out) {
                    *touch_out = esp_lv_adapter_register_touch(&lv_tp_cfg);
                }
            } else {
                charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_NONE);
                ESP_LOGW(TAG, "Touch controller (0x%02X) init failed; continuing display-only",
                         (touch_ic == CHARM_TOUCH_IC_FT3168) ? CHARM_I2C_ADDR_TOUCH_FT3168 : CHARM_I2C_ADDR_TOUCH_CST820);
            }
        } else {
            ESP_LOGW(TAG, "Touch panel IO unavailable; continuing display-only");
        }
    } else if (i2c_bus) {
        ESP_LOGW(TAG, "No FT3168 (0x38) or CST820 (0x15) touch detected; continuing display-only");
    }

    if (esp_lv_adapter_start() != ESP_OK) {
        return NULL;
    }
    return disp;
}

bool charm_display_lock(int timeout_ms)
{
    return esp_lv_adapter_lock(timeout_ms) == ESP_OK;
}

void charm_display_unlock(void)
{
    esp_lv_adapter_unlock();
}

static void send_brightness_cb(void *level)
{
    if (s_io) {
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x51 << 8), level, 1);
    }
}

void charm_display_set_brightness(int pct)
{
    uint8_t level = charm_display_brightness_to_reg(pct);
    muse_lcd_bands_run(send_brightness_cb, &level);
}

static void send_sleep_cb(void *sleep_ptr)
{
    bool sleep = *(const bool *)sleep_ptr;
    if (!s_io) {
        return;
    }
    if (sleep) {
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x34 << 8), NULL, 0); /* TEOFF */
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x28 << 8), NULL, 0); /* DISPOFF */
        vTaskDelay(pdMS_TO_TICKS(20));
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x10 << 8), NULL, 0); /* SLPIN */
    } else {
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x11 << 8), NULL, 0); /* SLPOUT */
        vTaskDelay(pdMS_TO_TICKS(120));
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | (0x29 << 8), NULL, 0); /* DISPON */
    }
}

void charm_display_panel_sleep(bool sleep)
{
    muse_lcd_bands_run(send_sleep_cb, &sleep);
    vTaskDelay(pdMS_TO_TICKS(sleep ? 120 : 20));
}

void charm_display_pause(bool pause)
{
    if (pause) {
        muse_lvgl_hold(MUSE_LVGL_HOLD_SCREEN, true);
        const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
        if (s_tp && i2c) {
            (void)charm_touch_sleep(i2c);
        }
    } else {
        charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
        if (exp && exp->initialized) {
            (void)charm_exp_set_pin(exp, CHARM_EXP_TP_RST_N, false);
            vTaskDelay(pdMS_TO_TICKS(10));
            (void)charm_exp_set_pin(exp, CHARM_EXP_TP_RST_N, true);
            vTaskDelay(pdMS_TO_TICKS(50));
        }
        if (s_tp) {
            charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_TOUCH);
            (void)charm_i2c0_run_with_mux(CHARM_I2C_MUX_CH_TOUCH, touch_noop_cb, NULL);
        }
        muse_lvgl_hold(MUSE_LVGL_HOLD_SCREEN, false);
    }
}

void charm_display_safe_off(void)
{
    charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_NONE);
    /* Release QSPI pins to Hi-Z before cutting U24 +3V3_DISP to prevent ESD-clamp back-power. */
    static const gpio_num_t qspi_pins[] = {
        CHARM_GPIO_OLED_CS_N, CHARM_GPIO_OLED_SCLK,
        CHARM_GPIO_OLED_D0, CHARM_GPIO_OLED_D1, CHARM_GPIO_OLED_D2, CHARM_GPIO_OLED_D3,
    };
    for (size_t i = 0; i < sizeof(qspi_pins) / sizeof(qspi_pins[0]); i++) {
        (void)gpio_set_direction(qspi_pins[i], GPIO_MODE_DISABLE);
    }
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    if (exp && exp->initialized) {
        (void)charm_display_set_power_rails(exp, false);
    }
}
#endif
