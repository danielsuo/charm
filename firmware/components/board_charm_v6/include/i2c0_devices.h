/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared I2C0 (400 kHz, GPIO14 SCL / GPIO15 SDA) bus + drivers for Charm v6 (L1a-S1):
 *   - U15 PCA9535AHF,128 (0x20) Primary 16-bit GPIO expander
 *   - U26 PCA9535AHF,128 (0x21) Secondary 16-bit GPIO expander
 *   - U6  MAX17048G+T10  (0x36) 1S LiPo fuel gauge
 *   - U11 ST25DV04KC     (0x53 user / 0x57 sys) NFC Type-5 tag
 *   - U25 TCA9548APWR    (0x70) 8-ch I2C mux:
 *       - Ch0 (0x01, SD0/SC0): U12 DRV2605L        @ 0x5A
 *       - Ch1 (0x02, SD1/SC1): J6  OV5640/OV2640   @ 0x3C / 0x30 (when CAM_PWR_EN=1)
 *       - Ch2 (0x04, SD2/SC2): TP1 FT3168 / CST820 @ 0x38 / 0x15 (when DISP_PWR_EN=1)
 *   - U10 BMI270         (0x68) 6-axis IMU
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm_v6.h"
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
    int32_t accel_mg[3];  /* X, Y, Z in milli-g */
    int32_t gyro_mdps[3]; /* X, Y, Z in milli-deg/sec */
} charm_imu_sample_t;

typedef struct {
    bool touched;
    uint8_t points;
    uint16_t x;
    uint16_t y;
    uint8_t event_flag;   /* 0=press/contact, 1=lift/none */
} charm_touch_point_t;

typedef enum {
    CHARM_TOUCH_IC_NONE = 0,
    CHARM_TOUCH_IC_CST820 = 1,  /* 0x15 (DO0180FMST08 V2: CO5300AF-05, x_gap=16) */
    CHARM_TOUCH_IC_FT3168 = 2,  /* 0x38 (DO0180FMST08 V1: SH8601, x_gap=0) */
} charm_touch_ic_t;

typedef struct {
    bool pca9535;
    bool pca9535_2;
    bool max17048;
    bool bmi270;
    bool tca9548;
    bool drv2605;
    bool ov5640;
    bool ov2640;
    bool cst820;
    bool ft3168;
    bool st25dv_user;
    bool st25dv_sys;
} charm_i2c0_inventory_t;

/* ESP-IDF hardware I2C0 bus lifecycle (no-op / stub on host tests). */
esp_err_t charm_i2c0_bus_init(void);
void charm_i2c0_bus_deinit(void);
esp_err_t charm_i2c0_get_ops(charm_i2c_ops_t *out_ops);
esp_err_t charm_i2c0_scan(const charm_i2c_ops_t *i2c, charm_i2c0_inventory_t *out_inv);

/* U25 TCA9548APWR (0x70) */
typedef esp_err_t (*charm_i2c0_mux_cb_t)(void *ctx);
esp_err_t charm_i2c_mux_select(const charm_i2c_ops_t *i2c, uint8_t ch_mask);
void charm_i2c0_set_default_mux_mask(uint8_t ch_mask);
uint8_t charm_i2c0_get_default_mux_mask(void);
esp_err_t charm_i2c0_run_with_mux(uint8_t ch_mask, charm_i2c0_mux_cb_t cb, void *ctx);

/* U7 MAX17048G+T10 (0x36) */
esp_err_t charm_fg_read(const charm_i2c_ops_t *i2c, charm_fg_reading_t *out);
esp_err_t charm_fg_quick_start(const charm_i2c_ops_t *i2c);

/* U10 BMI270 (0x68) */
#define CHARM_BMI270_CHIP_ID_REG 0x00u
#define CHARM_BMI270_CHIP_ID_VAL 0x24u
esp_err_t charm_imu_init(const charm_i2c_ops_t *i2c);
esp_err_t charm_imu_read(const charm_i2c_ops_t *i2c, charm_imu_sample_t *out);
esp_err_t charm_imu_sleep(const charm_i2c_ops_t *i2c, bool enable_wake_irq);

/* U12 DRV2605LDGSR (0x5A behind U25 TCA9548APWR Ch0 = 0x01) */
esp_err_t charm_haptics_init(const charm_i2c_ops_t *i2c, bool lra_mode);
esp_err_t charm_haptics_play_effect(const charm_i2c_ops_t *i2c, uint8_t waveform_id);
esp_err_t charm_haptics_standby(const charm_i2c_ops_t *i2c);

/* TP1 DO0180FMST08 touch auto-probe (FT3168 0x38 / CST820 0x15 behind U25 Ch2 = 0x04) */
esp_err_t charm_touch_detect(const charm_i2c_ops_t *i2c, charm_touch_ic_t *out_ic);
charm_touch_ic_t charm_touch_get_detected_ic(void);
void charm_touch_set_detected_ic(charm_touch_ic_t ic);
void charm_touch_reset_detected_ic(void);
esp_err_t charm_touch_read(const charm_i2c_ops_t *i2c, charm_touch_point_t *out);
esp_err_t charm_touch_sleep(const charm_i2c_ops_t *i2c);

/* U17 ST25DV04K (0x53 / 0x57) */
esp_err_t charm_nfc_read_uid(const charm_i2c_ops_t *i2c, uint8_t uid_out[8]);

#ifdef __cplusplus
}
#endif
