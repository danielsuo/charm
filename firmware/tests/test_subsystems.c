/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#define _POSIX_C_SOURCE 200809L

#include <assert.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_display.h"
#include "charm_gnss.h"
#include "charm_pattern.h"
#include "charm_product_runtime.h"
#include "charm_sdcard_queue.h"
#include "expander_pca9535.h"
#include "power_policy.h"

/* Minimal PCA9535 + TCA9548 I2C mock shared across subsystem tests. */
typedef struct {
    uint8_t regs[8];
    uint8_t regs2[8];
    uint8_t mux_mask;
    bool fail_exp1_writes;
    bool fail_exp2_writes;
    bool cam_pwdn_high_while_unpowered;
} sub_pca_t;

static bool test_tx_gate_cb(void *ctx)
{
    return ctx && *(const bool *)ctx;
}

typedef struct {
    charm_cellular_t *cell;
    charm_lte_duty_t duty;
    int64_t now_ms;
    uint8_t last_duty_pct;
} test_duty_gate_ctx_t;

static bool test_duty_tx_gate_cb(void *ctx)
{
    test_duty_gate_ctx_t *g = (test_duty_gate_ctx_t *)ctx;
    bool uplink = charm_cellular_is_uplink_tx_active(g->cell, g->now_ms);
    g->last_duty_pct = charm_power_lte_duty_update(&g->duty, g->now_ms, uplink);
    return charm_power_lte_tx_allowed(4000u, 230, true, false, g->last_duty_pct);
}

