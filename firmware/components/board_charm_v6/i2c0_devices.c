/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "i2c0_devices.h"
#include "bmi270_config_blob.h"

#include <string.h>

static uint8_t s_default_mux_mask = CHARM_I2C_MUX_CH_NONE;
static charm_touch_ic_t s_detected_touch_ic = CHARM_TOUCH_IC_NONE;

#if defined(ESP_PLATFORM)
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"

static const char *TAG = "charm.i2c0";

typedef struct {
    uint8_t addr7;
    i2c_master_dev_handle_t handle;
} i2c_dev_slot_t;

static struct {
    bool initialized;
    i2c_master_bus_handle_t bus;
    SemaphoreHandle_t lock;
    i2c_dev_slot_t slots[12];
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

static esp_err_t i2c0_raw_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len)
{
    (void)ctx;
    if (!s_i2c0.initialized || !tx || tx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_dev_handle_t dev = NULL;
    esp_err_t err = get_or_add_dev(addr7, &dev);
    if (err == ESP_OK) {
        err = i2c_master_transmit(dev, tx, tx_len, 100);
    }
    return err;
}

static esp_err_t i2c0_raw_write_read(void *ctx, uint8_t addr7,
                                     const uint8_t *tx, size_t tx_len,
                                     uint8_t *rx, size_t rx_len)
{
    (void)ctx;
    if (!s_i2c0.initialized || !tx || tx_len == 0 || !rx || rx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    i2c_master_dev_handle_t dev = NULL;
    esp_err_t err = get_or_add_dev(addr7, &dev);
    if (err == ESP_OK) {
        err = i2c_master_transmit_receive(dev, tx, tx_len, rx, rx_len, 100);
    }
    return err;
}

static esp_err_t esp_i2c0_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len)
{
    if (!s_i2c0.initialized || !tx || tx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
    esp_err_t err = i2c0_raw_write(ctx, addr7, tx, tx_len);
    xSemaphoreGive(s_i2c0.lock);
    return err;
}

static esp_err_t esp_i2c0_write_read(void *ctx, uint8_t addr7,
                                     const uint8_t *tx, size_t tx_len,
                                     uint8_t *rx, size_t rx_len)
{
    if (!s_i2c0.initialized || !tx || tx_len == 0 || !rx || rx_len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
    esp_err_t err = i2c0_raw_write_read(ctx, addr7, tx, tx_len, rx, rx_len);
    xSemaphoreGive(s_i2c0.lock);
    return err;
}

static const charm_i2c_ops_t s_i2c0_raw_ops = {
    .write = i2c0_raw_write,
    .write_read = i2c0_raw_write_read,
    .ctx = NULL,
};

i2c_master_bus_handle_t board_charm_i2c0_bus_handle(void)
{
    return s_i2c0.initialized ? s_i2c0.bus : NULL;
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
    esp_err_t err = i2c_new_master_bus(&bus_cfg, &s_i2c0.bus);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "i2c_new_master_bus failed: %s", esp_err_to_name(err));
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
    s_default_mux_mask = CHARM_I2C_MUX_CH_NONE;
    s_detected_touch_ic = CHARM_TOUCH_IC_NONE;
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

esp_err_t charm_i2c_mux_select(const charm_i2c_ops_t *i2c, uint8_t ch_mask)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return i2c->write(i2c->ctx, CHARM_I2C_ADDR_MUX, &ch_mask, 1);
}

void charm_i2c0_set_default_mux_mask(uint8_t ch_mask)
{
#if defined(ESP_PLATFORM)
    if (s_i2c0.initialized && s_i2c0.lock) {
        xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
        s_default_mux_mask = ch_mask;
        xSemaphoreGive(s_i2c0.lock);
        return;
    }
#endif
    s_default_mux_mask = ch_mask;
}

uint8_t charm_i2c0_get_default_mux_mask(void)
{
    return s_default_mux_mask;
}

typedef esp_err_t (*mux_i2c_op_fn)(const charm_i2c_ops_t *i2c, void *arg);

static esp_err_t run_mux_bracketed(const charm_i2c_ops_t *i2c, uint8_t ch_mask,
                                   mux_i2c_op_fn fn, void *arg)
{
    if (!i2c || !i2c->write || !fn) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (i2c->write == esp_i2c0_write) {
        if (!s_i2c0.initialized || !s_i2c0.lock) {
            return ESP_ERR_INVALID_STATE;
        }
        xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
        esp_err_t err = i2c0_raw_write(NULL, CHARM_I2C_ADDR_MUX, &ch_mask, 1);
        if (err == ESP_OK) {
            err = fn(&s_i2c0_raw_ops, arg);
            esp_err_t restore_err = ESP_OK;
            if (s_default_mux_mask != ch_mask) {
                restore_err = i2c0_raw_write(NULL, CHARM_I2C_ADDR_MUX, &s_default_mux_mask, 1);
            }
            if (err == ESP_OK) {
                err = restore_err;
            }
        }
        xSemaphoreGive(s_i2c0.lock);
        return err;
    }
#endif
    esp_err_t err = charm_i2c_mux_select(i2c, ch_mask);
    if (err != ESP_OK) {
        return err;
    }
    err = fn(i2c, arg);
    esp_err_t close_err = (s_default_mux_mask != ch_mask)
                              ? charm_i2c_mux_select(i2c, s_default_mux_mask)
                              : ESP_OK;
    return (err != ESP_OK) ? err : close_err;
}

esp_err_t charm_i2c0_run_with_mux(uint8_t ch_mask, charm_i2c0_mux_cb_t cb, void *ctx)
{
    if (!cb) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!s_i2c0.initialized || !s_i2c0.lock) {
        return ESP_ERR_INVALID_STATE;
    }
    xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
    esp_err_t err = i2c0_raw_write(NULL, CHARM_I2C_ADDR_MUX, &ch_mask, 1);
    if (err == ESP_OK) {
        err = cb(ctx);
        esp_err_t restore_err = ESP_OK;
        if (s_default_mux_mask != ch_mask) {
            restore_err = i2c0_raw_write(NULL, CHARM_I2C_ADDR_MUX, &s_default_mux_mask, 1);
        }
        if (err == ESP_OK) {
            err = restore_err;
        }
    }
    xSemaphoreGive(s_i2c0.lock);
    return err;
#else
    (void)ch_mask;
    return cb(ctx);
#endif
}

static bool probe_addr(const charm_i2c_ops_t *i2c, uint8_t addr7, uint8_t reg, uint8_t *out_val)
{
    uint8_t dummy = 0;
    esp_err_t err = i2c->write_read(i2c->ctx, addr7, &reg, 1, &dummy, 1);
    if (err == ESP_OK && out_val) {
        *out_val = dummy;
    }
    return err == ESP_OK;
}

static esp_err_t i2c0_scan_unlocked(const charm_i2c_ops_t *i2c, charm_i2c0_inventory_t *out_inv)
{
    if (i2c->write) {
        out_inv->tca9548 = (charm_i2c_mux_select(i2c, CHARM_I2C_MUX_CH_NONE) == ESP_OK);
    }

    out_inv->pca9535 = probe_addr(i2c, CHARM_I2C_ADDR_PCA9535, 0x00u, NULL);
    out_inv->pca9535_2 = probe_addr(i2c, CHARM_I2C_ADDR_PCA9535_2, 0x00u, NULL);
    out_inv->max17048 = probe_addr(i2c, CHARM_I2C_ADDR_MAX17048, 0x08u, NULL);

    uint8_t chip_id = 0;
    out_inv->bmi270 = probe_addr(i2c, CHARM_I2C_ADDR_BMI270, CHARM_BMI270_CHIP_ID_REG, &chip_id) &&
                      (chip_id == CHARM_BMI270_CHIP_ID_VAL);

    if (out_inv->tca9548) {
        if (charm_i2c_mux_select(i2c, CHARM_I2C_MUX_CH_HAPTIC) == ESP_OK) {
            out_inv->drv2605 = probe_addr(i2c, CHARM_I2C_ADDR_DRV2605L, 0x00u, NULL);
        }
        if (charm_i2c_mux_select(i2c, CHARM_I2C_MUX_CH_CAM) == ESP_OK) {
            const uint8_t ov5640_pid_reg[2] = {0x30u, 0x0Au};
            uint8_t ov5640_pid_hi = 0;
            out_inv->ov5640 = (i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_CAM_OV5640,
                                               ov5640_pid_reg, sizeof(ov5640_pid_reg),
                                               &ov5640_pid_hi, 1) == ESP_OK) &&
                              (ov5640_pid_hi == 0x56u);
            out_inv->ov2640 = probe_addr(i2c, CHARM_I2C_ADDR_CAM_OV2640, 0x0Au, NULL);
        }
        if (charm_i2c_mux_select(i2c, CHARM_I2C_MUX_CH_TOUCH) == ESP_OK) {
            out_inv->cst820 = probe_addr(i2c, CHARM_I2C_ADDR_TOUCH_CST820, 0x02u, NULL);
            out_inv->ft3168 = probe_addr(i2c, CHARM_I2C_ADDR_TOUCH_FT3168, 0x02u, NULL);
        }
        (void)charm_i2c_mux_select(i2c, s_default_mux_mask);
    }
    return ESP_OK;
}

