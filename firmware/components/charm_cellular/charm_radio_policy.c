/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_cellular.h"

#include <string.h>

void charm_radio_hysteresis_init(charm_radio_hysteresis_t *h)
{
    if (!h) {
        return;
    }
    memset(h, 0, sizeof(*h));
    h->state = CHARM_RADIO_WIFI_ONLY;
}

static void radio_teardown_cellular(charm_radio_hysteresis_t *h, charm_cellular_t *cell)
{
    h->state = CHARM_RADIO_WIFI_ONLY;
    h->transition_start_ms = 0;
    h->recovery_rtc_start_ms = 0;
    h->cellular_shutdown_requested = true;
    __atomic_store_n(&h->ppp_connected, false, __ATOMIC_RELEASE);
    __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
    h->ppp_dial_ms = 0;
    h->ppp_lost_ip_ms = 0;
    __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
    h->gate_quiesced = false;
    if (cell && cell->initialized) {
        /* Rev A.1c (P2-2): Flush any pending uplink TX buckets into RTC duty before teardown. */
        if (cell->on_tx_flush) {
            cell->on_tx_flush(cell->on_tx_flush_ctx);
        }
        (void)charm_cellular_power_off(cell);
    }
}

static bool radio_uplink_overlapped_recovery(const charm_cellular_t *cell,
                                             int64_t recovery_rtc_start_ms,
                                             int64_t rtc_now_ms)
{
    /* Thread-safe s_uplink_mux-guarded check covering both currently active TX and
     * short bursts whose PA tail started/ended between 500 ms ticks during recovery. */
    return charm_cellular_uplink_overlapped_since(cell, recovery_rtc_start_ms, rtc_now_ms);
}

