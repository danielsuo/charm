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
#include "storage_emmc.h"

typedef struct {
    uint8_t pca_regs[8];
    uint8_t pca2_regs[8];
    bool pca_config_written_after_output;
    bool pca_output_zero_at_config;
    bool pca2_config_written_after_output;
    bool pca2_output_expected_at_config;
    uint8_t fg_regs[32];
    uint8_t bmi_regs[128];
    uint8_t bmi_cfg_rx[8192];
    size_t bmi_cfg_bytes;
    bool bmi_force_init_fail;
    bool bmi_fail_temp_read;
    bool fg_fail_read;
    bool pca2_track_chg_ce_glitch;
    bool pca2_chg_ce_glitched_low;
    uint8_t cam_regs[16];
    uint8_t ov5640_pid[2];
    uint8_t mux_mask;
    uint8_t drv_regs[32];
    uint8_t cst_regs[8];
    uint8_t ft_regs[8];
    bool touch_cst820;
    bool touch_ft3168;
    int write_count;
    int retired_nfc_accesses;
    int retired_ov2640_accesses;
    int pca_input_reads;
    int pca2_input_reads;
    bool tp_int_bleed_sim;      /* When true, simulate slow no-QOD U24 +3V3_DISP bleed on U15 P1.3 TP_INT_N */
    int tp_int_high_reads_left;
    bool bleed_gpio_low;        /* Live GPIO8 (OLED_CS_N) bleed state driven by power_policy */
    gpio_num_t bleed_gpio_pin;
    int bleed_on_count;
    int bleed_off_count;
    int bleed_active_u15_reads;
    int bleed_inactive_u15_reads;
} fake_i2c0_bus_t;

static void test_disp_bleed_hook(gpio_num_t pin, bool drive_low, void *ctx)
{
    fake_i2c0_bus_t *bus = (fake_i2c0_bus_t *)ctx;
    bus->bleed_gpio_pin = pin;
    bus->bleed_gpio_low = drive_low;
    if (drive_low) {
        bus->bleed_on_count++;
    } else {
        bus->bleed_off_count++;
    }
}

