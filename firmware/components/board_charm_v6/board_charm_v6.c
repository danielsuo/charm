/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "board_charm_v6.h"

#include <string.h>

#include "audio_charm.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "power_policy.h"
#include "storage_emmc.h"

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "esp_log.h"

static const char *TAG = "board_charm_v6";
#endif

static struct {
    bool initialized;
    charm_i2c_ops_t i2c0_ops;
    charm_exp_t exp;
    charm_exp_t exp2;
    charm_audio_t audio;
} s_board = {0};

#if defined(ESP_PLATFORM)
static void configure_direct_gpios(void)
{
    /* Active-low inputs with external 10k pull-ups + IMU_INT1. */
    const gpio_config_t in_cfg = {
        .pin_bit_mask = (1ULL << CHARM_GPIO_BTN_POWER_N) |
                        (1ULL << CHARM_GPIO_EXP_INT_N) |
                        (1ULL << CHARM_GPIO_IMU_INT1),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_DISABLE,
        .pull_down_en = GPIO_PULLDOWN_DISABLE,
        .intr_type = GPIO_INTR_DISABLE,
    };
    gpio_config(&in_cfg);

    /* NEW-FW-03c: Reclaimed U0RXD (GPIO44 = CAM_HREF) boots with ROM internal ~45k WPU enabled;
     * disable it so OV5640/DVP power-down does not leak ~58 uA active-idle through HREF. */
    (void)gpio_pullup_dis(CHARM_GPIO_CAM_HREF);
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
        ESP_LOGE(TAG, "U15 PCA9535 (0x20) init failed: %s", esp_err_to_name(err));
        return err;
    }
    err = charm_exp_init(&s_board.exp2, &s_board.i2c0_ops, CHARM_I2C_ADDR_PCA9535_2);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "U26 PCA9535 (0x21) init failed: %s", esp_err_to_name(err));
        return err;
    }
#endif

#if defined(ESP_PLATFORM)
    if (charm_emmc_mount(NULL) != ESP_OK) {
        ESP_LOGW(TAG, "32 GB eMMC mount deferred/unavailable");
    }
    if (charm_imu_init(&s_board.i2c0_ops) != ESP_OK) {
        ESP_LOGW(TAG, "BMI270 not detected on I2C0 (0x68)");
    }
    if (charm_haptics_init(&s_board.i2c0_ops, true) != ESP_OK) {
        ESP_LOGW(TAG, "DRV2605L (LRA) not detected behind U25 TCA9548ARGER Ch0");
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
    charm_emmc_unmount();
    charm_exp_deinit(&s_board.exp2);
    charm_exp_deinit(&s_board.exp);
    charm_i2c0_bus_deinit();
    memset(&s_board, 0, sizeof(s_board));
}

esp_err_t board_charm_read_usb_vbus(bool *out_present)
{
    if (!out_present) {
        return ESP_ERR_INVALID_ARG;
    }
    /* U5 BQ24074 PGOOD# is active-LOW open-drain routed to U26 P0.7 (R9 100k PU to +3V3). */
    if (!s_board.initialized || !s_board.exp2.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint16_t exp2_in = 0xFFFFu;
    esp_err_t err = charm_exp_read_inputs(&s_board.exp2, &exp2_in);
    if (err != ESP_OK) {
        return err;
    }
    *out_present = ((exp2_in & CHARM_EXP2_USB_PGOOD_N) == 0u);
    return ESP_OK;
}

bool board_charm_usb_vbus_present(void)
{
    bool present = false;
    if (board_charm_read_usb_vbus(&present) != ESP_OK) {
        return false;
    }
    return present;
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

void *board_charm_expander2(void)
{
    return &s_board.exp2;
}

void *board_charm_audio(void)
{
    return &s_board.audio;
}

const void *board_charm_i2c_ops(void)
{
    return s_board.initialized ? &s_board.i2c0_ops : NULL;
}
