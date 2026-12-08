/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Implements muse_board_t (__wrap_muse_board_get) and runtime wiring for
 * Charm v6 (1.78" 368x448 DO0180FMST08 SH8601/CO5300 AMOLED + FT3168/CST820 touch +
 * 32 GB eMMC + SPI3 FP1 + OV5640-FF 5MP / OV2640 fallback + MFF2 eSIM)
 * without modifying third_party/muse-gadget-sdk.
 */

#include "board_charm_v6.h"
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
#include "boards/muse_lcd_bands.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "mbedtls/sha256.h"
#include "muse_board.h"
#include "power_policy.h"

static const char *TAG = "charm.muse_board";

static muse_gpio_button_t s_btn_exp_int;
static muse_gpio_button_t s_btn_power;
static charm_exp_btn_debounce_t s_exp2_btn_db = {0};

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

    (void)muse_gpio_button_init(&s_btn_exp_int, CHARM_GPIO_EXP_INT_N);
    (void)muse_gpio_button_init(&s_btn_power, CHARM_GPIO_BTN_POWER_N);
    memset(&s_exp2_btn_db, 0, sizeof(s_exp2_btn_db));

    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();

    if (exp && exp->initialized && exp2 && exp2->initialized) {
        if (charm_fp_esp_transport_init(&s_fp_tr, exp, exp2) == ESP_OK) {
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

        if (charm_camera_register_muse(exp, exp2) != ESP_OK) {
            ESP_LOGW(TAG, "OV5640/OV2640 DVP Muse camera registration unavailable");
        }
        (void)charm_sdcard_queue_init(&s_queue, "/sdcard/charm_q", 128u);

        charm_radio_hysteresis_init(&s_radio);
        if (charm_cellular_uart1_transport_init(&s_modem_tr, exp2, CHARM_MODEM_BAUD_INIT) == ESP_OK) {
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
    s_runtime.cam = NULL; /* Registered via camera_register() */
    s_runtime.now_ms = charm_esp_now_ms;
    return ESP_OK;
}

static bool charm_muse_safe_key(void)
{
    return muse_gpio_safe_key(CHARM_GPIO_BTN_POWER_N, false);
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
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    charm_audio_t *audio = (charm_audio_t *)board_charm_audio();
    charm_privacy_policy_t pol = charm_privacy_policy(CHARM_PRIVACY_LIVE);
    if (exp && exp->initialized && charm_privacy_poll(exp, &pol) == ESP_OK) {
        charm_auth_apply_privacy(&s_auth, pol.mode);
        if (audio) {
            charm_audio_set_mic_muted(audio, !pol.mic_allowed);
        }
    }

    (void)muse_gpio_button_poll(&s_btn_exp_int);

    unsigned talk_edges = 0;
    unsigned snap_edges = 0;
    uint16_t pressed_edges = 0;
    uint16_t released_edges = 0;
    if (exp2 && exp2->initialized &&
        charm_exp_buttons_poll(exp2, &s_exp2_btn_db,
                               CHARM_EXP2_SW1_TALK_N | CHARM_EXP2_SW2_SNAP_N,
                               &pressed_edges, &released_edges) == ESP_OK) {
        if (pressed_edges & CHARM_EXP2_SW1_TALK_N) {
            talk_edges |= MUSE_BTN_TALK_PRESS;
        }
        if (released_edges & CHARM_EXP2_SW1_TALK_N) {
            talk_edges |= MUSE_BTN_TALK_RELEASE;
        }
        if (pressed_edges & CHARM_EXP2_SW2_SNAP_N) {
            snap_edges |= MUSE_BTN_TALK_PRESS;
        }
        if (released_edges & CHARM_EXP2_SW2_SNAP_N) {
            snap_edges |= MUSE_BTN_TALK_RELEASE;
        }
    }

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
    int capped_ms = charm_exp_buttons_wait_timeout_ms(&s_exp2_btn_db, timeout_ms);
    muse_gpio_button_t *const lines[] = {&s_btn_exp_int, &s_btn_power};
    muse_gpio_buttons_wait(lines, 2, capped_ms);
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
    charm_exp_t *exp2 = (charm_exp_t *)board_charm_expander2();
    const charm_i2c_ops_t *i2c = (const charm_i2c_ops_t *)board_charm_i2c_ops();
    (void)charm_power_prepare_deep_sleep2(exp, exp2, i2c, false, false);
    return charm_power_enter_deep_sleep(0, false);
}

static const muse_board_t s_charm_board = {
    .name = "Charm v6",
    .width = CHARM_OLED_H_RES,
    .height = CHARM_OLED_V_RES,
    .round = false,
    .no_ring = true,
    .touch = true,
    .touch_talk = true,
    .diagonal_in = 1.78f,
    .panel_w_mm = 28.70,
    .talk_button = "TALK",
    .aux_button = "SNAP",
    .power_button = "POWER",
    .frame_ms = 40,
    .frame_x_align = 4,
    .init = charm_muse_init,
    .safe_key = charm_muse_safe_key,
    .display_start = charm_display_start,
    .display_lock = charm_display_lock,
    .display_unlock = charm_display_unlock,
    .set_brightness = charm_display_set_brightness,
    .safe_display_off = charm_display_safe_off,
    .panel_sleep = charm_display_panel_sleep,
    .display_pause = charm_display_pause,
    .draw_frame = muse_lcd_bands_frame,
    .draw_windows = muse_lcd_bands_windows,
    .panel_writes = muse_lcd_bands_writes,
    .panel_stack_free = muse_lcd_bands_stack_free,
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
