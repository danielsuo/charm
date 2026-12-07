/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared SPI2_HOST (FSPI) bus ownership & arbitration across EPD1 (UC8253),
 * J4 (microSD SDSPI), and U16 (HX6538 SSCMA).
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm.h"
#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_SPI2_DEV_NONE = 0,
    CHARM_SPI2_DEV_EPD = 1,
    CHARM_SPI2_DEV_SD = 2,
    CHARM_SPI2_DEV_CAM = 3,
} charm_spi2_dev_t;

typedef struct {
    bool initialized;
    charm_spi2_dev_t active_owner;
    uint32_t lock_depth;
    uint32_t max_transfer_sz;
    void *mutex;
} charm_spi2_state_t;

esp_err_t charm_spi2_init(void);
void charm_spi2_deinit(void);

/* Exclusive bus lock for multi-step transactions (e.g., SSCMA or EPD frame). */
esp_err_t charm_spi2_acquire(charm_spi2_dev_t dev, uint32_t timeout_ms);
esp_err_t charm_spi2_release(charm_spi2_dev_t dev);
charm_spi2_dev_t charm_spi2_current_owner(void);
bool charm_spi2_is_initialized(void);

#ifdef __cplusplus
}
#endif