static esp_err_t sub_pca_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t len)
{
    sub_pca_t *p = (sub_pca_t *)ctx;
    if (addr7 == CHARM_I2C_ADDR_MUX && len == 1) {
        p->mux_mask = tx[0];
        return ESP_OK;
    }
    uint8_t *regs = NULL;
    if (addr7 == CHARM_I2C_ADDR_PCA9535) {
        if (p->fail_exp1_writes) {
            return ESP_ERR_TIMEOUT;
        }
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
    if (addr7 == CHARM_I2C_ADDR_PCA9535_2 &&
        (p->regs2[PCA9535_REG_OUTPUT0] & CHARM_EXP2_CAM_PWDN) != 0u &&
        (p->regs[PCA9535_REG_OUTPUT0] & CHARM_EXP_CAM_PWR_EN) == 0u) {
        p->cam_pwdn_high_while_unpowered = true;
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
    const charm_cellular_t *observe_cell;
    bool fail_cfun1;
    int cfun1_calls;
    bool rf_active_during_cfun1;
    int cfun4_calls;
    bool rf_active_during_cfun4;
} mock_modem_t;

static void mock_modem_delay(void *ctx, uint32_t ms)
{
    ((mock_modem_t *)ctx)->total_delay_ms += ms;
}

static esp_err_t mock_modem_pwrkey(void *ctx, bool active)
{
    if (active) {
        ((mock_modem_t *)ctx)->pwrkey_pulsed = true;
    }
    return ESP_OK;
}

static esp_err_t mock_modem_send_at(void *ctx, const char *cmd, char *resp_buf,
                                    size_t resp_cap, uint32_t timeout_ms)
{
    (void)timeout_ms;
    mock_modem_t *m = (mock_modem_t *)ctx;
    if (m->sent_count < 16) {
        snprintf(m->sent_cmds[m->sent_count++], 64, "%s", cmd);
    }
    if (strcmp(cmd, "AT+CFUN=1") == 0) {
        m->cfun1_calls++;
        if (m->observe_cell) {
            m->rf_active_during_cfun1 = charm_cellular_is_rf_tx_active(m->observe_cell);
        }
        if (m->fail_cfun1) {
            return ESP_ERR_TIMEOUT;
        }
    } else if (strcmp(cmd, "AT+CFUN=4") == 0) {
        m->cfun4_calls++;
        if (m->observe_cell) {
            m->rf_active_during_cfun4 = charm_cellular_is_rf_tx_active(m->observe_cell);
        }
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

/* --- Cellular Profile Tests (Nano-SIM hotplug + eSIM profile) --- */
static bool pat_test_sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    uint64_t h[4] = {0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL,
                   0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL};
    for (size_t i = 0; i < len; i++) {
        for (int k = 0; k < 4; k++) {
            h[k] ^= (uint64_t)(data[i] + (uint8_t)(k * 17));
            h[k] *= 0x100000001b3ULL;
            h[k] ^= h[k] >> 23;
        }
    }
    memcpy(out, h, 32);
    return true;
}

static void test_pattern_lock_core(void)
{
    charm_pattern_geom_t g;
    charm_pattern_geom_init(&g, 368, 448);

    /* Android midpoint auto-bridge: 0->2 inserts 1; 0->8 inserts 4; 2->6 inserts 4; 1->7 inserts 4. */
    assert(charm_pattern_midpoint(0, 2) == 1);
    assert(charm_pattern_midpoint(2, 0) == 1);
    assert(charm_pattern_midpoint(0, 8) == 4);
    assert(charm_pattern_midpoint(2, 6) == 4);
    assert(charm_pattern_midpoint(1, 7) == 4);
    assert(charm_pattern_midpoint(0, 5) == -1); /* knight move has no midpoint */

    /* Stroke across 0 -> 2 -> 8 -> 6 auto-inserts 1 and 4 (already visited 4 skipped on 8->6). */
    charm_pattern_stroke_t st;
    assert(charm_pattern_stroke_down(&st, &g, (int)g.node_x[0], (int)g.node_y[0]));
    assert(charm_pattern_stroke_move(&st, &g, (int)g.node_x[2], (int)g.node_y[2])); /* inserts 1,2 */
    assert(charm_pattern_stroke_move(&st, &g, (int)g.node_x[8], (int)g.node_y[8])); /* inserts 5,8 */
    assert(charm_pattern_stroke_move(&st, &g, (int)g.node_x[6], (int)g.node_y[6])); /* inserts 7,6 */
    uint8_t seq[CHARM_PATTERN_MAX_LEN] = {0};
    size_t len = charm_pattern_stroke_up(&st, seq);
    assert(len == 7u);
    assert(seq[0] == 0u && seq[1] == 1u && seq[2] == 2u &&
           seq[3] == 5u && seq[4] == 8u && seq[5] == 7u && seq[6] == 6u);

    /* Enroll, verify, reject <4 dots, 5 wrong tries -> 30s backoff, unreadable fail-closed. */
    charm_pattern_t pat;
    charm_pattern_init(&pat, NULL, 1000);
    assert(!pat.rec.on && !pat.locked);

    const uint8_t salt[CHARM_PATTERN_SALT_LEN] = {1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16};
    const uint8_t short_seq[3] = {0, 1, 2};
    assert(!charm_pattern_set(&pat, short_seq, 3u, salt, pat_test_sha256));
    assert(charm_pattern_set(&pat, seq, len, salt, pat_test_sha256));
    assert(pat.rec.on == 1u && !pat.locked && pat.dirty);

    charm_pattern_t boot;
    charm_pattern_init(&boot, &pat.rec, 2000);
    assert(boot.locked);
    assert(charm_pattern_check(&boot, short_seq, 3u, 2500, pat_test_sha256) == CHARM_PATTERN_TOO_SHORT);
    const uint8_t wrong_seq[4] = {0, 3, 6, 7};
    for (int i = 0; i < 4; i++) {
        assert(charm_pattern_check(&boot, wrong_seq, 4u, 3000 + i * 1000, pat_test_sha256) ==
               CHARM_PATTERN_WRONG);
    }
    assert(charm_pattern_check(&boot, wrong_seq, 4u, 7000, pat_test_sha256) == CHARM_PATTERN_WAIT);
    assert(charm_pattern_check(&boot, seq, len, 8000, pat_test_sha256) == CHARM_PATTERN_WAITING);
    assert(charm_pattern_check(&boot, seq, len, 38000, pat_test_sha256) == CHARM_PATTERN_RIGHT);
    assert(!boot.locked && boot.rec.tries == 0u && boot.rec.wait_level == 0u);

    charm_pattern_t bad;
    charm_pattern_init_unreadable(&bad);
    assert(bad.locked && bad.unreadable);
    assert(charm_pattern_check(&bad, seq, len, 50000, pat_test_sha256) == CHARM_PATTERN_WRONG);
}

static void test_cellular_profiles(charm_exp_t *exp)
{
    /* Default profile must be Cat-1 bis per board spec */
    const charm_modem_profile_t *def = charm_modem_profile_default();
    assert(def->kind == CHARM_MODEM_KIND_CAT1_BIS);

    /* 1. Cat-1 bis profile: Nano-SIM hotplug AT+QSIMDET=1,1 (XUNPU SMN-305-ARP7 S/W -> Pin 79 USIM_DET) */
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
    assert(has_cmd(&mm1, "AT+QSIMDET=1,0"));
    assert(!has_cmd(&mm1, "AT+QSIMDET=1,1"));
    assert(has_cmd(&mm1, "AT+CGDCONT=1,\"IP\",\"super\""));
    assert(has_cmd(&mm1, "ATD*99#"));
    assert(!has_cmd(&mm1, "AT+CNMP="));
    assert(!has_cmd(&mm1, "AT+CMNB="));

    /* Krypton P1: AT+CEREG? parsing (stat 1/5 registered; 0/2/3/4 not registered) */
    uint8_t cereg_stat = 99u;
    assert(charm_cellular_parse_cereg("+CEREG: 0,1\r\nOK", &cereg_stat) && cereg_stat == 1u);
    assert(charm_cellular_parse_cereg("+CEREG: 2,5,\"1A2B\",\"010203\",7\r\nOK", &cereg_stat) && cereg_stat == 5u);
    assert(charm_cellular_parse_cereg("+CEREG: 0,2\r\nOK", &cereg_stat) && cereg_stat == 2u);
    assert(charm_cellular_parse_cereg("+CEREG: 0,3\r\nOK", &cereg_stat) && cereg_stat == 3u);
    assert(!charm_cellular_parse_cereg("ERROR", &cereg_stat));

    /* Krypton P1: U31 RF SPDT refuses to break active PPP_UP, allows AT+CFUN=4 in AT_READY, & 300ms+ reset */
    assert(charm_cellular_is_rf_tx_active(&cell1));
    assert(charm_cellular_set_rf_quiesced(&cell1, true) == ESP_ERR_INVALID_STATE);
    assert(charm_cellular_is_rf_tx_active(&cell1));
    assert(charm_cellular_hard_reset(&cell1) == ESP_OK);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_MODEM_RST_CTL) == 0u);
    assert(charm_cellular_set_rf_quiesced(&cell1, true) == ESP_OK);
    assert(has_cmd(&mm1, "AT+CFUN=4") && !charm_cellular_is_rf_tx_active(&cell1));
    assert(charm_cellular_set_rf_quiesced(&cell1, false) == ESP_OK);
    assert(has_cmd(&mm1, "AT+CFUN=1") && charm_cellular_is_rf_tx_active(&cell1));

    /* Default Nano-SIM APN fallback when NULL/empty is iot.1nce.net */
    const char *def_cmds[16] = {0};
    char def_apn_buf[128] = {0};
    size_t def_n = 0;
    assert(def->build_init_cmds(def, NULL, def_cmds, def_apn_buf, sizeof(def_apn_buf), &def_n) == ESP_OK);
    assert(strcmp(def_apn_buf, "AT+CGDCONT=1,\"IP\",\"iot.1nce.net\"") == 0);

    charm_cellular_status_t st;
    assert(charm_cellular_query_status(&cell1, &st) == ESP_OK);
    assert(st.sim_ready && st.network_registered && st.csq_rssi == 20u && st.rssi_dbm == -73);

    assert(charm_cellular_power_off(&cell1) == ESP_OK);
    assert(has_cmd(&mm1, "AT+QPOWD=1"));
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
    /* Rev A.1d (P1-FW-5): Pre-IP PPP_UP is not yet IP-reachable until GOT_IP. */
    assert(!charm_radio_has_connectivity(&rh, &cell3));
    charm_radio_set_ppp_connected(&rh, true);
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

    /* 4. Rev A.1 (P2-7) tx_gate veto blocks cellular wake and shuts down active PPP on cold/OCV/audio/duty fault. */
    bool gate_ok = false;
    charm_cellular_set_tx_gate(&cell3, test_tx_gate_cb, &gate_ok);
    assert(charm_cellular_power_on(&cell3) == ESP_ERR_INVALID_STATE);
    assert(charm_radio_hysteresis_tick(&rh, false, 1000000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh, false, 1130000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(cell3.state == CHARM_MODEM_STATE_OFF);
    gate_ok = true;
    assert(charm_radio_hysteresis_tick(&rh, false, 1131000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.state == CHARM_MODEM_STATE_PPP_UP);
    gate_ok = false;
    assert(charm_radio_hysteresis_tick(&rh, false, 1132000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(rh.cellular_shutdown_requested && cell3.state == CHARM_MODEM_STATE_OFF);
    assert(!charm_radio_has_connectivity(&rh, &cell3));

    /* Re-wake once veto clears, then verify Rev A.1d (P1-FW-5) IP-readiness distinction
     * (PPP_UP/REGISTERED without GOT_IP is NOT connected; GOT_IP enables connectivity; LOST_IP drops it)
     * plus REGISTERED AT+CFUN=4 gate quiesce + symmetric AT+CFUN=1 recovery. */
    gate_ok = true;
    assert(charm_radio_hysteresis_tick(&rh, false, 1133000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.state == CHARM_MODEM_STATE_PPP_UP && !charm_radio_has_connectivity(&rh, &cell3));
    charm_radio_set_ppp_connected(&rh, true);
    assert(charm_radio_has_connectivity(&rh, &cell3));
    cell3.state = CHARM_MODEM_STATE_REGISTERED;
    charm_radio_set_ppp_connected(&rh, false);
    assert(!charm_radio_has_connectivity(&rh, &cell3));
    gate_ok = false;
    assert(charm_radio_hysteresis_tick(&rh, false, 1134000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.rf_quiesced && rh.gate_quiesced && !charm_radio_has_connectivity(&rh, &cell3));
    /* Stays quiesced while veto holds, recovers cleanly via AT+CFUN=1 when veto clears. */
    assert(charm_radio_hysteresis_tick(&rh, false, 1135000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.rf_quiesced && rh.gate_quiesced);
    gate_ok = true;
    assert(charm_radio_hysteresis_tick(&rh, false, 1136000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(!cell3.rf_quiesced && !rh.gate_quiesced && !charm_radio_has_connectivity(&rh, &cell3));
    /* Explicit GNSS cold-switch quiesce (gate_quiesced == false) stays untouched by radio tick. */
    assert(charm_cellular_set_rf_quiesced(&cell3, true) == ESP_OK);
    assert(cell3.rf_quiesced && !rh.gate_quiesced && !charm_radio_has_connectivity(&rh, &cell3));
    assert(charm_radio_hysteresis_tick(&rh, false, 1137000, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.rf_quiesced && !rh.gate_quiesced);
    assert(charm_cellular_set_rf_quiesced(&cell3, false) == ESP_OK);
    assert(!cell3.rf_quiesced && !charm_radio_has_connectivity(&rh, &cell3));
    cell3.state = CHARM_MODEM_STATE_PPP_UP;
    charm_radio_set_ppp_connected(&rh, true);
    assert(charm_radio_has_connectivity(&rh, &cell3));
    (void)charm_cellular_power_off(&cell3);
    charm_cellular_set_tx_gate(&cell3, NULL, NULL);

    /* 5. R1 P1-1 regression: live PPP uplink duty tracking MUST count only real PPP uplink writes
     * (never idle REGISTERED / zero-byte PPP_UP), while 16 s of continuous uplink TX trips 27% > 25%. */
    charm_radio_hysteresis_init(&rh);
    test_duty_gate_ctx_t dg = {.cell = &cell3, .duty = {0}, .now_ms = 2000000, .last_duty_pct = 0u};
    charm_cellular_set_tx_gate(&cell3, test_duty_tx_gate_cb, &dg);
    assert(charm_radio_hysteresis_tick(&rh, false, 2000000, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    dg.now_ms = 2120000;
    assert(charm_radio_hysteresis_tick(&rh, false, dg.now_ms, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell3.state == CHARM_MODEM_STATE_PPP_UP);
    assert(charm_cellular_is_rf_tx_active(&cell3)); /* U31 cold-switch predicate stays true */

    /* 60 s of zero-byte PPP_UP idle must remain at 0% duty and NEVER drop the session. */
    for (int s = 0; s < 60; s++) {
        dg.now_ms = 2120000 + (int64_t)s * 1000;
        assert(!charm_cellular_is_uplink_tx_active(&cell3, dg.now_ms));
        assert(charm_radio_hysteresis_tick(&rh, false, dg.now_ms, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
        assert(cell3.state == CHARM_MODEM_STATE_PPP_UP && dg.last_duty_pct == 0u);
    }
    /* 60 s of idle REGISTERED DRX must also remain at 0% duty and never flap AT+CFUN=4. */
    cell3.state = CHARM_MODEM_STATE_REGISTERED;
    for (int s = 0; s < 60; s++) {
        dg.now_ms = 2200000 + (int64_t)s * 1000;
        charm_cellular_note_uplink_tx(&cell3, dg.now_ms); /* ignored outside PPP_UP */
        assert(!charm_cellular_is_uplink_tx_active(&cell3, dg.now_ms));
        assert(charm_radio_hysteresis_tick(&rh, false, dg.now_ms, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
        assert(!cell3.rf_quiesced && dg.last_duty_pct == 0u);
    }
    /* Active PPP_UP (P2-2 strict <= 15 s / 60 s): 14 s -> 24% (allowed), 15th s -> 25% (veto + teardown, no 16th s). */
    cell3.state = CHARM_MODEM_STATE_PPP_UP;
    for (int s = 0; s < 14; s++) {
        dg.now_ms = 2300000 + (int64_t)s * 1000 + 200;
        charm_cellular_note_uplink_tx(&cell3, dg.now_ms);
        assert(charm_cellular_is_uplink_tx_active(&cell3, dg.now_ms));
        assert(charm_radio_hysteresis_tick(&rh, false, dg.now_ms, &cell3) == CHARM_RADIO_CELLULAR_ACTIVE);
        assert(cell3.state == CHARM_MODEM_STATE_PPP_UP);
    }
    assert(dg.last_duty_pct == 24u);
    dg.now_ms = 2314200;
    charm_cellular_note_uplink_tx(&cell3, dg.now_ms);
    assert(charm_radio_hysteresis_tick(&rh, false, dg.now_ms, &cell3) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(dg.last_duty_pct == 25u);
    assert(cell3.state == CHARM_MODEM_STATE_OFF && !cell3.has_uplink_tx);
    charm_cellular_set_tx_gate(&cell3, NULL, NULL);

    /* 6. F3 regression: sub-200 ms second-boundary uplink TX accounting (zero miss & zero double-count). */
    assert(charm_cellular_connect_at(&cell3, true) == ESP_OK);
    assert(cell3.state == CHARM_MODEM_STATE_PPP_UP);

    /* 6a. charm_cellular_is_uplink_tx_active() uses monotonic elapsed < 1000 ms, not same-second equality. */
    charm_cellular_note_uplink_tx(&cell3, 3000900); /* 100 ms before second 3001 boundary */
    assert(charm_cellular_is_uplink_tx_active(&cell3, 3000900));
    assert(charm_cellular_is_uplink_tx_active(&cell3, 3001050)); /* +150 ms across second boundary: MUST be true */
    assert(charm_cellular_is_uplink_tx_active(&cell3, 3001899)); /* +999 ms: still active */
    assert(!charm_cellular_is_uplink_tx_active(&cell3, 3001900)); /* +1000 ms: expired */
    assert(!charm_cellular_is_uplink_tx_active(&cell3, 3000899)); /* clock < last_ms: false */
    (void)charm_cellular_drain_uplink_tx_mask(&cell3, 3001900);

    /* 6b. Exact bucket draining: single TX at t=3100.900s polled at 3100.950s AND 3101.150s counts 1s, not 2s. */
    charm_lte_duty_t bduty = {0};
    charm_power_lte_duty_boot(&bduty, false, 3100000);
    charm_cellular_note_uplink_tx(&cell3, 3100900);
    uint64_t m0 = charm_cellular_drain_uplink_tx_mask(&cell3, 3100950);
    assert(m0 == UINT64_C(1));
    assert(charm_power_lte_duty_merge_mask(&bduty, 3100950, m0) == 2u); /* 1/60 -> ceil 2% */
    uint64_t m1 = charm_cellular_drain_uplink_tx_mask(&cell3, 3101150);
    assert(m1 == 0u);
    assert(charm_power_lte_duty_merge_mask(&bduty, 3101150, m1) == 2u); /* still 1/60 -> zero double-count */

    /* 6c. Adversarial sub-200 ms boundary pattern: 16 TXes at .900s polled at next second .050s (+150 ms).
     * Old (now_ms/1000 == last_ms/1000) reported 0%; exact bucket draining catches all 16 and blocks at 27%. */
    charm_power_lte_duty_boot(&bduty, false, 3200000);
    for (int s = 0; s < 15; s++) {
        int64_t tx_ms = 3200900 + (int64_t)s * 1000;
        int64_t poll_ms = 3201050 + (int64_t)s * 1000;
        charm_cellular_note_uplink_tx(&cell3, tx_ms);
        uint64_t mask = charm_cellular_drain_uplink_tx_mask(&cell3, poll_ms);
        assert(mask == (UINT64_C(1) << 1)); /* exact bucket for previous second (tx_sec = poll_sec - 1) */
        uint8_t pct = charm_power_lte_duty_merge_mask(&bduty, poll_ms, mask);
        if (s == 14) {
            assert(pct == 25u); /* 15/60 s == 25% -> allowed */
        }
    }
    charm_cellular_note_uplink_tx(&cell3, 3215900);
    uint64_t mask16 = charm_cellular_drain_uplink_tx_mask(&cell3, 3216050);
    assert(charm_power_lte_duty_merge_mask(&bduty, 3216050, mask16) == 27u); /* 16/60 s == 27% -> blocked */

    /* 6d. Multi-second polling stall preserves all intermediate TX buckets. */
    charm_power_lte_duty_boot(&bduty, false, 3400000);
    charm_cellular_note_uplink_tx(&cell3, 3400900);
    charm_cellular_note_uplink_tx(&cell3, 3401900);
    charm_cellular_note_uplink_tx(&cell3, 3402900);
    uint64_t stall_mask = charm_cellular_drain_uplink_tx_mask(&cell3, 3404050);
    assert(stall_mask == ((UINT64_C(1) << 4) | (UINT64_C(1) << 3) | (UINT64_C(1) << 2)));
    assert(charm_power_lte_duty_merge_mask(&bduty, 3404050, stall_mask) == 5u); /* (3*100+59)/60 == 5% */

    assert(charm_cellular_power_off(&cell3) == ESP_OK);
    assert(cell3.uplink_pending_mask_60s == 0u && !cell3.has_uplink_tx);
}

/* --- Display DO0180FMST08 (SH8601+FT3168 V1 / CO5300+CST820 V2) 368x448 Helpers & Rail Tests --- */
static void test_display(charm_exp_t *exp)
{
    assert(CHARM_OLED_H_RES == 368 && CHARM_OLED_V_RES == 448);
    assert(CHARM_OLED_DRAW_BUF_LINES == 112u && (CHARM_OLED_V_RES % CHARM_OLED_DRAW_BUF_LINES) == 0);
    assert(CHARM_EXP_LCD_TE == (1u << 10));
    assert(strcmp(CHARM_BATTERY_CELL_MODEL, "LP402535-PCM") == 0);
    assert(CHARM_BATTERY_NOMINAL_MAH == 320u && CHARM_BATTERY_MIN_MAH == 300u && CHARM_BATTERY_MAX_MAH == 320u);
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

/* --- DVP OV5640-FF (5MP) Camera Mock --- */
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
    assert(!pca->cam_pwdn_high_while_unpowered); /* P3: never drive 3.17 V CAM_PWDN before CAM_PWR_EN */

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

static void test_sdcard_queue(void)
{
    const char *tmp_root = getenv("TMPDIR");
    if (!tmp_root || tmp_root[0] == '\0') {
        tmp_root = "/tmp";
    }
    char tmpl[256];
    int n = snprintf(tmpl, sizeof(tmpl), "%s/charm_q_test_XXXXXX", tmp_root);
    assert(n > 0 && (size_t)n < sizeof(tmpl));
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

typedef struct {
    char tx_buf[256];
    size_t tx_len;
    uint8_t rx_buf[512];
    size_t rx_len;
    size_t rx_pos;
    uint32_t baud;
    bool pins_sleeping;
    int sleep_true_calls;
    int sleep_false_calls;
    uint32_t delay_total_ms;
    bool fail_write;
} mock_gnss_t;

static esp_err_t mock_gnss_write(void *ctx, const uint8_t *data, size_t len)
{
    mock_gnss_t *m = (mock_gnss_t *)ctx;
    if (m->fail_write) {
        return ESP_FAIL;
    }
    if (m->tx_len + len < sizeof(m->tx_buf)) {
        memcpy(m->tx_buf + m->tx_len, data, len);
        m->tx_len += len;
        m->tx_buf[m->tx_len] = '\0';
    }
    return ESP_OK;
}

static int mock_gnss_read(void *ctx, uint8_t *out, size_t cap, uint32_t timeout_ms)
{
    (void)timeout_ms;
    mock_gnss_t *m = (mock_gnss_t *)ctx;
    size_t avail = (m->rx_pos < m->rx_len) ? (m->rx_len - m->rx_pos) : 0u;
    size_t n = (avail < cap) ? avail : cap;
    if (n > 0u) {
        memcpy(out, m->rx_buf + m->rx_pos, n);
        m->rx_pos += n;
    }
    return (int)n;
}

static esp_err_t mock_gnss_set_baud(void *ctx, uint32_t baud)
{
    mock_gnss_t *m = (mock_gnss_t *)ctx;
    m->baud = baud;
    return ESP_OK;
}

static void mock_gnss_pins_sleep(void *ctx, bool sleep_mode)
{
    mock_gnss_t *m = (mock_gnss_t *)ctx;
    m->pins_sleeping = sleep_mode;
    if (sleep_mode) {
        m->sleep_true_calls++;
    } else {
        m->sleep_false_calls++;
    }
}

static void mock_gnss_delay(void *ctx, uint32_t ms)
{
    mock_gnss_t *m = (mock_gnss_t *)ctx;
    m->delay_total_ms += ms;
}

static void append_nmea_csum(char *dst, size_t cap, const char *body)
{
    size_t n = charm_gnss_format_casic(dst, cap, body);
    assert(n > 0u);
}

static esp_err_t test_pre_lte_yield_rf(void *ctx)
{
    charm_gnss_t *gnss = (charm_gnss_t *)ctx;
    esp_err_t err = charm_gnss_set_rf_switch(gnss, false);
    assert(err == ESP_OK);
    return err;
}

static void test_gnss(sub_pca_t *pca, charm_exp_t *exp, charm_exp_t *exp2)
{
    /* 1. CASIC command formatter & NMEA checksum validator */
    char casic[32] = {0};
    assert(charm_gnss_format_casic(casic, sizeof(casic), "PCAS04,7") > 0u);
    assert(strcmp(casic, "$PCAS04,7*1E\r\n") == 0);
    assert(charm_gnss_format_casic(casic, sizeof(casic), "PCAS01,5") > 0u);
    assert(strcmp(casic, "$PCAS01,5*19\r\n") == 0);

    assert(charm_gnss_nmea_checksum_ok("$PCAS04,7*1E"));
    assert(!charm_gnss_nmea_checksum_ok("$PCAS04,7*1F"));
    assert(!charm_gnss_nmea_checksum_ok("$PCAS04,7"));
    assert(!charm_gnss_nmea_checksum_ok("PCAS04,7*1E"));

    /* 2. Init puts UART2 pins Hi-Z immediately (P1 #1: no boot back-power into AT6558R) */
    mock_gnss_t mg = {0};
    charm_gnss_transport_t tr = {
        .write_bytes = mock_gnss_write,
        .read_bytes = mock_gnss_read,
        .set_baud = mock_gnss_set_baud,
        .set_pins_sleep = mock_gnss_pins_sleep,
        .delay_ms = mock_gnss_delay,
        .ctx = &mg,
    };
    charm_gnss_t gnss;
    assert(charm_gnss_init(&gnss, exp, exp2, &tr) == ESP_OK);
    assert(gnss.state == CHARM_GNSS_STATE_OFF && !gnss.powered);
    assert(mg.pins_sleeping && mg.sleep_true_calls == 1);

    /* P2-2: if U15 GNSS_PWR_EN write fails after pulling U26 P0.3 GNSS_RST_N LOW,
     * rollback MUST release GNSS_RST_N back to Hi-Z input (0 uA leak across U29 nRST PU). */
    pca->fail_exp1_writes = true;
    assert(charm_gnss_power_on(&gnss, 7u, CHARM_GNSS_BAUD_FAST) == ESP_ERR_TIMEOUT);
    assert((charm_exp_get_output_mask(exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((pca->regs2[PCA9535_REG_CONFIG0] & CHARM_EXP2_GNSS_RST_N) != 0u);
    pca->fail_exp1_writes = false;

    assert(charm_gnss_power_on(&gnss, 7u, CHARM_GNSS_BAUD_FAST) == ESP_OK);
    assert(gnss.powered && gnss.rf_gnss_active && gnss.state == CHARM_GNSS_STATE_ACQUIRING);
    assert(gnss.baud == CHARM_GNSS_BAUD_FAST && mg.baud == CHARM_GNSS_BAUD_FAST);
    assert(!mg.pins_sleeping && mg.sleep_false_calls == 1);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_GNSS_PWR_EN) != 0u);
    /* Rev A.1 open-drain GNSS_RST_N (U26 P0.3, R67 DNP): released to Hi-Z input, never latched push-pull HIGH. */
    assert((charm_exp_get_output_mask(exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) != 0u);
    assert(strstr(mg.tx_buf, "$PCAS04,7*1E\r\n") != NULL);
    assert(strstr(mg.tx_buf, "$PCAS01,5*19\r\n") != NULL);

    /* P1 #2 + Krypton cold-switch interlock: pre-LTE clears RF_SW_GNSS, blocks direct RF_SW_GNSS=1
     * while LTE PA is active, allows RF2 once AT+CFUN=4 quiesces LTE PA, and restores after LTE off. */
    mock_modem_t mm_rf = {0};
    charm_modem_transport_t tr_rf = {
        .send_at = mock_modem_send_at,
        .set_pwrkey = mock_modem_pwrkey,
        .delay_ms = mock_modem_delay,
        .ctx = &mm_rf,
    };
    charm_cellular_t cell_rf;
    assert(charm_cellular_init(&cell_rf, exp, charm_modem_profile_cat1_bis(), &tr_rf, "iot.1nce.net") == ESP_OK);
    charm_cellular_set_pre_power_on_hook(&cell_rf, test_pre_lte_yield_rf, &gnss);
    assert(charm_cellular_power_on(&cell_rf) == ESP_OK);
    assert(gnss.powered && !gnss.rf_gnss_active);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) == 0u);
    assert(charm_gnss_sync_rf_switch(&gnss, charm_cellular_is_rf_tx_active(&cell_rf)) == ESP_OK && !gnss.rf_gnss_active);
    assert(charm_gnss_set_rf_switch(&gnss, true) == ESP_ERR_INVALID_STATE && !gnss.rf_gnss_active);
    assert(charm_cellular_set_rf_quiesced(&cell_rf, true) == ESP_OK);
    assert(charm_gnss_sync_rf_switch(&gnss, charm_cellular_is_rf_tx_active(&cell_rf)) == ESP_OK && gnss.rf_gnss_active);
    assert(charm_gnss_sync_rf_switch(&gnss, true) == ESP_OK && !gnss.rf_gnss_active);
    assert(charm_cellular_power_off(&cell_rf) == ESP_OK);
    assert(charm_gnss_sync_rf_switch(&gnss, false) == ESP_OK && gnss.rf_gnss_active);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) != 0u);

    /* Krypton P1: $PCAS01 115200->9600 auto-fallback after 10 empty polls before first valid frame */
    for (int i = 0; i < 10; i++) {
        assert(charm_gnss_poll(&gnss, 0u, 500 + i * 10) == ESP_OK);
    }
    assert(gnss.baud == 9600u && mg.baud == 9600u);

    /* 3. Bad checksum + overlong garbage line + malformed P2 tokens must NOT corrupt fix state */
    const char *bad_line = "$GNRMC,123519,A,3725.3188,N,12205.0436,W,0.5,90.0,081226,,,A*00\r\n";
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)bad_line, strlen(bad_line), 1000) == 0u);
    assert(gnss.fix.sentences_bad_csum == 1u && !gnss.fix.valid);

    char long_junk[160];
    long_junk[0] = '$';
    memset(long_junk + 1, 'X', 150);
    long_junk[151] = '\n';
    long_junk[152] = '\0';
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)long_junk, strlen(long_junk), 1100) == 0u);

    char bad_hemi[128], bad_qual[128], bad_sats[128], bad_type[128];
    append_nmea_csum(bad_hemi, sizeof(bad_hemi), "GNGGA,162500.00,3725.3188,North,12205.0436,W,1,11,0.85,42.5,M,-30.0,M,,");
    append_nmea_csum(bad_qual, sizeof(bad_qual), "GNGGA,162500.00,3725.3188,N,12205.0436,W,1x,11,0.85,42.5,M,-30.0,M,,");
    append_nmea_csum(bad_sats, sizeof(bad_sats), "GNGGA,162500.00,3725.3188,N,12205.0436,W,1,11x,0.85,42.5,M,-30.0,M,,");
    append_nmea_csum(bad_type, sizeof(bad_type), "GNRMCX,162500.00,A,3725.3188,N,12205.0436,W,1.25,180.5,081226,,,A");
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)bad_hemi, strlen(bad_hemi), 1150) == 1u);
    assert(!gnss.fix.valid);
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)bad_qual, strlen(bad_qual), 1160) == 1u);
    assert(!gnss.fix.valid && gnss.fix.fix_quality == 0u);
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)bad_sats, strlen(bad_sats), 1170) == 1u);
    assert(!gnss.fix.valid && gnss.fix.sats_used == 0u);
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)bad_type, strlen(bad_type), 1180) == 1u);
    assert(!gnss.fix.valid);

    /* 4. Valid split-chunk NMEA RMC + GGA -> FIX_VALID with exact coords/sats/alt/hdop */
    char rmc[128], gga[128];
    append_nmea_csum(rmc, sizeof(rmc), "GNRMC,162500.00,A,3725.3188,N,12205.0436,W,1.25,180.5,081226,,,A");
    append_nmea_csum(gga, sizeof(gga), "GNGGA,162500.00,3725.3188,N,12205.0436,W,1,11,0.85,42.5,M,-30.0,M,,");

    size_t rmc_len = strlen(rmc);
    size_t gga_len = strlen(gga);
    assert(rmc_len + gga_len < sizeof(mg.rx_buf));
    memcpy(mg.rx_buf, rmc, rmc_len);
    memcpy(mg.rx_buf + rmc_len, gga, gga_len);
    mg.rx_len = rmc_len + gga_len;
    mg.rx_pos = 0u;

    assert(charm_gnss_poll(&gnss, 0u, 2000) == ESP_OK);
    assert(gnss.state == CHARM_GNSS_STATE_FIX_VALID && gnss.fix.valid);
    assert(gnss.fix.sentences_ok == 6u && gnss.fix.sentences_bad_csum == 1u);
    assert(gnss.fix.fix_quality == 1u && gnss.fix.sats_used == 11u);
    assert(fabs(gnss.fix.lat_deg - 37.42198) < 1e-4);
    assert(fabs(gnss.fix.lon_deg - (-122.08406)) < 1e-4);
    assert(fabs((double)gnss.fix.alt_m - 42.5) < 0.01);
    assert(fabs((double)gnss.fix.hdop - 0.85) < 0.01);
    assert(gnss.fix.last_fix_ms == 2000);

    /* 5. Southern/Eastern hemisphere signs + loss-of-fix transition */
    char rmc_se[128], gga_nofix[128];
    append_nmea_csum(rmc_se, sizeof(rmc_se), "GPRMC,162600.00,A,3352.0800,S,15112.5580,E,0.0,0.0,081226,,,A");
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)rmc_se, strlen(rmc_se), 3000) == 1u);
    assert(gnss.fix.valid && gnss.fix.lat_deg < -33.86 && gnss.fix.lon_deg > 151.20);

    append_nmea_csum(gga_nofix, sizeof(gga_nofix), "GNGGA,162605.00,,,,,0,00,99.9,,M,,M,,");
    assert(charm_gnss_feed_bytes(&gnss, (const uint8_t *)gga_nofix, strlen(gga_nofix), 4000) == 1u);
    assert(!gnss.fix.valid && gnss.state == CHARM_GNSS_STATE_ACQUIRING);

    /* 6. 1PPS input read on U15 P1.1 (bit 1 of INPUT1) */
    bool pps = true;
    pca->regs[PCA9535_REG_INPUT1] = 0x00u;
    assert(charm_gnss_read_1pps(&gnss, &pps) == ESP_OK && !pps);
    pca->regs[PCA9535_REG_INPUT1] = 0x02u; /* P1.1 = bit 9 -> bit 1 of INPUT1 */
    assert(charm_gnss_read_1pps(&gnss, &pps) == ESP_OK && pps);

    /* 7. Power-off puts pins to sleep and drops +3V3_GNSS, RST_N, & RF_SW_GNSS LOW */
    assert(charm_gnss_power_off(&gnss) == ESP_OK);
    assert(!gnss.powered && !gnss.rf_gnss_active && gnss.state == CHARM_GNSS_STATE_OFF);
    assert(mg.pins_sleeping && mg.sleep_true_calls == 2);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_GNSS_PWR_EN) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) == 0u);
    assert(charm_gnss_sync_rf_switch(&gnss, false) == ESP_OK && !gnss.rf_gnss_active);

    /* 8. Power-on rollback when UART write fails: +3V3_GNSS, RST_N, RF_SW_GNSS, and UART pins must roll back */
    mg.fail_write = true;
    assert(charm_gnss_power_on(&gnss, 7u, CHARM_GNSS_BAUD_FAST) == ESP_FAIL);
    assert(!gnss.powered && !gnss.rf_gnss_active && gnss.state == CHARM_GNSS_STATE_ERROR);
    assert(mg.pins_sleeping);
    assert((charm_exp_get_output_shadow(exp) & CHARM_EXP_GNSS_PWR_EN) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_GNSS_RST_N) == 0u);
    assert((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) == 0u);
    charm_gnss_deinit(&gnss);
}

