/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared SPI3_HOST bus ownership & arbitration across U16 (HX6538 SSCMA CAM1,
 * CS=GPIO10) and J7 (top-edge bare SPI FP1 strip, CS=GPIO12).
 * SPI2_HOST is dedicated exclusively to DISP1 CO5300 QSPI AMOLED.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_SPI3_DEV_NONE = 0,
    CHARM_SPI3_DEV_CAM = 1,
    CHARM_SPI3_DEV_FP = 2,
} charm_spi3_dev_t;

typedef struct {
    bool initialized;
    charm_spi3_dev_t active_owner;
    uint32_t lock_depth;
    uint32_t max_transfer_sz;
    void *mutex;
} charm_spi3_state_t;

esp_err_t charm_spi3_init(void);
void charm_spi3_deinit(void);

/* Exclusive bus lock for multi-step transactions (SSCMA frame or FP1 SPI). */
esp_err_t charm_spi3_acquire(charm_spi3_dev_t dev, uint32_t timeout_ms);
esp_err_t charm_spi3_release(charm_spi3_dev_t dev);
charm_spi3_dev_t charm_spi3_current_owner(void);
bool charm_spi3_is_initialized(void);

#ifdef __cplusplus
}
#endif
