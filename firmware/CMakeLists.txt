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

# Non-forking FreeInk driver override:
# Upstream muse-gadget-sdk gates CONFIG_MUSE_UI_FREEINK on RETERMINAL_STICKY
# (which injects FREEINK_DEVICE_STICKY=1 / SSD1677). Replace that definition on
# freeink-sdk with FREEINK_DEVICE_MURPHY=1 so Uc8253MurphyDriver (416x240
# landscape) links cleanly for GDEY037T03-FT21 without editing the submodule.
if(CONFIG_MUSE_UI_FREEINK)
    idf_component_get_property(freeink_lib freeink-sdk COMPONENT_LIB)
    if(freeink_lib AND TARGET ${freeink_lib})
        foreach(prop COMPILE_DEFINITIONS INTERFACE_COMPILE_DEFINITIONS)
            get_target_property(_defs ${freeink_lib} ${prop})
            if(_defs)
                list(REMOVE_ITEM _defs "FREEINK_DEVICE_STICKY=1")
                set_target_properties(${freeink_lib} PROPERTIES ${prop} "${_defs}")
            endif()
        endforeach()
        target_compile_definitions(${freeink_lib} PUBLIC
            "FREEINK_DEVICE_MURPHY=1"
            "EINK_DISPLAY_SINGLE_BUFFER_MODE=1")
    endif()
endif()
