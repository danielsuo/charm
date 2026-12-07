/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "i2c0_devices.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"

static const char *TAG = "charm.i2c0";

typedef struct {
    uint8_t addr7;
    i2c_master_dev_handle_t handle;
} i2c_dev_slot_t;

static struct {
    bool initialized;
    i2c_master_bus_handle_t bus;
    SemaphoreHandle_t lock;
    i2c_dev_slot_t slots[10];
} s_i2c0 = {0};

static esp_err_t get_or_add_dev(uint8_t addr7, i2c_master_dev_handle_t *out)
{
    for (size_t i = 0; i < sizeof(s_i2c0.slots) / sizeof(s_i2c0.slots[0]); i++) {
        if (s_i2c0.slots[i].handle && s_i2c0.slots[i].addr7 == addr7) {
            *out = s_i2c0.slots[i].handle;
            return ESP_OK;
        }
    }
    for (size_t i = 0; i < sizeof(s_i2c0.slots) / sizeof(s_i2c0.slots[0]); i++) {
        if (!s_i2c0.slots[i].handle) {
            const i2c_device_config_t cfg = {
                .dev_addr_length = I2C_ADDR_BIT_LEN_7,
                .device_address = addr7,
                .scl_speed_hz = CHARM_I2C_FREQ_HZ,
            };
            esp_err_t err = i2c_master_bus_add_device(s_i2c0.bus, &cfg, &s_i2c0.slots[i].handle);
            if (err == ESP_OK) {
                s_i2c0.slots[i].addr7 = addr7;
                *out = s_i2c0.slots[i].handle;
            }
            return err;
        }
    }
    return ESP_ERR_NO_MEM;
}

static esp_err_t esp_i2c0_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len)
{
    (void)ctx;
    if (!s_i2c0.initialized || !tx || tx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
    i2c_master_dev_handle_t dev = NULL;
    esp_err_t err = get_or_add_dev(addr7, &dev);
    if (err == ESP_OK) {
        err = i2c_master_transmit(dev, tx, tx_len, 100);
    }
    xSemaphoreGive(s_i2c0.lock);
    return err;
}

static esp_err_t esp_i2c0_write_read(void *ctx, uint8_t addr7,
                                     const uint8_t *tx, size_t tx_len,
                                     uint8_t *rx, size_t rx_len)
{
    (void)ctx;
    if (!s_i2c0.initialized || !tx || tx_len == 0 || !rx || rx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
    i2c_master_dev_handle_t dev = NULL;
    esp_err_t err = get_or_add_dev(addr7, &dev);
    if (err == ESP_OK) {
        err = i2c_master_transmit_receive(dev, tx, tx_len, rx, rx_len, 100);
    }
    xSemaphoreGive(s_i2c0.lock);
    return err;
}
#endif

esp_err_t charm_i2c0_bus_init(void)
{
#if defined(ESP_PLATFORM)
    if (s_i2c0.initialized) {
        return ESP_OK;
    }
    s_i2c0.lock = xSemaphoreCreateMutex();
    if (!s_i2c0.lock) {
        return ESP_ERR_NO_MEM;
    }
    const i2c_master_bus_config_t bus_cfg = {
        .i2c_port = CHARM_I2C_PORT,
        .sda_io_num = CHARM_GPIO_I2C_SDA,
        .scl_io_num = CHARM_GPIO_I2C_SCL,
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = false,
    };
    esp_err_t err = i2c_master_new_bus(&bus_cfg, &s_i2c0.bus);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "i2c_master_new_bus failed: %s", esp_err_to_name(err));
        vSemaphoreDelete(s_i2c0.lock);
        s_i2c0.lock = NULL;
        return err;
    }
    s_i2c0.initialized = true;
    return ESP_OK;
#else
    return ESP_OK;
#endif
}

void charm_i2c0_bus_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (!s_i2c0.initialized) {
        return;
    }
    for (size_t i = 0; i < sizeof(s_i2c0.slots) / sizeof(s_i2c0.slots[0]); i++) {
        if (s_i2c0.slots[i].handle) {
            i2c_master_bus_rm_device(s_i2c0.slots[i].handle);
            s_i2c0.slots[i].handle = NULL;
        }
    }
    if (s_i2c0.bus) {
        i2c_del_master_bus(s_i2c0.bus);
        s_i2c0.bus = NULL;
    }
    if (s_i2c0.lock) {
        vSemaphoreDelete(s_i2c0.lock);
        s_i2c0.lock = NULL;
    }
    s_i2c0.initialized = false;
#endif
}

