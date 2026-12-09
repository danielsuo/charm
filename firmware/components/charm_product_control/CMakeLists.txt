idf_component_register(
    SRCS
        "charm_board_muse.c"
    INCLUDE_DIRS
        "include"
    REQUIRES
        board_charm_v6
        bt
        charm_auth
        charm_camera
        charm_cellular
        charm_display
        charm_gnss
        esp_timer
        mbedtls
        muse
        cjson
)

target_link_options(${COMPONENT_LIB} INTERFACE
    "-Wl,--wrap=muse_board_get"
    "-Wl,-u,__wrap_muse_board_get"
    "-Wl,--wrap=muse_ble_gap_event"
    "-Wl,-u,__wrap_muse_ble_gap_event")
