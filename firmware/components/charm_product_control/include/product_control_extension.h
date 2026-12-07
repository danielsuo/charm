/*
 * Copyright (c) 2026 Charm Contributors
 * SPDX-License-Identifier: Apache-2.0
 *
 * Non-forking Muse Gadget SDK PRODUCT_CONTROL_EXTENSION_HEADER for Charm v5.
 */
#pragma once

static void charm_product_register_commands(cJSON *commands);
#define PRODUCT_CONTROL_REGISTER_COMMANDS charm_product_register_commands
