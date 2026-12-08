set(charm_auth_srcs
    "charm_privacy_lock.c"
    "charm_pattern.c"
    "charm_pattern_nvs.c"
    "charm_auth.c"
)
if(NOT CONFIG_MUSE_GADGET_BLE_AUDIO)
    list(APPEND charm_auth_srcs
        "${CMAKE_CURRENT_LIST_DIR}/../../third_party/muse-gadget-sdk/esp32/components/muse/muse_passcode_core.c"
    )
endif()

idf_component_register(
    SRCS ${charm_auth_srcs}
    INCLUDE_DIRS "include"
    REQUIRES
        board_charm_v6
        muse
        nvs_flash
        secure_random
)

