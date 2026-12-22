/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "expander_pca9535.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#endif

static void exp_lock_take(charm_exp_t *exp)
{
#if defined(ESP_PLATFORM)
    if (exp->lock) {
        xSemaphoreTake((SemaphoreHandle_t)exp->lock, portMAX_DELAY);
    }
#else
    (void)exp;
#endif
}

static void exp_lock_give(charm_exp_t *exp)
{
#if defined(ESP_PLATFORM)
    if (exp->lock) {
        xSemaphoreGive((SemaphoreHandle_t)exp->lock);
    }
#else
    (void)exp;
#endif
}

static esp_err_t write_u16_reg(const charm_exp_t *exp, uint8_t reg, uint16_t val)
{
    uint8_t buf[3] = {
        reg,
        (uint8_t)(val & 0xFFu),
        (uint8_t)((val >> 8) & 0xFFu),
    };
    return exp->i2c.write(exp->i2c.ctx, exp->addr7, buf, sizeof(buf));
}

static esp_err_t read_u16_reg(const charm_exp_t *exp, uint8_t reg, uint16_t *out)
{
    uint8_t buf[2] = {0, 0};
    esp_err_t err = exp->i2c.write_read(exp->i2c.ctx, exp->addr7, &reg, 1, buf, sizeof(buf));
    if (err != ESP_OK) {
        return err;
    }
    *out = (uint16_t)buf[0] | ((uint16_t)buf[1] << 8);
    return ESP_OK;
}

esp_err_t charm_exp_init_cfg(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                             uint8_t addr7, uint16_t output_mask,
                             uint16_t boot_output_state)
{
    if (!exp || !i2c || !i2c->write || !i2c->write_read) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(exp, 0, sizeof(*exp));
    exp->i2c = *i2c;
    exp->addr7 = addr7 ? addr7 : CHARM_I2C_ADDR_PCA9535;
    exp->open_drain_mask = (exp->addr7 == CHARM_I2C_ADDR_PCA9535_2)
                               ? (uint16_t)(CHARM_EXP2_OPEN_DRAIN_MASK & ~output_mask)
                               : 0u;
    exp->output_mask = output_mask;
    exp->out_shadow = (uint16_t)(boot_output_state & output_mask & ~exp->open_drain_mask);

#if defined(ESP_PLATFORM)
    exp->lock = xSemaphoreCreateMutex();
    if (!exp->lock) {
        return ESP_ERR_NO_MEM;
    }
#endif

    /* Critical boot order: write Output and Polarity=0 BEFORE switching Config
     * outputs out of Hi-Z POR so rails never glitch during bring-up.
     * Rev A.1d (P1-FW-1): U26 stays powered from +3V3 across ESP32-S3 deep sleep and MCU resets;
     * if CHG_CE (P1.1) was already configured as an output (CONFIG bit == 0) and latched HIGH
     * (43.0 C thermal inhibit active), OR if either CONFIG/OUTPUT read NACKs so the prior latch
     * state cannot be confirmed, fail-closed by forcing CHG_CE HIGH so wakeups never glitch LOW
     * to re-enable BQ24074 charging above 43 C or drop 43/40 C hysteresis. */
    if (exp->addr7 == CHARM_I2C_ADDR_PCA9535_2 && (exp->output_mask & CHARM_EXP2_CHG_CE) != 0u) {
        uint16_t prev_cfg = 0xFFFFu;
        uint16_t prev_out = 0x0000u;
        esp_err_t cfg_err = read_u16_reg(exp, PCA9535_REG_CONFIG0, &prev_cfg);
        esp_err_t out_err = (cfg_err == ESP_OK)
                                ? read_u16_reg(exp, PCA9535_REG_OUTPUT0, &prev_out)
                                : cfg_err;
        if (cfg_err != ESP_OK || out_err != ESP_OK) {
            exp->out_shadow |= CHARM_EXP2_CHG_CE;
        } else if ((prev_cfg & CHARM_EXP2_CHG_CE) == 0u && (prev_out & CHARM_EXP2_CHG_CE) != 0u) {
            exp->out_shadow |= CHARM_EXP2_CHG_CE;
        }
    }
    uint16_t input_mask = (uint16_t)(~exp->output_mask);
    esp_err_t err = write_u16_reg(exp, PCA9535_REG_OUTPUT0, exp->out_shadow);
    if (err == ESP_OK) {
        err = write_u16_reg(exp, PCA9535_REG_POL0, 0x0000u);
    }
    if (err == ESP_OK) {
        err = write_u16_reg(exp, PCA9535_REG_CONFIG0, input_mask);
    }
    if (err != ESP_OK) {
        charm_exp_deinit(exp);
        return err;
    }

    exp->initialized = true;
    uint16_t initial_in = 0;
    if (charm_exp_read_inputs(exp, &initial_in) == ESP_OK) {
        exp->last_inputs = initial_in;
        exp->inputs_valid = true;
    }
    return ESP_OK;
}

