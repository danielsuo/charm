/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_fingerprint.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/spi_master.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.fp";
static spi_device_handle_t s_fp_spi = NULL;
static charm_exp_t *s_fp_exp2 = NULL;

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

static bool esp_fp_irq_active(void *ctx)
{
    charm_exp_t *exp = (charm_exp_t *)ctx;
    uint16_t inputs = 0;
    if (!exp || !exp->initialized || charm_exp_read_inputs(exp, &inputs) != ESP_OK) {
        return false;
    }
    /* FP_IRQ_N on U15 P1.1 is active-low. */
    return (inputs & CHARM_EXP_FP_IRQ_N) == 0u;
}

static void esp_fp_set_cs(void *ctx, bool active_low)
{
    (void)ctx;
    if (s_fp_exp2 && s_fp_exp2->initialized) {
        /* Active-LOW CS on U26 P0.3: active_low=true -> pin 0, deselected -> pin 1. */
        (void)charm_exp_set_pin(s_fp_exp2, CHARM_EXP2_FP_CS_N, !active_low);
    }
}

static esp_err_t esp_fp_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len)
{
    (void)ctx;
    if (!s_fp_spi || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    spi_transaction_t t = {
        .length = len * 8u,
        .tx_buffer = tx,
        .rx_buffer = rx,
    };
    return spi_device_polling_transmit(s_fp_spi, &t);
}
#endif

esp_err_t charm_fp_esp_transport_init(charm_fp_transport_t *out_transport,
                                      charm_exp_t *exp,
                                      charm_exp_t *exp2)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!exp2 || !exp2->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    s_fp_exp2 = exp2;
    (void)charm_exp_set_pin(exp2, CHARM_EXP2_FP_CS_N, true);

    if (!charm_spi3_is_initialized()) {
        esp_err_t err = charm_spi3_init();
        if (err != ESP_OK) {
            return err;
        }
    }
    if (!s_fp_spi) {
        const spi_device_interface_config_t dev_cfg = {
            .clock_speed_hz = CHARM_SPI3_FP_HZ,
            .mode = 0,
            .spics_io_num = -1, /* Software CS on U26 P0.3 (CHARM_EXP2_FP_CS_N) */
            .queue_size = 4,
        };
        esp_err_t err = spi_bus_add_device(CHARM_AUX_SPI_HOST, &dev_cfg, &s_fp_spi);
        if (err != ESP_OK) {
            ESP_LOGE(TAG, "spi_bus_add_device(FP1) failed: %s", esp_err_to_name(err));
            return err;
        }
    }
    out_transport->xfer = esp_fp_xfer;
    out_transport->set_cs = esp_fp_set_cs;
    out_transport->irq_active = esp_fp_irq_active;
    out_transport->now_ms = esp_fp_now_ms;
    out_transport->delay_ms = esp_fp_delay;
    out_transport->ctx = exp;
    return ESP_OK;
#else
    (void)exp;
    (void)exp2;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_fp_esp_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_fp_spi) {
        spi_bus_remove_device(s_fp_spi);
        s_fp_spi = NULL;
    }
#endif
}

