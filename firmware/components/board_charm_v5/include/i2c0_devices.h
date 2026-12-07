/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared I2C0 (400 kHz, GPIO41 SDA / GPIO42 SCL) bus + drivers for:
 *   - U8  MAX17048G+T10 (0x36) 1S LiPo fuel gauge
 *   - U9  LSM6DS3TR-C   (0x6B) 6-axis IMU
 *   - U14 DRV2605LDGSR  (0x5A) Haptic driver
 *   - U17 ST25DV04K     (0x53 user / 0x57 sys) NFC Type-5 tag
 *   - J5  FT6336U       (0x38) Capacitive touch controller
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm.h"
#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint16_t vcell_mv;
    uint16_t soc_x256;   /* SOC in 1/256 % units (raw big-endian reg 0x04..0x05) */
    uint8_t soc_pct;     /* Rounded integer percentage 0..100 */
    int16_t crate_x256;  /* Charge/discharge rate in 0.208%/hr * 1/256 */
} charm_fg_reading_t;

typedef struct {
    int32_t accel_mg[3]; /* X, Y, Z in milli-g */
    int32_t gyro_mdps[3];/* X, Y, Z in milli-deg/sec */
} charm_imu_sample_t;

typedef struct {
    bool touched;
    uint8_t points;
    uint16_t x;
    uint16_t y;
    uint8_t event_flag;  /* 0=press down, 1=lift up, 2=contact, 3=none */
} charm_touch_point_t;

typedef struct {
    bool pca9535;
    bool max17048;
    bool lsm6ds3;
    bool drv2605;
    bool ft6336;
    bool st25dv_user;
    bool st25dv_sys;
} charm_i2c0_inventory_t;

/* ESP-IDF hardware I2C0 bus lifecycle (no-op / stub on host tests). */
esp_err_t charm_i2c0_bus_init(void);
void charm_i2c0_bus_deinit(void);
esp_err_t charm_i2c0_get_ops(charm_i2c_ops_t *out_ops);
esp_err_t charm_i2c0_scan(const charm_i2c_ops_t *i2c, charm_i2c0_inventory_t *out_inv);

/* MAX17048G+T10 (0x36) */
esp_err_t charm_fg_read(const charm_i2c_ops_t *i2c, charm_fg_reading_t *out);
esp_err_t charm_fg_quick_start(const charm_i2c_ops_t *i2c);

/* LSM6DS3TR-C (0x6B) */
#define CHARM_LSM6DS3_WHO_AM_I_VAL 0x6Au
esp_err_t charm_imu_init(const charm_i2c_ops_t *i2c);
esp_err_t charm_imu_read(const charm_i2c_ops_t *i2c, charm_imu_sample_t *out);
esp_err_t charm_imu_sleep(const charm_i2c_ops_t *i2c, bool enable_wake_irq);

/* DRV2605LDGSR (0x5A) */
esp_err_t charm_haptics_init(const charm_i2c_ops_t *i2c, bool lra_mode);
esp_err_t charm_haptics_play_effect(const charm_i2c_ops_t *i2c, uint8_t waveform_id);
esp_err_t charm_haptics_standby(const charm_i2c_ops_t *i2c);

/* FT6336U (0x38) */
esp_err_t charm_touch_read(const charm_i2c_ops_t *i2c, charm_touch_point_t *out);

/* ST25DV04K (0x53 / 0x57) */
esp_err_t charm_nfc_read_uid(const charm_i2c_ops_t *i2c, uint8_t uid_out[8]);

#ifdef __cplusplus
}
#endif
