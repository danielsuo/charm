/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Unified authentication & proximity security state machine for Charm Rev A:
 *   - SW3 3-position privacy slide switch (LOCK / LIVE / MIC-OFF)
 *   - 3x3 Android-style swipe pattern lock (salted SHA-256 + backoff)
 *   - Upstream muse_passcode_core 4-digit PIN fallback (+ exponential backoff)
 *   - BLE bonded-phone proximity auto-unlock (-72/-82 dBm hysteresis, 10 s debounce)
 *   - BMI270 IMU motion-hold (stays unlocked while carried; locks after still timeout)
 *   - PIN/Pattern-gated sensitive resets (pairing erase / factory wipe)
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm.h"
#include "charm_pattern.h"
#include "expander_pca9535.h"
#include "muse_passcode_core.h"

#ifdef __cplusplus
extern "C" {
#endif

#ifndef CONFIG_CHARM_BLE_UNLOCK_RSSI_DBM
#define CONFIG_CHARM_BLE_UNLOCK_RSSI_DBM (-72)
#endif
#ifndef CONFIG_CHARM_BLE_LOCK_RSSI_DBM
#define CONFIG_CHARM_BLE_LOCK_RSSI_DBM (-82)
#endif
#ifndef CONFIG_CHARM_BLE_RSSI_DEBOUNCE_MS
#define CONFIG_CHARM_BLE_RSSI_DEBOUNCE_MS 10000
#endif
#ifndef CONFIG_CHARM_IMU_STILL_LOCK_SEC
#define CONFIG_CHARM_IMU_STILL_LOCK_SEC 300
#endif

typedef enum {
    CHARM_PRIVACY_LIVE = 0,     /* SW3 Pos2: P1.4=1, P1.5=1 -> mic live, buttons active */
    CHARM_PRIVACY_MIC_OFF = 1,  /* SW3 Pos3: P1.5=0, P1.4=1 -> mic hardware-cut */
    CHARM_PRIVACY_LOCK = 2,     /* SW3 Pos1: P1.4=0 -> mic cut + TALK/SNAP disabled + locked */
} charm_privacy_mode_t;

typedef struct {
    charm_privacy_mode_t mode;
    bool mic_allowed;
    bool talk_allowed;
    bool snap_allowed;
    bool force_locked;
} charm_privacy_policy_t;

typedef struct {
    bool enabled;
    bool link_secure;
    bool nearby;
    bool low_rssi_pending;
    int8_t last_rssi_dbm;
    int8_t unlock_rssi_dbm;
    int8_t lock_rssi_dbm;
    uint32_t debounce_ms;
    int64_t low_rssi_since_ms;
} charm_ble_prox_t;

typedef struct {
    bool enabled;
    bool still_locked;
    int64_t last_motion_ms;
    int64_t still_timeout_ms;
} charm_imu_hold_t;

typedef struct {
    charm_pattern_t pattern;
    muse_pass_t pass;
    muse_pass_sha256_t sha256_fn;
    charm_privacy_mode_t privacy;
    charm_ble_prox_t ble;
    charm_imu_hold_t imu;
    bool manual_lock_hold;
    bool session_unlocked;
    bool initialized;
} charm_auth_t;

/* Pure SW3 decoding & policy derivation (host-testable). */
charm_privacy_mode_t charm_privacy_decode_inputs(uint16_t pca_inputs);
charm_privacy_policy_t charm_privacy_policy(charm_privacy_mode_t mode);
esp_err_t charm_privacy_poll(charm_exp_t *exp, charm_privacy_policy_t *out_policy);

/* Auth lifecycle & unlock flows. */
esp_err_t charm_auth_init(charm_auth_t *auth,
                          const charm_pattern_rec_t *stored_pattern,
                          bool unreadable_pattern,
                          const muse_pass_rec_t *stored_pin,
                          bool unreadable_pin,
                          int64_t now_ms,
                          muse_pass_sha256_t sha256_fn);

void charm_auth_apply_privacy(charm_auth_t *auth, charm_privacy_mode_t mode);
void charm_auth_lock_now(charm_auth_t *auth);
bool charm_auth_is_locked(const charm_auth_t *auth);
bool charm_auth_has_credential(const charm_auth_t *auth);

/* BLE paired-phone proximity auto-unlock with hysteresis + debounce. */
void charm_auth_ble_set_enabled(charm_auth_t *auth, bool enabled);
void charm_auth_ble_update(charm_auth_t *auth, bool link_secure, int8_t rssi_dbm, int64_t now_ms);

/* BMI270 IMU motion-hold (stays unlocked while carried; auto-locks when still + no BLE). */
void charm_auth_imu_set_enabled(charm_auth_t *auth, bool enabled);
void charm_auth_imu_tick(charm_auth_t *auth, bool is_moving, int64_t now_ms);

/* Pattern & PIN unlock attempts. */
charm_pattern_result_t charm_auth_try_pattern(charm_auth_t *auth,
                                              const uint8_t *nodes,
                                              size_t len,
                                              int64_t now_ms);

muse_pass_result_t charm_auth_try_pin(charm_auth_t *auth,
                                      const char digits[MUSE_PASS_DIGITS],
                                      int64_t now_ms);

/* Sensitive reset guard: requires valid PIN or Pattern if enabled, else unlocked LIVE state. */
esp_err_t charm_auth_authorize_sensitive_reset(charm_auth_t *auth,
                                               const char digits[MUSE_PASS_DIGITS],
                                               const uint8_t *pattern_nodes,
                                               size_t pattern_len,
                                               int64_t now_ms);

#ifdef __cplusplus
}
#endif
