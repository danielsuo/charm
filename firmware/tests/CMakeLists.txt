cmake_minimum_required(VERSION 3.16)
project(charm_host_tests C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
enable_testing()

set(CHARM_FW_DIR "${CMAKE_CURRENT_SOURCE_DIR}/..")
set(MUSE_SDK_DIR "${CHARM_FW_DIR}/third_party/muse-gadget-sdk/esp32")

add_library(charm_host_drivers STATIC
    "${CHARM_FW_DIR}/components/board_charm_v6/board_charm_v6.c"
    "${CHARM_FW_DIR}/components/board_charm_v6/expander_pca9535.c"
    "${CHARM_FW_DIR}/components/board_charm_v6/i2c0_devices.c"
    "${CHARM_FW_DIR}/components/board_charm_v6/storage_emmc.c"
    "${CHARM_FW_DIR}/components/board_charm_v6/audio_charm.c"
    "${CHARM_FW_DIR}/components/board_charm_v6/power_policy.c"
    "${CHARM_FW_DIR}/components/charm_auth/charm_auth.c"
    "${CHARM_FW_DIR}/components/charm_auth/charm_pattern.c"
    "${CHARM_FW_DIR}/components/charm_auth/charm_pattern_nvs.c"
    "${CHARM_FW_DIR}/components/charm_auth/charm_privacy_lock.c"
    "${CHARM_FW_DIR}/components/charm_cellular/charm_cellular.c"
    "${CHARM_FW_DIR}/components/charm_cellular/charm_modem_profiles.c"
    "${CHARM_FW_DIR}/components/charm_cellular/charm_radio_policy.c"
    "${CHARM_FW_DIR}/components/charm_display/charm_display.c"
    "${CHARM_FW_DIR}/components/charm_display/charm_pattern_ui.c"
    "${CHARM_FW_DIR}/components/charm_gnss/charm_gnss.c"
    "${CHARM_FW_DIR}/components/charm_camera/charm_camera.c"
    "${CHARM_FW_DIR}/components/charm_camera/charm_sdcard_queue.c"
    "${CHARM_FW_DIR}/components/charm_product_control/charm_board_muse.c"
    "${MUSE_SDK_DIR}/components/muse/muse_passcode_core.c"
)

target_include_directories(charm_host_drivers PUBLIC
    "${CHARM_FW_DIR}/components/board_charm_v6/include"
    "${CHARM_FW_DIR}/components/charm_auth/include"
    "${CHARM_FW_DIR}/components/charm_cellular/include"
    "${CHARM_FW_DIR}/components/charm_display/include"
    "${CHARM_FW_DIR}/components/charm_gnss/include"
    "${CHARM_FW_DIR}/components/charm_camera/include"
    "${CHARM_FW_DIR}/components/charm_product_control/include"
    "${MUSE_SDK_DIR}/components/muse"
)

target_compile_options(charm_host_drivers PRIVATE
    -Wall -Wextra -Werror
    -fsanitize=address,undefined
    -fno-omit-frame-pointer
)
target_link_options(charm_host_drivers PUBLIC
    -fsanitize=address,undefined
)

add_executable(test_board_drivers test_board_drivers.c)
target_link_libraries(test_board_drivers PRIVATE charm_host_drivers m)
target_compile_options(test_board_drivers PRIVATE -Wall -Wextra -Werror)
add_test(NAME test_board_drivers COMMAND test_board_drivers)

add_executable(test_subsystems test_subsystems.c)
target_link_libraries(test_subsystems PRIVATE charm_host_drivers m)
target_compile_options(test_subsystems PRIVATE -Wall -Wextra -Werror)
add_test(NAME test_subsystems COMMAND test_subsystems)

add_executable(test_auth_and_product test_auth_and_product.cpp)
target_link_libraries(test_auth_and_product PRIVATE charm_host_drivers m)
target_compile_options(test_auth_and_product PRIVATE -Wall -Wextra -Werror -fsanitize=address,undefined)
add_test(NAME test_auth_and_product COMMAND test_auth_and_product)

add_executable(test_sdk_contracts test_sdk_contracts.cpp)
target_include_directories(test_sdk_contracts PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}/sdk_contract_fakes"
    "${CHARM_FW_DIR}/components/board_charm_v6/include"
    "${MUSE_SDK_DIR}/components/muse"
    "${MUSE_SDK_DIR}/components/camera"
)
target_compile_options(test_sdk_contracts PRIVATE -Wall -Wextra -Werror -fsanitize=address,undefined)
target_link_options(test_sdk_contracts PRIVATE -fsanitize=address,undefined)
add_test(NAME test_sdk_contracts COMMAND test_sdk_contracts)

find_package(Python3 COMPONENTS Interpreter)
if(Python3_FOUND)
    add_test(
        NAME test_board_spec_sync
        COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/test_board_spec_sync.py"
    )
endif()
