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

charm_radio_state_t charm_radio_hysteresis_tick(charm_radio_hysteresis_t *h,
                                                bool wifi_up,
                                                int64_t now_ms,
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
            h->state = CHARM_RADIO_CELLULAR_ACTIVE;
            h->transition_start_ms = now_ms;
            h->cellular_wake_requested = true;
        }
        break;

    case CHARM_RADIO_CELLULAR_ACTIVE:
        if (wifi_up) {
            h->state = CHARM_RADIO_WIFI_RECOVERING;
            h->transition_start_ms = now_ms;
        } else if (cell && cell->initialized && charm_cellular_is_rf_tx_active(cell) &&
                   cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx)) {
            /* Enforce Rev A.1 OCV/cold-pack/audio/duty gate on already-active LTE session. */
            if (charm_cellular_set_rf_quiesced(cell, true) == ESP_OK) {
                h->ppp_connected = false;
                h->gate_quiesced = true;
            } else {
                (void)charm_cellular_power_off(cell);
                h->ppp_connected = false;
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
        }
        break;

    case CHARM_RADIO_WIFI_RECOVERING:
        if (!wifi_up) {
            h->state = CHARM_RADIO_CELLULAR_ACTIVE;
            h->transition_start_ms = now_ms;
        } else if ((now_ms - h->transition_start_ms) >= (int64_t)CHARM_WIFI_STABLE_OFF_MS ||
                   (cell && cell->initialized &&
                    charm_cellular_is_uplink_tx_active(cell, now_ms) &&
                    cell->tx_allowed && !cell->tx_allowed(cell->tx_allowed_ctx))) {
            /* Shut down LTE after 300 s stable Wi-Fi OR immediately if active LTE uplink TX
             * violates the Wi-Fi/audio/VCELL/duty gate during recovery (preserving idle <300 s flap holdover). */
            h->state = CHARM_RADIO_WIFI_ONLY;
            h->transition_start_ms = 0;
            h->cellular_shutdown_requested = true;
            h->ppp_connected = false;
            h->gate_quiesced = false;
            if (cell && cell->initialized) {
                /* Rev A.1c (P2-2): Flush any pending uplink TX buckets into RTC duty before teardown. */
                if (cell->on_tx_flush) {
                    cell->on_tx_flush(cell->on_tx_flush_ctx);
                }
                (void)charm_cellular_power_off(cell);
            }
        }
        break;
    }
    return h->state;
}

void charm_radio_set_ppp_connected(charm_radio_hysteresis_t *h, bool up)
{
    if (h) {
        h->ppp_connected = up;
    }
}

bool charm_radio_has_connectivity(const charm_radio_hysteresis_t *h,
                                  const charm_cellular_t *cell)
{
    if (h && (h->wifi_connected || h->ppp_connected)) {
        return true;
    }
    if (cell && cell->initialized && !cell->rf_quiesced &&
        (cell->state == CHARM_MODEM_STATE_PPP_UP || cell->state == CHARM_MODEM_STATE_REGISTERED)) {
        return true;
    }
    return false;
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
