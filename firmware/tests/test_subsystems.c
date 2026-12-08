/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_display.h"
#include "charm_fingerprint.h"
#include "charm_sdcard_queue.h"
#include "expander_pca9535.h"
#include "spi3_bus.h"

/* Minimal PCA9535 + TCA9548 I2C mock shared across subsystem tests. */
typedef struct {
    uint8_t regs[8];
    uint8_t regs2[8];
    uint8_t mux_mask;
    bool fail_exp2_writes;
} sub_pca_t;

static esp_err_t sub_pca_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t len)
{
    sub_pca_t *p = (sub_pca_t *)ctx;
    if (addr7 == CHARM_I2C_ADDR_MUX && len == 1) {
        p->mux_mask = tx[0];
        return ESP_OK;
    }
    uint8_t *regs = NULL;
    if (addr7 == CHARM_I2C_ADDR_PCA9535) {
        regs = p->regs;
    } else if (addr7 == CHARM_I2C_ADDR_PCA9535_2) {
        if (p->fail_exp2_writes) {
            return ESP_ERR_TIMEOUT;
        }
        regs = p->regs2;
    } else {
        return ESP_ERR_NOT_FOUND;
    }
    if (len < 2) {
        return ESP_ERR_INVALID_ARG;
    }
    for (size_t i = 1; i < len && (tx[0] + i - 1) < 8; i++) {
        regs[tx[0] + i - 1] = tx[i];
    }
    return ESP_OK;
}

static esp_err_t sub_pca_write_read(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len,
                                    uint8_t *rx, size_t rx_len)
{
    sub_pca_t *p = (sub_pca_t *)ctx;
    uint8_t *regs = NULL;
    if (addr7 == CHARM_I2C_ADDR_PCA9535) {
        regs = p->regs;
    } else if (addr7 == CHARM_I2C_ADDR_PCA9535_2) {
        regs = p->regs2;
    } else {
        return ESP_ERR_NOT_FOUND;
    }
    if (tx_len != 1) {
        return ESP_ERR_INVALID_ARG;
    }
    for (size_t i = 0; i < rx_len && (tx[0] + i) < 8; i++) {
        rx[i] = regs[tx[0] + i];
    }
    return ESP_OK;
}

/* --- Cellular Mock --- */
typedef struct {
    char sent_cmds[16][64];
    size_t sent_count;
    bool pwrkey_pulsed;
    uint32_t total_delay_ms;
} mock_modem_t;

static void mock_modem_delay(void *ctx, uint32_t ms)
{
    ((mock_modem_t *)ctx)->total_delay_ms += ms;
}

static void mock_modem_pwrkey(void *ctx, bool active)
{
    if (active) {
        ((mock_modem_t *)ctx)->pwrkey_pulsed = true;
    }
}

static esp_err_t mock_modem_send_at(void *ctx, const char *cmd, char *resp_buf,
                                    size_t resp_cap, uint32_t timeout_ms)
{
    (void)timeout_ms;
    mock_modem_t *m = (mock_modem_t *)ctx;
    if (m->sent_count < 16) {
        snprintf(m->sent_cmds[m->sent_count++], 64, "%s", cmd);
    }
    if (strcmp(cmd, "AT+CPIN?") == 0) {
        snprintf(resp_buf, resp_cap, "+CPIN: READY\r\nOK\r\n");
    } else if (strcmp(cmd, "AT+CSQ") == 0) {
        snprintf(resp_buf, resp_cap, "+CSQ: 20,0\r\nOK\r\n");
    } else if (strcmp(cmd, "AT+CEREG?") == 0) {
        snprintf(resp_buf, resp_cap, "+CEREG: 0,1\r\nOK\r\n");
    } else if (strcmp(cmd, "ATD*99#") == 0) {
        snprintf(resp_buf, resp_cap, "CONNECT 150000000\r\n");
    } else {
        snprintf(resp_buf, resp_cap, "OK\r\n");
    }
    return ESP_OK;
}

static bool has_cmd(const mock_modem_t *m, const char *prefix)
{
    for (size_t i = 0; i < m->sent_count; i++) {
        if (strncmp(m->sent_cmds[i], prefix, strlen(prefix)) == 0) {
            return true;
        }
    }
    return false;
}