esp_err_t charm_i2c0_scan(const charm_i2c_ops_t *i2c, charm_i2c0_inventory_t *out_inv)
{
    if (!i2c || !i2c->write_read || !out_inv) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out_inv, 0, sizeof(*out_inv));
#if defined(ESP_PLATFORM)
    if (i2c->write == esp_i2c0_write) {
        if (!s_i2c0.initialized || !s_i2c0.lock) {
            return ESP_ERR_INVALID_STATE;
        }
        xSemaphoreTake(s_i2c0.lock, portMAX_DELAY);
        esp_err_t err = i2c0_scan_unlocked(&s_i2c0_raw_ops, out_inv);
        xSemaphoreGive(s_i2c0.lock);
        return err;
    }
#endif
    return i2c0_scan_unlocked(i2c, out_inv);
}

/* --- U7 MAX17048G+T10 (0x36) --- */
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

/* --- U10 BMI270 (0x68) --- */
#define BMI270_REG_CHIP_ID          0x00u
#define BMI270_REG_DATA_8           0x0Cu
#define BMI270_REG_INTERNAL_STATUS  0x21u
#define BMI270_REG_TEMPERATURE_0    0x22u  /* LE int16 (0x22..0x23): 23.0 C + raw/512 K; 0x8000 = invalid */
#define BMI270_REG_FEAT_PAGE        0x2Fu
#define BMI270_REG_ANYMO_1          0x3Cu  /* Page 1: [10:0] duration (20ms/LSB), [15:13] x/y/z_en */
#define BMI270_REG_ACC_CONF         0x40u
#define BMI270_REG_ACC_RANGE        0x41u
#define BMI270_REG_GYR_CONF         0x42u
#define BMI270_REG_GYR_RANGE        0x43u
#define BMI270_REG_INT1_IO_CTRL     0x53u
#define BMI270_REG_INT1_MAP_FEAT    0x56u  /* bit 6 (0x40) = any_motion_out -> INT1 (0x58 is INT_MAP_DATA!) */
#define BMI270_REG_INIT_CTRL        0x59u
#define BMI270_REG_INIT_ADDR_0      0x5Bu
#define BMI270_REG_INIT_ADDR_1      0x5Cu
#define BMI270_REG_INIT_DATA        0x5Eu
#define BMI270_REG_PWR_CONF         0x7Cu
#define BMI270_REG_PWR_CTRL         0x7Du
#define BMI270_INIT_STATUS_MASK     0x0Fu
#define BMI270_INIT_STATUS_OK       0x01u
#define BMI270_CONFIG_CHUNK_BYTES   32u

