/**
 * @file validation.c
 * @brief Sensor data validation implementation.
 *
 * @implements DD_004, DD_005
 */
#include "validation.h"

/*
 * DD_004 specifies a symmetric gyro range of +/-IMU_GYRO_RAW_MAX. The gyro
 * fields are int16_t, so no value can ever exceed the upper bound while that
 * bound equals INT16_MAX: testing it would be a dead comparison and is
 * rejected by -Werror=type-limits. Only the negative saturation code
 * (INT16_MIN) can fall outside the range, so only the lower bound is checked.
 * This assertion fails the build if the bound or the field width ever changes,
 * which would make the omitted upper check meaningful again.
 */
_Static_assert(IMU_GYRO_RAW_MAX == INT16_MAX,
               "gyro upper-bound check may no longer be omitted");

bool validation_check_battery_mv(uint16_t mv)
{
    return (mv >= BATTERY_MV_MIN) && (mv <= BATTERY_MV_MAX);
}

ValidationResult validation_check_packet(const SensorPacket *pkt)
{
    if (pkt->magic != PACKET_MAGIC) {
        return VAL_ERR_MAGIC;
    }
    if (pkt->version != PACKET_VERSION) {
        return VAL_ERR_VERSION;
    }
    if (!validation_check_battery_mv(pkt->battery_mv)) {
        return VAL_ERR_BATTERY;
    }
    if ((pkt->accel_x < IMU_ACCEL_RAW_MIN) || (pkt->accel_x > IMU_ACCEL_RAW_MAX) ||
        (pkt->accel_y < IMU_ACCEL_RAW_MIN) || (pkt->accel_y > IMU_ACCEL_RAW_MAX) ||
        (pkt->accel_z < IMU_ACCEL_RAW_MIN) || (pkt->accel_z > IMU_ACCEL_RAW_MAX) ||
        (pkt->gyro_x < IMU_GYRO_RAW_MIN)  ||
        (pkt->gyro_y < IMU_GYRO_RAW_MIN)  ||
        (pkt->gyro_z < IMU_GYRO_RAW_MIN)) {
        return VAL_ERR_IMU;
    }
    return VAL_OK;
}