static void test_cellular_profiles(charm_exp_t *exp)
{
    /* Default profile must be Cat-1 bis per board spec */
    const charm_modem_profile_t *def = charm_modem_profile_default();
    assert(def->kind == CHARM_MODEM_KIND_CAT1_BIS);

    /* 1. Cat-1 bis profile: no SIM7080G-only AT+CNMP/AT+CMNB; emits AT+QSIMDET=0,0 for MFF2 eSIM */
    mock_modem_t mm1 = {0};
    charm_modem_transport_t tr1 = {
        .send_at = mock_modem_send_at,
        .set_pwrkey = mock_modem_pwrkey,
        .delay_ms = mock_modem_delay,
        .ctx = &mm1,
    };
    charm_cellular_t cell1;
    assert(charm_cellular_init(&cell1, exp, charm_modem_profile_cat1_bis(), &tr1, "super") == ESP_OK);
    assert(charm_cellular_connect_at(&cell1, true) == ESP_OK);
    assert(cell1.state == CHARM_MODEM_STATE_PPP_UP);
    assert(mm1.pwrkey_pulsed);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_MODEM_EN) != 0u);
    assert(has_cmd(&mm1, "AT+QSIMDET=0,0"));
    assert(has_cmd(&mm1, "AT+CGDCONT=1,\"IP\",\"super\""));
    assert(has_cmd(&mm1, "ATD*99#"));
    assert(!has_cmd(&mm1, "AT+CNMP="));
    assert(!has_cmd(&mm1, "AT+CMNB="));

    /* Default MFF2 eSIM APN fallback when NULL/empty is iot.1nce.net */
    const char *def_cmds[16] = {0};
    char def_apn_buf[128] = {0};
    size_t def_n = 0;
    assert(def->build_init_cmds(def, NULL, def_cmds, def_apn_buf, sizeof(def_apn_buf), &def_n) == ESP_OK);
    assert(strcmp(def_apn_buf, "AT+CGDCONT=1,\"IP\",\"iot.1nce.net\"") == 0);

    charm_cellular_status_t st;
    assert(charm_cellular_query_status(&cell1, &st) == ESP_OK);
    assert(st.sim_ready && st.network_registered && st.csq_rssi == 20u && st.rssi_dbm == -73);

    assert(charm_cellular_power_off(&cell1) == ESP_OK);
    assert(has_cmd(&mm1, "AT+QPOWD"));
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_MODEM_EN) == 0u);

    /* 2. SIM7080G profile: emits AT+CNMP=38, AT+CMNB=1, shuts down with AT+CPOWD=1 */
    mock_modem_t mm2 = {0};
    charm_modem_transport_t tr2 = tr1;
    tr2.ctx = &mm2;
    charm_cellular_t cell2;
    assert(charm_cellular_init(&cell2, exp, charm_modem_profile_sim7080g(), &tr2, "hologram") == ESP_OK);
    assert(charm_cellular_connect_at(&cell2, false) == ESP_OK);
    assert(has_cmd(&mm2, "AT+CNMP=38"));
    assert(has_cmd(&mm2, "AT+CMNB=1"));
    assert(charm_cellular_power_off(&cell2) == ESP_OK);
    assert(has_cmd(&mm2, "AT+CPOWD=1"));

    /* 3. Wi-Fi / Cellular hysteresis (120 s outage wake / 300 s stable Wi-Fi off) */
    mock_modem_t mm3 = {0};
    charm_modem_transport_t tr3 = tr1;
    tr3.ctx = &mm3;
    charm_cellular_t cell3;
    assert(charm_cellular_init(&cell3, exp, charm_modem_profile_cat1_bis(), &tr3, "super") == ESP_OK);

    charm_radio_hysteresis_t rh;
    charm_radio_hysteresis_init(&rh);
    assert(charm_radio_hysteresis_tick(&rh, true, 0, &cell3) == CHARM_RADIO_WIFI_ONLY);
    assert(charm_radio_has_connectivity(&rh, &cell3));

    /* Short Wi-Fi blip (< 120 s) must NOT wake cellular */
    assert(charm_radio_hysteresis_tick(&rh, false, 1000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh, false, 120999, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh, true, 120999, &cell3) == CHARM_RADIO_WIFI_ONLY);
    assert(cell3.state == CHARM_MODEM_STATE_OFF);

    /* Sustained >= 120 s outage wakes cellular into PPP_UP */
    assert(charm_radio_hysteresis_tick(&rh, false, 200000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh, false, 320000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(rh.cellular_wake_requested);
    assert(cell3.state == CHARM_MODEM_STATE_PPP_UP);
    assert(charm_radio_has_connectivity(&rh, &cell3));

    /* Recovery < 300 s followed by drop keeps cellular active */
    assert(charm_radio_hysteresis_tick(&rh, true, 400000, &cell3) == CHARM_RADIO_WIFI_RECOVERING);
    assert(charm_radio_hysteresis_tick(&rh, false, 500000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);

    /* Sustained >= 300 s stable Wi-Fi shuts down modem cleanly */
    assert(charm_radio_hysteresis_tick(&rh, true, 600000, &cell3) == CHARM_RADIO_WIFI_RECOVERING);
    assert(charm_radio_hysteresis_tick(&rh, true, 900000, &cell3) == CHARM_RADIO_WIFI_ONLY);
    assert(rh.cellular_shutdown_requested);
    assert(cell3.state == CHARM_MODEM_STATE_OFF);

    charm_radio_handle_remote_command(&rh, true, true);
    assert(rh.locate_active && rh.wipe_pending);
}

/* --- Display DO0180FMST08 (SH8601+FT3168 V1 / CO5300+CST820 V2) 368x448 Helpers & Rail Tests --- */
static void test_display(charm_exp_t *exp)
{
    assert(CHARM_OLED_H_RES == 368 && CHARM_OLED_V_RES == 448);
    assert(CHARM_OLED_DRAW_BUF_LINES == 112u && (CHARM_OLED_V_RES % CHARM_OLED_DRAW_BUF_LINES) == 0);
    assert(CHARM_EXP_LCD_TE == (1u << 10));
    assert(strcmp(CHARM_BATTERY_CELL_MODEL, "502530") == 0);
    assert(CHARM_BATTERY_NOMINAL_MAH == 380u && CHARM_BATTERY_MIN_MAH == 350u && CHARM_BATTERY_MAX_MAH == 400u);
    assert(charm_display_x_gap_for_touch(CHARM_TOUCH_IC_CST820) == 16u);
    assert(charm_display_x_gap_for_touch(CHARM_TOUCH_IC_FT3168) == 0u);
    assert(charm_display_x_gap_for_touch(CHARM_TOUCH_IC_NONE) == 0u);

    int32_t x1 = 5, y1 = 3, x2 = 100, y2 = 98;
    charm_display_round_window(&x1, &y1, &x2, &y2);
    assert(x1 == 4 && y1 == 2 && x2 == 103 && y2 == 99);
    assert((x1 % 4) == 0 && ((x2 - x1 + 1) % 4) == 0);
    assert((y1 % 2) == 0 && ((y2 - y1 + 1) % 2) == 0);

    int32_t cx1 = -3, cy1 = -1, cx2 = 400, cy2 = 500;
    charm_display_round_window(&cx1, &cy1, &cx2, &cy2);
    assert(cx1 == 0 && cy1 == 0 && cx2 == 367 && cy2 == 447);

    assert(charm_display_brightness_to_reg(-5) == 0u);
    assert(charm_display_brightness_to_reg(50) == 127u);
    assert(charm_display_brightness_to_reg(100) == 255u);

    assert(charm_display_set_power_rails(exp, true) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_DISP_PWR_EN) != 0u);
    assert(charm_display_reset_panel_and_touch(exp) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) & (CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N)) ==
           (CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N));
    assert(charm_display_set_power_rails(exp, false) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) &
            (CHARM_EXP_DISP_PWR_EN | CHARM_EXP_LCD_RST_N | CHARM_EXP_TP_RST_N)) == 0u);
}

