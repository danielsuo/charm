/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Host unit tests for:
 *  - SW3 3-position privacy lock state machine
 *  - Unified charm_auth (3x3 pattern + muse_passcode_core PIN + BLE proximity + BMI270 motion-hold)
 *  - Non-forking product_control_extension.{h,inc} command registration & dispatch
 */

#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unistd.h>
#include <vector>

extern "C" {
#include "charm_auth.h"
#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_gnss.h"
#include "charm_sdcard_queue.h"
#include "expander_pca9535.h"
#include "muse_passcode_core.h"
}

/* Minimal host cJSON implementation matching noise_control.cpp calls. */
struct cJSON {
    enum Kind { OBJ, STR, BOOL, NUM } kind = OBJ;
    std::string key;
    std::string val_str;
    const char *valuestring = nullptr;
    bool val_bool = false;
    double valuedouble = 0.0;
    std::vector<cJSON *> children;
};

static cJSON *cJSON_CreateObject()
{
    auto *o = new cJSON();
    o->kind = cJSON::OBJ;
    return o;
}

static void cJSON_Delete(cJSON *item)
{
    if (!item) {
        return;
    }
    for (cJSON *c : item->children) {
        cJSON_Delete(c);
    }
    delete item;
}

static void cJSON_AddItemToObject(cJSON *obj, const char *name, cJSON *item)
{
    if (!obj || !item || !name) {
        return;
    }
    item->key = name;
    obj->children.push_back(item);
}

static cJSON *cJSON_AddStringToObject(cJSON *obj, const char *name, const char *s)
{
    auto *item = new cJSON();
    item->kind = cJSON::STR;
    item->val_str = s ? s : "";
    item->valuestring = item->val_str.c_str();
    cJSON_AddItemToObject(obj, name, item);
    return item;
}

static cJSON *cJSON_AddBoolToObject(cJSON *obj, const char *name, bool b)
{
    auto *item = new cJSON();
    item->kind = cJSON::BOOL;
    item->val_bool = b;
    cJSON_AddItemToObject(obj, name, item);
    return item;
}

static cJSON *cJSON_AddNumberToObject(cJSON *obj, const char *name, double n)
{
    auto *item = new cJSON();
    item->kind = cJSON::NUM;
    item->valuedouble = n;
    cJSON_AddItemToObject(obj, name, item);
    return item;
}

static cJSON *cJSON_GetObjectItem(const cJSON *obj, const char *name)
{
    if (!obj || !name) {
        return nullptr;
    }
    for (cJSON *c : obj->children) {
        if (c->key == name) {
            return c;
        }
    }
    return nullptr;
}

static bool cJSON_IsString(const cJSON *item)
{
    return item && item->kind == cJSON::STR;
}

static bool cJSON_IsTrue(const cJSON *item)
{
    return item && item->kind == cJSON::BOOL && item->val_bool;
}

typedef uint64_t noise_ctrl_session_generation_t;

static cJSON *s_last_result = nullptr;
static std::string s_last_req_id;

static cJSON *string_param(const char *description)
{
    cJSON *param = cJSON_CreateObject();
    cJSON_AddStringToObject(param, "type", "string");
    if (description) {
        cJSON_AddStringToObject(param, "description", description);
    }
    return param;
}

static void add_command(cJSON *commands, const char *name,
                        const char *description,
                        cJSON *required, cJSON *optional)
{
    cJSON *command = cJSON_CreateObject();
    cJSON_AddStringToObject(command, "description", description);
    cJSON_AddItemToObject(command, "required",
                          required ? required : cJSON_CreateObject());
    cJSON_AddItemToObject(command, "optional",
                          optional ? optional : cJSON_CreateObject());
    cJSON_AddItemToObject(commands, name, command);
}

static void queue_result(noise_ctrl_session_generation_t gen,
                         const char *request_id, cJSON *result)
{
    (void)gen;
    if (s_last_result) {
        cJSON_Delete(s_last_result);
    }
    s_last_result = result;
    s_last_req_id = request_id ? request_id : "";
}

