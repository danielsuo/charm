/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_gnss.h"

#include <ctype.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.gnss";
static bool s_uart2_ready = false;

static void esp_gnss_delay_ms(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static esp_err_t esp_gnss_write_bytes(void *ctx, const uint8_t *data, size_t len)
{
    (void)ctx;
    if (!s_uart2_ready || !data || len == 0u) {
        return ESP_ERR_INVALID_STATE;
    }
    int n = uart_write_bytes(CHARM_GNSS_UART_PORT, (const char *)data, len);
    return (n == (int)len) ? ESP_OK : ESP_FAIL;
}

static int esp_gnss_read_bytes(void *ctx, uint8_t *out, size_t cap, uint32_t timeout_ms)
{
    (void)ctx;
    if (!s_uart2_ready || !out || cap == 0u) {
        return -1;
    }
    return uart_read_bytes(CHARM_GNSS_UART_PORT, out, cap, pdMS_TO_TICKS(timeout_ms));
}

static esp_err_t esp_gnss_set_baud(void *ctx, uint32_t baud)
{
    (void)ctx;
    if (!s_uart2_ready || baud == 0u) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Drain any in-flight $PCAS01 frame at the current baud rate before switching divisor. */
    (void)uart_wait_tx_done(CHARM_GNSS_UART_PORT, pdMS_TO_TICKS(100));
    esp_err_t err = uart_set_baudrate(CHARM_GNSS_UART_PORT, baud);
    if (err == ESP_OK) {
        (void)uart_flush_input(CHARM_GNSS_UART_PORT);
    }
    return err;
}

static void esp_gnss_set_pins_sleep(void *ctx, bool sleep_mode)
{
    (void)ctx;
    if (!s_uart2_ready) {
        return;
    }
    if (sleep_mode) {
        /* Release TXD/RXD to Hi-Z when +3V3_GNSS is gated OFF to prevent back-powering AT6558R. */
        (void)gpio_set_direction(CHARM_GNSS_UART_TX_GPIO, GPIO_MODE_DISABLE);
        (void)gpio_set_direction(CHARM_GNSS_UART_RX_GPIO, GPIO_MODE_DISABLE);
    } else {
        (void)uart_set_pin(CHARM_GNSS_UART_PORT, CHARM_GNSS_UART_TX_GPIO,
                           CHARM_GNSS_UART_RX_GPIO, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    }
}
#endif

esp_err_t charm_gnss_uart2_transport_init(charm_gnss_transport_t *out_transport,
                                          uint32_t baud_rate)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    uint32_t baud = baud_rate ? baud_rate : CHARM_GNSS_BAUD_INIT;
    if (!s_uart2_ready) {
        const uart_config_t ucfg = {
            .baud_rate = (int)baud,
            .data_bits = UART_DATA_8_BITS,
            .parity = UART_PARITY_DISABLE,
            .stop_bits = UART_STOP_BITS_1,
            .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
            .rx_flow_ctrl_thresh = 0,
            .source_clk = UART_SCLK_DEFAULT,
        };
        esp_err_t err = uart_driver_install(CHARM_GNSS_UART_PORT, 1024, 256, 0, NULL, 0);
        if (err != ESP_OK) {
            return err;
        }
        err = uart_param_config(CHARM_GNSS_UART_PORT, &ucfg);
        if (err == ESP_OK) {
            err = uart_set_pin(CHARM_GNSS_UART_PORT, CHARM_GNSS_UART_TX_GPIO,
                               CHARM_GNSS_UART_RX_GPIO, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
        }
        if (err != ESP_OK) {
            uart_driver_delete(CHARM_GNSS_UART_PORT);
            return err;
        }
        s_uart2_ready = true;
        /* Keep UART2 TX/RX Hi-Z until charm_gnss_power_on() enables +3V3_GNSS (prevent back-power). */
        esp_gnss_set_pins_sleep(NULL, true);
    } else {
        (void)uart_set_baudrate(CHARM_GNSS_UART_PORT, baud);
        esp_gnss_set_pins_sleep(NULL, true);
    }
    out_transport->write_bytes = esp_gnss_write_bytes;
    out_transport->read_bytes = esp_gnss_read_bytes;
    out_transport->set_baud = esp_gnss_set_baud;
    out_transport->set_pins_sleep = esp_gnss_set_pins_sleep;
    out_transport->delay_ms = esp_gnss_delay_ms;
    out_transport->ctx = NULL;
    return ESP_OK;
#else
    (void)baud_rate;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_gnss_uart2_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_uart2_ready) {
        esp_gnss_set_pins_sleep(NULL, true);
        uart_driver_delete(CHARM_GNSS_UART_PORT);
        s_uart2_ready = false;
    }
#endif
}

static void gnss_delay(const charm_gnss_t *ctx, uint32_t ms)
{
    if (ctx && ctx->transport.delay_ms) {
        ctx->transport.delay_ms(ctx->transport.ctx, ms);
    }
}

static int hex_val(char c)
{
    if (c >= '0' && c <= '9') {
        return c - '0';
    }
    if (c >= 'A' && c <= 'F') {
        return 10 + (c - 'A');
    }
    if (c >= 'a' && c <= 'f') {
        return 10 + (c - 'a');
    }
    return -1;
}

size_t charm_gnss_format_casic(char *out, size_t cap, const char *payload)
{
    if (!out || cap < 8u || !payload || !payload[0]) {
        return 0u;
    }
    uint8_t csum = 0u;
    for (const char *p = payload; *p; p++) {
        csum ^= (uint8_t)(*p);
    }
    int n = snprintf(out, cap, "$%s*%02X\r\n", payload, (unsigned)csum);
    if (n < 0 || (size_t)n >= cap) {
        out[0] = '\0';
        return 0u;
    }
    return (size_t)n;
}

bool charm_gnss_nmea_checksum_ok(const char *sentence)
{
    if (!sentence || sentence[0] != '$') {
        return false;
    }
    const char *star = strchr(sentence + 1, '*');
    if (!star) {
        return false;
    }
    int hi = hex_val(star[1]);
    int lo = hex_val(star[2]);
    if (hi < 0 || lo < 0 || star[3] != '\0') {
        return false;
    }
    uint8_t want = (uint8_t)((hi << 4) | lo);
    uint8_t got = 0u;
    for (const char *p = sentence + 1; p < star; p++) {
        got ^= (uint8_t)(*p);
    }
    return got == want;
}

static int casic_baud_code(uint32_t baud)
{
    switch (baud) {
    case 4800u:   return 0;
    case 9600u:   return 1;
    case 19200u:  return 2;
    case 38400u:  return 3;
    case 57600u:  return 4;
    case 115200u: return 5;
    default:      return -1;
    }
}

static bool parse_nmea_coord(const char *field, const char *hemi, bool is_lon, double *out_deg)
{
    if (!field || !isdigit((unsigned char)field[0]) ||
        !hemi || !hemi[0] || hemi[1] != '\0' || !out_deg) {
        return false;
    }
    char *endp = NULL;
    double raw = strtod(field, &endp);
    if (endp == field || *endp != '\0' || !isfinite(raw) || raw < 0.0) {
        return false;
    }
    double deg_int = floor(raw / 100.0);
    double mins = raw - (deg_int * 100.0);
    if (mins < 0.0 || mins >= 60.0) {
        return false;
    }
    double deg = deg_int + (mins / 60.0);
    double max_deg = is_lon ? 180.0 : 90.0;
    if (deg > max_deg) {
        return false;
    }
    char h = (char)toupper((unsigned char)hemi[0]);
    if (is_lon) {
        if (h == 'W') {
            deg = -deg;
        } else if (h != 'E') {
            return false;
        }
    } else {
        if (h == 'S') {
            deg = -deg;
        } else if (h != 'N') {
            return false;
        }
    }
    *out_deg = deg;
    return true;
}

static bool parse_float_field(const char *field, float *out_val)
{
    if (!field || !field[0] || !out_val) {
        return false;
    }
    char *endp = NULL;
    double v = strtod(field, &endp);
    if (endp == field || *endp != '\0' || !isfinite(v)) {
        return false;
    }
    *out_val = (float)v;
    return true;
}

static size_t split_nmea_fields(char *body, char *fields[], size_t max_fields)
{
    size_t n = 0u;
    char *p = body;
    while (n < max_fields) {
        fields[n++] = p;
        char *comma = strchr(p, ',');
        if (!comma) {
            break;
        }
        *comma = '\0';
        p = comma + 1;
    }
    return n;
}

static void parse_rmc(charm_gnss_t *ctx, char *fields[], size_t nf, int64_t now_ms)
{
    /* $xxRMC,utc,status,lat,NS,lon,EW,spd,cog,date,... */
    if (nf < 10u) {
        return;
    }
    bool active = (fields[2][0] == 'A' && fields[2][1] == '\0');
    if (!active) {
        if (fields[2][0] != 'V' || fields[2][1] != '\0') {
            return;
        }
        if (fields[1][0]) {
            snprintf(ctx->fix.utc_hhmmss, sizeof(ctx->fix.utc_hhmmss), "%.15s", fields[1]);
        }
        if (fields[9][0]) {
            snprintf(ctx->fix.utc_date, sizeof(ctx->fix.utc_date), "%.11s", fields[9]);
        }
        ctx->fix.valid = false;
        if (ctx->powered) {
            ctx->state = CHARM_GNSS_STATE_ACQUIRING;
        }
        return;
    }
    double lat = 0.0;
    double lon = 0.0;
    if (!parse_nmea_coord(fields[3], fields[4], false, &lat) ||
        !parse_nmea_coord(fields[5], fields[6], true, &lon)) {
        return;
    }
    if (fields[1][0]) {
        snprintf(ctx->fix.utc_hhmmss, sizeof(ctx->fix.utc_hhmmss), "%.15s", fields[1]);
    }
    if (fields[9][0]) {
        snprintf(ctx->fix.utc_date, sizeof(ctx->fix.utc_date), "%.11s", fields[9]);
    }
    ctx->fix.lat_deg = lat;
    ctx->fix.lon_deg = lon;
    (void)parse_float_field(fields[7], &ctx->fix.speed_knots);
    (void)parse_float_field(fields[8], &ctx->fix.course_deg);
    ctx->fix.valid = true;
    ctx->fix.last_fix_ms = now_ms;
    ctx->state = CHARM_GNSS_STATE_FIX_VALID;
}

static void parse_gga(charm_gnss_t *ctx, char *fields[], size_t nf, int64_t now_ms)
{
    /* $xxGGA,utc,lat,NS,lon,EW,quality,numSV,HDOP,alt,M,... */
    if (nf < 10u) {
        return;
    }
    char *endp = NULL;
    if (!fields[6][0] || !isdigit((unsigned char)fields[6][0])) {
        return;
    }
    long qual = strtol(fields[6], &endp, 10);
    if (endp == fields[6] || *endp != '\0' || qual < 0L || qual > 9L) {
        return;
    }

    uint8_t sats_used = ctx->fix.sats_used;
    bool have_sats = false;
    if (fields[7][0]) {
        if (!isdigit((unsigned char)fields[7][0])) {
            return;
        }
        long sv = strtol(fields[7], &endp, 10);
        if (endp == fields[7] || *endp != '\0' || sv < 0L || sv > 99L) {
            return;
        }
        sats_used = (uint8_t)sv;
        have_sats = true;
    }

    float hdop = ctx->fix.hdop;
    bool have_hdop = parse_float_field(fields[8], &hdop);

    if (qual == 0L) {
        if (fields[1][0]) {
            snprintf(ctx->fix.utc_hhmmss, sizeof(ctx->fix.utc_hhmmss), "%.15s", fields[1]);
        }
        ctx->fix.fix_quality = 0u;
        if (have_sats) {
            ctx->fix.sats_used = sats_used;
        }
        if (have_hdop) {
            ctx->fix.hdop = hdop;
        }
        ctx->fix.valid = false;
        if (ctx->powered) {
            ctx->state = CHARM_GNSS_STATE_ACQUIRING;
        }
        return;
    }
    double lat = 0.0;
    double lon = 0.0;
    if (!parse_nmea_coord(fields[2], fields[3], false, &lat) ||
        !parse_nmea_coord(fields[4], fields[5], true, &lon)) {
        return;
    }
    if (fields[1][0]) {
        snprintf(ctx->fix.utc_hhmmss, sizeof(ctx->fix.utc_hhmmss), "%.15s", fields[1]);
    }
    ctx->fix.fix_quality = (uint8_t)qual;
    if (have_sats) {
        ctx->fix.sats_used = sats_used;
    }
    if (have_hdop) {
        ctx->fix.hdop = hdop;
    }
    ctx->fix.lat_deg = lat;
    ctx->fix.lon_deg = lon;
    (void)parse_float_field(fields[9], &ctx->fix.alt_m);
    ctx->fix.valid = true;
    ctx->fix.last_fix_ms = now_ms;
    ctx->state = CHARM_GNSS_STATE_FIX_VALID;
}

static void handle_sentence(charm_gnss_t *ctx, const char *line, int64_t now_ms)
{
    if (!charm_gnss_nmea_checksum_ok(line)) {
        ctx->fix.sentences_bad_csum++;
        return;
    }
    ctx->fix.sentences_ok++;

    char work[sizeof(ctx->line_buf)];
    snprintf(work, sizeof(work), "%s", line + 1);
    char *star = strchr(work, '*');
    if (star) {
        *star = '\0';
    }
    char *fields[20] = {0};
    size_t nf = split_nmea_fields(work, fields, 20u);
    if (nf == 0u || strlen(fields[0]) != 5u) {
        return;
    }
    const char *type = fields[0] + 2;
    if (strcmp(type, "RMC") == 0) {
        parse_rmc(ctx, fields, nf, now_ms);
    } else if (strcmp(type, "GGA") == 0) {
        parse_gga(ctx, fields, nf, now_ms);
    }
}

esp_err_t charm_gnss_init(charm_gnss_t *ctx,
                          charm_exp_t *exp,
                          charm_exp_t *exp2,
                          const charm_gnss_transport_t *transport)
{
    if (!ctx || !exp || !exp->initialized || !exp2 || !exp2->initialized ||
        !transport || !transport->write_bytes || !transport->read_bytes) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(ctx, 0, sizeof(*ctx));
    ctx->exp = exp;
    ctx->exp2 = exp2;
    ctx->transport = *transport;
    ctx->baud = CHARM_GNSS_BAUD_INIT;
    ctx->state = CHARM_GNSS_STATE_OFF;
    ctx->initialized = true;
    /* Ensure UART2 pins start Hi-Z before +3V3_GNSS is gated ON. */
    if (ctx->transport.set_pins_sleep) {
        ctx->transport.set_pins_sleep(ctx->transport.ctx, true);
    }
    return ESP_OK;
}

void charm_gnss_deinit(charm_gnss_t *ctx)
{
    if (!ctx) {
        return;
    }
    if (ctx->initialized && ctx->powered) {
        (void)charm_gnss_power_off(ctx);
    }
    memset(ctx, 0, sizeof(*ctx));
}

esp_err_t charm_gnss_set_rf_switch(charm_gnss_t *ctx, bool gnss_path)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Cold-switch interlock: NEVER switch U31 BGS12P2L6E6327 to GNSS RF2 (CTRL=1) while
     * U3 EG800Q-NA RF TX is unquiesced (protects U31 against +23 dBm hot-switching and
     * keeps F1 B39162B4327P810 SAW behind 40-54 dB isolation). */
    if (gnss_path && ctx->lte_tx_active) {
        return ESP_ERR_INVALID_STATE;
    }
    bool hw_gnss = ((charm_exp_get_output_shadow(ctx->exp2) & CHARM_EXP2_RF_SW_GNSS) != 0u);
    bool changed = (ctx->rf_gnss_active != gnss_path) || (hw_gnss != gnss_path);
    esp_err_t err = charm_exp_set_pin(ctx->exp2, CHARM_EXP2_RF_SW_GNSS, gnss_path);
    if (err == ESP_OK) {
        ctx->rf_gnss_active = gnss_path;
        if (changed) {
            gnss_delay(ctx, 5u);
        }
    }
    return err;
}