/* --- DVP OV5640-FF (5MP) / OV2640 Camera Mock --- */
typedef struct {
    const uint8_t *jpeg;
    size_t jpeg_len;
    int captures;
} mock_cam_t;

static esp_err_t mock_cam_capture_jpeg(void *ctx, uint8_t *out_buf, size_t out_cap,
                                       size_t *out_len, uint32_t timeout_ms)
{
    (void)timeout_ms;
    mock_cam_t *c = (mock_cam_t *)ctx;
    if (!out_buf || !out_len || out_cap < c->jpeg_len) {
        return ESP_ERR_INVALID_ARG;
    }
    memcpy(out_buf, c->jpeg, c->jpeg_len);
    *out_len = c->jpeg_len;
    c->captures++;
    return ESP_OK;
}

static void mock_cam_delay_ms(void *ctx, uint32_t ms)
{
    (void)ctx;
    (void)ms;
}

static void test_camera(sub_pca_t *pca, charm_exp_t *exp, charm_exp_t *exp2)
{
    assert(CHARM_CAM_MAX_WIDTH == 2592u && CHARM_CAM_MAX_HEIGHT == 1944u);
    assert(CHARM_CAM_MAX_FRAME_BYTES == 1024u * 1024u);
    uint16_t dw = 0, dh = 0, dpid = 0;
    charm_camera_last_frame_info(&dw, &dh, &dpid);
    assert(dw == 2592u && dh == 1944u);

    /* Simulated 300 KiB 5MP JPEG exceeds legacy 150 KB VGA cap and must succeed under 1 MiB cap. */
    const size_t mp5_len = 300u * 1024u;
    uint8_t *fake_5mp = (uint8_t *)malloc(mp5_len);
    assert(fake_5mp != NULL);
    memset(fake_5mp, 0x5Au, mp5_len);
    fake_5mp[0] = 0xFFu;
    fake_5mp[1] = 0xD8u;
    fake_5mp[mp5_len - 2u] = 0xFFu;
    fake_5mp[mp5_len - 1u] = 0xD9u;

    mock_cam_t mc = {.jpeg = fake_5mp, .jpeg_len = mp5_len};
    charm_cam_transport_t tr = {
        .capture_jpeg = mock_cam_capture_jpeg,
        .delay_ms = mock_cam_delay_ms,
        .ctx = &mc,
    };
    charm_camera_t cam;
    assert(charm_camera_init(&cam, exp, exp2, &tr) == ESP_OK);

    uint8_t *out = (uint8_t *)malloc(CHARM_CAM_MAX_FRAME_BYTES);
    assert(out != NULL);
    size_t out_len = 0;
    assert(charm_camera_capture_jpeg(&cam, out, CHARM_CAM_MAX_FRAME_BYTES, &out_len, 200) == ESP_OK);
    assert(mc.captures == 1);
    assert(out_len == mp5_len);
    assert(charm_camera_is_valid_jpeg(out, out_len));
    free(out);
    free(fake_5mp);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_CAM_PWR_EN) != 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CAM_RST_N) != 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CAM_PWDN) == 0u);

    charm_camera_deinit(&cam);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_CAM_PWR_EN) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_CAM_RST_N) == 0u);

    /* P1 regression: if exp2 I2C write fails during power-on, CAM_PWR_EN MUST roll back to 0. */
    assert(charm_camera_init(&cam, exp, exp2, &tr) == ESP_OK);
    pca->fail_exp2_writes = true;
    assert(charm_camera_set_power(&cam, true) == ESP_ERR_TIMEOUT);
    assert(!cam.powered);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_CAM_PWR_EN) == 0u);
    pca->fail_exp2_writes = false;
    charm_camera_deinit(&cam);
}

