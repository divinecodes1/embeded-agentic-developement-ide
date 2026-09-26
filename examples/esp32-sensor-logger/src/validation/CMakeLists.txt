add_library(validation STATIC validation.c)
target_include_directories(validation
  PUBLIC  ${CMAKE_CURRENT_SOURCE_DIR}
          ${CMAKE_SOURCE_DIR}/src/packet
          ${CMAKE_SOURCE_DIR}/src/hal/include
)
target_compile_options(validation PRIVATE -Wall -Wextra -Werror)
