/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "storage_emmc.h"

#include <stdio.h>
#include <string.h>

#if defined(ESP_PLATFORM)
#include "diskio_impl.h"
#include "diskio_sdmmc.h"
#include "driver/gpio.h"
#include "driver/sdmmc_host.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "ff.h"
#include "sd_protocol_types.h"
#include "sdmmc_cmd.h"

static const char *TAG = "charm.emmc";
static sdmmc_card_t *s_card = NULL;
static char s_mount_point[32] = CHARM_EMMC_MOUNT_POINT;
#endif

static bool s_mounted = false;
static bool s_sleeping = false;

charm_emmc_cfg_t charm_emmc_default_cfg(void)
{
    const charm_emmc_cfg_t cfg = {
        .mount_point = CHARM_EMMC_MOUNT_POINT,
        .max_freq_khz = CHARM_EMMC_SDMMC_KHZ,
        .width_bits = 1u,
        .clk_gpio = CHARM_GPIO_EMMC_CLK,
        .cmd_gpio = CHARM_GPIO_EMMC_CMD,
        .d0_gpio = CHARM_GPIO_EMMC_D0,
    };
    return cfg;
}

esp_err_t charm_emmc_validate_cfg(const charm_emmc_cfg_t *cfg)
{
    if (!cfg || !cfg->mount_point || cfg->mount_point[0] != '/') {
        return ESP_ERR_INVALID_ARG;
    }
    if (cfg->width_bits != 1u || cfg->max_freq_khz == 0u || cfg->max_freq_khz > 52000u) {
        return ESP_ERR_INVALID_ARG;
    }
    if (cfg->clk_gpio < 0 || cfg->cmd_gpio < 0 || cfg->d0_gpio < 0) {
        return ESP_ERR_INVALID_ARG;
    }
    return ESP_OK;
}

esp_err_t charm_emmc_mount(const charm_emmc_cfg_t *cfg)
{
    charm_emmc_cfg_t local = cfg ? *cfg : charm_emmc_default_cfg();
    esp_err_t err = charm_emmc_validate_cfg(&local);
    if (err != ESP_OK) {
        return err;
    }
    if (s_mounted) {
        return ESP_OK;
    }

#if defined(ESP_PLATFORM)
    sdmmc_host_t host = SDMMC_HOST_DEFAULT();
    host.slot = SDMMC_HOST_SLOT_1;
    host.max_freq_khz = (int)local.max_freq_khz;
    host.flags = SDMMC_HOST_FLAG_1BIT;

    sdmmc_slot_config_t slot = SDMMC_SLOT_CONFIG_DEFAULT();
    slot.width = 1;
    slot.clk = local.clk_gpio;
    slot.cmd = local.cmd_gpio;
    slot.d0 = local.d0_gpio;
    slot.flags |= SDMMC_SLOT_FLAG_INTERNAL_PULLUP;

    /* Factory-soldered KLMBG2JETD-B041 ships unformatted, so format_if_mount_failed=true is
     * required for first-boot bring-up (note: on a dirty power loss, FAT corruption would
     * trigger reformat and drop the offline spool; callers should keep writes short/atomic). */
    const esp_vfs_fat_sdmmc_mount_config_t mount_cfg = {
        .format_if_mount_failed = true,
        .max_files = 8,
        .allocation_unit_size = 16 * 1024,
    };
    err = esp_vfs_fat_sdmmc_mount(local.mount_point, &host, &slot, &mount_cfg, &s_card);
    if (err != ESP_OK) {
        ESP_LOGW(TAG, "eMMC mount at %s failed: %s", local.mount_point, esp_err_to_name(err));
        s_card = NULL;
        return err;
    }
    snprintf(s_mount_point, sizeof(s_mount_point), "%s", local.mount_point);
#endif

    s_mounted = true;
    s_sleeping = false;
    return ESP_OK;
}

esp_err_t charm_emmc_sleep_and_unmount(void)
{
    if (!s_mounted) {
        return ESP_OK;
    }
    bool slept = false;
#if defined(ESP_PLATFORM)
    if (s_card) {
        /* Flush diskio cache (CTRL_SYNC) & detach FatFs BEFORE CMD7+CMD5 so no sector write ever
         * targets a sleeping card. Callers must close all open file handles beforehand because
         * f_mount(NULL) does not flush unclosed FIL descriptors. */
        BYTE pdrv = ff_diskio_get_pdrv_card(s_card);
        if (pdrv != 0xFFu) {
            (void)ff_diskio_ioctl(pdrv, CTRL_SYNC, NULL);
            char drv[3] = {(char)('0' + pdrv), ':', '\0'};
            (void)f_mount(NULL, drv, 0);
        }
        if (s_card->is_mmc && s_card->host.do_transaction) {
            /* JEDEC JESD84-B51 §6.6.25: CMD7 (arg=0, deselect -> Stand-by) then CMD5 (Sleep=1 -> Sleep). */
            sdmmc_command_t desel = {
                .opcode = 7u,
                .arg = 0u,
                .flags = SCF_CMD_AC | SCF_RSP_NONE,
                .timeout_ms = 200,
            };
            esp_err_t desel_err = s_card->host.do_transaction(s_card->host.slot, &desel);

            sdmmc_command_t sleep_cmd = {
                .opcode = 5u,
                .arg = ((uint32_t)s_card->rca << 16) | (1u << 15),
                .flags = SCF_CMD_AC | SCF_RSP_R1B | SCF_WAIT_BUSY,
                .timeout_ms = 500,
            };
            esp_err_t sleep_err = (desel_err == ESP_OK)
                                      ? s_card->host.do_transaction(s_card->host.slot, &sleep_cmd)
                                      : desel_err;
            if (sleep_err == ESP_OK) {
                slept = true;
            } else {
                ESP_LOGW(TAG, "eMMC CMD7/CMD5 sleep returned %s; continuing unmount",
                         esp_err_to_name(sleep_err));
            }
        }
    }
#else
    slept = true;
#endif
    charm_emmc_unmount();
#if defined(ESP_PLATFORM)
    if (slept) {
        /* Hold EMMC_CLK (GPIO21) pulled LOW after host deinit so CLK does not float into sleeping eMMC. */
        (void)gpio_set_direction(CHARM_GPIO_EMMC_CLK, GPIO_MODE_INPUT);
        (void)gpio_pulldown_en(CHARM_GPIO_EMMC_CLK);
    }
#endif
    s_sleeping = slept;
    return ESP_OK;
}

void charm_emmc_unmount(void)
{
    if (!s_mounted) {
        return;
    }
#if defined(ESP_PLATFORM)
    if (s_card) {
        (void)esp_vfs_fat_sdcard_unmount(s_mount_point, s_card);
        s_card = NULL;
    }
#endif
    s_mounted = false;
}

bool charm_emmc_is_mounted(void)
{
    return s_mounted;
}

bool charm_emmc_is_sleeping(void)
{
    return s_sleeping;
}
