# Copyright (c) 2026 Charm Contributors
# SPDX-License-Identifier: Apache-2.0

idf_component_register(
    SRCS
        "board_charm_v5.c"
        "board_charm_muse.c"
        "expander_pca9535.c"
        "spi2_bus.c"
        "i2c0_devices.c"
        "audio_charm.c"
        "power_policy.c"
    INCLUDE_DIRS "include"
    REQUIRES
        esp_driver_gpio
        esp_driver_i2c
        esp_driver_spi
        esp_driver_i2s
        esp_driver_ledc
        esp_driver_uart
        esp_timer
        esp_codec_dev
        muse
    PRIV_REQUIRES
        esp_pm
)

# Redirect unmodified muse-gadget-sdk muse_board_get() to Charm v5 board BSP.
target_link_options(${COMPONENT_LIB} INTERFACE
    "-Wl,--wrap=muse_board_get"
    "-Wl,-u,__wrap_muse_board_get")

