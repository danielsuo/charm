/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_cellular.h"

#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#if defined(ESP_PLATFORM)
#include "driver/gpio.h"
#include "driver/uart.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_netif.h"
#include "esp_netif_ppp.h"
#include "esp_rtc_time.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "charm.cellular";
static bool s_uart1_ready = false;
static esp_netif_t *s_ppp_netif = NULL;
static TaskHandle_t s_ppp_rx_task = NULL;
static volatile bool s_ppp_rx_run = false;
static charm_radio_hysteresis_t *s_ppp_hyst = NULL;
static charm_cellular_t *s_ppp_ctx = NULL;
static portMUX_TYPE s_uplink_mux = portMUX_INITIALIZER_UNLOCKED;

static int esp_ppp_raw_uart_write(void *io_ctx, const void *buf, size_t len)
{
    (void)io_ctx;
    return uart_write_bytes(CHARM_MODEM_UART_PORT, (const char *)buf, len);
}

static esp_err_t ppp_uart_tx(void *h, void *buffer, size_t len)
{
    (void)h;
    if (!s_uart1_ready || !buffer || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    return charm_cellular_ppp_tx(s_ppp_ctx,
                                 (int64_t)(esp_rtc_get_time_us() / 1000ULL),
                                 buffer, len,
                                 esp_ppp_raw_uart_write, NULL);
}

static void ppp_ip_event_handler(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    (void)arg;
    (void)base;
    (void)data;
    if (id == IP_EVENT_PPP_GOT_IP) {
        charm_radio_set_ppp_connected(s_ppp_hyst, true);
        ESP_LOGI(TAG, "PPPoS link up (GOT_IP)");
    } else if (id == IP_EVENT_PPP_LOST_IP) {
        charm_radio_set_ppp_connected(s_ppp_hyst, false);
        ESP_LOGW(TAG, "PPPoS link down (LOST_IP)");
    }
}

static void ppp_rx_pump_task(void *arg)
{
    (void)arg;
    uint8_t buf[512];
    while (s_ppp_rx_run && s_ppp_netif) {
        int n = uart_read_bytes(CHARM_MODEM_UART_PORT, buf, sizeof(buf), pdMS_TO_TICKS(100));
        if (n > 0 && s_ppp_netif) {
            (void)esp_netif_receive(s_ppp_netif, buf, (size_t)n, NULL);
        }
    }
    s_ppp_rx_task = NULL;
    vTaskDelete(NULL);
}

static esp_err_t esp_ppp_start(charm_cellular_t *ctx)
{
    if (!s_uart1_ready) {
        return ESP_ERR_INVALID_STATE;
    }
    s_ppp_ctx = ctx;
    if (!s_ppp_netif) {
        static const esp_netif_driver_ifconfig_t drv_cfg = {
            .handle = (void *)&s_uart1_ready,
            .transmit = ppp_uart_tx,
        };
        esp_netif_inherent_config_t base_cfg = ESP_NETIF_INHERENT_DEFAULT_PPP();
        esp_netif_config_t cfg = {
            .base = &base_cfg,
            .driver = &drv_cfg,
            .stack = ESP_NETIF_NETSTACK_DEFAULT_PPP,
        };
        s_ppp_netif = esp_netif_new(&cfg);
        if (!s_ppp_netif) {
            return ESP_ERR_NO_MEM;
        }
        (void)esp_event_handler_register(IP_EVENT, IP_EVENT_PPP_GOT_IP, &ppp_ip_event_handler, NULL);
        (void)esp_event_handler_register(IP_EVENT, IP_EVENT_PPP_LOST_IP, &ppp_ip_event_handler, NULL);
    }
    esp_netif_action_start(s_ppp_netif, NULL, 0, NULL);
    esp_netif_action_connected(s_ppp_netif, NULL, 0, NULL);
    if (!s_ppp_rx_task) {
        s_ppp_rx_run = true;
        if (xTaskCreate(ppp_rx_pump_task, "charm_ppp_rx", 3072, NULL, 5, &s_ppp_rx_task) != pdPASS) {
            s_ppp_rx_run = false;
            return ESP_ERR_NO_MEM;
        }
    }
    return ESP_OK;
}

static void esp_ppp_stop(void)
{
    s_ppp_rx_run = false;
    if (s_ppp_ctx) {
        /* Rev A.1c (P2-2): Flush pending RF TX buckets before zeroing uplink TX state. */
        if (s_ppp_ctx->on_tx_flush) {
            s_ppp_ctx->on_tx_flush(s_ppp_ctx->on_tx_flush_ctx);
        }
        portENTER_CRITICAL(&s_uplink_mux);
        s_ppp_ctx->has_uplink_tx = false;
        s_ppp_ctx->last_uplink_tx_ms = 0;
        s_ppp_ctx->rf_tx_air_until_ms = 0;
        s_ppp_ctx->rf_tx_active_until_ms = 0;
        s_ppp_ctx->uplink_mask_last_sec = 0;
        s_ppp_ctx->uplink_pending_mask_60s = 0u;
        memset(s_ppp_ctx->uplink_pending_ms_60s, 0, sizeof(s_ppp_ctx->uplink_pending_ms_60s));
        memset(s_ppp_ctx->uplink_pending_end_off_60s, 0, sizeof(s_ppp_ctx->uplink_pending_end_off_60s));
        portEXIT_CRITICAL(&s_uplink_mux);
        s_ppp_ctx = NULL;
    }
    charm_radio_set_ppp_connected(s_ppp_hyst, false);
    if (s_ppp_netif) {
        esp_netif_action_disconnected(s_ppp_netif, NULL, 0, NULL);
        esp_netif_action_stop(s_ppp_netif, NULL, 0, NULL);
    }
}

void charm_cellular_bind_hysteresis(charm_radio_hysteresis_t *h)
{
    s_ppp_hyst = h;
}

static void esp_delay_ms(void *ctx, uint32_t ms)
{
    (void)ctx;
    vTaskDelay(pdMS_TO_TICKS(ms));
}

static esp_err_t esp_set_pwrkey(void *ctx, bool active)
{
    return charm_cellular_exp2_set_pwrkey((charm_exp_t *)ctx, active, esp_delay_ms, NULL);
}

static esp_err_t esp_send_at(void *ctx, const char *cmd, char *resp_buf,
                             size_t resp_cap, uint32_t timeout_ms)
{
    (void)ctx;
    if (!s_uart1_ready || !cmd || !resp_buf || resp_cap == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    uart_flush_input(CHARM_MODEM_UART_PORT);
    uart_write_bytes(CHARM_MODEM_UART_PORT, cmd, strlen(cmd));
    uart_write_bytes(CHARM_MODEM_UART_PORT, "\r\n", 2);

    size_t total = 0;
    TickType_t deadline = xTaskGetTickCount() + pdMS_TO_TICKS(timeout_ms);
    resp_buf[0] = '\0';
    while (xTaskGetTickCount() < deadline && total + 1 < resp_cap) {
        int n = uart_read_bytes(CHARM_MODEM_UART_PORT,
                                (uint8_t *)(resp_buf + total),
                                resp_cap - 1 - total,
                                pdMS_TO_TICKS(50));
        if (n > 0) {
            total += (size_t)n;
            resp_buf[total] = '\0';
            if (charm_cellular_classify_at_response(resp_buf) != CHARM_AT_RESP_INCOMPLETE) {
                break;
            }
        }
    }
    if (total == 0) {
        return ESP_ERR_TIMEOUT;
    }
    return charm_cellular_validate_at_response(cmd, resp_buf);
}
#endif

esp_err_t charm_cellular_uart1_transport_init(charm_modem_transport_t *out_transport,
                                              charm_exp_t *exp2,
                                              uint32_t baud_rate)
{
    if (!out_transport) {
        return ESP_ERR_INVALID_ARG;
    }
#if defined(ESP_PLATFORM)
    if (!exp2 || !exp2->initialized) {
        return ESP_ERR_INVALID_ARG;
    }
    if (!s_uart1_ready) {
        (void)charm_exp_set_pin(exp2, CHARM_EXP2_MODEM_PWRKEY_CTL, false);

        const uart_config_t ucfg = {
            .baud_rate = (int)(baud_rate ? baud_rate : CHARM_MODEM_BAUD_INIT),
            .data_bits = UART_DATA_8_BITS,
            .parity = UART_PARITY_DISABLE,
            .stop_bits = UART_STOP_BITS_1,
            .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
            .rx_flow_ctrl_thresh = 0,
            .source_clk = UART_SCLK_DEFAULT,
        };
        esp_err_t err = uart_driver_install(CHARM_MODEM_UART_PORT, 2048, 512, 0, NULL, 0);
        if (err != ESP_OK) {
            return err;
        }
        err = uart_param_config(CHARM_MODEM_UART_PORT, &ucfg);
        if (err == ESP_OK) {
            err = uart_set_pin(CHARM_MODEM_UART_PORT, CHARM_GPIO_MODEM_TX,
                               CHARM_GPIO_MODEM_RX, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
        }
        if (err != ESP_OK) {
            uart_driver_delete(CHARM_MODEM_UART_PORT);
            return err;
        }
        s_uart1_ready = true;
    }
    out_transport->send_at = esp_send_at;
    out_transport->set_pwrkey = esp_set_pwrkey;
    out_transport->delay_ms = esp_delay_ms;
    out_transport->ctx = exp2;
    return ESP_OK;
#else
    (void)exp2;
    (void)baud_rate;
    memset(out_transport, 0, sizeof(*out_transport));
    return ESP_ERR_NOT_SUPPORTED;
#endif
}

void charm_cellular_uart1_transport_deinit(void)
{
#if defined(ESP_PLATFORM)
    if (s_uart1_ready) {
        uart_driver_delete(CHARM_MODEM_UART_PORT);
        s_uart1_ready = false;
    }
#endif
}

#define CHARM_UPLINK_WINDOW_MASK          ((UINT64_C(1) << CHARM_LTE_UPLINK_BUCKETS) - UINT64_C(1))
#define CHARM_UPLINK_MASK60               ((UINT64_C(1) << 60) - UINT64_C(1))
#define CHARM_LTE_UPLINK_ACTIVE_WINDOW_MS 1000LL

esp_err_t charm_cellular_exp2_set_pwrkey(charm_exp_t *exp2, bool active,
                                         void (*delay_ms)(void *ctx, uint32_t ms),
                                         void *delay_ctx)
{
    if (!exp2 || !exp2->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (active) {
        /* Rev A.1d (P1-FW-4): Require acknowledged U31 RF1 selection (CTRL=0) + 5 ms settle
         * before asserting MODEM_PWRKEY_CTL; abort cleanly on I2C NACK. */
        bool was_gnss = ((charm_exp_get_output_shadow(exp2) & CHARM_EXP2_RF_SW_GNSS) != 0u);
        esp_err_t rf_err = charm_exp_set_pin(exp2, CHARM_EXP2_RF_SW_GNSS, false);
        if (rf_err != ESP_OK) {
            return rf_err;
        }
        if (was_gnss && delay_ms) {
            delay_ms(delay_ctx, 5u);
        }
    }
    return charm_exp_set_pin(exp2, CHARM_EXP2_MODEM_PWRKEY_CTL, active);
}

static bool at_line_equals(const char *start, size_t len, const char *lit)
{
    size_t lit_len = strlen(lit);
    return len == lit_len && memcmp(start, lit, lit_len) == 0;
}

static bool at_line_starts_with(const char *start, size_t len, const char *prefix)
{
    size_t p_len = strlen(prefix);
    return len >= p_len && memcmp(start, prefix, p_len) == 0;
}

charm_at_resp_t charm_cellular_classify_at_response(const char *resp)
{
    if (!resp || resp[0] == '\0') {
        return CHARM_AT_RESP_INCOMPLETE;
    }
    bool saw_ok = false;
    bool saw_connect = false;
    const char *p = resp;
    while (*p != '\0') {
        while (*p == '\r' || *p == '\n') {
            p++;
        }
        if (*p == '\0') {
            break;
        }
        const char *line = p;
        while (*p != '\0' && *p != '\r' && *p != '\n') {
            p++;
        }
        const char *end = p;
        while (line < end && (*line == ' ' || *line == '\t')) {
            line++;
        }
        while (end > line && (end[-1] == ' ' || end[-1] == '\t')) {
            end--;
        }
        size_t len = (size_t)(end - line);
        if (len == 0u) {
            continue;
        }
        if (at_line_equals(line, len, "ERROR") ||
            at_line_starts_with(line, len, "+CME ERROR") ||
            at_line_starts_with(line, len, "+CMS ERROR") ||
            at_line_equals(line, len, "NO CARRIER") ||
            at_line_starts_with(line, len, "NO CARRIER ") ||
            at_line_equals(line, len, "BUSY") ||
            at_line_equals(line, len, "NO DIALTONE") ||
            at_line_equals(line, len, "NO ANSWER")) {
            return CHARM_AT_RESP_ERROR;
        }
        if (at_line_equals(line, len, "CONNECT") ||
            at_line_starts_with(line, len, "CONNECT ")) {
            saw_connect = true;
        } else if (at_line_equals(line, len, "OK")) {
            saw_ok = true;
        }
    }
    if (saw_connect) {
        return CHARM_AT_RESP_CONNECT;
    }
    if (saw_ok) {
        return CHARM_AT_RESP_OK;
    }
    return CHARM_AT_RESP_INCOMPLETE;
}

esp_err_t charm_cellular_validate_at_response(const char *cmd, const char *resp)
{
    charm_at_resp_t cls = charm_cellular_classify_at_response(resp);
    if (cls == CHARM_AT_RESP_ERROR) {
        return ESP_FAIL;
    }
    if (cls == CHARM_AT_RESP_INCOMPLETE) {
        return ESP_ERR_TIMEOUT;
    }
    bool is_dial = (cmd != NULL && strncmp(cmd, "ATD", 3) == 0);
    if (is_dial) {
        return (cls == CHARM_AT_RESP_CONNECT) ? ESP_OK : ESP_FAIL;
    }
    return (cls == CHARM_AT_RESP_OK) ? ESP_OK : ESP_FAIL;
}

static void clear_uplink_tx_state(charm_cellular_t *ctx)
{
    if (!ctx) {
        return;
    }
    /* Rev A.1c (P2-2): Drain pending TX buckets into RTC duty before clearing state on teardown/quiesce. */
    if (ctx->on_tx_flush) {
        ctx->on_tx_flush(ctx->on_tx_flush_ctx);
    }
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    ctx->has_uplink_tx = false;
    ctx->last_uplink_tx_ms = 0;
    ctx->rf_tx_air_until_ms = 0;
    ctx->rf_tx_active_until_ms = 0;
    ctx->uplink_mask_last_sec = 0;
    ctx->uplink_pending_mask_60s = 0u;
    memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
    memset(ctx->uplink_pending_end_off_60s, 0, sizeof(ctx->uplink_pending_end_off_60s));
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
}

static void transport_delay(const charm_cellular_t *ctx, uint32_t ms)
{
    if (ctx->transport.delay_ms) {
        ctx->transport.delay_ms(ctx->transport.ctx, ms);
    }
}

esp_err_t charm_cellular_init(charm_cellular_t *ctx,
                              charm_exp_t *exp,
                              const charm_modem_profile_t *profile,
                              const charm_modem_transport_t *transport,
                              const char *apn)
{
    if (!ctx || !exp || !exp->initialized || !transport || !transport->send_at) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(ctx, 0, sizeof(*ctx));
    ctx->exp = exp;
    ctx->profile = profile ? profile : charm_modem_profile_default();
    ctx->transport = *transport;
    if (apn && apn[0]) {
        snprintf(ctx->apn, sizeof(ctx->apn), "%s", apn);
    } else {
        snprintf(ctx->apn, sizeof(ctx->apn), "%s", "internet");
    }
    ctx->state = CHARM_MODEM_STATE_OFF;
    ctx->initialized = true;
    return ESP_OK;
}

void charm_cellular_deinit(charm_cellular_t *ctx)
{
    if (!ctx) {
        return;
    }
    if (ctx->initialized && ctx->state != CHARM_MODEM_STATE_OFF) {
        (void)charm_cellular_power_off(ctx);
    }
    ctx->initialized = false;
    ctx->state = CHARM_MODEM_STATE_OFF;
}

void charm_cellular_set_pre_power_on_hook(charm_cellular_t *ctx,
                                          esp_err_t (*hook)(void *ctx),
                                          void *hook_ctx)
{
    if (!ctx) {
        return;
    }
    ctx->pre_power_on = hook;
    ctx->pre_power_on_ctx = hook_ctx;
}

void charm_cellular_set_tx_gate(charm_cellular_t *ctx,
                                bool (*tx_allowed)(void *ctx),
                                void *gate_ctx)
{
    if (!ctx) {
        return;
    }
    ctx->tx_allowed = tx_allowed;
    ctx->tx_allowed_ctx = gate_ctx;
}

void charm_cellular_set_tx_reserve_hook(charm_cellular_t *ctx,
                                        charm_cellular_tx_reserve_fn_t reserve_fn,
                                        void *reserve_ctx)
{
    if (!ctx) {
        return;
    }
    ctx->tx_reserve = reserve_fn;
    ctx->tx_reserve_ctx = reserve_ctx;
}

void charm_cellular_set_tx_flush_hook(charm_cellular_t *ctx,
                                      void (*on_tx_flush)(void *ctx),
                                      void *flush_ctx)
{
    if (!ctx) {
        return;
    }
    ctx->on_tx_flush = on_tx_flush;
    ctx->on_tx_flush_ctx = flush_ctx;
}

static void cell_store_rf_state(charm_cellular_t *ctx, charm_modem_state_t st, bool quiesced)
{
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    __atomic_store_n(&ctx->state, st, __ATOMIC_RELEASE);
    __atomic_store_n(&ctx->rf_quiesced, quiesced, __ATOMIC_RELEASE);
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
}

esp_err_t charm_cellular_power_on(charm_cellular_t *ctx)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ctx->tx_allowed && !ctx->tx_allowed(ctx->tx_allowed_ctx)) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Publish POWERING_ON + !rf_quiesced BEFORE pre_power_on() acquires s_gnss_mu so concurrent
     * poll_buttons() sampling inside s_gnss_mu can never overwrite U31 back to GNSS RF2. */
    cell_store_rf_state(ctx, CHARM_MODEM_STATE_POWERING_ON, false);
    if (ctx->pre_power_on) {
        esp_err_t pre_err = ctx->pre_power_on(ctx->pre_power_on_ctx);
        if (pre_err != ESP_OK) {
            /* Rev A.1d (P1-FW-4): Abort cleanly without enabling MODEM_EN or pulsing PWRKEY
             * if U31 RF1 switch selection was not acknowledged. */
            cell_store_rf_state(ctx, CHARM_MODEM_STATE_OFF, false);
            return pre_err;
        }
    }
#if defined(ESP_PLATFORM)
    if (s_uart1_ready) {
        (void)uart_set_pin(CHARM_MODEM_UART_PORT, CHARM_GPIO_MODEM_TX, CHARM_GPIO_MODEM_RX,
                           UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE);
    }
#endif
    esp_err_t err = charm_exp_update_outputs(ctx->exp, CHARM_EXP_MODEM_EN, CHARM_EXP_MODEM_RST_CTL);
    if (err != ESP_OK) {
        cell_store_rf_state(ctx, CHARM_MODEM_STATE_ERROR, false);
        return err;
    }
    transport_delay(ctx, ctx->profile->timings.rail_settle_ms);
    if (ctx->transport.set_pwrkey) {
        esp_err_t pk_err = ctx->transport.set_pwrkey(ctx->transport.ctx, true);
        if (pk_err == ESP_OK) {
            transport_delay(ctx, ctx->profile->timings.pwrkey_on_ms);
            pk_err = ctx->transport.set_pwrkey(ctx->transport.ctx, false);
        }
        if (pk_err != ESP_OK) {
#if defined(ESP_PLATFORM)
            if (s_uart1_ready) {
                (void)gpio_set_direction(CHARM_GPIO_MODEM_TX, GPIO_MODE_DISABLE);
                (void)gpio_set_direction(CHARM_GPIO_MODEM_RX, GPIO_MODE_DISABLE);
            }
#endif
            esp_err_t cut_err = charm_exp_update_outputs(
                ctx->exp, 0u, CHARM_EXP_MODEM_EN | CHARM_EXP_MODEM_RST_CTL);
            cell_store_rf_state(
                ctx, (cut_err == ESP_OK) ? CHARM_MODEM_STATE_OFF : CHARM_MODEM_STATE_ERROR, false);
            return pk_err;
        }
    }
    transport_delay(ctx, ctx->profile->timings.boot_wait_ms);
    cell_store_rf_state(ctx, CHARM_MODEM_STATE_AT_READY, false);
    return ESP_OK;
}

esp_err_t charm_cellular_power_off(charm_cellular_t *ctx)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
#if defined(ESP_PLATFORM)
    esp_ppp_stop();
#endif
    char resp[128] = {0};
    if (ctx->profile->shutdown_cmd) {
        (void)ctx->transport.send_at(ctx->transport.ctx,
                                     ctx->profile->shutdown_cmd,
                                     resp, sizeof(resp), 1500);
        transport_delay(ctx, ctx->profile->timings.pwrkey_off_ms);
        /* Wait for EG800Q STATUS (U15 P1.7 via U23) to drop (up to 12 s) before cutting MODEM_VBAT. */
        for (unsigned poll = 0u; poll < 60u; poll++) {
            uint16_t in = 0u;
            if (charm_exp_read_inputs(ctx->exp, &in) != ESP_OK ||
                (in & CHARM_EXP_MODEM_STATUS) == 0u) {
                break;
            }
            transport_delay(ctx, 200u);
        }
        transport_delay(ctx, 200u);
    }
#if defined(ESP_PLATFORM)
    if (s_uart1_ready) {
        /* Release UART1 TX/RX to Hi-Z while U17 VCCA (+1V8_CELL) is unpowered. */
        (void)gpio_set_direction(CHARM_GPIO_MODEM_TX, GPIO_MODE_DISABLE);
        (void)gpio_set_direction(CHARM_GPIO_MODEM_RX, GPIO_MODE_DISABLE);
    }
#endif
    esp_err_t err = charm_exp_update_outputs(ctx->exp, 0u,
                                             CHARM_EXP_MODEM_EN | CHARM_EXP_MODEM_RST_CTL);
    if (ctx->on_tx_flush) {
        ctx->on_tx_flush(ctx->on_tx_flush_ctx);
    }
    clear_uplink_tx_state(ctx);
    cell_store_rf_state(ctx, (err == ESP_OK) ? CHARM_MODEM_STATE_OFF : CHARM_MODEM_STATE_ERROR, false);
    return err;
}

bool charm_cellular_is_rf_tx_active(const charm_cellular_t *ctx)
{
    if (!ctx || !ctx->initialized) {
        return false;
    }
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    charm_modem_state_t st = __atomic_load_n(&ctx->state, __ATOMIC_ACQUIRE);
    bool q = __atomic_load_n(&ctx->rf_quiesced, __ATOMIC_ACQUIRE);
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    return (st != CHARM_MODEM_STATE_OFF) && !q;
}

static int64_t cell_saturating_add_ms(int64_t base_ms, uint32_t add_ms)
{
    if (base_ms > INT64_MAX - (int64_t)add_ms) {
        return INT64_MAX;
    }
    return base_ms + (int64_t)add_ms;
}

static void pending_advance_to_sec_locked(charm_cellular_t *ctx, int64_t sec)
{
    if (ctx->uplink_pending_mask_60s == 0u) {
        ctx->uplink_mask_last_sec = sec;
        return;
    }
    if (sec <= ctx->uplink_mask_last_sec) {
        return;
    }
    uint64_t delta = (uint64_t)sec - (uint64_t)ctx->uplink_mask_last_sec;
    if (delta >= CHARM_LTE_UPLINK_BUCKETS) {
        ctx->uplink_pending_mask_60s = 0u;
        memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
        memset(ctx->uplink_pending_end_off_60s, 0, sizeof(ctx->uplink_pending_end_off_60s));
    } else {
        unsigned d = (unsigned)delta;
        for (int i = (int)CHARM_LTE_UPLINK_BUCKETS - 1; i >= (int)d; i--) {
            ctx->uplink_pending_ms_60s[i] = ctx->uplink_pending_ms_60s[i - (int)d];
            ctx->uplink_pending_end_off_60s[i] = ctx->uplink_pending_end_off_60s[i - (int)d];
        }
        for (unsigned i = 0u; i < d; i++) {
            ctx->uplink_pending_ms_60s[i] = 0u;
            ctx->uplink_pending_end_off_60s[i] = 0u;
        }
        ctx->uplink_pending_mask_60s =
            (ctx->uplink_pending_mask_60s << d) & CHARM_UPLINK_WINDOW_MASK;
    }
    ctx->uplink_mask_last_sec = sec;
}

static void pending_add_ms_locked(charm_cellular_t *ctx, int64_t sec,
                                  uint32_t add_ms, uint16_t end_off)
{
    if (add_ms == 0u) {
        return;
    }
    if (ctx->uplink_pending_mask_60s == 0u) {
        ctx->uplink_mask_last_sec = sec;
    } else if (sec > ctx->uplink_mask_last_sec) {
        pending_advance_to_sec_locked(ctx, sec);
    }
    if (sec <= ctx->uplink_mask_last_sec) {
        uint64_t age = (uint64_t)ctx->uplink_mask_last_sec - (uint64_t)sec;
        if (age < CHARM_LTE_UPLINK_BUCKETS) {
            uint32_t sum = (uint32_t)ctx->uplink_pending_ms_60s[age] + add_ms;
            ctx->uplink_pending_ms_60s[age] = (sum > 1000u) ? 1000u : (uint16_t)sum;
            uint16_t eo = (end_off == 0u || end_off > 1000u) ? 1000u : end_off;
            if (eo > ctx->uplink_pending_end_off_60s[age]) {
                ctx->uplink_pending_end_off_60s[age] = eo;
            }
            ctx->uplink_pending_mask_60s |= (UINT64_C(1) << (unsigned)age);
        }
    }
}

static uint32_t cell_estimate_air_ms(size_t byte_len)
{
    if (byte_len == 0u) {
        return 0u;
    }
    const uint32_t sat_ms = CHARM_LTE_TX_MAX_ACTIVE_MS + 1u;
    const uint64_t max_bytes = ((uint64_t)sat_ms * (uint64_t)CHARM_LTE_RF_TX_CELL_EDGE_BPS) / 8000ULL;
    if ((uint64_t)byte_len > max_bytes) {
        return sat_ms;
    }
    uint64_t air_ms = ((uint64_t)byte_len * 8000ULL + (CHARM_LTE_RF_TX_CELL_EDGE_BPS - 1u)) /
                      CHARM_LTE_RF_TX_CELL_EDGE_BPS;
    if (air_ms > (uint64_t)sat_ms) {
        return sat_ms;
    }
    return (uint32_t)air_ms;
}

uint32_t charm_cellular_estimate_rf_tx_ms(size_t byte_len)
{
    if (byte_len == 0u) {
        return 0u;
    }
    const uint32_t sat_ms = CHARM_LTE_TX_MAX_ACTIVE_MS + 1u;
    uint64_t total = (uint64_t)CHARM_LTE_RF_TX_MIN_TAIL_MS + (uint64_t)cell_estimate_air_ms(byte_len);
    if (total > (uint64_t)sat_ms) {
        total = (uint64_t)sat_ms;
    }
    return (uint32_t)total;
}

esp_err_t charm_cellular_ppp_tx(charm_cellular_t *ctx, int64_t now_ms,
                                const void *buf, size_t len,
                                charm_cellular_raw_tx_fn_t write_fn, void *io_ctx)
{
    if (!ctx || !ctx->initialized || !buf || len == 0u || !write_fn) {
        return ESP_ERR_INVALID_STATE;
    }
    const uint32_t sat_ms = CHARM_LTE_TX_MAX_ACTIVE_MS + 1u;
    int64_t clamped_now = (now_ms >= 0) ? now_ms : 0;
    uint32_t air_ms = cell_estimate_air_ms(len);

#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    charm_modem_state_t st = __atomic_load_n(&ctx->state, __ATOMIC_ACQUIRE);
    bool quiesced = __atomic_load_n(&ctx->rf_quiesced, __ATOMIC_ACQUIRE);
    /* Rev A.1d (P1-FW-2 R1): Serialize payload airtime behind queued frames (rf_tx_air_until_ms)
     * while allowing back-to-back frames to share a single 250 ms PA tail (rf_tx_active_until_ms),
     * and never clamp large writes below the 15,000 ms cap so oversized bursts cannot bypass duty. */
    int64_t air_start = clamped_now;
    if (ctx->has_uplink_tx && ctx->rf_tx_air_until_ms > air_start) {
        air_start = ctx->rf_tx_air_until_ms;
    }
    int64_t new_air_end = cell_saturating_add_ms(air_start, air_ms);
    int64_t new_pa_end = cell_saturating_add_ms(new_air_end, CHARM_LTE_RF_TX_MIN_TAIL_MS);
    int64_t eff_start = clamped_now;
    if (ctx->has_uplink_tx && ctx->rf_tx_active_until_ms > eff_start) {
        eff_start = ctx->rf_tx_active_until_ms;
    }
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif

    if (st != CHARM_MODEM_STATE_PPP_UP || quiesced) {
        return ESP_ERR_INVALID_STATE;
    }

    uint32_t add_ms = 0u;
    if (new_pa_end > eff_start) {
        uint64_t diff = (uint64_t)(new_pa_end - eff_start);
        add_ms = (diff > (uint64_t)sat_ms) ? sat_ms : (uint32_t)diff;
    }
    /* Rev A.1d (P1-FW-2): Pre-TX admission gate BEFORE writing UART bytes.
     * Production uses non-blocking tx_reserve (cached safety decision + atomic 60 s duty
     * reservation, never blocking I2C inside lwIP PPP callback); standalone callers without
     * tx_reserve fall back to tx_allowed. */
    bool reserved_via_hook = false;
    if (ctx->tx_reserve) {
        if (!ctx->tx_reserve(ctx->tx_reserve_ctx, eff_start, add_ms, clamped_now)) {
            return ESP_ERR_INVALID_STATE;
        }
        reserved_via_hook = true;
    } else if (ctx->tx_allowed) {
        if (!ctx->tx_allowed(ctx->tx_allowed_ctx)) {
            return ESP_ERR_INVALID_STATE;
        }
    }

    /* Record TX window before/alongside UART write; if tx_reserve already booked the exact
     * non-overlapping interval into RTC duty, only update air_until / active_until /
     * last_uplink_tx_ms to avoid double-counting on subsequent drains. */
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    if (!reserved_via_hook) {
        int64_t cur = eff_start;
        while (cur < new_pa_end) {
            int64_t cur_sec = cur / 1000;
            int64_t next_boundary =
                (cur_sec < (INT64_MAX / 1000)) ? ((cur_sec + 1) * 1000) : INT64_MAX;
            int64_t seg_end = (new_pa_end < next_boundary) ? new_pa_end : next_boundary;
            uint16_t end_off = (uint16_t)(seg_end - (cur_sec * 1000));
            pending_add_ms_locked(ctx, cur_sec, (uint32_t)(seg_end - cur), end_off);
            cur = seg_end;
        }
    }
    ctx->last_uplink_tx_ms = clamped_now;
    if (!ctx->has_uplink_tx || new_air_end > ctx->rf_tx_air_until_ms) {
        ctx->rf_tx_air_until_ms = new_air_end;
    }
    if (!ctx->has_uplink_tx || new_pa_end > ctx->rf_tx_active_until_ms) {
        ctx->rf_tx_active_until_ms = new_pa_end;
    }
    ctx->has_uplink_tx = true;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif

    int written = write_fn(io_ctx, buf, len);
    return (written == (int)len) ? ESP_OK : ESP_FAIL;
}

void charm_cellular_note_uplink_tx(charm_cellular_t *ctx, int64_t now_ms)
{
    if (!ctx || !ctx->initialized || ctx->state != CHARM_MODEM_STATE_PPP_UP || ctx->rf_quiesced) {
        return;
    }
    int64_t clamped_ms = (now_ms >= 0) ? now_ms : 0;
    int64_t sec = clamped_ms / 1000;
    int64_t active_until = cell_saturating_add_ms(clamped_ms, (uint32_t)CHARM_LTE_UPLINK_ACTIVE_WINDOW_MS);
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    pending_add_ms_locked(ctx, sec, 1000u, 1000u);
    ctx->last_uplink_tx_ms = clamped_ms;
    if (!ctx->has_uplink_tx || active_until > ctx->rf_tx_active_until_ms) {
        ctx->rf_tx_active_until_ms = active_until;
    }
    ctx->has_uplink_tx = true;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
}

void charm_cellular_note_uplink_tx_duration(charm_cellular_t *ctx, int64_t now_ms, uint32_t duration_ms)
{
    if (!ctx || !ctx->initialized || ctx->state != CHARM_MODEM_STATE_PPP_UP ||
        ctx->rf_quiesced || duration_ms == 0u || now_ms < 0) {
        return;
    }
    if (duration_ms > 60000u) {
        duration_ms = 60000u;
    }
    int64_t raw_end = cell_saturating_add_ms(now_ms, duration_ms);
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    /* Charge only the non-overlapping RF TX extension past any in-flight PA tail so
     * back-to-back UART writes never double-count wall-clock RF TX duration. */
    int64_t eff_start = now_ms;
    if (ctx->has_uplink_tx && ctx->rf_tx_active_until_ms > eff_start) {
        eff_start = ctx->rf_tx_active_until_ms;
    }
    int64_t cur = eff_start;
    while (cur < raw_end) {
        int64_t cur_sec = cur / 1000;
        int64_t next_boundary = (cur_sec < (INT64_MAX / 1000)) ? ((cur_sec + 1) * 1000) : INT64_MAX;
        int64_t seg_end = (raw_end < next_boundary) ? raw_end : next_boundary;
        uint16_t end_off = (uint16_t)(seg_end - (cur_sec * 1000));
        pending_add_ms_locked(ctx, cur_sec, (uint32_t)(seg_end - cur), end_off);
        cur = seg_end;
    }
    ctx->last_uplink_tx_ms = now_ms;
    if (!ctx->has_uplink_tx || raw_end > ctx->rf_tx_active_until_ms) {
        ctx->rf_tx_active_until_ms = raw_end;
    }
    ctx->has_uplink_tx = true;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
}

void charm_cellular_note_uplink_tx_bytes(charm_cellular_t *ctx, int64_t now_ms, size_t byte_len)
{
    if (!ctx || !ctx->initialized || ctx->state != CHARM_MODEM_STATE_PPP_UP ||
        ctx->rf_quiesced || byte_len == 0u || now_ms < 0) {
        return;
    }
    uint32_t air_ms = cell_estimate_air_ms(byte_len);
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    int64_t air_start = now_ms;
    if (ctx->has_uplink_tx && ctx->rf_tx_air_until_ms > air_start) {
        air_start = ctx->rf_tx_air_until_ms;
    }
    int64_t new_air_end = cell_saturating_add_ms(air_start, air_ms);
    int64_t new_pa_end = cell_saturating_add_ms(new_air_end, CHARM_LTE_RF_TX_MIN_TAIL_MS);
    int64_t eff_start = now_ms;
    if (ctx->has_uplink_tx && ctx->rf_tx_active_until_ms > eff_start) {
        eff_start = ctx->rf_tx_active_until_ms;
    }
    int64_t cur = eff_start;
    while (cur < new_pa_end) {
        int64_t cur_sec = cur / 1000;
        int64_t next_boundary =
            (cur_sec < (INT64_MAX / 1000)) ? ((cur_sec + 1) * 1000) : INT64_MAX;
        int64_t seg_end = (new_pa_end < next_boundary) ? new_pa_end : next_boundary;
        uint16_t end_off = (uint16_t)(seg_end - (cur_sec * 1000));
        pending_add_ms_locked(ctx, cur_sec, (uint32_t)(seg_end - cur), end_off);
        cur = seg_end;
    }
    ctx->last_uplink_tx_ms = now_ms;
    if (!ctx->has_uplink_tx || new_air_end > ctx->rf_tx_air_until_ms) {
        ctx->rf_tx_air_until_ms = new_air_end;
    }
    if (!ctx->has_uplink_tx || new_pa_end > ctx->rf_tx_active_until_ms) {
        ctx->rf_tx_active_until_ms = new_pa_end;
    }
    ctx->has_uplink_tx = true;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
}

bool charm_cellular_is_uplink_tx_active(const charm_cellular_t *ctx, int64_t now_ms)
{
    if (!ctx || !ctx->initialized || ctx->state != CHARM_MODEM_STATE_PPP_UP || ctx->rf_quiesced) {
        return false;
    }
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    bool has_tx = ctx->has_uplink_tx;
    int64_t last_ms = ctx->last_uplink_tx_ms;
    int64_t active_until = ctx->rf_tx_active_until_ms;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    if (!has_tx || now_ms < last_ms) {
        return false;
    }
    /* F3: Monotonic elapsed window covers sub-200 ms boundary bursts and cell-edge RF PA tail. */
    return now_ms < active_until;
}

bool charm_cellular_uplink_overlapped_since(const charm_cellular_t *ctx,
                                            int64_t since_ms, int64_t now_ms)
{
    if (!ctx || !ctx->initialized) {
        return false;
    }
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    charm_modem_state_t st = __atomic_load_n(&ctx->state, __ATOMIC_ACQUIRE);
    bool quiesced = __atomic_load_n(&ctx->rf_quiesced, __ATOMIC_ACQUIRE);
    bool has_tx = ctx->has_uplink_tx;
    int64_t last_ms = ctx->last_uplink_tx_ms;
    int64_t active_until = ctx->rf_tx_active_until_ms;
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    if (!has_tx || now_ms < last_ms) {
        return false;
    }
    if (st == CHARM_MODEM_STATE_PPP_UP && !quiesced && now_ms < active_until) {
        return true;
    }
    return active_until > since_ms;
}

uint64_t charm_cellular_drain_uplink_tx_mask(charm_cellular_t *ctx, int64_t now_ms)
{
    if (!ctx || !ctx->initialized) {
        return 0u;
    }
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    uint64_t pending = ctx->uplink_pending_mask_60s;
    int64_t last_sec = ctx->uplink_mask_last_sec;
    ctx->uplink_pending_mask_60s = 0u;
    memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
    memset(ctx->uplink_pending_end_off_60s, 0, sizeof(ctx->uplink_pending_end_off_60s));
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    if (pending == 0u) {
        return 0u;
    }
    int64_t now_sec = (now_ms >= 0) ? (now_ms / 1000) : 0;
    if (now_sec > last_sec) {
        uint64_t delta = (uint64_t)now_sec - (uint64_t)last_sec;
        return (delta >= 60u) ? 0u : ((pending << (unsigned)delta) & CHARM_UPLINK_MASK60);
    }
    if (now_sec < last_sec) {
        uint64_t skew = (uint64_t)last_sec - (uint64_t)now_sec;
        return (skew >= 60u) ? 0u : ((pending >> (unsigned)skew) & CHARM_UPLINK_MASK60);
    }
    return pending & CHARM_UPLINK_MASK60;
}

uint32_t charm_cellular_drain_uplink_tx_buckets_ex(charm_cellular_t *ctx, int64_t now_ms,
                                                   uint16_t out_buckets_ms[CHARM_LTE_UPLINK_BUCKETS],
                                                   uint16_t out_end_off[CHARM_LTE_UPLINK_BUCKETS],
                                                   int64_t *out_anchor_ms)
{
    int64_t clamped_now = (now_ms >= 0) ? now_ms : 0;
    if (out_buckets_ms) {
        memset(out_buckets_ms, 0, CHARM_LTE_UPLINK_BUCKETS * sizeof(uint16_t));
    }
    if (out_end_off) {
        memset(out_end_off, 0, CHARM_LTE_UPLINK_BUCKETS * sizeof(uint16_t));
    }
    if (out_anchor_ms) {
        *out_anchor_ms = clamped_now;
    }
    if (!ctx || !ctx->initialized) {
        return 0u;
    }
    uint16_t local_ms[CHARM_LTE_UPLINK_BUCKETS];
    uint16_t local_eo[CHARM_LTE_UPLINK_BUCKETS];
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    uint64_t pending = ctx->uplink_pending_mask_60s;
    int64_t last_sec = ctx->uplink_mask_last_sec;
    if (pending != 0u) {
        memcpy(local_ms, ctx->uplink_pending_ms_60s, sizeof(local_ms));
        memcpy(local_eo, ctx->uplink_pending_end_off_60s, sizeof(local_eo));
        ctx->uplink_pending_mask_60s = 0u;
        memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
        memset(ctx->uplink_pending_end_off_60s, 0, sizeof(ctx->uplink_pending_end_off_60s));
    }
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    if (pending == 0u) {
        return 0u;
    }
    int64_t now_sec = clamped_now / 1000;
    int64_t anchor_sec = (last_sec > now_sec) ? last_sec : now_sec;
    if (out_anchor_ms) {
        if (last_sec > now_sec) {
            *out_anchor_ms = (anchor_sec <= (INT64_MAX / 1000)) ? (anchor_sec * 1000) : INT64_MAX;
        } else {
            /* Preserve sub-second rem_ms of now_ms so age==60 partial-second clipping is exact! */
            *out_anchor_ms = clamped_now;
        }
    }
    uint32_t total_ms = 0u;
    for (unsigned i = 0u; i < CHARM_LTE_UPLINK_BUCKETS; i++) {
        if (local_ms[i] == 0u) {
            continue;
        }
        int64_t bucket_sec = last_sec - (int64_t)i;
        if (bucket_sec <= anchor_sec) {
            uint64_t age = (uint64_t)anchor_sec - (uint64_t)bucket_sec;
            if (age < CHARM_LTE_UPLINK_BUCKETS) {
                if (out_buckets_ms) {
                    uint32_t sum = (uint32_t)out_buckets_ms[age] + (uint32_t)local_ms[i];
                    out_buckets_ms[age] = (sum > 1000u) ? 1000u : (uint16_t)sum;
                }
                if (out_end_off && local_eo[i] > out_end_off[age]) {
                    out_end_off[age] = local_eo[i];
                }
                total_ms += (uint32_t)local_ms[i];
            }
        }
    }
    return total_ms;
}

uint32_t charm_cellular_drain_uplink_tx_buckets(charm_cellular_t *ctx, int64_t now_ms,
                                                uint16_t out_buckets_ms[60],
                                                int64_t *out_anchor_ms)
{
    uint16_t ext_ms[CHARM_LTE_UPLINK_BUCKETS];
    uint32_t total = charm_cellular_drain_uplink_tx_buckets_ex(ctx, now_ms, ext_ms, NULL, out_anchor_ms);
    if (out_buckets_ms) {
        memcpy(out_buckets_ms, ext_ms, 60u * sizeof(uint16_t));
    }
    return total;
}

esp_err_t charm_cellular_set_rf_quiesced(charm_cellular_t *ctx, bool quiesce)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ctx->state == CHARM_MODEM_STATE_OFF) {
        ctx->rf_quiesced = false;
        return ESP_OK;
    }
    if (ctx->rf_quiesced == quiesce) {
        return ESP_OK;
    }
    if (quiesce && ctx->state == CHARM_MODEM_STATE_PPP_UP) {
        /* Never drop active PPP data carrier to steal the shared antenna. */
        return ESP_ERR_INVALID_STATE;
    }
    if (!quiesce && ctx->tx_allowed && !ctx->tx_allowed(ctx->tx_allowed_ctx)) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!quiesce) {
        /* Fail-safe cold-switch order: publish !rf_quiesced BEFORE pre_power_on() and AT+CFUN=1
         * so concurrent GNSS sync never switches U31 to RF2 while PA energizes (including on timeout).
         * Rev A.1d (P1-FW-4): if U31 RF1 selection fails, stay quiesced (AT+CFUN=4) and abort AT+CFUN=1. */
        cell_store_rf_state(ctx, ctx->state, false);
        if (ctx->pre_power_on) {
            esp_err_t pre_err = ctx->pre_power_on(ctx->pre_power_on_ctx);
            if (pre_err != ESP_OK) {
                cell_store_rf_state(ctx, ctx->state, true);
                return pre_err;
            }
        }
    }
    char resp[128] = {0};
    const char *cmd = quiesce ? "AT+CFUN=4" : "AT+CFUN=1";
    esp_err_t err = ctx->transport.send_at(ctx->transport.ctx, cmd, resp, sizeof(resp), 3000u);
    if (err == ESP_OK) {
        err = charm_cellular_validate_at_response(cmd, resp);
    }
    if (err != ESP_OK) {
        return err;
    }
    if (quiesce) {
        /* Allow EG800Q PA + TX front-end to fully ramp down before cold-switching U31. */
        transport_delay(ctx, 25u);
        if (ctx->on_tx_flush) {
            ctx->on_tx_flush(ctx->on_tx_flush_ctx);
        }
        clear_uplink_tx_state(ctx);
        cell_store_rf_state(ctx, ctx->state, true);
    }
    return ESP_OK;
}

