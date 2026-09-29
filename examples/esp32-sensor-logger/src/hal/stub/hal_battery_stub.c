/**
 * @file hal_battery_stub.c
 * @brief Stub implementation of hal_battery for host-side unit tests.
 */
#include <stddef.h>
#include "hal_battery.h"

int hal_battery_init(void) { return 0; }

int hal_battery_read_mv(uint16_t *mv)
{
    if (mv == NULL) { return -1; }
    *mv = 3700U;   /* nominal 3.7 V */
    return 0;
}
