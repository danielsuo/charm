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

esp_err_t charm_exp_init(charm_exp_t *exp, const charm_i2c_ops_t *i2c, uint8_t addr7)
{
    if (!exp || !i2c || !i2c->write || !i2c->write_read) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(exp, 0, sizeof(*exp));
    exp->i2c = *i2c;
    exp->addr7 = addr7 ? addr7 : CHARM_I2C_ADDR_PCA9535;
    exp->out_shadow = CHARM_EXP_BOOT_OUTPUT_STATE;

#if defined(ESP_PLATFORM)
    exp->lock = xSemaphoreCreateMutex();
    if (!exp->lock) {
        return ESP_ERR_NO_MEM;
    }
#endif

    /* Critical boot order: write Output=0 and Polarity=0 BEFORE switching Config
     * outputs out of Hi-Z POR so rails (MODEM_EN, CAM_PWR_EN, DISP_PWR_EN,
     * FP_PWR_EN) never glitch HIGH during bring-up. */
    esp_err_t err = write_u16_reg(exp, PCA9535_REG_OUTPUT0, exp->out_shadow);
    if (err == ESP_OK) {
        err = write_u16_reg(exp, PCA9535_REG_POL0, 0x0000u);
    }
    if (err == ESP_OK) {
        err = write_u16_reg(exp, PCA9535_REG_CONFIG0, CHARM_EXP_INPUT_MASK);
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
    uint16_t masked_set = set_mask & CHARM_EXP_OUTPUT_MASK;
    uint16_t masked_clear = clear_mask & CHARM_EXP_OUTPUT_MASK;

    exp_lock_take(exp);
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

uint16_t charm_exp_get_output_shadow(const charm_exp_t *exp)
{
    return exp ? exp->out_shadow : 0u;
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
        uint16_t prev = exp->inputs_valid ? exp->last_inputs : cur;
        uint16_t diff = (uint16_t)((cur ^ prev) & CHARM_EXP_INPUT_MASK);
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

esp_err_t charm_exp_prepare_sleep(charm_exp_t *exp, bool keep_touch_rst)
{
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint16_t clear = CHARM_EXP_CAM_PWR_EN | CHARM_EXP_MODEM_EN |
                     CHARM_EXP_MODEM_RST_CTL | CHARM_EXP_FP_PWR_EN |
                     CHARM_EXP_AMP_SD_N;
    if (!keep_touch_rst) {
        /* Drop DISP_PWR_EN, LCD_RST_N, and TP_RST_N together so U24 never back-powers CST9220. */
        clear |= CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N;
    }
    return charm_exp_update_outputs(exp, 0u, clear);
}