/* End-to-end host regression test for production charm_board_radio_ctrl_* wiring in charm_board_muse.c:
 * proves periodic tick drives charm_radio_hysteresis_tick() + charm_cellular_connect_at(), leaf locks
 * stay balanced/non-nested, live F3 ms buckets + RTC_NOINIT backup enforce strict 14,999/15,000 ms,
 * loaded-vs-OCV VCELL gate works under active TX, and brown-out cooldown blocks immediate LTE re-hammer. */
typedef struct {
    uint16_t vcell_mv;
    int16_t temp_c_x10;
    int64_t rtc_now_ms;
    int radio_lock_depth;
    int duty_lock_depth;
    int radio_lock_calls;
    int duty_lock_calls;
    bool nested_lock_violation;
} prod_ctrl_env_t;

static int64_t prod_ctrl_rtc_now_ms(void *ctx)
{
    return ((prod_ctrl_env_t *)ctx)->rtc_now_ms;
}

static void prod_ctrl_radio_lock(void *ctx)
{
    prod_ctrl_env_t *e = (prod_ctrl_env_t *)ctx;
    if (e->radio_lock_depth != 0 || e->duty_lock_depth != 0) {
        e->nested_lock_violation = true;
    }
    e->radio_lock_depth++;
    e->radio_lock_calls++;
}

