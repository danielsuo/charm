/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "board_charm.h"

#include <string.h>

#include "audio_charm.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "power_policy.h"
#include "spi2_bus.h"

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "esp_log.h"

static const char *TAG = "board_charm_v5";
#endif

static struct {
    bool initialized;
    charm_i2c_ops_t i2c0_ops;
    charm_exp_t exp;
    charm_audio_t audio;
} s_board = {0};

#if defined(ESP_PLATFORM)
static void configure_direct_gpios(void)
{
    /* Active-low inputs with external 10k pull-ups. */
    const gpio_config_t in_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_BTN_TALK_N) |
                        (1ULL << CHARM_GPIO_BTN_SNAP_N) |
                        (1ULL << CHARM_GPIO_BTN_POWER_N) |
                        (1ULL << CHARM_GPIO_EXP_INT_N) |
                        (1ULL << CHARM_GPIO_IMU_INT1) |
                        (1ULL << CHARM_GPIO_TP_INT_N),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&in_cfg);

    /* Ensure frontlight PWM pin idles LOW until explicitly driven. */
    const gpio_config_t fl_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_FL_PWM),
        .mode = GPIO_MODE_OUTPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_ENABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&fl_cfg);
    gpio_set_level(CHARM_GPIO_FL_PWM, 0);
}
#endif

esp_err_t board_charm_init(void)
{
    if (s_board.initialized) {
        return ESP_OK;
    }

#if defined(ESP_PLATFORM)
    configure_direct_gpios();
#endif

    esp_err_t err = charm_i2c0_bus_init();
    if (err != ESP_OK) {
        return err;
    }

#if defined(ESP_PLATFORM)
    err = charm_i2c0_get_ops(&s_board.i2c0_ops);
    if (err != ESP_OK) {
        return err;
    }
    err = charm_exp_init(&s_board.exp, &s_board.i2c0_ops, CHARM_I2C_ADDR_PCA9535);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "PCA9535 init failed: %s", esp_err_to_name(err));
        return err;
    }
#endif

    err = charm_spi2_init();
    if (err != ESP_OK) {
        return err;
    }

#if defined(ESP_PLATFORM)
    /* Probe IMU (non-fatal if unpopulated on early bring-up EVT boards). */
    if (charm_imu_init(&s_board.i2c0_ops) != ESP_OK) {
        ESP_LOGW(TAG, "LSM6DS3TR-C not detected on I2C0");
    }
    if (charm_haptics_init(&s_board.i2c0_ops, true) != ESP_OK) {
        ESP_LOGW(TAG, "DRV2605L not detected on I2C0");
    }
    if (charm_audio_init(&s_board.audio, &s_board.exp, CHARM_AUDIO_SAMPLE_RATE_HZ) != ESP_OK) {
        ESP_LOGW(TAG, "I2S0 audio init deferred/unavailable");
    }
#endif

    s_board.initialized = true;
    return ESP_OK;
}

void board_charm_deinit(void)
{
    if (!s_board.initialized) {
        return;
    }
    charm_audio_deinit(&s_board.audio);
    charm_spi2_deinit();
    charm_exp_deinit(&s_board.exp);
    charm_i2c0_bus_deinit();
    memset(&s_board, 0, sizeof(s_board));
}

bool board_charm_usb_vbus_present(void)
{
    /* USB Serial/JTAG / OTG VBUS status is exposed via USB PHY or charger status. */
    return false;
}

bool board_charm_pwr_btn_pressed(void)
{
#if defined(ESP_PLATFORM)
    return gpio_get_level(CHARM_GPIO_BTN_POWER_N) == 0;
#else
    return false;
#endif
}

void *board_charm_expander(void)
{
    return &s_board.exp;
}

void *board_charm_audio(void)
{
    return &s_board.audio;
}

const void *board_charm_i2c_ops(void)
{
    return s_board.initialized ? &s_board.i2c0_ops : NULL;
}