/* --- Fingerprint SPI3 Mock --- */
typedef struct {
    uint8_t rx_queue[256];
    size_t rx_len;
    size_t rx_off;
    int64_t now_ms;
    int cs_asserts;
    int cs_deasserts;
    bool cs_active;
} mock_fp_t;

static void queue_fp_resp(mock_fp_t *mf, uint8_t opcode, uint8_t status,
                          const uint8_t *payload, uint8_t plen)
{
    uint8_t *dst = mf->rx_queue + mf->rx_len;
    assert(mf->rx_len + 6u + plen <= sizeof(mf->rx_queue));
    dst[0] = (uint8_t)(CHARM_FP_SPI_SYNC_MAGIC >> 8);
    dst[1] = (uint8_t)(CHARM_FP_SPI_SYNC_MAGIC & 0xFFu);
    dst[2] = opcode;
    dst[3] = plen;
    dst[4] = status;
    if (plen > 0 && payload) {
        memcpy(&dst[5], payload, plen);
    }
    uint8_t crc = 0;
    for (size_t i = 0; i < (size_t)(5u + plen); i++) {
        crc ^= dst[i];
    }
    dst[5u + plen] = crc;
    mf->rx_len += (size_t)(6u + plen);
}

static void mock_fp_set_cs(void *ctx, bool active_low)
{
    mock_fp_t *mf = (mock_fp_t *)ctx;
    mf->cs_active = active_low;
    if (active_low) {
        mf->cs_asserts++;
    } else {
        mf->cs_deasserts++;
    }
}

