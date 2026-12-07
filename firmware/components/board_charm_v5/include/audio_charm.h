/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * I2S0 duplex audio HAL for Charm v5:
 *   - Speaker: MAX98357AETE+T (DOUT=GPIO45, BCLK=GPIO39, LRCLK=GPIO40, SD_MODE=PCA9535 P1.0)
 *   - Mic:     ICS-43434 (DIN=GPIO46, shared BCLK=GPIO39, shared LRCLK=GPIO40)
 *
 * Enforces strict amp-gate sequencing: PCA9535 AMP_SD_N is raised ONLY AFTER
 * I2S0 clocks stabilize, and lowered BEFORE sleeping/closing I2S0 to eliminate pop.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm.h"
#include "expander_pca9535.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    uint32_t sample_rate_hz;
    bool initialized;
    bool amp_enabled;
    charm_exp_t *exp;
} charm_audio_t;

esp_err_t charm_audio_init(charm_audio_t *audio, charm_exp_t *exp, uint32_t sample_rate_hz);
void charm_audio_deinit(charm_audio_t *audio);

esp_err_t charm_audio_set_amp_enabled(charm_audio_t *audio, bool enabled);
esp_err_t charm_audio_write(charm_audio_t *audio, const int16_t *pcm, size_t samples,
                            size_t *bytes_written, uint32_t timeout_ms);
esp_err_t charm_audio_read(charm_audio_t *audio, int32_t *raw24, size_t frames,
                           size_t *bytes_read, uint32_t timeout_ms);

#ifdef __cplusplus
}
#endif
