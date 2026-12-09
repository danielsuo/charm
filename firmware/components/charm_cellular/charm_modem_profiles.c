/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_cellular.h"

#include <stdio.h>
#include <string.h>

static esp_err_t build_cat1_bis_cmds(const charm_modem_profile_t *self,
                                     const char *apn,
                                     const char **cmds_out,
                                     char *apn_cmd_buf,
                                     size_t apn_cmd_cap,
                                     size_t *num_cmds_out)
{
    (void)self;
    if (!cmds_out || !apn_cmd_buf || apn_cmd_cap < 32 || !num_cmds_out) {
        return ESP_ERR_INVALID_ARG;
    }
    const char *use_apn = (apn && apn[0]) ? apn : "iot.1nce.net";
    int n = snprintf(apn_cmd_buf, apn_cmd_cap, "AT+CGDCONT=1,\"IP\",\"%s\"", use_apn);
    if (n < 0 || (size_t)n >= apn_cmd_cap) {
        return ESP_ERR_INVALID_ARG;
    }

    size_t k = 0;
    cmds_out[k++] = "AT";
    cmds_out[k++] = "ATE0";
    cmds_out[k++] = "AT+CMEE=2";
#if !defined(ESP_PLATFORM) || defined(CONFIG_CHARM_CELLULAR_SIM_DET_HOTPLUG)
    /* S2 J8 (XUNPU SMN-305-ARP7 C720512): SW closes to C5 GND (active-LOW) when Nano-SIM
     * is inserted, opens to +1V8_CELL (R52 100k PU) when removed -> AT+QSIMDET=1,0. */
    cmds_out[k++] = "AT+QSIMDET=1,0";
#endif
    cmds_out[k++] = "AT+CPIN?";
    cmds_out[k++] = apn_cmd_buf;
    cmds_out[k++] = "AT+CEREG?";
    cmds_out[k++] = "AT+CGATT=1";
    *num_cmds_out = k;
    return ESP_OK;
}

static esp_err_t build_sim7080g_cmds(const charm_modem_profile_t *self,
                                     const char *apn,
                                     const char **cmds_out,
                                     char *apn_cmd_buf,
                                     size_t apn_cmd_cap,
                                     size_t *num_cmds_out)
{
    (void)self;
    if (!cmds_out || !apn_cmd_buf || apn_cmd_cap < 32 || !num_cmds_out) {
        return ESP_ERR_INVALID_ARG;
    }
    const char *use_apn = (apn && apn[0]) ? apn : "hologram";
    int n = snprintf(apn_cmd_buf, apn_cmd_cap, "AT+CGDCONT=1,\"IP\",\"%s\"", use_apn);
    if (n < 0 || (size_t)n >= apn_cmd_cap) {
        return ESP_ERR_INVALID_ARG;
    }

    size_t k = 0;
    cmds_out[k++] = "AT";
    cmds_out[k++] = "ATE0";
    cmds_out[k++] = "AT+CMEE=2";
    cmds_out[k++] = "AT+CPIN?";
    cmds_out[k++] = "AT+CNMP=38";
    cmds_out[k++] = "AT+CMNB=1";
    cmds_out[k++] = apn_cmd_buf;
    cmds_out[k++] = "AT+CEREG?";
    cmds_out[k++] = "AT+CGATT=1";
    *num_cmds_out = k;
    return ESP_OK;
}

static const charm_modem_profile_t s_profile_cat1_bis = {
    .kind = CHARM_MODEM_KIND_CAT1_BIS,
    .name = "eg800q-na-cat1-bis",
    .timings = {
        .rail_settle_ms = 100u,
        .pwrkey_on_ms = 600u,   /* EG800Q min >= 500 ms */
        .pwrkey_off_ms = 750u,  /* EG800Q min >= 650 ms (+100 ms margin) */
        .boot_wait_ms = 3000u,
        .reset_pulse_ms = 350u, /* EG800Q Hardware Design: 300..460 ms low pulse */
        .default_baud = CHARM_MODEM_BAUD_INIT,
    },
    .shutdown_cmd = "AT+QPOWD=1",
    .build_init_cmds = build_cat1_bis_cmds,
};

static const charm_modem_profile_t s_profile_sim7080g = {
    .kind = CHARM_MODEM_KIND_SIM7080G,
    .name = "sim7080g-ltem",
    .timings = {
        .rail_settle_ms = 100u,
        .pwrkey_on_ms = 1200u,
        .pwrkey_off_ms = 1500u,
        .boot_wait_ms = 2000u,
        .reset_pulse_ms = 300u,
        .default_baud = CHARM_MODEM_BAUD_INIT,
    },
    .shutdown_cmd = "AT+CPOWD=1",
    .build_init_cmds = build_sim7080g_cmds,
};

const charm_modem_profile_t *charm_modem_profile_cat1_bis(void)
{
    return &s_profile_cat1_bis;
}

const charm_modem_profile_t *charm_modem_profile_sim7080g(void)
{
    return &s_profile_sim7080g;
}

const charm_modem_profile_t *charm_modem_profile_by_kind(charm_modem_kind_t kind)
{
    switch (kind) {
    case CHARM_MODEM_KIND_SIM7080G:
        return &s_profile_sim7080g;
    case CHARM_MODEM_KIND_CAT1_BIS:
    default:
        return &s_profile_cat1_bis;
    }
}

const charm_modem_profile_t *charm_modem_profile_default(void)
{
#if defined(CONFIG_CHARM_MODEM_SIM7080G)
    return &s_profile_sim7080g;
#else
    return &s_profile_cat1_bis;
#endif
}
