/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "audio_charm.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/i2s_std.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.audio";
static i2s_chan_handle_t s_tx_chan = NULL;
static i2s_chan_handle_t s_rx_chan = NULL;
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
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO),
        .gpio_cfg = {
            .mclk = I2S_GPIO_UNUSED,
            .bclk = CHARM_GPIO_I2S_BCLK,
            .ws = CHARM_GPIO_I2S_WS,
            .dout = CHARM_GPIO_I2S_DOUT,
            .din = CHARM_GPIO_I2S_DIN,
            .invert_flags = { .mclk_inv = false, .bclk_inv = false, .ws_inv = false },
        },
    };
    err = i2s_channel_init_std_mode(s_tx_chan, &tx_cfg);
    if (err != ESP_OK) {
        goto fail;
    }

    i2s_std_config_t rx_cfg = tx_cfg;
    rx_cfg.slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO);
    rx_cfg.slot_cfg.slot_mask = I2S_STD_SLOT_LEFT;
    err = i2s_channel_init_std_mode(s_rx_chan, &rx_cfg);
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