esp_err_t charm_i2c0_get_ops(charm_i2c_ops_t *out_ops)
{
    if (!out_ops) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!s_i2c0.initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    out_ops->write = esp_i2c0_write;
    out_ops->write_read = esp_i2c0_write_read;
    out_ops->ctx = NULL;
    return ESP_OK;
#else
    memset(out_ops, 0, sizeof(*out_ops));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

static bool probe_addr(const charm_i2c_ops_t *i2c, uint8_t addr7, uint8_t reg)
{
    uint8_t dummy = 0;
    return i2c->write_read(i2c->ctx, addr7, &reg, 1, &dummy, 1) == ESP_OK;
}

esp_err_t charm_i2c0_scan(const charm_i2c_ops_t *i2c, charm_i2c0_inventory_t *out_inv)
{
    if (!i2c || !i2c->write_read || !out_inv) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out_inv, 0, sizeof(*out_inv));
    out_inv->pca9535 = probe_addr(i2c, CHARM_I2C_ADDR_PCA9535, 0x00u);
    out_inv->max17048 = probe_addr(i2c, CHARM_I2C_ADDR_MAX17048, 0x08u);
    out_inv->lsm6ds3 = probe_addr(i2c, CHARM_I2C_ADDR_LSM6DS3, 0x0Fu);
    out_inv->drv2605 = probe_addr(i2c, CHARM_I2C_ADDR_DRV2605L, 0x00u);
    out_inv->ft6336 = probe_addr(i2c, CHARM_I2C_ADDR_FT6336U, 0xA8u);
    uint8_t reg16[2] = {0x00u, 0x00u};
    uint8_t rx = 0;
    out_inv->st25dv_user = (i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_ST25DV_USER, reg16, 2, &rx, 1) == ESP_OK);
    out_inv->st25dv_sys = (i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_ST25DV_SYS, reg16, 2, &rx, 1) == ESP_OK);
    return ESP_OK;
}

/* --- MAX17048G+T10 (0x36) --- */
#define MAX17048_REG_VCELL  0x02u
#define MAX17048_REG_SOC    0x04u
#define MAX17048_REG_MODE   0x06u
#define MAX17048_REG_CRATE  0x16u

esp_err_t charm_fg_read(const charm_i2c_ops_t *i2c, charm_fg_reading_t *out)
{
    if (!i2c || !i2c->write_read || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = MAX17048_REG_VCELL;
    uint8_t buf[4] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_MAX17048, &reg, 1, buf, 4);
    if (err != ESP_OK) {
        return err;
    }
    uint16_t vcell_raw = ((uint16_t)buf[0] << 8) | (uint16_t)buf[1];
    uint16_t soc_raw = ((uint16_t)buf[2] << 8) | (uint16_t)buf[3];

    /* 78.125 uV/LSB = (5 / 64) mV/LSB */
    out->vcell_mv = (uint16_t)(((uint32_t)vcell_raw * 5u) >> 6);
    out->soc_x256 = soc_raw;
    uint32_t pct_rounded = ((uint32_t)soc_raw + 128u) >> 8;
    out->soc_pct = (pct_rounded > 100u) ? 100u : (uint8_t)pct_rounded;

    uint8_t crate_reg = MAX17048_REG_CRATE;
    uint8_t crate_buf[2] = {0};
    if (i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_MAX17048, &crate_reg, 1, crate_buf, 2) == ESP_OK) {
        out->crate_x256 = (int16_t)(((uint16_t)crate_buf[0] << 8) | (uint16_t)crate_buf[1]);
    } else {
        out->crate_x256 = 0;
    }
    return ESP_OK;
}

esp_err_t charm_fg_quick_start(const charm_i2c_ops_t *i2c)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t cmd[3] = {MAX17048_REG_MODE, 0x40u, 0x00u};
    return i2c->write(i2c->ctx, CHARM_I2C_ADDR_MAX17048, cmd, sizeof(cmd));
}

/* --- LSM6DS3TR-C (0x6B) --- */
#define LSM6_REG_WHO_AM_I   0x0Fu
#define LSM6_REG_CTRL1_XL   0x10u
#define LSM6_REG_CTRL2_G    0x11u
#define LSM6_REG_CTRL3_C    0x12u
#define LSM6_REG_OUTX_L_G   0x22u
#define LSM6_REG_TAP_CFG    0x58u
#define LSM6_REG_WAKE_THS   0x5Bu
#define LSM6_REG_MD1_CFG    0x5Eu

static esp_err_t write_reg8(const charm_i2c_ops_t *i2c, uint8_t addr7, uint8_t reg, uint8_t val)
{
    uint8_t buf[2] = {reg, val};
    return i2c->write(i2c->ctx, addr7, buf, sizeof(buf));
}