static esp_err_t mock_fp_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len)
{
    (void)tx;
    mock_fp_t *mf = (mock_fp_t *)ctx;
    assert(mf->cs_active);
    if (rx) {
        if (mf->rx_off + len > mf->rx_len) {
            return ESP_ERR_TIMEOUT;
        }
        memcpy(rx, mf->rx_queue + mf->rx_off, len);
        mf->rx_off += len;
    }
    return ESP_OK;
}

static int64_t mock_fp_now(void *ctx)
{
    return ((mock_fp_t *)ctx)->now_ms;
}

static void mock_fp_delay(void *ctx, uint32_t ms)
{
    ((mock_fp_t *)ctx)->now_ms += ms;
}

static void test_fingerprint(charm_exp_t *exp)
{
    /* SPI3 command/response codec roundtrip & CRC8 corruption rejection */
    uint8_t cmd[32] = {0};
    size_t cmd_len = 0;
    const uint8_t arg[2] = {0x00u, 0x05u};
    assert(charm_fp_encode_cmd(CHARM_FP_OP_ENROLL_SLOT, arg, sizeof(arg),
                               cmd, sizeof(cmd), &cmd_len) == ESP_OK);
    assert(cmd_len == CHARM_FP_FRAME_HDR_LEN + 2u + 1u);

    mock_fp_t mf = {.now_ms = 5000};
    const uint8_t chip_id_payload[2] = {0x15u, 0x40u};
    const uint8_t match_payload[4] = {0x00u, 0x02u, 0x00u, 0xC8u};
    queue_fp_resp(&mf, CHARM_FP_OP_READ_CHIP_ID, 0x00u, chip_id_payload, 2);
    queue_fp_resp(&mf, CHARM_FP_OP_CAPTURE_IMG, 0x00u, NULL, 0);
    queue_fp_resp(&mf, CHARM_FP_OP_VERIFY_SLOT, 0x00u, match_payload, 4);

    uint8_t st = 0xFFu;
    uint8_t dec[16] = {0};
    uint16_t dec_len = 0;
    uint8_t tmp_resp[16] = {0};
    memcpy(tmp_resp, mf.rx_queue, 8);
    assert(charm_fp_decode_resp(tmp_resp, 8, CHARM_FP_OP_READ_CHIP_ID,
                                &st, dec, sizeof(dec), &dec_len) == ESP_OK);
    assert(st == 0x00u && dec_len == 2u && dec[0] == 0x15u && dec[1] == 0x40u);
    tmp_resp[7] ^= 0x01u; /* corrupt CRC8 */
    assert(charm_fp_decode_resp(tmp_resp, 8, CHARM_FP_OP_READ_CHIP_ID,
                                &st, dec, sizeof(dec), &dec_len) == ESP_FAIL);

    charm_fp_transport_t tr = {
        .xfer = mock_fp_xfer,
        .set_cs = mock_fp_set_cs,
        .irq_active = NULL,
        .now_ms = mock_fp_now,
        .delay_ms = mock_fp_delay,
        .ctx = &mf,
    };
    charm_fp_t fp;
    assert(charm_fp_init(&fp, exp, &tr) == ESP_OK);
    assert(charm_fp_handshake(&fp) == ESP_OK);
    assert(fp.chip_id == 0x1540u);
    assert(mf.cs_asserts == 1 && mf.cs_deasserts == 1 && !mf.cs_active);
    charm_fp_match_t match = {0};
    assert(charm_fp_verify(&fp, &match, 500) == ESP_OK);
    assert(match.matched && match.page_id == 2u && match.score == 200u);
    assert(mf.cs_asserts == 3 && mf.cs_deasserts == 3 && !mf.cs_active);
    assert(charm_fp_set_power(&fp, false) == ESP_OK);
    int64_t off_at = mf.now_ms;
    assert(charm_fp_set_power(&fp, true) == ESP_OK);
    assert(mf.now_ms - off_at >= (int64_t)CHARM_FP_MIN_OFF_MS);
    charm_fp_deinit(&fp);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_FP_PWR_EN) == 0u);
}

