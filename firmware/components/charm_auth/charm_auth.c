/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_auth.h"

#include <string.h>

esp_err_t charm_auth_init(charm_auth_t *auth,
                          charm_fp_t *fp,
                          const muse_pass_rec_t *stored_rec,
                          bool unreadable_rec,
                          int64_t now_ms,
                          muse_pass_sha256_t sha256_fn)
{
    if (!auth || !sha256_fn) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(auth, 0, sizeof(*auth));
    auth->fp = fp;
    auth->sha256_fn = sha256_fn;
    auth->privacy = CHARM_PRIVACY_LIVE;

    if (unreadable_rec) {
        muse_pass_init_unreadable(&auth->pass);
    } else {
        muse_pass_init(&auth->pass, stored_rec, now_ms);
    }

    auth->session_unlocked = !auth->pass.locked;
    auth->initialized = true;
    return ESP_OK;
}

void charm_auth_apply_privacy(charm_auth_t *auth, charm_privacy_mode_t mode)
{
    if (!auth || !auth->initialized) {
        return;
    }
    auth->privacy = mode;
    if (mode == CHARM_PRIVACY_LOCK) {
        auth->session_unlocked = false;
        muse_pass_lock_now(&auth->pass);
    } else if (!auth->pass.rec.on && !auth->pass.unreadable) {
        auth->session_unlocked = true;
    }
}

bool charm_auth_is_locked(const charm_auth_t *auth)
{
    if (!auth || !auth->initialized) {
        return true;
    }
    if (auth->privacy == CHARM_PRIVACY_LOCK) {
        return true;
    }
    return auth->pass.locked || !auth->session_unlocked;
}

bool charm_auth_fp_allowed(const charm_auth_t *auth, int64_t now_ms)
{
    if (!auth || !auth->initialized || !auth->fp) {
        return false;
    }
    if (auth->privacy == CHARM_PRIVACY_LOCK) {
        return false;
    }
    if (auth->fp_fallback_pin_required || auth->pass.unreadable) {
        return false;
    }
    /* Do not allow fingerprint unlock to bypass active PIN brute-force backoff. */
    if (muse_pass_wait_left_ms(&auth->pass, now_ms) > 0) {
        return false;
    }
    return true;
}

esp_err_t charm_auth_try_fingerprint(charm_auth_t *auth,
                                     charm_fp_match_t *out_match,
                                     uint32_t timeout_ms,
                                     int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!charm_auth_fp_allowed(auth, now_ms)) {
        return ESP_ERR_NOT_SUPPORTED;
    }

    charm_fp_match_t local = {0};
    esp_err_t err = charm_fp_verify(auth->fp, &local, timeout_ms);
    /* Always power down R502-A after an unlock attempt. */
    (void)charm_fp_set_power(auth->fp, false);
    if (out_match) {
        *out_match = local;
    }

    if (err == ESP_OK && local.matched) {
        auth->fp_fail_streak = 0;
        auth->fp_fallback_pin_required = false;
        auth->pass.locked = false;
        auth->pass.rec.tries = 0;
        auth->pass.rec.wait_level = 0;
        auth->pass.wait_until_ms = 0;
        auth->session_unlocked = true;
        return ESP_OK;
    }

    auth->fp_fail_streak++;
    if (auth->fp_fail_streak >= CHARM_FP_MAX_FAILS_BEFORE_PIN) {
        auth->fp_fallback_pin_required = true;
    }
    return (err == ESP_OK) ? ESP_ERR_NOT_FOUND : err;
}

muse_pass_result_t charm_auth_try_pin(charm_auth_t *auth,
                                      const char digits[MUSE_PASS_DIGITS],
                                      int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return MUSE_PASS_WRONG;
    }
    muse_pass_result_t res = muse_pass_check(&auth->pass, digits, now_ms, auth->sha256_fn);
    if (res == MUSE_PASS_RIGHT) {
        auth->fp_fail_streak = 0;
        auth->fp_fallback_pin_required = false;
        if (auth->privacy != CHARM_PRIVACY_LOCK) {
            auth->session_unlocked = true;
        }
    }
    return res;
}

esp_err_t charm_auth_authorize_sensitive_reset(charm_auth_t *auth,
                                               const char digits[MUSE_PASS_DIGITS],
                                               int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (auth->privacy == CHARM_PRIVACY_LOCK) {
        return ESP_ERR_INVALID_STATE;
    }
    if (auth->pass.rec.on) {
        if (!digits) {
            return ESP_ERR_INVALID_ARG;
        }
        muse_pass_result_t res = charm_auth_try_pin(auth, digits, now_ms);
        return (res == MUSE_PASS_RIGHT) ? ESP_OK : ESP_ERR_INVALID_STATE;
    }
    return auth->session_unlocked ? ESP_OK : ESP_ERR_INVALID_STATE;
}