static uint16_t read_be16(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static uint8_t crc8_xor(const uint8_t *buf, size_t len)
{
    uint8_t c = 0;
    for (size_t i = 0; i < len; i++) {
        c ^= buf[i];
    }
    return c;
}

esp_err_t charm_fp_encode_cmd(uint8_t opcode,
                              const uint8_t *payload, uint16_t payload_len,
                              uint8_t *frame_out, size_t frame_cap,
                              size_t *frame_len_out)
{
    if (!frame_out || !frame_len_out || payload_len > CHARM_FP_MAX_PAYLOAD) {
        return ESP_ERR_INVALID_ARG;
    }
    if (payload_len > 0 && !payload) {
        return ESP_ERR_INVALID_ARG;
    }
    size_t total = CHARM_FP_FRAME_HDR_LEN + (size_t)payload_len + 1u;
    if (total > frame_cap) {
        return ESP_ERR_NO_MEM;
    }
    frame_out[0] = (uint8_t)(CHARM_FP_SPI_SYNC_MAGIC >> 8);
    frame_out[1] = (uint8_t)(CHARM_FP_SPI_SYNC_MAGIC & 0xFFu);
    frame_out[2] = opcode;
    frame_out[3] = (uint8_t)payload_len;
    if (payload_len > 0) {
        memcpy(&frame_out[4], payload, payload_len);
    }
    frame_out[total - 1u] = crc8_xor(frame_out, total - 1u);
    *frame_len_out = total;
    return ESP_OK;
}

esp_err_t charm_fp_decode_resp(const uint8_t *frame, size_t frame_len,
                               uint8_t expected_opcode,
                               uint8_t *status_out,
                               uint8_t *payload_out, uint16_t payload_cap,
                               uint16_t *payload_len_out)
{
    if (!frame || !status_out || !payload_len_out || frame_len < 6u) {
        return ESP_ERR_INVALID_ARG;
    }
    if (read_be16(&frame[0]) != CHARM_FP_SPI_SYNC_MAGIC) {
        return ESP_FAIL;
    }
    if (frame[2] != expected_opcode) {
        return ESP_FAIL;
    }
    uint8_t plen = frame[3];
    if ((size_t)(5u + plen + 1u) != frame_len) {
        return ESP_FAIL;
    }
    uint8_t expect_crc = crc8_xor(frame, frame_len - 1u);
    if (frame[frame_len - 1u] != expect_crc) {
        return ESP_FAIL;
    }
    *status_out = frame[4];
    *payload_len_out = plen;
    if (plen > 0) {
        if (!payload_out || plen > payload_cap) {
            return ESP_ERR_NO_MEM;
        }
        memcpy(payload_out, &frame[5], plen);
    }
    return ESP_OK;
}

static esp_err_t fp_spi_transact(charm_fp_t *fp, uint8_t opcode,
                                 const uint8_t *cmd_payload, uint16_t cmd_len,
                                 uint8_t *status_out,
                                 uint8_t *resp_payload, uint16_t resp_cap,
                                 uint16_t *resp_len_out, uint32_t timeout_ms)
{
    uint8_t tx[80] = {0};
    size_t tx_len = 0;
    esp_err_t err = charm_fp_encode_cmd(opcode, cmd_payload, cmd_len, tx, sizeof(tx), &tx_len);
    if (err != ESP_OK) {
        return err;
    }

    err = charm_spi3_acquire(CHARM_SPI3_DEV_FP, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }

    if (fp->transport.set_cs) {
        fp->transport.set_cs(fp->transport.ctx, true);
    }

    err = fp->transport.xfer(fp->transport.ctx, tx, NULL, tx_len);
    if (err == ESP_OK) {
        uint8_t hdr_rx[5] = {0};
        err = fp->transport.xfer(fp->transport.ctx, NULL, hdr_rx, sizeof(hdr_rx));
        if (err == ESP_OK) {
            uint8_t plen = hdr_rx[3];
            if (plen > CHARM_FP_MAX_PAYLOAD) {
                err = ESP_FAIL;
            } else {
                uint8_t full[5 + CHARM_FP_MAX_PAYLOAD + 1] = {0};
                memcpy(full, hdr_rx, sizeof(hdr_rx));
                err = fp->transport.xfer(fp->transport.ctx, NULL, &full[5], (size_t)plen + 1u);
                if (err == ESP_OK) {
                    err = charm_fp_decode_resp(full, (size_t)(6u + plen), opcode,
                                               status_out, resp_payload, resp_cap, resp_len_out);
                }
            }
        }
    }

    if (fp->transport.set_cs) {
        fp->transport.set_cs(fp->transport.ctx, false);
    }

    (void)charm_spi3_release(CHARM_SPI3_DEV_FP);
    return err;
}

esp_err_t charm_fp_init(charm_fp_t *fp, charm_exp_t *exp,
                        const charm_fp_transport_t *transport)
{
    if (!fp || !exp || !exp->initialized || !transport || !transport->xfer) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(fp, 0, sizeof(*fp));
    fp->exp = exp;
    fp->transport = *transport;
    fp->powered = false;
    fp->initialized = true;
    (void)charm_exp_update_outputs(exp, 0u, CHARM_EXP_FP_PWR_EN);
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
        /* Enforce >= 2.0 s off-to-on discharge cooldown across Q6->Q5 rail switch. */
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
        esp_err_t err = charm_exp_set_pin(fp->exp, CHARM_EXP_FP_PWR_EN, true);
        if (err == ESP_OK) {
            fp->powered = true;
            if (fp->transport.delay_ms) {
                fp->transport.delay_ms(fp->transport.ctx, 50);
            }
        }
        return err;
    }

    esp_err_t err = charm_exp_set_pin(fp->exp, CHARM_EXP_FP_PWR_EN, false);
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
    uint8_t status = 0xFFu;
    uint8_t payload[8] = {0};
    uint16_t plen = 0;
    esp_err_t err = fp_spi_transact(fp, CHARM_FP_OP_READ_CHIP_ID, NULL, 0,
                                    &status, payload, sizeof(payload), &plen, 1000);
    if (err != ESP_OK || status != 0x00u || plen < 2u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    fp->chip_id = read_be16(&payload[0]);
    if (fp->chip_id == 0x0000u || fp->chip_id == 0xFFFFu) {
        return ESP_ERR_NOT_FOUND;
    }
    return ESP_OK;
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

    uint8_t status = 0xFFu;
    uint8_t payload[8] = {0};
    uint16_t plen = 0;

    esp_err_t err = fp_spi_transact(fp, CHARM_FP_OP_CAPTURE_IMG, NULL, 0,
                                    &status, payload, sizeof(payload), &plen, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }
    out_match->confirm_code = status;
    if (status != 0x00u) {
        return (status == 0x02u) ? ESP_ERR_NOT_FOUND : ESP_FAIL;
    }

    err = fp_spi_transact(fp, CHARM_FP_OP_VERIFY_SLOT, NULL, 0,
                          &status, payload, sizeof(payload), &plen, timeout_ms);
    if (err != ESP_OK) {
        return err;
    }
    out_match->confirm_code = status;
    if (status == 0x00u && plen >= 4u) {
        out_match->matched = true;
        out_match->page_id = read_be16(&payload[0]);
        out_match->score = read_be16(&payload[2]);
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

    const uint8_t arg[2] = {(uint8_t)(slot_id >> 8), (uint8_t)(slot_id & 0xFFu)};
    uint8_t status = 0xFFu;
    uint8_t payload[8] = {0};
    uint16_t plen = 0;

    esp_err_t err = fp_spi_transact(fp, CHARM_FP_OP_CAPTURE_IMG, NULL, 0,
                                    &status, payload, sizeof(payload), &plen, timeout_ms);
    if (err != ESP_OK || status != 0x00u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    err = fp_spi_transact(fp, CHARM_FP_OP_ENROLL_SLOT, arg, sizeof(arg),
                          &status, payload, sizeof(payload), &plen, timeout_ms);
    if (err != ESP_OK || status != 0x00u) {
        return (err == ESP_OK) ? ESP_FAIL : err;
    }
    return ESP_OK;
}
