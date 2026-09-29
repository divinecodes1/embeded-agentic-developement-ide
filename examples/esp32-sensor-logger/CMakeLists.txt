cmake_minimum_required(VERSION 3.28)
project(esp32-sensor-logger C)

# ── Host-testable modules ────────────────────────────────────────────────────
# The project is structured so that business-logic modules (packet, validation,
# ring-buffer) have no dependency on ESP-IDF or FreeRTOS.  These can be built
# natively and unit-tested with Ceedling / GoogleTest on the CI host.
#
# The HAL (hardware abstraction layer) has a stub implementation used in tests.
# The real ESP-IDF implementation is compiled only when PLATFORM=esp32.

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

option(HOST_TEST "Build host-testable modules only (no ESP-IDF)" OFF)

if(HOST_TEST)
  # ── Unity test framework (for integration test executables) ────────────────
  include(FetchContent)
  FetchContent_Declare(unity
    GIT_REPOSITORY https://github.com/ThrowTheSwitch/Unity.git
    GIT_TAG        v2.6.0
    GIT_SHALLOW    TRUE
  )
  FetchContent_MakeAvailable(unity)

  add_subdirectory(src/hal/stub)
  add_subdirectory(src/packet)
  add_subdirectory(src/validation)
  add_subdirectory(src/ringbuf)

  # Aggregate target for test-runner linkage. This carries no translation unit
  # of its own, so it must be an INTERFACE library: a STATIC library with no
  # SOURCES is a hard CMake generate-step error.
  add_library(sensor_logger_host INTERFACE)
  target_link_libraries(sensor_logger_host
    INTERFACE hal_stub packet validation ringbuf
  )
  target_include_directories(sensor_logger_host
    INTERFACE src/hal/include src/packet src/validation src/ringbuf
  )

  # Integration tests (native host simulation, no ESP-IDF)
  enable_testing()
  add_subdirectory(tests/integration)
endif()
