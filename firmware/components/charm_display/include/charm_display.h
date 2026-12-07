/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Charm v5 3.7" 416x240 GDEY037T03-FT21 (UC8253) E-Paper Display + LEDC frontlight driver.
 * Arbitrates shared SPI2_HOST via charm_spi2_acquire(CHARM_SPI2_DEV_EPD).
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm.h"
#include "expander_pca9535.h"
#include "spi2_bus.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_EPD_FB_BYTES ((CHARM_EPD_WIDTH / 8u) * CHARM_EPD_HEIGHT)

typedef enum {
    CHARM_EPD_REFRESH_FULL = 0,
    CHARM_EPD_REFRESH_FAST = 1,
} charm_epd_refresh_mode_t;

typedef struct {
    esp_err_t (*write_cmd)(void *ctx, uint8_t cmd);
    esp_err_t (*write_data)(void *ctx, const uint8_t *data, size_t len);
    void (*set_rst_n)(void *ctx, bool high);
    esp_err_t (*wait_busy)(void *ctx, uint32_t timeout_ms);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_epd_transport_t;

typedef struct {
    charm_epd_transport_t transport;
    charm_exp_t *exp;
    uint8_t frontlight_pct;
    bool initialized;
    bool sleeping;
} charm_display_t;

/* Create default ESP-IDF SPI2 + GPIO + LEDC transport. */
esp_err_t charm_display_esp_transport_init(charm_epd_transport_t *out_transport, charm_exp_t *exp);
void charm_display_esp_transport_deinit(void);

esp_err_t charm_display_init(charm_display_t *disp,
                             charm_exp_t *exp,
                             const charm_epd_transport_t *transport);
void charm_display_deinit(charm_display_t *disp);

esp_err_t charm_display_push_frame(charm_display_t *disp,
                                   const uint8_t *fb_1bpp,
                                   size_t len,
                                   charm_epd_refresh_mode_t mode);
esp_err_t charm_display_clear(charm_display_t *disp, uint8_t fill_byte);
esp_err_t charm_display_sleep(charm_display_t *disp);

/* Frontlight gate (PCA9535 FL_EN + GPIO21 LEDC PWM 0..100%). */
esp_err_t charm_display_set_frontlight(charm_display_t *disp, uint8_t duty_pct);

/* Configure FreeInk BoardConfig::ACTIVE pins BEFORE muse_ui_start() / EInkDisplay::begin(). */
void charm_display_freeink_configure_board(void);

/* Helper: set a pixel (x in [0..415], y in [0..239], black=true/false). */
void charm_display_draw_pixel(uint8_t *fb_1bpp, uint16_t x, uint16_t y, bool black);

/* Rotate 416x240 landscape 1bpp framebuffer -> 240x416 UC8253 controller RAM. */
void charm_display_rotate_416x240_to_uc8253(const uint8_t *fb_landscape,
                                            uint8_t *ram_portrait);

#ifdef __cplusplus
}
#endif