esp_err_t charm_exp_init(charm_exp_t *exp, const charm_i2c_ops_t *i2c, uint8_t addr7)
{
    uint8_t resolved = addr7 ? addr7 : CHARM_I2C_ADDR_PCA9535;
    if (resolved == CHARM_I2C_ADDR_PCA9535_2) {
        return charm_exp_init_cfg(exp, i2c, resolved,
                                  CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE);
    }
    return charm_exp_init_cfg(exp, i2c, resolved,
                              CHARM_EXP_OUTPUT_MASK, CHARM_EXP_BOOT_OUTPUT_STATE);
}

void charm_exp_deinit(charm_exp_t *exp)
{
    if (!exp) {
        return;
    }
#if defined(ESP_PLATFORM)
    if (exp->lock) {
        vSemaphoreDelete((SemaphoreHandle_t)exp->lock);
        exp->lock = NULL;
    }
#endif
    exp->initialized = false;
    exp->inputs_valid = false;
}

esp_err_t charm_exp_update_outputs(charm_exp_t *exp, uint16_t set_mask, uint16_t clear_mask)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }

    exp_lock_take(exp);
    /* Read output_mask under lock and exclude open_drain_mask from set_mask so simulated
     * open-drain pins (e.g. U26 P0.3 GNSS_RST_N) can never be driven push-pull HIGH. */
    uint16_t masked_set = (uint16_t)(set_mask & exp->output_mask & ~exp->open_drain_mask);
    uint16_t masked_clear = (uint16_t)(clear_mask & exp->output_mask);
    uint16_t next = (uint16_t)((exp->out_shadow & ~masked_clear) | masked_set);
    esp_err_t err = ESP_OK;
    if (next != exp->out_shadow) {
        err = write_u16_reg(exp, PCA9535_REG_OUTPUT0, next);
        if (err == ESP_OK) {
            exp->out_shadow = next;
        }
    }
    exp_lock_give(exp);
    return err;
}

esp_err_t charm_exp_set_pin(charm_exp_t *exp, uint16_t mask, bool high)
{
    return charm_exp_update_outputs(exp, high ? mask : 0u, high ? 0u : mask);
}

esp_err_t charm_exp_set_open_drain_low(charm_exp_t *exp, uint16_t mask, bool drive_low)
{
    if (!exp || !exp->initialized || mask == 0u) {
        return ESP_ERR_INVALID_ARG;
    }
    exp_lock_take(exp);
    if ((mask & ~exp->open_drain_mask) != 0u) {
        exp_lock_give(exp);
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t err = ESP_OK;
    /* Ensure output latch bit is 0 BEFORE enabling output driver so pin never drives HIGH. */
    uint16_t next_out = (uint16_t)(exp->out_shadow & ~mask);
    if (next_out != exp->out_shadow) {
        err = write_u16_reg(exp, PCA9535_REG_OUTPUT0, next_out);
        if (err == ESP_OK) {
            exp->out_shadow = next_out;
        }
    }
    uint16_t next_mask = drive_low ? (uint16_t)(exp->output_mask | mask)
                                   : (uint16_t)(exp->output_mask & ~mask);
    if (err == ESP_OK && next_mask != exp->output_mask) {
        err = write_u16_reg(exp, PCA9535_REG_CONFIG0, (uint16_t)(~next_mask));
        if (err == ESP_OK) {
            exp->output_mask = next_mask;
        }
    }
    exp_lock_give(exp);
    return err;
}

uint16_t charm_exp_get_output_shadow(const charm_exp_t *exp)
{
    return exp ? exp->out_shadow : 0u;
}

uint16_t charm_exp_get_output_mask(const charm_exp_t *exp)
{
    return exp ? exp->output_mask : 0u;
}

esp_err_t charm_exp_read_outputs(charm_exp_t *exp, uint16_t *out_outputs)
{
    if (!exp || !exp->initialized || !out_outputs) {
        return ESP_ERR_INVALID_ARG;
    }
    exp_lock_take(exp);
    uint16_t val = 0u;
    esp_err_t err = read_u16_reg(exp, PCA9535_REG_OUTPUT0, &val);
    if (err == ESP_OK) {
        *out_outputs = val;
    }
    exp_lock_give(exp);
    return err;
}

esp_err_t charm_exp_force_write_outputs(charm_exp_t *exp)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    exp_lock_take(exp);
    esp_err_t err = write_u16_reg(exp, PCA9535_REG_OUTPUT0, exp->out_shadow);
    exp_lock_give(exp);
    return err;
}

esp_err_t charm_exp_read_inputs(charm_exp_t *exp, uint16_t *out_inputs)
{
    if (!exp || !exp->initialized || !out_inputs) {
        return ESP_ERR_INVALID_ARG;
    }
    exp_lock_take(exp);
    uint16_t val = 0;
    esp_err_t err = read_u16_reg(exp, PCA9535_REG_INPUT0, &val);
    if (err == ESP_OK) {
        *out_inputs = val;
    }
    exp_lock_give(exp);
    return err;
}

