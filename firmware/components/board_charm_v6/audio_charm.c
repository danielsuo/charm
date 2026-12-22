/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "audio_charm.h"

#include <math.h>
#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/i2s_std.h"
#include "esp_codec_dev_defaults.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.audio";
static i2s_chan_handle_t s_tx_chan = NULL;
static i2s_chan_handle_t s_rx_chan = NULL;
static charm_audio_t *s_codec_audio = NULL;
static int32_t s_mic_dc[2] = {0, 0};
static int s_mic_gain_q8 = 256;
#endif

esp_err_t charm_audio_init(charm_audio_t *audio, charm_exp_t *exp, uint32_t sample_rate_hz)
{
    if (!audio || !exp || !exp->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(audio, 0, sizeof(*audio));
    audio->exp = exp;
    audio->sample_rate_hz = sample_rate_hz ? sample_rate_hz : CHARM_AUDIO_SAMPLE_RATE_HZ;

    /* Keep amp muted before I2S clocks are active. */
    esp_err_t err = charm_exp_set_pin(exp, CHARM_EXP_AMP_SD_N, false);
    if (err != ESP_OK) {
        return err;
    }

#if defined(ESP_PLATFORM)
    i2s_chan_config_t chan_cfg = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_0, I2S_ROLE_MASTER);
    chan_cfg.auto_clear = true;
    err = i2s_new_channel(&chan_cfg, &s_tx_chan, &s_rx_chan);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "i2s_new_channel failed: %s", esp_err_to_name(err));
        return err;
    }

    i2s_std_config_t tx_cfg = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(audio->sample_rate_hz),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = CHARM_GPIO_I2S_BCLK,
            .ws = CHARM_GPIO_I2S_WS,
            .dout = CHARM_GPIO_I2S_DOUT,
            .din = CHARM_GPIO_I2S_DIN,
            .invert_flags = { .mclk_inv = false, .bclk_inv = false, .ws_inv = false },
        },
    };
    tx_cfg.slot_cfg.slot_bit_width = I2S_SLOT_BIT_WIDTH_32BIT;
    tx_cfg.slot_cfg.ws_width = 32;
    err = i2s_channel_init_std_mode(s_tx_chan, &tx_cfg);
    if (err != ESP_OK) {
        goto fail;
    }

    /* MK1 ICS-43434 outputs 24-bit 2's-complement MSB-first in 32-bit I2S slots (64*fs BCLK, LR=GND Left). */
    i2s_std_config_t rx_cfg = tx_cfg;
    rx_cfg.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO);
    rx_cfg.slot_cfg.slot_bit_width = I2S_SLOT_BIT_WIDTH_32BIT;
    rx_cfg.slot_cfg.ws_width = 32;
    err = i2s_channel_init_std_mode(s_rx_chan, &rx_cfg);
    if (err != ESP_OK) {
        goto fail;
    }
    /* Keep I2S0 TX/RX channels disabled at idle (saves ~2 mA and keeps BCLK/WS quiet
     * until codec_data_enable / charm_audio_write / charm_audio_read activates a stream;
     * U32 TXU0102 I_off isolator also hardware-blocks BCLK/WS into MK1 when SW3 != LIVE). */
#endif

    audio->mic_discard_frames = charm_audio_mic_startup_discard_frames(audio->sample_rate_hz);
    audio->initialized = true;
    return ESP_OK;

#if defined(ESP_PLATFORM)
fail:
    if (s_tx_chan) {
        i2s_del_channel(s_tx_chan);
        s_tx_chan = NULL;
    }
    if (s_rx_chan) {
        i2s_del_channel(s_rx_chan);
        s_rx_chan = NULL;
    }
    return err;
#endif
}

#if defined(ESP_PLATFORM)
static esp_err_t set_i2s_tx_clock(charm_audio_t *audio, bool on)
{
    if (!audio || !s_tx_chan || audio->tx_clk_enabled == on) {
        return ESP_OK;
    }
    esp_err_t err = on ? i2s_channel_enable(s_tx_chan) : i2s_channel_disable(s_tx_chan);
    if (err == ESP_OK) {
        audio->tx_clk_enabled = on;
    }
    return err;
}