static void bmi270_delay_ms(uint32_t ms)
{
#if defined(ESP_PLATFORM)
    vTaskDelay(pdMS_TO_TICKS(ms > 0u ? ms : 1u));
#else
    (void)ms;
#endif
}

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
    uint8_t reg = BMI270_REG_CHIP_ID;
    uint8_t chip_id = 0;
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_BMI270, &reg, 1, &chip_id, 1);
    if (err != ESP_OK) {
        return err;
    }
    if (chip_id != CHARM_BMI270_CHIP_ID_VAL) {
        return ESP_ERR_NOT_FOUND;
    }

    /* BST-BMI270-DS000 s4.4: disable adv_power_save, wait >=450 us, stream 8,192 B ASIC config,
     * assert INIT_CTRL=1, wait >=20 ms, and verify INTERNAL_STATUS[3:0] == 0x01 (init_ok). */
    err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CONF, 0x00u);
    if (err != ESP_OK) {
        return err;
    }
    bmi270_delay_ms(1u);

    uint8_t st_reg = BMI270_REG_INTERNAL_STATUS;
    uint8_t int_status = 0u;
    err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_BMI270, &st_reg, 1, &int_status, 1);
    if (err != ESP_OK) {
        return err;
    }
    if ((int_status & BMI270_INIT_STATUS_MASK) != BMI270_INIT_STATUS_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_INIT_CTRL, 0x00u);
        if (err != ESP_OK) {
            return err;
        }
        uint8_t burst[1u + BMI270_CONFIG_CHUNK_BYTES];
        burst[0] = BMI270_REG_INIT_DATA;
        for (size_t off = 0u; off < CHARM_BMI270_CONFIG_FILE_LEN; off += BMI270_CONFIG_CHUNK_BYTES) {
            uint16_t word_idx = (uint16_t)(off >> 1);
            uint8_t addr_cmd[3] = {
                BMI270_REG_INIT_ADDR_0,
                (uint8_t)(word_idx & 0x0Fu),
                (uint8_t)((word_idx >> 4) & 0xFFu),
            };
            err = i2c->write(i2c->ctx, CHARM_I2C_ADDR_BMI270, addr_cmd, sizeof(addr_cmd));
            if (err != ESP_OK) {
                return err;
            }
            memcpy(&burst[1], &s_bmi270_config_file[off], BMI270_CONFIG_CHUNK_BYTES);
            err = i2c->write(i2c->ctx, CHARM_I2C_ADDR_BMI270, burst, sizeof(burst));
            if (err != ESP_OK) {
                return err;
            }
        }
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_INIT_CTRL, 0x01u);
        if (err != ESP_OK) {
            return err;
        }
        bmi270_delay_ms(20u);

        bool init_ok = false;
        for (unsigned attempt = 0u; attempt < 10u; attempt++) {
            int_status = 0u;
            err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_BMI270, &st_reg, 1, &int_status, 1);
            if (err != ESP_OK) {
                return err;
            }
            if ((int_status & BMI270_INIT_STATUS_MASK) == BMI270_INIT_STATUS_OK) {
                init_ok = true;
                break;
            }
            bmi270_delay_ms(2u);
        }
        if (!init_ok) {
            return ESP_ERR_INVALID_STATE;
        }
    }

    /* Configure 100 Hz +/-4g accel & 100 Hz +/-500 dps gyro; enable acc+gyr+temp (0x0E). */
    err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_ACC_CONF, 0xA8u);
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_ACC_RANGE, 0x01u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_GYR_CONF, 0xA8u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_GYR_RANGE, 0x02u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CTRL, 0x0Eu);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CONF, 0x02u);
    }
    return err;
}