static void test_sdcard_queue(void)
{
    char tmpl[] = "/tmp/charm_q_test_XXXXXX";
    char *dir = mkdtemp(tmpl);
    assert(dir != NULL);

    charm_sdcard_queue_t q;
    assert(charm_sdcard_queue_init(&q, dir, 2u) == ESP_OK);
    assert(charm_sdcard_queue_count(&q) == 0u);

    /* Oversized photo (> 1 MiB) rejected; 300 KiB 5MP photo accepted */
    uint8_t *oversized = (uint8_t *)malloc(CHARM_PHOTO_MAX_BYTES + 1u);
    assert(oversized != NULL);
    memset(oversized, 0xAAu, CHARM_PHOTO_MAX_BYTES + 1u);
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_PHOTO_NOTE, 1000, "big",
                                   oversized, CHARM_PHOTO_MAX_BYTES + 1u, NULL) == ESP_ERR_INVALID_ARG);
    free(oversized);

    const size_t mp5_qlen = 300u * 1024u;
    uint8_t *mp5_photo = (uint8_t *)malloc(mp5_qlen);
    uint8_t *mp5_readback = (uint8_t *)malloc(mp5_qlen);
    assert(mp5_photo != NULL && mp5_readback != NULL);
    memset(mp5_photo, 0x42u, mp5_qlen);
    mp5_photo[0] = 0xFFu;
    mp5_photo[1] = 0xD8u;
    mp5_photo[mp5_qlen - 2u] = 0xFFu;
    mp5_photo[mp5_qlen - 1u] = 0xD9u;
    uint32_t s5 = 0;
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_PHOTO_NOTE, 50, "5mp",
                                   mp5_photo, mp5_qlen, &s5) == ESP_OK);
    charm_queue_meta_t m5 = {0};
    size_t m5_len = 0;
    assert(charm_sdcard_queue_peek(&q, &m5, mp5_readback, mp5_qlen, &m5_len) == ESP_OK);
    assert(m5.seq_id == s5 && m5_len == mp5_qlen && memcmp(mp5_readback, mp5_photo, mp5_qlen) == 0);
    assert(charm_sdcard_queue_pop(&q, s5) == ESP_OK);
    free(mp5_readback);
    free(mp5_photo);

    const uint8_t p1[] = {1, 2, 3, 4};
    const uint8_t p2[] = {0xFFu, 0xD8u, 0xFFu, 0xD9u};
    const uint8_t p3[] = {9, 8, 7};
    uint32_t s1 = 0, s2 = 0, s3 = 0;
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_VOICE, 100, "v1", p1, sizeof(p1), &s1) == ESP_OK);
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_PHOTO_NOTE, 200, "p2", p2, sizeof(p2), &s2) == ESP_OK);
    /* Pushing 3rd with max_items=2 evicts oldest (s1) */
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_VOICE, 300, "v3", p3, sizeof(p3), &s3) == ESP_OK);
    assert(charm_sdcard_queue_count(&q) == 2u);

    charm_queue_meta_t meta;
    uint8_t buf[16] = {0};
    size_t blen = 0;
    assert(charm_sdcard_queue_peek(&q, &meta, buf, sizeof(buf), &blen) == ESP_OK);
    assert(meta.seq_id == s2 && meta.kind == CHARM_QUEUE_ITEM_PHOTO_NOTE && blen == sizeof(p2));
    assert(memcmp(buf, p2, sizeof(p2)) == 0);
    assert(charm_sdcard_queue_pop(&q, s2) == ESP_OK);

    assert(charm_sdcard_queue_peek(&q, &meta, buf, sizeof(buf), &blen) == ESP_OK);
    assert(meta.seq_id == s3);
    assert(charm_sdcard_queue_pop(&q, s3) == ESP_OK);
    assert(charm_sdcard_queue_count(&q) == 0u);
    assert(rmdir(dir) == 0);
}

int main(void)
{
    sub_pca_t pca = {0};
    charm_i2c_ops_t ops = {
        .write = sub_pca_write,
        .write_read = sub_pca_write_read,
        .ctx = &pca,
    };
    charm_exp_t exp;
    charm_exp_t exp2;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    assert(charm_spi3_init() == ESP_OK);

    test_cellular_profiles(&exp);
    test_display(&exp);
    test_camera(&pca, &exp, &exp2);
    test_fingerprint(&exp);
    test_sdcard_queue();

    charm_spi3_deinit();
    charm_exp_deinit(&exp2);
    charm_exp_deinit(&exp);
    printf("test_subsystems: ALL PASS\n");
    return 0;
}
