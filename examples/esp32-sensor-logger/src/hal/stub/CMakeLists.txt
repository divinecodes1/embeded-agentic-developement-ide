add_library(hal_stub STATIC
  hal_imu_stub.c
  hal_encoder_stub.c
  hal_battery_stub.c
)
target_include_directories(hal_stub PUBLIC ${CMAKE_SOURCE_DIR}/src/hal/include)
target_compile_options(hal_stub PRIVATE -Wall -Wextra)
