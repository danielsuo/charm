/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 */

#include "charm_pattern.h"

#include <string.h>

static const int k_wait_secs[CHARM_PATTERN_WAIT_LEVELS] = {30, 60, 120, 240, 300};

static bool ct_memeq(const uint8_t *a, const uint8_t *b, size_t n)
{
    uint8_t diff = 0u;
    for (size_t i = 0; i < n; i++) {
        diff |= (uint8_t)(a[i] ^ b[i]);
    }
    return diff == 0u;
}

static void rec_default(charm_pattern_rec_t *rec)
{
    memset(rec, 0, sizeof(*rec));
    rec->format = CHARM_PATTERN_FORMAT;
}

static bool compute_hash(const uint8_t salt[CHARM_PATTERN_SALT_LEN],
                         const uint8_t *nodes,
                         size_t len,
                         muse_pass_sha256_t sha,
                         uint8_t out[CHARM_PATTERN_HASH_LEN])
{
    if (!salt || !nodes || !sha || !out || len == 0 || len > CHARM_PATTERN_MAX_LEN) {
        return false;
    }
    static const char tag[] = CHARM_PATTERN_TAG;
    const size_t tag_len = sizeof(tag) - 1u;
    uint8_t buf[CHARM_PATTERN_SALT_LEN + sizeof(tag) - 1u + CHARM_PATTERN_MAX_LEN];
    memcpy(buf, salt, CHARM_PATTERN_SALT_LEN);
    memcpy(buf + CHARM_PATTERN_SALT_LEN, tag, tag_len);
    memcpy(buf + CHARM_PATTERN_SALT_LEN + tag_len, nodes, len);
    bool ok = sha(buf, CHARM_PATTERN_SALT_LEN + tag_len + len, out);
    memset(buf, 0, sizeof(buf));
    return ok;
}

void charm_pattern_geom_init(charm_pattern_geom_t *g, int w, int h)
{
    if (!g) {
        return;
    }
    memset(g, 0, sizeof(*g));
    g->w = w > 0 ? w : 368;
    g->h = h > 0 ? h : 448;
    int s = g->w < g->h ? g->w : g->h;
    float grid_size = (float)s * 0.75f; /* 276 px on 368x448 */
    float pitch = grid_size / 3.0f;      /* 92 px per cell */
    float top_offset = ((float)g->h - grid_size) * 0.52f;
    if (top_offset < (float)g->h * 0.22f) {
        top_offset = (float)g->h * 0.22f;
    }
    g->grid_size = grid_size;
    g->pitch = pitch;
    g->grid_x = ((float)g->w - grid_size) * 0.5f;
    g->grid_y = top_offset;
    g->hit_r = pitch * 0.37f;  /* ~34 px hit radius */
    g->dot_r = pitch * 0.16f;  /* ~15 px dot radius */
    for (uint8_t r = 0; r < 3u; r++) {
        for (uint8_t c = 0; c < 3u; c++) {
            uint8_t idx = (uint8_t)(r * 3u + c);
            g->node_x[idx] = g->grid_x + ((float)c + 0.5f) * pitch;
            g->node_y[idx] = g->grid_y + ((float)r + 0.5f) * pitch;
        }
    }
}

int charm_pattern_hit_node(const charm_pattern_geom_t *g, int x, int y)
{
    if (!g) {
        return -1;
    }
    float r2 = g->hit_r * g->hit_r;
    for (int i = 0; i < (int)CHARM_PATTERN_NODES; i++) {
        float dx = (float)x - g->node_x[i];
        float dy = (float)y - g->node_y[i];
        if (dx * dx + dy * dy <= r2) {
            return i;
        }
    }
    return -1;
}

int charm_pattern_midpoint(int a, int b)
{
    if (a < 0 || a >= (int)CHARM_PATTERN_NODES || b < 0 || b >= (int)CHARM_PATTERN_NODES || a == b) {
        return -1;
    }
    int r1 = a / 3;
    int c1 = a % 3;
    int r2 = b / 3;
    int c2 = b % 3;
    int dr = r2 - r1;
    int dc = c2 - c1;
    if ((dr % 2) == 0 && (dc % 2) == 0) {
        int mr = r1 + dr / 2;
        int mc = c1 + dc / 2;
        return mr * 3 + mc;
    }
    return -1;
}

