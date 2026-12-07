/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include <stddef.h>
#include <stdint.h>

#if defined(ESP_PLATFORM)
#include "esp_err.h"
#else
typedef int esp_err_t;
#ifndef ESP_OK
#define ESP_OK 0
#define ESP_FAIL -1
#define ESP_ERR_INVALID_ARG 0x102
#define ESP_ERR_INVALID_STATE 0x103
#define ESP_ERR_TIMEOUT 0x107
#define ESP_ERR_NOT_FOUND 0x105
#define ESP_ERR_NO_MEM 0x101
#define ESP_ERR_NOT_SUPPORTED 0x106
#define ESP_ERR_NOT_FINISHED 0x108
#endif
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* Minimal 7-bit I2C transfer seam shared across ESP-IDF and host unit tests. */
typedef struct {
    esp_err_t (*write)(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len);
    esp_err_t (*write_read)(void *ctx, uint8_t addr7,
                            const uint8_t *tx, size_t tx_len,
                            uint8_t *rx, size_t rx_len);
    void *ctx;
} charm_i2c_ops_t;

#ifdef __cplusplus
}
#endif