#include "product_control_extension.h"
#include "product_control_extension.inc"

/* --- Dual PCA9535 I2C Mock --- */
struct AuthPcaMock {
    uint8_t regs[8] = {0};
    uint8_t regs2[8] = {0};
};

static esp_err_t pca_write(void *ctx, uint8_t addr, const uint8_t *data, size_t len)
{
    auto *m = static_cast<AuthPcaMock *>(ctx);
    uint8_t *regs = (addr == CHARM_I2C_ADDR_PCA9535_2) ? m->regs2 : m->regs;
    if (len >= 3 && data[0] < 8) {
        regs[data[0]] = data[1];
        if (data[0] + 1 < 8) {
            regs[data[0] + 1] = data[2];
        }
    }
    return ESP_OK;
}

static esp_err_t pca_write_read(void *ctx, uint8_t addr,
                                const uint8_t *tx, size_t tx_len,
                                uint8_t *rx, size_t rx_len)
{
    auto *m = static_cast<AuthPcaMock *>(ctx);
    uint8_t *regs = (addr == CHARM_I2C_ADDR_PCA9535_2) ? m->regs2 : m->regs;
    if (tx_len >= 1 && tx[0] < 8) {
        for (size_t i = 0; i < rx_len; i++) {
            rx[i] = (tx[0] + i < 8) ? regs[tx[0] + i] : 0;
        }
    }
    return ESP_OK;
}

/* Deterministic 32-byte test hash for muse_passcode_core host tests. */
static bool test_sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    uint64_t h[4] = {
        0x243f6a8885a308d3ULL,
        0x13198a2e03707344ULL,
        0xa4093822299f31d0ULL,
        0x082efa98ec4e6c89ULL,
    };
    for (size_t i = 0; i < len; i++) {
        for (int k = 0; k < 4; k++) {
            h[k] ^= (uint64_t)(data[i] + (uint8_t)(k * 31));
            h[k] *= 0x100000001b3ULL;
            h[k] ^= h[k] >> 27;
        }
    }
    memcpy(out, h, 32);
    return true;
}

static void init_enrolled_pin(muse_pass_rec_t *rec, const char *digits)
{
    muse_pass_t tmp;
    muse_pass_init(&tmp, nullptr, 0);
    uint8_t salt[MUSE_PASS_SALT_LEN] = {
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
    };
    assert(muse_pass_set(&tmp, digits, salt, test_sha256));
    *rec = tmp.rec;
}

static void init_enrolled_pattern(charm_pattern_rec_t *rec, const uint8_t *nodes, size_t len)
{
    charm_pattern_t tmp;
    charm_pattern_init(&tmp, nullptr, 0);
    uint8_t salt[CHARM_PATTERN_SALT_LEN] = {
        21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36
    };
    assert(charm_pattern_set(&tmp, nodes, len, salt, test_sha256));
    *rec = tmp.rec;
}

