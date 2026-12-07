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
#include "spi2_bus.h"

/* Minimal PCA9535 I2C mock shared across subsystem tests. */
typedef struct {
    uint8_t regs[8];
} sub_pca_t;

static esp_err_t sub_pca_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t len)
{
    sub_pca_t *p = (sub_pca_t *)ctx;
    if (addr7 != CHARM_I2C_ADDR_PCA9535 || len < 2) {
        return ESP_ERR_NOT_FOUND;
    }
    for (size_t i = 1; i < len && (tx[0] + i - 1) < 8; i++) {
        p->regs[tx[0] + i - 1] = tx[i];
    }
    return ESP_OK;
}

static esp_err_t sub_pca_write_read(void *ctx, uint8_t addr7, const uint8_t *tx, size_t tx_len,
                                    uint8_t *rx, size_t rx_len)
{
    sub_pca_t *p = (sub_pca_t *)ctx;
    if (addr7 != CHARM_I2C_ADDR_PCA9535 || tx_len != 1) {
        return ESP_ERR_NOT_FOUND;
    }
    for (size_t i = 0; i < rx_len && (tx[0] + i) < 8; i++) {
        rx[i] = p->regs[tx[0] + i];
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

    /* 1. Cat-1 bis profile: no SIM7080G-only AT+CNMP/AT+CMNB */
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
    assert(has_cmd(&mm1, "AT+CGDCONT=1,\"IP\",\"super\""));
    assert(has_cmd(&mm1, "ATD*99#"));
    assert(!has_cmd(&mm1, "AT+CNMP="));
    assert(!has_cmd(&mm1, "AT+CMNB="));

    charm_cellular_status_t st;
    assert(charm_cellular_query_status(&cell1, &st) == ESP_OK);
    assert(st.sim_ready && st.network_registered && st.csq_rssi == 20u && st.rssi_dbm == -73);

    assert(charm_cellular_power_off(&cell1) == ESP_OK);
    assert(has_cmd(&mm1, "AT+CPOF"));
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

/* --- Display Mock --- */
typedef struct {
    uint8_t cmds[32];
    size_t cmd_count;
    size_t data_bytes;
} mock_epd_t;

static esp_err_t mock_epd_cmd(void *ctx, uint8_t cmd)
{
    mock_epd_t *e = (mock_epd_t *)ctx;
    if (e->cmd_count < 32) {
        e->cmds[e->cmd_count++] = cmd;
    }
    return ESP_OK;
}

static esp_err_t mock_epd_data(void *ctx, const uint8_t *data, size_t len)
{
    (void)data;
    ((mock_epd_t *)ctx)->data_bytes += len;
    return ESP_OK;
}

static esp_err_t mock_epd_wait(void *ctx, uint32_t timeout_ms)
{
    (void)ctx;
    (void)timeout_ms;
    return ESP_OK;
}

static void test_display(charm_exp_t *exp)
{
    mock_epd_t me = {0};
    charm_epd_transport_t tr = {
        .write_cmd = mock_epd_cmd,
        .write_data = mock_epd_data,
        .wait_busy = mock_epd_wait,
        .ctx = &me,
    };
    charm_display_t disp;
    assert(charm_display_init(&disp, exp, &tr) == ESP_OK);

    uint8_t fb[CHARM_EPD_FB_BYTES];
    memset(fb, 0xFFu, sizeof(fb));
    charm_display_draw_pixel(fb, 0, 0, true);
    assert(fb[0] == 0x7Fu);

    /* Check 416x240 -> 240x416 controller rotation:
     * (src_x=0, src_y=0) -> controller (cx=239, cy=0), bit 0 of byte 29 */
    uint8_t ram[CHARM_EPD_FB_BYTES];
    charm_display_rotate_416x240_to_uc8253(fb, ram);
    assert((ram[29] & 0x01u) == 0u);
    assert((ram[0] & 0x80u) != 0u);

    assert(charm_display_push_frame(&disp, fb, sizeof(fb), CHARM_EPD_REFRESH_FAST) == ESP_OK);
    assert(me.data_bytes >= CHARM_EPD_FB_BYTES);

    assert(charm_display_set_frontlight(&disp, 60u) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_FL_EN) != 0u);
    assert(charm_display_set_frontlight(&disp, 0u) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_FL_EN) == 0u);
    charm_display_deinit(&disp);
    assert(disp.sleeping);
}

/* --- Camera Mock --- */
typedef struct {
    const uint8_t *jpeg;
    size_t jpeg_len;
    int stage;
} mock_cam_t;

static esp_err_t mock_cam_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len)
{
    mock_cam_t *c = (mock_cam_t *)ctx;
    if (tx && tx[0] == CHARM_SSCMA_SPI_FEAT_CMD && tx[1] == CHARM_SSCMA_SPI_CMD_AVAIL && rx && len == 4) {
        rx[2] = (uint8_t)(c->jpeg_len >> 8);
        rx[3] = (uint8_t)(c->jpeg_len & 0xFFu);
    } else if (!tx && rx && len == c->jpeg_len) {
        memcpy(rx, c->jpeg, c->jpeg_len);
    }
    c->stage++;
    return ESP_OK;
}

