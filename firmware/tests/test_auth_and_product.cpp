/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Host unit tests for:
 *  - SW3 3-position privacy lock state machine + SPI3 FP1 >= 2s cooldown invariant
 *  - Unified charm_auth (real SDK muse_passcode_core.c + FP1 + 5-failure PIN fallback)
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
#include "charm_fingerprint.h"
#include "charm_sdcard_queue.h"
#include "expander_pca9535.h"
#include "muse_passcode_core.h"
#include "spi3_bus.h"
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

/* --- Top-edge SPI3 Fingerprint Mock --- */
struct FpMock {
    uint8_t rx_queue[512] = {0};
    size_t rx_len = 0;
    size_t rx_off = 0;
    uint32_t total_delay_ms = 0;
};

static void fp_queue_resp(FpMock *m, uint8_t opcode, uint8_t status,
                          const uint8_t *payload, uint8_t plen)
{
    uint8_t *dst = m->rx_queue + m->rx_len;
    assert(m->rx_len + 6u + plen <= sizeof(m->rx_queue));
    dst[0] = static_cast<uint8_t>(CHARM_FP_SPI_SYNC_MAGIC >> 8);
    dst[1] = static_cast<uint8_t>(CHARM_FP_SPI_SYNC_MAGIC & 0xFFu);
    dst[2] = opcode;
    dst[3] = plen;
    dst[4] = status;
    if (plen > 0 && payload) {
        memcpy(&dst[5], payload, plen);
    }
    uint8_t crc = 0;
    for (size_t i = 0; i < static_cast<size_t>(5u + plen); i++) {
        crc ^= dst[i];
    }
    dst[5u + plen] = crc;
    m->rx_len += static_cast<size_t>(6u + plen);
}

static void fp_queue_verify_result(FpMock *m, bool matched)
{
    const uint8_t match_ok[4] = {0x00u, 0x02u, 0x00u, 0xC8u};
    fp_queue_resp(m, CHARM_FP_OP_CAPTURE_IMG, 0x00u, nullptr, 0);
    if (matched) {
        fp_queue_resp(m, CHARM_FP_OP_VERIFY_SLOT, 0x00u, match_ok, 4);
    } else {
        fp_queue_resp(m, CHARM_FP_OP_VERIFY_SLOT, 0x09u, nullptr, 0);
    }
}

static esp_err_t fp_spi_xfer(void *ctx, const uint8_t *tx, uint8_t *rx, size_t len)
{
    (void)tx;
    auto *m = static_cast<FpMock *>(ctx);
    if (rx) {
        if (m->rx_off + len > m->rx_len) {
            return ESP_ERR_TIMEOUT;
        }
        memcpy(rx, m->rx_queue + m->rx_off, len);
        m->rx_off += len;
    }
    return ESP_OK;
}

static bool fp_irq_active(void *ctx)
{
    (void)ctx;
    return true;
}

static int64_t s_now_ms = 10000;
static int64_t fp_now_ms(void *ctx)
{
    (void)ctx;
    return s_now_ms;
}

static void fp_delay_ms(void *ctx, uint32_t ms)
{
    auto *m = static_cast<FpMock *>(ctx);
    m->total_delay_ms += ms;
    s_now_ms += ms;
}

