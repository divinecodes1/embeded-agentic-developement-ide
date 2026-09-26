add_library(packet STATIC packet.c)
target_include_directories(packet
  PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}
          ${CMAKE_SOURCE_DIR}/src/hal/include
)
target_compile_options(packet PRIVATE -Wall -Wextra -Werror)