esp_err_t charm_imu_init(const charm_i2c_ops_t *i2c)
{
    if (!i2c || !i2c->write || !i2c->write_read) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = LSM6_REG_WHO_AM_I;
    uint8_t who = 0;
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_LSM6DS3, &reg, 1, &who, 1);
    if (err != ESP_OK) {
        return err;
    }
    if (who != CHARM_LSM6DS3_WHO_AM_I_VAL) {
        return ESP_ERR_NOT_FOUND;
    }

    /* CTRL3_C: BDU=1 (bit 6), IF_INC=1 (bit 2) = 0x44 */
    err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL3_C, 0x44u);
    /* CTRL1_XL: ODR=104 Hz (0x40), FS=+/-4g (0x08) -> 0x48 */
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL1_XL, 0x48u);
    }
    /* CTRL2_G: ODR=104 Hz (0x40), FS=500 dps (0x04) -> 0x44 */
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL2_G, 0x44u);
    }
    return err;
}

esp_err_t charm_imu_read(const charm_i2c_ops_t *i2c, charm_imu_sample_t *out)
{
    if (!i2c || !i2c->write_read || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = LSM6_REG_OUTX_L_G;
    uint8_t raw[12] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_LSM6DS3, &reg, 1, raw, sizeof(raw));
    if (err != ESP_OK) {
        return err;
    }
    for (int i = 0; i < 3; i++) {
        int16_t g = (int16_t)((uint16_t)raw[i * 2] | ((uint16_t)raw[i * 2 + 1] << 8));
        int16_t a = (int16_t)((uint16_t)raw[6 + i * 2] | ((uint16_t)raw[7 + i * 2] << 8));
        /* +/-500 dps = 17.50 mdps/LSB; +/-4g = 0.122 mg/LSB */
        out->gyro_mdps[i] = ((int32_t)g * 35) / 2;
        out->accel_mg[i] = ((int32_t)a * 122) / 1000;
    }
    return ESP_OK;
}

esp_err_t charm_imu_sleep(const charm_i2c_ops_t *i2c, bool enable_wake_irq)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    /* Power down gyro always in sleep. */
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL2_G, 0x00u);
    if (err != ESP_OK) {
        return err;
    }
    if (!enable_wake_irq) {
        return write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL1_XL, 0x00u);
    }
    /* Low-power 26 Hz accel + wake-up threshold on INT1 */
    err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_CTRL1_XL, 0x20u);
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_TAP_CFG, 0x90u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_WAKE_THS, 0x04u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_LSM6DS3, LSM6_REG_MD1_CFG, 0x20u);
    }
    return err;
}

/* --- DRV2605LDGSR (0x5A) --- */
#define DRV2605_REG_MODE     0x01u
#define DRV2605_REG_LIB      0x03u
#define DRV2605_REG_WAVESEQ1 0x04u
#define DRV2605_REG_WAVESEQ2 0x05u
#define DRV2605_REG_GO       0x0Cu
#define DRV2605_REG_FEEDBACK 0x1Au

esp_err_t charm_haptics_init(const charm_i2c_ops_t *i2c, bool lra_mode)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    /* Internal trigger mode (0x00), exit standby */
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x00u);
    if (err == ESP_OK) {
        /* Bit 7 selects LRA (1) vs ERM (0); keep default gain/brake fields */
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_FEEDBACK, lra_mode ? 0xB6u : 0x36u);
    }
    if (err == ESP_OK) {
        /* Library 6 = LRA, Library 1 = ERM TS2200 A */
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_LIB, lra_mode ? 0x06u : 0x01u);
    }
    return err;
}

esp_err_t charm_haptics_play_effect(const charm_i2c_ops_t *i2c, uint8_t waveform_id)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_WAVESEQ1, waveform_id);
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_WAVESEQ2, 0x00u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_GO, 0x01u);
    }
    return err;
}

esp_err_t charm_haptics_standby(const charm_i2c_ops_t *i2c)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x40u);
}

/* --- FT6336U (0x38) --- */
esp_err_t charm_touch_read(const charm_i2c_ops_t *i2c, charm_touch_point_t *out)
{
    if (!i2c || !i2c->write_read || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out, 0, sizeof(*out));
    uint8_t reg = 0x02u;
    uint8_t buf[5] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_FT6336U, &reg, 1, buf, sizeof(buf));
    if (err != ESP_OK) {
        return err;
    }
    out->points = buf[0] & 0x0Fu;
    out->touched = (out->points > 0 && out->points <= 2);
    out->event_flag = (buf[1] >> 6) & 0x03u;
    out->x = (uint16_t)(((uint16_t)(buf[1] & 0x0Fu) << 8) | buf[2]);
    out->y = (uint16_t)(((uint16_t)(buf[3] & 0x0Fu) << 8) | buf[4]);
    return ESP_OK;
}

/* --- ST25DV04K (0x57 sys UID @ 0x0018..0x001F) --- */
esp_err_t charm_nfc_read_uid(const charm_i2c_ops_t *i2c, uint8_t uid_out[8])
{
    if (!i2c || !i2c->write_read || !uid_out) {
        return ESP_ERR_INVALID_ARG;
    }
    const uint8_t reg16[2] = {0x00u, 0x18u};
    return i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_ST25DV_SYS, reg16, 2, uid_out, 8);
}
