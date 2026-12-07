# Copyright (c) 2026 Charm Contributors
# SPDX-License-Identifier: Apache-2.0

cmake_minimum_required(VERSION 3.16)

set(PRODUCT_CONTROL_COMPONENT charm_product_control)
set(PRODUCT_CONTROL_EXTENSION_HEADER product_control_extension.h)
set(PRODUCT_CONTROL_EXTENSION_IMPL product_control_extension.inc)

list(APPEND EXTRA_COMPONENT_DIRS "${CMAKE_CURRENT_LIST_DIR}/components")

include("${CMAKE_CURRENT_LIST_DIR}/third_party/muse-gadget-sdk/esp32/cmake/project.cmake")
project(charm)

include("${CMAKE_CURRENT_LIST_DIR}/third_party/muse-gadget-sdk/esp32/cmake/validate_config.cmake")