esp_err_t charm_gnss_sync_rf_switch(charm_gnss_t *ctx, bool lte_active)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    ctx->lte_tx_active = lte_active;
    bool want_gnss = ctx->powered && !lte_active;
    bool hw_gnss = ((charm_exp_get_output_shadow(ctx->exp2) & CHARM_EXP2_RF_SW_GNSS) != 0u);
    if (want_gnss == ctx->rf_gnss_active && want_gnss == hw_gnss) {
        return ESP_OK;
    }
    return charm_gnss_set_rf_switch(ctx, want_gnss);
}

esp_err_t charm_gnss_power_on(charm_gnss_t *ctx,
                              uint8_t constellation_mask,
                              uint32_t fast_baud)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    uint8_t mask = (constellation_mask >= 1u && constellation_mask <= 7u) ? constellation_mask : 7u;
    ctx->constellation_mask = mask;
    ctx->line_len = 0u;
    ctx->line_overflow = false;
    memset(&ctx->fix, 0, sizeof(ctx->fix));

    /* Hold open-drain RST_N LOW while enabling +3V3_GNSS (U28 TPS22916CNYFPR + U33 TXU0202DCUR),
     * then release U26.4 to Hi-Z (R67 DNP; U29 internal RSTN PU pulls HIGH, 0 uA sleep leak). */
    esp_err_t err = charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, true);
    if (err != ESP_OK) {
        ctx->state = CHARM_GNSS_STATE_ERROR;
        return err;
    }
    err = charm_exp_set_pin(ctx->exp, CHARM_EXP_GNSS_PWR_EN, true);
    if (err != ESP_OK) {
        (void)charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, false);
        ctx->state = CHARM_GNSS_STATE_ERROR;
        return err;
    }
    if (ctx->transport.set_pins_sleep) {
        ctx->transport.set_pins_sleep(ctx->transport.ctx, false);
    }
    if (ctx->transport.set_baud) {
        (void)ctx->transport.set_baud(ctx->transport.ctx, CHARM_GNSS_BAUD_INIT);
    }
    ctx->baud = CHARM_GNSS_BAUD_INIT;
    gnss_delay(ctx, 20u);

    err = charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, false);
    if (err != ESP_OK) {
        if (ctx->transport.set_pins_sleep) {
            ctx->transport.set_pins_sleep(ctx->transport.ctx, true);
        }
        (void)charm_exp_set_pin(ctx->exp, CHARM_EXP_GNSS_PWR_EN, false);
        ctx->state = CHARM_GNSS_STATE_ERROR;
        return err;
    }
    /* AT6558R-5N32 cold-boot -> UART RX ready (~300-500 ms per DS-AT6558-R).
     * Wait 350 ms, then probe up to +500 ms (850 ms total) for first '$G' NMEA preamble at 9600
     * so $PCAS04 / $PCAS01 are never dropped mid-ROM-boot (avoids 9600 vs 115200 desync). */
    gnss_delay(ctx, 350u);
    if (ctx->transport.read_bytes) {
        bool saw_dollar = false;
        bool boot_ready = false;
        uint8_t probe[64];
        for (unsigned attempt = 0u; attempt < 10u && !boot_ready; attempt++) {
            int got = ctx->transport.read_bytes(ctx->transport.ctx, probe, sizeof(probe), 50u);
            for (int i = 0; i < got; i++) {
                if (saw_dollar && probe[i] == (uint8_t)'G') {
                    boot_ready = true;
                    break;
                }
                saw_dollar = (probe[i] == (uint8_t)'$');
            }
            if (got <= 0) {
                gnss_delay(ctx, 50u);
            }
        }
    }

    /* Configure constellation mask via CASIC $PCAS04. */
    char cmd[32];
    char payload[24];
    snprintf(payload, sizeof(payload), "PCAS04,%u", (unsigned)mask);
    size_t len = charm_gnss_format_casic(cmd, sizeof(cmd), payload);
    if (len > 0u) {
        err = ctx->transport.write_bytes(ctx->transport.ctx, (const uint8_t *)cmd, len);
        if (err != ESP_OK) {
            if (ctx->transport.set_pins_sleep) {
                ctx->transport.set_pins_sleep(ctx->transport.ctx, true);
            }
            (void)charm_gnss_set_rf_switch(ctx, false);
            (void)charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, false);
            (void)charm_exp_set_pin(ctx->exp, CHARM_EXP_GNSS_PWR_EN, false);
            ctx->state = CHARM_GNSS_STATE_ERROR;
            return err;
        }
        gnss_delay(ctx, 30u);
    }

    ctx->fast_baud_verified = true;
    ctx->fast_baud_miss_polls = 0u;
    int bcode = casic_baud_code(fast_baud);
    if (bcode >= 0 && fast_baud != CHARM_GNSS_BAUD_INIT) {
        snprintf(payload, sizeof(payload), "PCAS01,%d", bcode);
        len = charm_gnss_format_casic(cmd, sizeof(cmd), payload);
        if (len > 0u &&
            ctx->transport.write_bytes(ctx->transport.ctx, (const uint8_t *)cmd, len) == ESP_OK) {
            gnss_delay(ctx, 50u);
            if (!ctx->transport.set_baud ||
                ctx->transport.set_baud(ctx->transport.ctx, fast_baud) == ESP_OK) {
                ctx->baud = fast_baud;
                ctx->fast_baud_verified = false;
            }
        }
    }

    /* Cold-switch U31 BGS12P2L6E6327 (U26 P0.6) to GNSS RF2 ONLY when LTE RF TX is inactive/quiesced.
     * If LTE is transmitting, keep U31 on LTE RF1 (CTRL=0) until charm_gnss_sync_rf_switch(ctx, false). */
    err = ctx->lte_tx_active ? charm_gnss_set_rf_switch(ctx, false)
                             : charm_gnss_set_rf_switch(ctx, true);
    if (err != ESP_OK) {
        if (ctx->transport.set_pins_sleep) {
            ctx->transport.set_pins_sleep(ctx->transport.ctx, true);
        }
        (void)charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, false);
        (void)charm_exp_set_pin(ctx->exp, CHARM_EXP_GNSS_PWR_EN, false);
        ctx->state = CHARM_GNSS_STATE_ERROR;
        return err;
    }

    ctx->powered = true;
    ctx->state = CHARM_GNSS_STATE_ACQUIRING;
