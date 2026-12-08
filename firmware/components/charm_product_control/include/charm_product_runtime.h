/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Shared runtime handle bridge between charm_board_muse.c and
 * product_control_extension.inc (compiled inside noise_control.cpp).
 */
#pragma once

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef int64_t (*charm_now_ms_fn_t)(void);
typedef void (*charm_void_fn_t)(void);

typedef struct charm_product_runtime {
    void *radio;
    void *auth;
    void *queue;
    void *cam;
    void *gnss;
    charm_now_ms_fn_t now_ms;
    charm_void_fn_t auth_lock;
    charm_void_fn_t auth_unlock;
    charm_void_fn_t request_ui_sync;
    charm_void_fn_t gnss_lock;
    charm_void_fn_t gnss_unlock;
} charm_product_runtime_t;

const charm_product_runtime_t *charm_product_runtime_get(void);

#ifdef __cplusplus
}
#endif