esp_err_t charm_cellular_hard_reset(charm_cellular_t *ctx)
{
    if (!ctx || !ctx->initialized) {
        return ESP_ERR_INVALID_STATE;
    }
    /* Rev A.1d (R1 P2): A hard-reset modem exits AT+CFUN=4 quiesce, so gate on tx_allowed
     * and acknowledged U31 RF1 selection before releasing reset into active RF. */
    if (ctx->tx_allowed && !ctx->tx_allowed(ctx->tx_allowed_ctx)) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ctx->pre_power_on) {
        esp_err_t pre_err = ctx->pre_power_on(ctx->pre_power_on_ctx);
        if (pre_err != ESP_OK) {
            return pre_err;
        }
    }
    esp_err_t err = charm_exp_set_pin(ctx->exp, CHARM_EXP_MODEM_RST_CTL, true);
    if (err != ESP_OK) {
        return err;
    }
    transport_delay(ctx, ctx->profile->timings.reset_pulse_ms);
    err = charm_exp_set_pin(ctx->exp, CHARM_EXP_MODEM_RST_CTL, false);
    if (err != ESP_OK) {
        return err;
    }
    transport_delay(ctx, ctx->profile->timings.boot_wait_ms);
    clear_uplink_tx_state(ctx);
    cell_store_rf_state(ctx, CHARM_MODEM_STATE_AT_READY, false);
    return ESP_OK;
}

