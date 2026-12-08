idf_component_register(
    SRCS
        "charm_camera.c"
        "charm_sdcard_queue.c"
        "charm_camera_muse.c"
    INCLUDE_DIRS
        "include"
    REQUIRES
        board_charm_v6
        driver
        esp_driver_ledc
        freertos
        camera
)

