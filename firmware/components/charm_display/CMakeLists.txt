idf_component_register(
    SRCS
        "charm_display.c"
        "charm_display_freeink.cpp"
    INCLUDE_DIRS
        "include"
    REQUIRES
        board_charm_v5
        driver
        muse
        freeink-sdk
)

target_link_options(${COMPONENT_LIB} INTERFACE
    "-Wl,--wrap=_ZN9muse_eink15board_renderingEv"
    "-Wl,-u,__wrap__ZN9muse_eink15board_renderingEv")