esp_err_t charm_cellular_connect_at(charm_cellular_t *ctx, bool enter_ppp)
{
    if (!ctx || !ctx->initialized || !ctx->profile->build_init_cmds) {
        return ESP_ERR_INVALID_STATE;
    }
    if (ctx->state == CHARM_MODEM_STATE_OFF) {
        esp_err_t pwr_err = charm_cellular_power_on(ctx);
        if (pwr_err != ESP_OK) {
            return pwr_err;
        }
    }

    const char *cmds[16] = {0};
    char apn_buf[128] = {0};
    size_t n_cmds = 0;
    esp_err_t err = ctx->profile->build_init_cmds(ctx->profile, ctx->apn,
                                                  cmds, apn_buf, sizeof(apn_buf), &n_cmds);
    if (err != ESP_OK) {
        return err;
    }

    char resp[256] = {0};
    for (size_t i = 0; i < n_cmds; i++) {
        if (strcmp(cmds[i], "AT+CEREG?") == 0) {
            /* Poll EPS network registration until home (1) or roaming (5); abort on denied (3). */
            bool reg_ok = false;
            for (unsigned attempt = 0u; attempt < 30u; attempt++) {
                resp[0] = '\0';
                err = ctx->transport.send_at(ctx->transport.ctx, cmds[i], resp, sizeof(resp), 2000);
                if (err == ESP_OK) {
                    err = charm_cellular_validate_at_response(cmds[i], resp);
                }
                uint8_t stat = 0u;
                if (err == ESP_OK && charm_cellular_parse_cereg(resp, &stat)) {
                    if (stat == 1u || stat == 5u) {
                        reg_ok = true;
                        break;
                    }
                    if (stat == 3u) {
                        ctx->state = CHARM_MODEM_STATE_ERROR;
                        return ESP_FAIL;
                    }
                }
                transport_delay(ctx, 1000u);
            }
            if (!reg_ok) {
                ctx->state = CHARM_MODEM_STATE_ERROR;
                return ESP_ERR_TIMEOUT;
            }
            continue;
        }
        resp[0] = '\0';
        err = ctx->transport.send_at(ctx->transport.ctx, cmds[i], resp, sizeof(resp), 2000);
        if (err == ESP_OK) {
            err = charm_cellular_validate_at_response(cmds[i], resp);
        }
        if (err != ESP_OK) {
            if (strncmp(cmds[i], "AT+QSIMDET=", 11) == 0) {
                /* Best-effort for SIM hotplug detection; ignore if variant lacks +QSIMDET. */
                continue;
            }
#if defined(ESP_PLATFORM)
            ESP_LOGW(TAG, "[%s] cmd '%s' failed: %s", ctx->profile->name, cmds[i], resp);
#endif
            ctx->state = CHARM_MODEM_STATE_ERROR;
            return err;
        }
    }

    cell_store_rf_state(ctx, CHARM_MODEM_STATE_REGISTERED, ctx->rf_quiesced);
    if (enter_ppp) {
        /* Rev A.1d (R1 P2): Re-check tx_allowed right before ATD*99# after power_on + CEREG
         * polling so mid-attach Wi-Fi/audio/VCELL/duty vetoes abort dialing AND cached_safety_ms
         * is fresh before esp_ppp_start() transmits the initial LCP frame. */
        if (ctx->tx_allowed && !ctx->tx_allowed(ctx->tx_allowed_ctx)) {
            return ESP_ERR_INVALID_STATE;
        }
        resp[0] = '\0';
        err = ctx->transport.send_at(ctx->transport.ctx, "ATD*99#", resp, sizeof(resp), 5000);
        if (err == ESP_OK) {
            /* Rev A.1d (P1-FW-5): Require explicit CONNECT terminal token; reject NO CARRIER / BUSY / OK / echo. */
            err = charm_cellular_validate_at_response("ATD*99#", resp);
        }
        if (err != ESP_OK) {
            cell_store_rf_state(ctx, CHARM_MODEM_STATE_ERROR, false);
            return err;
        }
        /* Publish PPP_UP before esp_ppp_start() so initial LCP frames sent by the tcpip task
         * are immediately counted by charm_cellular_ppp_tx(). */
        cell_store_rf_state(ctx, CHARM_MODEM_STATE_PPP_UP, ctx->rf_quiesced);
#if defined(ESP_PLATFORM)
        err = esp_ppp_start(ctx);
        if (err != ESP_OK) {
            cell_store_rf_state(ctx, CHARM_MODEM_STATE_ERROR, false);
            return err;
        }
#endif
    }
    return ESP_OK;
}

