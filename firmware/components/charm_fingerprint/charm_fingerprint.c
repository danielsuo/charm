/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_fingerprint.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.fp";
static bool s_uart2_ready = false;

static void esp_fp_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static int64_t esp_fp_now_ms(void *ctx)
{
    (void)ctx;
    return esp_timer_get_time() / 1000;
}

static void esp_fp_set_tx_idle_low(void *ctx, bool idle_low)
{
    (void)ctx;
    if (idle_low) {
        /* Prevent ESD diode back-powering when FP_PWR_EN=0 by forcing FP_TX LOW. */
        gpio_set_direction(CHARM_GPIO_FP_TX, GPIO_MODE_OUTPUT);
        gpio_set_level(CHARM_GPIO_FP_TX, 0);
    } else if (s_uart2_ready) {
        uart_set_pin(CHARM_FP_UART_PORT, CHARM_GPIO_FP_TX,
                     CHARM_GPIO_FP_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    }
}

static esp_err_t esp_fp_write(void *ctx, const uint8_t *tx, size_t len)
{
    (void)ctx;
    if (!s_uart2_ready || !tx || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    uart_flush_input(CHARM_FP_UART_PORT);
    int written = uart_write_bytes(CHARM_FP_UART_PORT, tx, len);
    return (written == (int)len) ? ESP_OK : ESP_FAIL;
}

static esp_err_t esp_fp_read(void *ctx, uint8_t *rx, size_t len, uint32_t timeout_ms)
{
    (void)ctx;
    if (!s_uart2_ready || !rx || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    int n = uart_read_bytes(CHARM_FP_UART_PORT, rx, len, pdMS_TO_TICKS(timeout_ms));
    return (n == (int)len) ? ESP_OK : ESP_ERR_TIMEOUT;
}
#endif

esp_err_t charm_fp_uart2_transport_init(charm_fp_transport_t *out_transport)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!s_uart2_ready) {
        const uart_config_t ucfg = {
            .baud_rate = CHARM_FP_BAUD,
            .data_bits = UART_DATA_8_BITS,
            .parity = UART_PARITY_DISABLE,
            .stop_bits = UART_STOP_BITS_1,
            .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
            .source_clk = UART_SCLK_DEFAULT,
        };
        esp_err_t err = uart_driver_install(CHARM_FP_UART_PORT, 512, 256, 0, NULL, 0);
        if (err != ESP_OK) {
            return err;
        }
        err = uart_param_config(CHARM_FP_UART_PORT, &ucfg);
        if (err == ESP_OK) {
            err = uart_set_pin(CHARM_FP_UART_PORT, CHARM_GPIO_FP_TX,
                               CHARM_GPIO_FP_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
        }
        if (err != ESP_OK) {
            uart_driver_delete(CHARM_FP_UART_PORT);
            return err;
        }
        s_uart2_ready = true;
    }
    out_transport->write_bytes = esp_fp_write;
    out_transport->read_bytes = esp_fp_read;
    out_transport->set_tx_idle_low = esp_fp_set_tx_idle_low;
    out_transport->now_ms = esp_fp_now_ms;
    out_transport->delay_ms = esp_fp_delay;
    out_transport->ctx = NULL;
    return ESP_OK;
#else
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_fp_uart2_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_uart2_ready) {
        uart_driver_delete(CHARM_FP_UART_PORT);
        s_uart2_ready = false;
    }
#endif
}

static uint16_t read_be16(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static void write_be16(uint8_t *p, uint16_t v)
{
    p[0] = (uint8_t)(v >> 8);
    p[1] = (uint8_t)(v & 0xFFu);
}

static void write_be32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)((v >> 24) & 0xFFu);
    p[1] = (uint8_t)((v >> 16) & 0xFFu);
    p[2] = (uint8_t)((v >> 8) & 0xFFu);
    p[3] = (uint8_t)(v & 0xFFu);
}

