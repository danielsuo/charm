/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Modular cellular modem driver for Charm v6 (L1a-S1).
 * Supports interchangeable modem profiles via charm_modem_profile_t:
 *   - Cat-1 bis (preferred default, Quectel EG800Q-NA + J8 SMN-305-ARP7 Nano-SIM hotplug:
 *     AT+QSIMDET=1,0 active-LOW / AT+CGDCONT / ATD*99# / AT+QPOWD=1; default APN iot.1nce.net)
 *   - SIM7080G  (LTE-M / NB-IoT, AT+CNMP / AT+CMNB / AT+CPOWD=1)
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm.h"
#include "charm_i2c_ops.h"
#include "expander_pca9535.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_MODEM_KIND_CAT1_BIS = 0,
    CHARM_MODEM_KIND_SIM7080G = 1,
} charm_modem_kind_t;

typedef enum {
    CHARM_MODEM_STATE_OFF = 0,
    CHARM_MODEM_STATE_POWERING_ON = 1,
    CHARM_MODEM_STATE_AT_READY = 2,
    CHARM_MODEM_STATE_REGISTERED = 3,
    CHARM_MODEM_STATE_PPP_UP = 4,
    CHARM_MODEM_STATE_ERROR = 5,
} charm_modem_state_t;

typedef struct {
    uint16_t rail_settle_ms;
    uint16_t pwrkey_on_ms;
    uint16_t pwrkey_off_ms;
    uint16_t boot_wait_ms;
    uint16_t reset_pulse_ms;
    uint32_t default_baud;
} charm_modem_timings_t;