esp_err_t charm_imu_read(const charm_i2c_ops_t *i2c, charm_imu_sample_t *out)
{
    if (!i2c || !i2c->write_read || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = BMI270_REG_DATA_8;
    uint8_t raw[12] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_BMI270, &reg, 1, raw, sizeof(raw));
    if (err != ESP_OK) {
        return err;
    }
    for (int i = 0; i < 3; i++) {
        int16_t a = (int16_t)((uint16_t)raw[i * 2] | ((uint16_t)raw[i * 2 + 1] << 8));
        int16_t g = (int16_t)((uint16_t)raw[6 + i * 2] | ((uint16_t)raw[7 + i * 2] << 8));
        /* +/-4g: 8192 LSB/g; +/-500 dps: 65.536 LSB/dps */
        out->accel_mg[i] = ((int32_t)a * 1000) / 8192;
        out->gyro_mdps[i] = ((int32_t)g * 15625) / 1024;
    }
    return ESP_OK;
}

esp_err_t charm_imu_read_temp_c_x10(const charm_i2c_ops_t *i2c, int16_t *out_temp_c_x10)
{
    if (!i2c || !i2c->write_read || !out_temp_c_x10) {
        return ESP_ERR_INVALID_ARG;
    }
    uint8_t reg = BMI270_REG_TEMPERATURE_0;
    uint8_t raw[2] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, CHARM_I2C_ADDR_BMI270, &reg, 1, raw, sizeof(raw));
    if (err != ESP_OK) {
        return err;
    }
    uint16_t u = (uint16_t)raw[0] | ((uint16_t)raw[1] << 8);
    if (u == 0x8000u) {
        return ESP_ERR_INVALID_STATE; /* BST-BMI270-DS000 §5.3.18: 0x8000 = invalid / not ready */
    }
    int32_t s = (int32_t)(int16_t)u;
    int32_t num = s * 10 + ((s >= 0) ? 256 : -256);
    *out_temp_c_x10 = (int16_t)(230 + (num / 512));
    return ESP_OK;
}

