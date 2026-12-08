/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Pure-C Android-style 3x3 swipe pattern lock rules, geometry, hit-testing,
 * Android midpoint auto-bridge, salted SHA-256 verification, and exponential backoff.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "muse_passcode_core.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_PATTERN_NODES        9u
#define CHARM_PATTERN_MIN_LEN      4u
#define CHARM_PATTERN_MAX_LEN      9u
#define CHARM_PATTERN_SALT_LEN     16u
#define CHARM_PATTERN_HASH_LEN     32u
#define CHARM_PATTERN_FORMAT       1u
#define CHARM_PATTERN_TAG          "charm-pattern-v1"
#define CHARM_PATTERN_FREE_TRIES   5u
#define CHARM_PATTERN_WAIT_LEVELS  5u

typedef struct {
    uint8_t format;
    uint8_t on;
    uint8_t tries;
    uint8_t wait_level;
    uint8_t salt[CHARM_PATTERN_SALT_LEN];
    uint8_t hash[CHARM_PATTERN_HASH_LEN];
    uint8_t reserved;
} charm_pattern_rec_t;

typedef enum {
    CHARM_PATTERN_RIGHT = 0,
    CHARM_PATTERN_WRONG = 1,
    CHARM_PATTERN_WAIT = 2,
    CHARM_PATTERN_WAITING = 3,
    CHARM_PATTERN_TOO_SHORT = 4,
} charm_pattern_result_t;

typedef enum {
    CHARM_PATTERN_LOAD_NONE = 0,
    CHARM_PATTERN_LOAD_OK = 1,
    CHARM_PATTERN_LOAD_UNREADABLE = 2,
} charm_pattern_load_t;

typedef struct {
    charm_pattern_rec_t rec;
    bool locked;
    int64_t wait_until_ms;
    bool dirty;
    bool unreadable;
} charm_pattern_t;

typedef struct {
    int w;
    int h;
    float grid_x;
    float grid_y;
    float grid_size;
    float pitch;
    float hit_r;
    float dot_r;
    float node_x[CHARM_PATTERN_NODES];
    float node_y[CHARM_PATTERN_NODES];
} charm_pattern_geom_t;

typedef struct {
    bool down;
    uint8_t nodes[CHARM_PATTERN_MAX_LEN];
    uint8_t len;
    uint16_t used_mask;
    int32_t cur_x;
    int32_t cur_y;
} charm_pattern_stroke_t;

/* 3x3 layout & hit-testing (pure math, host-testable). */
void charm_pattern_geom_init(charm_pattern_geom_t *g, int w, int h);
int charm_pattern_hit_node(const charm_pattern_geom_t *g, int x, int y);
int charm_pattern_midpoint(int a, int b);

/* Stroke tracking with Android-style unvisited midpoint auto-bridge. */
bool charm_pattern_stroke_down(charm_pattern_stroke_t *st,
                               const charm_pattern_geom_t *g,
                               int x,
                               int y);
bool charm_pattern_stroke_move(charm_pattern_stroke_t *st,
                               const charm_pattern_geom_t *g,
                               int x,
                               int y);
size_t charm_pattern_stroke_up(charm_pattern_stroke_t *st,
                               uint8_t out_nodes[CHARM_PATTERN_MAX_LEN]);

/* State & cryptographic verification. */
int charm_pattern_wait_s(int level);
int64_t charm_pattern_wait_left_ms(const charm_pattern_t *p, int64_t now_ms);
void charm_pattern_init(charm_pattern_t *p, const charm_pattern_rec_t *rec, int64_t now_ms);
void charm_pattern_init_unreadable(charm_pattern_t *p);
bool charm_pattern_is_valid_seq(const uint8_t *nodes, size_t len);
bool charm_pattern_set(charm_pattern_t *p,
                       const uint8_t *nodes,
                       size_t len,
                       const uint8_t salt[CHARM_PATTERN_SALT_LEN],
                       muse_pass_sha256_t sha);
charm_pattern_result_t charm_pattern_check(charm_pattern_t *p,
                                           const uint8_t *nodes,
                                           size_t len,
                                           int64_t now_ms,
                                           muse_pass_sha256_t sha);
void charm_pattern_turn_off(charm_pattern_t *p);
void charm_pattern_lock_now(charm_pattern_t *p);
void charm_pattern_forget(charm_pattern_t *p);

/* Encrypted NVS persistence (ESP-IDF implementation in charm_pattern_nvs.c). */
charm_pattern_load_t charm_pattern_nvs_load(charm_pattern_rec_t *rec);
bool charm_pattern_nvs_save(const charm_pattern_rec_t *rec);
bool charm_pattern_nvs_salt(uint8_t salt[CHARM_PATTERN_SALT_LEN]);

/* PIN fallback NVS persistence (matches muse_passcode_esp.c "muse"/"passcode" blob). */
charm_pattern_load_t charm_pin_nvs_load(muse_pass_rec_t *rec);
bool charm_pin_nvs_save(const muse_pass_rec_t *rec);

#ifdef __cplusplus
}
#endif