charm_radio_state_t charm_radio_hysteresis_tick_ex(charm_radio_hysteresis_t *h,
                                                   bool wifi_up,
                                                   int64_t now_ms,
                                                   int64_t uplink_rtc_now_ms,
                                                   charm_cellular_t *cell)
{
    if (!h) {
        return CHARM_RADIO_WIFI_ONLY;
    }
    h->wifi_connected = wifi_up;
    h->cellular_wake_requested = false;
    h->cellular_shutdown_requested = false;

    switch (h->state) {
    case CHARM_RADIO_WIFI_ONLY:
        if (!wifi_up) {
            h->state = CHARM_RADIO_WIFI_OUTAGE_PENDING;
            h->transition_start_ms = now_ms;
        }
        break;

    case CHARM_RADIO_WIFI_OUTAGE_PENDING:
        if (wifi_up) {
            h->state = CHARM_RADIO_WIFI_ONLY;
            h->transition_start_ms = 0;
        } else if ((now_ms - h->transition_start_ms) >= (int64_t)CHARM_WIFI_OUTAGE_WAKE_MS) {
            if (cell && cell->initialized) {
                if (cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx)) {
                    /* Hold in WIFI_OUTAGE_PENDING while Rev A.1c cold-pack/OCV/audio/duty/cooldown gate vetoes LTE TX. */
                    break;
                }
                esp_err_t conn_err = charm_cellular_connect_at(cell, true);
                if (conn_err != ESP_OK) {
                    if (cell->state != CHARM_MODEM_STATE_OFF) {
                        (void)charm_cellular_power_off(cell);
                    }
                    /* Back off for another outage window rather than hot-looping PWRKEY on attach failure. */
                    h->transition_start_ms = now_ms;
                    break;
                }
            }
            h->gate_quiesced = false;
            __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
            h->ppp_dial_ms = now_ms;
            h->ppp_lost_ip_ms = 0;
            __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
            h->recovery_rtc_start_ms = 0;
            h->state = CHARM_RADIO_CELLULAR_ACTIVE;
            h->transition_start_ms = now_ms;
            h->cellular_wake_requested = true;
        }
        break;

    case CHARM_RADIO_CELLULAR_ACTIVE:
        if (wifi_up) {
            /* Rev A.1d (P1-FW-3): Check retained-RTC uplink TX activity immediately on initial
             * Wi-Fi return so active LTE TX overlapping Wi-Fi tears down on the very first tick. */
            if (cell && cell->initialized &&
                charm_cellular_is_uplink_tx_active(cell, uplink_rtc_now_ms) &&
                cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx)) {
                radio_teardown_cellular(h, cell);
            } else {
                h->state = CHARM_RADIO_WIFI_RECOVERING;
                h->transition_start_ms = now_ms;
                h->recovery_rtc_start_ms = uplink_rtc_now_ms;
            }
        } else if (cell && cell->initialized && charm_cellular_is_rf_tx_active(cell) &&
                   cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx)) {
            /* Enforce Rev A.1 OCV/cold-pack/audio/duty gate on already-active LTE session. */
            if (charm_cellular_set_rf_quiesced(cell, true) == ESP_OK) {
                __atomic_store_n(&h->ppp_connected, false, __ATOMIC_RELEASE);
                __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
                h->ppp_dial_ms = 0;
                h->ppp_lost_ip_ms = 0;
                __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
                h->gate_quiesced = true;
            } else {
                (void)charm_cellular_power_off(cell);
                __atomic_store_n(&h->ppp_connected, false, __ATOMIC_RELEASE);
                __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
                h->ppp_dial_ms = 0;
                h->ppp_lost_ip_ms = 0;
                __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
                h->gate_quiesced = false;
                h->cellular_shutdown_requested = true;
                h->state = CHARM_RADIO_WIFI_OUTAGE_PENDING;
                h->transition_start_ms = now_ms - (int64_t)CHARM_WIFI_OUTAGE_WAKE_MS;
            }
        } else if (cell && cell->initialized && h->gate_quiesced) {
            if (!cell->rf_quiesced) {
                h->gate_quiesced = false;
            } else if (!cell->tx_allowed || cell->tx_allowed(cell->tx_allowed_ctx)) {
                /* Veto cleared: restore AT+CFUN=1 (pre_power_on returns U31 to LTE RF1 first). */
                if (charm_cellular_set_rf_quiesced(cell, false) == ESP_OK) {
                    h->gate_quiesced = false;
                }
            }
        } else if (cell && cell->initialized) {
            /* Rev A.1d (R1 P2): If a dialed PPP_UP session never receives IP_EVENT_PPP_GOT_IP
             * within CHARM_PPP_GOT_IP_TIMEOUT_MS (30 s), arm bounded reconnect (LOST_IP never
             * fires if GOT_IP was never reached). */
            if (!__atomic_load_n(&h->ppp_reconnect_pending, __ATOMIC_ACQUIRE) &&
                !__atomic_load_n(&h->ppp_connected, __ATOMIC_ACQUIRE) &&
                __atomic_load_n(&cell->state, __ATOMIC_ACQUIRE) == CHARM_MODEM_STATE_PPP_UP &&
                !__atomic_load_n(&cell->rf_quiesced, __ATOMIC_ACQUIRE)) {
                if (h->ppp_dial_ms == 0) {
                    h->ppp_dial_ms = now_ms;
                } else if ((now_ms - h->ppp_dial_ms) >= (int64_t)CHARM_PPP_GOT_IP_TIMEOUT_MS) {
                    __atomic_store_n(&h->ppp_reconnect_pending, true, __ATOMIC_RELEASE);
                    h->ppp_lost_ip_ms = now_ms - (int64_t)CHARM_PPP_RECONNECT_BACKOFF_MS;
                }
            }
            if (__atomic_load_n(&h->ppp_reconnect_pending, __ATOMIC_ACQUIRE)) {
                /* Rev A.1d (P1-FW-5): Bounded reconnect after LOST_IP or GOT_IP timeout. */
                if (h->ppp_lost_ip_ms == 0) {
                    h->ppp_lost_ip_ms = now_ms;
                } else if ((now_ms - h->ppp_lost_ip_ms) >= (int64_t)CHARM_PPP_RECONNECT_BACKOFF_MS) {
                    uint8_t attempts = __atomic_load_n(&h->ppp_reconnect_attempts, __ATOMIC_ACQUIRE);
                    if (attempts >= CHARM_PPP_MAX_RECONNECT_ATTEMPTS) {
                        (void)charm_cellular_power_off(cell);
                        __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
                        h->ppp_dial_ms = 0;
                        h->ppp_lost_ip_ms = 0;
                        __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
                        h->cellular_shutdown_requested = true;
                        h->state = CHARM_RADIO_WIFI_OUTAGE_PENDING;
                        h->transition_start_ms = now_ms;
                    } else if (!cell->tx_allowed || cell->tx_allowed(cell->tx_allowed_ctx)) {
                        (void)__atomic_fetch_add(&h->ppp_reconnect_attempts, 1u, __ATOMIC_ACQ_REL);
                        (void)charm_cellular_power_off(cell);
                        esp_err_t rec_err = charm_cellular_connect_at(cell, true);
                        if (rec_err == ESP_OK) {
                            __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
                            h->ppp_dial_ms = now_ms;
                            h->ppp_lost_ip_ms = 0;
                            h->cellular_wake_requested = true;
                        } else {
                            if (cell->state != CHARM_MODEM_STATE_OFF) {
                                (void)charm_cellular_power_off(cell);
                            }
                            h->ppp_lost_ip_ms = now_ms;
                        }
                    }
                }
            }
        }
        break;

    case CHARM_RADIO_WIFI_RECOVERING:
        if (!wifi_up) {
            h->state = CHARM_RADIO_CELLULAR_ACTIVE;
            h->transition_start_ms = now_ms;
            h->recovery_rtc_start_ms = 0;
        } else if ((now_ms - h->transition_start_ms) >= (int64_t)CHARM_WIFI_STABLE_OFF_MS ||
                   (cell && cell->initialized &&
                    radio_uplink_overlapped_recovery(cell, h->recovery_rtc_start_ms, uplink_rtc_now_ms) &&
                    cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx))) {
            /* Shut down LTE after 300 s stable Wi-Fi OR immediately if active LTE uplink TX
             * (evaluated on retained-RTC uplink_rtc_now_ms, including short bursts between ticks)
             * violates the Wi-Fi/audio/VCELL/duty gate during recovery (preserving idle <300 s flap holdover). */
            radio_teardown_cellular(h, cell);
        }
        break;
    }
    return h->state;
}

