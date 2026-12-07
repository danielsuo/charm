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

    err = i2s_channel_init_std_mode(s_rx_chan, &tx_cfg);
    if (err != ESP_OK) {
        goto fail;
    }

    err = i2s_channel_enable(s_tx_chan);
    if (err == ESP_OK) {
        err = i2s_channel_enable(s_rx_chan);
    }
    if (err != ESP_OK) {
        goto fail;
    }
#endif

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

void charm_audio_deinit(charm_audio_t *audio)
{
    if (!audio || !audio->initialized) {
        return;
    }
    (void)charm_audio_set_amp_enabled(audio, false);
#if defined(ESP_PLATFORM)
    if (s_tx_chan) {
        i2s_channel_disable(s_tx_chan);
        i2s_del_channel(s_tx_chan);
        s_tx_chan = NULL;
    }
    if (s_rx_chan) {
        i2s_channel_disable(s_rx_chan);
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
    if (audio->amp_enabled == enabled) {
        return ESP_OK;
    }
    esp_err_t err = charm_exp_set_pin(audio->exp, CHARM_EXP_AMP_SD_N, enabled);
    if (err == ESP_OK) {
        audio->amp_enabled = enabled;
    }
    return err;
}

void charm_audio_set_mic_muted(charm_audio_t *audio, bool muted)
{
    if (audio) {
        audio->mic_muted = muted;
    }
}

#if defined(ESP_PLATFORM)
static int codec_data_enable(const audio_codec_data_if_t *h, esp_codec_dev_type_t type, bool on)
{
    (void)h;
    if (type == ESP_CODEC_DEV_TYPE_OUT && s_codec_audio) {
        (void)charm_audio_set_amp_enabled(s_codec_audio, on);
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
    size_t got = 0;
    if (i2s_channel_read(s_rx_chan, data, (size_t)size, &got, pdMS_TO_TICKS(1000)) != ESP_OK ||
        got != (size_t)size) {
        return ESP_CODEC_DEV_READ_FAIL;
    }
    int16_t *s = (int16_t *)data;
    for (int i = 0; i < size / 2; i++) {
        int32_t *dc = &s_mic_dc[i & 1];
        *dc += ((int32_t)s[i] * 256 - *dc) >> 8;
        int v = ((int32_t)s[i] - (*dc >> 8)) * s_mic_gain_q8 >> 8;
        s[i] = (int16_t)(v > INT16_MAX ? INT16_MAX : (v < INT16_MIN ? INT16_MIN : v));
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
    if (!audio->amp_enabled) {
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
#if defined(ESP_PLATFORM)
    size_t n = 0;
    esp_err_t err = i2s_channel_read(s_rx_chan, raw24, frames * sizeof(int32_t), &n, timeout_ms);
    if (bytes_read) {
        *bytes_read = n;
    }
    return err;
#else
    (void)timeout_ms;
    if (bytes_read) {
        *bytes_read = frames * sizeof(int32_t);
    }
    return ESP_OK;
#endif
}
