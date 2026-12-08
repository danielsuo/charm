/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_auth.h"

#include <string.h>

static bool any_backoff_active(const charm_auth_t *auth, int64_t now_ms)
{
    return charm_pattern_wait_left_ms(&auth->pattern, now_ms) > 0 ||
           muse_pass_wait_left_ms(&auth->pass, now_ms) > 0;
}

static bool any_unreadable(const charm_auth_t *auth)
{
    return auth->pattern.unreadable || auth->pass.unreadable;
}

static void mark_session_unlocked(charm_auth_t *auth, int64_t now_ms)
{
    auth->session_unlocked = true;
    auth->pattern.locked = false;
    auth->pass.locked = false;
    auth->manual_lock_hold = false;
    auth->imu.still_locked = false;
    auth->imu.last_motion_ms = now_ms;
}

static void mark_session_locked(charm_auth_t *auth)
{
    auth->session_unlocked = false;
    charm_pattern_lock_now(&auth->pattern);
    muse_pass_lock_now(&auth->pass);
}

esp_err_t charm_auth_init(charm_auth_t *auth,
                          const charm_pattern_rec_t *stored_pattern,
                          bool unreadable_pattern,
                          const muse_pass_rec_t *stored_pin,
                          bool unreadable_pin,
                          int64_t now_ms,
                          muse_pass_sha256_t sha256_fn)
{
    if (!auth || !sha256_fn) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(auth, 0, sizeof(*auth));
    auth->sha256_fn = sha256_fn;
    auth->privacy = CHARM_PRIVACY_LIVE;

    if (unreadable_pattern) {
        charm_pattern_init_unreadable(&auth->pattern);
    } else {
        charm_pattern_init(&auth->pattern, stored_pattern, now_ms);
    }

    if (unreadable_pin) {
        muse_pass_init_unreadable(&auth->pass);
    } else {
        muse_pass_init(&auth->pass, stored_pin, now_ms);
    }

    auth->ble.enabled = true;
    auth->ble.unlock_rssi_dbm = (int8_t)CONFIG_CHARM_BLE_UNLOCK_RSSI_DBM;
    auth->ble.lock_rssi_dbm = (int8_t)CONFIG_CHARM_BLE_LOCK_RSSI_DBM;
    auth->ble.debounce_ms = (uint32_t)CONFIG_CHARM_BLE_RSSI_DEBOUNCE_MS;
    auth->ble.last_rssi_dbm = -127;

    auth->imu.enabled = true;
    auth->imu.last_motion_ms = now_ms;
    auth->imu.still_timeout_ms = (int64_t)CONFIG_CHARM_IMU_STILL_LOCK_SEC * 1000;

    auth->session_unlocked = !charm_auth_has_credential(auth) && !any_unreadable(auth);
    auth->initialized = true;
    return ESP_OK;
}

bool charm_auth_has_credential(const charm_auth_t *auth)
{
    if (!auth) {
        return false;
    }
    return auth->pattern.rec.on != 0u || auth->pass.rec.on != 0u;
}

void charm_auth_apply_privacy(charm_auth_t *auth, charm_privacy_mode_t mode)
{
    if (!auth || !auth->initialized) {
        return;
    }
    auth->privacy = mode;
    if (mode == CHARM_PRIVACY_LOCK) {
        auth->manual_lock_hold = true;
        mark_session_locked(auth);
    } else if (!charm_auth_has_credential(auth) && !any_unreadable(auth)) {
        auth->manual_lock_hold = false;
        auth->session_unlocked = true;
    }
}

void charm_auth_lock_now(charm_auth_t *auth)
{
    if (!auth || !auth->initialized) {
        return;
    }
    auth->manual_lock_hold = true;
    mark_session_locked(auth);
}

bool charm_auth_is_locked(const charm_auth_t *auth)
{
    if (!auth || !auth->initialized) {
        return true;
    }
    if (auth->privacy == CHARM_PRIVACY_LOCK || any_unreadable(auth)) {
        return true;
    }
    return !auth->session_unlocked;
}

void charm_auth_ble_set_enabled(charm_auth_t *auth, bool enabled)
{
    if (!auth || !auth->initialized) {
        return;
    }
    auth->ble.enabled = enabled;
    if (!enabled) {
        auth->ble.link_secure = false;
        auth->ble.nearby = false;
        auth->ble.low_rssi_pending = false;
        auth->ble.low_rssi_since_ms = 0;
    }
}

