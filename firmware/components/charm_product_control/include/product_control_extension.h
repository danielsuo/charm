/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Non-forking Muse Gadget SDK PRODUCT_CONTROL_EXTENSION_HEADER for Charm v6.
 */
#pragma once

static void charm_product_register_commands(cJSON *commands);
#define PRODUCT_CONTROL_REGISTER_COMMANDS charm_product_register_commands

static bool charm_product_invoke(const char *command,
                                 cJSON *params,
                                 noise_ctrl_session_generation_t generation,
                                 const char *request_id);
#define PRODUCT_CONTROL_INVOKE charm_product_invoke