static esp_err_t set_i2s_rx_clock(charm_audio_t *audio, bool on)
{
    if (!audio || !s_rx_chan || audio->rx_clk_enabled == on) {
        return ESP_OK;
    }
    esp_err_t err = on ? i2s_channel_enable(s_rx_chan) : i2s_channel_disable(s_rx_chan);
    if (err == ESP_OK) {
        audio->rx_clk_enabled = on;
        if (on) {
            s_mic_dc[0] = 0;
            s_mic_dc[1] = 0;
            audio->mic_discard_frames = charm_audio_mic_startup_discard_frames(audio->sample_rate_hz);
        }
    }
    return err;
}
#endif

uint32_t charm_audio_mic_startup_discard_frames(uint32_t sample_rate_hz)
{
    uint32_t sr = sample_rate_hz ? sample_rate_hz : CHARM_AUDIO_SAMPLE_RATE_HZ;
    return (sr * CHARM_MIC_WAKE_DISCARD_MS + 999u) / 1000u;
}

void charm_audio_deinit(charm_audio_t *audio)
{
    if (!audio || !audio->initialized) {
        return;
    }
    (void)charm_audio_set_amp_enabled(audio, false);
#if defined(ESP_PLATFORM)
    (void)set_i2s_rx_clock(audio, false);
    (void)set_i2s_tx_clock(audio, false);
    if (s_tx_chan) {
        i2s_del_channel(s_tx_chan);
        s_tx_chan = NULL;
    }
    if (s_rx_chan) {
        i2s_del_channel(s_rx_chan);
        s_rx_chan = NULL;
    }
#endif
    audio->initialized = false;
}

esp_err_t charm_audio_set_amp_enabled(charm_audio_t *audio, bool enabled)
{
    if (!audio || !audio->initialized || !audio->exp) {
        return ESP_ERR_INVALID_STATE;
    }
    if (__atomic_load_n(&audio->amp_enabled, __ATOMIC_ACQUIRE) == enabled) {
        return ESP_OK;
    }
#if defined(ESP_PLATFORM)
    if (enabled) {
        /* Pop-free: start I2S0 TX clocks BEFORE lifting U9 MAX98357A SD_MODE#. */
        esp_err_t clk_err = set_i2s_tx_clock(audio, true);
        if (clk_err != ESP_OK) {
            return clk_err;
        }
    }
#endif
    esp_err_t err = charm_exp_set_pin(audio->exp, CHARM_EXP_AMP_SD_N, enabled);
    if (err == ESP_OK) {
        __atomic_store_n(&audio->amp_enabled, enabled, __ATOMIC_RELEASE);
    }
#if defined(ESP_PLATFORM)
    if (!enabled) {
        /* Stop I2S0 TX clocks AFTER pulling SD_MODE# LOW to save idle current. */
        (void)set_i2s_tx_clock(audio, false);
    }
#endif
    return err;
}

void charm_audio_set_mic_muted(charm_audio_t *audio, bool muted)
{
    if (!audio) {
        return;
    }
    if (!audio->mic_muted && muted && audio->rx_clk_enabled) {
#if defined(ESP_PLATFORM)
        /* SW3 entered MUTE/AIRPLANE: gate I2S RX SCK/WS off immediately (paired with U32 buffer). */
        (void)set_i2s_rx_clock(audio, false);
#else
        audio->rx_clk_enabled = false;
#endif
    } else if (audio->mic_muted && !muted) {
        /* SW3 transitioned back to LIVE (Q1 + U32 re-powered MK1): discard 50 ms wake transient. */
        audio->mic_discard_frames = charm_audio_mic_startup_discard_frames(audio->sample_rate_hz);
    }
    audio->mic_muted = muted;
}