void charm_auth_ble_update(charm_auth_t *auth, bool link_secure, int8_t rssi_dbm, int64_t now_ms)
{
    if (!auth || !auth->initialized || !auth->ble.enabled) {
        return;
    }
    auth->ble.link_secure = link_secure;
    auth->ble.last_rssi_dbm = rssi_dbm;

    if (!link_secure) {
        auth->ble.nearby = false;
        auth->ble.low_rssi_pending = false;
        auth->ble.low_rssi_since_ms = 0;
        /* Leaving link range clears an explicit manual lock hold so returning re-arms auto-unlock. */
        if (auth->privacy != CHARM_PRIVACY_LOCK) {
            auth->manual_lock_hold = false;
        }
        return;
    }

    if (rssi_dbm >= auth->ble.unlock_rssi_dbm) {
        auth->ble.nearby = true;
        auth->ble.low_rssi_pending = false;
        auth->ble.low_rssi_since_ms = 0;
        auth->imu.last_motion_ms = now_ms;
        if (auth->privacy != CHARM_PRIVACY_LOCK && !auth->manual_lock_hold &&
            !any_unreadable(auth) && !any_backoff_active(auth, now_ms)) {
            mark_session_unlocked(auth, now_ms);
        }
    } else if (rssi_dbm < auth->ble.lock_rssi_dbm) {
        if (auth->ble.nearby) {
            if (!auth->ble.low_rssi_pending) {
                auth->ble.low_rssi_pending = true;
                auth->ble.low_rssi_since_ms = now_ms;
            }
            if ((now_ms - auth->ble.low_rssi_since_ms) >= (int64_t)auth->ble.debounce_ms) {
                auth->ble.nearby = false;
                auth->ble.low_rssi_pending = false;
                auth->ble.low_rssi_since_ms = 0;
                if (auth->privacy != CHARM_PRIVACY_LOCK) {
                    auth->manual_lock_hold = false;
                }
            }
        } else if (auth->privacy != CHARM_PRIVACY_LOCK) {
            auth->manual_lock_hold = false;
        }
    } else {
        /* Inside hysteresis band [lock_rssi_dbm, unlock_rssi_dbm): preserve nearby, clear dip timer. */
        auth->ble.low_rssi_pending = false;
        auth->ble.low_rssi_since_ms = 0;
    }
}

void charm_auth_imu_set_enabled(charm_auth_t *auth, bool enabled)
{
    if (!auth || !auth->initialized) {
        return;
    }
    auth->imu.enabled = enabled;
}

void charm_auth_imu_tick(charm_auth_t *auth, bool is_moving, int64_t now_ms)
{
    if (!auth || !auth->initialized || !auth->imu.enabled) {
        return;
    }
    if (is_moving) {
        auth->imu.last_motion_ms = now_ms;
        auth->imu.still_locked = false;
        return;
    }
    if (!auth->session_unlocked || auth->ble.nearby || !charm_auth_has_credential(auth)) {
        return;
    }
    if ((now_ms - auth->imu.last_motion_ms) >= auth->imu.still_timeout_ms) {
        mark_session_locked(auth);
        auth->imu.still_locked = true;
    }
}

charm_pattern_result_t charm_auth_try_pattern(charm_auth_t *auth,
                                              const uint8_t *nodes,
                                              size_t len,
                                              int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return CHARM_PATTERN_WRONG;
    }
    charm_pattern_result_t res =
        charm_pattern_check(&auth->pattern, nodes, len, now_ms, auth->sha256_fn);
    if (res == CHARM_PATTERN_RIGHT && auth->privacy != CHARM_PRIVACY_LOCK) {
        mark_session_unlocked(auth, now_ms);
    }
    return res;
}

muse_pass_result_t charm_auth_try_pin(charm_auth_t *auth,
                                      const char digits[MUSE_PASS_DIGITS],
                                      int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return MUSE_PASS_WRONG;
    }
    muse_pass_result_t res = muse_pass_check(&auth->pass, digits, now_ms, auth->sha256_fn);
    if (res == MUSE_PASS_RIGHT && auth->privacy != CHARM_PRIVACY_LOCK) {
        mark_session_unlocked(auth, now_ms);
    }
    return res;
}

esp_err_t charm_auth_authorize_sensitive_reset(charm_auth_t *auth,
                                               const char digits[MUSE_PASS_DIGITS],
                                               const uint8_t *pattern_nodes,
                                               size_t pattern_len,
                                               int64_t now_ms)
{
    if (!auth || !auth->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (auth->privacy == CHARM_PRIVACY_LOCK) {
        return ESP_ERR_INVALID_STATE;
    }
    if (auth->pass.rec.on) {
        if (digits) {
            return (charm_auth_try_pin(auth, digits, now_ms) == MUSE_PASS_RIGHT)
                       ? ESP_OK
                       : ESP_ERR_INVALID_STATE;
        }
        if (auth->pattern.rec.on && pattern_nodes) {
            return (charm_auth_try_pattern(auth, pattern_nodes, pattern_len, now_ms) ==
                    CHARM_PATTERN_RIGHT)
                       ? ESP_OK
                       : ESP_ERR_INVALID_STATE;
        }
        return ESP_ERR_INVALID_ARG;
    }
    if (auth->pattern.rec.on) {
        if (!pattern_nodes) {
            return ESP_ERR_INVALID_ARG;
        }
        return (charm_auth_try_pattern(auth, pattern_nodes, pattern_len, now_ms) ==
                CHARM_PATTERN_RIGHT)
                   ? ESP_OK
                   : ESP_ERR_INVALID_STATE;
    }
    return auth->session_unlocked ? ESP_OK : ESP_ERR_INVALID_STATE;
}
