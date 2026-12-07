/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * U16 HX6538 WE2 AI camera (SSCMA over shared SPI3_HOST) driver.
 * Arbitrates SPI3 via charm_spi3_acquire(CHARM_SPI3_DEV_CAM) and gates power
 * via PCA9535 (CAM_PWR_EN P0.2, CAM_SYNC P1.2).
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "expander_pca9535.h"
#include "spi3_bus.h"

#ifdef __cplusplus
extern "C" {
#endif

/* SSCMA SPI transport packet header markers */
#define CHARM_SSCMA_SPI_FEAT_CMD   0x10u
#define CHARM_SSCMA_SPI_CMD_READ   0x01u
#define CHARM_SSCMA_SPI_CMD_WRITE  0x02u
#define CHARM_SSCMA_SPI_CMD_AVAIL  0x03u

typedef struct {
    esp_err_t (*xfer)(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len);
    bool (*sync_ready)(void *ctx);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_cam_transport_t;

typedef struct {
    charm_cam_transport_t transport;
    charm_exp_t *exp;
    bool powered;
    bool flash_on;
    bool initialized;
} charm_camera_t;

esp_err_t charm_camera_esp_transport_init(charm_cam_transport_t *out_transport, charm_exp_t *exp);
void charm_camera_esp_transport_deinit(void);

esp_err_t charm_camera_init(charm_camera_t *cam,
                            charm_exp_t *exp,
                            const charm_cam_transport_t *transport);
void charm_camera_deinit(charm_camera_t *cam);

esp_err_t charm_camera_set_power(charm_camera_t *cam, bool on);
esp_err_t charm_camera_set_flash(charm_camera_t *cam, bool on);

/* Capture a single JPEG frame via SSCMA SPI packet read into jpeg_out. */
esp_err_t charm_camera_capture_jpeg(charm_camera_t *cam,
                                    uint8_t *jpeg_out,
                                    size_t jpeg_cap,
                                    size_t *jpeg_len_out,
                                    uint32_t timeout_ms);

/* Pure JPEG SOI/EOI validator (host-testable). */
bool charm_camera_is_valid_jpeg(const uint8_t *buf, size_t len);

/* Register U16 HX6538 WE2 with upstream muse-gadget-sdk camera registry. */
esp_err_t charm_camera_register_muse(charm_exp_t *exp);

#ifdef __cplusplus
}
#endif