static void prod_ctrl_radio_unlock(void *ctx)
{
    prod_ctrl_env_t *e = (prod_ctrl_env_t *)ctx;
    assert(e->radio_lock_depth == 1);
    e->radio_lock_depth--;
}

static void prod_ctrl_duty_lock(void *ctx)
{
    prod_ctrl_env_t *e = (prod_ctrl_env_t *)ctx;
    if (e->duty_lock_depth != 0 || e->radio_lock_depth != 0) {
        e->nested_lock_violation = true;
    }
    e->duty_lock_depth++;
    e->duty_lock_calls++;
}

static void prod_ctrl_duty_unlock(void *ctx)
{
    prod_ctrl_env_t *e = (prod_ctrl_env_t *)ctx;
    assert(e->duty_lock_depth == 1);
    e->duty_lock_depth--;
}

static esp_err_t prod_ctrl_i2c_write(void *ctx, uint8_t addr7, const uint8_t *tx, size_t len)
{
    (void)ctx;
    (void)addr7;
    (void)tx;
    (void)len;
    return ESP_OK;
}

static esp_err_t prod_ctrl_i2c_write_read(void *ctx, uint8_t addr7,
                                          const uint8_t *tx, size_t tx_len,
                                          uint8_t *rx, size_t rx_len)
{
    prod_ctrl_env_t *e = (prod_ctrl_env_t *)ctx;
    if (addr7 == CHARM_I2C_ADDR_MAX17048 && tx_len == 1 && tx[0] == 0x02u && rx_len >= 4) {
        /* MAX17048 VCELL: raw = (vcell_mv * 12800) / 1000 = vcell_mv * 64 / 5 (78.125 uV/LSB). */
        uint32_t raw = ((uint32_t)e->vcell_mv * 64u + 2u) / 5u;
        if (raw > 0xFFFFu) {
            raw = 0xFFFFu;
        }
        rx[0] = (uint8_t)(raw >> 8);
        rx[1] = (uint8_t)(raw & 0xFFu);
        rx[2] = 80u;
        rx[3] = 0u;
        return ESP_OK;
    }
    if (addr7 == CHARM_I2C_ADDR_BMI270 && tx_len == 1 && tx[0] == 0x22u && rx_len >= 2) {
        /* BMI270 temp: raw = (temp_c_x10 - 230) * 512 / 10. */
        int32_t raw = ((int32_t)e->temp_c_x10 - 230) * 512 / 10;
        uint16_t u = (uint16_t)(int16_t)raw;
        rx[0] = (uint8_t)(u & 0xFFu);
        rx[1] = (uint8_t)(u >> 8);
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

typedef struct {
    charm_cellular_t *cell;
    int calls;
    bool rf_active_in_hook;
} rf_hook_obs_t;

static esp_err_t observe_pre_power_on_hook(void *ctx)
{
    rf_hook_obs_t *o = (rf_hook_obs_t *)ctx;
    o->calls++;
    o->rf_active_in_hook = charm_cellular_is_rf_tx_active(o->cell);
    return ESP_OK;
}

static void test_production_radio_ctrl_e2e(charm_exp_t *exp)
{
    prod_ctrl_env_t env = {
        .vcell_mv = 3950u,
        .temp_c_x10 = 230,
        .rtc_now_ms = 50000,
    };
    charm_i2c_ops_t sensor_i2c = {
        .write = prod_ctrl_i2c_write,
        .write_read = prod_ctrl_i2c_write_read,
        .ctx = &env,
    };
    mock_modem_t mm = {0};
    charm_modem_transport_t tr = {
        .send_at = mock_modem_send_at,
        .set_pwrkey = mock_modem_pwrkey,
        .delay_ms = mock_modem_delay,
        .ctx = &mm,
    };
    charm_cellular_t cell;
    assert(charm_cellular_init(&cell, exp, charm_modem_profile_cat1_bis(), &tr, "iot.1nce.net") == ESP_OK);
    charm_radio_hysteresis_t radio;
    charm_radio_hysteresis_init(&radio);
    charm_audio_t audio = {0};
    audio.initialized = true;
    audio.amp_enabled = false;

    charm_lte_duty_t rtc_duty;
    charm_lte_duty_t noinit_duty;
    memset(&rtc_duty, 0xCC, sizeof(rtc_duty));
    memset(&noinit_duty, 0x33, sizeof(noinit_duty));
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_COLD_OR_POR, env.rtc_now_ms);

    charm_board_radio_ctrl_t ctrl;
    charm_board_radio_ctrl_init(&ctrl, &radio, &cell, &rtc_duty, &noinit_duty,
                                &sensor_i2c, &audio,
                                prod_ctrl_rtc_now_ms, &env,
                                prod_ctrl_radio_lock, prod_ctrl_radio_unlock, &env,
                                prod_ctrl_duty_lock, prod_ctrl_duty_unlock, &env);

    /* 1. Cold-boot cooldown (30 s) blocks LTE during first 30 s; clears at +30 s. */
    assert(!charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    env.rtc_now_ms = 50000 + (int64_t)CHARM_LTE_COLD_BOOT_COOLDOWN_MS;
    assert(charm_board_radio_ctrl_lte_tx_allowed(&ctrl));

    /* 2. Production tick drives 120 s Wi-Fi outage -> charm_cellular_connect_at() -> PPP_UP! */
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 80000) == CHARM_RADIO_WIFI_ONLY);
    assert(charm_board_radio_ctrl_wifi_connected(&ctrl));
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 81000) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(!charm_board_radio_ctrl_wifi_connected(&ctrl));
    env.rtc_now_ms = 201000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 201000) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);
    assert(has_cmd(&mm, "AT+QSIMDET=1,0"));
    assert(has_cmd(&mm, "AT+CGDCONT=1,\"IP\",\"iot.1nce.net\""));
    assert(has_cmd(&mm, "ATD*99#"));

    /* 3. Loaded-VCELL vs OCV gate via production controller: at 3400 mV warm, idle is blocked (<3550 mV),
     * while active TX burst is allowed (>=3200 mV loaded sustain floor). */
    assert(charm_cellular_estimate_rf_tx_ms(0u) == 0u);
    assert(charm_cellular_estimate_rf_tx_ms(64u) >= CHARM_LTE_RF_TX_MIN_TAIL_MS);
    env.vcell_mv = 3400u;
    assert(!charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    charm_cellular_note_uplink_tx_duration(&cell, 201000, 150u); /* flush hook syncs RTC + NOINIT */
    env.rtc_now_ms = 201100;
    assert(charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    env.vcell_mv = 3950u;

    /* 4. Exact sub-200 ms F3 duty throttling through production flush hook + tick:
     * 150 ms already recorded; add 98 x 150 ms (= 14,700 ms) + 149 ms = 14,999 ms (allowed),
     * then +1 ms = 15,000 ms (blocked -> production tick tears down active PPP_UP!). */
    for (int i = 0; i < 98; i++) {
        int64_t t = 202000 + (int64_t)i * 400;
        env.rtc_now_ms = t + 150;
        charm_cellular_note_uplink_tx_duration(&cell, t, 150u);
    }
    env.rtc_now_ms = 242149;
    charm_cellular_note_uplink_tx_duration(&cell, 242000, 149u);
    assert(charm_board_radio_ctrl_sample_duty_ms(&ctrl) == 14999u);
    assert(charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 242149) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);

    /* +1 ms hits exact 15,000 ms -> strictly blocked and torn down by production tick! */
    env.rtc_now_ms = 242201;
    charm_cellular_note_uplink_tx_duration(&cell, 242200, 1u);
    assert(charm_board_radio_ctrl_sample_duty_ms(&ctrl) == 15000u);
    assert(!charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 242201) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(cell.state == CHARM_MODEM_STATE_OFF);

    /* 5. Brown-out reset wipes RTC_DATA_ATTR while RTC_NOINIT_ATTR survives: production controller
     * must hold off LTE TX for the full 60 s brown-out cooldown even after duty buckets expire. */
    memset(&rtc_duty, 0x00, sizeof(rtc_duty));
    env.rtc_now_ms = 243000;
    charm_power_lte_duty_boot_ex(&rtc_duty, &noinit_duty, CHARM_BOOT_BROWNOUT, env.rtc_now_ms);
    assert(charm_board_radio_ctrl_sample_duty_ms(&ctrl) == 15000u);
    assert(!charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    env.rtc_now_ms = 302999; /* 59.999 s after brown-out: buckets aged out, cooldown STILL blocks! */
    assert(!charm_board_radio_ctrl_lte_tx_allowed(&ctrl));
    env.rtc_now_ms = 303000; /* 60.000 s after brown-out: cooldown clears -> LTE re-allowed */
    assert(charm_board_radio_ctrl_lte_tx_allowed(&ctrl));

    /* 6. Wi-Fi recovery (300 s stable) through production tick powers off modem cleanly,
     * AND active uplink TX during <300 s WIFI_RECOVERING enforces immediate veto (R1 P2). */
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 303000) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 304000) == CHARM_RADIO_WIFI_RECOVERING);
    /* Idle PPP during <300 s Wi-Fi recovery preserves flap holdover. */
    env.rtc_now_ms = 310000;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 310000) == CHARM_RADIO_WIFI_RECOVERING);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);
    /* Active uplink TX while Wi-Fi is UP immediately triggers Wi-Fi/LTE mutex veto -> modem OFF. */
    charm_cellular_note_uplink_tx_duration(&cell, 310500, 150u);
    env.rtc_now_ms = 310550;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 310550) == CHARM_RADIO_WIFI_ONLY);
    assert(cell.state == CHARM_MODEM_STATE_OFF);

    /* Re-verify standard 300 s idle recovery teardown as well. */
    env.rtc_now_ms = 400000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 400000) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    env.rtc_now_ms = 520000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 520000) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 521000) == CHARM_RADIO_WIFI_RECOVERING);
    env.rtc_now_ms = 821000;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 821000) == CHARM_RADIO_WIFI_ONLY);
    assert(cell.state == CHARM_MODEM_STATE_OFF);

    /* 7. R1 P1 cold-switch ordering regression: charm_cellular_is_rf_tx_active() MUST already be true
     * inside pre_power_on() (both power_on and AT+CFUN=1 resume) AND inside AT+CFUN=1 (incl. on timeout),
     * while AT+CFUN=4 keeps is_rf_tx_active() true during AT+CFUN=4 and clears only after 25 ms settle. */
    mock_modem_t mm_cs = {0};
    charm_modem_transport_t tr_cs = {
        .send_at = mock_modem_send_at,
        .set_pwrkey = mock_modem_pwrkey,
        .delay_ms = mock_modem_delay,
        .ctx = &mm_cs,
    };
    charm_cellular_t cell_cs;
    assert(charm_cellular_init(&cell_cs, exp, charm_modem_profile_cat1_bis(), &tr_cs, "iot.1nce.net") == ESP_OK);
    mm_cs.observe_cell = &cell_cs;
    rf_hook_obs_t hook_obs = {.cell = &cell_cs};
    charm_cellular_set_pre_power_on_hook(&cell_cs, observe_pre_power_on_hook, &hook_obs);
    assert(charm_cellular_power_on(&cell_cs) == ESP_OK);
    assert(hook_obs.calls == 1 && hook_obs.rf_active_in_hook);
    assert(charm_cellular_set_rf_quiesced(&cell_cs, true) == ESP_OK);
    assert(mm_cs.cfun4_calls == 1 && mm_cs.rf_active_during_cfun4);
    assert(!charm_cellular_is_rf_tx_active(&cell_cs));
    hook_obs.rf_active_in_hook = false;
    assert(charm_cellular_set_rf_quiesced(&cell_cs, false) == ESP_OK);
    assert(hook_obs.calls == 2 && hook_obs.rf_active_in_hook);
    assert(mm_cs.cfun1_calls == 1 && mm_cs.rf_active_during_cfun1);
    assert(charm_cellular_is_rf_tx_active(&cell_cs));
    /* Fail-safe: AT+CFUN=1 timeout must STILL leave is_rf_tx_active() == true (never steal U31). */
    assert(charm_cellular_set_rf_quiesced(&cell_cs, true) == ESP_OK);
    assert(!charm_cellular_is_rf_tx_active(&cell_cs));
    mm_cs.fail_cfun1 = true;
    mm_cs.rf_active_during_cfun1 = false;
    assert(charm_cellular_set_rf_quiesced(&cell_cs, false) == ESP_ERR_TIMEOUT);
    assert(mm_cs.rf_active_during_cfun1 && charm_cellular_is_rf_tx_active(&cell_cs));
    assert(charm_cellular_power_off(&cell_cs) == ESP_OK);

    /* Verify leaf-lock discipline: both locks exercised, balanced, and NEVER nested. */
    assert(env.radio_lock_calls > 0 && env.duty_lock_calls > 0);
    assert(env.radio_lock_depth == 0 && env.duty_lock_depth == 0);
    assert(!env.nested_lock_violation);
}

