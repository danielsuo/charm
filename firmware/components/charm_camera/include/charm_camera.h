/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * J6 OV5640-FF 5 MP (2592x1944 JPEG) / OV2640 fallback 8-bit DVP camera driver
 * (ESP32-S3 LCD_CAM + U25 Ch1 SCCB 0x3C / 0x30 on +2V8_CAM pull-ups).
 * Power-gated via U15 PCA9535 (CAM_PWR_EN P0.2 -> +3V3_CAM, 2.8V DOVDD, 1.5V DVDD U27)
 * and controlled via U26 PCA9535 (CAM_PWDN P0.4, CAM_RST_N P0.5).
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "expander_pca9535.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_CAM_MAX_WIDTH   2592u
#define CHARM_CAM_MAX_HEIGHT  1944u

typedef struct {
    esp_err_t (*capture_jpeg)(void *ctx,
                              uint8_t *jpeg_out,
                              size_t jpeg_cap,
                              size_t *jpeg_len_out,
                              uint32_t timeout_ms);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_cam_transport_t;

typedef struct {
    charm_cam_transport_t transport;
    charm_exp_t *exp;   /* U15 (0x20): CHARM_EXP_CAM_PWR_EN */
    charm_exp_t *exp2;  /* U26 (0x21): CHARM_EXP2_CAM_PWDN | CHARM_EXP2_CAM_RST_N */
    bool powered;
    bool flash_on;
    bool initialized;
} charm_camera_t;

esp_err_t charm_camera_esp_transport_init(charm_cam_transport_t *out_transport,
                                          charm_exp_t *exp,
                                          charm_exp_t *exp2);
void charm_camera_esp_transport_deinit(void);

esp_err_t charm_camera_init(charm_camera_t *cam,
                            charm_exp_t *exp,
                            charm_exp_t *exp2,
                            const charm_cam_transport_t *transport);
void charm_camera_deinit(charm_camera_t *cam);

esp_err_t charm_camera_set_power(charm_camera_t *cam, bool on);
esp_err_t charm_camera_set_flash(charm_camera_t *cam, bool on);

/* Capture a single JPEG frame via OV5640-FF (5MP) or OV2640 fallback into jpeg_out. */
esp_err_t charm_camera_capture_jpeg(charm_camera_t *cam,
                                    uint8_t *jpeg_out,
                                    size_t jpeg_cap,
                                    size_t *jpeg_len_out,
                                    uint32_t timeout_ms);

/* Last captured frame dimensions and sensor PID (0x5640 or 0x26), or defaults. */
void charm_camera_last_frame_info(uint16_t *w_out, uint16_t *h_out, uint16_t *pid_out);

/* Pure JPEG SOI/EOI validator (host-testable). */
bool charm_camera_is_valid_jpeg(const uint8_t *buf, size_t len);

/* Register J6 OV5640/OV2640 DVP camera with upstream muse-gadget-sdk camera registry. */
esp_err_t charm_camera_register_muse(charm_exp_t *exp, charm_exp_t *exp2);

#ifdef __cplusplus
}
#endif
