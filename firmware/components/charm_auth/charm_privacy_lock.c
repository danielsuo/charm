/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_auth.h"

charm_privacy_mode_t charm_privacy_decode_inputs(uint16_t pca_inputs)
{
    /* Active-low switch poles on U15 P1.4 (LOCK_N) and P1.5 (MICOFF_N).
     * LOCK takes priority if both poles ever read low simultaneously. */
    bool lock_low = ((pca_inputs & CHARM_EXP_SW3_LOCK_N) == 0u);
    bool micoff_low = ((pca_inputs & CHARM_EXP_SW3_MICOFF_N) == 0u);
    if (lock_low) {
        return CHARM_PRIVACY_LOCK;
    }
    if (micoff_low) {
        return CHARM_PRIVACY_MIC_OFF;
    }
    return CHARM_PRIVACY_LIVE;
}

charm_privacy_policy_t charm_privacy_policy(charm_privacy_mode_t mode)
{
    charm_privacy_policy_t pol = {
        .mode = mode,
        .mic_allowed = (mode == CHARM_PRIVACY_LIVE),
        .talk_allowed = (mode == CHARM_PRIVACY_LIVE),
        .snap_allowed = (mode != CHARM_PRIVACY_LOCK),
        .force_locked = (mode == CHARM_PRIVACY_LOCK),
    };
    return pol;
}

esp_err_t charm_privacy_poll(charm_exp_t *exp, charm_privacy_policy_t *out_policy)
{
    if (!out_policy) {
        return ESP_ERR_INVALID_ARG;
    }
    /* Rev A.1d (P2-FW-2): Fail-closed to CHARM_PRIVACY_LOCK on missing/uninitialized
     * expander or I2C read fault so callers never fall through to LIVE/unmuted. */
    *out_policy = charm_privacy_policy(CHARM_PRIVACY_LOCK);
    if (!exp || !exp->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    uint16_t inputs = 0;
    esp_err_t err = charm_exp_read_inputs(exp, &inputs);
    if (err != ESP_OK) {
        return err;
    }
    *out_policy = charm_privacy_policy(charm_privacy_decode_inputs(inputs));
    return ESP_OK;
}