#if defined(ESP_PLATFORM)
static int codec_data_enable(const audio_codec_data_if_t *h, esp_codec_dev_type_t type, bool on)
{
    (void)h;
    if (type == ESP_CODEC_DEV_TYPE_OUT && s_codec_audio) {
        return charm_audio_set_amp_enabled(s_codec_audio, on) == ESP_OK
                   ? ESP_CODEC_DEV_OK
                   : ESP_CODEC_DEV_WRITE_FAIL;
    }
    if (type == ESP_CODEC_DEV_TYPE_IN && s_codec_audio) {
        return set_i2s_rx_clock(s_codec_audio, on) == ESP_OK
                   ? ESP_CODEC_DEV_OK
                   : ESP_CODEC_DEV_READ_FAIL;
    }
    return ESP_CODEC_DEV_OK;
}

static int codec_spk_write(const audio_codec_data_if_t *h, uint8_t *data, int size)
{
    (void)h;
    if (!s_tx_chan || !data || size <= 0) {
        return ESP_CODEC_DEV_WRITE_FAIL;
    }
    size_t wrote = 0;
    return i2s_channel_write(s_tx_chan, data, (size_t)size, &wrote, portMAX_DELAY) == ESP_OK
               ? ESP_CODEC_DEV_OK
               : ESP_CODEC_DEV_WRITE_FAIL;
}

static int codec_mic_read(const audio_codec_data_if_t *h, uint8_t *data, int size)
{
    (void)h;
    if (!s_rx_chan || !data || size <= 0) {
        return ESP_CODEC_DEV_READ_FAIL;
    }
    if (s_codec_audio && s_codec_audio->mic_muted) {
        memset(data, 0, (size_t)size);
        vTaskDelay(pdMS_TO_TICKS(10));
        return ESP_CODEC_DEV_OK;
    }
    /* Read 32-bit left-justified 24-bit ICS-43434 stereo slots and downconvert to 16-bit PCM. */
    int16_t *out16 = (int16_t *)data;
    int total_samples = size / (int)sizeof(int16_t);
    int32_t raw32[128];
    int offset = 0;
    while (offset < total_samples) {
        int chunk = total_samples - offset;
        if (chunk > (int)(sizeof(raw32) / sizeof(raw32[0]))) {
            chunk = (int)(sizeof(raw32) / sizeof(raw32[0]));
        }
        size_t want_bytes = (size_t)chunk * sizeof(int32_t);
        size_t got = 0;
        if (i2s_channel_read(s_rx_chan, raw32, want_bytes, &got, pdMS_TO_TICKS(1000)) != ESP_OK ||
            got != want_bytes) {
            return ESP_CODEC_DEV_READ_FAIL;
        }
        for (int i = 0; i < chunk; i++) {
            if (s_codec_audio && s_codec_audio->mic_discard_frames > 0u) {
                out16[offset + i] = 0;
                if ((i & 1) == 1) {
                    s_codec_audio->mic_discard_frames--;
                }
                continue;
            }
            /* Sign-extended 24-bit ICS-43434 sample (raw32 >> 8), then DC-block and scale to int16. */
            int32_t s24 = raw32[i] >> 8;
            int32_t *dc = &s_mic_dc[i & 1];
            *dc += (s24 - *dc) >> 8;
            int32_t v = (((s24 - *dc) >> 8) * s_mic_gain_q8) >> 8;
            out16[offset + i] = (int16_t)(v > INT16_MAX ? INT16_MAX : (v < INT16_MIN ? INT16_MIN : v));
        }
        offset += chunk;
    }
    return ESP_CODEC_DEV_OK;
}

esp_err_t charm_audio_muse_codec_init(charm_audio_t *audio,
                                      esp_codec_dev_handle_t *spk,
                                      esp_codec_dev_handle_t *mic)
{
    if (!audio || !audio->initialized || !spk || !mic) {
        return ESP_ERR_INVALID_STATE;
    }
    s_codec_audio = audio;
    static const audio_codec_data_if_t spk_if = {
        .enable = codec_data_enable,
        .write = codec_spk_write,
    };
    static const audio_codec_data_if_t mic_if = {
        .enable = codec_data_enable,
        .read = codec_mic_read,
    };
    esp_codec_dev_cfg_t out_cfg = { .dev_type = ESP_CODEC_DEV_TYPE_OUT, .data_if = &spk_if };
    esp_codec_dev_cfg_t in_cfg = { .dev_type = ESP_CODEC_DEV_TYPE_IN, .data_if = &mic_if };
    *spk = esp_codec_dev_new(&out_cfg);
    *mic = esp_codec_dev_new(&in_cfg);
    return (*spk && *mic) ? ESP_OK : ESP_FAIL;
}

