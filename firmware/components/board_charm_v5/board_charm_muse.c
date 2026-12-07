/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Implements muse_board_t (__wrap_muse_board_get) for Charm v5 without
 * modifying third_party/muse-gadget-sdk.
 */

#include "board_charm.h"

#if defined(ESP_PLATFORM)
#include "audio_charm.h"
#include "eink/muse_eink.h"
#include "expander_pca9535.h"
#include "i2c0_devices.h"
#include "muse_board.h"
#include "power_policy.h"

static muse_gpio_button_t s_btn_talk;
static muse_gpio_button_t s_btn_snap;
static muse_gpio_button_t s_btn_power;
static bool s_touch_down = false;

static esp_err_t charm_muse_init(void)
{
    esp_err_t err = board_charm_init();
    if (err != ESP_OK) {
        return err;
    }
    (void)muse_gpio_button_init(&s_btn_talk, CHARM_GPIO_BTN_TALK_N);
    (void)muse_gpio_button_init(&s_btn_snap, CHARM_GPIO_BTN_SNAP_N);
    (void)muse_gpio_button_init(&s_btn_power, CHARM_GPIO_BTN_POWER_N);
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

static unsigned charm_muse_poll_buttons(void)
{
    charm_exp_t *exp = (charm_exp_t *)board_charm_expander();
    uint16_t inputs = 0xFFFFu;
    if (exp && exp->initialized) {
        (void)charm_exp_read_inputs(exp, &inputs);
    }
    bool sw3_lock = ((inputs & CHARM_EXP_SW3_LOCK_N) == 0u);
    bool sw3_micoff = ((inputs & CHARM_EXP_SW3_MICOFF_N) == 0u);

    unsigned talk_edges = muse_gpio_button_poll(&s_btn_talk);
    unsigned snap_edges = muse_gpio_button_poll(&s_btn_snap);
    unsigned pwr_edges = muse_gpio_button_poll(&s_btn_power);

    unsigned out = 0;
    if (!sw3_lock && !sw3_micoff) {
        out |= talk_edges;
    }
    if (!sw3_lock) {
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
    out->usb = st.usb_vbus_present;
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