esp_err_t charm_fp_encode_packet(uint32_t addr, uint8_t pid,
                                 const uint8_t *payload, uint16_t payload_len,
                                 uint8_t *frame_out, size_t frame_cap,
                                 size_t *frame_len_out)
{
    if (!frame_out || !frame_len_out || (payload_len > 0 && !payload)) {
        return ESP_ERR_INVALID_ARG;
    }
    /* Header(2) + Addr(4) + PID(1) + Len(2) + Payload(N) + Checksum(2) */
    size_t total = 9u + (size_t)payload_len + 2u;
    if (frame_cap < total) {
        return ESP_ERR_NO_MEM;
    }
    uint16_t pkt_len = (uint16_t)(payload_len + 2u);
    write_be16(&frame_out[0], CHARM_FP_START_CODE);
    write_be32(&frame_out[2], addr);
    frame_out[6] = pid;
    write_be16(&frame_out[7], pkt_len);
    if (payload_len > 0) {
        memcpy(&frame_out[9], payload, payload_len);
    }

    uint32_t sum = pid + frame_out[7] + frame_out[8];
    for (uint16_t i = 0; i < payload_len; i++) {
        sum += payload[i];
    }
    write_be16(&frame_out[9u + payload_len], (uint16_t)(sum & 0xFFFFu));
    *frame_len_out = total;
    return ESP_OK;
}

esp_err_t charm_fp_decode_packet(const uint8_t *frame, size_t frame_len,
                                 uint32_t expected_addr,
                                 uint8_t *pid_out,
                                 uint8_t *payload_out, uint16_t payload_cap,
                                 uint16_t *payload_len_out)
{
    if (!frame || frame_len < 11u) {
        return ESP_ERR_INVALID_ARG;
    }
    if (read_be16(&frame[0]) != CHARM_FP_START_CODE) {
        return ESP_FAIL;
    }
    uint32_t addr = ((uint32_t)frame[2] << 24) | ((uint32_t)frame[3] << 16) |
                    ((uint32_t)frame[4] << 8) | (uint32_t)frame[5];
    if (addr != expected_addr) {
        return ESP_FAIL;
    }
    uint8_t pid = frame[6];
    uint16_t pkt_len = read_be16(&frame[7]);
    if (pkt_len < 2u || (size_t)(9u + pkt_len) > frame_len) {
        return ESP_FAIL;
    }
    uint16_t payload_len = (uint16_t)(pkt_len - 2u);

    uint32_t sum = pid + frame[7] + frame[8];
    for (uint16_t i = 0; i < payload_len; i++) {
        sum += frame[9u + i];
    }
    uint16_t rx_sum = read_be16(&frame[9u + payload_len]);
    if ((uint16_t)(sum & 0xFFFFu) != rx_sum) {
        return ESP_FAIL;
    }

    if (pid_out) {
        *pid_out = pid;
    }
    if (payload_len_out) {
        *payload_len_out = payload_len;
    }
    if (payload_out && payload_len > 0) {
        if (payload_cap < payload_len) {
            return ESP_ERR_NO_MEM;
        }
        memcpy(payload_out, &frame[9], payload_len);
    }
    return ESP_OK;
}

static esp_err_t fp_transact(charm_fp_t *fp, const uint8_t *cmd, uint16_t cmd_len,
                             uint8_t *ack_payload, uint16_t ack_cap, uint16_t *ack_len,
                             uint32_t timeout_ms)
{
    uint8_t tx[64] = {0};
    size_t tx_len = 0;
    esp_err_t err = charm_fp_encode_packet(fp->device_addr, CHARM_FP_PID_CMD,
                                           cmd, cmd_len, tx, sizeof(tx), &tx_len);
    if (err != ESP_OK) {
        return err;
    }
    err = fp->transport.write_bytes(fp->transport.ctx, tx, tx_len);
    if (err != ESP_OK) {
        return err;
    }

    uint8_t hdr[9] = {0};
    err = fp->transport.read_bytes(fp->transport.ctx, hdr, sizeof(hdr), timeout_ms);
    if (err != ESP_OK) {
        return err;
    }
    uint16_t pkt_len = read_be16(&hdr[7]);
    if (pkt_len < 2u || (size_t)(9u + pkt_len) > 64u) {
        return ESP_FAIL;
    }

    uint8_t rx[64] = {0};
    memcpy(rx, hdr, sizeof(hdr));
    err = fp->transport.read_bytes(fp->transport.ctx, &rx[9], pkt_len, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }
    uint8_t pid = 0;
    err = charm_fp_decode_packet(rx, (size_t)(9u + pkt_len), fp->device_addr,
                                 &pid, ack_payload, ack_cap, ack_len);
    if (err != ESP_OK) {
        return err;
    }
    return (pid == CHARM_FP_PID_ACK) ? ESP_OK : ESP_FAIL;
}