static void test_privacy_lock_and_auth()
{
    /* 1. SW3 state decode (active-LOW poles P1.4=LOCK_N, P1.5=MICOFF_N) */
    uint16_t live_in = CHARM_EXP_SW3_LOCK_N | CHARM_EXP_SW3_MICOFF_N;
    uint16_t mic_off_in = CHARM_EXP_SW3_LOCK_N;
    uint16_t lock_in = CHARM_EXP_SW3_MICOFF_N;
    assert(charm_privacy_decode_inputs(live_in) == CHARM_PRIVACY_LIVE);
    assert(charm_privacy_decode_inputs(mic_off_in) == CHARM_PRIVACY_MIC_OFF);
    assert(charm_privacy_decode_inputs(lock_in) == CHARM_PRIVACY_LOCK);
    assert(charm_privacy_decode_inputs(0u) == CHARM_PRIVACY_LOCK);

    charm_privacy_policy_t pol_lock = charm_privacy_policy(CHARM_PRIVACY_LOCK);
    assert(!pol_lock.mic_allowed && !pol_lock.talk_allowed && !pol_lock.snap_allowed && pol_lock.force_locked);
    charm_privacy_policy_t pol_mic = charm_privacy_policy(CHARM_PRIVACY_MIC_OFF);
    assert(!pol_mic.mic_allowed && !pol_mic.talk_allowed && pol_mic.snap_allowed && !pol_mic.force_locked);
    charm_privacy_policy_t pol_live = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    assert(pol_live.mic_allowed && pol_live.talk_allowed && pol_live.snap_allowed && !pol_live.force_locked);

    /* Rev A.1d (P2-FW-2): charm_privacy_poll MUST fail closed to CHARM_PRIVACY_LOCK
     * (mic/talk/snap disabled) on NULL expander, uninitialized expander, or U15 I2C fault. */
    charm_privacy_policy_t pol_fault = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    assert(charm_privacy_poll(nullptr, &pol_fault) == ESP_ERR_INVALID_ARG);
    assert(pol_fault.mode == CHARM_PRIVACY_LOCK && !pol_fault.mic_allowed &&
           !pol_fault.talk_allowed && !pol_fault.snap_allowed && pol_fault.force_locked);

    charm_exp_t uninit_exp{};
    pol_fault = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    assert(charm_privacy_poll(&uninit_exp, &pol_fault) == ESP_ERR_INVALID_ARG);
    assert(pol_fault.mode == CHARM_PRIVACY_LOCK && !pol_fault.mic_allowed && pol_fault.force_locked);

    AuthPcaMock fault_pca{};
    charm_i2c_ops_t ok_ops = { pca_write, pca_write_read, &fault_pca };
    charm_exp_t fault_exp{};
    assert(charm_exp_init(&fault_exp, &ok_ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    auto fail_read = [](void *, uint8_t, const uint8_t *, size_t, uint8_t *, size_t) -> esp_err_t {
        return ESP_FAIL;
    };
    charm_i2c_ops_t fail_ops = { pca_write, fail_read, &fault_pca };
    fault_exp.i2c = fail_ops;
    pol_fault = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    assert(charm_privacy_poll(&fault_exp, &pol_fault) == ESP_FAIL);
    assert(pol_fault.mode == CHARM_PRIVACY_LOCK && !pol_fault.mic_allowed &&
           !pol_fault.talk_allowed && !pol_fault.snap_allowed && pol_fault.force_locked);
    charm_exp_deinit(&fault_exp);

    /* 2. Init Pattern + PIN fallback + BLE proximity + BMI270 motion-hold */
    const uint8_t pat_ok[5] = {0, 1, 2, 5, 8};
    const uint8_t pat_bad[4] = {0, 4, 8, 7};
    charm_pattern_rec_t pat_rec;
    muse_pass_rec_t pin_rec;
    init_enrolled_pattern(&pat_rec, pat_ok, sizeof(pat_ok));
    init_enrolled_pin(&pin_rec, "1357");

    charm_auth_t auth;
    assert(charm_auth_init(&auth, &pat_rec, false, &pin_rec, false, 1000, test_sha256) == ESP_OK);
    assert(charm_auth_is_locked(&auth));

    /* SW3 = LOCK blocks BLE proximity, pattern, and PIN unlock */
    charm_auth_apply_privacy(&auth, CHARM_PRIVACY_LOCK);
    charm_auth_ble_update(&auth, true, -60, 2000);
    assert(charm_auth_is_locked(&auth));
    assert(charm_auth_authorize_sensitive_reset(&auth, "1357", nullptr, 0, 2500) == ESP_ERR_INVALID_STATE);

    /* Leaving BLE link range clears manual lock hold; moving SW3 to MIC_OFF + returning unlocks */
    charm_auth_ble_update(&auth, false, -127, 3000);
    charm_auth_apply_privacy(&auth, CHARM_PRIVACY_MIC_OFF);
    assert(charm_auth_is_locked(&auth));
    /* Unauthenticated BLE link NEVER auto-unlocks */
    charm_auth_ble_update(&auth, false, -55, 3500);
    assert(charm_auth_is_locked(&auth));
    /* Bonded & authenticated BLE link at -70 dBm (>= -72) auto-unlocks */
    charm_auth_ble_update(&auth, true, -70, 4000);
    assert(auth.ble.nearby && !charm_auth_is_locked(&auth));

    /* Hysteresis & 10s debounce: momentary dip to -85 dBm for 5s does NOT drop nearby;
     * returning to -78 dBm (in [-82, -72)) keeps nearby; staying < -82 dBm for 10s drops nearby. */
    charm_auth_ble_update(&auth, true, -85, 5000);
    assert(auth.ble.nearby);
    charm_auth_ble_update(&auth, true, -85, 9000);
    assert(auth.ble.nearby);
    charm_auth_ble_update(&auth, true, -78, 10000);
    assert(auth.ble.nearby && auth.ble.low_rssi_since_ms == 0);
    charm_auth_ble_update(&auth, true, -85, 11000);
    charm_auth_ble_update(&auth, true, -85, 20999);
    assert(auth.ble.nearby);
    charm_auth_ble_update(&auth, true, -85, 21000);
    assert(!auth.ble.nearby);

    /* Low-RSSI debounce handles now_ms == 0 without misinterpreting 0 as unset */
    charm_auth_t auth0;
    assert(charm_auth_init(&auth0, &pat_rec, false, &pin_rec, false, 0, test_sha256) == ESP_OK);
    charm_auth_apply_privacy(&auth0, CHARM_PRIVACY_LIVE);
    charm_auth_ble_update(&auth0, true, -68, 0);
    assert(auth0.ble.nearby && !charm_auth_is_locked(&auth0));
    charm_auth_ble_update(&auth0, true, -90, 0);
    assert(auth0.ble.low_rssi_pending && auth0.ble.nearby);
    charm_auth_ble_update(&auth0, true, -90, (int64_t)auth0.ble.debounce_ms);
    assert(!auth0.ble.nearby && !auth0.ble.low_rssi_pending);
    charm_auth_imu_tick(&auth0, false, auth0.imu.still_timeout_ms);
    assert(charm_auth_is_locked(&auth0));

    /* 3. BMI270 motion-hold: moving keeps session unlocked past 300s; still for 300s while !ble.nearby locks */
    charm_auth_imu_tick(&auth, true, 100000);
    charm_auth_imu_tick(&auth, false, 399999);
    assert(!charm_auth_is_locked(&auth));
    charm_auth_imu_tick(&auth, false, 400000);
    assert(charm_auth_is_locked(&auth) && auth.imu.still_locked);

    /* 4. Pattern unlock + 5-try backoff + PIN fallback */
    for (int i = 0; i < 4; i++) {
        assert(charm_auth_try_pattern(&auth, pat_bad, sizeof(pat_bad), 410000 + i * 1000) ==
               CHARM_PATTERN_WRONG);
    }
    assert(charm_auth_try_pattern(&auth, pat_bad, sizeof(pat_bad), 415000) == CHARM_PATTERN_WAIT);
    /* Active pattern backoff MUST block BLE proximity auto-unlock */
    charm_auth_ble_update(&auth, true, -60, 416000);
    assert(charm_auth_is_locked(&auth));
    /* PIN fallback still unlocks if not in PIN backoff, or pattern unlocks after 30s */
    assert(charm_auth_try_pattern(&auth, pat_ok, sizeof(pat_ok), 416000) == CHARM_PATTERN_WAITING);
    assert(charm_auth_try_pattern(&auth, pat_ok, sizeof(pat_ok), 446000) == CHARM_PATTERN_RIGHT);
    assert(!charm_auth_is_locked(&auth));

    /* 5. Sensitive reset (charm.wipe) requires valid PIN or pattern */
    assert(charm_auth_authorize_sensitive_reset(&auth, "9999", nullptr, 0, 450000) == ESP_ERR_INVALID_STATE);
    assert(charm_auth_authorize_sensitive_reset(&auth, "1357", nullptr, 0, 451000) == ESP_OK);
    assert(charm_auth_authorize_sensitive_reset(&auth, nullptr, pat_ok, sizeof(pat_ok), 452000) == ESP_OK);
}

static int64_t s_test_now_ms = 10000;
static int64_t test_now_ms()
{
    return s_test_now_ms;
}

static int s_test_lock_count = 0;
static int s_test_unlock_count = 0;
static int s_test_ui_sync_count = 0;
static int s_test_gnss_lock_count = 0;
static int s_test_gnss_unlock_count = 0;
static void test_auth_lock() { s_test_lock_count++; }
static void test_auth_unlock() { s_test_unlock_count++; }
static void test_ui_sync() { s_test_ui_sync_count++; }
static void test_gnss_lock() { s_test_gnss_lock_count++; }
static void test_gnss_unlock() { s_test_gnss_unlock_count++; }

static esp_err_t pc_gnss_write(void *ctx, const uint8_t *data, size_t len)
{
    (void)ctx;
    (void)data;
    (void)len;
    return ESP_OK;
}

static int pc_gnss_read(void *ctx, uint8_t *out, size_t cap, uint32_t timeout_ms)
{
    (void)ctx;
    (void)out;
    (void)cap;
    (void)timeout_ms;
    return 0;
}

struct CamMock {
    const uint8_t *jpeg = nullptr;
    size_t jpeg_len = 0;
};

static esp_err_t cam_capture_jpeg(void *ctx, uint8_t *out_buf, size_t out_cap,
                                  size_t *out_len, uint32_t timeout_ms)
{
    (void)timeout_ms;
    auto *m = static_cast<CamMock *>(ctx);
    if (!out_buf || !out_len || out_cap < m->jpeg_len) {
        return ESP_ERR_INVALID_ARG;
    }
    memcpy(out_buf, m->jpeg, m->jpeg_len);
    *out_len = m->jpeg_len;
    return ESP_OK;
}

static void cam_delay_ms(void *ctx, uint32_t ms)
{
    (void)ctx;
    s_test_now_ms += ms;
}

static void test_product_control_extension()
{
    /* 0. Fail-closed regression: unbound runtime (s_ctrl_auth == nullptr) must
     * reject both charm.wipe and charm.photo_note before binding. */
    charm_product_control_bind(nullptr, nullptr, nullptr, nullptr, test_now_ms);
    cJSON *unbound_wipe = cJSON_CreateObject();
    cJSON_AddStringToObject(unbound_wipe, "pin", "2468");
    assert(PRODUCT_CONTROL_INVOKE("charm.wipe", unbound_wipe, 1, "req-0a"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "error")->valuestring, "auth_uninitialized") == 0);
    cJSON_Delete(unbound_wipe);

    assert(PRODUCT_CONTROL_INVOKE("charm.photo_note", nullptr, 1, "req-0b"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "error")->valuestring, "auth_uninitialized") == 0);

    assert(PRODUCT_CONTROL_INVOKE("charm.gnss_status", nullptr, 1, "req-0c"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "error")->valuestring, "gnss_uninitialized") == 0);

    AuthPcaMock pca;
    charm_i2c_ops_t ops = { pca_write, pca_write_read, &pca };
    charm_exp_t exp;
    charm_exp_t exp2;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_exp_init_cfg(&exp2, &ops, CHARM_I2C_ADDR_PCA9535_2,
                              CHARM_EXP2_OUTPUT_MASK, CHARM_EXP2_BOOT_OUTPUT_STATE) == ESP_OK);

    charm_radio_hysteresis_t radio;
    charm_radio_hysteresis_init(&radio);

    muse_pass_rec_t rec;
    init_enrolled_pin(&rec, "2468");

    charm_auth_t auth;
    assert(charm_auth_init(&auth, nullptr, false, &rec, false, 1000, test_sha256) == ESP_OK);

    static const uint8_t fake_jpeg[] = {0xFFu, 0xD8u, 0xFFu, 0xE0u, 0x11u, 0x22u, 0xFFu, 0xD9u};
    CamMock cam_mock{fake_jpeg, sizeof(fake_jpeg)};
    charm_cam_transport_t cam_tr = { cam_capture_jpeg, cam_delay_ms, &cam_mock };
    charm_camera_t cam;
    assert(charm_camera_init(&cam, &exp, &exp2, &cam_tr) == ESP_OK);

    const char *tmp_root = std::getenv("TMPDIR");
    if (!tmp_root || tmp_root[0] == '\0') {
        tmp_root = "/tmp";
    }
    char tmpl[256];
    int n = std::snprintf(tmpl, sizeof(tmpl), "%s/charm_pc_q_XXXXXX", tmp_root);
    assert(n > 0 && static_cast<size_t>(n) < sizeof(tmpl));
    char *dir = mkdtemp(tmpl);
    assert(dir != nullptr);
    charm_sdcard_queue_t q;
    assert(charm_sdcard_queue_init(&q, dir, 4) == ESP_OK);

    charm_product_control_bind(&radio, &auth, &q, &cam, test_now_ms);
    s_ctrl_auth_lock = test_auth_lock;
    s_ctrl_auth_unlock = test_auth_unlock;
    s_ctrl_request_ui_sync = test_ui_sync;
    s_test_lock_count = 0;
    s_test_unlock_count = 0;
    s_test_ui_sync_count = 0;

    cJSON *cmds = cJSON_CreateObject();
    PRODUCT_CONTROL_REGISTER_COMMANDS(cmds);
    assert(cJSON_GetObjectItem(cmds, "charm.status") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "charm.gnss_status") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "charm.auth_lock") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "charm.locate") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "charm.wipe") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "charm.photo_note") != nullptr);
    assert(cJSON_GetObjectItem(cmds, "camera.capture") != nullptr);
    cJSON_Delete(cmds);

    /* charm.locate */
    cJSON *loc_p = cJSON_CreateObject();
    cJSON_AddBoolToObject(loc_p, "active", true);
    assert(PRODUCT_CONTROL_INVOKE("charm.locate", loc_p, 1, "req-1"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(radio.locate_active);
    cJSON_Delete(loc_p);

    /* charm.status */
    assert(PRODUCT_CONTROL_INVOKE("charm.status", nullptr, 1, "req-2"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "locked")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "locate_active")));

    /* charm.photo_note rejected while locked */
    assert(PRODUCT_CONTROL_INVOKE("charm.photo_note", nullptr, 1, "req-3"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "error")->valuestring, "locked") == 0);

    /* charm.wipe wrong PIN x5 -> triggers monotonic backoff, then valid PIN succeeds after 30s */
    cJSON *bad_wipe = cJSON_CreateObject();
    cJSON_AddStringToObject(bad_wipe, "pin", "0000");
    for (int i = 0; i < 5; i++) {
        s_test_now_ms += 1000;
        assert(PRODUCT_CONTROL_INVOKE("charm.wipe", bad_wipe, 1, "req-4"));
        assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
        assert(!radio.wipe_pending);
    }
    cJSON_Delete(bad_wipe);

    cJSON *ok_wipe = cJSON_CreateObject();
    cJSON_AddStringToObject(ok_wipe, "pin", "2468");
    /* During backoff (+1s) valid PIN is still rejected */
    s_test_now_ms += 1000;
    assert(PRODUCT_CONTROL_INVOKE("charm.wipe", ok_wipe, 1, "req-4b"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    /* After 30s backoff expires, valid PIN succeeds and unlocks */
    s_test_now_ms += 30000;
    assert(PRODUCT_CONTROL_INVOKE("charm.wipe", ok_wipe, 1, "req-5"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "wipe_armed")));
    assert(radio.wipe_pending);
    cJSON_Delete(ok_wipe);

    /* Unlocked charm.photo_note captures real JPEG and pushes to SD card queue */
    cJSON *pn = cJSON_CreateObject();
    cJSON_AddStringToObject(pn, "prompt", "summarize receipt");
    assert(PRODUCT_CONTROL_INVOKE("charm.photo_note", pn, 1, "req-5b"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(charm_sdcard_queue_count(&q) == 1);
    cJSON_Delete(pn);

    /* Drain queued item before rmdir */
    charm_queue_meta_t qmeta = {};
    uint8_t qbuf[32] = {0};
    size_t qlen = 0;
    assert(charm_sdcard_queue_peek(&q, &qmeta, qbuf, sizeof(qbuf), &qlen) == ESP_OK);
    assert(qlen == 8 && strcmp(qmeta.note_hint, "summarize receipt") == 0);
    assert(charm_sdcard_queue_pop(&q, qmeta.seq_id) == ESP_OK);

    /* charm.auth_lock immediately locks, requests UI sync, and blocks photo_note */
    int prev_locks = s_test_lock_count;
    int prev_syncs = s_test_ui_sync_count;
    assert(PRODUCT_CONTROL_INVOKE("charm.auth_lock", nullptr, 1, "req-5c"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "locked")));
    assert(charm_auth_is_locked(&auth));
    assert(s_test_lock_count == prev_locks + 1);
    assert(s_test_unlock_count == s_test_lock_count);
    assert(s_test_ui_sync_count == prev_syncs + 1);
    assert(PRODUCT_CONTROL_INVOKE("charm.photo_note", nullptr, 1, "req-5d"));
    assert(!cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "error")->valuestring, "locked") == 0);

    /* charm.gnss_status + charm.status GNSS telemetry */
    charm_gnss_transport_t gnss_tr = { pc_gnss_write, pc_gnss_read, nullptr, nullptr, nullptr, nullptr };
    charm_gnss_t gnss;
    assert(charm_gnss_init(&gnss, &exp, &exp2, &gnss_tr) == ESP_OK);
    assert(charm_gnss_power_on(&gnss, 7u, CHARM_GNSS_BAUD_FAST) == ESP_OK);
    char nmea_line[128] = {0};
    assert(charm_gnss_format_casic(nmea_line, sizeof(nmea_line),
                                   "GNGGA,162500.00,3725.3188,N,12205.0436,W,1,09,0.9,35.0,M,-30.0,M,,") > 0u);
    assert(charm_gnss_feed_bytes(&gnss, reinterpret_cast<const uint8_t *>(nmea_line),
                                 strlen(nmea_line), 12345) == 1u);
    s_test_gnss_lock_count = 0;
    s_test_gnss_unlock_count = 0;
    charm_product_control_bind_gnss(&gnss, test_gnss_lock, test_gnss_unlock);

    assert(PRODUCT_CONTROL_INVOKE("charm.gnss_status", nullptr, 1, "req-5e"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "ok")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "powered")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "rf_gnss_active")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "fix_valid")));
    assert(strcmp(cJSON_GetObjectItem(s_last_result, "state")->valuestring, "fix_valid") == 0);
    assert(cJSON_GetObjectItem(s_last_result, "sats_used")->valuedouble == 9.0);
    assert(s_test_gnss_lock_count == 1 && s_test_gnss_unlock_count == 1);

    assert(PRODUCT_CONTROL_INVOKE("charm.status", nullptr, 1, "req-5f"));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "gnss_powered")));
    assert(cJSON_IsTrue(cJSON_GetObjectItem(s_last_result, "gnss_fix_valid")));
    charm_gnss_deinit(&gnss);

    /* Unknown command falls through to Muse Gadget SDK */
    assert(!PRODUCT_CONTROL_INVOKE("device.health", nullptr, 1, "req-6"));

    if (s_last_result) {
        cJSON_Delete(s_last_result);
        s_last_result = nullptr;
    }
    assert(rmdir(dir) == 0);
    charm_camera_deinit(&cam);
    charm_exp_deinit(&exp2);
    charm_exp_deinit(&exp);
}

int main()
{
    test_privacy_lock_and_auth();
    test_product_control_extension();
    printf("test_auth_and_product: ALL PASS\n");
    return 0;
}