esp_err_t charm_imu_sleep(const charm_i2c_ops_t *i2c, bool enable_wake_irq)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!enable_wake_irq) {
        esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CTRL, 0x00u);
        if (err == ESP_OK) {
            err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CONF, 0x03u);
        }
        return err;
    }
    /* Arm any-motion WoM on Page 1 (0x3C..0x3F: 100ms, XYZ, ~83mg, enable=1) while adv_power_save=0,
     * route any_motion_out (0x40) via INT1_MAP_FEAT (0x56) -> push-pull active-LOW INT1 (GPIO13),
     * then enter 50 Hz ULP accel-only (0x04) with adv_power_save=1 (0x03). */
    static const uint8_t anymo_cfg[5] = {BMI270_REG_ANYMO_1, 0x05u, 0xE0u, 0xAAu, 0x80u};
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CONF, 0x00u);
    bmi270_delay_ms(1u);
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_FEAT_PAGE, 0x01u);
    }
    if (err == ESP_OK) {
        err = i2c->write(i2c->ctx, CHARM_I2C_ADDR_BMI270, anymo_cfg, sizeof(anymo_cfg));
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_ACC_CONF, 0x17u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_INT1_IO_CTRL, 0x08u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_INT1_MAP_FEAT, 0x40u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CTRL, 0x04u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_BMI270, BMI270_REG_PWR_CONF, 0x03u);
    }
    return err;
}

/* --- U12 DRV2605LDGST (0x5A behind U25 TCA9548APWR Ch0; M1 LD0832AA-0099F 1.8 Vrms 235 Hz LRA) --- */
#define DRV2605_REG_MODE       0x01u
#define DRV2605_REG_LIB        0x03u
#define DRV2605_REG_WAVESEQ1   0x04u
#define DRV2605_REG_WAVESEQ2   0x05u
#define DRV2605_REG_GO         0x0Cu
#define DRV2605_REG_RATED_VOLT 0x16u
#define DRV2605_REG_OD_CLAMP   0x17u
#define DRV2605_REG_FEEDBACK   0x1Au
#define DRV2605_REG_CONTROL1   0x1Bu

