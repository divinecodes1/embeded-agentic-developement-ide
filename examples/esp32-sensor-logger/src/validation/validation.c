/**
 * @file validation.c
 * @brief Sensor data validation implementation.
 *
 * @implements DD_VALIDATION
 */
#include "validation.h"

bool validation_check_battery_mv(uint16_t mv)
{
    return (mv >= BATTERY_MV_MIN) && (mv <= BATTERY_MV_MAX);
}

static bool check_imu(const HalImuSample *imu)
{
    if ((imu->accel_x < IMU_ACCEL_RAW_MIN) || (imu->accel_x > IMU_ACCEL_RAW_MAX)) {
        return false;
    }
    if ((imu->accel_y < IMU_ACCEL_RAW_MIN) || (imu->accel_y > IMU_ACCEL_RAW_MAX)) {
        return false;
    }
    if ((imu->accel_z < IMU_ACCEL_RAW_MIN) || (imu->accel_z > IMU_ACCEL_RAW_MAX)) {
        return false;
    }
    if ((imu->gyro_x < IMU_GYRO_RAW_MIN) || (imu->gyro_x > IMU_GYRO_RAW_MAX)) {
        return false;
    }
    if ((imu->gyro_y < IMU_GYRO_RAW_MIN) || (imu->gyro_y > IMU_GYRO_RAW_MAX)) {
        return false;
    }
    if ((imu->gyro_z < IMU_GYRO_RAW_MIN) || (imu->gyro_z > IMU_GYRO_RAW_MAX)) {
        return false;
    }
    return true;
}

bool validation_check_packet(const SensorPacket *pkt)
{
    if (pkt->magic != PACKET_MAGIC) {
        return false;
    }
    if (pkt->version != PACKET_VERSION) {
        return false;
    }
    if (!validation_check_battery_mv(pkt->battery_mv)) {
        return false;
    }
    if (!check_imu(&pkt->imu)) {
        return false;
    }
    return true;
}
