/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "spi3_bus.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "charm.spi3";
#endif

static charm_spi3_state_t s_spi3 = {
    .initialized = false,
    .active_owner = CHARM_SPI3_DEV_NONE,
    .lock_depth = 0,
    .max_transfer_sz = 4096u,
    .mutex = NULL,
};

esp_err_t charm_spi3_init(void)
{
    if (s_spi3.initialized) {
        return ESP_OK;
    }

#if defined(ESP_PLATFORM)
    s_spi3.mutex = xSemaphoreCreateRecursiveMutex();
    if (!s_spi3.mutex) {
        return ESP_ERR_NO_MEM;
    }

    const spi_bus_config_t bus_cfg = {
        .mosi_io_num = CHARM_GPIO_SPI3_MOSI,
        .miso_io_num = CHARM_GPIO_SPI3_MISO,
        .sclk_io_num = CHARM_GPIO_SPI3_SCLK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = (int)s_spi3.max_transfer_sz,
    };
    esp_err_t err = spi_bus_initialize(CHARM_AUX_SPI_HOST, &bus_cfg, SPI_DMA_CH_AUTO);
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        ESP_LOGE(TAG, "spi_bus_initialize(SPI3) failed: %s", esp_err_to_name(err));
        vSemaphoreDelete((SemaphoreHandle_t)s_spi3.mutex);
        s_spi3.mutex = NULL;
        return err;
    }
#endif

    s_spi3.active_owner = CHARM_SPI3_DEV_NONE;
    s_spi3.lock_depth = 0;
    s_spi3.initialized = true;
    return ESP_OK;
}

void charm_spi3_deinit(void)
{
    if (!s_spi3.initialized) {
        return;
    }
#if defined(ESP_PLATFORM)
    spi_bus_free(CHARM_AUX_SPI_HOST);
    if (s_spi3.mutex) {
        vSemaphoreDelete((SemaphoreHandle_t)s_spi3.mutex);
        s_spi3.mutex = NULL;
    }
#endif
    s_spi3.active_owner = CHARM_SPI3_DEV_NONE;
    s_spi3.lock_depth = 0;
    s_spi3.initialized = false;
}

esp_err_t charm_spi3_acquire(charm_spi3_dev_t dev, uint32_t timeout_ms)
{
    if (!s_spi3.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (dev != CHARM_SPI3_DEV_FP) {
        return ESP_ERR_INVALID_ARG;
    }

#if defined(ESP_PLATFORM)
    TickType_t ticks = (timeout_ms == UINT32_MAX) ? portMAX_DELAY : pdMS_TO_TICKS(timeout_ms);
    if (xSemaphoreTakeRecursive((SemaphoreHandle_t)s_spi3.mutex, ticks) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
#else
    (void)timeout_ms;
    if (s_spi3.active_owner != CHARM_SPI3_DEV_NONE && s_spi3.active_owner != dev) {
        return ESP_ERR_TIMEOUT;
    }
#endif

    s_spi3.active_owner = dev;
    s_spi3.lock_depth++;
    return ESP_OK;
}

esp_err_t charm_spi3_release(charm_spi3_dev_t dev)
{
    if (!s_spi3.initialized || s_spi3.lock_depth == 0 || s_spi3.active_owner != dev) {
        return ESP_ERR_INVALID_STATE;
    }

    s_spi3.lock_depth--;
    if (s_spi3.lock_depth == 0) {
        s_spi3.active_owner = CHARM_SPI3_DEV_NONE;
    }
#if defined(ESP_PLATFORM)
    xSemaphoreGiveRecursive((SemaphoreHandle_t)s_spi3.mutex);
#endif
    return ESP_OK;
}

charm_spi3_dev_t charm_spi3_current_owner(void)
{
    return s_spi3.active_owner;
}

bool charm_spi3_is_initialized(void)
{
    return s_spi3.initialized;
}