static esp_err_t haptics_init_op(const charm_i2c_ops_t *i2c, void *arg)
{
    bool lra_mode = *(const bool *)arg;
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x00u);
    if (err == ESP_OK && lra_mode) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_RATED_VOLT, CHARM_DRV2605L_LRA_RATED_VOLT);
    }
    if (err == ESP_OK && lra_mode) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_OD_CLAMP, CHARM_DRV2605L_LRA_OD_CLAMP);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_FEEDBACK,
                         lra_mode ? CHARM_DRV2605L_LRA_FEEDBACK : 0x36u);
    }
    if (err == ESP_OK && lra_mode) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_CONTROL1, CHARM_DRV2605L_LRA_CONTROL1);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_LIB,
                         lra_mode ? CHARM_DRV2605L_LRA_LIB : 0x01u);
    }
    /* NEW-FW-01: Park U12 DRV2605L in software standby (~5 uA vs 0.50-0.65 mA active idle
     * while U12.5 EN is tied to +3V3); haptics_play_op() clears MODE=0x00 before GO. */
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x40u);
    }
    return err;
}

esp_err_t charm_haptics_init(const charm_i2c_ops_t *i2c, bool lra_mode)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_HAPTIC, haptics_init_op, &lra_mode);
}

static esp_err_t haptics_play_op(const charm_i2c_ops_t *i2c, void *arg)
{
    uint8_t waveform_id = *(const uint8_t *)arg;
    /* NEW-FW-01: Clear software standby (MODE[6]=0, internal trigger) before GO=1 so
     * haptics never remain silently muted after buzz(0, 100) / boot standby (SLOS854D §8.4.1.4). */
    esp_err_t err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x00u);
#if defined(ESP_PLATFORM)
    if (err == ESP_OK) {
        esp_rom_delay_us(1000u); /* Full >= 1.0 ms standby exit (SLOS854D §8.4.1.4) independent of tick phase */
    }
#endif
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_WAVESEQ1, waveform_id);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_WAVESEQ2, 0x00u);
    }
    if (err == ESP_OK) {
        err = write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_GO, 0x01u);
    }
    return err;
}

esp_err_t charm_haptics_play_effect(const charm_i2c_ops_t *i2c, uint8_t waveform_id)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_HAPTIC, haptics_play_op, &waveform_id);
}

static esp_err_t haptics_standby_op(const charm_i2c_ops_t *i2c, void *arg)
{
    (void)arg;
    return write_reg8(i2c, CHARM_I2C_ADDR_DRV2605L, DRV2605_REG_MODE, 0x40u);
}

esp_err_t charm_haptics_standby(const charm_i2c_ops_t *i2c)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_HAPTIC, haptics_standby_op, NULL);
}

/* --- TP1 DO0180FMST08 Touch Auto-Probe (FT3168 0x38 / CST820 0x15 behind U25 Ch2 = 0x04) --- */
static charm_touch_ic_t touch_probe_unlocked(const charm_i2c_ops_t *i2c)
{
    if (probe_addr(i2c, CHARM_I2C_ADDR_TOUCH_CST820, 0x02u, NULL)) {
        return CHARM_TOUCH_IC_CST820;
    }
    if (probe_addr(i2c, CHARM_I2C_ADDR_TOUCH_FT3168, 0x02u, NULL)) {
        return CHARM_TOUCH_IC_FT3168;
    }
    return CHARM_TOUCH_IC_NONE;
}

static uint8_t touch_addr_for_ic(charm_touch_ic_t ic)
{
    return (ic == CHARM_TOUCH_IC_FT3168) ? CHARM_I2C_ADDR_TOUCH_FT3168 : CHARM_I2C_ADDR_TOUCH_CST820;
}

static esp_err_t touch_detect_op(const charm_i2c_ops_t *i2c, void *arg)
{
    charm_touch_ic_t *out_ic = (charm_touch_ic_t *)arg;
    charm_touch_ic_t found = touch_probe_unlocked(i2c);
    s_detected_touch_ic = found;
    if (out_ic) {
        *out_ic = found;
    }
    return (found != CHARM_TOUCH_IC_NONE) ? ESP_OK : ESP_ERR_NOT_FOUND;
}

