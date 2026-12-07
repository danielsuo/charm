/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_sdcard_queue.h"

#include <dirent.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

#define CHARM_QUEUE_MAGIC 0x43515631u /* "CQV1" */

typedef struct {
    uint32_t magic;
    charm_queue_meta_t meta;
} queue_disk_hdr_t;

static int cmp_u32(const void *a, const void *b)
{
    uint32_t va = *(const uint32_t *)a;
    uint32_t vb = *(const uint32_t *)b;
    return (va > vb) - (va < vb);
}

static void item_path(const charm_sdcard_queue_t *q, uint32_t seq, char *buf, size_t cap)
{
    snprintf(buf, cap, "%s/%08u.cqm", q->root_dir, (unsigned)seq);
}

static size_t list_seqs(const charm_sdcard_queue_t *q, uint32_t *seqs, size_t max_seqs)
{
    DIR *d = opendir(q->root_dir);
    if (!d) {
        return 0;
    }
    size_t count = 0;
    struct dirent *ent = NULL;
    while ((ent = readdir(d)) != NULL) {
        const char *dot = strrchr(ent->d_name, '.');
        if (!dot || strcmp(dot, ".cqm") != 0) {
            continue;
        }
        char *endptr = NULL;
        unsigned long v = strtoul(ent->d_name, &endptr, 10);
        if (endptr != dot || v == 0) {
            continue;
        }
        if (seqs && count < max_seqs) {
            seqs[count] = (uint32_t)v;
        }
        count++;
    }
    closedir(d);
    if (seqs && count > 1) {
        size_t n = (count < max_seqs) ? count : max_seqs;
        qsort(seqs, n, sizeof(uint32_t), cmp_u32);
    }
    return count;
}

esp_err_t charm_sdcard_queue_init(charm_sdcard_queue_t *q, const char *root_dir, uint32_t max_items)
{
    if (!q) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(q, 0, sizeof(*q));
    snprintf(q->root_dir, sizeof(q->root_dir), "%s",
             (root_dir && root_dir[0]) ? root_dir : CHARM_QUEUE_DEFAULT_DIR);
    q->max_items = (max_items > 0u) ? max_items : CHARM_QUEUE_MAX_ITEMS;
    q->next_seq = 1u;
    q->mounted = true;

    if (mkdir(q->root_dir, 0755) != 0 && errno != EEXIST) {
        q->mounted = false;
        return ESP_FAIL;
    }

    uint32_t seqs[128] = {0};
    size_t n = list_seqs(q, seqs, 128);
    if (n > 0) {
        size_t last = (n < 128) ? (n - 1) : 127;
        q->next_seq = seqs[last] + 1u;
    }
    return ESP_OK;
}

void charm_sdcard_queue_set_mounted(charm_sdcard_queue_t *q, bool mounted)
{
    if (q) {
        q->mounted = mounted;
    }
}

esp_err_t charm_sdcard_queue_push(charm_sdcard_queue_t *q,
                                  charm_queue_item_kind_t kind,
                                  int64_t created_ms,
                                  const char *note_hint,
                                  const uint8_t *payload,
                                  size_t payload_len,
                                  uint32_t *seq_out)
{
    if (!q || !q->mounted) {
        return ESP_ERR_INVALID_STATE;
    }
    if (!payload || payload_len == 0) {
        return ESP_ERR_INVALID_ARG;
    }
    if (kind == CHARM_QUEUE_ITEM_PHOTO_NOTE && payload_len > CHARM_PHOTO_MAX_BYTES) {
        return ESP_ERR_INVALID_ARG;
    }

    /* Evict oldest entries if queue reached cap. */
    uint32_t seqs[128] = {0};
    size_t n = list_seqs(q, seqs, 128);
    size_t idx = 0;
    while (n >= q->max_items && idx < n) {
        char old_p[192];
        item_path(q, seqs[idx++], old_p, sizeof(old_p));
        if (unlink(old_p) == 0) {
            n--;
        }
    }

    uint32_t seq = q->next_seq++;
    queue_disk_hdr_t hdr;
    memset(&hdr, 0, sizeof(hdr));
    hdr.magic = CHARM_QUEUE_MAGIC;
    hdr.meta.seq_id = seq;
    hdr.meta.kind = kind;
    hdr.meta.created_ms = created_ms;
    hdr.meta.payload_len = (uint32_t)payload_len;
    if (note_hint && note_hint[0]) {
        snprintf(hdr.meta.note_hint, sizeof(hdr.meta.note_hint), "%s", note_hint);
    }

    char tmp_p[192];
    char final_p[192];
    snprintf(tmp_p, sizeof(tmp_p), "%s/.tmp_%08u", q->root_dir, (unsigned)seq);
    item_path(q, seq, final_p, sizeof(final_p));

    FILE *f = fopen(tmp_p, "wb");
    if (!f) {
        return ESP_FAIL;
    }
    bool ok = (fwrite(&hdr, sizeof(hdr), 1, f) == 1) &&
              (fwrite(payload, 1, payload_len, f) == payload_len);
    if (fclose(f) != 0) {
        ok = false;
    }
    if (!ok || rename(tmp_p, final_p) != 0) {
        unlink(tmp_p);
        return ESP_FAIL;
    }
    if (seq_out) {
        *seq_out = seq;
    }
    return ESP_OK;
}

esp_err_t charm_sdcard_queue_peek(charm_sdcard_queue_t *q,
                                  charm_queue_meta_t *meta_out,
                                  uint8_t *payload_out,
                                  size_t payload_cap,
                                  size_t *payload_len_out)
{
    if (!q || !q->mounted || !meta_out) {
        return ESP_ERR_INVALID_ARG;
    }
    uint32_t seqs[128] = {0};
    size_t n = list_seqs(q, seqs, 128);
    if (n == 0) {
        return ESP_ERR_NOT_FOUND;
    }

    char path[192];
    item_path(q, seqs[0], path, sizeof(path));
    FILE *f = fopen(path, "rb");
    if (!f) {
        return ESP_FAIL;
    }
    queue_disk_hdr_t hdr;
    if (fread(&hdr, sizeof(hdr), 1, f) != 1 || hdr.magic != CHARM_QUEUE_MAGIC) {
        fclose(f);
        return ESP_FAIL;
    }
    *meta_out = hdr.meta;
    if (payload_len_out) {
        *payload_len_out = hdr.meta.payload_len;
    }
    if (payload_out) {
        if (payload_cap < hdr.meta.payload_len) {
            fclose(f);
            return ESP_ERR_NO_MEM;
        }
        if (fread(payload_out, 1, hdr.meta.payload_len, f) != hdr.meta.payload_len) {
            fclose(f);
            return ESP_FAIL;
        }
    }
    fclose(f);
    return ESP_OK;
}

esp_err_t charm_sdcard_queue_pop(charm_sdcard_queue_t *q, uint32_t expected_seq_id)
{
    if (!q || !q->mounted || expected_seq_id == 0u) {
        return ESP_ERR_INVALID_ARG;
    }
    char path[192];
    item_path(q, expected_seq_id, path, sizeof(path));
    return (unlink(path) == 0) ? ESP_OK : ESP_ERR_NOT_FOUND;
}

size_t charm_sdcard_queue_count(const charm_sdcard_queue_t *q)
{
    if (!q || !q->mounted) {
        return 0;
    }
    return list_seqs(q, NULL, 0);
}
