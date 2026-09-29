cmake_minimum_required(VERSION 3.28)

# Integration tests for the ESP32 sensor logger
# Built when the parent project is configured with HOST_TEST=ON
# (via the "host-test" CMake preset or -DHOST_TEST=ON).

enable_testing()

# ── IT_SWA_004 — Packet pipeline round-trip ───────────────────────────────────
add_executable(it_SWA_004_packet_pipeline
    it_SWA_004_packet_pipeline.c
)

target_include_directories(it_SWA_004_packet_pipeline PRIVATE
    ${PROJECT_SOURCE_DIR}/src/hal/include
    ${PROJECT_SOURCE_DIR}/src/packet
    ${PROJECT_SOURCE_DIR}/src/validation
    ${PROJECT_SOURCE_DIR}/src/ringbuf
)

target_link_libraries(it_SWA_004_packet_pipeline
    PRIVATE sensor_logger_host unity
)

target_compile_options(it_SWA_004_packet_pipeline PRIVATE
    -Wall -Wextra -Werror -pedantic
)

add_test(
    NAME IT_SWA_004_packet_pipeline
    COMMAND it_SWA_004_packet_pipeline
    WORKING_DIRECTORY ${CMAKE_CURRENT_BINARY_DIR}
)
set_tests_properties(IT_SWA_004_packet_pipeline PROPERTIES
    LABELS "integration;SWA_004"
    TIMEOUT 30
)