charm_radio_state_t charm_radio_hysteresis_tick(charm_radio_hysteresis_t *h,
                                                bool wifi_up,
                                                int64_t now_ms,
                                                charm_cellular_t *cell)
{
    return charm_radio_hysteresis_tick_ex(h, wifi_up, now_ms, now_ms, cell);
}

void charm_radio_set_ppp_connected(charm_radio_hysteresis_t *h, bool up)
{
    if (!h) {
        return;
    }
    bool was_up = __atomic_exchange_n(&h->ppp_connected, up, __ATOMIC_ACQ_REL);
    if (up) {
        __atomic_store_n(&h->ppp_reconnect_pending, false, __ATOMIC_RELEASE);
        __atomic_store_n(&h->ppp_reconnect_attempts, 0u, __ATOMIC_RELEASE);
    } else if (was_up) {
        /* Rev A.1d (P1-FW-5): Schedule bounded reconnect on LOST_IP transition. */
        __atomic_store_n(&h->ppp_reconnect_pending, true, __ATOMIC_RELEASE);
    }
}

bool charm_radio_has_connectivity(const charm_radio_hysteresis_t *h,
                                  const charm_cellular_t *cell)
{
    /* Rev A.1d (P1-FW-5): Require actual IP reachability (Wi-Fi up or PPP GOT_IP),
     * keeping radio registration (REGISTERED) and pre-IP dial (PPP_UP without GOT_IP)
     * distinct from network reachability. */
    if (!h) {
        return false;
    }
    if (h->wifi_connected) {
        return true;
    }
    if (!__atomic_load_n(&h->ppp_connected, __ATOMIC_ACQUIRE)) {
        return false;
    }
    if (cell && cell->initialized) {
        return !__atomic_load_n(&cell->rf_quiesced, __ATOMIC_ACQUIRE) &&
               (__atomic_load_n(&cell->state, __ATOMIC_ACQUIRE) == CHARM_MODEM_STATE_PPP_UP);
    }
    return true;
}

void charm_radio_handle_remote_command(charm_radio_hysteresis_t *h,
                                       bool locate_on,
                                       bool wipe_arm)
{
    if (!h) {
        return;
    }
    h->locate_active = locate_on;
    if (wipe_arm) {
        h->wipe_pending = true;
    }
}

#if defined(ESP_PLATFORM)
bool __real_muse_wifi_connected(void);

static charm_radio_hysteresis_t *s_bound_hyst = NULL;
static charm_cellular_t *s_bound_cell = NULL;

void charm_radio_bind_sdk_hook(charm_radio_hysteresis_t *h, charm_cellular_t *cell)
{
    s_bound_hyst = h;
    s_bound_cell = cell;
}

bool __wrap_muse_wifi_connected(void)
{
    if (__real_muse_wifi_connected()) {
        return true;
    }
    return charm_radio_has_connectivity(s_bound_hyst, s_bound_cell);
}
#else
void charm_radio_bind_sdk_hook(charm_radio_hysteresis_t *h, charm_cellular_t *cell)
{
    (void)h;
    (void)cell;
}
#endif
