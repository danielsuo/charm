/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * J7 top-edge bare SPI capacitive fingerprint strip (FPC1540/GF3208-class)
 * over dedicated SPI3_HOST (MOSI=GPIO2, MISO=GPIO18, SCLK=GPIO45, 8 MHz;
 * software CS=U26 P0.3 CHARM_EXP2_FP_CS_N).
 * Power-gated via U15 PCA9535 FP_PWR_EN (P0.7), wake IRQ via FP_IRQ_N (P1.1).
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

#define CHARM_FP_SPI_SYNC_MAGIC    0x4650u
#define CHARM_FP_FRAME_HDR_LEN     4u
#define CHARM_FP_MAX_PAYLOAD       64u

/* Bare SPI fingerprint sensor opcodes (host-matched on ESP32-S3) */
#define CHARM_FP_OP_READ_CHIP_ID   0x01u
#define CHARM_FP_OP_CAPTURE_IMG    0x02u
#define CHARM_FP_OP_VERIFY_SLOT    0x03u
#define CHARM_FP_OP_ENROLL_SLOT    0x04u

typedef struct {
    esp_err_t (*xfer)(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len);
    void (*set_cs)(void *ctx, bool active_low);
    bool (*irq_active)(void *ctx);
    int64_t (*now_ms)(void *ctx);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_fp_transport_t;

typedef struct {
    charm_fp_transport_t transport;
    charm_exp_t *exp;
    uint16_t chip_id;
    int64_t last_power_off_ms;
    bool has_powered_off;
    bool powered;
    bool initialized;
} charm_fp_t;

typedef struct {
    bool matched;
    uint16_t page_id;
    uint16_t score;
    uint8_t confirm_code;
} charm_fp_match_t;

/* Pure SPI command/response frame codec (host-testable). */
esp_err_t charm_fp_encode_cmd(uint8_t opcode,
                              const uint8_t *payload, uint16_t payload_len,
                              uint8_t *frame_out, size_t frame_cap,
                              size_t *frame_len_out);
esp_err_t charm_fp_decode_resp(const uint8_t *frame, size_t frame_len,
                               uint8_t expected_opcode,
                               uint8_t *status_out,
                               uint8_t *payload_out, uint16_t payload_cap,
                               uint16_t *payload_len_out);

/* ESP-IDF SPI3 transport helper (software CS=U26 P0.3, FP_IRQ_N via U15 P1.1). */
esp_err_t charm_fp_esp_transport_init(charm_fp_transport_t *out_transport,
                                      charm_exp_t *exp,
                                      charm_exp_t *exp2);
void charm_fp_esp_transport_deinit(void);

esp_err_t charm_fp_init(charm_fp_t *fp, charm_exp_t *exp,
                        const charm_fp_transport_t *transport);
void charm_fp_deinit(charm_fp_t *fp);

esp_err_t charm_fp_set_power(charm_fp_t *fp, bool on);
esp_err_t charm_fp_handshake(charm_fp_t *fp);
esp_err_t charm_fp_verify(charm_fp_t *fp, charm_fp_match_t *out_match, uint32_t timeout_ms);
esp_err_t charm_fp_enroll(charm_fp_t *fp, uint16_t slot_id, uint32_t timeout_ms);

#ifdef __cplusplus
}
#endif
