/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Offline /sdcard store-and-forward queue for voice & photo-note turns.
 * Bounded JPEG <= 1 MiB (OV5640 5 MP / OV2640 fallback), FIFO ordering, oldest-eviction on cap.
 */
#pragma once

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "charm_i2c_ops.h"

#ifdef __cplusplus
extern "C" {
#endif

#define CHARM_PHOTO_MAX_BYTES   (1024u * 1024u)
#define CHARM_QUEUE_MAX_ITEMS   32u
#define CHARM_QUEUE_DEFAULT_DIR "/sdcard/charm_q"

typedef enum {
    CHARM_QUEUE_ITEM_VOICE = 1,
    CHARM_QUEUE_ITEM_PHOTO_NOTE = 2,
} charm_queue_item_kind_t;

typedef struct {
    uint32_t seq_id;
    charm_queue_item_kind_t kind;
    int64_t created_ms;
    uint32_t payload_len;
    bool has_location;
    char note_hint[64];
} charm_queue_meta_t;

typedef struct {
    char root_dir[128];
    uint32_t max_items;
    uint32_t next_seq;
    bool mounted;
} charm_sdcard_queue_t;

esp_err_t charm_sdcard_queue_init(charm_sdcard_queue_t *q, const char *root_dir, uint32_t max_items);
void charm_sdcard_queue_set_mounted(charm_sdcard_queue_t *q, bool mounted);

esp_err_t charm_sdcard_queue_push(charm_sdcard_queue_t *q,
                                  charm_queue_item_kind_t kind,
                                  int64_t created_ms,
                                  const char *note_hint,
                                  const uint8_t *payload,
                                  size_t payload_len,
                                  uint32_t *seq_out);

esp_err_t charm_sdcard_queue_peek(charm_sdcard_queue_t *q,
                                  charm_queue_meta_t *meta_out,
                                  uint8_t *payload_out,
                                  size_t payload_cap,
                                  size_t *payload_len_out);

esp_err_t charm_sdcard_queue_pop(charm_sdcard_queue_t *q, uint32_t expected_seq_id);
size_t charm_sdcard_queue_count(const charm_sdcard_queue_t *q);

#ifdef __cplusplus
}
#endif
