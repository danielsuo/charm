/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Charm v6 1.78" 368x448 DO0180FMST08 (SH8601 + FT3168 V1 / CO5300 + CST820 V2) QSPI AMOLED driver.
 *   - Panel power: U15 PCA9535AHF P0.5 (CHARM_EXP_DISP_PWR_EN) -> U24 TPS22916
 *   - Panel reset: U15 P0.0 (CHARM_EXP_LCD_RST_N, J4 Pin 1)
 *   - Touch reset: U15 P0.1 (CHARM_EXP_TP_RST_N, J4 Pin 14)
 *   - Dedicated SPI2_HOST QSPI @ 40 MHz (GPIO4..9) + U25 Ch2 FT3168 (0x38) / CST820 (0x15)
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"

#if defined(ESP_PLATFORM)
#include "lvgl.h"
#endif

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_OLED_DRAW_BUF_LINES 112u
#define CHARM_OLED_CHUNK_BYTES    ((size_t)CHARM_OLED_H_RES * 8u * 2u)

typedef struct {
    charm_exp_t *exp;
    uint8_t brightness_pct;
    bool powered;
    bool sleeping;
    bool paused;
} charm_display_t;

/* Pure host-testable SH8601/CO5300 alignment, x_gap & brightness helpers. */
void charm_display_round_window(int32_t *x1, int32_t *y1, int32_t *x2, int32_t *y2);
uint16_t charm_display_x_gap_for_touch(charm_touch_ic_t ic);
uint8_t charm_display_brightness_to_reg(int pct);
esp_err_t charm_display_set_power_rails(charm_exp_t *exp, bool on);
esp_err_t charm_display_reset_panel_and_touch(charm_exp_t *exp);

#if defined(ESP_PLATFORM)
lv_display_t *charm_display_start(lv_indev_t **touch_out);
bool charm_display_lock(int timeout_ms);
void charm_display_unlock(void);
void charm_display_set_brightness(int pct);
void charm_display_panel_sleep(bool sleep);
void charm_display_pause(bool pause);
void charm_display_safe_off(void);
#endif

#ifdef __cplusplus
}
#endif