esp_err_t charm_fp_init(charm_fp_t *fp, charm_exp_t *exp,
                        const charm_fp_transport_t *transport)
{
    if (!fp || !exp || !exp->initialized || !transport ||
        !transport->write_bytes || !transport->read_bytes) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(fp, 0, sizeof(*fp));
    fp->exp = exp;
    fp->transport = *transport;
    fp->device_addr = CHARM_FP_DEFAULT_ADDR;
    fp->powered = false;
    fp->has_powered_off = false;
    fp->last_power_off_ms = 0;
    fp->initialized = true;
    (void)charm_exp_set_pin(exp, CHARM_EXP_FP_PWR_EN, false);
    if (fp->transport.set_tx_idle_low) {
        fp->transport.set_tx_idle_low(fp->transport.ctx, true);
    }
    return ESP_OK;
}

void charm_fp_deinit(charm_fp_t *fp)
{
    if (!fp) {
        return;
    }
    if (fp->initialized) {
        (void)charm_fp_set_power(fp, false);
    }
    fp->initialized = false;
}

esp_err_t charm_fp_set_power(charm_fp_t *fp, bool on)
{
    if (!fp || !fp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (on == fp->powered) {
        return ESP_OK;
    }
    if (on) {
        /* R502-A hardware invariant: enforce >= 2.0 s off-to-on cooldown. */
        if (fp->has_powered_off && fp->transport.now_ms) {
            int64_t elapsed = fp->transport.now_ms(fp->transport.ctx) - fp->last_power_off_ms;
            if (elapsed < (int64_t)CHARM_FP_MIN_OFF_MS) {
                uint32_t remain = (uint32_t)((int64_t)CHARM_FP_MIN_OFF_MS - elapsed);
                if (fp->transport.delay_ms) {
                    fp->transport.delay_ms(fp->transport.ctx, remain);
                } else {
                    return ESP_ERR_INVALID_STATE;
                }
            }
        }
        if (fp->transport.set_tx_idle_low) {
            fp->transport.set_tx_idle_low(fp->transport.ctx, false);
        }
        esp_err_t err = charm_exp_set_pin(fp->exp, CHARM_EXP_FP_PWR_EN, true);
        if (err == ESP_OK) {
            fp->powered = true;
            if (fp->transport.delay_ms) {
                fp->transport.delay_ms(fp->transport.ctx, 150);
            }
        } else if (fp->transport.set_tx_idle_low) {
            fp->transport.set_tx_idle_low(fp->transport.ctx, true);
        }
        return err;
    }

    esp_err_t err = charm_exp_set_pin(fp->exp, CHARM_EXP_FP_PWR_EN, false);
    if (fp->transport.set_tx_idle_low) {
        fp->transport.set_tx_idle_low(fp->transport.ctx, true);
    }
    if (err == ESP_OK) {
        fp->powered = false;
        fp->has_powered_off = true;
        if (fp->transport.now_ms) {
            fp->last_power_off_ms = fp->transport.now_ms(fp->transport.ctx);
        }
    }
    return err;
}

esp_err_t charm_fp_handshake(charm_fp_t *fp)
{
    if (!fp || !fp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!fp->powered) {
        esp_err_t pwr_err = charm_fp_set_power(fp, true);
        if (pwr_err != ESP_OK) {
            return pwr_err;
        }
    }
    const uint8_t cmd[1] = {CHARM_FP_CMD_HANDSHAKE};
    uint8_t ack[16] = {0};
    uint16_t ack_len = 0;
    esp_err_t err = fp_transact(fp, cmd, sizeof(cmd), ack, sizeof(ack), &ack_len, 1000);
    if (err != ESP_OK || ack_len < 1u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    return (ack[0] == 0x00u) ? ESP_OK : ESP_FAIL;
}

esp_err_t charm_fp_verify(charm_fp_t *fp, charm_fp_match_t *out_match, uint32_t timeout_ms)
{
    if (!fp || !fp->initialized || !out_match) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out_match, 0, sizeof(*out_match));
    if (!fp->powered) {
        esp_err_t pwr_err = charm_fp_set_power(fp, true);
        if (pwr_err != ESP_OK) {
            return pwr_err;
        }
    }

    uint8_t ack[16] = {0};
    uint16_t ack_len = 0;

    /* 1. Capture image */
    const uint8_t cmd_img[1] = {CHARM_FP_CMD_GET_IMAGE};
    esp_err_t err = fp_transact(fp, cmd_img, sizeof(cmd_img), ack, sizeof(ack), &ack_len, timeout_ms);
    if (err != ESP_OK || ack_len < 1u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    out_match->confirm_code = ack[0];
    if (ack[0] != 0x00u) {
        return (ack[0] == 0x02u) ? ESP_ERR_NOT_FOUND : ESP_FAIL;
    }

    /* 2. Generate feature template into CharBuffer1 */
    const uint8_t cmd_gen[2] = {CHARM_FP_CMD_GEN_CHAR, 0x01u};
    err = fp_transact(fp, cmd_gen, sizeof(cmd_gen), ack, sizeof(ack), &ack_len, timeout_ms);
    if (err != ESP_OK || ack_len < 1u || ack[0] != 0x00u) {
        return ESP_FAIL;
    }

    /* 3. Search flash library (buffer 1, start=0x0000, count=0x00C8=200) */
    const uint8_t cmd_search[6] = {CHARM_FP_CMD_SEARCH, 0x01u, 0x00u, 0x00u, 0x00u, 0xC8u};
    err = fp_transact(fp, cmd_search, sizeof(cmd_search), ack, sizeof(ack), &ack_len, timeout_ms);
    if (err != ESP_OK || ack_len < 1u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    out_match->confirm_code = ack[0];
    if (ack[0] == 0x00u && ack_len >= 5u) {
        out_match->matched = true;
        out_match->page_id = read_be16(&ack[1]);
        out_match->score = read_be16(&ack[3]);
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

esp_err_t charm_fp_enroll(charm_fp_t *fp, uint16_t slot_id, uint32_t timeout_ms)
{
    if (!fp || !fp->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!fp->powered) {
        esp_err_t pwr_err = charm_fp_set_power(fp, true);
        if (pwr_err != ESP_OK) {
            return pwr_err;
        }
    }

    uint8_t ack[16] = {0};
    uint16_t ack_len = 0;

    for (uint8_t buf_id = 1; buf_id <= 2; buf_id++) {
        const uint8_t cmd_img[1] = {CHARM_FP_CMD_GET_IMAGE};
        esp_err_t err = fp_transact(fp, cmd_img, sizeof(cmd_img), ack, sizeof(ack), &ack_len, timeout_ms);
        if (err != ESP_OK || ack_len < 1u || ack[0] != 0x00u) {
            return (err == ESP_OK) ? ESP_FAIL : err;
        }
        const uint8_t cmd_gen[2] = {CHARM_FP_CMD_GEN_CHAR, buf_id};
        err = fp_transact(fp, cmd_gen, sizeof(cmd_gen), ack, sizeof(ack), &ack_len, timeout_ms);
        if (err != ESP_OK || ack_len < 1u || ack[0] != 0x00u) {
            return ESP_FAIL;
        }
    }

    const uint8_t cmd_reg[1] = {CHARM_FP_CMD_REG_MODEL};
    esp_err_t err = fp_transact(fp, cmd_reg, sizeof(cmd_reg), ack, sizeof(ack), &ack_len, timeout_ms);
    if (err != ESP_OK || ack_len < 1u || ack[0] != 0x00u) {
        return ESP_FAIL;
    }

    const uint8_t cmd_store[4] = {
        CHARM_FP_CMD_STORE_CHAR,
        0x01u,
        (uint8_t)(slot_id >> 8),
        (uint8_t)(slot_id & 0xFFu),
    };
    err = fp_transact(fp, cmd_store, sizeof(cmd_store), ack, sizeof(ack), &ack_len, timeout_ms);
    if (err != ESP_OK || ack_len < 1u || ack[0] != 0x00u) {
        return ESP_FAIL;
    }
    return ESP_OK;
}