esp_err_t charm_exp_poll_changes(charm_exp_t *exp, uint16_t *out_inputs,
                                 uint16_t *out_rising, uint16_t *out_falling)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    exp_lock_take(exp);
    uint16_t cur = 0;
    esp_err_t err = read_u16_reg(exp, PCA9535_REG_INPUT0, &cur);
    if (err == ESP_OK) {
        uint16_t input_mask = (uint16_t)(~exp->output_mask);
        uint16_t prev = exp->inputs_valid ? exp->last_inputs : cur;
        uint16_t diff = (uint16_t)((cur ^ prev) & input_mask);
        if (out_rising) {
            *out_rising = (uint16_t)(diff & cur);
        }
        if (out_falling) {
            *out_falling = (uint16_t)(diff & prev);
        }
        if (out_inputs) {
            *out_inputs = cur;
        }
        exp->last_inputs = cur;
        exp->inputs_valid = true;
    }
    exp_lock_give(exp);
    return err;
}

esp_err_t charm_exp_buttons_poll(charm_exp_t *exp2,
                                 charm_exp_btn_debounce_t *db,
                                 uint16_t watch_mask,
                                 uint16_t *out_pressed_edges,
                                 uint16_t *out_released_edges)
{
    if (!exp2 || !exp2->initialized || !db) {
        return ESP_ERR_INVALID_ARG;
    }
    if (out_pressed_edges) {
        *out_pressed_edges = 0u;
    }
    if (out_released_edges) {
        *out_released_edges = 0u;
    }
    uint16_t inputs = 0;
    esp_err_t err = charm_exp_read_inputs(exp2, &inputs);
    if (err != ESP_OK) {
        return err;
    }
    /* Active-LOW: pressed bit = 1 when input pin reads 0. */
    uint16_t raw_pressed = (uint16_t)((~inputs) & watch_mask);
    if (!db->seeded) {
        db->pressed_mask = raw_pressed;
        db->candidate_mask = raw_pressed;
        db->stable_ticks = 0u;
        db->seeded = true;
        return ESP_OK;
    }
    if (raw_pressed == db->candidate_mask) {
        if (db->stable_ticks < 2u) {
            db->stable_ticks++;
        }
    } else {
        db->candidate_mask = raw_pressed;
        db->stable_ticks = 1u;
    }
    if (db->stable_ticks >= 2u && db->candidate_mask != db->pressed_mask) {
        uint16_t diff = (uint16_t)(db->candidate_mask ^ db->pressed_mask);
        if (out_pressed_edges) {
            *out_pressed_edges = (uint16_t)(diff & db->candidate_mask);
        }
        if (out_released_edges) {
            *out_released_edges = (uint16_t)(diff & db->pressed_mask);
        }
        db->pressed_mask = db->candidate_mask;
    }
    return ESP_OK;
}

bool charm_exp_buttons_debounce_pending(const charm_exp_btn_debounce_t *db)
{
    return db && db->seeded && db->candidate_mask != db->pressed_mask;
}

int charm_exp_buttons_wait_timeout_ms(const charm_exp_btn_debounce_t *db, int requested_ms)
{
    if (!charm_exp_buttons_debounce_pending(db)) {
        return requested_ms;
    }
    if (requested_ms < 0 || requested_ms > CHARM_EXP_BTN_DEBOUNCE_WAIT_MS) {
        return CHARM_EXP_BTN_DEBOUNCE_WAIT_MS;
    }
    return requested_ms;
}

esp_err_t charm_exp_prepare_sleep(charm_exp_t *exp, bool keep_touch_rst)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint16_t clear = CHARM_EXP_CAM_PWR_EN | CHARM_EXP_MODEM_EN |
                     CHARM_EXP_MODEM_RST_CTL | CHARM_EXP_GNSS_PWR_EN |
                     CHARM_EXP_AMP_SD_N;
    if (!keep_touch_rst) {
        /* Drop DISP_PWR_EN, LCD_RST_N, and TP_RST_N together so U24 never back-powers FT3168/CST820. */
        clear |= CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N;
    }
    return charm_exp_update_outputs(exp, 0u, clear);
}

esp_err_t charm_exp_prepare_sleep2(charm_exp_t *exp2)
{
    if (!exp2 || !exp2->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Release open-drain GNSS_RST_N to Hi-Z (0 uA into U29 internal RSTN PU, R67 DNP); drop
     * modem/RF-switch/camera control lines LOW; keep I2C_MUX_RST_N HIGH (0 uA across R75);
     * preserve CHG_CE (P1.1: 0 by default = charge enabled, or 1 if thermal inhibit active). */
    esp_err_t err_od = charm_exp_set_open_drain_low(exp2, CHARM_EXP2_GNSS_RST_N, false);
    esp_err_t err_out = charm_exp_update_outputs(
        exp2,
        CHARM_EXP2_I2C_MUX_RST_N,
        CHARM_EXP2_MODEM_PWRKEY_CTL |
        CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N | CHARM_EXP2_RF_SW_GNSS);
    return (err_od != ESP_OK) ? err_od : err_out;
}