/* Rev A.1d Astra P1-FW-2b, P1-FW-3, P1-FW-4, P1-FW-5 verbatim counterexample fixtures. */
typedef struct {
    size_t bytes_written;
    int write_calls;
} a1d_raw_tx_t;

static int a1d_raw_tx_sink(void *io_ctx, const void *buf, size_t len)
{
    (void)buf;
    a1d_raw_tx_t *io = (a1d_raw_tx_t *)io_ctx;
    io->write_calls++;
    io->bytes_written += len;
    return (int)len;
}

typedef struct {
    int i2c_calls;
    uint16_t vcell_mv;
    int16_t temp_c_x10;
    int64_t rtc_now_ms;
} a1d_sensor_env_t;

static int64_t a1d_rtc_now(void *ctx)
{
    return ((a1d_sensor_env_t *)ctx)->rtc_now_ms;
}

static esp_err_t a1d_sensor_write(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len)
{
    (void)addr;
    (void)tx;
    (void)tx_len;
    ((a1d_sensor_env_t *)ctx)->i2c_calls++;
    return ESP_OK;
}

static esp_err_t a1d_sensor_write_read(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len,
                                       uint8_t *rx, size_t rx_len)
{
    a1d_sensor_env_t *e = (a1d_sensor_env_t *)ctx;
    e->i2c_calls++;
    if (addr == CHARM_I2C_ADDR_MAX17048 && tx_len == 1u && tx[0] == 0x02u && rx_len >= 4u) {
        uint32_t raw = ((uint32_t)e->vcell_mv * 64u + 2u) / 5u;
        if (raw > 0xFFFFu) {
            raw = 0xFFFFu;
        }
        rx[0] = (uint8_t)(raw >> 8);
        rx[1] = (uint8_t)(raw & 0xFFu);
        rx[2] = 80u;
        rx[3] = 0u;
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_BMI270 && tx_len == 1u && tx[0] == 0x22u && rx_len == 2u) {
        int32_t raw = ((int32_t)(e->temp_c_x10 - 230) * 512) / 10;
        uint16_t u = (uint16_t)(int16_t)raw;
        rx[0] = (uint8_t)(u & 0xFFu);
        rx[1] = (uint8_t)(u >> 8);
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

typedef struct {
    int nack_pre_power_on;
    int pre_power_on_calls;
    bool fail_pwrkey;
    bool pwrkey_pulsed;
    bool dial_no_carrier;
    int dial_calls;
    int cfun1_calls;
    charm_gnss_t *gnss;
} a1d_modem_fault_t;

static esp_err_t a1d_fault_pre_power_on(void *ctx)
{
    a1d_modem_fault_t *f = (a1d_modem_fault_t *)ctx;
    f->pre_power_on_calls++;
    if (f->nack_pre_power_on > 0) {
        f->nack_pre_power_on--;
        return ESP_FAIL;
    }
    if (f->gnss && f->gnss->initialized) {
        return charm_gnss_sync_rf_switch(f->gnss, true);
    }
    return ESP_OK;
}

static esp_err_t a1d_fault_pwrkey(void *ctx, bool active)
{
    a1d_modem_fault_t *f = (a1d_modem_fault_t *)ctx;
    if (f->fail_pwrkey) {
        return ESP_FAIL;
    }
    if (active) {
        f->pwrkey_pulsed = true;
    }
    return ESP_OK;
}

static void a1d_fault_delay(void *ctx, uint32_t ms)
{
    (void)ctx;
    (void)ms;
}

static esp_err_t a1d_fault_send_at(void *ctx, const char *cmd, char *resp_buf,
                                   size_t resp_cap, uint32_t timeout_ms)
{
    (void)timeout_ms;
    a1d_modem_fault_t *f = (a1d_modem_fault_t *)ctx;
    if (strcmp(cmd, "AT+CFUN=1") == 0) {
        f->cfun1_calls++;
        snprintf(resp_buf, resp_cap, "OK\r\n");
    } else if (strcmp(cmd, "AT+CPIN?") == 0) {
        snprintf(resp_buf, resp_cap, "+CPIN: READY\r\nOK\r\n");
    } else if (strcmp(cmd, "AT+CEREG?") == 0) {
        snprintf(resp_buf, resp_cap, "+CEREG: 0,1\r\nOK\r\n");
    } else if (strcmp(cmd, "ATD*99#") == 0) {
        f->dial_calls++;
        if (f->dial_no_carrier) {
            snprintf(resp_buf, resp_cap, "ATD*99#\r\nNO CARRIER\r\n");
        } else {
            snprintf(resp_buf, resp_cap, "CONNECT 150000000\r\n");
        }
    } else {
        snprintf(resp_buf, resp_cap, "OK\r\n");
    }
    return ESP_OK;
}

typedef struct {
    int nack_rf_sw_writes;
    uint8_t pca1_regs[8];
    uint8_t pca2_regs[8];
} a1d_u31_bus_t;

static esp_err_t a1d_u31_write(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len)
{
    a1d_u31_bus_t *b = (a1d_u31_bus_t *)ctx;
    if (addr == CHARM_I2C_ADDR_PCA9535 && tx_len >= 2u && tx[0] < 8u) {
        for (size_t i = 1u; i < tx_len && (tx[0] + i - 1u) < 8u; i++) {
            b->pca1_regs[tx[0] + i - 1u] = tx[i];
        }
        return ESP_OK;
    }
    if (addr == CHARM_I2C_ADDR_PCA9535_2 && tx_len >= 2u && tx[0] < 8u) {
        /* Reject U31 RF_SW_GNSS (P0.4) clear attempts while nack_rf_sw_writes > 0. */
        if (tx[0] == PCA9535_REG_OUTPUT0 && b->nack_rf_sw_writes > 0 &&
            (tx[1] & (uint8_t)CHARM_EXP2_RF_SW_GNSS) == 0u) {
            b->nack_rf_sw_writes--;
            return ESP_FAIL;
        }
        for (size_t i = 1u; i < tx_len && (tx[0] + i - 1u) < 8u; i++) {
            b->pca2_regs[tx[0] + i - 1u] = tx[i];
        }
        return ESP_OK;
    }
    return ESP_OK;
}

static esp_err_t a1d_u31_write_read(void *ctx, uint8_t addr, const uint8_t *tx, size_t tx_len,
                                    uint8_t *rx, size_t rx_len)
{
    a1d_u31_bus_t *b = (a1d_u31_bus_t *)ctx;
    uint8_t *regs = (addr == CHARM_I2C_ADDR_PCA9535_2) ? b->pca2_regs : b->pca1_regs;
    if (tx_len == 1u && tx[0] < 8u) {
        for (size_t i = 0; i < rx_len; i++) {
            rx[i] = regs[(tx[0] + i) & 7u];
        }
        return ESP_OK;
    }
    return ESP_ERR_NOT_FOUND;
}

static void test_rev_a1d_p1_fw2_to_fw5(charm_exp_t *exp)
{
    /* === P1-FW-2b: Pre-TX PPP admission gate (zero UART bytes on veto, zero I2C in PPP TX) === */
    a1d_sensor_env_t senv = {
        .i2c_calls = 0,
        .vcell_mv = 4000u,
        .temp_c_x10 = 240,
        .rtc_now_ms = 100000,
    };
    charm_i2c_ops_t sensor_i2c = {
        .write = a1d_sensor_write,
        .write_read = a1d_sensor_write_read,
        .ctx = &senv,
    };
    mock_modem_t mm = {0};
    charm_modem_transport_t tr = {
        .send_at = mock_modem_send_at,
        .set_pwrkey = mock_modem_pwrkey,
        .delay_ms = mock_modem_delay,
        .ctx = &mm,
    };
    charm_cellular_t cell;
    assert(charm_cellular_init(&cell, exp, charm_modem_profile_default(), &tr, "hologram") == ESP_OK);
    charm_radio_hysteresis_t radio;
    charm_radio_hysteresis_init(&radio);
    charm_lte_duty_t duty = {0};
    charm_lte_duty_t duty_noinit = {0};
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    charm_board_radio_ctrl_t ctrl = {0};
    charm_board_radio_ctrl_init(&ctrl, &radio, &cell, &duty, &duty_noinit, &sensor_i2c, NULL,
                                a1d_rtc_now, &senv,
                                NULL, NULL, NULL,
                                NULL, NULL, NULL);

    /* Bring cellular to PPP_UP via production hysteresis tick (populates safety cache). */
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 0) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    senv.rtc_now_ms = 100000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 120000) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);

    /* Seed [100500, 115500) = 15,000 ms (exact Astra counterexample), refresh cache at RTC=160000.
     * Pre-TX PPP reservation MUST reject +1200B (400 ms) BEFORE supervisor tick even runs, with
     * ZERO UART bytes and ZERO I2C calls! */
    assert(charm_power_lte_duty_record_tx_ms(&duty, 100500, 15000u, 115500) == 15000u);
    ctrl.cached_safety_ms = 160000;
    ctrl.cached_safety_valid = true;
    uint8_t pkt1200[1200] = {0x7Eu};
    a1d_raw_tx_t io = {0};
    int i2c_before = senv.i2c_calls;
    assert(charm_cellular_ppp_tx(&cell, 160000, pkt1200, sizeof(pkt1200),
                                 a1d_raw_tx_sink, &io) == ESP_ERR_INVALID_STATE);
    assert(io.bytes_written == 0u && io.write_calls == 0);
    assert(senv.i2c_calls == i2c_before); /* Zero blocking I2C inside PPP callback! */
    assert(charm_power_lte_duty_active_ms(&duty, 160000) == 15000u);

    /* And when the supervisor tick runs at RTC=160000, it also tears down the over-budget PPP link! */
    senv.rtc_now_ms = 160000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 180000) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(radio.cellular_shutdown_requested && cell.state == CHARM_MODEM_STATE_OFF);
    /* Restore PPP_UP for the next pre-TX admission tests. */
    cell.rf_quiesced = false;
    cell.state = CHARM_MODEM_STATE_PPP_UP;

    /* Seed 14,600 ms [100500, 115100): at t=160000 (fresh cache), +1200B (400 ms -> [160000, 160400))
     * fits exact 15,000 ms, writes 1200 bytes with zero I2C calls, and a second +1200B ([160400, 160800)
     * -> 15,100 ms in [100800, 160800)) immediately fails closed with zero UART bytes! */
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    assert(charm_power_lte_duty_record_tx_ms(&duty, 100500, 14600u, 115100) == 14600u);
    cell.has_uplink_tx = false;
    cell.rf_tx_active_until_ms = 0;
    ctrl.cached_safety_ms = 160000;
    i2c_before = senv.i2c_calls;
    assert(charm_cellular_ppp_tx(&cell, 160000, pkt1200, sizeof(pkt1200),
                                 a1d_raw_tx_sink, &io) == ESP_OK);
    assert(io.bytes_written == 1200u && io.write_calls == 1);
    assert(senv.i2c_calls == i2c_before);
    assert(charm_power_lte_duty_active_ms(&duty, 160400) == 15000u);
    assert(charm_cellular_ppp_tx(&cell, 160400, pkt1200, sizeof(pkt1200),
                                 a1d_raw_tx_sink, &io) == ESP_ERR_INVALID_STATE);
    assert(io.bytes_written == 1200u && io.write_calls == 1);

    /* Stale safety cache (> 2500 ms) MUST fail closed with zero UART bytes & zero I2C calls. */
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    ctrl.cached_safety_ms = 197000;
    ctrl.cached_safety_valid = true;
    io.bytes_written = 0u;
    io.write_calls = 0;
    i2c_before = senv.i2c_calls;
    assert(charm_cellular_ppp_tx(&cell, 200000, pkt1200, sizeof(pkt1200),
                                 a1d_raw_tx_sink, &io) == ESP_ERR_INVALID_STATE);
    assert(io.bytes_written == 0u && io.write_calls == 0 && senv.i2c_calls == i2c_before);

    /* R1 P1-B regression (exact counterexample): Back-to-back 10 x 1500 B PPP frames 1 ms apart
     * MUST serialize payload airtime (rf_tx_air_until_ms) while sharing a single 250 ms PA tail,
     * keeping 60 s cumulative PPP bytes strictly <= 120,000 B (<= 15,000 ms @ 64 kbps), NEVER
     * admitting 495 KB! And oversized single writes (> 120 KB) must reject rather than clamp at 2000 ms. */
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    cell.has_uplink_tx = false;
    cell.rf_tx_air_until_ms = 0;
    cell.rf_tx_active_until_ms = 0;
    uint8_t pkt1500[1500] = {0x7Eu};
    io.bytes_written = 0u;
    io.write_calls = 0;
    ctrl.cached_safety_ms = 300000;
    ctrl.cached_safety_valid = true;
    /* Burst 0: 10 x 1500 B 1 ms apart -> 10 * 188 ms airtime + 1 * 250 ms tail = 2,130 ms (NOT 447 ms!). */
    for (int f = 0; f < 10; f++) {
        assert(charm_cellular_ppp_tx(&cell, 300000 + f, pkt1500, sizeof(pkt1500),
                                     a1d_raw_tx_sink, &io) == ESP_OK);
    }
    assert(io.write_calls == 10 && io.bytes_written == 15000u);
    assert(charm_power_lte_duty_active_ms(&duty, 300010) == 2130u);
    /* Small 8 B frame 1 ms behind the 1500 B burst is charged its 1 ms airtime (NOT 0 ms uncharged!). */
    uint8_t pkt8[8] = {0x7Eu};
    assert(charm_cellular_ppp_tx(&cell, 300010, pkt8, sizeof(pkt8),
                                 a1d_raw_tx_sink, &io) == ESP_OK);
    assert(charm_power_lte_duty_active_ms(&duty, 300011) == 2131u);
    /* Full 60 once-per-second 10 x 1500 B bursts: total admitted bytes <= 120,000 B (<= 15,000 ms @ 64 kbps). */
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    cell.has_uplink_tx = false;
    cell.rf_tx_air_until_ms = 0;
    cell.rf_tx_active_until_ms = 0;
    io.bytes_written = 0u;
    io.write_calls = 0;
    for (int s = 0; s < 60; s++) {
        int64_t t_base = 400000 + (int64_t)s * 1000;
        ctrl.cached_safety_ms = t_base;
        for (int f = 0; f < 10; f++) {
            (void)charm_cellular_ppp_tx(&cell, t_base + f, pkt1500, sizeof(pkt1500),
                                        a1d_raw_tx_sink, &io);
        }
        assert(charm_power_lte_duty_active_ms(&duty, t_base + 10) <= CHARM_LTE_TX_MAX_ACTIVE_MS);
    }
    assert(io.bytes_written > 0u && io.bytes_written <= 120000u);
    assert(io.write_calls <= 80);
    /* Single oversized write (128 KB > 15,000 ms @ 64 kbps) MUST be rejected before write_fn fires! */
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    cell.has_uplink_tx = false;
    cell.rf_tx_air_until_ms = 0;
    cell.rf_tx_active_until_ms = 0;
    ctrl.cached_safety_ms = 500000;
    io.bytes_written = 0u;
    io.write_calls = 0;
    static uint8_t pkt_huge[128000];
    pkt_huge[0] = 0x7Eu;
    assert(charm_cellular_ppp_tx(&cell, 500000, pkt_huge, sizeof(pkt_huge),
                                 a1d_raw_tx_sink, &io) == ESP_ERR_INVALID_STATE);
    assert(io.bytes_written == 0u && io.write_calls == 0 && !cell.has_uplink_tx);

    /* Standalone tx_allowed veto (without tx_reserve) also gates BEFORE UART write. */
    charm_cellular_set_tx_reserve_hook(&cell, NULL, NULL);
    bool allow_flag = false;
    charm_cellular_set_tx_gate(&cell, test_tx_gate_cb, &allow_flag);
    cell.has_uplink_tx = false;
    cell.rf_tx_active_until_ms = 0;
    assert(charm_cellular_ppp_tx(&cell, 200000, pkt1200, sizeof(pkt1200),
                                 a1d_raw_tx_sink, &io) == ESP_ERR_INVALID_STATE);
    assert(io.bytes_written == 0u && !cell.has_uplink_tx);
    (void)charm_cellular_power_off(&cell);

    /* === P1-FW-3: Unequal clock origins (RTC=160050 vs esp_timer=130050) during WIFI_RECOVERING === */
    senv.rtc_now_ms = 160000;
    charm_power_lte_duty_boot_ex(&duty, &duty_noinit, CHARM_BOOT_COLD_OR_POR, 0);
    charm_radio_hysteresis_init(&radio);
    charm_board_radio_ctrl_init(&ctrl, &radio, &cell, &duty, &duty_noinit, &sensor_i2c, NULL,
                                a1d_rtc_now, &senv,
                                NULL, NULL, NULL,
                                NULL, NULL, NULL);
    /* Wake cellular on boot-relative timer (0 -> 120000) while RTC is 30 s ahead (150000 -> 160000). */
    senv.rtc_now_ms = 150000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 0) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    senv.rtc_now_ms = 159000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 120000) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(cell.state == CHARM_MODEM_STATE_PPP_UP);
    /* Idle Wi-Fi return at tick=130000, RTC=160000 enters WIFI_RECOVERING (preserves <300 s flap holdover). */
    senv.rtc_now_ms = 160000;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 130000) == CHARM_RADIO_WIFI_RECOVERING);
    assert(!radio.cellular_shutdown_requested && cell.state == CHARM_MODEM_STATE_PPP_UP);
    /* Now an LTE uplink TX occurs at RTC=160000 (active until RTC=160400), and supervisor ticks at
     * boot-relative tick=130050 while RTC=160050 (exact Astra counterexample): MUST tear down! */
    charm_cellular_note_uplink_tx_duration(&cell, 160000, 400u);
    senv.rtc_now_ms = 160050;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 130050) == CHARM_RADIO_WIFI_ONLY);
    assert(radio.cellular_shutdown_requested && cell.state == CHARM_MODEM_STATE_OFF);

    /* Sub-case 3b: Active overlap at INITIAL Wi-Fi return (RTC=260050 vs tick=230050) tears down on first tick! */
    senv.rtc_now_ms = 250000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 200000) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    senv.rtc_now_ms = 259900;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 320000) == CHARM_RADIO_CELLULAR_ACTIVE);
    charm_cellular_note_uplink_tx_duration(&cell, 260000, 400u);
    senv.rtc_now_ms = 260050;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 230050) == CHARM_RADIO_WIFI_ONLY);
    assert(radio.cellular_shutdown_requested && cell.state == CHARM_MODEM_STATE_OFF);

    /* Sub-case 3c: Short 250 ms burst strictly BETWEEN 500 ms ticks during WIFI_RECOVERING is caught! */
    senv.rtc_now_ms = 350000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 400000) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    senv.rtc_now_ms = 360000;
    assert(charm_board_radio_ctrl_tick(&ctrl, false, 520000) == CHARM_RADIO_CELLULAR_ACTIVE);
    senv.rtc_now_ms = 360000;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 525000) == CHARM_RADIO_WIFI_RECOVERING);
    /* Short 250 ms burst starts at RTC=360100 and ends at RTC=360350 before next tick at RTC=360500. */
    charm_cellular_note_uplink_tx_duration(&cell, 360100, 250u);
    senv.rtc_now_ms = 360500;
    assert(charm_board_radio_ctrl_tick(&ctrl, true, 525500) == CHARM_RADIO_WIFI_ONLY);
    assert(radio.cellular_shutdown_requested && cell.state == CHARM_MODEM_STATE_OFF);

    /* === P1-FW-4: Double U31 RF1 select NACK MUST abort LTE power-on, PWRKEY, and AT+CFUN=1 === */
    a1d_u31_bus_t ub = {0};
    charm_i2c_ops_t uops = {
        .write = a1d_u31_write,
        .write_read = a1d_u31_write_read,
        .ctx = &ub,
    };
    charm_exp_t uexp1;
    charm_exp_t uexp2;
    assert(charm_exp_init(&uexp1, &uops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_exp_init_cfg(&uexp2, &uops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);
    mock_gnss_t mg = {0};
    charm_gnss_transport_t gtr = {
        .write_bytes = mock_gnss_write,
        .read_bytes = mock_gnss_read,
        .set_baud = mock_gnss_set_baud,
        .set_pins_sleep = mock_gnss_pins_sleep,
        .delay_ms = mock_gnss_delay,
        .ctx = &mg,
    };
    charm_gnss_t gnss;
    assert(charm_gnss_init(&gnss, &uexp1, &uexp2, &gtr) == ESP_OK);
    assert(charm_gnss_power_on(&gnss, 7u, CHARM_GNSS_BAUD_FAST) == ESP_OK);
    assert(gnss.rf_gnss_active && (ub.pca2_regs[PCA9535_REG_OUTPUT0] & CHARM_EXP2_RF_SW_GNSS) != 0u);

    a1d_modem_fault_t mf = {.gnss = &gnss};
    charm_modem_transport_t ftr = {
        .send_at = a1d_fault_send_at,
        .set_pwrkey = a1d_fault_pwrkey,
        .delay_ms = a1d_fault_delay,
        .ctx = &mf,
    };
    charm_cellular_t fcell;
    assert(charm_cellular_init(&fcell, &uexp1, charm_modem_profile_default(), &ftr, "hologram") == ESP_OK);
    charm_cellular_set_pre_power_on_hook(&fcell, a1d_fault_pre_power_on, &mf);

    /* Reject U31 RF1 switch write twice (exact Astra counterexample): LTE power-on MUST fail,
     * MODEM_EN stays 0, PWRKEY never pulses, and state stays OFF (never AT_READY)! */
    ub.nack_rf_sw_writes = 2;
    assert(charm_cellular_power_on(&fcell) == ESP_FAIL);
    assert(fcell.state == CHARM_MODEM_STATE_OFF);
    assert((ub.pca1_regs[PCA9535_REG_OUTPUT0] & (uint8_t)CHARM_EXP_MODEM_EN) == 0u);
    assert(!mf.pwrkey_pulsed);
    assert((ub.pca2_regs[PCA9535_REG_OUTPUT0] & CHARM_EXP2_RF_SW_GNSS) != 0u);
    /* Direct production esp_set_pwrkey helper (charm_cellular_exp2_set_pwrkey) also aborts on U31 NACK! */
    assert(charm_cellular_exp2_set_pwrkey(&uexp2, true, a1d_fault_delay, NULL) == ESP_FAIL);
    assert((ub.pca2_regs[PCA9535_REG_OUTPUT0] & CHARM_EXP2_MODEM_PWRKEY_CTL) == 0u);
    assert(ub.nack_rf_sw_writes == 0);
    /* Second power-on attempt with another NACK also aborts cleanly. */
    ub.nack_rf_sw_writes = 1;
    assert(charm_cellular_connect_at(&fcell, true) == ESP_FAIL);
    assert(fcell.state == CHARM_MODEM_STATE_OFF && !mf.pwrkey_pulsed);
    assert((ub.pca1_regs[PCA9535_REG_OUTPUT0] & (uint8_t)CHARM_EXP_MODEM_EN) == 0u);

    /* Once U31 RF1 write succeeds, LTE power-on switches U31 to RF1 (CTRL=0) and boots cleanly. */
    assert(ub.nack_rf_sw_writes == 0);
    assert(charm_cellular_power_on(&fcell) == ESP_OK);
    assert(fcell.state == CHARM_MODEM_STATE_AT_READY && mf.pwrkey_pulsed);
    assert((ub.pca2_regs[PCA9535_REG_OUTPUT0] & CHARM_EXP2_RF_SW_GNSS) == 0u);

    /* Quiesce via AT+CFUN=4, then inject U31 RF1 NACK on un-quiesce -> MUST abort AT+CFUN=1! */
    assert(charm_cellular_set_rf_quiesced(&fcell, true) == ESP_OK);
    mf.nack_pre_power_on = 1;
    int cfun1_before = mf.cfun1_calls;
    assert(charm_cellular_set_rf_quiesced(&fcell, false) == ESP_FAIL);
    assert(mf.cfun1_calls == cfun1_before && fcell.rf_quiesced);
    assert(charm_cellular_power_off(&fcell) == ESP_OK);

    /* PWRKEY write failure MUST cut MODEM_EN and leave modem OFF. */
    mf.fail_pwrkey = true;
    assert(charm_cellular_power_on(&fcell) == ESP_FAIL);
    assert(fcell.state == CHARM_MODEM_STATE_OFF);
    assert((ub.pca1_regs[PCA9535_REG_OUTPUT0] & (uint8_t)CHARM_EXP_MODEM_EN) == 0u);
    mf.fail_pwrkey = false;

    /* === P1-FW-5: AT terminal token validation (NO CARRIER) + LOST_IP connectivity & bounded reconnect === */
    assert(charm_cellular_classify_at_response("OK\r\n") == CHARM_AT_RESP_OK);
    assert(charm_cellular_classify_at_response("CONNECT 150000000\r\n") == CHARM_AT_RESP_CONNECT);
    assert(charm_cellular_classify_at_response("ATD*99#\r\nNO CARRIER\r\n") == CHARM_AT_RESP_ERROR);
    assert(charm_cellular_classify_at_response("BUSY\r\n") == CHARM_AT_RESP_ERROR);
    assert(charm_cellular_classify_at_response("NO DIALTONE\r\n") == CHARM_AT_RESP_ERROR);
    assert(charm_cellular_classify_at_response("+CME ERROR: 10\r\n") == CHARM_AT_RESP_ERROR);
    assert(charm_cellular_classify_at_response("ATD*99#\r\n") == CHARM_AT_RESP_INCOMPLETE);
    assert(charm_cellular_validate_at_response("ATD*99#", "CONNECT 150000000\r\n") == ESP_OK);
    assert(charm_cellular_validate_at_response("ATD*99#", "ATD*99#\r\nNO CARRIER\r\n") == ESP_FAIL);
    assert(charm_cellular_validate_at_response("ATD*99#", "OK\r\n") == ESP_FAIL);
    assert(charm_cellular_validate_at_response("ATD*99#", "ATD*99#\r\n") == ESP_ERR_TIMEOUT);
    assert(charm_cellular_validate_at_response("AT+CEREG?", "+CEREG: 0,1\r\n") == ESP_ERR_TIMEOUT);
    assert(charm_cellular_validate_at_response("AT+CEREG?", "+CEREG: 0,1\r\nOK\r\n") == ESP_OK);

    /* End-to-end NO CARRIER dial MUST return error and NEVER publish PPP_UP. */
    mf.dial_no_carrier = true;
    assert(charm_cellular_connect_at(&fcell, true) == ESP_FAIL);
    assert(fcell.state == CHARM_MODEM_STATE_ERROR);
    assert(charm_cellular_power_off(&fcell) == ESP_OK);

    /* End-to-end LOST_IP drops has_connectivity() immediately and triggers bounded reconnect. */
    mf.dial_no_carrier = false;
    mf.dial_calls = 0;
    charm_radio_hysteresis_t rh5;
    charm_radio_hysteresis_init(&rh5);
    assert(charm_radio_hysteresis_tick(&rh5, false, 1000, &fcell) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh5, false, 121000, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(fcell.state == CHARM_MODEM_STATE_PPP_UP && mf.dial_calls == 1);
    assert(!charm_radio_has_connectivity(&rh5, &fcell)); /* No GOT_IP yet */
    charm_radio_set_ppp_connected(&rh5, true);
    assert(charm_radio_has_connectivity(&rh5, &fcell));  /* GOT_IP -> connected */
    charm_radio_set_ppp_connected(&rh5, false);          /* LOST_IP -> immediately false! */
    assert(!charm_radio_has_connectivity(&rh5, &fcell));
    assert(rh5.ppp_reconnect_pending);

    /* Bounded reconnect backoff: first tick records ppp_lost_ip_ms, before 15 s no redial, at +15 s redials. */
    assert(charm_radio_hysteresis_tick(&rh5, false, 122000, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 1);
    assert(charm_radio_hysteresis_tick(&rh5, false, 136999, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 1);
    assert(charm_radio_hysteresis_tick(&rh5, false, 137000, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 2 && !rh5.ppp_reconnect_pending);

    /* Repeated LOST_IP + NO CARRIER hits CHARM_PPP_MAX_RECONNECT_ATTEMPTS (3) then falls back to power off. */
    charm_radio_set_ppp_connected(&rh5, true);
    charm_radio_set_ppp_connected(&rh5, false);
    mf.dial_no_carrier = true;
    int64_t t_rec = 140000;
    assert(charm_radio_hysteresis_tick(&rh5, false, t_rec, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    for (unsigned a = 0u; a < CHARM_PPP_MAX_RECONNECT_ATTEMPTS; a++) {
        t_rec += (int64_t)CHARM_PPP_RECONNECT_BACKOFF_MS;
        assert(charm_radio_hysteresis_tick(&rh5, false, t_rec, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    }
    t_rec += (int64_t)CHARM_PPP_RECONNECT_BACKOFF_MS;
    assert(charm_radio_hysteresis_tick(&rh5, false, t_rec, &fcell) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(rh5.cellular_shutdown_requested && fcell.state == CHARM_MODEM_STATE_OFF);
    assert(!charm_radio_has_connectivity(&rh5, &fcell));

    /* R1 P2 regressions:
     * (a) PPP_UP that never receives IP_EVENT_PPP_GOT_IP within 30 s triggers bounded reconnect.
     * (b) charm_cellular_hard_reset gates on tx_allowed & U31 pre_power_on and clears rf_quiesced.
     * (c) charm_cellular_connect_at re-checks tx_allowed immediately before ATD*99#. */
    mf.dial_no_carrier = false;
    mf.dial_calls = 0;
    charm_radio_hysteresis_init(&rh5);
    assert(charm_radio_hysteresis_tick(&rh5, false, 1000, &fcell) == CHARM_RADIO_WIFI_OUTAGE_PENDING);
    assert(charm_radio_hysteresis_tick(&rh5, false, 121000, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 1 && !charm_radio_has_connectivity(&rh5, &fcell));
    assert(charm_radio_hysteresis_tick(&rh5, false, 150999, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 1);
    assert(charm_radio_hysteresis_tick(&rh5, false, 151000, &fcell) == CHARM_RADIO_CELLULAR_ACTIVE);
    assert(mf.dial_calls == 2); /* 30 s GOT_IP timeout fired bounded reconnect! */

    /* hard_reset clears rf_quiesced and respects U31 RF1 NACK / tx_allowed veto. */
    assert(charm_cellular_power_off(&fcell) == ESP_OK);
    assert(charm_cellular_power_on(&fcell) == ESP_OK);
    assert(charm_cellular_set_rf_quiesced(&fcell, true) == ESP_OK);
    assert(fcell.rf_quiesced);
    ub.nack_rf_sw_writes = 1;
    /* Flip U31 to GNSS so pre_power_on attempts an RF1 write that NACKs. */
    ub.pca2_regs[PCA9535_REG_OUTPUT0] |= CHARM_EXP2_RF_SW_GNSS;
    uexp2.out_shadow |= CHARM_EXP2_RF_SW_GNSS;
    assert(charm_cellular_hard_reset(&fcell) == ESP_FAIL);
    assert(fcell.rf_quiesced); /* Still quiesced when U31 RF1 NACKed */
    assert(ub.nack_rf_sw_writes == 0);
    assert(charm_cellular_hard_reset(&fcell) == ESP_OK);
    assert(!fcell.rf_quiesced && fcell.state == CHARM_MODEM_STATE_AT_READY);

    /* connect_at re-checks tx_allowed immediately before ATD*99#. */
    bool gate_mid_attach = true;
    charm_cellular_set_tx_gate(&fcell, test_tx_gate_cb, &gate_mid_attach);
    assert(charm_cellular_power_off(&fcell) == ESP_OK);
    assert(charm_cellular_power_on(&fcell) == ESP_OK);
    gate_mid_attach = false;
    mf.dial_calls = 0;
    assert(charm_cellular_connect_at(&fcell, true) == ESP_ERR_INVALID_STATE);
    assert(mf.dial_calls == 0);
    charm_cellular_set_tx_gate(&fcell, NULL, NULL);

    charm_gnss_deinit(&gnss);
    charm_exp_deinit(&uexp2);
    charm_exp_deinit(&uexp1);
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

    test_pattern_lock_core();
    test_cellular_profiles(&exp);
    test_production_radio_ctrl_e2e(&exp);
    test_rev_a1d_p1_fw2_to_fw5(&exp);
    test_display(&exp);
    test_camera(&pca, &exp, &exp2);
    test_sdcard_queue();
    test_gnss(&pca, &exp, &exp2);

    charm_exp_deinit(&exp2);
    charm_exp_deinit(&exp);
    printf("test_subsystems: ALL PASS\n");
    return 0;
}
