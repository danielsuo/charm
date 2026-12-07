/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Unified authentication & privacy state machine for Charm v5:
 *   - SW3 3-position privacy slide switch (LOCK / LIVE / MIC-OFF)
 *   - Upstream muse_passcode_core (4-digit salted SHA-256 PIN + exponential backoff)
 *   - R502-A FP1 fingerprint unlock (bypasses PIN on match; 5 failures -> PIN fallback)
 *   - PIN-gated sensitive resets (pairing erase / factory wipe)
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm.h"
#include "charm_fingerprint.h"
#include "expander_pca9535.h"
#include "muse_passcode_core.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_FP_MAX_FAILS_BEFORE_PIN 5u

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
    muse_pass_t pass;
    muse_pass_sha256_t sha256_fn;
    charm_fp_t *fp;
    charm_privacy_mode_t privacy;
    uint8_t fp_fail_streak;
    bool fp_fallback_pin_required;
    bool session_unlocked;
    bool initialized;
} charm_auth_t;

/* Pure SW3 decoding & policy derivation (host-testable). */
charm_privacy_mode_t charm_privacy_decode_inputs(uint16_t pca_inputs);
charm_privacy_policy_t charm_privacy_policy(charm_privacy_mode_t mode);
esp_err_t charm_privacy_poll(charm_exp_t *exp, charm_privacy_policy_t *out_policy);

/* Auth lifecycle & unlock flows. */
esp_err_t charm_auth_init(charm_auth_t *auth,
                          charm_fp_t *fp,
                          const muse_pass_rec_t *stored_rec,
                          bool unreadable_rec,
                          int64_t now_ms,
                          muse_pass_sha256_t sha256_fn);

void charm_auth_apply_privacy(charm_auth_t *auth, charm_privacy_mode_t mode);
bool charm_auth_is_locked(const charm_auth_t *auth);
bool charm_auth_fp_allowed(const charm_auth_t *auth, int64_t now_ms);

/* Attempt unlock via R502-A FP1; powers off FP1 after attempt. */
esp_err_t charm_auth_try_fingerprint(charm_auth_t *auth,
                                     charm_fp_match_t *out_match,
                                     uint32_t timeout_ms,
                                     int64_t now_ms);

/* Attempt unlock via 4-digit PIN (backed by muse_pass_check). */
muse_pass_result_t charm_auth_try_pin(charm_auth_t *auth,
                                      const char digits[MUSE_PASS_DIGITS],
                                      int64_t now_ms);

/* Sensitive reset guard: requires valid PIN if passcode is enabled, or unlocked LIVE state. */
esp_err_t charm_auth_authorize_sensitive_reset(charm_auth_t *auth,
                                               const char digits[MUSE_PASS_DIGITS],
                                               int64_t now_ms);

#ifdef __cplusplus
}
#endif
