/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Soldered 32 GB eMMC 5.1 (U_EMMC KLMBG2JETD-B041) 1-bit SDMMC @ 40 MHz driver.
 * Pins: CLK=GPIO21, CMD=GPIO38 (10k PU), D0=GPIO39 (10k PU), mounted at /sdcard.
 */
#pragma once

#include <stdbool.h>
#include <stdint.h>

#include "board_charm_v6.h"
#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    const char *mount_point;
    uint32_t max_freq_khz;
    uint8_t width_bits;
    gpio_num_t clk_gpio;
    gpio_num_t cmd_gpio;
    gpio_num_t d0_gpio;
} charm_emmc_cfg_t;

charm_emmc_cfg_t charm_emmc_default_cfg(void);
esp_err_t charm_emmc_validate_cfg(const charm_emmc_cfg_t *cfg);
esp_err_t charm_emmc_mount(const charm_emmc_cfg_t *cfg);
void charm_emmc_unmount(void);
/* Issue JEDEC eMMC CMD7 deselect + CMD5 Sleep before unmounting (saves ~80-150 uA on always-on +3V3). */
esp_err_t charm_emmc_sleep_and_unmount(void);
bool charm_emmc_is_mounted(void);
bool charm_emmc_is_sleeping(void);

#ifdef __cplusplus
}
#endif