static bool append_node(charm_pattern_stroke_t *st, int node)
{
    if (node < 0 || node >= (int)CHARM_PATTERN_NODES) {
        return false;
    }
    uint16_t bit = (uint16_t)(1u << (unsigned)node);
    if (st->used_mask & bit) {
        return false;
    }
    bool added = false;
    if (st->len > 0u) {
        int prev = (int)st->nodes[st->len - 1u];
        int mid = charm_pattern_midpoint(prev, node);
        if (mid >= 0) {
            uint16_t mid_bit = (uint16_t)(1u << (unsigned)mid);
            if (!(st->used_mask & mid_bit) && st->len < CHARM_PATTERN_MAX_LEN) {
                st->nodes[st->len++] = (uint8_t)mid;
                st->used_mask |= mid_bit;
                added = true;
            }
        }
    }
    if (st->len < CHARM_PATTERN_MAX_LEN) {
        st->nodes[st->len++] = (uint8_t)node;
        st->used_mask |= bit;
        added = true;
    }
    return added;
}

bool charm_pattern_stroke_down(charm_pattern_stroke_t *st,
                               const charm_pattern_geom_t *g,
                               int x,
                               int y)
{
    if (!st || !g) {
        return false;
    }
    memset(st, 0, sizeof(*st));
    st->down = true;
    st->cur_x = x;
    st->cur_y = y;
    int hit = charm_pattern_hit_node(g, x, y);
    return (hit >= 0) ? append_node(st, hit) : false;
}

bool charm_pattern_stroke_move(charm_pattern_stroke_t *st,
                               const charm_pattern_geom_t *g,
                               int x,
                               int y)
{
    if (!st || !g || !st->down) {
        return false;
    }
    st->cur_x = x;
    st->cur_y = y;
    int hit = charm_pattern_hit_node(g, x, y);
    return (hit >= 0) ? append_node(st, hit) : false;
}

size_t charm_pattern_stroke_up(charm_pattern_stroke_t *st,
                               uint8_t out_nodes[CHARM_PATTERN_MAX_LEN])
{
    if (!st) {
        return 0u;
    }
    size_t len = st->len;
    if (out_nodes && len > 0u) {
        memcpy(out_nodes, st->nodes, len);
    }
    st->down = false;
    return len;
}

int charm_pattern_wait_s(int level)
{
    if (level < 0) {
        level = 0;
    } else if (level >= (int)CHARM_PATTERN_WAIT_LEVELS) {
        level = (int)CHARM_PATTERN_WAIT_LEVELS - 1;
    }
    return k_wait_secs[level];
}

int64_t charm_pattern_wait_left_ms(const charm_pattern_t *p, int64_t now_ms)
{
    if (!p || p->wait_until_ms <= now_ms) {
        return 0;
    }
    return p->wait_until_ms - now_ms;
}

void charm_pattern_init(charm_pattern_t *p, const charm_pattern_rec_t *rec, int64_t now_ms)
{
    if (!p) {
        return;
    }
    memset(p, 0, sizeof(*p));
    if (!rec || rec->format != CHARM_PATTERN_FORMAT) {
        rec_default(&p->rec);
        return;
    }
    p->rec = *rec;
    p->rec.on = rec->on ? 1u : 0u;
    if (!p->rec.on) {
        p->rec.tries = 0u;
        p->rec.wait_level = 0u;
        return;
    }
    p->locked = true;
    if (p->rec.tries >= CHARM_PATTERN_FREE_TRIES) {
        int lvl = (int)p->rec.wait_level;
        if (lvl >= (int)CHARM_PATTERN_WAIT_LEVELS) {
            lvl = (int)CHARM_PATTERN_WAIT_LEVELS - 1;
        }
        p->wait_until_ms = now_ms + (int64_t)charm_pattern_wait_s(lvl) * 1000;
    }
}

void charm_pattern_init_unreadable(charm_pattern_t *p)
{
    if (!p) {
        return;
    }
    memset(p, 0, sizeof(*p));
    rec_default(&p->rec);
    p->rec.on = 1u;
    p->locked = true;
    p->unreadable = true;
}