static void test_camera(charm_exp_t *exp)
{
    static const uint8_t fake_jpeg[] = {0xFFu, 0xD8u, 0xFFu, 0xE0u, 0x11u, 0x22u, 0xFFu, 0xD9u};
    mock_cam_t mc = {.jpeg = fake_jpeg, .jpeg_len = sizeof(fake_jpeg), .stage = 0};
    charm_cam_transport_t tr = {.xfer = mock_cam_xfer, .ctx = &mc};
    charm_camera_t cam;
    assert(charm_camera_init(&cam, exp, &tr) == ESP_OK);

    uint8_t out[64] = {0};
    size_t out_len = 0;
    assert(charm_camera_capture_jpeg(&cam, out, sizeof(out), &out_len, 200) == ESP_OK);
    assert(out_len == sizeof(fake_jpeg));
    assert(charm_camera_is_valid_jpeg(out, out_len));
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_CAM_PWR_EN) != 0u);

    charm_camera_deinit(&cam);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_CAM_PWR_EN) == 0u);
}

/* --- Fingerprint Mock --- */
typedef struct {
    uint8_t rx_queue[256];
    size_t rx_len;
    size_t rx_off;
} mock_fp_t;

static void queue_fp_ack(mock_fp_t *mf, const uint8_t *payload, uint16_t len)
{
    size_t written = 0;
    assert(charm_fp_encode_packet(CHARM_FP_DEFAULT_ADDR, CHARM_FP_PID_ACK,
                                  payload, len,
                                  mf->rx_queue + mf->rx_len,
                                  sizeof(mf->rx_queue) - mf->rx_len,
                                  &written) == ESP_OK);
    mf->rx_len += written;
}

static esp_err_t mock_fp_write(void *ctx, const uint8_t *tx, size_t len)
{
    (void)ctx;
    (void)tx;
    (void)len;
    return ESP_OK;
}

static esp_err_t mock_fp_read(void *ctx, uint8_t *rx, size_t len, uint32_t timeout_ms)
{
    (void)timeout_ms;
    mock_fp_t *mf = (mock_fp_t *)ctx;
    if (mf->rx_off + len > mf->rx_len) {
        return ESP_ERR_TIMEOUT;
    }
    memcpy(rx, mf->rx_queue + mf->rx_off, len);
    mf->rx_off += len;
    return ESP_OK;
}

static void test_fingerprint(charm_exp_t *exp)
{
    /* Codec roundtrip & corruption rejection */
    uint8_t pkt[32] = {0};
    size_t pkt_len = 0;
    const uint8_t payload[5] = {0x00u, 0x00u, 0x03u, 0x00u, 0x9Au};
    assert(charm_fp_encode_packet(CHARM_FP_DEFAULT_ADDR, CHARM_FP_PID_ACK,
                                  payload, sizeof(payload), pkt, sizeof(pkt), &pkt_len) == ESP_OK);
    uint8_t dec_pid = 0;
    uint8_t dec_payload[16] = {0};
    uint16_t dec_len = 0;
    assert(charm_fp_decode_packet(pkt, pkt_len, CHARM_FP_DEFAULT_ADDR,
                                  &dec_pid, dec_payload, sizeof(dec_payload), &dec_len) == ESP_OK);
    assert(dec_pid == CHARM_FP_PID_ACK && dec_len == sizeof(payload));
    assert(memcmp(dec_payload, payload, sizeof(payload)) == 0);
    pkt[pkt_len - 1] ^= 0x01u; /* corrupt checksum */
    assert(charm_fp_decode_packet(pkt, pkt_len, CHARM_FP_DEFAULT_ADDR,
                                  &dec_pid, dec_payload, sizeof(dec_payload), &dec_len) == ESP_FAIL);

    /* Full verify flow */
    mock_fp_t mf = {0};
    const uint8_t ok0[1] = {0x00u};
    const uint8_t search_ok[5] = {0x00u, 0x00u, 0x02u, 0x00u, 0xC8u};
    queue_fp_ack(&mf, ok0, 1);
    queue_fp_ack(&mf, ok0, 1);
    queue_fp_ack(&mf, search_ok, 5);

    charm_fp_transport_t tr = {
        .write_bytes = mock_fp_write,
        .read_bytes = mock_fp_read,
        .ctx = &mf,
    };
    charm_fp_t fp;
    assert(charm_fp_init(&fp, exp, &tr) == ESP_OK);
    charm_fp_match_t match = {0};
    assert(charm_fp_verify(&fp, &match, 500) == ESP_OK);
    assert(match.matched && match.page_id == 2u && match.score == 200u);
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

    /* Oversized photo (> 150 KB) rejected */
    uint8_t *oversized = (uint8_t *)malloc(CHARM_PHOTO_MAX_BYTES + 1u);
    assert(oversized != NULL);
    memset(oversized, 0xAAu, CHARM_PHOTO_MAX_BYTES + 1u);
    assert(charm_sdcard_queue_push(&q, CHARM_QUEUE_ITEM_PHOTO_NOTE, 1000, "big",
                                   oversized, CHARM_PHOTO_MAX_BYTES + 1u, NULL) == ESP_ERR_INVALID_ARG);
    free(oversized);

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
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_spi2_init() == ESP_OK);

    test_cellular_profiles(&exp);
    test_display(&exp);
    test_camera(&exp);
    test_fingerprint(&exp);
    test_sdcard_queue();

    charm_spi2_deinit();
    charm_exp_deinit(&exp);
    printf("test_subsystems: ALL PASS\n");
    return 0;
}