static esp_err_t fake_i2c_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len)
{
    fake_i2c0_bus_t *bus = (fake_i2c0_bus_t *)ctx;
    bus->write_count++;
    if (addr7 == 0x53u || addr7 == 0x57u) {
        bus->retired_nfc_accesses++;
        return ESP_ERR_NOT_FOUND;
    }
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
            uint8_t r = (uint8_t)(reg + i - 1);
            bus->pca2_regs[r] = tx[i];
            if (bus->pca2_track_chg_ce_glitch && r == PCA9535_REG_OUTPUT1 &&
                (tx[i] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) == 0u) {
                bus->pca2_chg_ce_glitched_low = true;
            }
        }
        if (reg == PCA9535_REG_CONFIG0) {
            bus->pca2_config_written_after_output = true;
            uint16_t out2 = (uint16_t)bus->pca2_regs[PCA9535_REG_OUTPUT0] |
                            ((uint16_t)bus->pca2_regs[PCA9535_REG_OUTPUT1] << 8);
            bus->pca2_output_expected_at_config = (out2 == CHARM_EXP2_BOOT_OUTPUT_STATE);
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_MUX && tx_len == 1) {
        bus->mux_mask = tx[0];
        return ESP_OK;
    }
    if (addr7 == 0x30u) {
        bus->retired_ov2640_accesses++;
        return ESP_ERR_NOT_FOUND;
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
        if (reg == 0x5Eu) { /* BMI270_REG_INIT_DATA burst window */
            size_t word_idx = ((size_t)(bus->bmi_regs[0x5Bu] & 0x0Fu)) |
                              (((size_t)bus->bmi_regs[0x5Cu]) << 4);
            size_t byte_off = word_idx * 2u;
            size_t payload = tx_len - 1u;
            if (byte_off + payload > sizeof(bus->bmi_cfg_rx)) {
                return ESP_ERR_INVALID_ARG;
            }
            /* adv_power_save must be 0 and INIT_CTRL must be 0 during burst load */
            if ((bus->bmi_regs[0x7Cu] & 0x01u) != 0u || bus->bmi_regs[0x59u] != 0x00u) {
                return ESP_ERR_INVALID_STATE;
            }
            memcpy(&bus->bmi_cfg_rx[byte_off], &tx[1], payload);
            bus->bmi_cfg_bytes += payload;
            return ESP_OK;
        }
        for (size_t i = 1; i < tx_len && (reg + i - 1) < 128; i++) {
            bus->bmi_regs[reg + i - 1] = tx[i];
        }
        if (reg == 0x59u && tx[1] == 0x01u) { /* INIT_CTRL=1 finalizes 8 KB ASIC load */
            bus->bmi_regs[0x21u] = (!bus->bmi_force_init_fail && bus->bmi_cfg_bytes == 8192u)
                                       ? 0x01u
                                       : 0x02u;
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
        if (reg == PCA9535_REG_INPUT0) {
            bus->pca_input_reads++;
            if (bus->bleed_gpio_low && bus->bleed_gpio_pin == CHARM_GPIO_OLED_CS_N) {
                bus->bleed_active_u15_reads++;
            } else {
                bus->bleed_inactive_u15_reads++;
            }
            if (bus->tp_int_bleed_sim) {
                if (bus->tp_int_high_reads_left > 0) {
                    bus->pca_regs[PCA9535_REG_INPUT1] |= (uint8_t)(CHARM_EXP_TP_INT_N >> 8);
                    bus->tp_int_high_reads_left--;
                } else {
                    bus->pca_regs[PCA9535_REG_INPUT1] &= (uint8_t)~(CHARM_EXP_TP_INT_N >> 8);
                }
            }
        }
        for (size_t i = 0; i < rx_len && (reg + i) < 8; i++) {
            rx[i] = bus->pca_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == 0x53u || addr7 == 0x57u) {
        bus->retired_nfc_accesses++;
        return ESP_ERR_NOT_FOUND;
    }
    if (addr7 == CHARM_I2C_ADDR_PCA9535_2 && tx_len == 1) {
        uint8_t reg = tx[0];
        if (reg == PCA9535_REG_INPUT0) {
            bus->pca2_input_reads++;
        }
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
    if (addr7 == 0x30u) {
        bus->retired_ov2640_accesses++;
        return ESP_ERR_NOT_FOUND;
    }
    if (addr7 == CHARM_I2C_ADDR_MAX17048 && tx_len == 1) {
        if (bus->fg_fail_read) {
            return ESP_ERR_TIMEOUT;
        }
        uint8_t reg = tx[0];
        for (size_t i = 0; i < rx_len && (reg + i) < 32; i++) {
            rx[i] = bus->fg_regs[reg + i];
        }
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_BMI270 && tx_len == 1) {
        uint8_t reg = tx[0];
        if (bus->bmi_fail_temp_read && reg == 0x22u) {
            return ESP_ERR_TIMEOUT;
        }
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
    assert((CHARM_EXP_OUTPUT_MASK & CHARM_EXP_GNSS_PWR_EN) != 0u);
    assert((CHARM_EXP_INPUT_MASK & CHARM_EXP_GNSS_1PPS) != 0u);
    assert((CHARM_EXP2_OPEN_DRAIN_MASK & CHARM_EXP2_GNSS_RST_N) != 0u);
    assert((CHARM_EXP2_INPUT_MASK & CHARM_EXP2_GNSS_RST_N) != 0u);
    assert((CHARM_EXP2_OUTPUT_MASK & CHARM_EXP2_RF_SW_GNSS) != 0u);
    assert((CHARM_EXP2_OUTPUT_MASK & CHARM_EXP2_CHG_CE) != 0u);

    /* Setting input bits must be ignored by update_outputs */
    assert(charm_exp_update_outputs(&exp, CHARM_EXP_LCD_TE | CHARM_EXP_CAM_PWR_EN, 0u) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp) == CHARM_EXP_CAM_PWR_EN);

    /* Edge detection on inputs (LCD_TE is P1.2 = bit 2 of INPUT1) */
    bus.pca_regs[PCA9535_REG_INPUT1] = 0x04u;
    uint16_t rising = 0, falling = 0;
    assert(charm_exp_poll_changes(&exp, NULL, &rising, &falling) == ESP_OK);
    assert(rising == CHARM_EXP_LCD_TE);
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

    /* Secondary U26 PCA9535 (0x21): boots I2C_MUX_RST_N (P1.0) HIGH (0x0100, 0 uA across R75),
     * all other outputs LOW; P0.7 is USB_PGOOD_N input. */
    charm_exp_t exp2;
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    assert(bus.pca2_config_written_after_output);
    assert(bus.pca2_output_expected_at_config);
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_I2C_MUX_RST_N);
    uint16_t cfg2 = (uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG0] |
                    ((uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG1] << 8);
    assert(cfg2 == CHARM_EXP2_INPUT_MASK);
    assert((CHARM_EXP2_INPUT_MASK & CHARM_EXP2_USB_PGOOD_N) != 0u);
    assert((CHARM_EXP2_OUTPUT_MASK & CHARM_EXP2_I2C_MUX_RST_N) != 0u);
    assert((CHARM_EXP2_INPUT_MASK & CHARM_EXP2_OUTPUT_MASK) == 0u);
    assert((CHARM_EXP2_INPUT_MASK | CHARM_EXP2_OUTPUT_MASK) == 0xFFFFu);
    assert(charm_exp_set_pin(&exp2, CHARM_EXP2_CAM_RST_N, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CAM_RST_N) != 0u);
    assert(charm_exp_prepare_sleep2(&exp2) == ESP_OK);
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_I2C_MUX_RST_N);
    /* Rev A.1 open-drain GNSS_RST_N (U26 P0.3, R67 DNP): drives LOW via CONFIG0, releases to Hi-Z without ever latching HIGH. */
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_GNSS_RST_N, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_mask(&exp2) & CHARM_EXP2_GNSS_RST_N) != 0u);
    cfg2 = (uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG0] |
           ((uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG1] << 8);
    assert((cfg2 & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_GNSS_RST_N, false) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_mask(&exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    cfg2 = (uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG0] |
           ((uint16_t)bus.pca2_regs[PCA9535_REG_CONFIG1] << 8);
    assert((cfg2 & CHARM_EXP2_GNSS_RST_N) != 0u);
    /* Rev A.1b U5 BQ24074: R4=5.1k -> 174.5 mA typ / 193.1 mA max, USB500 internal 450-500 mA limit
     * (R3=3.4k -> 456 mA retained/inactive while EN1=+VSYS, EN2=GND), 4.50 V VIN-DPM,
     * U26 P1.1 CHG_CE (bit 9) 43.0 C / 40.0 C hysteresis, and open-drain mask guards. */
    assert(CHARM_EXP2_CHG_CE == (1u << 9));
    assert(CHARM_BQ24074_ICHG_MA == 175u && CHARM_BQ24074_ICHG_MAX_MA == 193u);
    assert(CHARM_BQ24074_USB500_MIN_MA == 450u && CHARM_BQ24074_USB500_MAX_MA == 500u);
    assert(CHARM_BQ24074_RILIM_MA == 456u && CHARM_BQ24074_VINDPM_MV == 4500u);
    /* P2-1: open-drain API rejects non-open-drain bits and never lets set_pin drive GNSS_RST_N push-pull HIGH. */
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_CHG_CE, true) == ESP_ERR_INVALID_ARG);
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_GNSS_RST_N, true) == ESP_OK);
    assert(charm_exp_set_pin(&exp2, CHARM_EXP2_GNSS_RST_N, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_GNSS_RST_N, false) == ESP_OK);
    bool chg_inh = false;
    assert(charm_power_update_chg_thermal_inhibit(&exp2, 429, &chg_inh) == ESP_OK && !chg_inh);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) == 0u);
    assert(charm_power_update_chg_thermal_inhibit(&exp2, 430, &chg_inh) == ESP_OK && chg_inh);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) != 0u);
    assert(charm_power_update_chg_thermal_inhibit(&exp2, 410, &chg_inh) == ESP_OK && chg_inh);
    assert(charm_power_update_chg_thermal_inhibit(&exp2, 400, &chg_inh) == ESP_OK && !chg_inh);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) == 0u);
    /* Rev A.1c Radio & Cold-Pack Arbiter (P2-2):
     * - Strict '< 25%' check on legacy pct API (24% allowed, 25% = 15/60 s blocked so no 16th second).
     * - Exact ms API: 14,999 ms allowed, 15,000 ms blocked; loaded VCELL vs unloaded OCV floors;
     *   brown-out & POR cooldown enforcement. */
    assert(charm_power_lte_tx_allowed(3550u, 150, true, false, 24u));
    assert(!charm_power_lte_tx_allowed(3550u, 150, true, false, 25u)); /* 15/60 s blocks 16th second */
    assert(!charm_power_lte_tx_allowed(3549u, 150, true, false, 0u));
    assert(!charm_power_lte_tx_allowed(3699u, 149, true, false, 0u));
    assert(charm_power_lte_tx_allowed(3700u, 149, true, false, 0u));
    assert(!charm_power_lte_tx_allowed(4000u, 250, false, false, 0u)); /* USB-only no battery */
    assert(!charm_power_lte_tx_allowed(4000u, 250, true, true, 0u));   /* Wi-Fi / loud speaker mutex */
    assert(!charm_power_lte_tx_allowed(4000u, 250, true, false, 26u)); /* >25% 60s duty cap */

    /* P2-2 exact ms boundary + loaded vs OCV voltage gate + cooldown gate. */
    assert(charm_power_lte_tx_allowed_ex(3550u, false, 150, true, false, 14999u, false));
    assert(!charm_power_lte_tx_allowed_ex(3550u, false, 150, true, false, 15000u, false));
    assert(!charm_power_lte_tx_allowed_ex(3550u, false, 150, true, false, 0u, true)); /* cooldown */
    assert(!charm_power_lte_tx_allowed_ex(3549u, false, 150, true, false, 0u, false)); /* OCV warm */
    assert(!charm_power_lte_tx_allowed_ex(3699u, false, 149, true, false, 0u, false)); /* OCV cold */
    assert(charm_power_lte_tx_allowed_ex(3200u, true, 150, true, false, 0u, false));   /* loaded warm OK */
    assert(!charm_power_lte_tx_allowed_ex(3199u, true, 150, true, false, 0u, false));  /* loaded warm low */
    assert(charm_power_lte_tx_allowed_ex(3250u, true, 149, true, false, 0u, false));   /* loaded cold OK */
    assert(!charm_power_lte_tx_allowed_ex(3249u, true, 149, true, false, 0u, false));  /* loaded cold low */

    /* NEW-FW-03a: VBUS-charging deep-sleep caps RTC wake to <= 45 s for CHG_CE thermal guard. */
    assert(charm_power_sleep_wake_sec(0u, false) == 0u);
    assert(charm_power_sleep_wake_sec(0u, true) == CHARM_POWER_VBUS_SLEEP_WAKE_SEC);
    assert(charm_power_sleep_wake_sec(120u, true) == CHARM_POWER_VBUS_SLEEP_WAKE_SEC);
    assert(charm_power_sleep_wake_sec(20u, true) == 20u);
    assert(charm_power_sleep_wake_sec(120u, false) == 120u);

    /* Sub-200 ms LTE burst accumulation & exact 14,999 ms / 15,000 ms boundary + 60 s wrap-around. */
    charm_lte_duty_t ms_duty = {0};
    charm_power_lte_duty_boot_ex(&ms_duty, NULL, CHARM_BOOT_COLD_OR_POR, 10000);
    assert(charm_power_lte_duty_in_cooldown(&ms_duty, 10000));
    assert(charm_power_lte_duty_in_cooldown(&ms_duty, 10000 + (int64_t)CHARM_LTE_COLD_BOOT_COOLDOWN_MS - 1));
    assert(!charm_power_lte_duty_in_cooldown(&ms_duty, 10000 + (int64_t)CHARM_LTE_COLD_BOOT_COOLDOWN_MS));
    for (int i = 0; i < 99; i++) {
        /* 99 x 150 ms = 14,850 ms spread across 50 seconds */
        (void)charm_power_lte_duty_record_tx_ms(&ms_duty, 40000 + i * 500, 150u, 40000 + i * 500 + 150);
    }
    assert(charm_power_lte_duty_active_ms(&ms_duty, 89650) == 14850u);
    assert(charm_power_lte_duty_record_tx_ms(&ms_duty, 90000, 149u, 90149) == 14999u);
    assert(charm_power_lte_tx_allowed_ex(3900u, false, 250, true, false,
                                         charm_power_lte_duty_active_ms(&ms_duty, 90149), false));
    assert(charm_power_lte_duty_record_tx_ms(&ms_duty, 90200, 1u, 90201) == 15000u);
    assert(!charm_power_lte_tx_allowed_ex(3900u, false, 250, true, false,
                                          charm_power_lte_duty_active_ms(&ms_duty, 90201), false));
    /* Advancing past 60 s ages out early 150 ms bursts and re-opens the budget cleanly. */
    assert(charm_power_lte_duty_active_ms(&ms_duty, 100500) < 15000u);
    assert(charm_power_lte_duty_active_ms(&ms_duty, 151000) == 0u);

    /* Legacy second-granularity duty API: 14 s -> 24% (allowed), 15 s -> 25% (blocked, no 16th second). */
    charm_lte_duty_t duty = {0};
    for (int s = 0; s < 14; s++) {
        (void)charm_power_lte_duty_update(&duty, s * 1000, true);
    }
    assert(charm_power_lte_duty_update(&duty, 13900, true) == 24u);  /* 14/60 s == 24% -> allowed */
    assert(charm_power_lte_duty_update(&duty, 14000, true) == 25u);  /* 15/60 s == 25% -> blocked */
    assert(charm_power_lte_duty_update(&duty, 76000, false) == 0u);  /* Full 60 s quiet window clears */

    /* F3 regression: RTC_DATA_ATTR cold-boot vs deep-sleep wake persistence & sleep-elapsed aging. */
    charm_lte_duty_t rtc_duty;
    charm_lte_duty_t noinit_duty;
    memset(&rtc_duty, 0xA5, sizeof(rtc_duty));    /* Simulate uninitialized/garbage RTC RAM on POR */
    memset(&noinit_duty, 0x5A, sizeof(noinit_duty));
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_COLD_OR_POR, 100000);
    assert(rtc_duty.initialized && rtc_duty.rtc_magic == CHARM_LTE_DUTY_RTC_MAGIC);
    assert(rtc_duty.active_mask_60s == 0u && rtc_duty.last_sec == 100);
    assert(charm_power_lte_duty_in_cooldown(&rtc_duty, 100000));
    assert(!charm_power_lte_duty_in_cooldown(&rtc_duty, 100000 + (int64_t)CHARM_LTE_COLD_BOOT_COOLDOWN_MS));

    /* Record 15 active seconds (100..114 s -> 25% / 15,000 ms), sync to NOINIT backup, then
     * deep-sleep 5 s to 119 s: state persists and remains blocked at 25% (15,000 ms). */
    for (int s = 0; s < 15; s++) {
        (void)charm_power_lte_duty_update(&rtc_duty, (100 + s) * 1000, true);
    }
    charm_power_lte_duty_sync_backup(&rtc_duty, &noinit_duty);
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_DEEP_SLEEP, 119000);
    assert(charm_power_lte_duty_update(&rtc_duty, 119000, false) == 25u);
    assert(!charm_power_lte_tx_allowed(4000u, 250, true, false, 25u));

    /* Brown-out reset wipes RTC_DATA_ATTR (rtc_duty) while RTC_NOINIT_ATTR (noinit_duty) survives:
     * must restore active duty AND enforce mandatory 60 s brown-out cooldown! */
    memset(&rtc_duty, 0x00, sizeof(rtc_duty));
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_BROWNOUT, 120000);
    assert(charm_power_lte_duty_active_ms(&rtc_duty, 120000) == 15000u);
    assert(charm_power_lte_duty_in_cooldown(&rtc_duty, 120000));
    assert(charm_power_lte_duty_in_cooldown(&rtc_duty, 179999));
    assert(!charm_power_lte_duty_in_cooldown(&rtc_duty, 180000));

    /* Brown-out reset with CORRUPTED NOINIT backup: must NOT crash/trust corrupt RAM AND must still
     * enforce mandatory 60 s brown-out cooldown so LTE cannot hammer an infinite brown-out loop! */
    memset(&rtc_duty, 0x00, sizeof(rtc_duty));
    noinit_duty.bucket_ms[0] ^= 0x1234u; /* invalidate FNV-1a checksum */
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_BROWNOUT, 200000);
    assert(charm_power_lte_duty_active_ms(&rtc_duty, 200000) == 0u);
    assert(charm_power_lte_duty_in_cooldown(&rtc_duty, 200000));
    assert(charm_power_lte_duty_in_cooldown(&rtc_duty, 259999));
    assert(!charm_power_lte_duty_in_cooldown(&rtc_duty, 260000));

    /* R1 P1 regression: high-uptime (10 h = 36,000,000 ms) followed by ESP32-S3 RTC_CNTL_TIME reset
     * near 0 on RTC_BROWN_OUT_RST / RTC_RWDT_RST must NEVER carry stale 36,060,000 ms cooldown! */
    charm_lte_duty_t hi_duty = {0};
    charm_lte_duty_t hi_noinit = {0};
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_BROWNOUT, 36000000);
    assert(charm_power_lte_duty_in_cooldown(&hi_duty, 36059999));
    /* Advance past expiry at 10 h + 100 s and sync to NOINIT backup. */
    assert(charm_power_lte_duty_active_ms(&hi_duty, 36100000) == 0u);
    charm_power_lte_duty_sync_backup(&hi_duty, &hi_noinit);
    /* Case 1: expired high-uptime cooldown + SW/WDT reset with RTC restarted at 200 ms -> NO lockout. */
    memset(&hi_duty, 0x00, sizeof(hi_duty));
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_SW_OR_WDT, 200);
    assert(!charm_power_lte_duty_in_cooldown(&hi_duty, 200));
    /* Case 2: expired high-uptime cooldown + BROWNOUT reset at 200 ms -> exact 60 s (not 10 h). */
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_BROWNOUT, 36000000);
    assert(charm_power_lte_duty_active_ms(&hi_duty, 36100000) == 0u);
    charm_power_lte_duty_sync_backup(&hi_duty, &hi_noinit);
    memset(&hi_duty, 0x00, sizeof(hi_duty));
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_BROWNOUT, 200);
    assert(charm_power_lte_duty_in_cooldown(&hi_duty, 60199));
    assert(!charm_power_lte_duty_in_cooldown(&hi_duty, 60200));
    /* Case 3: unexpired high-uptime cooldown (25 s left at 36,035 s) + SW/WDT reset at 200 ms -> rebased to 25.2 s. */
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_BROWNOUT, 36000000);
    assert(charm_power_lte_duty_active_ms(&hi_duty, 36035000) == 0u);
    charm_power_lte_duty_sync_backup(&hi_duty, &hi_noinit);
    memset(&hi_duty, 0x00, sizeof(hi_duty));
    charm_power_lte_duty_boot_ex(&hi_duty, &hi_noinit, CHARM_BOOT_SW_OR_WDT, 200);
    assert(charm_power_lte_duty_in_cooldown(&hi_duty, 25199));
    assert(!charm_power_lte_duty_in_cooldown(&hi_duty, 25200));

    /* Sleep 45 s (119 -> 164 s): re-seed 16 active seconds (100..114 + 119 -> 16 s).
     * Rev A.1d (P1-FW-2): At t=164000, [104000, 164000) retains second 104 (104..114 + 119 = 12 s = 20%);
     * at t=165000, [105000, 165000) evicts second 104 (105..114 + 119 = 11 s = 19%). */
    charm_power_lte_duty_boot(&rtc_duty, false, 100000);
    for (int s = 0; s < 15; s++) {
        (void)charm_power_lte_duty_update(&rtc_duty, (100 + s) * 1000, true);
    }
    (void)charm_power_lte_duty_update(&rtc_duty, 119000, true);
    charm_power_lte_duty_boot(&rtc_duty, true, 164000);
    assert(charm_power_lte_duty_update(&rtc_duty, 164000, false) == 20u);
    assert(charm_power_lte_duty_update(&rtc_duty, 165000, false) == 19u);

    /* RTC clock-backwards anomaly on deep-sleep wake preserves active buckets fail-safe and re-anchors. */
    charm_power_lte_duty_boot(&rtc_duty, true, 5000);
    assert(rtc_duty.last_sec == 5);
    assert(charm_power_lte_duty_update(&rtc_duty, 5000, false) == 19u);
    assert(charm_power_lte_duty_update(&rtc_duty, 65000, false) == 0u); /* Ages out cleanly after 60 s */

    /* Sleep >= 60 s clears window; corrupted RTC magic resets cleanly even when deep_sleep_wake=true. */
    for (int s = 0; s < 10; s++) {
        (void)charm_power_lte_duty_update(&rtc_duty, (70 + s) * 1000, true);
    }
    charm_power_lte_duty_boot(&rtc_duty, true, 140000);
    assert(charm_power_lte_duty_update(&rtc_duty, 140000, false) == 0u);
    (void)charm_power_lte_duty_update(&rtc_duty, 141000, true);
    rtc_duty.rtc_magic ^= 0xFFu;
    charm_power_lte_duty_boot(&rtc_duty, true, 142000);
    assert(rtc_duty.rtc_magic == CHARM_LTE_DUTY_RTC_MAGIC && rtc_duty.active_mask_60s == 0u);

    /* P2-3 regression: U26 P1.1 CHG_CE=1 thermal inhibit MUST survive deep-sleep wake re-init
     * with ZERO transient glitch to 0 on PCA9535 OUTPUT1! */
    assert(charm_power_update_chg_thermal_inhibit(&exp2, 435, &chg_inh) == ESP_OK && chg_inh);
    assert((bus.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);
    bus.pca2_track_chg_ce_glitch = true;
    bus.pca2_chg_ce_glitched_low = false;
    charm_exp_t exp2_wake;
    assert(charm_exp_init_cfg(&exp2_wake, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    bus.pca2_track_chg_ce_glitch = false;
    assert(!bus.pca2_chg_ce_glitched_low);
    assert((charm_exp_get_output_shadow(&exp2_wake) & CHARM_EXP2_CHG_CE) != 0u);
    /* Restore CHG_CE=0 on exp2 for remaining button tests. */
    assert(charm_power_update_chg_thermal_inhibit(&exp2_wake, 390, &chg_inh) == ESP_OK && !chg_inh);
    charm_exp_deinit(&exp2_wake);
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);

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

static void test_emmc_cfg(void)
{
    charm_emmc_cfg_t ecfg = charm_emmc_default_cfg();
    assert(charm_emmc_validate_cfg(&ecfg) == ESP_OK);
    assert(ecfg.width_bits == 1u && ecfg.max_freq_khz == CHARM_EMMC_SDMMC_KHZ);
    assert(ecfg.clk_gpio == CHARM_GPIO_EMMC_CLK && ecfg.cmd_gpio == CHARM_GPIO_EMMC_CMD &&
           ecfg.d0_gpio == CHARM_GPIO_EMMC_D0);
    ecfg.width_bits = 4u;
    assert(charm_emmc_validate_cfg(&ecfg) == ESP_ERR_INVALID_ARG);
    /* NEW-FW-03c: eMMC CMD5 sleep-and-unmount transitions cleanly and is idempotent when unmounted. */
    assert(charm_emmc_mount(NULL) == ESP_OK);
    assert(charm_emmc_is_mounted() && !charm_emmc_is_sleeping());
    assert(charm_emmc_sleep_and_unmount() == ESP_OK);
    assert(!charm_emmc_is_mounted() && charm_emmc_is_sleeping());
    assert(charm_emmc_sleep_and_unmount() == ESP_OK);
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
           inv.drv2605 && inv.ov5640 && inv.cst820 && !inv.ft3168);
    assert(bus.retired_nfc_accesses == 0);
    assert(bus.retired_ov2640_accesses == 0); /* F6: dead 0x30 OV2640 probe removed */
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

    /* BMI270 IMU + U25-isolated DRV2605L (Ch0 LRA LD0832AA-0099F) + FT3168/CST820 (Ch2 0x38/0x15); NFC dropped */
    assert(charm_imu_init(&ops) == ESP_OK);
    assert(bus.bmi_regs[0x7Du] == 0x0Eu);

    /* Simulate active display session: default U25 mask is Ch2 (FT3168/CST820). */
    charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_TOUCH);
    assert(charm_haptics_init(&ops, true) == ESP_OK);
    assert(bus.drv_regs[0x16u] == 0x46u); /* Rev A.1 M1 LD0832AA-0099F: 1.80 Vrms rated */
    assert(bus.drv_regs[0x17u] == 0x7Eu); /* Rev A.1 M1 LD0832AA-0099F: 2.68 Vpk OD clamp */
    assert(bus.drv_regs[0x1Au] == 0xB6u); /* Rev A.1 M1 LD0832AA-0099F: closed-loop LRA feedback */
    assert(bus.drv_regs[0x1Bu] == 0x90u); /* Rev A.1 M1 LD0832AA-0099F: DRIVE_TIME=16 (235 Hz) */
    assert(bus.drv_regs[0x03u] == 0x06u); /* Rev A.1 M1 LD0832AA-0099F: LRA ROM library 6 */
    assert(bus.drv_regs[0x01u] == 0x40u); /* NEW-FW-01: boot-parked in software standby (~5 uA) */
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH); /* Restored back to active touch channel */
    assert(charm_haptics_play_effect(&ops, 14u) == ESP_OK);
    assert(bus.drv_regs[0x01u] == 0x00u); /* NEW-FW-01: standby cleared before GO=1 */
    assert(bus.drv_regs[0x04u] == 14u && bus.drv_regs[0x0Cu] == 1u);
    assert(charm_haptics_standby(&ops) == ESP_OK && bus.drv_regs[0x01u] == 0x40u);
    assert(charm_haptics_play_effect(&ops, 1u) == ESP_OK);
    assert(bus.drv_regs[0x01u] == 0x00u && bus.drv_regs[0x04u] == 1u && bus.drv_regs[0x0Cu] == 1u);
    assert(bus.mux_mask == CHARM_I2C_MUX_CH_TOUCH);

    /* Negative 0x15 / 0x3C mux isolation check: unrouted (0x00) or dual-open must fail cleanly. */
    const uint8_t cst_reg = 0x02u;
    const uint8_t ov5640_reg[2] = {0x30u, 0x0Au};
    uint8_t dummy_rx[7] = {0};
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_NONE) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_TOUCH, &cst_reg, 1, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV5640, ov5640_reg, 2, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_HAPTIC | CHARM_I2C_MUX_CH_TOUCH) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_TOUCH, &cst_reg, 1, dummy_rx, 1) == ESP_ERR_INVALID_STATE);
    assert(charm_i2c_mux_select(&ops, CHARM_I2C_MUX_CH_CAM) == ESP_OK);
    assert(ops.write_read(ops.ctx, CHARM_I2C_ADDR_CAM_OV5640, ov5640_reg, 2, dummy_rx, 2) == ESP_OK);
    assert(dummy_rx[0] == 0x56u && dummy_rx[1] == 0x40u);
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

    /* Rev A.1 (P2-8): NFC removed completely — charm_i2c0_scan() must NEVER probe 0x53 / 0x57. */
    assert(bus.retired_nfc_accesses == 0);
    assert(charm_i2c0_scan(&ops, &inv) == ESP_OK);
    assert(bus.retired_nfc_accesses == 0);
    const uint8_t retired_nfc_reg[2] = {0x00u, 0x18u};
    assert(ops.write_read(ops.ctx, 0x53u, retired_nfc_reg, 2, dummy_rx, 1) == ESP_ERR_NOT_FOUND);
    assert(ops.write_read(ops.ctx, 0x57u, retired_nfc_reg, 2, dummy_rx, 1) == ESP_ERR_NOT_FOUND);
    assert(bus.retired_nfc_accesses == 2);

    /* Audio AMP_SD_N gating + Krypton MK1 ICS-43434 startup discard & privacy mute */
    assert(charm_audio_mic_startup_discard_frames(16000u) >= 800u); /* >= 50 ms wake settling */
    charm_audio_t audio;
    assert(charm_audio_init(&audio, &exp, CHARM_AUDIO_SAMPLE_RATE_HZ) == ESP_OK);
    assert(!audio.amp_enabled);
    charm_audio_set_mic_muted(&audio, true);
    int32_t mic_buf[8] = {1, 2, 3, 4, 5, 6, 7, 8};
    size_t mic_got = 0;
    assert(charm_audio_read(&audio, mic_buf, 8, &mic_got, 10) == ESP_OK);
    assert(mic_got == 8u * sizeof(int32_t) && mic_buf[0] == 0 && mic_buf[7] == 0);
    assert(charm_audio_set_amp_enabled(&audio, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_AMP_SD_N) != 0u);
    charm_audio_deinit(&audio);
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_AMP_SD_N) == 0u);

    /* Krypton P1: BMI270 8,192 B ASIC config upload + INTERNAL_STATUS==0x01 verification */
    assert(bus.bmi_cfg_bytes == 8192u && (bus.bmi_regs[0x21u] & 0x0Fu) == 0x01u);
    assert(bus.bmi_cfg_rx[0] == 0xC8u && bus.bmi_cfg_rx[1] == 0x2Eu); /* Bosch BMI270 magic */
    bus.bmi_regs[0x21u] = 0x00u;
    bus.bmi_cfg_bytes = 0u;
    bus.bmi_force_init_fail = true;
    assert(charm_imu_init(&ops) != ESP_OK);
    bus.bmi_force_init_fail = false;
    bus.bmi_cfg_bytes = 0u;
    bus.bmi_regs[0x21u] = 0x00u;
    assert(charm_imu_init(&ops) == ESP_OK && bus.bmi_cfg_bytes == 8192u);

    /* Krypton P1: U5 BQ24074 PGOOD# (active-LOW on U26 P0.7) sampled in charm_power_sample_status2 */
    charm_power_status_t pst = {0};
    bus.pca_regs[PCA9535_REG_INPUT0] = (uint8_t)CHARM_EXP_CHG_STAT_N; /* not charging */
    bus.pca2_regs[PCA9535_REG_INPUT0] = (uint8_t)CHARM_EXP2_USB_PGOOD_N; /* HIGH = no VBUS */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(!pst.usb_vbus_present && !pst.chg_active && !pst.chg_done_or_suspended);
    bus.pca2_regs[PCA9535_REG_INPUT0] = 0x00u; /* PGOOD# LOW = valid VBUS */
    bus.pca_regs[PCA9535_REG_INPUT0] = 0x00u;  /* CHG# LOW = active charging */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(pst.usb_vbus_present && pst.chg_active && !pst.chg_done_or_suspended);
    bus.pca_regs[PCA9535_REG_INPUT0] = (uint8_t)CHARM_EXP_CHG_STAT_N; /* PGOOD#=0, CHG#=1 -> done/TS pause */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(pst.usb_vbus_present && !pst.chg_active && pst.chg_done_or_suspended);

    /* P2-7: BMI270 temperature sensor (0x22..0x23, 23 C + raw/512 K, 0x8000 invalid) -> live
     * charm_power_sample_status2() U26 P1.1 CHG_CE hysteresis & charm_power_lte_tx_gate_check(). */
    int16_t t_x10 = 0;
    bus.bmi_regs[0x22u] = 0x00u;
    bus.bmi_regs[0x23u] = 0x80u; /* 0x8000 = invalid */
    assert(charm_imu_read_temp_c_x10(&ops, &t_x10) == ESP_ERR_INVALID_STATE);
    /* +20.0 C above 23.0 C = 43.0 C -> raw = +10240 = 0x2800 */
    bus.bmi_regs[0x22u] = 0x00u;
    bus.bmi_regs[0x23u] = 0x28u;
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(pst.board_temp_valid && pst.board_temp_c_x10 == 430 && pst.chg_thermal_inhibited);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) != 0u);
    /* 41.0 C -> raw = +9216 = 0x2400 -> stays inhibited */
    bus.bmi_regs[0x23u] = 0x24u;
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(pst.board_temp_c_x10 == 410 && pst.chg_thermal_inhibited);
    /* 40.0 C -> raw = +8704 = 0x2200 -> clears CHG_CE */
    bus.bmi_regs[0x23u] = 0x22u;
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &pst) == ESP_OK);
    assert(pst.board_temp_c_x10 == 400 && !pst.chg_thermal_inhibited);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) == 0u);
    /* Cold-pack gate: 10.0 C -> raw = -6656 = 0xE600; 3600 mV (0xB400) rejected at 10 C, accepted at 23 C. */
    bus.fg_regs[0x02u] = 0xB4u;
    bus.fg_regs[0x03u] = 0x00u;
    bus.bmi_regs[0x22u] = 0x00u;
    bus.bmi_regs[0x23u] = 0xE6u;
    assert(!charm_power_lte_tx_gate_check(&ops, false, 10u));
    bus.bmi_regs[0x23u] = 0x00u; /* 23.0 C */
    assert(charm_power_lte_tx_gate_check(&ops, false, 24u));
    assert(!charm_power_lte_tx_gate_check(&ops, false, 25u));
    assert(!charm_power_lte_tx_gate_check(&ops, false, 26u));
    assert(!charm_power_lte_tx_gate_check(&ops, true, 0u));
    /* P2-2: loaded VCELL vs OCV via charm_power_lte_tx_gate_check_ex (3400 mV: blocked unloaded, allowed loaded). */
    bus.fg_regs[0x02u] = 0xAAu; /* 0xAA00 * 78.125 uV = 3400 mV */
    bus.fg_regs[0x03u] = 0x00u;
    assert(!charm_power_lte_tx_gate_check_ex(&ops, false, false, 0u, false));
    assert(charm_power_lte_tx_gate_check_ex(&ops, true, false, 14999u, false));
    assert(!charm_power_lte_tx_gate_check_ex(&ops, true, false, 15000u, false));
    assert(!charm_power_lte_tx_gate_check_ex(&ops, true, false, 0u, true));
    /* P2-3: BMI270 temp I2C fault during charm_power_sample_status2 fail-safe asserts CHG_CE=1. */
    bus.fg_regs[0x02u] = 0xC8u; /* restore 4000 mV */
    bus.bmi_fail_temp_read = true;
    charm_power_status_t fault_pwr = {0};
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &fault_pwr) == ESP_OK);
    assert(!fault_pwr.board_temp_valid && fault_pwr.chg_thermal_inhibited);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) != 0u);
    bus.bmi_fail_temp_read = false;
    /* Cool read (23.0 C <= 40.0 C) clears CHG_CE=0 again. */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &fault_pwr) == ESP_OK);
    assert(fault_pwr.board_temp_valid && !fault_pwr.chg_thermal_inhibited);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) == 0u);
    /* R1 P2: U6 MAX17048 NACK must NOT skip U10 BMI270 -> U26 P1.1 CHG_CE thermal inhibit! */
    bus.fg_fail_read = true;
    bus.bmi_regs[0x22u] = 0x00u;
    bus.bmi_regs[0x23u] = 0x2Au; /* 23.0 + 10752/512 = 44.0 C >= 43.0 C */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &fault_pwr) == ESP_ERR_TIMEOUT);
    assert(fault_pwr.board_temp_valid && fault_pwr.chg_thermal_inhibited);
    assert((charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) != 0u);
    bus.fg_fail_read = false;
    bus.bmi_regs[0x23u] = 0x00u; /* restore 23.0 C and clear CHG_CE */
    assert(charm_power_sample_status2(&exp, &exp2, &ops, &fault_pwr) == ESP_OK);
    assert(!fault_pwr.chg_thermal_inhibited &&
           (charm_exp_get_output_shadow(&exp2) & CHARM_EXP2_CHG_CE) == 0u);

    /* P0 #2: BMI270 INT1 must be active-LOW ((val & 0x02) == 0) to match EXT1 ANY_LOW. */
    assert(charm_power_prepare_deep_sleep(&exp, &ops, true, false) == ESP_OK);
    assert(bus.drv_regs[0x01u] == 0x40u); /* DRV2605L standby */
    assert(bus.bmi_regs[0x7Cu] == 0x03u); /* BMI270 low-power sleep */
    assert(bus.bmi_regs[0x7Du] == 0x04u); /* Accel-only any-motion (gyro+aux off) */
    assert(bus.bmi_regs[0x56u] == 0x40u); /* any_motion_out mapped via INT1_MAP_FEAT (0x56), not 0x58 */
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
    /* Krypton: charm_power_prepare_deep_sleep2 drops U15 GNSS_PWR_EN & U26 modem/GNSS/camera/RF pins LOW
     * while preserving I2C_MUX_RST_N HIGH (0 uA across R75 100k PU). */
    assert(charm_exp_update_outputs(&exp, CHARM_EXP_GNSS_PWR_EN, 0u) == ESP_OK);
    assert(charm_exp_set_open_drain_low(&exp2, CHARM_EXP2_GNSS_RST_N, true) == ESP_OK);
    assert(charm_exp_update_outputs(&exp2,
                                    CHARM_EXP2_MODEM_PWRKEY_CTL |
                                    CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N |
                                    CHARM_EXP2_RF_SW_GNSS,
                                    0u) == ESP_OK);
    /* F2 regression: active +3V3_DISP bleed drives GPIO8 (OLED_CS_N) LOW through R24 (tau ~203 ms)
     * across up to 500 ms (50 x 10 ms) and restores GPIO_MODE_DISABLE before ext1 ANY_LOW sleep. */
    charm_power_set_disp_bleed_hook(test_disp_bleed_hook, &bus);

    /* Case A: settle after 30 polls (~300 ms, past old 200 ms cap) while GPIO8 stays LOW, then release. */
    bus.tp_int_bleed_sim = true;
    bus.tp_int_high_reads_left = 30;
    bus.bleed_on_count = 0;
    bus.bleed_off_count = 0;
    bus.bleed_active_u15_reads = 0;
    bus.bleed_inactive_u15_reads = 0;
    int u15_reads_before = bus.pca_input_reads;
    int u26_reads_before = bus.pca2_input_reads;
    assert(charm_power_prepare_deep_sleep2(&exp, &exp2, &ops, true, false) == ESP_OK);
    bus.tp_int_bleed_sim = false;
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_GNSS_PWR_EN) == 0u);
    assert((charm_exp_get_output_mask(&exp2) & CHARM_EXP2_GNSS_RST_N) == 0u); /* Hi-Z open-drain in sleep */
    assert(charm_exp_get_output_shadow(&exp2) == CHARM_EXP2_I2C_MUX_RST_N);
    assert(bus.tp_int_high_reads_left == 0);
    assert(bus.pca_input_reads - u15_reads_before == 32); /* 30 HIGH + 1 LOW settle + 1 final clear */
    assert(bus.pca2_input_reads > u26_reads_before);
    assert(bus.bleed_gpio_pin == CHARM_GPIO_OLED_CS_N);
    assert(bus.bleed_on_count == 1 && bus.bleed_off_count == 1);
    assert(!bus.bleed_gpio_low); /* Must NOT stay driven LOW into deep sleep */
    assert(bus.bleed_active_u15_reads == 31 && bus.bleed_inactive_u15_reads == 1);

    /* Case B: timeout bound (TP_INT_N never drops) stops at 500 ms (50 polls) AND still releases GPIO8. */
    bus.tp_int_bleed_sim = true;
    bus.tp_int_high_reads_left = 100;
    bus.bleed_on_count = 0;
    bus.bleed_off_count = 0;
    bus.bleed_active_u15_reads = 0;
    bus.bleed_inactive_u15_reads = 0;
    u15_reads_before = bus.pca_input_reads;
    assert(charm_power_prepare_deep_sleep2(&exp, &exp2, &ops, true, false) == ESP_OK);
    bus.tp_int_bleed_sim = false;
    assert(bus.pca_input_reads - u15_reads_before == (int)CHARM_DISP_BLEED_MAX_POLLS + 1); /* 50 polls + 1 clear */
    assert(bus.bleed_on_count == 1 && bus.bleed_off_count == 1);
    assert(!bus.bleed_gpio_low);
    assert(bus.bleed_active_u15_reads == (int)CHARM_DISP_BLEED_MAX_POLLS && bus.bleed_inactive_u15_reads == 1);

    /* Case C: keep_touch_wake=true keeps +3V3_DISP live and must NOT drive GPIO8 bleed LOW. */
    bus.bleed_on_count = 0;
    bus.bleed_off_count = 0;
    bus.bleed_active_u15_reads = 0;
    assert(charm_power_prepare_deep_sleep2(&exp, &exp2, &ops, true, true) == ESP_OK);
    assert(bus.bleed_on_count == 0 && bus.bleed_off_count == 0 && !bus.bleed_gpio_low);
    assert(bus.bleed_active_u15_reads == 0);

    charm_power_set_disp_bleed_hook(NULL, NULL);
    charm_i2c0_set_default_mux_mask(CHARM_I2C_MUX_CH_NONE);
    charm_exp_deinit(&exp2);
    charm_exp_deinit(&exp);
}

