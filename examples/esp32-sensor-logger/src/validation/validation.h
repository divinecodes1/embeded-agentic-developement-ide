/**
 * @file validation.h
 * @brief Sensor data validation — range checks before packet emission.
 *
 * @implements DD_004, DD_005
 */
#ifndef VALIDATION_H
#define VALIDATION_H

#include <stdbool.h>
#include <stdint.h>
#include "packet.h"

/** Battery voltage limits in mV */
#define BATTERY_MV_MIN  3000U   /**< Under-voltage cutoff */
#define BATTERY_MV_MAX  4200U   /**< Over-voltage (fully charged Li-cell) */

/** IMU accel raw value limits (±8g range at 2048 LSB/g) */
#define IMU_ACCEL_RAW_MIN  (-16384)
#define IMU_ACCEL_RAW_MAX  ( 16384)

/**
 * IMU gyro raw value limits (±2000 dps range at 16.4 LSB/dps).
 *
 * DD_004 and SWA_005 specify a symmetric ±32767 LSB range. -32768 is the
 * negative saturation code of an int16_t sensor word and must be rejected,
 * so the lower bound is -32767 rather than INT16_MIN. With INT16_MIN as the
 * bound no gyro value could ever fall outside the range and the check was
 * dead code.
 */
#define IMU_GYRO_RAW_MIN   (-32767)
#define IMU_GYRO_RAW_MAX   ( 32767)

/**
 * @brief Detailed validation result codes.
 *
 * VAL_OK means all checks passed. Other values identify the first
 * failed check so callers can log structured diagnostics.
 */
typedef enum {
    VAL_OK          = 0, /**< All checks passed */
    VAL_ERR_MAGIC   = 1, /**< magic != PACKET_MAGIC */
    VAL_ERR_VERSION = 2, /**< version != PACKET_VERSION */
    VAL_ERR_BATTERY = 3, /**< battery_mv out of range */
    VAL_ERR_IMU     = 4, /**< one or more IMU axis out of range */
} ValidationResult;

/**
 * @brief Validate a fully populated sensor packet.
 *
 * Checks (in order, returning on first failure):
 *  - magic == PACKET_MAGIC         → VAL_ERR_MAGIC
 *  - version == PACKET_VERSION     → VAL_ERR_VERSION
 *  - battery_mv in valid range     → VAL_ERR_BATTERY
 *  - all IMU axes in valid ranges  → VAL_ERR_IMU
 *
 * @param[in] pkt  Packet to validate.
 * @return VAL_OK if all checks pass, otherwise the specific error code.
 */
ValidationResult validation_check_packet(const SensorPacket *pkt);

/**
 * @brief Validate battery voltage only.
 * @param[in] mv Battery voltage in mV.
 * @return true if in [BATTERY_MV_MIN, BATTERY_MV_MAX].
 */
bool validation_check_battery_mv(uint16_t mv);

#endif /* VALIDATION_H */
