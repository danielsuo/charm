/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "spi2_bus.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/spi_master.h"
#include "esp_check.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "charm.spi2";
#endif

static charm_spi2_state_t s_spi2 = {
    .initialized = false,
    .active_owner = CHARM_SPI2_DEV_NONE,
    .lock_depth = 0,
    .max_transfer_sz = 4096u,
    .mutex = NULL,
};

#if defined(ESP_PLATFORM)
static void spi2_deselect_all_cs(void)
{
    const gpio_config_t cs_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_EPD_CS_N) |
                        (1ULL << CHARM_GPIO_SD_CS_N) |
                        (1ULL << CHARM_GPIO_CAM_CS_N),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&cs_cfg);
    gpio_set_level(CHARM_GPIO_EPD_CS_N, 1);
    gpio_set_level(CHARM_GPIO_SD_CS_N, 1);
    gpio_set_level(CHARM_GPIO_CAM_CS_N, 1);
}
#endif

esp_err_t charm_spi2_init(void)
{
    if (s_spi2.initialized) {
        return ESP_OK;
    }

#if defined(ESP_PLATFORM)
    spi2_deselect_all_cs();

    s_spi2.mutex = xSemaphoreCreateRecursiveMutex();
    if (!s_spi2.mutex) {
        return ESP_ERR_NO_MEM;
    }

    const spi_bus_config_t bus_cfg = {
        .mosi_io_num = CHARM_GPIO_SPI2_MOSI,
        .miso_io_num = CHARM_GPIO_SPI2_MISO,
        .sclk_io_num = CHARM_GPIO_SPI2_SCLK,
        .quadwp_io_num = -1,
        .quadhd_io_num = -1,
        .max_transfer_sz = (int)s_spi2.max_transfer_sz,
    };
    esp_err_t err = spi_bus_initialize(SPI2_HOST, &bus_cfg, SPI_DMA_CH_AUTO);
    if (err != ESP_OK && err != ESP_ERR_INVALID_STATE) {
        ESP_LOGE(TAG, "spi_bus_initialize failed: %s", esp_err_to_name(err));
        vSemaphoreDelete((SemaphoreHandle_t)s_spi2.mutex);
        s_spi2.mutex = NULL;
        return err;
    }
#endif

    s_spi2.active_owner = CHARM_SPI2_DEV_NONE;
    s_spi2.lock_depth = 0;
    s_spi2.initialized = true;
    return ESP_OK;
}

void charm_spi2_deinit(void)
{
    if (!s_spi2.initialized) {
        return;
    }
#if defined(ESP_PLATFORM)
    spi_bus_free(SPI2_HOST);
    if (s_spi2.mutex) {
        vSemaphoreDelete((SemaphoreHandle_t)s_spi2.mutex);
        s_spi2.mutex = NULL;
    }
#endif
    s_spi2.active_owner = CHARM_SPI2_DEV_NONE;
    s_spi2.lock_depth = 0;
    s_spi2.initialized = false;
}

esp_err_t charm_spi2_acquire(charm_spi2_dev_t dev, uint32_t timeout_ms)
{
    if (!s_spi2.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (dev != CHARM_SPI2_DEV_EPD && dev != CHARM_SPI2_DEV_SD && dev != CHARM_SPI2_DEV_CAM) {
        return ESP_ERR_INVALID_ARG;
    }

#if defined(ESP_PLATFORM)
    TickType_t ticks = (timeout_ms == UINT32_MAX) ? portMAX_DELAY : pdMS_TO_TICKS(timeout_ms);
    if (xSemaphoreTakeRecursive((SemaphoreHandle_t)s_spi2.mutex, ticks) != pdTRUE) {
        return ESP_ERR_TIMEOUT;
    }
#else
    (void)timeout_ms;
    if (s_spi2.active_owner != CHARM_SPI2_DEV_NONE && s_spi2.active_owner != dev) {
        return ESP_ERR_TIMEOUT;
    }
#endif

    s_spi2.active_owner = dev;
    s_spi2.lock_depth++;
    return ESP_OK;
}

esp_err_t charm_spi2_release(charm_spi2_dev_t dev)
{
    if (!s_spi2.initialized || s_spi2.lock_depth == 0 || s_spi2.active_owner != dev) {
        return ESP_ERR_INVALID_STATE;
    }

    s_spi2.lock_depth--;
    if (s_spi2.lock_depth == 0) {
        s_spi2.active_owner = CHARM_SPI2_DEV_NONE;
    }
#if defined(ESP_PLATFORM)
    xSemaphoreGiveRecursive((SemaphoreHandle_t)s_spi2.mutex);
#endif
    return ESP_OK;
}

charm_spi2_dev_t charm_spi2_current_owner(void)
{
    return s_spi2.active_owner;
}

bool charm_spi2_is_initialized(void)
{
    return s_spi2.initialized;
}