esp_err_t charm_touch_detect(const charm_i2c_ops_t *i2c, charm_touch_ic_t *out_ic)
{
    if (!i2c || !i2c->write || !i2c->write_read) {
        return ESP_ERR_INVALID_ARG;
    }
    if (out_ic) {
        *out_ic = CHARM_TOUCH_IC_NONE;
    }
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_TOUCH, touch_detect_op, out_ic);
}

charm_touch_ic_t charm_touch_get_detected_ic(void)
{
    return s_detected_touch_ic;
}

void charm_touch_set_detected_ic(charm_touch_ic_t ic)
{
    s_detected_touch_ic = ic;
}

void charm_touch_reset_detected_ic(void)
{
    s_detected_touch_ic = CHARM_TOUCH_IC_NONE;
}

static esp_err_t touch_read_op(const charm_i2c_ops_t *i2c, void *arg)
{
    charm_touch_point_t *out = (charm_touch_point_t *)arg;
    charm_touch_ic_t ic = s_detected_touch_ic;
    if (ic == CHARM_TOUCH_IC_NONE) {
        ic = touch_probe_unlocked(i2c);
        if (ic == CHARM_TOUCH_IC_NONE) {
            return ESP_ERR_NOT_FOUND;
        }
        s_detected_touch_ic = ic;
    }
    const uint8_t reg_finger = 0x02u;
    uint8_t buf[5] = {0};
    esp_err_t err = i2c->write_read(i2c->ctx, touch_addr_for_ic(ic), &reg_finger, 1, buf, sizeof(buf));
    if (err != ESP_OK) {
        return err;
    }

    uint8_t pts = buf[0] & 0x0Fu;
    uint8_t ev = (buf[1] >> 6) & 0x03u; /* 0=Press, 1=Lift, 2=Contact */
    out->points = pts;
    out->touched = (pts > 0u && ev != 1u);
    out->event_flag = out->touched ? 0u : 1u;
    out->x = (uint16_t)(((uint16_t)(buf[1] & 0x0Fu) << 8) | (uint16_t)buf[2]);
    out->y = (uint16_t)(((uint16_t)(buf[3] & 0x0Fu) << 8) | (uint16_t)buf[4]);
    return ESP_OK;
}

esp_err_t charm_touch_read(const charm_i2c_ops_t *i2c, charm_touch_point_t *out)
{
    if (!i2c || !i2c->write || !i2c->write_read || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out, 0, sizeof(*out));
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_TOUCH, touch_read_op, out);
}

static esp_err_t touch_sleep_op(const charm_i2c_ops_t *i2c, void *arg)
{
    (void)arg;
    charm_touch_ic_t ic = s_detected_touch_ic;
    if (ic == CHARM_TOUCH_IC_NONE) {
        if (i2c->write_read) {
            ic = touch_probe_unlocked(i2c);
            if (ic != CHARM_TOUCH_IC_NONE) {
                s_detected_touch_ic = ic;
            }
        } else {
            ic = CHARM_TOUCH_IC_CST820;
        }
    }
    if (ic == CHARM_TOUCH_IC_NONE) {
        return ESP_ERR_NOT_FOUND;
    }
    /* FT3168 uses PMODE=0xA5 (0x03 Hibernate); CST820 uses Standby reg 0xE5 (0x03). */
    uint8_t sleep_reg = (ic == CHARM_TOUCH_IC_FT3168) ? 0xA5u : 0xE5u;
    return write_reg8(i2c, touch_addr_for_ic(ic), sleep_reg, 0x03u);
}

esp_err_t charm_touch_sleep(const charm_i2c_ops_t *i2c)
{
    if (!i2c || !i2c->write) {
        return ESP_ERR_INVALID_ARG;
    }
    return run_mux_bracketed(i2c, CHARM_I2C_MUX_CH_TOUCH, touch_sleep_op, NULL);
}
