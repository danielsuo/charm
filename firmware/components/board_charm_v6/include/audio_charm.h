/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * I2S0 duplex audio HAL for Charm v6:
 *   - Speaker: U9 MAX98357AETE+T (DOUT=GPIO43, BCLK=GPIO40, WS=GPIO41, SD_MODE=PCA9535 P1.0)
 *   - Mic:     MK1 ICS-43434 (DIN=GPIO42, shared BCLK=GPIO40, shared WS=GPIO41)
 *
 * Enforces strict amp-gate sequencing: PCA9535 AMP_SD_N is raised ONLY AFTER
 * I2S0 clocks stabilize, and lowered BEFORE sleeping/closing I2S0 to eliminate pop.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "expander_pca9535.h"

#if defined(ESP_PLATFORM)
#include "esp_codec_dev.h"
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* ICS-43434 (DS-000069) startup wake/settling discard window after BCLK/VDD rise. */
#define CHARM_MIC_WAKE_DISCARD_MS    50u

typedef struct {
    uint32_t sample_rate_hz;
    uint32_t mic_discard_frames; /* Remaining stereo frames to zero after mic/clock wake */
    bool initialized;
    bool amp_enabled;
    bool mic_muted;
    bool tx_clk_enabled;
    bool rx_clk_enabled;
    charm_exp_t *exp;
} charm_audio_t;

uint32_t charm_audio_mic_startup_discard_frames(uint32_t sample_rate_hz);

esp_err_t charm_audio_init(charm_audio_t *audio, charm_exp_t *exp, uint32_t sample_rate_hz);
void charm_audio_deinit(charm_audio_t *audio);

esp_err_t charm_audio_set_amp_enabled(charm_audio_t *audio, bool enabled);
void charm_audio_set_mic_muted(charm_audio_t *audio, bool muted);
esp_err_t charm_audio_write(charm_audio_t *audio, const int16_t *pcm, size_t samples,
                            size_t *bytes_written, uint32_t timeout_ms);
esp_err_t charm_audio_read(charm_audio_t *audio, int32_t *raw24, size_t frames,
                           size_t *bytes_read, uint32_t timeout_ms);

#if defined(ESP_PLATFORM)
esp_err_t charm_audio_muse_codec_init(charm_audio_t *audio,
                                      esp_codec_dev_handle_t *spk,
                                      esp_codec_dev_handle_t *mic);
void charm_audio_muse_set_mic_gain(esp_codec_dev_handle_t mic, int db);
#endif

#ifdef __cplusplus
}
#endif
