/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Host-compiled signature/ABI contract verification against unmodified
 * third_party/muse-gadget-sdk headers (camera.h, camera_sscma.h, muse_board.h,
 * muse_wifi.h, eink/muse_eink_board.h, muse_passcode_core.h).
 */

#include <cstdio>
#include <type_traits>

extern "C" {
#include "camera.h"
#include "camera_sscma.h"
#include "muse_board.h"
#include "muse_passcode_core.h"
#include "muse_wifi.h"
}
#include "eink/muse_eink_board.h"

/* 1. camera_register() returns void (prevents `return camera_register(drv);` bug). */
static_assert(std::is_same<decltype(&camera_register), void (*)(const camera_driver_t *)>::value,
              "camera_register signature mismatch");
static_assert(std::is_same<decltype(&camera_sscma),
                           const camera_driver_t *(*)(const camera_sscma_config_t *)>::value,
              "camera_sscma signature mismatch");

/* 2. muse_wifi_connected() signature wrapped by __wrap_muse_wifi_connected(). */
static_assert(std::is_same<decltype(&muse_wifi_connected), bool (*)(void)>::value,
              "muse_wifi_connected signature mismatch");

/* 3. muse_board_get() and critical audio/display/power callback field types. */
static_assert(std::is_same<decltype(&muse_board_get), const muse_board_t *(*)(void)>::value,
              "muse_board_get signature mismatch");

static esp_err_t dummy_audio_init(esp_codec_dev_handle_t *, esp_codec_dev_handle_t *)
{
    return ESP_OK;
}
static void dummy_set_mic_gain(esp_codec_dev_handle_t, int) {}
static esp_err_t dummy_read_power(muse_power_t *) { return ESP_OK; }
static bool dummy_touch_read(int16_t *, int16_t *) { return false; }

/* 4. muse_eink::board_rendering() signature wrapped by __wrap__ZN9muse_eink15board_renderingEv. */
static_assert(std::is_same<decltype(&muse_eink::board_rendering),
                           const muse_eink::BoardRendering *(*)(void)>::value,
              "muse_eink::board_rendering signature mismatch");

int main()
{
    muse_board_t b = {};
    b.audio_init = dummy_audio_init;
    b.set_mic_gain = dummy_set_mic_gain;
    b.read_power = dummy_read_power;
    b.touch_read = dummy_touch_read;
    (void)b;
    std::printf("test_sdk_contracts: ALL PASS\n");
    return 0;
}