/* Rev A.1d Astra P1-FW-1 & P1-FW-2 verbatim counterexample fault-injection fixture. */
typedef struct {
    uint8_t pca1_regs[8];
    uint8_t pca2_regs[8];
    uint16_t vcell_mv;
    int16_t temp_c_x10;
    int nack_pca2_cfg_reads;
    int nack_pca2_out_reads;
    int nack_pca2_in_reads;
    int nack_pca2_out1_writes;
    bool track_ce_glitch;
    bool ce_glitched_low;
    int temp_reads;
} a1d_fault_bus_t;

static esp_err_t a1d_fault_write(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len)
{
    a1d_fault_bus_t *b = (a1d_fault_bus_t *)ctx;
    if (addr == CHARM_I2C_ADDR_PCA9535 && tx_len >= 2u && tx[0] < 8u) {
        for (size_t i = 1u; i < tx_len && (tx[0] + i - 1u) < 8u; i++) {
            b->pca1_regs[tx[0] + i - 1u] = tx[i];
        }
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_PCA9535_2 && tx_len >= 2u && tx[0] < 8u) {
        bool touches_out1 = (tx[0] == PCA9535_REG_OUTPUT1) ||
                            (tx[0] == PCA9535_REG_OUTPUT0 && tx_len >= 3u);
        if (touches_out1 && b->nack_pca2_out1_writes > 0) {
            b->nack_pca2_out1_writes--;
            return ESP_FAIL;
        }
        for (size_t i = 1u; i < tx_len && (tx[0] + i - 1u) < 8u; i++) {
            uint8_t reg = (uint8_t)(tx[0] + i - 1u);
            b->pca2_regs[reg] = tx[i];
            if (b->track_ce_glitch && reg == PCA9535_REG_OUTPUT1 &&
                (tx[i] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) == 0u) {
                b->ce_glitched_low = true;
            }
        }
        return ESP_OK;
    }
    return ESP_OK;
}

