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
    uint8_t pca2_regs[8];
    bool pca_config_written_after_output;
    bool pca_output_zero_at_config;
    bool pca2_config_written_after_output;
    bool pca2_fp_cs_high_at_config;
    uint8_t fg_regs[32];
    uint8_t bmi_regs[128];
    uint8_t cam_regs[16];
    uint8_t ov5640_pid[2];
    uint8_t mux_mask;
    uint8_t drv_regs[32];
    uint8_t cst_regs[8];
    uint8_t ft_regs[8];
    bool touch_cst820;
    bool touch_ft3168;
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
    if (addr7 == CHARM_I2C_ADDR_PCA9535_2 && tx_len >= 2) {
        uint8_t reg = tx[0];
        for (size_t i = 1; i < tx_len && (reg + i - 1) < 8; i++) {
            bus->pca2_regs[reg + i - 1] = tx[i];
        }
        if (reg == PCA9535_REG_CONFIG0) {
            bus->pca2_config_written_after_output = true;
            bus->pca2_fp_cs_high_at_config =
                (bus->pca2_regs[PCA9535_REG_OUTPUT0] == (uint8_t)CHARM_EXP2_FP_CS_N &&
                 bus->pca2_regs[PCA9535_REG_OUTPUT1] == 0x00u);
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_MUX && tx_len == 1) {
        bus->mux_mask = tx[0];
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_CAM_OV2640 && tx_len >= 2) {
        if (bus->mux_mask == CHARM_I2C_MUX_CH_CAM) {
            uint8_t reg = tx[0];
            for (size_t i = 1; i < tx_len && (reg + i - 1) < sizeof(bus->cam_regs); i++) {
                bus->cam_regs[reg + i - 1] = tx[i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_CAM_OV5640 && tx_len >= 3) {
        return (bus->mux_mask == CHARM_I2C_MUX_CH_CAM) ? ESP_OK : ESP_ERR_INVALID_STATE;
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
    /* U12 DRV2605L (0x5A) sits strictly behind U25 Ch0 (0x01). */
    if (addr7 == CHARM_I2C_ADDR_HAPTIC && tx_len >= 2) {
        if (bus->mux_mask == CHARM_I2C_MUX_CH_HAPTIC) {
            uint8_t reg = tx[0];
            for (size_t i = 1; i < tx_len && (reg + i - 1) < 32; i++) {
                bus->drv_regs[reg + i - 1] = tx[i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    /* TP1 CST820 (0x15, sleep 0xE5=0x03) / FT3168 (0x38, hibernate 0xA5=0x03) behind U25 Ch2 (0x04). */
    if (addr7 == CHARM_I2C_ADDR_TOUCH_CST820 && tx_len == 2 && tx[0] == 0xE5u) {
        if (!bus->touch_cst820) {
            return ESP_ERR_NOT_FOUND;
        }
        if (bus->mux_mask == CHARM_I2C_MUX_CH_TOUCH) {
            bus->cst_regs[7] = tx[1];
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_TOUCH_FT3168 && tx_len == 2 && tx[0] == 0xA5u) {
        if (!bus->touch_ft3168) {
            return ESP_ERR_NOT_FOUND;
        }
        if (bus->mux_mask == CHARM_I2C_MUX_CH_TOUCH) {
            bus->ft_regs[7] = tx[1];
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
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
    if (addr7 == CHARM_I2C_ADDR_PCA9535_2 && tx_len == 1) {
        uint8_t reg = tx[0];
        for (size_t i = 0; i < rx_len && (reg + i) < 8; i++) {
            rx[i] = bus->pca2_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_CAM_OV5640 && tx_len == 2) {
        if (bus->mux_mask == CHARM_I2C_MUX_CH_CAM && tx[0] == 0x30u && tx[1] == 0x0Au) {
            for (size_t i = 0; i < rx_len && i < sizeof(bus->ov5640_pid); i++) {
                rx[i] = bus->ov5640_pid[i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_CAM_OV2640 && tx_len == 1) {
        if (bus->mux_mask == CHARM_I2C_MUX_CH_CAM) {
            uint8_t reg = tx[0];
            for (size_t i = 0; i < rx_len && (reg + i) < sizeof(bus->cam_regs); i++) {
                rx[i] = bus->cam_regs[reg + i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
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
        /* Behind U25 Ch0 (0x01 only) -> DRV2605L (1-byte register) */
        if (bus->mux_mask == CHARM_I2C_MUX_CH_HAPTIC && tx_len == 1) {
            uint8_t reg = tx[0];
            for (size_t i = 0; i < rx_len && (reg + i) < 32; i++) {
                rx[i] = bus->drv_regs[reg + i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_TOUCH_CST820) {
        /* Behind U25 Ch2 (0x04 only) -> TP1 CST820 (1-byte reg 0x02 read) */
        if (bus->mux_mask == CHARM_I2C_MUX_CH_TOUCH && tx_len == 1 && tx[0] == 0x02u) {
            if (!bus->touch_cst820) {
                return ESP_ERR_NOT_FOUND;
            }
            for (size_t i = 0; i < rx_len && i < sizeof(bus->cst_regs); i++) {
                rx[i] = bus->cst_regs[i];
            }
            return ESP_OK;
        }
        return ESP_ERR_INVALID_STATE;
    }
    if (addr7 == CHARM_I2C_ADDR_TOUCH_FT3168) {
        /* Behind U25 Ch2 (0x04 only) -> TP1 FT3168 (1-byte reg 0x02 read) */
        if (bus->mux_mask == CHARM_I2C_MUX_CH_TOUCH && tx_len == 1 && tx[0] == 0x02u) {
            if (!bus->touch_ft3168) {
                return ESP_ERR_NOT_FOUND;
            }
            for (size_t i = 0; i < rx_len && i < sizeof(bus->ft_regs); i++) {
                rx[i] = bus->ft_regs[i];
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
    bus->pca2_regs[PCA9535_REG_OUTPUT0] = 0xFFu;
    bus->pca2_regs[PCA9535_REG_OUTPUT1] = 0xFFu;
    bus->pca2_regs[PCA9535_REG_CONFIG0] = 0xFFu;
    bus->pca2_regs[PCA9535_REG_CONFIG1] = 0xFFu;
    bus->bmi_regs[CHARM_BMI270_CHIP_ID_REG] = CHARM_BMI270_CHIP_ID_VAL;
    bus->ov5640_pid[0] = 0x56u;
    bus->ov5640_pid[1] = 0x40u;
    bus->cam_regs[0x0Au] = 0x26u;
    bus->cam_regs[0x0Bu] = 0x42u;
    bus->touch_cst820 = true;
    bus->touch_ft3168 = false;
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

    /* P1 #4: keep_touch_rst=true must keep DISP_PWR_EN + LCD_RST_N + TP_RST_N together (no ESD back-power). */
    assert(charm_exp_update_outputs(&exp,
                                    CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N |
                                    CHARM_EXP_CAM_PWR_EN | CHARM_EXP_AMP_SD_N,
                                    0u) == ESP_OK);
    assert(charm_exp_prepare_sleep(&exp, true) == ESP_OK);
    uint16_t keep_shadow = charm_exp_get_output_shadow(&exp);
    assert((keep_shadow & CHARM_EXP_DISP_PWR_EN) != 0u);
    assert((keep_shadow & CHARM_EXP_LCD_RST_N) != 0u);
    assert((keep_shadow & CHARM_EXP_TP_RST_N) != 0u);
    assert((keep_shadow & (CHARM_EXP_CAM_PWR_EN | CHARM_EXP_AMP_SD_N)) == 0u);

    /* keep_touch_rst=false drops DISP_PWR_EN, LCD_RST_N, and TP_RST_N together. */
    assert(charm_exp_prepare_sleep(&exp, false) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp) == 0x0000u);
    charm_exp_deinit(&exp);

    /* Secondary U26 PCA9535 (0x21): FP_CS_N must boot HIGH (1), inputs disjoint from outputs. */
    charm_exp_t exp2;
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    assert(bus.pca2_config_written_after_output);
    assert(bus.pca2_fp_cs_high_at_config);
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_FP_CS_N);
    uint16_t cfg2 = (uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG0] |
                    ((uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG1] << 8);
    assert(cfg2 == CHARM_EXP2_INPUT_MASK);
    assert((CHARM_EXP2_INPUT_MASK & CHARM_EXP2_OUTPUT_MASK) == 0u);
    assert((CHARM_EXP2_INPUT_MASK | CHARM_EXP2_OUTPUT_MASK) == 0xFFFFu);
    assert(charm_exp_set_pin(&exp2, CHARM_EXP2_FP_CS_N, false) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_FP_CS_N) == 0u);
    assert(charm_exp_prepare_sleep2(&exp2) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_FP_CS_N);

    /* P1 regression: U26 INT# clears on Tick 1 read before 2-tick debounce completes;
     * wait timeout MUST cap to <= CHARM_EXP_BTN_DEBOUNCE_WAIT_MS (10ms) while pending. */
    charm_exp_btn_debounce_t db = {0};
    uint16_t pressed = 0, released = 0;
    bus.pca2_regs[PCA9535_REG_INPUT0] = (uint8_t)(CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N);
    assert(charm_exp_buttons_poll(&exp2, &db, CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                                  &pressed, &released) == ESP_OK);
    assert(pressed == 0u && released == 0u);
    assert(!charm_exp_buttons_debounce_pending(&db));
    assert(charm_exp_buttons_wait_timeout_ms(&db, 1000) == 1000);

    /* Tick 1: SW1 pressed (active LOW -> bit 0 = 0). */
    bus.pca2_regs[PCA9535_REG_INPUT0] = (uint8_t)CHARM_EXP2_SW2_SNAP_N;
    assert(charm_exp_buttons_poll(&exp2, &db, CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                                  &pressed, &released) == ESP_OK);
    assert(pressed == 0u && released == 0u);
    assert(charm_exp_buttons_debounce_pending(&db));
    assert(charm_exp_buttons_wait_timeout_ms(&db, 1000) == CHARM_EXP_BTN_DEBOUNCE_WAIT_MS);
    assert(charm_exp_buttons_wait_timeout_ms(&db, -1) == CHARM_EXP_BTN_DEBOUNCE_WAIT_MS);
    assert(charm_exp_buttons_wait_timeout_ms(&db, 5) == 5);

    /* Tick 2: SW1 still held -> press edge fires and debounce clears. */
    assert(charm_exp_buttons_poll(&exp2, &db, CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                                  &pressed, &released) == ESP_OK);
    assert(pressed == CHARM_EXP2_SW1_TALK_N && released == 0u);
    assert(!charm_exp_buttons_debounce_pending(&db));
    assert(charm_exp_buttons_wait_timeout_ms(&db, 1000) == 1000);

    /* Release debounce: Tick 1 caps to 10ms, Tick 2 emits release. */
    bus.pca2_regs[PCA9535_REG_INPUT0] = (uint8_t)(CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N);
    assert(charm_exp_buttons_poll(&exp2, &db, CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                                  &pressed, &released) == ESP_OK);
    assert(pressed == 0u && released == 0u && charm_exp_buttons_debounce_pending(&db));
    assert(charm_exp_buttons_poll(&exp2, &db, CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                                  &pressed, &released) == ESP_OK);
    assert(pressed == 0u && released == CHARM_EXP2_SW1_TALK_N);
    assert(!charm_exp_buttons_debounce_pending(&db));

    charm_exp_deinit(&exp2);
}

static void test_spi3_and_emmc_cfg(void)
{
    assert(charm_spi3_init() == ESP_OK);
    assert(charm_spi3_is_initialized());
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_NONE, 10) == ESP_ERR_INVALID_ARG);
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_FP, 100) == ESP_OK);
    assert(charm_spi3_current_owner() == CHARM_SPI3_DEV_FP);
    assert(charm_spi3_acquire(CHARM_SPI3_DEV_FP, 10) == ESP_OK);
    assert(charm_spi3_release(CHARM_SPI3_DEV_FP) == ESP_OK);
    assert(charm_spi3_current_owner() == CHARM_SPI3_DEV_FP);
    assert(charm_spi3_release(CHARM_SPI3_DEV_FP) == ESP_OK);
    assert(charm_spi3_current_owner() == CHARM_SPI3_DEV_NONE);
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
    charm_exp_t exp2;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_exp_init(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2) == ESP_OK);

    charm_i2c0_inventory_t inv;
    assert(charm_i2c0_scan(&ops, &inv) == ESP_OK);
    assert(inv.pca9535 && inv.pca9535_2 && inv.max17048 && inv.bmi270 && inv.tca9548 &&
           inv.drv2605 && inv.ov5640 && inv.ov2640 && inv.cst820 && !inv.ft3168 &&
           inv.st25dv_user && inv.st25dv_sys);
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

    /* BMI270 IMU + U25-isolated DRV2605L (Ch0 ERM) + CST816D (Ch2 0x15) + ST25DV NFC */
    assert(charm_imu_init(&ops) == ESP_OK);
    assert(bus.bmi_regs[0x7Du] == 0x0Eu);

    /* Simulate active display session: default U25 mask is Ch2 (CST816D). */
    charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_TOUCH);
    assert(charm_haptics_init(&ops, false) == ESP_OK);
    assert(bus.drv_regs[0x1Au] == 0x36u); /* P1 #3: VC1027 ERM feedback (not LRA 0xB6) */
    assert(bus.drv_regs[0x03u] == 0x01u); /* P1 #3: ERM ROM library 1 (not LRA 0x06) */
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH); /* Restored back to active touch channel */
    assert(charm_haptics_play_effect(&ops, 14u) == ESP_OK);
    assert(bus.drv_regs[0x04u] == 14u && bus.drv_regs[0x0Cu] == 1u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);

    /* Negative 0x15 / 0x3C / 0x30 mux isolation check: unrouted (0x00) or dual-open must fail cleanly. */
    const uint8_t cst_reg = 0x02u;
    const uint8_t ov5640_reg[2] = {0x30u, 0x0Au};
    const uint8_t ov2640_reg = 0x0Au;
    uint8_t dummy_rx[7] = {0};
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_NONE) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_TOUCH, &cst_reg, 1, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV5640, ov5640_reg, 2, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV2640, &ov2640_reg, 1, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_HAPTIC | CHARM_I2C_MUX_CH_TOUCH) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_TOUCH, &cst_reg, 1, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_CAM) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV5640, ov5640_reg, 2, dummy_rx, 2) == ESP_OK);
    assert(dummy_rx[0] == 0x56u && dummy_rx[1] == 0x40u);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV2640, &ov2640_reg, 1, dummy_rx, 1) == ESP_OK);
    assert(dummy_rx[0] == 0x26u);
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_TOUCH) == ESP_OK);

    /* CST820 auto-probe + 5-byte report from reg 0x02 for (x=320, y=245) selects Ch2 and restores default mask. */
    charm_touch_reset_detected_ic();
    charm_touch_ic_t detected_ic = CHARM_TOUCH_IC_NONE;
    assert(charm_touch_detect(&ops, &detected_ic) == ESP_OK);
    assert(detected_ic == CHARM_TOUCH_IC_CST820 && charm_touch_get_detected_ic() == CHARM_TOUCH_IC_CST820);
    bus.cst_regs[0] = 0x01u; /* FingerNum = 1 */
    bus.cst_regs[1] = 0x01u; /* EventFlag=0 (Press) | XposH=1 (0x140 = 320) */
    bus.cst_regs[2] = 0x40u; /* XposL = 0x40 */
    bus.cst_regs[3] = 0x00u; /* TouchID=0 | YposH=0 (0x0F5 = 245) */
    bus.cst_regs[4] = 0xF5u; /* YposL = 0xF5 */
    charm_touch_point_t pt;
    assert(charm_touch_read(&ops, &pt) == ESP_OK);
    assert(pt.touched && pt.points == 1u && pt.x == 320u && pt.y == 245u && pt.event_flag == 0u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);

    /* CST820 lift event (EventFlag=1 -> 0x41) must report touched=false. */
    bus.cst_regs[1] = 0x41u;
    assert(charm_touch_read(&ops, &pt) == ESP_OK);
    assert(!pt.touched && pt.event_flag == 1u);

    /* CST820 sleep writes 0xE5 = 0x03 behind U25 Ch2 and restores default mux. */
    assert(charm_touch_sleep(&ops) == ESP_OK);
    assert(bus.cst_regs[7] == 0x03u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);

    /* DO0180FMST08 V1 (SH8601 + FT3168 @ 0x38) auto-probe, read & hibernate (0xA5 = 0x03). */
    bus.touch_cst820 = false;
    bus.touch_ft3168 = true;
    charm_touch_reset_detected_ic();
    assert(charm_i2c0_scan(&ops, &inv) == ESP_OK);
    assert(!inv.cst820 && inv.ft3168);
    assert(charm_touch_detect(&ops, &detected_ic) == ESP_OK);
    assert(detected_ic == CHARM_TOUCH_IC_FT3168 && charm_touch_get_detected_ic() == CHARM_TOUCH_IC_FT3168);
    bus.ft_regs[0] = 0x01u;
    bus.ft_regs[1] = 0x80u; /* EventFlag=2 (Contact) | XposH=0 (0x080 = 128) */
    bus.ft_regs[2] = 0x80u;
    bus.ft_regs[3] = 0x01u; /* YposH=1 (0x120 = 288) */
    bus.ft_regs[4] = 0x20u;
    assert(charm_touch_read(&ops, &pt) == ESP_OK);
    assert(pt.touched && pt.points == 1u && pt.x == 128u && pt.y == 288u && pt.event_flag == 0u);
    assert(charm_touch_sleep(&ops) == ESP_OK);
    assert(bus.ft_regs[7] == 0x03u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);

    /* Neither FT3168 nor CST820 present -> ESP_ERR_NOT_FOUND cleanly. */
    bus.touch_ft3168 = false;
    charm_touch_reset_detected_ic();
    assert(charm_touch_detect(&ops, &detected_ic) == ESP_ERR_NOT_FOUND);
    assert(detected_ic == CHARM_TOUCH_IC_NONE);
    assert(charm_touch_read(&ops, &pt) == ESP_ERR_NOT_FOUND);
    bus.touch_cst820 = true;
    charm_touch_reset_detected_ic();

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

    /* P0 #2: BMI270 INT1 must be active-LOW ((val & 0x02) == 0) to match EXT1 ANY_LOW. */
    assert(charm_power_prepare_deep_sleep(&exp, &ops, true, false) == ESP_OK);
    assert(bus.drv_regs[0x01u] == 0x40u); /* DRV2605L standby */
    assert(bus.bmi_regs[0x7Cu] == 0x03u); /* BMI270 low-power sleep */
    assert((bus.bmi_regs[0x53u] & 0x02u) == 0u); /* Active-LOW polarity */
    assert((bus.bmi_regs[0x53u] & 0x08u) != 0u); /* Output driver enabled */
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_NONE);

    /* When keep_touch_wake=true, deep sleep preserves Ch1 touch mux and display/touch rails. */
    assert(charm_exp_update_outputs(&exp,
                                    CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N,
                                    0u) == ESP_OK);
    assert(charm_power_prepare_deep_sleep(&exp, &ops, true, true) == ESP_OK);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);
    assert((charm_exp_get_output_shadow(&exp) &
            (CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N)) ==
           (CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N));
    /* P1 regression: charm_power_prepare_deep_sleep2 drops U26 modem/camera pins while keeping FP_CS_N HIGH. */
    assert(charm_exp_update_outputs(&exp2,
                                    CHARM_EXP2_MODEM_PWRKEY_CTL | CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N,
                                    0u) == ESP_OK);
    assert(charm_power_prepare_deep_sleep2(&exp, &exp2, &ops, true, false) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_FP_CS_N);
    charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_NONE);
    charm_exp_deinit(&exp2);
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
