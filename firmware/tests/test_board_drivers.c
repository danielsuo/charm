/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "audio_charm.h"
#include "board_charm.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "power_policy.h"
#include "spi3_bus.h"
#include "storage_emmc.h"

typedef struct {
    uint8_t pca_regs[8];
    bool pca_config_written_after_output;
    bool pca_output_zero_at_config;
    uint8_t fg_regs[32];
    uint8_t bmi_regs[128];
    uint8_t mux_mask;
    uint8_t drv_regs[32];
    uint8_t cst_regs[8];
    uint8_t nfc_uid[8];
    int write_count;
} fake_i2c0_bus_t;

static esp_err_t fake_i2c_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len)
{
    fake_i2c0_bus_t *bus = (fake_i2c0_bus_t *)ctx;
    bus->write_count++;
    if (addr7 == CHARM_I2C_ADDR_PCA9535 && tx_len >= 2) {
        uint8_t reg = tx[0];
        for (size_t i = 1; i < tx_len && (reg + i - 1) < 8; i++) {
            bus->pca_regs[reg + i - 1] = tx[i];
        }
        if (reg == PCA9535_REG_CONFIG0) {
            bus->pca_config_written_after_output = true;
            bus->pca_output_zero_at_config =
                (bus->pca_regs[PCA9535_REG_OUTPUT0] == 0x00u &&
                 bus->pca_regs[PCA9535_REG_OUTPUT1] == 0x00u);
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_MUX && tx_len == 1) {
        bus->mux_mask = tx[0];
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_MAX17048 && tx_len >= 2) {
        uint8_t reg = tx[0];
        for (size_t i = 1; i < tx_len && (reg + i - 1) < 32; i++) {
            bus->fg_regs[reg + i - 1] = tx[i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_BMI270 && tx_len >= 2) {
        uint8_t reg = tx[0];
        for (size_t i = 1; i < tx_len && (reg + i - 1) < 128; i++) {
            bus->bmi_regs[reg + i - 1] = tx[i];
        }
        return ESP_OK;
    }
    /* Shared 0x5A: mux Ch0 (0x01) routes to U12 DRV2605L; Ch0 OFF (0x00) leaves TP1 CST9220. */
    if (addr7 == CHARM_I2C_ADDR_HAPTIC && tx_len >= 2) {
        if ((bus->mux_mask & CHARM_I2C_MUX_CH_HAPTIC) != 0u) {
            uint8_t reg = tx[0];
            for (size_t i = 1; i < tx_len && (reg + i - 1) < 32; i++) {
                bus->drv_regs[reg + i - 1] = tx[i];
            }
            return ESP_OK;
        }
        if (tx[0] == 0xD0u && tx[1] == 0x00u) {
            return ESP_OK;
        }
    }
    return ESP_ERR_NOT_FOUND;
}

static esp_err_t fake_i2c_write_read(void *ctx, uint8_t addr7,
                                     const uint8_t *tx, size_t tx_len,
                                     uint8_t *rx, size_t rx_len)
{
    fake_i2c0_bus_t *bus = (fake_i2c0_bus_t *)ctx;
    if (addr7 == CHARM_I2C_ADDR_PCA9535 && tx_len == 1) {
        uint8_t reg = tx[0];
        for (size_t i = 0; i < rx_len && (reg + i) < 8; i++) {
            rx[i] = bus->pca_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_MAX17048 && tx_len == 1) {
        uint8_t reg = tx[0];
        for (size_t i = 0; i < rx_len && (reg + i) < 32; i++) {
            rx[i] = bus->fg_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_BMI270 && tx_len == 1) {
        uint8_t reg = tx[0];
        for (size_t i = 0; i < rx_len && (reg + i) < 128; i++) {
            rx[i] = bus->bmi_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_HAPTIC) {
        /* Behind mux Ch0 -> DRV2605L (1-byte register) */
        if ((bus->mux_mask & CHARM_I2C_MUX_CH_HAPTIC) != 0u && tx_len == 1) {
            uint8_t reg = tx[0];
            for (size_t i = 0; i < rx_len && (reg + i) < 32; i++) {
                rx[i] = bus->drv_regs[reg + i];
            }
            return ESP_OK;
        }
        /* Direct on I2C0 -> TP1 CST9220 (2-byte 0xD000 read) */
        if (bus->mux_mask == CHARM_I2C_MUX_CH_NONE && tx_len == 2 && tx[0] == 0xD0u && tx[1] == 0x00u) {
            for (size_t i = 0; i < rx_len && i < sizeof(bus->cst_regs); i++) {
                rx[i] = bus->cst_regs[i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_ST25DV_USER && tx_len == 2) {
        memset(rx, 0, rx_len);
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_ST25DV_SYS && tx_len == 2) {
        if (tx[0] == 0x00u && tx[1] == 0x18u && rx_len == 8) {
            memcpy(rx, bus->nfc_uid, 8);
            return ESP_OK;
        }
        memset(rx, 0, rx_len);
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

static void init_fake_bus(fake_i2c0_bus_t *bus, charm_i2c_ops_t *ops)
{
    memset(bus, 0, sizeof(*bus));
    bus->pca_regs[PCA9535_REG_OUTPUT0] = 0xFFu;
    bus->pca_regs[PCA9535_REG_OUTPUT1] = 0xFFu;
    bus->pca_regs[PCA9535_REG_CONFIG0] = 0xFFu;
    bus->pca_regs[PCA9535_REG_CONFIG1] = 0xFFu;
    bus->bmi_regs[CHARM_BMI270_CHIP_ID_REG] = CHARM_BMI270_CHIP_ID_VAL;
    /* VCELL = 4000 mV -> raw = 4000 * 64 / 5 = 51200 = 0xC800 */
    bus->fg_regs[0x02u] = 0xC8u;
    bus->fg_regs[0x03u] = 0x00u;
    /* SOC = 82.5% -> 0x5280 */
    bus->fg_regs[0x04u] = 0x52u;
    bus->fg_regs[0x05u] = 0x80u;
    /* NFC UID */
    const uint8_t uid[8] = {0xE0u, 0x02u, 0x24u, 0x01u, 0xAAu, 0xBBu, 0xCCu, 0xDDu};
    memcpy(bus->nfc_uid, uid, 8);

    ops->write = fake_i2c_write;
    ops->write_read = fake_i2c_write_read;
    ops->ctx = bus;
}

static void test_pca9535_boot_and_masks(void)
{
    fake_i2c0_bus_t bus;
    charm_i2c_ops_t ops;
    init_fake_bus(&bus, &ops);

    charm_exp_t exp;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(bus.pca_config_written_after_output);
    assert(bus.pca_output_zero_at_config);
    assert(charm_exp_get_output_shadow(&exp) == 0x0000u);

    /* Ensure config registers match CHARM_EXP_INPUT_MASK */
    uint16_t cfg = (uint16_t)bus.pca_regs[PCA9535_REG_CONFIG0] |
                   ((uint16_t)bus.pca_regs[PCA9535_REG_CONFIG1] << 8);
    assert(cfg == CHARM_EXP_INPUT_MASK);
    assert((CHARM_EXP_INPUT_MASK & CHARM_EXP_OUTPUT_MASK) == 0u);
    assert((CHARM_EXP_INPUT_MASK | CHARM_EXP_OUTPUT_MASK) == 0xFFFFu);

    /* Setting input bits must be ignored by update_outputs */
    assert(charm_exp_update_outputs(&exp, CHARM_EXP_FP_IRQ_N | CHARM_EXP_CAM_PWR_EN, 0u) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp) == CHARM_EXP_CAM_PWR_EN);

    /* Edge detection on inputs (FP_IRQ_N is P1.1 = bit 1 of INPUT1) */
    bus.pca_regs[PCA9535_REG_INPUT1] = 0x02u;
    uint16_t rising = 0, falling = 0;
    assert(charm_exp_poll_changes(&exp, NULL, &rising, &falling) == ESP_OK);
    assert(rising == CHARM_EXP_FP_IRQ_N);
    assert(falling == 0u);

    assert(charm_exp_prepare_sleep(&exp, false) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp) == 0x0000u);
    charm_exp_deinit(&exp);
}

static void test_spi3_and_emmc_cfg(void)
{
    assert(charm_spi3_init() == ESP_OK);
    assert(charm_spi3_is_initialized());
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_CAM, 100) == ESP_OK);
    assert(charm_spi3_current_owner() == CHARM_SPI3_DEV_CAM);
    /* Fingerprint strip cannot preempt while HX6538 camera holds SPI3_HOST */
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_FP, 10) == ESP_ERR_TIMEOUT);
    assert(charm_spi3_release(CHARM_SPI3_DEV_CAM) == ESP_OK);
    assert(charm_spi3_current_owner() == CHARM_SPI3_DEV_NONE);
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_FP, 10) == ESP_OK);
    assert(charm_spi3_release(CHARM_SPI3_DEV_FP) == ESP_OK);
    charm_spi3_deinit();
    assert(!charm_spi3_is_initialized());

    charm_emmc_cfg_t ecfg = charm_emmc_default_cfg();
    assert(charm_emmc_validate_cfg(&ecfg) == ESP_OK);
    assert(ecfg.width_bits == 1u && ecfg.max_freq_khz == CHARM_EMMC_SDMMC_KHZ);
    assert(ecfg.clk_gpio == CHARM_GPIO_EMMC_CLK && ecfg.cmd_gpio == CHARM_GPIO_EMMC_CMD &&
           ecfg.d0_gpio == CHARM_GPIO_EMMC_D0);
    ecfg.width_bits = 4u;
    assert(charm_emmc_validate_cfg(&ecfg) == ESP_ERR_INVALID_ARG);
}

static void test_i2c0_sensors_and_power(void)
{
    fake_i2c0_bus_t bus;
    charm_i2c_ops_t ops;
    init_fake_bus(&bus, &ops);

    charm_exp_t exp;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);

    charm_i2c0_inventory_t inv;
    assert(charm_i2c0_scan(&ops, &inv) == ESP_OK);
    assert(inv.pca9535 && inv.max17048 && inv.bmi270 && inv.tca9548 &&
           inv.drv2605 && inv.cst9220 && inv.st25dv_user && inv.st25dv_sys);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_NONE);

    charm_fg_reading_t fg;
    assert(charm_fg_read(&ops, &fg) == ESP_OK);
    assert(fg.vcell_mv == 4000u);
    assert(fg.soc_pct == 83u);

    /* Power policy check: CHG_STAT_N is P0.3 (active LOW in INPUT0) */
    bus.pca_regs[PCA9535_REG_INPUT0] = 0x00u;
    charm_power_status_t pwr;
    assert(charm_power_sample_status(&exp, &ops, true, &pwr) == ESP_OK);
    assert(pwr.usb_vbus_present);
    assert(pwr.chg_active);
    assert(!pwr.low_battery);
    assert(!pwr.critical_battery);

    assert(charm_power_is_low_bat(3390u, 15u));
    assert(charm_power_is_critical_bat(3100u));

    /* BMI270 IMU + U25-isolated DRV2605L haptics + CST9220 touch + ST25DV NFC */
    assert(charm_imu_init(&ops) == ESP_OK);
    assert(bus.bmi_regs[0x7Du] == 0x0Eu);
    assert(charm_haptics_init(&ops, false) == ESP_OK);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_NONE);
    assert(charm_haptics_play_effect(&ops, 14u) == ESP_OK);
    assert(bus.drv_regs[0x04u] == 14u && bus.drv_regs[0x0Cu] == 1u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_NONE);

    /* CST9220 7-byte report for (x=320, y=245) */
    bus.cst_regs[0] = 0x06u;
    bus.cst_regs[1] = 0x14u;
    bus.cst_regs[2] = 0x0Fu;
    bus.cst_regs[3] = 0x05u;
    bus.cst_regs[5] = 0x01u;
    charm_touch_point_t pt;
    assert(charm_touch_read(&ops, &pt) == ESP_OK);
    assert(pt.touched && pt.points == 1u && pt.x == 320u && pt.y == 245u);

    uint8_t uid[8] = {0};
    assert(charm_nfc_read_uid(&ops, uid) == ESP_OK);
    assert(uid[0] == 0xE0u && uid[7] == 0xDDu);

    /* Audio AMP_SD_N gating */
    charm_audio_t audio;
    assert(charm_audio_init(&audio, &exp, CHARM_AUDIO_SAMPLE_RATE_HZ) == ESP_OK);
    assert(!audio.amp_enabled);
    assert(charm_audio_set_amp_enabled(&audio, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_AMP_SD_N) != 0u);
    charm_audio_deinit(&audio);
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_AMP_SD_N) == 0u);

    assert(charm_power_prepare_deep_sleep(&exp, &ops, true, false) == ESP_OK);
    assert(bus.drv_regs[0x01u] == 0x40u); /* DRV2605L standby */
    assert(bus.bmi_regs[0x7Cu] == 0x03u); /* BMI270 low-power sleep */
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_NONE);
    charm_exp_deinit(&exp);
}

int main(void)
{
    test_pca9535_boot_and_masks();
    test_spi3_and_emmc_cfg();
    test_i2c0_sensors_and_power();
    printf("test_board_drivers: ALL PASS\n");
    return 0;
}
