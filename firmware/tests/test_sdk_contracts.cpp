/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Host-compiled signature/ABI contract verification against unmodified
 * third_party/muse-gadget-sdk headers (camera.h, camera_sscma.h, muse_board.h,
 * muse_wifi.h, boards/muse_lcd_bands.h, muse_passcode_core.h).
 */

#include <cstdio>
#include <type_traits>

extern "C" {
#include "boards/muse_lcd_bands.h"
#include "camera.h"
#include "camera_sscma.h"
#define _Static_assert static_assert
#include "muse_ble.h"
#undef _Static_assert
#include "muse_board.h"
#include "muse_passcode_core.h"
#include "muse_wifi.h"
}

/* 1. camera_register() returns void (prevents `return camera_register(drv);` bug). */
static_assert(std::is_same<decltype(&camera_register), void (*)(const camera_driver_t *)>::value,
              "camera_register signature mismatch");
static_assert(std::is_same<decltype(&camera_sscma),
                           const camera_driver_t *(*)(const camera_sscma_config_t *)>::value,
              "camera_sscma signature mismatch");

/* 2. muse_wifi_connected() & muse_ble_gap_event() signatures wrapped by charm_cellular / charm_product_control. */
static_assert(std::is_same<decltype(&muse_wifi_connected), bool (*)(void)>::value,
              "muse_wifi_connected signature mismatch");
static_assert(std::is_same<decltype(&muse_ble_gap_event), int (*)(struct ble_gap_event *)>::value,
              "muse_ble_gap_event signature mismatch");

/* 3. muse_board_get() and critical LVGL AMOLED / audio / power callback field types. */
static_assert(std::is_same<decltype(&muse_board_get), const muse_board_t *(*)(void)>::value,
              "muse_board_get signature mismatch");

/* 4. muse_lcd_bands_* signatures bound into muse_board_t for Charm v6 SH8601/CO5300 AMOLED. */
static_assert(std::is_same<decltype(&muse_lcd_bands_register),
                           lv_display_t *(*)(esp_lv_adapter_display_config_t, int, size_t)>::value,
              "muse_lcd_bands_register signature mismatch");
static_assert(std::is_same<decltype(&muse_lcd_bands_set_gap),
                           void (*)(int, int)>::value,
              "muse_lcd_bands_set_gap signature mismatch");
static_assert(std::is_same<decltype(&muse_lcd_bands_frame),
                           void (*)(int, int, int, int, int, muse_lcd_fill_fn, void *)>::value,
              "muse_lcd_bands_frame signature mismatch");
static_assert(std::is_same<decltype(&muse_lcd_bands_windows),
                           void (*)(int, int, const muse_board_win_t *, int, int,
                                    muse_lcd_fill_win_fn, void *)>::value,
              "muse_lcd_bands_windows signature mismatch");
static_assert(std::is_same<decltype(&muse_lcd_bands_writes), uint32_t (*)(void)>::value,
              "muse_lcd_bands_writes signature mismatch");
static_assert(std::is_same<decltype(&muse_lcd_bands_stack_free), uint32_t (*)(void)>::value,
              "muse_lcd_bands_stack_free signature mismatch");

static lv_display_t *dummy_display_start(lv_indev_t **) { return nullptr; }
static bool dummy_display_lock(int) { return true; }
static void dummy_display_unlock() {}
static void dummy_set_brightness(int) {}
static void dummy_panel_sleep(bool) {}
static void dummy_display_pause(bool) {}
static void dummy_safe_display_off() {}
static esp_err_t dummy_audio_init(esp_codec_dev_handle_t *, esp_codec_dev_handle_t *)
{
    return ESP_OK;
}
static void dummy_set_mic_gain(esp_codec_dev_handle_t, int) {}
static esp_err_t dummy_read_power(muse_power_t *) { return ESP_OK; }
static void dummy_buzz(int, int) {}
static void dummy_draw_frame(int, int, int, int, int, muse_lcd_fill_fn, void *) {}
static void dummy_draw_windows(int, int, const muse_board_win_t *, int, int, muse_lcd_fill_win_fn,
                               void *) {}
static uint32_t dummy_u32(void) { return 0; }

int main()
{
    muse_board_t b = {};
    b.display_start = dummy_display_start;
    b.display_lock = dummy_display_lock;
    b.display_unlock = dummy_display_unlock;
    b.set_brightness = dummy_set_brightness;
    b.panel_sleep = dummy_panel_sleep;
    b.display_pause = dummy_display_pause;
    b.safe_display_off = dummy_safe_display_off;
    b.draw_frame = dummy_draw_frame;
    b.draw_windows = dummy_draw_windows;
    b.panel_writes = dummy_u32;
    b.panel_stack_free = dummy_u32;
    b.audio_init = dummy_audio_init;
    b.set_mic_gain = dummy_set_mic_gain;
    b.read_power = dummy_read_power;
    b.buzz = dummy_buzz;
    (void)b;
    std::printf("test_sdk_contracts: ALL PASS\n");
    return 0;
}
