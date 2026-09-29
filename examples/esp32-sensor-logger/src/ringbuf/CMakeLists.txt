add_library(ringbuf STATIC ringbuf.c)
target_include_directories(ringbuf
  PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}
          ${CMAKE_SOURCE_DIR}/src/packet
)
target_compile_options(ringbuf PRIVATE -Wall -Wextra -Werror)
