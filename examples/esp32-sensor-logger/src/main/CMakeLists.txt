idf_component_register(
    SRCS "main.c"
    INCLUDE_DIRS "."
    REQUIRES
        freertos
        driver
        esp_log
        esp_system
        packet
        validation
        ringbuf
        hal
)