/* Abstract AT command + sleep/delay transport seam for host tests and UART1. */
typedef struct {
    esp_err_t (*send_at)(void *ctx, const char *cmd, char *resp_buf,
                         size_t resp_cap, uint32_t timeout_ms);
    void (*set_pwrkey)(void *ctx, bool active);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_modem_transport_t;

typedef struct charm_modem_profile {
    charm_modem_kind_t kind;
    const char *name;
    charm_modem_timings_t timings;
    const char *shutdown_cmd;
    esp_err_t (*build_init_cmds)(const struct charm_modem_profile *self,
                                 const char *apn,
                                 const char **cmds_out,
                                 char *apn_cmd_buf,
                                 size_t apn_cmd_cap,
                                 size_t *num_cmds_out);
} charm_modem_profile_t;

typedef struct {
    charm_modem_kind_t kind;
    charm_modem_state_t state;
    uint8_t csq_rssi;     /* 0..31 or 99=unknown */
    int16_t rssi_dbm;     /* -113..-51 dBm, or 0 if unknown */
    uint8_t cereg_stat;   /* 1=home, 5=roaming */
    bool sim_ready;
    bool network_registered;
} charm_cellular_status_t;

typedef enum {
    CHARM_RADIO_WIFI_ONLY = 0,
    CHARM_RADIO_WIFI_OUTAGE_PENDING = 1,
    CHARM_RADIO_CELLULAR_ACTIVE = 2,
    CHARM_RADIO_WIFI_RECOVERING = 3,
} charm_radio_state_t;

typedef struct {
    charm_radio_state_t state;
    int64_t transition_start_ms;
    bool cellular_wake_requested;
    bool cellular_shutdown_requested;
    bool wifi_connected;
    bool ppp_connected;
    bool gate_quiesced;   /* true when CELLULAR_ACTIVE entered AT+CFUN=4 due to tx_allowed veto */
    bool locate_active;
    bool wipe_pending;
} charm_radio_hysteresis_t;

/* Conservative LTE Cat-1 bis cell-edge RF PA duration estimation from PPP UART writes. */
#define CHARM_LTE_RF_TX_MIN_TAIL_MS       250u   /* Minimum HARQ/RLC PA tail past UART write */
#define CHARM_LTE_RF_TX_MAX_BURST_MS      2000u  /* Upper cap per single PPP UART write */
#define CHARM_LTE_RF_TX_CELL_EDGE_BPS     64000u /* Conservative 64 kbps cell-edge UL rate (8 B/ms) */

typedef struct {
    const charm_modem_profile_t *profile;
    charm_exp_t *exp;
    charm_modem_transport_t transport;
    char apn[64];
    charm_modem_state_t state;
    void (*pre_power_on)(void *ctx);
    void *pre_power_on_ctx;
    bool (*tx_allowed)(void *ctx); /* Rev A.1c cold-pack / OCV-or-loaded VCELL / Wi-Fi+audio / <=15s duty arbiter */
    void *tx_allowed_ctx;
    void (*on_tx_flush)(void *ctx); /* Invoked before clearing pending uplink TX state on teardown/quiesce */
    void *on_tx_flush_ctx;
    int64_t last_uplink_tx_ms;     /* Timestamp (ms) of most recent real PPP uplink write */
    int64_t rf_tx_active_until_ms; /* Monotonic ms until which modem RF PA is considered active (incl. tail) */
    int64_t uplink_mask_last_sec;  /* Second anchor for un-drained uplink_pending_{mask,ms}_60s */
    uint64_t uplink_pending_mask_60s; /* Un-drained 1 s uplink TX buckets (bits [59:0]) */
    uint16_t uplink_pending_ms_60s[60]; /* Un-drained per-second RF TX ms [0..1000] aligned to uplink_mask_last_sec */
    bool has_uplink_tx;            /* True once a real PPP uplink write occurred in active PPP_UP */
    bool rf_quiesced;     /* true when AT+CFUN=4 flight-mode quiesced PA for cold U31 GNSS switch */
    bool initialized;
} charm_cellular_t;

/* Built-in profiles and registry lookup. */
const charm_modem_profile_t *charm_modem_profile_cat1_bis(void);
const charm_modem_profile_t *charm_modem_profile_sim7080g(void);
const charm_modem_profile_t *charm_modem_profile_default(void);
const charm_modem_profile_t *charm_modem_profile_by_kind(charm_modem_kind_t kind);

/* Lifecycle & power control. */
esp_err_t charm_cellular_init(charm_cellular_t *ctx,
                              charm_exp_t *exp,
                              const charm_modem_profile_t *profile,
                              const charm_modem_transport_t *transport,
                              const char *apn);
void charm_cellular_deinit(charm_cellular_t *ctx);
void charm_cellular_set_pre_power_on_hook(charm_cellular_t *ctx,
                                          void (*hook)(void *ctx),
                                          void *hook_ctx);
void charm_cellular_set_tx_gate(charm_cellular_t *ctx,
                                bool (*tx_allowed)(void *ctx),
                                void *gate_ctx);
void charm_cellular_set_tx_flush_hook(charm_cellular_t *ctx,
                                      void (*on_tx_flush)(void *ctx),
                                      void *flush_ctx);

esp_err_t charm_cellular_power_on(charm_cellular_t *ctx);
esp_err_t charm_cellular_power_off(charm_cellular_t *ctx);
esp_err_t charm_cellular_hard_reset(charm_cellular_t *ctx);
/* Quiesce (AT+CFUN=4 + 25 ms PA settle) or resume (AT+CFUN=1) LTE RF TX for cold-switched U31 SPDT. */
esp_err_t charm_cellular_set_rf_quiesced(charm_cellular_t *ctx, bool quiesce);
/* U31 cold-switch predicate: true whenever the modem PA may be energized (any powered, un-quiesced state). */
bool charm_cellular_is_rf_tx_active(const charm_cellular_t *ctx);
/* Real PPP uplink RF TX activity tracker for strict 60 s <= 15,000 ms duty accounting (never counts idle/DRX). */
uint32_t charm_cellular_estimate_rf_tx_ms(size_t byte_len);
void charm_cellular_note_uplink_tx(charm_cellular_t *ctx, int64_t now_ms);
void charm_cellular_note_uplink_tx_duration(charm_cellular_t *ctx, int64_t now_ms, uint32_t duration_ms);
void charm_cellular_note_uplink_tx_bytes(charm_cellular_t *ctx, int64_t now_ms, size_t byte_len);
bool charm_cellular_is_uplink_tx_active(const charm_cellular_t *ctx, int64_t now_ms);
/* Drain accumulated 1 s uplink TX bitmask aligned to now_ms (bit i = second now_ms/1000 - i). */
uint64_t charm_cellular_drain_uplink_tx_mask(charm_cellular_t *ctx, int64_t now_ms);
/* Drain accumulated per-second RF TX millisecond buckets aligned to max(now_ms, pending tail).
 * If out_anchor_ms is non-NULL, receives the bucket anchor timestamp (ms) for index 0.
 * Returns total drained ms across the 60 s window. */
uint32_t charm_cellular_drain_uplink_tx_buckets(charm_cellular_t *ctx, int64_t now_ms,
                                                uint16_t out_buckets_ms[60],
                                                int64_t *out_anchor_ms);

/* Run the profile's AT initialization sequence up to PDP / registration check. */
esp_err_t charm_cellular_connect_at(charm_cellular_t *ctx, bool enter_ppp);
esp_err_t charm_cellular_query_status(charm_cellular_t *ctx, charm_cellular_status_t *out);

/* Pure AT response parsers (host-testable). */
bool charm_cellular_parse_csq(const char *resp, uint8_t *out_rssi, int16_t *out_dbm);
bool charm_cellular_parse_cereg(const char *resp, uint8_t *out_stat);

/* Default ESP-IDF 2-wire UART1 transport helper (PWRKEY on U26 P0.2). */
esp_err_t charm_cellular_uart1_transport_init(charm_modem_transport_t *out_transport,
                                              charm_exp_t *exp2,
                                              uint32_t baud_rate);
void charm_cellular_uart1_transport_deinit(void);

/* Wi-Fi / Cellular hysteresis state machine (2 min outage wake / 5 min stable off). */
void charm_radio_hysteresis_init(charm_radio_hysteresis_t *h);
charm_radio_state_t charm_radio_hysteresis_tick(charm_radio_hysteresis_t *h,
                                                bool wifi_up,
                                                int64_t now_ms,
                                                charm_cellular_t *cell);
void charm_radio_set_ppp_connected(charm_radio_hysteresis_t *h, bool up);
bool charm_radio_has_connectivity(const charm_radio_hysteresis_t *h,
                                  const charm_cellular_t *cell);
void charm_radio_handle_remote_command(charm_radio_hysteresis_t *h,
                                       bool locate_on,
                                       bool wipe_arm);
void charm_cellular_bind_hysteresis(charm_radio_hysteresis_t *h);
void charm_radio_bind_sdk_hook(charm_radio_hysteresis_t *h, charm_cellular_t *cell);

#ifdef __cplusplus
}
#endif
