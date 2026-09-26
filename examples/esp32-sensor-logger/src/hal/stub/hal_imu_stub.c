/**
 * @file hal_imu_stub.c
 * @brief Stub implementation of hal_imu for host-side unit tests.
 * Returns zeroed data by default; override with CMock in tests that need it.
 */
#include "hal_imu.h"
#include <string.h>

int hal_imu_init(void) { return 0; }

int hal_imu_read(HalImuSample *sample)
{
    if (sample == NULL) { return -1; }
    memset(sample, 0, sizeof(*sample));
    return 0;
}