static esp_err_t a1d_fault_write_read(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len,
                                      uint8_t *rx, size_t rx_len)
{
    a1d_fault_bus_t *b = (a1d_fault_bus_t *)ctx;
    if (addr == CHARM_I2C_ADDR_PCA9535 && tx_len == 1u && tx[0] < 8u) {
        for (size_t i = 0; i < rx_len; i++) {
            rx[i] = b->pca1_regs[(tx[0] + i) & 7u];
        }
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_PCA9535_2 && tx_len == 1u && tx[0] < 8u) {
        if ((tx[0] == PCA9535_REG_CONFIG0 || tx[0] == PCA9535_REG_CONFIG1) &&
            b->nack_pca2_cfg_reads > 0) {
            b->nack_pca2_cfg_reads--;
            return ESP_FAIL;
        }
        if ((tx[0] == PCA9535_REG_OUTPUT0 || tx[0] == PCA9535_REG_OUTPUT1) &&
            b->nack_pca2_out_reads > 0) {
            b->nack_pca2_out_reads--;
            return ESP_FAIL;
        }
        if ((tx[0] == PCA9535_REG_INPUT0 || tx[0] == PCA9535_REG_INPUT1) &&
            b->nack_pca2_in_reads > 0) {
            b->nack_pca2_in_reads--;
            return ESP_FAIL;
        }
        for (size_t i = 0; i < rx_len; i++) {
            rx[i] = b->pca2_regs[(tx[0] + i) & 7u];
        }
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_MAX17048 && tx_len == 1u && tx[0] == 0x02u && rx_len >= 4u) {
        uint32_t raw = ((uint32_t)b->vcell_mv * 64u + 2u) / 5u;
        if (raw > 0xFFFFu) {
            raw = 0xFFFFu;
        }
        rx[0] = (uint8_t)(raw >> 8);
        rx[1] = (uint8_t)(raw & 0xFFu);
        rx[2] = 80u;
        rx[3] = 0u;
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_BMI270 && tx_len == 1u && tx[0] == 0x22u && rx_len == 2u) {
        b->temp_reads++;
        int32_t raw = ((int32_t)(b->temp_c_x10 - 230) * 512) / 10;
        uint16_t u = (uint16_t)(int16_t)raw;
        rx[0] = (uint8_t)(u & 0xFFu);
        rx[1] = (uint8_t)(u >> 8);
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

static void test_rev_a1d_p1_fw1_and_fw2(void)
{
    a1d_fault_bus_t fb = {0};
    fb.vcell_mv = 4000u;
    fb.temp_c_x10 = 250;
    fb.pca1_regs[PCA9535_REG_INPUT0] = 0xFFu;
    fb.pca1_regs[PCA9535_REG_INPUT1] = 0xFFu;
    /* USB PGOOD# LOW (present) on U26 P0.7 */
    fb.pca2_regs[PCA9535_REG_INPUT0] = (uint8_t)~(uint8_t)(CHARM_EXP2_USB_PGOOD_N & 0xFFu);
    fb.pca2_regs[PCA9535_REG_INPUT1] = 0xFFu;

    charm_i2c_ops_t ops = {
        .write = a1d_fault_write,
        .write_read = a1d_fault_write_read,
        .ctx = &fb,
    };
    charm_exp_t exp1;
    charm_exp_t exp2;
    assert(charm_exp_init(&exp1, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);

    /* Counterexample 1a: 44C persistent CE write NACK (exhausting retry) MUST return error (never rc=0)
     * and NOT claim inhibited; single transient NACK recovers cleanly on retry. */
    fb.temp_c_x10 = 440;
    fb.nack_pca2_out1_writes = 2;
    charm_power_status_t st = {0};
    assert(charm_power_sample_status2(&exp1, &exp2, &ops, &st) != ESP_OK);
    assert(!st.chg_thermal_inhibited);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) == 0u);

    /* Next 44C sample with 1 transient NACK retries once, verifies readback, and latches CHG_CE = 1. */
    fb.nack_pca2_out1_writes = 1;
    assert(charm_power_sample_status2(&exp1, &exp2, &ops, &st) == ESP_OK);
    assert(st.chg_thermal_inhibited && st.usb_vbus_present && st.usb_vbus_valid);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);

    /* Counterexample 1b: Deep-sleep wake CONFIG NACK MUST NOT glitch CHG_CE LOW (fails closed to CE=1). */
    fb.track_ce_glitch = true;
    fb.ce_glitched_low = false;
    fb.nack_pca2_cfg_reads = 1;
    charm_exp_t exp2_wake;
    assert(charm_exp_init_cfg(&exp2_wake, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK,
                              CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    assert(!fb.ce_glitched_low);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);
    assert((charm_exp_get_output_shadow(&exp2_wake) & CHARM_EXP2_CHG_CE) != 0u);

    /* Also verify OUTPUT read NACK on wake fails closed to CE=1 with zero LOW glitch. */
    fb.nack_pca2_out_reads = 1;
    charm_exp_t exp2_wake2;
    assert(charm_exp_init_cfg(&exp2_wake2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK,
                              CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    assert(!fb.ce_glitched_low);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);

    /* Counterexample 1c: 41C following wake MUST keep CHG_CE=1 (hysteresis <= 40.0 C); 39.5C releases. */
    fb.temp_c_x10 = 410;
    assert(charm_power_sample_status2(&exp1, &exp2_wake2, &ops, &st) == ESP_OK);
    assert(st.chg_thermal_inhibited && !fb.ce_glitched_low);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);

    fb.track_ce_glitch = false;
    fb.temp_c_x10 = 395;
    assert(charm_power_sample_status2(&exp1, &exp2_wake2, &ops, &st) == ESP_OK);
    assert(!st.chg_thermal_inhibited);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) == 0u);

    /* Counterexample 1d: 44C INPUT NACK (PGOOD# read fails) MUST STILL sample U10 temp,
     * drive CHG_CE=1, mark usb_vbus_valid=false, and retain 45 s periodic thermal wake timer! */
    fb.temp_c_x10 = 440;
    fb.nack_pca2_in_reads = 2; /* Both INPUT0 & INPUT1 NACK */
    int temp_reads_before = fb.temp_reads;
    esp_err_t in_err = charm_power_sample_status2(&exp1, &exp2_wake2, &ops, &st);
    assert(in_err != ESP_OK);
    assert(fb.temp_reads == temp_reads_before + 1);
    assert(st.chg_thermal_inhibited);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);
    assert(!st.usb_vbus_valid);
    assert(charm_power_sleep_wake_sec_checked(0u, st.usb_vbus_present, st.usb_vbus_valid, true) ==
           CHARM_POWER_VBUS_SLEEP_WAKE_SEC);
    assert(charm_power_sleep_wake_sec_checked(0u, false, true, false) ==
           CHARM_POWER_VBUS_SLEEP_WAKE_SEC);

    /* Counterexample 1e: prepare_deep_sleep2 retries failed CE write and verifies readback. */
    fb.temp_c_x10 = 440;
    fb.pca2_regs[PCA9535_REG_OUTPUT1] &= (uint8_t)~(uint8_t)(CHARM_EXP2_CHG_CE >> 8);
    fb.nack_pca2_out1_writes = 1; /* First CE write NACKs, retry succeeds */
    assert(charm_power_prepare_deep_sleep2(&exp1, &exp2_wake2, &ops, true, false) == ESP_OK);
    assert((fb.pca2_regs[PCA9535_REG_OUTPUT1] & (uint8_t)(CHARM_EXP2_CHG_CE >> 8)) != 0u);

    /* Exhausting all CE write retries when hardware latch is not inhibited MUST propagate error. */
    fb.pca2_regs[PCA9535_REG_OUTPUT1] &= (uint8_t)~(uint8_t)(CHARM_EXP2_CHG_CE >> 8);
    fb.nack_pca2_out1_writes = 10;
    assert(charm_power_prepare_deep_sleep2(&exp1, &exp2_wake2, &ops, true, false) != ESP_OK);
    fb.nack_pca2_out1_writes = 0;

    charm_exp_deinit(&exp2_wake2);
    charm_exp_deinit(&exp2_wake);
    charm_exp_deinit(&exp2);
    charm_exp_deinit(&exp1);

    /* Counterexample 2a (P1-FW-2): Exact continuous 60,000 ms rolling window across arbitrary ms phases.
     * Single interval [100500, 115500) = 15,000 ms MUST remain 15,000 ms (allowed=0) at t=160000
     * and reject a +1200B (400 ms) reservation (never booking 15,400 ms inside [100400, 160400)). */
    charm_lte_duty_t d = {0};
    charm_power_lte_duty_boot(&d, false, 100000);
    assert(charm_power_lte_duty_record_tx_ms(&d, 100500, 15000u, 115500) == 15000u);
    assert(charm_power_lte_duty_active_ms(&d, 159999) == 15000u);
    assert(!charm_power_lte_tx_allowed_ex(4000u, false, 250, true, false,
                                          charm_power_lte_duty_active_ms(&d, 159999), false));
    assert(charm_power_lte_duty_active_ms(&d, 160000) == 15000u);
    assert(!charm_power_lte_tx_allowed_ex(4000u, false, 250, true, false,
                                          charm_power_lte_duty_active_ms(&d, 160000), false));
    uint32_t out_ms = 0u;
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&d, 160000, 400u, 160000, &out_ms));
    assert(out_ms == 15000u);
    assert(charm_power_lte_duty_active_ms(&d, 160500) == 15000u);
    assert(charm_power_lte_duty_active_ms(&d, 160501) == 14999u);
    /* At t=160900, [100900, 115500) has 14,600 ms left; reserving [160900, 161300) (400 ms)
     * slides [100900, 101300) out 1-for-1 so rolling sum at t=161300 stays exact 14,600 ms. */
    assert(charm_power_lte_duty_active_ms(&d, 160900) == 14600u);
    assert(charm_power_lte_duty_try_reserve_tx_ms(&d, 160900, 400u, 160900, &out_ms));
    assert(out_ms == 14600u);
    /* With 14,600 ms in [100500, 115100), reserving [160000, 160400) (400 ms where t-60s is idle)
     * reaches exact 15,000 ms cap and the next non-overlapping +100 ms [160400, 160500) is rejected! */
    charm_power_lte_duty_boot(&d, false, 100000);
    assert(charm_power_lte_duty_record_tx_ms(&d, 100500, 14600u, 115100) == 14600u);
    assert(charm_power_lte_duty_try_reserve_tx_ms(&d, 160000, 400u, 160000, &out_ms));
    assert(out_ms == 15000u);
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&d, 160400, 100u, 160400, &out_ms));

    /* Arbitrary millisecond phase sweep: [base, base+15000) checked at base+59500..base+60000. */
    const int64_t phases[] = {100123, 100777, 100999};
    for (size_t i = 0; i < sizeof(phases) / sizeof(phases[0]); i++) {
        charm_lte_duty_t dp = {0};
        charm_power_lte_duty_boot(&dp, false, phases[i]);
        assert(charm_power_lte_duty_record_tx_ms(&dp, phases[i], 15000u, phases[i] + 15000) == 15000u);
        int64_t boundary_sec_ms = ((phases[i] / 1000) + 60) * 1000;
        assert(charm_power_lte_duty_active_ms(&dp, boundary_sec_ms) == 15000u);
        assert(!charm_power_lte_duty_try_reserve_tx_ms(&dp, boundary_sec_ms, 250u,
                                                       boundary_sec_ms, NULL));
        assert(charm_power_lte_duty_active_ms(&dp, phases[i] + 60000) == 15000u);
        assert(charm_power_lte_duty_active_ms(&dp, phases[i] + 60001) == 14999u);
    }

    /* R1 P1-A regression: Future-booked reservation horizon (duty->last_sec > wake_ms/1000)
     * MUST NOT be treated as an RTC clock reset on deep-sleep wake or SW/WDT reboot!
     * Exact counterexample: TX at 187,237 ms books through 189,988 ms (last_sec=189),
     * wake/reset at 187,671 ms (sec=187 < 189) must preserve last_sec=189 and <= 15,000 ms cap. */
    charm_lte_duty_t fd = {0};
    charm_lte_duty_t fd_noinit = {0};
    charm_power_lte_duty_boot_ex(&fd, &fd_noinit, CHARM_BOOT_COLD_OR_POR, 100000);
    assert(charm_power_lte_duty_try_reserve_tx_ms(&fd, 130000, 12249u, 142249, &out_ms));
    assert(out_ms == 12249u);
    assert(charm_power_lte_duty_try_reserve_tx_ms(&fd, 187237, 2751u, 187237, &out_ms));
    assert(out_ms == 15000u);
    assert(fd.last_sec == 189 && fd.last_obs_sec == 187);
    charm_power_lte_duty_sync_backup(&fd, &fd_noinit);

    /* Case A1: charm_power_lte_duty_boot(true, 187671) keeps last_sec=189, rejects +1 ms. */
    charm_lte_duty_t fd_wake = fd;
    charm_power_lte_duty_boot(&fd_wake, true, 187671);
    assert(fd_wake.last_sec == 189);
    assert(charm_power_lte_duty_active_ms(&fd_wake, 187671) == 15000u);
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&fd_wake, 189988, 1u, 187671, &out_ms));

    /* Case A2: charm_power_lte_duty_boot_ex(DEEP_SLEEP & SW_OR_WDT, 187671) keeps last_sec=189, rejects +1 ms. */
    charm_lte_duty_t fd_ds = fd;
    charm_lte_duty_t fd_ds_ni = fd_noinit;
    charm_power_lte_duty_boot_ex(&fd_ds, &fd_ds_ni, CHARM_BOOT_DEEP_SLEEP, 187671);
    assert(fd_ds.last_sec == 189);
    assert(charm_power_lte_duty_active_ms(&fd_ds, 187671) == 15000u);
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&fd_ds, 189988, 1u, 187671, &out_ms));

    charm_lte_duty_t fd_sw = {0};
    charm_lte_duty_t fd_sw_ni = fd_noinit;
    charm_power_lte_duty_boot_ex(&fd_sw, &fd_sw_ni, CHARM_BOOT_SW_OR_WDT, 187671);
    assert(fd_sw.last_sec == 189);
    assert(charm_power_lte_duty_active_ms(&fd_sw, 187671) == 15000u);
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&fd_sw, 189988, 1u, 187671, &out_ms));

    /* Case A3: True high-uptime RTC_RWDT_RST clock reset (187s -> 0s) with future_lead=2 s
     * preserves pre-reset bucket ages (last_sec = 0 + 2 = 2, NOT 0) so no bucket evicts early! */
    charm_lte_duty_t fd_rst = {0};
    charm_lte_duty_t fd_rst_ni = fd_noinit;
    charm_power_lte_duty_boot_ex(&fd_rst, &fd_rst_ni, CHARM_BOOT_SW_OR_WDT, 200);
    assert(fd_rst.last_obs_sec == 0 && fd_rst.last_sec == 2);
    assert(charm_power_lte_duty_active_ms(&fd_rst, 200) == 15000u);
    assert(!charm_power_lte_duty_try_reserve_tx_ms(&fd_rst, 200, 1u, 200, &out_ms));
    /* Pre-reset bucket 130 (age 57 s at reset) must STILL be inside 60 s window at t=2500 ms (age 59.5 s)! */
    assert(charm_power_lte_duty_active_ms(&fd_rst, 2500) == 15000u);

    /* Case A4: Repeated interleaved future-booked reservations + wakes/SW-reboots NEVER exceed 15,000 ms
     * in any exact 1-ms rolling 60,000 ms window! */
    charm_lte_duty_t fz = {0};
    charm_lte_duty_t fz_ni = {0};
    charm_power_lte_duty_boot_ex(&fz, &fz_ni, CHARM_BOOT_COLD_OR_POR, 100000);
    int64_t fz_starts[256];
    int64_t fz_ends[256];
    size_t fz_n = 0u;
    uint32_t rng = 0xC0FFEE1Du;
    int64_t t_cur = 120000;
    for (int step = 0; step < 120 && fz_n < 256u; step++) {
        rng = rng * 1664525u + 1013904223u;
        int64_t dt = (int64_t)(rng % 1800u) + 50;
        t_cur += dt;
        rng = rng * 1664525u + 1013904223u;
        uint32_t dur = (rng % 2600u) + 250u;
        int64_t s_ms = t_cur;
        if (fz_n > 0u && fz_ends[fz_n - 1u] > s_ms) {
            s_ms = fz_ends[fz_n - 1u];
        }
        if (charm_power_lte_duty_try_reserve_tx_ms(&fz, s_ms, dur, t_cur, NULL)) {
            fz_starts[fz_n] = s_ms;
            fz_ends[fz_n] = s_ms + (int64_t)dur;
            fz_n++;
            charm_power_lte_duty_sync_backup(&fz, &fz_ni);
            /* Verify exact rolling 60,000 ms sum at interval end <= 15,000 ms. */
            int64_t win_end = fz_ends[fz_n - 1u];
            int64_t win_start = win_end - 60000;
            int64_t exact_sum = 0;
            for (size_t k = 0; k < fz_n; k++) {
                int64_t lo = (fz_starts[k] > win_start) ? fz_starts[k] : win_start;
                int64_t hi = (fz_ends[k] < win_end) ? fz_ends[k] : win_end;
                if (hi > lo) {
                    exact_sum += (hi - lo);
                }
            }
            assert(exact_sum <= (int64_t)CHARM_LTE_TX_MAX_ACTIVE_MS);
        }
        if ((step % 3) == 0) {
            charm_power_lte_duty_boot(&fz, true, t_cur + 100);
        } else if ((step % 3) == 1) {
            memset(&fz, 0, sizeof(fz));
            charm_power_lte_duty_boot_ex(&fz, &fz_ni, CHARM_BOOT_SW_OR_WDT, t_cur + 100);
        } else {
            charm_power_lte_duty_boot_ex(&fz, &fz_ni, CHARM_BOOT_DEEP_SLEEP, t_cur + 100);
        }
    }
}

int main(void)
{
    test_pca9535_boot_and_masks();
    test_emmc_cfg();
    test_i2c0_sensors_and_power();
    test_rev_a1d_p1_fw1_and_fw2();
    printf("test_board_drivers: ALL PASS\n");
    return 0;
}
