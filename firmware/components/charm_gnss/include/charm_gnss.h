/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * G1 Standalone GNSS driver for AT6558R-5N32 (C500608) over UART2
 * (GPIO2 RXD <- U33 <- AT6558R TXD, GPIO18 TXD -> U33 -> AT6558R RXD), power-gated via
 * U15 P0.7 (U28 TPS22916CNYFPR +3V3_GNSS), U15 P1.1 (1PPS), open-drain U26 P0.3 (RST_N).
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "board_charm.h"
#include "expander_pca9535.h"

#ifdef __cplusplus
extern "C" {
#endif

typedef enum {
    CHARM_GNSS_STATE_OFF = 0,
    CHARM_GNSS_STATE_ACQUIRING = 1,
    CHARM_GNSS_STATE_FIX_VALID = 2,
    CHARM_GNSS_STATE_ERROR = 3,
} charm_gnss_state_t;

/* Abstract UART + pin-sleep transport seam for host tests and ESP32 UART2. */
typedef struct {
    esp_err_t (*write_bytes)(void *ctx, const uint8_t *data, size_t len);
    int (*read_bytes)(void *ctx, uint8_t *out, size_t cap, uint32_t timeout_ms);
    esp_err_t (*set_baud)(void *ctx, uint32_t baud);
    void (*set_pins_sleep)(void *ctx, bool sleep_mode);
    void (*delay_ms)(void *ctx, uint32_t ms);
    void *ctx;
} charm_gnss_transport_t;

typedef struct {
    bool valid;
    uint8_t fix_quality;
    uint8_t sats_used;
    double lat_deg;
    double lon_deg;
    float alt_m;
    float hdop;
    float speed_knots;
    float course_deg;
    char utc_hhmmss[16];
    char utc_date[12];
    int64_t last_fix_ms;
    uint32_t sentences_ok;
    uint32_t sentences_bad_csum;
} charm_gnss_fix_t;

typedef struct {
    charm_exp_t *exp;
    charm_exp_t *exp2;
    charm_gnss_transport_t transport;
    charm_gnss_state_t state;
    charm_gnss_fix_t fix;
    uint32_t baud;
    uint8_t constellation_mask;
    char line_buf[128];
    size_t line_len;
    bool line_overflow;
    bool lte_tx_active;   /* Cold-switch interlock: blocks U31 RF_SW_GNSS=1 while LTE PA active */
    bool fast_baud_verified; /* Set on first valid NMEA frame after $PCAS01 switch */
    uint8_t fast_baud_miss_polls; /* Auto-fallback to 9600 after 10 empty/garbled polls */
    bool rf_gnss_active;
    bool powered;
    bool initialized;
} charm_gnss_t;

esp_err_t charm_gnss_uart2_transport_init(charm_gnss_transport_t *out_transport,
                                          uint32_t baud_rate);
void charm_gnss_uart2_transport_deinit(void);

esp_err_t charm_gnss_init(charm_gnss_t *ctx,
                          charm_exp_t *exp,
                          charm_exp_t *exp2,
                          const charm_gnss_transport_t *transport);
void charm_gnss_deinit(charm_gnss_t *ctx);

esp_err_t charm_gnss_set_rf_switch(charm_gnss_t *ctx, bool gnss_path);
esp_err_t charm_gnss_sync_rf_switch(charm_gnss_t *ctx, bool lte_active);
esp_err_t charm_gnss_power_on(charm_gnss_t *ctx,
                              uint8_t constellation_mask,
                              uint32_t fast_baud);
esp_err_t charm_gnss_power_off(charm_gnss_t *ctx);
esp_err_t charm_gnss_poll(charm_gnss_t *ctx, uint32_t read_timeout_ms, int64_t now_ms);
esp_err_t charm_gnss_read_1pps(charm_gnss_t *ctx, bool *out_high);

size_t charm_gnss_format_casic(char *out, size_t cap, const char *payload);
bool charm_gnss_nmea_checksum_ok(const char *sentence);
bool charm_gnss_feed_char(charm_gnss_t *ctx, char c, int64_t now_ms);
size_t charm_gnss_feed_bytes(charm_gnss_t *ctx, const uint8_t *data, size_t len, int64_t now_ms);

const char *charm_gnss_state_str(charm_gnss_state_t state);

#ifdef __cplusplus
}
#endif
