/**
 * @file hal_encoder_stub.c
 * @brief Stub implementation of hal_encoder for host-side unit tests.
 */
#include <stddef.h>
#include "hal_encoder.h"

int hal_encoder_init(void) { return 0; }

int hal_encoder_read(int32_t *count)
{
    if (count == NULL) { return -1; }
    *count = 0;
    return 0;
}
