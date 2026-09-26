/**
 * @file hal_imu.h
 * @brief HAL interface for the IMU sensor.
 *
 * @implements DD_IMU_HAL
 */
#ifndef HAL_IMU_H
#define HAL_IMU_H

#include <stdint.h>

/** Raw IMU sample — 3-axis accelerometer + 3-axis gyroscope, both in raw ADC units. */
typedef struct {
    int16_t accel_x;
    int16_t accel_y;
    int16_t accel_z;
    int16_t gyro_x;
    int16_t gyro_y;
    int16_t gyro_z;
} HalImuSample;

/**
 * @brief Initialise the IMU hardware.
 * @return 0 on success, negative errno on failure.
 */
int hal_imu_init(void);

/**
 * @brief Read one IMU sample.
 * @param[out] sample  Pointer to caller-allocated sample struct.
 * @return 0 on success, negative errno on failure.
 */
int hal_imu_read(HalImuSample *sample);

#endif /* HAL_IMU_H */
