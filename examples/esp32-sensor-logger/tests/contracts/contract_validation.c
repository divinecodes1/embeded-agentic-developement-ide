/**
 * @file  contract_validation.c
 * @brief CBMC proof harness for the validation module (Gate G5).
 *
 * @verifies DD_004, DD_005
 *
 * Proven exhaustively for every input the harness admits:
 *   - DD_005: validation_check_battery_mv accepts exactly the closed range
 *     [BATTERY_MV_MIN, BATTERY_MV_MAX] and nothing outside it.
 *   - DD_004: validation_check_packet returns VAL_OK if and only if magic,
 *     version, battery and all six IMU axes are simultaneously in range, and
 *     reports the first failing check in the documented order.
 *   - The checks perform no signed overflow on any IMU comparison.
 */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "../../src/validation/validation.c"

uint8_t  nondet_u8(void);
uint16_t nondet_u16(void);
int16_t  nondet_i16(void);

int main(void)
{
    /* DD_005: the accepted set is exactly the documented closed range. */
    uint16_t mv = nondet_u16();
    bool ok = validation_check_battery_mv(mv);
    assert(ok == ((mv >= BATTERY_MV_MIN) && (mv <= BATTERY_MV_MAX)));

    /* DD_004: VAL_OK is returned if and only if every field is in range. */
    SensorPacket p;
    p.magic      = nondet_u8();
    p.version    = nondet_u8();
    p.sequence   = 0U;
    p.timestamp  = 0U;
    p.accel_x    = nondet_i16();
    p.accel_y    = nondet_i16();
    p.accel_z    = nondet_i16();
    p.gyro_x     = nondet_i16();
    p.gyro_y     = nondet_i16();
    p.gyro_z     = nondet_i16();
    p.encoder    = 0;
    p.battery_mv = nondet_u16();
    p.crc16      = 0U;

    ValidationResult result = validation_check_packet(&p);

    bool magic_ok   = (p.magic == PACKET_MAGIC);
    bool version_ok = (p.version == PACKET_VERSION);
    bool battery_ok = (p.battery_mv >= BATTERY_MV_MIN) && (p.battery_mv <= BATTERY_MV_MAX);
    bool imu_ok =
        (p.accel_x >= IMU_ACCEL_RAW_MIN) && (p.accel_x <= IMU_ACCEL_RAW_MAX) &&
        (p.accel_y >= IMU_ACCEL_RAW_MIN) && (p.accel_y <= IMU_ACCEL_RAW_MAX) &&
        (p.accel_z >= IMU_ACCEL_RAW_MIN) && (p.accel_z <= IMU_ACCEL_RAW_MAX) &&
        (p.gyro_x  >= IMU_GYRO_RAW_MIN)  && (p.gyro_x  <= IMU_GYRO_RAW_MAX)  &&
        (p.gyro_y  >= IMU_GYRO_RAW_MIN)  && (p.gyro_y  <= IMU_GYRO_RAW_MAX)  &&
        (p.gyro_z  >= IMU_GYRO_RAW_MIN)  && (p.gyro_z  <= IMU_GYRO_RAW_MAX);

    assert((result == VAL_OK) == (magic_ok && version_ok && battery_ok && imu_ok));

    /* DD_004: failures are reported in the documented precedence order. */
    if (!magic_ok) {
        assert(result == VAL_ERR_MAGIC);
    } else if (!version_ok) {
        assert(result == VAL_ERR_VERSION);
    } else if (!battery_ok) {
        assert(result == VAL_ERR_BATTERY);
    } else if (!imu_ok) {
        assert(result == VAL_ERR_IMU);
    }
    return 0;
}
