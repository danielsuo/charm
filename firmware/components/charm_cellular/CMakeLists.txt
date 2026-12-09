idf_component_register(
    SRCS
        "charm_cellular.c"
        "charm_modem_profiles.c"
        "charm_radio_policy.c"
    INCLUDE_DIRS
        "include"
    REQUIRES
        board_charm_v6
        driver
        esp_driver_gpio
        esp_driver_uart
        esp_netif
        esp_event
)

target_link_options(${COMPONENT_LIB} INTERFACE
    "-Wl,--wrap=muse_wifi_connected"
    "-Wl,-u,__wrap_muse_wifi_connected")