static void init_enrolled_record(muse_pass_rec_t *rec, const char *digits)
{
    muse_pass_t tmp;
    muse_pass_init(&tmp, nullptr, 0);
    uint8_t salt[MUSE_PASS_SALT_LEN] = {
        1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
    };
    assert(muse_pass_set(&tmp, digits, salt, test_sha256));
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

    /* 2. Init PCA9535 + SPI3 + FP1 + unified auth */
    AuthPcaMock pca;
    charm_i2c_ops_t ops = { pca_write, pca_write_read, &pca };
    charm_exp_t exp;
    assert(charm_exp_init(&exp, &ops, CHARM_I2C_ADDR_PCA9535) == ESP_OK);
    assert(charm_spi3_init() == ESP_OK);

    FpMock fp_mock;
    charm_fp_transport_t fp_tr = {
        fp_spi_xfer,
        nullptr,
        fp_irq_active,
        fp_now_ms,
        fp_delay_ms,
        &fp_mock,
    };
    charm_fp_t fp;
    assert(charm_fp_init(&fp, &exp, &fp_tr) == ESP_OK);

    muse_pass_rec_t rec;
    init_enrolled_record(&rec, "1357");

    charm_auth_t auth;
    assert(charm_auth_init(&auth, &fp, &rec, false, 1000, test_sha256) == ESP_OK);
    assert(charm_auth_is_locked(&auth));

    /* SW3 = LOCK blocks FP1 and keeps session locked */
    charm_auth_apply_privacy(&auth, CHARM_PRIVACY_LOCK);
    assert(charm_auth_is_locked(&auth));
    assert(!charm_auth_fp_allowed(&auth, 2000));
    charm_fp_match_t match = {};
    assert(charm_auth_try_fingerprint(&auth, &match, 500, 2000) == ESP_ERR_NOT_SUPPORTED);

    /* SW3 = MIC_OFF allows FP1 unlock & powers down FP_PWR_EN afterwards */
    charm_auth_apply_privacy(&auth, CHARM_PRIVACY_MIC_OFF);
    assert(charm_auth_fp_allowed(&auth, 3000));
    fp_queue_verify_result(&fp_mock, true);
    assert(charm_auth_try_fingerprint(&auth, &match, 500, 3000) == ESP_OK);
    assert(match.matched && !charm_auth_is_locked(&auth));
    assert((charm_exp_get_output_shadow(&exp) & CHARM_EXP_FP_PWR_EN) == 0u);

    /* 3. Five wrong PIN attempts -> MUSE_PASS_WAIT backoff from real muse_passcode_core.c */
    muse_pass_lock_now(&auth.pass);
    assert(charm_auth_is_locked(&auth));
    for (int i = 0; i < 4; i++) {
        assert(charm_auth_try_pin(&auth, "0000", 100000 + (int64_t)i * 1000) == MUSE_PASS_WRONG);
    }
    assert(charm_auth_try_pin(&auth, "0000", 105000) == MUSE_PASS_WAIT);
    /* Active PIN backoff must ALSO block fingerprint unlock so FP cannot bypass lockout */
    assert(!charm_auth_fp_allowed(&auth, 106000));
    assert(charm_auth_try_fingerprint(&auth, &match, 500, 106000) == ESP_ERR_NOT_SUPPORTED);
    assert(charm_auth_try_pin(&auth, "1357", 106000) == MUSE_PASS_WAITING);
    /* Wait 30 s for backoff to expire */
    assert(charm_auth_try_pin(&auth, "1357", 136000) == MUSE_PASS_RIGHT);
    assert(!charm_auth_is_locked(&auth));

    /* 4. Five failed FP1 touches -> require PIN fallback */
    muse_pass_lock_now(&auth.pass);
    for (unsigned i = 0; i < CHARM_FP_MAX_FAILS_BEFORE_PIN; i++) {
        fp_queue_verify_result(&fp_mock, false);
        assert(charm_auth_try_fingerprint(&auth, &match, 500, 150000 + (int64_t)i * 3000) == ESP_ERR_NOT_FOUND);
    }
    assert(auth.fp_fallback_pin_required);
    assert(fp_mock.total_delay_ms >= 5u * 2000u);
    assert(!charm_auth_fp_allowed(&auth, 170000));
    assert(charm_auth_try_fingerprint(&auth, &match, 500, 170000) == ESP_ERR_NOT_SUPPORTED);
    /* Valid PIN clears fp_fallback_pin_required */
    assert(charm_auth_try_pin(&auth, "1357", 206000) == MUSE_PASS_RIGHT);
    assert(!auth.fp_fallback_pin_required);

    /* 5. Sensitive reset (charm.wipe) requires valid PIN */
    assert(charm_auth_authorize_sensitive_reset(&auth, "9999", 210000) == ESP_ERR_INVALID_STATE);
    assert(charm_auth_authorize_sensitive_reset(&auth, "1357", 211000) == ESP_OK);

    charm_fp_deinit(&fp);
    charm_spi3_deinit();
    charm_exp_deinit(&exp);
}

static int64_t s_test_now_ms = 10000;
static int64_t test_now_ms()
{
    return s_test_now_ms;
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
    init_enrolled_record(&rec, "2468");

    charm_auth_t auth;
    assert(charm_auth_init(&auth, nullptr, &rec, false, 1000, test_sha256) == ESP_OK);

    static const uint8_t fake_jpeg[] = {0xFFu, 0xD8u, 0xFFu, 0xE0u, 0x11u, 0x22u, 0xFFu, 0xD9u};
    CamMock cam_mock{fake_jpeg, sizeof(fake_jpeg)};
    charm_cam_transport_t cam_tr = { cam_capture_jpeg, cam_delay_ms, &cam_mock };
    charm_camera_t cam;
    assert(charm_camera_init(&cam, &exp, &exp2, &cam_tr) == ESP_OK);

    char tmpl[] = "/tmp/charm_pc_q_XXXXXX";
    char *dir = mkdtemp(tmpl);
    assert(dir != nullptr);
    charm_sdcard_queue_t q;
    assert(charm_sdcard_queue_init(&q, dir, 4) == ESP_OK);

    charm_product_control_bind(&radio, &auth, &q, &cam, test_now_ms);

    cJSON *cmds = cJSON_CreateObject();
    PRODUCT_CONTROL_REGISTER_COMMANDS(cmds);
    assert(cJSON_GetObjectItem(cmds, "charm.status") != nullptr);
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