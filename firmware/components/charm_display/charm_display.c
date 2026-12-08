/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_display.h"

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_check.h"
#include "esp_lcd_co5300.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_touch_cst816s.h"
#include "esp_log.h"
#include "esp_lv_adapter.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include "boards/muse_lcd_bands.h"
#include "i2c0_devices.h"
#include "muse_board.h"
#include "muse_lvgl_hold.h"

static const char *TAG = "charm.display";

static esp_lcd_panel_io_handle_t s_io = NULL;
static esp_lcd_panel_handle_t s_panel = NULL;
static esp_lcd_touch_handle_t s_tp = NULL;
static esp_err_t (*s_orig_tp_read_data)(esp_lcd_touch_handle_t tp) = NULL;

typedef struct {
    esp_lcd_panel_io_handle_t tp_io;
    const esp_lcd_touch_config_t *tp_cfg;
    esp_lcd_touch_handle_t *out_tp;
} touch_init_ctx_t;

static esp_err_t touch_init_cb(void *ctx)
{
    touch_init_ctx_t *args = (touch_init_ctx_t *)ctx;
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
 * CH13620 QSPI initialization table for Crystalfontz CFAL368448A0-0193DW
 * (1.93" 368x448 AMOLED, pages 0x50..0x55 + SLPOUT/NORON/DISPON).
 */
static const co5300_lcd_init_cmd_t s_ch13620_init[] = {
    /* Page 0x50: Interface timing, display control, gate/source driver */
    {0xF0, (uint8_t[]){0x50}, 1, 0},
    {0xB1, (uint8_t[]){0x58, 0x72}, 2, 0},
    {0x2A, (uint8_t[]){0x00, 0x00, 0x01, 0x6F}, 4, 0}, /* CASET 0..367 */
    {0x2B, (uint8_t[]){0x00, 0x00, 0x01, 0xBF}, 4, 0}, /* RASET 0..447 */
    {0x35, (uint8_t[]){0x00}, 1, 0},                   /* TEON V-blank */
    {0x3A, (uint8_t[]){0x05}, 1, 0},                   /* COLMOD 16-bit RGB565 */
    {0x64, (uint8_t[]){0x00}, 1, 0},
    {0x67, (uint8_t[]){0x01}, 1, 0},
    {0x68, (uint8_t[]){0x01}, 1, 0},
    {0xF0, (uint8_t[]){0x50}, 1, 0},
    {0xB0, (uint8_t[]){0x08, 0x08, 0x1E}, 3, 0},
    {0xB4, (uint8_t[]){0x00}, 1, 0},
    {0xB5, (uint8_t[]){0x00}, 1, 0},
    {0xB6, (uint8_t[]){0xAE}, 1, 0},
    {0xB8, (uint8_t[]){0x00, 0x00}, 2, 0},
    {0xBE, (uint8_t[]){0x91}, 1, 0},
    {0xD6, (uint8_t[]){0x01, 0x43, 0x01, 0x43}, 4, 0},
    {0xB7, (uint8_t[]){0x00, 0x50}, 2, 0},
    {0xBB, (uint8_t[]){0xAA, 0x88}, 2, 0},
    {0xBC, (uint8_t[]){0x44, 0x20, 0x10, 0x44, 0x20}, 5, 0},
    {0xC0, (uint8_t[]){0x06, 0x00, 0x23, 0x00, 0x02, 0x17, 0x04, 0x17,
                       0x04, 0x17, 0x04, 0x17, 0x04, 0x17, 0x04, 0x17}, 16, 0},
    {0xC1, (uint8_t[]){0x56, 0x34, 0x12, 0x65, 0x43, 0x21}, 6, 0},
    {0xC2, (uint8_t[]){0x65, 0x43, 0x21, 0x56, 0x34, 0x12}, 6, 0},
    {0xC3, (uint8_t[]){0x36, 0x63, 0x25, 0x52, 0x14, 0x41}, 6, 0},
    {0xC4, (uint8_t[]){0x63, 0x36, 0x52, 0x25, 0x41, 0x14}, 6, 0},
    {0xC5, (uint8_t[]){0x90}, 1, 0},
    {0xC6, (uint8_t[]){0x06, 0x00, 0x23, 0x00, 0x02, 0x17, 0x04, 0x17,
                       0x04, 0x17, 0x04, 0x17, 0x04, 0x17, 0x04, 0x17}, 16, 0},
    {0xD0, (uint8_t[]){0x80}, 1, 0},
    {0xD8, (uint8_t[]){0x43, 0x05}, 2, 0},

    /* Page 0x51: Power supply, VCOM, pixel amplifier */
    {0xF0, (uint8_t[]){0x51}, 1, 0},
    {0xB3, (uint8_t[]){0x20, 0x20}, 2, 0},
    {0xB4, (uint8_t[]){0x66}, 1, 0},
    {0xB5, (uint8_t[]){0x66}, 1, 0},
    {0xB9, (uint8_t[]){0x47, 0x3B}, 2, 0},
    {0xBA, (uint8_t[]){0x13, 0x13, 0x13}, 3, 0},
    {0xBB, (uint8_t[]){0x83, 0x13}, 2, 0},
    {0xBC, (uint8_t[]){0x03, 0x03}, 2, 0},
    {0xBD, (uint8_t[]){0x15, 0x15}, 2, 0},
    {0xBE, (uint8_t[]){0x10}, 1, 0},
    {0xC0, (uint8_t[]){0x1F}, 1, 0},
    {0xC1, (uint8_t[]){0x30, 0x30, 0x30}, 3, 0},
    {0xC2, (uint8_t[]){0x09}, 1, 0},
    {0xC3, (uint8_t[]){0x07, 0xBB}, 2, 0},
    {0xC4, (uint8_t[]){0x00}, 1, 0},
    {0xC9, (uint8_t[]){0xFF, 0xFF, 0x01, 0x01}, 4, 0},
    {0xCB, (uint8_t[]){0x23}, 1, 0},
    {0xCC, (uint8_t[]){0x00, 0x22, 0x70, 0x94, 0x94, 0x00, 0x00}, 7, 0},
    {0xCD, (uint8_t[]){0x00, 0x00, 0x00, 0x14}, 4, 0},
    {0xCF, (uint8_t[]){0x1E, 0x22}, 2, 0},
    {0xD0, (uint8_t[]){0x04, 0x09, 0x0E, 0x09, 0x0E, 0x13, 0x13, 0x18, 0x18, 0x01}, 10, 0},
    {0xD1, (uint8_t[]){0x0F, 0x2F}, 2, 0},
    {0xD2, (uint8_t[]){0x00, 0x04, 0x00, 0x00, 0x00, 0x00, 0x00}, 7, 0},
    {0xD3, (uint8_t[]){0x73, 0x65}, 2, 0},
    {0xD4, (uint8_t[]){0x2F, 0x1F, 0x1F, 0x2F, 0x1F, 0x1F, 0x1F, 0x22, 0x01}, 9, 0},
    {0xD6, (uint8_t[]){0xA0, 0x55, 0x55, 0x00}, 4, 0},
    {0xD7, (uint8_t[]){0xA0, 0x55, 0x55, 0x00}, 4, 0},
    {0xD8, (uint8_t[]){0xA8, 0xAA, 0x55, 0x00}, 4, 0},

    /* Page 0x52: Gamma correction tables */
    {0xF0, (uint8_t[]){0x52}, 1, 0},
    {0xB0, (uint8_t[]){0x01, 0x4A, 0xB5}, 3, 0},
    {0xBA, (uint8_t[]){0xAA, 0xAE, 0xDA, 0xDA, 0xDA}, 5, 0},
    {0xB9, (uint8_t[]){0x55, 0x93, 0xA7, 0xB8, 0xD8, 0xA9, 0xF4, 0x0E,
                       0x27, 0x3E, 0xAA, 0x55, 0x6C, 0x82, 0x99}, 15, 0},
    {0xB8, (uint8_t[]){0x00, 0x00, 0xD3, 0xD7, 0xE2, 0x54, 0xF1, 0x0C,
                       0x23, 0x37, 0x55, 0x48, 0x58, 0x66, 0x7E}, 15, 0},
    {0xB7, (uint8_t[]){0xAA, 0x5D, 0x84, 0x84, 0x84}, 5, 0},
    {0xB6, (uint8_t[]){0x55, 0x60, 0x72, 0x82, 0x9F, 0x55, 0xB9, 0xD0,
                       0xE6, 0xFB, 0xAA, 0x0F, 0x24, 0x36, 0x4A}, 15, 0},
    {0xB5, (uint8_t[]){0x00, 0x00, 0xCE, 0xD0, 0xD4, 0x40, 0xDB, 0xEC,
                       0xFD, 0x0E, 0x55, 0x1D, 0x2B, 0x37, 0x4D}, 15, 0},
    {0xB4, (uint8_t[]){0xAA, 0x6F, 0x9B, 0x9B, 0x9B}, 5, 0},
    {0xB3, (uint8_t[]){0x55, 0x64, 0x76, 0x86, 0xA4, 0x95, 0xBE, 0xD7,
                       0xEE, 0x04, 0xAA, 0x1A, 0x30, 0x45, 0x5B}, 15, 0},
    {0xB2, (uint8_t[]){0x00, 0x00, 0x9D, 0xA2, 0xB2, 0x40, 0xC3, 0xE2,
                       0xF9, 0x0D, 0x55, 0x1D, 0x2B, 0x38, 0x4F}, 15, 0},

    /* Page 0x53: TCON sequencing */
    {0xF0, (uint8_t[]){0x53}, 1, 0},
    {0xC1, (uint8_t[]){0x90, 0x09, 0x88, 0x30, 0x73, 0x07, 0x66, 0x20, 0x02}, 9, 0},
    {0xC2, (uint8_t[]){0x22, 0x30, 0x03, 0x44, 0x00, 0x77, 0x60, 0x06, 0x55}, 9, 0},
    {0xB1, (uint8_t[]){0xA3, 0x00, 0x00, 0x05, 0x00, 0x00, 0x00, 0x00}, 8, 0},
    {0xB2, (uint8_t[]){0x22, 0x00, 0x00, 0x01, 0x00, 0x00, 0xA7, 0xA7}, 8, 0},
    {0xB5, (uint8_t[]){0x23, 0x80, 0x00, 0x01, 0x00, 0x3F, 0x30}, 7, 0},
    {0xB6, (uint8_t[]){0x21, 0x80, 0x00, 0x01, 0x00, 0x3F, 0x30}, 7, 0},
    {0xB7, (uint8_t[]){0x22, 0x80, 0x00, 0x00, 0xA7, 0x00, 0x11}, 7, 0},
    {0xB8, (uint8_t[]){0x21, 0x80, 0x00, 0x00, 0xA7, 0x00, 0x11}, 7, 0},

    /* Page 0x54: Source/gate driver levels */
    {0xF0, (uint8_t[]){0x54}, 1, 0},
    {0xB8, (uint8_t[]){0x00, 0x00, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x40, 0x00}, 9, 0},
    {0xB9, (uint8_t[]){0x00, 0x40, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x00, 0x00}, 9, 0},
    {0xBA, (uint8_t[]){0x00, 0x20, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x20, 0x00}, 9, 0},
    {0xBB, (uint8_t[]){0x00, 0x00, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x40, 0x00}, 9, 0},
    {0xBC, (uint8_t[]){0x00, 0x40, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x00, 0x00}, 9, 0},
    {0xBD, (uint8_t[]){0x00, 0x20, 0x00, 0x00, 0xC0, 0x00, 0x00, 0x20, 0x00}, 9, 0},
    {0xBE, (uint8_t[]){0x20, 0x04, 0x02}, 3, 0},
    {0xBF, (uint8_t[]){0x12, 0x14, 0x00}, 3, 0},
    {0xC0, (uint8_t[]){0x00, 0x24, 0x02}, 3, 0},
    {0xC1, (uint8_t[]){0x22, 0x04, 0x00}, 3, 0},
    {0xC2, (uint8_t[]){0x10, 0x14, 0x02}, 3, 0},
    {0xC3, (uint8_t[]){0x02, 0x24, 0x00}, 3, 0},

    /* Page 0x55: Additional display/power settings */
    {0xF0, (uint8_t[]){0x55}, 1, 0},
    {0xB0, (uint8_t[]){0x00, 0x00, 0x61, 0x00, 0x62, 0x00, 0x11, 0x5E,
                       0x62, 0xBF, 0x01, 0x00}, 12, 0},
    {0xB1, (uint8_t[]){0x15, 0x09}, 2, 0},
    {0xB2, (uint8_t[]){0x10, 0x43, 0x65, 0x87, 0xA9, 0xCB, 0xDC, 0xED,
                       0xEE, 0xFF, 0x1F, 0x53, 0x97, 0xCB, 0xFE, 0xFF}, 16, 0},
    {0xB3, (uint8_t[]){0xAD, 0x58, 0x03, 0xDF, 0x7B, 0x04, 0xCF, 0x48,
                       0xF0, 0x5A, 0xF0, 0x4A, 0xEF, 0x18, 0xAF, 0xF2}, 16, 0},
    {0xB4, (uint8_t[]){0x3B, 0xBF, 0xF2, 0x19, 0x6E, 0xCF, 0xF2, 0xF7,
                       0x2C, 0x5E, 0x9F, 0xBF, 0xD0, 0xE2, 0xE3, 0xF4}, 16, 0},
    {0xB5, (uint8_t[]){0xF4, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
                       0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00}, 16, 0},
    {0xB6, (uint8_t[]){0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}, 16, 0},
    {0xB7, (uint8_t[]){0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}, 16, 0},
    {0xB8, (uint8_t[]){0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}, 16, 0},
    {0xB9, (uint8_t[]){0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0}, 12, 0},

    /* Wake-up and display on */
    {0x11, NULL, 0, 120},
    {0x13, NULL, 0, 10},
    {0x29, NULL, 0, 20},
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
    vTaskDelay(pdMS_TO_TICKS(10));
#endif
    err = charm_exp_update_outputs(exp, CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N, 0u);
#if defined(ESP_PLATFORM)
    if (err == ESP_OK) {
        vTaskDelay(pdMS_TO_TICKS(120));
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

    const spi_bus_config_t bus_cfg = CO5300_PANEL_BUS_QSPI_CONFIG(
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

    esp_lcd_panel_io_spi_config_t io_cfg = CO5300_PANEL_IO_QSPI_CONFIG(CHARM_GPIO_OLED_CS_N, NULL, NULL);
    io_cfg.pclk_hz = CHARM_OLED_QSPI_HZ;
    if (esp_lcd_new_panel_io_spi(CHARM_OLED_SPI_HOST, &io_cfg, &s_io) != ESP_OK) {
        return NULL;
    }

    co5300_vendor_config_t vendor_cfg = {
        .init_cmds = s_ch13620_init,
        .init_cmds_size = sizeof(s_ch13620_init) / sizeof(s_ch13620_init[0]),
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

    i2c_master_bus_handle_t i2c_bus = board_charm_i2c0_bus_handle();
    if (i2c_bus) {
        const esp_lcd_touch_config_t tp_cfg = {
            .x_max = CHARM_OLED_H_RES - 1,
            .y_max = CHARM_OLED_V_RES - 1,
            .rst_gpio_num = GPIO_NUM_NC,
            .int_gpio_num = GPIO_NUM_NC, /* Routed via U15 P1.3 EXP_INT_N */
            .levels = { .reset = 0, .interrupt = 0 },
        };
        esp_lcd_panel_io_handle_t tp_io = NULL;
        esp_lcd_panel_io_i2c_config_t tp_io_cfg = ESP_LCD_TOUCH_IO_I2C_CST816S_CONFIG();
        tp_io_cfg.transaction_timeout_ms = 100;
        touch_init_ctx_t init_ctx = {
            .tp_io = NULL,
            .tp_cfg = &tp_cfg,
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
                ESP_LOGW(TAG, "CST816D touch unavailable; continuing display-only");
            }
        } else {
            ESP_LOGW(TAG, "CST816D panel IO unavailable; continuing display-only");
        }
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
    if (s_io) {
        esp_lcd_panel_io_tx_param(s_io, (0x02 << 24) | ((sleep ? 0x10 : 0x11) << 8), NULL, 0);
    }
}

void charm_display_panel_sleep(bool sleep)
{
    muse_lcd_bands_run(send_sleep_cb, &sleep);
    vTaskDelay(pdMS_TO_TICKS(120));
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
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    if (exp && exp->initialized) {
        (void)charm_display_set_power_rails(exp, false);
    }
}
#endif