bool charm_pattern_is_valid_seq(const uint8_t *nodes, size_t len)
{
    if (!nodes || len < CHARM_PATTERN_MIN_LEN || len > CHARM_PATTERN_MAX_LEN) {
        return false;
    }
    uint16_t seen = 0u;
    for (size_t i = 0; i < len; i++) {
        if (nodes[i] >= CHARM_PATTERN_NODES) {
            return false;
        }
        uint16_t bit = (uint16_t)(1u << nodes[i]);
        if (seen & bit) {
            return false;
        }
        seen |= bit;
    }
    return true;
}

bool charm_pattern_set(charm_pattern_t *p,
                       const uint8_t *nodes,
                       size_t len,
                       const uint8_t salt[CHARM_PATTERN_SALT_LEN],
                       muse_pass_sha256_t sha)
{
    if (!p || !salt || !charm_pattern_is_valid_seq(nodes, len)) {
        return false;
    }
    uint8_t digest[CHARM_PATTERN_HASH_LEN];
    if (!compute_hash(salt, nodes, len, sha, digest)) {
        return false;
    }
    rec_default(&p->rec);
    p->rec.on = 1u;
    memcpy(p->rec.salt, salt, CHARM_PATTERN_SALT_LEN);
    memcpy(p->rec.hash, digest, CHARM_PATTERN_HASH_LEN);
    memset(digest, 0, sizeof(digest));
    p->locked = false;
    p->unreadable = false;
    p->wait_until_ms = 0;
    p->dirty = true;
    return true;
}

charm_pattern_result_t charm_pattern_check(charm_pattern_t *p,
                                           const uint8_t *nodes,
                                           size_t len,
                                           int64_t now_ms,
                                           muse_pass_sha256_t sha)
{
    if (!p) {
        return CHARM_PATTERN_WRONG;
    }
    if (charm_pattern_wait_left_ms(p, now_ms) > 0) {
        return CHARM_PATTERN_WAITING;
    }
    if (!nodes || len < CHARM_PATTERN_MIN_LEN) {
        return CHARM_PATTERN_TOO_SHORT;
    }
    if (!charm_pattern_is_valid_seq(nodes, len)) {
        return CHARM_PATTERN_WRONG;
    }
    if (!p->rec.on) {
        p->locked = false;
        return CHARM_PATTERN_RIGHT;
    }
    uint8_t digest[CHARM_PATTERN_HASH_LEN];
    bool ok = !p->unreadable && compute_hash(p->rec.salt, nodes, len, sha, digest) &&
              ct_memeq(digest, p->rec.hash, CHARM_PATTERN_HASH_LEN);
    memset(digest, 0, sizeof(digest));
    if (ok) {
        p->locked = false;
        p->wait_until_ms = 0;
        if (p->rec.tries || p->rec.wait_level) {
            p->rec.tries = 0u;
            p->rec.wait_level = 0u;
            p->dirty = true;
        }
        return CHARM_PATTERN_RIGHT;
    }

    if (p->rec.tries < 255u) {
        p->rec.tries++;
    }
    if (p->rec.tries >= CHARM_PATTERN_FREE_TRIES) {
        uint8_t lvl = p->rec.wait_level;
        if (lvl >= CHARM_PATTERN_WAIT_LEVELS) {
            lvl = (uint8_t)(CHARM_PATTERN_WAIT_LEVELS - 1u);
        }
        p->wait_until_ms = now_ms + (int64_t)charm_pattern_wait_s(lvl) * 1000;
        if (p->rec.wait_level + 1u < CHARM_PATTERN_WAIT_LEVELS) {
            p->rec.wait_level++;
        }
        if (!p->unreadable) {
            p->dirty = true;
        }
        return CHARM_PATTERN_WAIT;
    }
    if (!p->unreadable) {
        p->dirty = true;
    }
    return CHARM_PATTERN_WRONG;
}

void charm_pattern_turn_off(charm_pattern_t *p)
{
    if (!p) {
        return;
    }
    rec_default(&p->rec);
    p->locked = false;
    p->unreadable = false;
    p->wait_until_ms = 0;
    p->dirty = true;
}

void charm_pattern_lock_now(charm_pattern_t *p)
{
    if (p && p->rec.on) {
        p->locked = true;
    }
}

void charm_pattern_forget(charm_pattern_t *p)
{
    if (!p) {
        return;
    }
    rec_default(&p->rec);
    p->locked = false;
    p->unreadable = false;
    p->wait_until_ms = 0;
    p->dirty = true;
}
