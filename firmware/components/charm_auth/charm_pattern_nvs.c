/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_pattern.h"

#include <string.h>

#if defined(ESP_PLATFORM)
#include "esp_log.h"
#include "nvs.h"
#include "secure_random.h"

#define CHARM_LOCK_NS  "charm_lock"
#define CHARM_LOCK_KEY "pattern"
#define MUSE_PIN_NS    "muse"
#define MUSE_PIN_KEY   "passcode"

static const char *TAG = "charm.pattern_nvs";

charm_pattern_load_t charm_pattern_nvs_load(charm_pattern_rec_t *rec)
{
    if (!rec) {
        return CHARM_PATTERN_LOAD_UNREADABLE;
    }
    memset(rec, 0, sizeof(*rec));
    nvs_handle_t h;
    esp_err_t err = nvs_open(CHARM_LOCK_NS, NVS_READONLY, &h);
    if (err == ESP_OK) {
        size_t n = sizeof(*rec);
        err = nvs_get_blob(h, CHARM_LOCK_KEY, rec, &n);
        nvs_close(h);
        if (err == ESP_OK && n == sizeof(*rec) && rec->format == CHARM_PATTERN_FORMAT) {
            return CHARM_PATTERN_LOAD_OK;
        }
        if (err == ESP_OK) {
            ESP_LOGE(TAG, "invalid pattern blob (%u bytes): fail-closed", (unsigned)n);
            memset(rec, 0, sizeof(*rec));
            return CHARM_PATTERN_LOAD_UNREADABLE;
        }
    }
    memset(rec, 0, sizeof(*rec));
    if (err == ESP_ERR_NVS_NOT_FOUND) {
        return CHARM_PATTERN_LOAD_NONE;
    }
    ESP_LOGE(TAG, "pattern load error: %s: fail-closed", esp_err_to_name(err));
    return CHARM_PATTERN_LOAD_UNREADABLE;
}

static bool is_default_rec(const charm_pattern_rec_t *rec)
{
    charm_pattern_rec_t d = {.format = CHARM_PATTERN_FORMAT};
    return memcmp(rec, &d, sizeof(d)) == 0;
}

bool charm_pattern_nvs_save(const charm_pattern_rec_t *rec)
{
    if (!rec) {
        return false;
    }
    nvs_handle_t h;
    if (nvs_open(CHARM_LOCK_NS, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    esp_err_t err;
    if (is_default_rec(rec)) {
        err = nvs_erase_key(h, CHARM_LOCK_KEY);
        if (err == ESP_ERR_NVS_NOT_FOUND) {
            err = ESP_OK;
        }
    } else {
        err = nvs_set_blob(h, CHARM_LOCK_KEY, rec, sizeof(*rec));
    }
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "pattern save error: %s", esp_err_to_name(err));
    }
    return err == ESP_OK;
}

bool charm_pattern_nvs_salt(uint8_t salt[CHARM_PATTERN_SALT_LEN])
{
    return salt ? secure_random(salt, CHARM_PATTERN_SALT_LEN) : false;
}

charm_pattern_load_t charm_pin_nvs_load(muse_pass_rec_t *rec)
{
    if (!rec) {
        return CHARM_PATTERN_LOAD_UNREADABLE;
    }
    memset(rec, 0, sizeof(*rec));
    nvs_handle_t h;
    esp_err_t err = nvs_open(MUSE_PIN_NS, NVS_READONLY, &h);
    if (err == ESP_OK) {
        size_t n = sizeof(*rec);
        err = nvs_get_blob(h, MUSE_PIN_KEY, rec, &n);
        nvs_close(h);
        bool known = (n == sizeof(*rec) &&
                      (rec->format == MUSE_PASS_FORMAT || rec->format == 1)) ||
                     (n == MUSE_PASS_FORMAT_1_SIZE && rec->format == 1);
        if (err == ESP_OK && known) {
            return CHARM_PATTERN_LOAD_OK;
        }
        if (err == ESP_OK) {
            ESP_LOGE(TAG, "invalid PIN blob (%u bytes): fail-closed", (unsigned)n);
            memset(rec, 0, sizeof(*rec));
            return CHARM_PATTERN_LOAD_UNREADABLE;
        }
    }
    memset(rec, 0, sizeof(*rec));
    if (err == ESP_ERR_NVS_NOT_FOUND) {
        return CHARM_PATTERN_LOAD_NONE;
    }
    ESP_LOGE(TAG, "PIN load error: %s: fail-closed", esp_err_to_name(err));
    return CHARM_PATTERN_LOAD_UNREADABLE;
}

static bool is_default_pin_rec(const muse_pass_rec_t *rec)
{
    muse_pass_rec_t d = {.format = MUSE_PASS_FORMAT, .lock = MUSE_PASS_LOCK_SCREEN_OFF};
    return memcmp(rec, &d, sizeof(d)) == 0;
}

bool charm_pin_nvs_save(const muse_pass_rec_t *rec)
{
    if (!rec) {
        return false;
    }
    nvs_handle_t h;
    if (nvs_open(MUSE_PIN_NS, NVS_READWRITE, &h) != ESP_OK) {
        return false;
    }
    esp_err_t err;
    if (is_default_pin_rec(rec)) {
        err = nvs_erase_key(h, MUSE_PIN_KEY);
        if (err == ESP_ERR_NVS_NOT_FOUND) {
            err = ESP_OK;
        }
    } else {
        err = nvs_set_blob(h, MUSE_PIN_KEY, rec, sizeof(*rec));
    }
    if (err == ESP_OK) {
        err = nvs_commit(h);
    }
    nvs_close(h);
    if (err != ESP_OK) {
        ESP_LOGE(TAG, "PIN save error: %s", esp_err_to_name(err));
    }
    return err == ESP_OK;
}
#else
charm_pattern_load_t charm_pattern_nvs_load(charm_pattern_rec_t *rec)
{
    if (rec) {
        memset(rec, 0, sizeof(*rec));
    }
    return CHARM_PATTERN_LOAD_NONE;
}

bool charm_pattern_nvs_save(const charm_pattern_rec_t *rec)
{
    (void)rec;
    return true;
}

bool charm_pattern_nvs_salt(uint8_t salt[CHARM_PATTERN_SALT_LEN])
{
    (void)salt;
    return false;
}

charm_pattern_load_t charm_pin_nvs_load(muse_pass_rec_t *rec)
{
    if (rec) {
        memset(rec, 0, sizeof(*rec));
    }
    return CHARM_PATTERN_LOAD_NONE;
}

bool charm_pin_nvs_save(const muse_pass_rec_t *rec)
{
    (void)rec;
    return true;
}
#endif
