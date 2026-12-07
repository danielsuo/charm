/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * J3 R503S capacitive fingerprint sensor driver over UART2 (GPIO17/GPIO18, 57600 baud).
 * Power-gated via PCA9535 FP_PWR_EN (P1.2), wake interrupt via FP_INT (P1.3 -> EXP_INT_N).
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm.h"
#include "expander_pca9535.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_FP_START_CODE        0xEF01u
#define CHARM_FP_DEFAULT_ADDR      0xFFFFFFFFu
#define CHARM_FP_PID_CMD           0x01u
#define CHARM_FP_PID_DATA          0x02u
#define CHARM_FP_PID_ACK           0x07u
#define CHARM_FP_PID_END           0x08u

/* R503S / ZFM20 instruction codes */
#define CHARM_FP_CMD_GET_IMAGE     0x01u
#define CHARM_FP_CMD_GEN_CHAR      0x02u
#define CHARM_FP_CMD_SEARCH        0x04u
#define CHARM_FP_CMD_REG_MODEL     0x05u
#define CHARM_FP_CMD_STORE_CHAR    0x06u
#define CHARM_FP_CMD_HANDSHAKE     0x40u

typedef struct {
    esp_err_t (*write_bytes)(void *ctx, const uint8_t *tx, size_t len);
    esp_err_t (*read_bytes)(void *ctx, uint8_t *rx, size_t len, uint32_t timeout_ms);
    void (*set_tx_idle_low)(void *ctx, bool idle_low);
    int64_t (*now_ms)(void *ctx);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_fp_transport_t;

typedef struct {
    charm_fp_transport_t transport;
    charm_exp_t *exp;
    uint32_t device_addr;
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

/* Pure packet codec (host-testable). */
esp_err_t charm_fp_encode_packet(uint32_t addr, uint8_t pid,
                                 const uint8_t *payload, uint16_t payload_len,
                                 uint8_t *frame_out, size_t frame_cap,
                                 size_t *frame_len_out);
esp_err_t charm_fp_decode_packet(const uint8_t *frame, size_t frame_len,
                                 uint32_t expected_addr,
                                 uint8_t *pid_out,
                                 uint8_t *payload_out, uint16_t payload_cap,
                                 uint16_t *payload_len_out);

/* ESP-IDF UART2 transport helper. */
esp_err_t charm_fp_uart2_transport_init(charm_fp_transport_t *out_transport);
void charm_fp_uart2_transport_deinit(void);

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
