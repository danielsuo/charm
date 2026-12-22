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

static esp_err_t ppp_uart_tx(void *h, void *buffer, size_t len)
{
    (void)h;
    if (!s_uart1_ready || !buffer || len == 0) {
        return ESP_ERR_INVALID_STATE;
    }
    int written = uart_write_bytes(CHARM_MODEM_UART_PORT, (const char *)buffer, len);
    if (written > 0) {
        charm_cellular_note_uplink_tx_bytes(s_ppp_ctx,
                                            (int64_t)(esp_rtc_get_time_us() / 1000ULL),
                                            (size_t)written);
    }
    return (written == (int)len) ? ESP_OK : ESP_FAIL;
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
        s_ppp_ctx->rf_tx_active_until_ms = 0;
        s_ppp_ctx->uplink_mask_last_sec = 0;
        s_ppp_ctx->uplink_pending_mask_60s = 0u;
        memset(s_ppp_ctx->uplink_pending_ms_60s, 0, sizeof(s_ppp_ctx->uplink_pending_ms_60s));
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

static void esp_set_pwrkey(void *ctx, bool active)
{
    charm_exp_t *exp2 = (charm_exp_t *)ctx;
    if (exp2 && exp2->initialized) {
        if (active) {
            /* Ensure U31 RF SPDT is switched to LTE RF1 before pulsing PWRKEY. */
            (void)charm_exp_set_pin(exp2, CHARM_EXP2_RF_SW_GNSS, false);
        }
        (void)charm_exp_set_pin(exp2, CHARM_EXP2_MODEM_PWRKEY_CTL, active);
    }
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
            if (strstr(resp_buf, "\nOK") || strstr(resp_buf, "OK\r") ||
                strstr(resp_buf, "CONNECT") || strstr(resp_buf, "ERROR")) {
                break;
            }
        }
    }
    if (total == 0) {
        return ESP_ERR_TIMEOUT;
    }
    if (strstr(resp_buf, "ERROR")) {
        return ESP_FAIL;
    }
    return ESP_OK;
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

#define CHARM_UPLINK_WINDOW_MASK          ((UINT64_C(1) << 60) - UINT64_C(1))
#define CHARM_LTE_UPLINK_ACTIVE_WINDOW_MS 1000LL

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
    ctx->rf_tx_active_until_ms = 0;
    ctx->uplink_mask_last_sec = 0;
    ctx->uplink_pending_mask_60s = 0u;
    memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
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
                                          void (*hook)(void *ctx),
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
        ctx->pre_power_on(ctx->pre_power_on_ctx);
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
        ctx->transport.set_pwrkey(ctx->transport.ctx, true);
        transport_delay(ctx, ctx->profile->timings.pwrkey_on_ms);
        ctx->transport.set_pwrkey(ctx->transport.ctx, false);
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
    if (delta >= 60u) {
        ctx->uplink_pending_mask_60s = 0u;
        memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
    } else {
        unsigned d = (unsigned)delta;
        for (int i = 59; i >= (int)d; i--) {
            ctx->uplink_pending_ms_60s[i] = ctx->uplink_pending_ms_60s[i - (int)d];
        }
        for (unsigned i = 0u; i < d; i++) {
            ctx->uplink_pending_ms_60s[i] = 0u;
        }
        ctx->uplink_pending_mask_60s =
            (ctx->uplink_pending_mask_60s << d) & CHARM_UPLINK_WINDOW_MASK;
    }
    ctx->uplink_mask_last_sec = sec;
}

static void pending_add_ms_locked(charm_cellular_t *ctx, int64_t sec, uint32_t add_ms)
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
        if (age < 60u) {
            uint32_t sum = (uint32_t)ctx->uplink_pending_ms_60s[age] + add_ms;
            ctx->uplink_pending_ms_60s[age] = (sum > 1000u) ? 1000u : (uint16_t)sum;
            ctx->uplink_pending_mask_60s |= (UINT64_C(1) << (unsigned)age);
        }
    }
}