void charm_audio_muse_set_mic_gain(esp_codec_dev_handle_t mic, int db)
{
    (void)mic;
    s_mic_gain_q8 = (int)(256.0f * powf(10.0f, (float)db / 20.0f));
}
#endif

esp_err_t charm_audio_write(charm_audio_t *audio, const int16_t *pcm, size_t samples,
                            size_t *bytes_written, uint32_t timeout_ms)
{
    if (!audio || !audio->initialized || !pcm || samples == 0) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!__atomic_load_n(&audio->amp_enabled, __ATOMIC_ACQUIRE)) {
        esp_err_t err = charm_audio_set_amp_enabled(audio, true);
        if (err != ESP_OK) {
            return err;
        }
        vTaskDelay(pdMS_TO_TICKS(5));
    }
    size_t written = 0;
    esp_err_t err = i2s_channel_write(s_tx_chan, pcm, samples * sizeof(int16_t),
                                      &written, timeout_ms);
    if (bytes_written) {
        *bytes_written = written;
    }
    return err;
#else
    (void)timeout_ms;
    if (bytes_written) {
        *bytes_written = samples * sizeof(int16_t);
    }
    return ESP_OK;
#endif
}

esp_err_t charm_audio_read(charm_audio_t *audio, int32_t *raw24, size_t frames,
                           size_t *bytes_read, uint32_t timeout_ms)
{
    if (!audio || !audio->initialized || !raw24 || frames == 0) {
        return ESP_ERR_INVALID_ARG;
    }
    if (audio->mic_muted) {
        memset(raw24, 0, frames * sizeof(int32_t));
        if (bytes_read) {
            *bytes_read = frames * sizeof(int32_t);
        }
        return ESP_OK;
    }
#if defined(ESP_PLATFORM)
    if (!audio->rx_clk_enabled) {
        esp_err_t clk_err = set_i2s_rx_clock(audio, true);
        if (clk_err != ESP_OK) {
            return clk_err;
        }
        vTaskDelay(pdMS_TO_TICKS(CHARM_MIC_WAKE_DISCARD_MS));
        audio->mic_discard_frames = 0u;
    }
    /* Extract sign-extended 24-bit Left-channel (MK1 LR=GND) samples from 32-bit stereo I2S RX slots. */
    int32_t pair[128]; /* 64 stereo frames per chunk */
    size_t done = 0u;
    while (done < frames) {
        size_t chunk_frames = frames - done;
        if (chunk_frames > 64u) {
            chunk_frames = 64u;
        }
        size_t want = chunk_frames * 2u * sizeof(int32_t);
        size_t got = 0u;
        esp_err_t err = i2s_channel_read(s_rx_chan, pair, want, &got, timeout_ms);
        size_t got_frames = got / (2u * sizeof(int32_t));
        for (size_t f = 0u; f < got_frames; f++) {
            raw24[done + f] = pair[f * 2u] >> 8;
        }
        done += got_frames;
        if (err != ESP_OK || got_frames < chunk_frames) {
            if (bytes_read) {
                *bytes_read = done * sizeof(int32_t);
            }
            return (err != ESP_OK) ? err : ESP_ERR_TIMEOUT;
        }
    }
    if (bytes_read) {
        *bytes_read = done * sizeof(int32_t);
    }
    return ESP_OK;
#else
    (void)timeout_ms;
    if (bytes_read) {
        *bytes_read = frames * sizeof(int32_t);
    }
    return ESP_OK;
#endif
}
