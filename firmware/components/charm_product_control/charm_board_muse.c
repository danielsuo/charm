/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Implements muse_board_t (__wrap_muse_board_get) and runtime wiring for
 * Charm v5 without modifying third_party/muse-gadget-sdk.
 */

#include "board_charm.h"
#include "charm_auth.h"
#include "charm_camera.h"
#include "charm_cellular.h"
#include "charm_display.h"
#include "charm_fingerprint.h"
#include "charm_product_runtime.h"
#include "charm_sdcard_queue.h"

static charm_product_runtime_t s_runtime = {0};

const charm_product_runtime_t *charm_product_runtime_get(void)
{
    return &s_runtime;
}

#if defined(ESP_PLATFORM)
#include "audio_charm.h"
#include "eink/muse_eink.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "mbedtls/sha256.h"
#include "muse_board.h"
#include "power_policy.h"

static const char *TAG = "charm.muse_board";

static muse_gpio_button_t s_btn_talk;
static muse_gpio_button_t s_btn_snap;
static muse_gpio_button_t s_btn_power;
static bool s_touch_down = false;

static charm_fp_transport_t s_fp_tr;
static charm_fp_t s_fp;
static charm_auth_t s_auth;
static charm_sdcard_queue_t s_queue;
static charm_modem_transport_t s_modem_tr;
static charm_cellular_t s_cellular;
static charm_radio_hysteresis_t s_radio;

static int64_t charm_esp_now_ms(void)
{
    return esp_timer_get_time() / 1000;
}

static bool charm_mbedtls_sha256(const uint8_t *data, size_t len, uint8_t out[32])
{
    return mbedtls_sha256(data, len, out, 0) == 0;
}

static esp_err_t charm_muse_init(void)
{
    esp_err_t err = board_charm_init();
    if (err != ESP_OK) {
        return err;
    }

    /* Configure FreeInk pins BEFORE muse_ui_start() calls EInkDisplay::begin(). */
    charm_display_freeink_configure_board();

    (void)muse_gpio_button_init(&s_btn_talk, CHARM_GPIO_BTN_TALK_N);
    (void)muse_gpio_button_init(&s_btn_snap, CHARM_GPIO_BTN_SNAP_N);
    (void)muse_gpio_button_init(&s_btn_power, CHARM_GPIO_BTN_POWER_N);

    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();

    if (exp && exp->initialized) {
        if (charm_fp_esp_transport_init(&s_fp_tr) == ESP_OK) {
            (void)charm_fp_init(&s_fp, exp, &s_fp_tr);
        }
        (void)charm_auth_init(&s_auth, &s_fp, NULL, false,
                              charm_esp_now_ms(), charm_mbedtls_sha256);

        charm_privacy_policy_t pol = {0};
        if (charm_privacy_poll(exp, &pol) == ESP_OK) {
            charm_auth_apply_privacy(&s_auth, pol.mode);
            if (audio) {
                charm_audio_set_mic_muted(audio, !pol.mic_allowed);
            }
        }

        if (charm_camera_register_muse(exp) != ESP_OK) {
            ESP_LOGW(TAG, "HX6538 Muse camera registration unavailable");
        }
        (void)charm_sdcard_queue_init(&s_queue, "/sdcard/charm_q", 128u);

        charm_radio_hysteresis_init(&s_radio);
        if (charm_cellular_uart1_transport_init(&s_modem_tr, CHARM_MODEM_BAUD_INIT) == ESP_OK) {
            (void)charm_cellular_init(&s_cellular, exp,
                                      charm_modem_profile_default(),
                                      &s_modem_tr,
                                      CONFIG_CHARM_CELLULAR_DEFAULT_APN);
        }
        charm_cellular_bind_hysteresis(&s_radio);
        charm_radio_bind_sdk_hook(&s_radio, &s_cellular);
    }

    s_runtime.radio = &s_radio;
    s_runtime.auth = &s_auth;
    s_runtime.queue = &s_queue;
    s_runtime.cam = NULL; /* Registered via camera_register() / camera_sscma */
    s_runtime.now_ms = charm_esp_now_ms;
    return ESP_OK;
}

static bool charm_muse_safe_key(void)
{
    return muse_gpio_safe_key(CHARM_GPIO_BTN_TALK_N, false);
}

static bool charm_muse_touch_read(int16_t *x, int16_t *y)
{
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    if (!i2c) {
        return false;
    }
    charm_touch_point_t pt = {0};
    if (charm_touch_read(i2c, &pt) != ESP_OK || !pt.touched) {
        s_touch_down = false;
        return false;
    }
    *x = (pt.x < CHARM_EPD_WIDTH) ? (int16_t)pt.x : (int16_t)(CHARM_EPD_WIDTH - 1);
    *y = (pt.y < CHARM_EPD_HEIGHT) ? (int16_t)pt.y : (int16_t)(CHARM_EPD_HEIGHT - 1);
    s_touch_down = true;
    return true;
}