#if defined(ESP_PLATFORM)
    ESP_LOGI(TAG, "AT6558R-5N32 powered ON (constellation=0x%x, baud=%lu, rf_gnss=%d)",
             (unsigned)mask, (unsigned long)ctx->baud, ctx->rf_gnss_active ? 1 : 0);
#endif
    return ESP_OK;
}

esp_err_t charm_gnss_power_off(charm_gnss_t *ctx)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ctx->transport.set_pins_sleep) {
        ctx->transport.set_pins_sleep(ctx->transport.ctx, true);
    }
    esp_err_t err_sw = charm_gnss_set_rf_switch(ctx, false);
    esp_err_t err2 = charm_exp_set_open_drain_low(ctx->exp2, CHARM_EXP2_GNSS_RST_N, false);
    esp_err_t err1 = charm_exp_set_pin(ctx->exp, CHARM_EXP_GNSS_PWR_EN, false);
    ctx->powered = false;
    ctx->state = CHARM_GNSS_STATE_OFF;
    ctx->fix.valid = false;
    ctx->line_len = 0u;
    ctx->line_overflow = false;
    return (err1 != ESP_OK) ? err1 : ((err2 != ESP_OK) ? err2 : err_sw);
}

bool charm_gnss_feed_char(charm_gnss_t *ctx, char c, int64_t now_ms)
{
    if (!ctx || !ctx->initialized) {
        return false;
    }
    if (c == '$') {
        ctx->line_len = 0u;
        ctx->line_overflow = false;
        ctx->line_buf[ctx->line_len++] = '$';
        return false;
    }
    if (c == '\r' || c == '\n') {
        if (ctx->line_overflow || ctx->line_len == 0u) {
            ctx->line_len = 0u;
            ctx->line_overflow = false;
            return false;
        }
        ctx->line_buf[ctx->line_len] = '\0';
        ctx->line_len = 0u;
        uint32_t prev_ok = ctx->fix.sentences_ok;
        handle_sentence(ctx, ctx->line_buf, now_ms);
        return ctx->fix.sentences_ok != prev_ok;
    }
    if (ctx->line_overflow || ctx->line_len == 0u) {
        return false;
    }
    if (ctx->line_len + 1u >= sizeof(ctx->line_buf)) {
        ctx->line_overflow = true;
        ctx->line_len = 0u;
        return false;
    }
    ctx->line_buf[ctx->line_len++] = c;
    return false;
}