uint32_t charm_cellular_estimate_rf_tx_ms(size_t byte_len)
{
    if (byte_len == 0u) {
        return 0u;
    }
    uint64_t air_ms = ((uint64_t)byte_len * 8000ULL + (CHARM_LTE_RF_TX_CELL_EDGE_BPS - 1u)) /
                      CHARM_LTE_RF_TX_CELL_EDGE_BPS;
    uint64_t total = (uint64_t)CHARM_LTE_RF_TX_MIN_TAIL_MS + air_ms;
    if (total > CHARM_LTE_RF_TX_MAX_BURST_MS) {
        total = CHARM_LTE_RF_TX_MAX_BURST_MS;
    }
    return (uint32_t)total;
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
    pending_add_ms_locked(ctx, sec, 1000u);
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
        pending_add_ms_locked(ctx, cur_sec, (uint32_t)(seg_end - cur));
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
    if (byte_len == 0u) {
        return;
    }
    charm_cellular_note_uplink_tx_duration(ctx, now_ms, charm_cellular_estimate_rf_tx_ms(byte_len));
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
#if defined(ESP_PLATFORM)
    portEXIT_CRITICAL(&s_uplink_mux);
#endif
    if (pending == 0u) {
        return 0u;
    }
    int64_t now_sec = (now_ms >= 0) ? (now_ms / 1000) : 0;
    if (now_sec > last_sec) {
        uint64_t delta = (uint64_t)now_sec - (uint64_t)last_sec;
        return (delta >= 60u) ? 0u : ((pending << (unsigned)delta) & CHARM_UPLINK_WINDOW_MASK);
    }
    if (now_sec < last_sec) {
        uint64_t skew = (uint64_t)last_sec - (uint64_t)now_sec;
        return (skew >= 60u) ? 0u : ((pending >> (unsigned)skew) & CHARM_UPLINK_WINDOW_MASK);
    }
    return pending & CHARM_UPLINK_WINDOW_MASK;
}

uint32_t charm_cellular_drain_uplink_tx_buckets(charm_cellular_t *ctx, int64_t now_ms,
                                                uint16_t out_buckets_ms[60],
                                                int64_t *out_anchor_ms)
{
    int64_t clamped_now = (now_ms >= 0) ? now_ms : 0;
    if (out_buckets_ms) {
        memset(out_buckets_ms, 0, 60u * sizeof(uint16_t));
    }
    if (out_anchor_ms) {
        *out_anchor_ms = clamped_now;
    }
    if (!ctx || !ctx->initialized) {
        return 0u;
    }
    uint16_t local_ms[60];
#if defined(ESP_PLATFORM)
    portENTER_CRITICAL(&s_uplink_mux);
#endif
    uint64_t pending = ctx->uplink_pending_mask_60s;
    int64_t last_sec = ctx->uplink_mask_last_sec;
    if (pending != 0u) {
        memcpy(local_ms, ctx->uplink_pending_ms_60s, sizeof(local_ms));
        ctx->uplink_pending_mask_60s = 0u;
        memset(ctx->uplink_pending_ms_60s, 0, sizeof(ctx->uplink_pending_ms_60s));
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
        *out_anchor_ms = (anchor_sec <= (INT64_MAX / 1000)) ? (anchor_sec * 1000) : INT64_MAX;
    }
    uint32_t total_ms = 0u;
    for (unsigned i = 0u; i < 60u; i++) {
        if (local_ms[i] == 0u) {
            continue;
        }
        int64_t bucket_sec = last_sec - (int64_t)i;
        if (bucket_sec <= anchor_sec) {
            uint64_t age = (uint64_t)anchor_sec - (uint64_t)bucket_sec;
            if (age < 60u) {
                if (out_buckets_ms) {
                    uint32_t sum = (uint32_t)out_buckets_ms[age] + (uint32_t)local_ms[i];
                    out_buckets_ms[age] = (sum > 1000u) ? 1000u : (uint16_t)sum;
                }
                total_ms += (uint32_t)local_ms[i];
            }
        }
    }
    return total_ms;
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
         * so concurrent GNSS sync never switches U31 to RF2 while PA energizes (including on timeout). */
        cell_store_rf_state(ctx, ctx->state, false);
        if (ctx->pre_power_on) {
            ctx->pre_power_on(ctx->pre_power_on_ctx);
        }
    }
    char resp[128] = {0};
    const char *cmd = quiesce ? "AT+CFUN=4" : "AT+CFUN=1";
    esp_err_t err = ctx->transport.send_at(ctx->transport.ctx, cmd, resp, sizeof(resp), 3000u);
    if (err != ESP_OK) {
        return err;
    }
    if (quiesce) {
        /* Allow EG800Q PA + TX front-end to fully ramp down before cold-switching U31. */
        transport_delay(ctx, 25u);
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
    ctx->state = CHARM_MODEM_STATE_AT_READY;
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
        err = ctx->transport.send_at(ctx->transport.ctx, "ATD*99#", resp, sizeof(resp), 5000);
        if (err != ESP_OK) {
            cell_store_rf_state(ctx, CHARM_MODEM_STATE_ERROR, false);
            return err;
        }
        /* Publish PPP_UP before esp_ppp_start() so initial LCP frames sent by the tcpip task
         * are immediately counted by charm_cellular_note_uplink_tx_duration(). */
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