bool charm_cellular_parse_csq(const char *resp, uint8_t *out_rssi, int16_t *out_dbm)
{
    if (!resp) {
        return false;
    }
    const char *p = strstr(resp, "+CSQ:");
    if (!p) {
        return false;
    }
    p += 5;
    while (*p == ' ' || *p == '\t') {
        p++;
    }
    char *endptr = NULL;
    long rssi = strtol(p, &endptr, 10);
    if (endptr == p || rssi < 0 || rssi > 99) {
        return false;
    }
    if (out_rssi) {
        *out_rssi = (uint8_t)rssi;
    }
    if (out_dbm) {
        *out_dbm = (rssi <= 31) ? (int16_t)(-113 + 2 * (int16_t)rssi) : 0;
    }
    return true;
}

bool charm_cellular_parse_cereg(const char *resp, uint8_t *out_stat)
{
    if (!resp) {
        return false;
    }
    const char *p = strstr(resp, "+CEREG:");
    if (!p) {
        p = strstr(resp, "+CREG:");
        if (!p) {
            return false;
        }
        p += 6;
    } else {
        p += 7;
    }
    const char *eol = strpbrk(p, "\r\n");
    const char *comma = strchr(p, ',');
    if (comma && eol && comma > eol) {
        comma = NULL;
    }
    const char *num_start = comma ? (comma + 1) : p;
    while (*num_start == ' ' || *num_start == '\t') {
        num_start++;
    }
    char *endptr = NULL;
    long stat = strtol(num_start, &endptr, 10);
    if (endptr == num_start || stat < 0 || stat > 15) {
        return false;
    }
    if (out_stat) {
        *out_stat = (uint8_t)stat;
    }
    return true;
}

esp_err_t charm_cellular_query_status(charm_cellular_t *ctx, charm_cellular_status_t *out)
{
    if (!ctx || !ctx->initialized || !out) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(out, 0, sizeof(*out));
    out->kind = ctx->profile->kind;
    out->state = ctx->state;
    out->csq_rssi = 99;

    char resp[192] = {0};
    if (ctx->transport.send_at(ctx->transport.ctx, "AT+CPIN?", resp, sizeof(resp), 1000) == ESP_OK &&
        strstr(resp, "READY") != NULL) {
        out->sim_ready = true;
    }
    if (ctx->transport.send_at(ctx->transport.ctx, "AT+CSQ", resp, sizeof(resp), 1000) == ESP_OK) {
        (void)charm_cellular_parse_csq(resp, &out->csq_rssi, &out->rssi_dbm);
    }
    if (ctx->transport.send_at(ctx->transport.ctx, "AT+CEREG?", resp, sizeof(resp), 1000) == ESP_OK) {
        if (charm_cellular_parse_cereg(resp, &out->cereg_stat)) {
            out->network_registered = (out->cereg_stat == 1u || out->cereg_stat == 5u);
        }
    }
    return ESP_OK;
}
