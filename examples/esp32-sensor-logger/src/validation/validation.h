/**
 * @file validation.h
 * @brief Sensor data validation — range checks before packet emission.
 *
 * @implements DD_VALIDATION
 */
#ifndef VALIDATION_H
#define VALIDATION_H

#include <stdbool.h>
#include "packet.h"

/** Battery voltage limits in mV */
#define BATTERY_MV_MIN  3000U   /**< Under-voltage cutoff */
#define BATTERY_MV_MAX  4200U   /**< Over-voltage (fully charged Li-cell) */

/** IMU accel raw value limits (±8g range at 2048 LSB/g) */
#define IMU_ACCEL_RAW_MIN  (-16384)
#define IMU_ACCEL_RAW_MAX  ( 16384)

/** IMU gyro raw value limits (±2000 dps range at 16.4 LSB/dps) */
#define IMU_GYRO_RAW_MIN   (-32768)
#define IMU_GYRO_RAW_MAX   ( 32767)

/**
 * @brief Validate a fully populated sensor packet.
 *
 * Checks:
 *  - magic == PACKET_MAGIC
 *  - version == PACKET_VERSION
 *  - battery_mv in [BATTERY_MV_MIN, BATTERY_MV_MAX]
 *  - all IMU accel values in [IMU_ACCEL_RAW_MIN, IMU_ACCEL_RAW_MAX]
 *  - all IMU gyro values  in [IMU_GYRO_RAW_MIN,  IMU_GYRO_RAW_MAX]
 *
 * @param[in] pkt  Packet to validate.
 * @return true if all checks pass, false otherwise.
 */
bool validation_check_packet(const SensorPacket *pkt);

/**
 * @brief Validate battery voltage only.
 * @param[in] mv Battery voltage in mV.
 * @return true if in range.
 */
bool validation_check_battery_mv(uint16_t mv);

#endif /* VALIDATION_H */