size_t charm_gnss_feed_bytes(charm_gnss_t *ctx, const uint8_t *data, size_t len, int64_t now_ms)
{
    if (!ctx || !ctx->initialized || !data) {
        return 0u;
    }
    size_t parsed = 0u;
    for (size_t i = 0u; i < len; i++) {
        if (charm_gnss_feed_char(ctx, (char)data[i], now_ms)) {
            parsed++;
        }
    }
    return parsed;
}

esp_err_t charm_gnss_poll(charm_gnss_t *ctx, uint32_t read_timeout_ms, int64_t now_ms)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!ctx->powered) {
        return ESP_OK;
    }
    uint8_t buf[256];
    int n = ctx->transport.read_bytes(ctx->transport.ctx, buf, sizeof(buf), read_timeout_ms);
    if (n < 0) {
        return ESP_FAIL;
    }
    size_t parsed = 0u;
    if (n > 0) {
        parsed = charm_gnss_feed_bytes(ctx, buf, (size_t)n, now_ms);
    }
    if (!ctx->fast_baud_verified && ctx->baud != CHARM_GNSS_BAUD_INIT) {
        if (parsed > 0u) {
            ctx->fast_baud_verified = true;
            ctx->fast_baud_miss_polls = 0u;
        } else if (++ctx->fast_baud_miss_polls >= 10u) {
            /* Fallback to 9600 bps if AT6558R rejected or missed $PCAS01. */
            if (!ctx->transport.set_baud ||
                ctx->transport.set_baud(ctx->transport.ctx, CHARM_GNSS_BAUD_INIT) == ESP_OK) {
                ctx->baud = CHARM_GNSS_BAUD_INIT;
            }
            ctx->fast_baud_verified = true;
            ctx->fast_baud_miss_polls = 0u;
        }
    }
    return ESP_OK;
}

esp_err_t charm_gnss_read_1pps(charm_gnss_t *ctx, bool *out_high)
{
    if (!ctx || !ctx->initialized || !out_high) {
        return ESP_ERR_INVALID_ARG;
    }
    uint16_t inputs = 0u;
    esp_err_t err = charm_exp_read_inputs(ctx->exp, &inputs);
    if (err != ESP_OK) {
        return err;
    }
    *out_high = ((inputs & CHARM_EXP_GNSS_1PPS) != 0u);
    return ESP_OK;
}

const char *charm_gnss_state_str(charm_gnss_state_t state)
{
    switch (state) {
    case CHARM_GNSS_STATE_OFF:       return "off";
    case CHARM_GNSS_STATE_ACQUIRING: return "acquiring";
    case CHARM_GNSS_STATE_FIX_VALID: return "fix_valid";
    case CHARM_GNSS_STATE_ERROR:     return "error";
    default:                         return "unknown";
    }
}