static esp_err_t charm_muse_audio_init(esp_codec_dev_handle_t *spk,
                                       esp_codec_dev_handle_t *mic)
{
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    return charm_audio_muse_codec_init(audio, spk, mic);
}

static void charm_muse_audio_power(bool on)
{
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    if (audio && audio->initialized) {
        (void)charm_audio_set_amp_enabled(audio, on);
    }
}

static unsigned charm_muse_poll_buttons(void)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    charm_privacy_policy_t pol = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    if (exp && exp->initialized && charm_privacy_poll(exp, &pol) == ESP_OK) {
        charm_auth_apply_privacy(&s_auth, pol.mode);
        if (audio) {
            charm_audio_set_mic_muted(audio, !pol.mic_allowed);
        }
    }

    unsigned talk_edges = muse_gpio_button_poll(&s_btn_talk);
    unsigned snap_edges = muse_gpio_button_poll(&s_btn_snap);
    unsigned pwr_edges = muse_gpio_button_poll(&s_btn_power);

    unsigned out = 0;
    if (pol.talk_allowed) {
        out |= talk_edges;
    }
    if (pol.snap_allowed) {
        if (snap_edges & MUSE_BTN_TALK_PRESS) {
            out |= MUSE_BTN_AUX_PRESS;
        }
        if (snap_edges & MUSE_BTN_TALK_RELEASE) {
            out |= MUSE_BTN_AUX_RELEASE;
        }
    }
    if (pwr_edges & MUSE_BTN_TALK_PRESS) {
        out |= MUSE_BTN_POWER_PRESS;
    }
    if (pwr_edges & MUSE_BTN_TALK_RELEASE) {
        out |= MUSE_BTN_POWER_RELEASE;
    }
    return out;
}

static void charm_muse_wait_buttons(int timeout_ms)
{
    muse_gpio_button_t *const lines[] = {&s_btn_talk, &s_btn_snap, &s_btn_power};
    muse_gpio_buttons_wait(lines, 3, timeout_ms);
}

static esp_err_t charm_muse_read_power(muse_power_t *out)
{
    if (!out) {
        return ESP_ERR_INVALID_ARG;
    }
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    charm_power_status_t st = {0};
    esp_err_t err = charm_power_sample_status(exp, i2c, board_charm_usb_vbus_present(), &st);
    if (err != ESP_OK) {
        return err;
    }
    out->usb = st.usb_vbus_present || st.chg_active;
    out->battery_mv = (int)st.vcell_mv;
    out->battery_pct = (int)st.soc_pct;
    out->charging = st.chg_active;
    out->charge_done = st.usb_vbus_present && !st.chg_active && st.soc_pct >= 98u;
    return ESP_OK;
}

static void charm_muse_buzz(int ms, int pct)
{
    (void)pct;
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    if (!i2c) {
        return;
    }
    if (ms <= 0) {
        (void)charm_haptics_standby(i2c);
    } else {
        (void)charm_haptics_play_effect(i2c, 1u);
    }
}

static esp_err_t charm_muse_power_off(void)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    (void)charm_power_prepare_deep_sleep(exp, i2c, false, false);
    return charm_power_enter_deep_sleep(0, false);
}

static const muse_board_t s_charm_board = {
    .name = "Charm v5",
    .width = CHARM_EPD_WIDTH,
    .height = CHARM_EPD_HEIGHT,
    .epaper = true,
    .touch = true,
    .touch_talk = true,
    .diagonal_in = 3.7f,
    .talk_button = "TALK",
    .aux_button = "SNAP",
    .power_button = "POWER",
    .frame_ms = 250,
    .init = charm_muse_init,
    .safe_key = charm_muse_safe_key,
    .display_pause = muse_eink_display_pause,
    .touch_read = charm_muse_touch_read,
    .audio_init = charm_muse_audio_init,
    .set_mic_gain = charm_audio_muse_set_mic_gain,
    .audio_power = charm_muse_audio_power,
    .mic_slot = 0,
    .i2s_ready_at_init = true,
    .poll_buttons = charm_muse_poll_buttons,
    .wait_buttons = charm_muse_wait_buttons,
    .read_power = charm_muse_read_power,
    .charged = MUSE_CHARGED_DONE,
    .power_off = charm_muse_power_off,
    .battery_shutdown_mv = CHARM_BATTERY_SHUTDOWN_MV,
    .buzz = charm_muse_buzz,
};

const muse_board_t *__wrap_muse_board_get(void)
{
    return &s_charm_board;
}
#endif
