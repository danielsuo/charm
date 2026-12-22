/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Dual PCA9535AHF,128 (U15 @ 0x20 + U26 @ 0x21) 16-bit I2C GPIO expander driver.
 * Guarantees boot output states (0 for U15/U26 switched rails) are written
 * BEFORE Configuration direction registers switch outputs out of Hi-Z POR state.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

/* PCA9535AHF register addresses */
#define PCA9535_REG_INPUT0   0x00u
#define PCA9535_REG_INPUT1   0x01u
#define PCA9535_REG_OUTPUT0  0x02u
#define PCA9535_REG_OUTPUT1  0x03u
#define PCA9535_REG_POL0     0x04u
#define PCA9535_REG_POL1     0x05u
#define PCA9535_REG_CONFIG0  0x06u
#define PCA9535_REG_CONFIG1  0x07u

typedef struct {
    charm_i2c_ops_t i2c;
    uint8_t addr7;
    uint16_t output_mask;
    uint16_t open_drain_mask; /* Pins allowed in charm_exp_set_open_drain_low(); never driven push-pull HIGH */
    uint16_t out_shadow;
    uint16_t last_inputs;
    bool initialized;
    bool inputs_valid;
    void *lock;
} charm_exp_t;

/* 2-sample active-LOW debouncer for U26 SW1_TALK_N / SW2_SNAP_N. */
typedef struct {
    uint16_t pressed_mask;
    uint16_t candidate_mask;
    uint8_t stable_ticks;
    bool seeded;
} charm_exp_btn_debounce_t;

esp_err_t charm_exp_init_cfg(charm_exp_t *exp, const charm_i2c_ops_t *i2c,
                             uint8_t addr7, uint16_t output_mask,
                             uint16_t boot_output_state);
esp_err_t charm_exp_init(charm_exp_t *exp, const charm_i2c_ops_t *i2c, uint8_t addr7);
void charm_exp_deinit(charm_exp_t *exp);

/* Atomically set and clear output bits (restricted to exp->output_mask). */
esp_err_t charm_exp_update_outputs(charm_exp_t *exp, uint16_t set_mask, uint16_t clear_mask);
esp_err_t charm_exp_set_pin(charm_exp_t *exp, uint16_t mask, bool high);
/* Emulated open-drain pin control: drive_low=true forces output LOW; false switches pin to Hi-Z input (never drives HIGH). */
esp_err_t charm_exp_set_open_drain_low(charm_exp_t *exp, uint16_t mask, bool drive_low);
uint16_t charm_exp_get_output_shadow(const charm_exp_t *exp);
uint16_t charm_exp_get_output_mask(const charm_exp_t *exp);
/* Read hardware OUTPUT0/1 latch register and force-flush out_shadow to OUTPUT0/1 (for CHG_CE verification). */
esp_err_t charm_exp_read_outputs(charm_exp_t *exp, uint16_t *out_outputs);
esp_err_t charm_exp_force_write_outputs(charm_exp_t *exp);

/* Read all 16 input/port bits and optionally return rising/falling edge masks. */
esp_err_t charm_exp_read_inputs(charm_exp_t *exp, uint16_t *out_inputs);
esp_err_t charm_exp_poll_changes(charm_exp_t *exp, uint16_t *out_inputs,
                                 uint16_t *out_rising, uint16_t *out_falling);

#define CHARM_EXP_BTN_DEBOUNCE_WAIT_MS 10

/* Debounced active-LOW button edge helper for U26 (CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N). */
esp_err_t charm_exp_buttons_poll(charm_exp_t *exp2,
                                 charm_exp_btn_debounce_t *db,
                                 uint16_t watch_mask,
                                 uint16_t *out_pressed_edges,
                                 uint16_t *out_released_edges);
bool charm_exp_buttons_debounce_pending(const charm_exp_btn_debounce_t *db);
int charm_exp_buttons_wait_timeout_ms(const charm_exp_btn_debounce_t *db, int requested_ms);

/* Safe pre-sleep mask shutdown (drops all switched rails & amp). */
esp_err_t charm_exp_prepare_sleep(charm_exp_t *exp, bool keep_touch_rst);
esp_err_t charm_exp_prepare_sleep2(charm_exp_t *exp2);

#ifdef __cplusplus
}
#endif
