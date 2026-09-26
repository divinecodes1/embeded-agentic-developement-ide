/**
 * @file test_validation.c
 * @brief Unit tests for the sensor data validation module.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_VALIDATION
 */
#include "unity.h"
#include "validation.h"
#include "packet.h"
#include <string.h>

/* ── Helpers ────────────────────────────────────────────────────────────── */

static SensorPacket make_valid_packet(void)
{
    SensorPacket pkt;
    memset(&pkt, 0, sizeof(pkt));
    pkt.magic      = PACKET_MAGIC;
    pkt.version    = PACKET_VERSION;
    pkt.sequence   = 1U;
    pkt.imu.accel_x = 0;
    pkt.imu.accel_y = 0;
    pkt.imu.accel_z = 1024;   /* ~0.5g on ±8g range */
    pkt.imu.gyro_x  = 0;
    pkt.imu.gyro_y  = 0;
    pkt.imu.gyro_z  = 0;
    pkt.encoder    = 0;
    pkt.battery_mv = 3700U;
    return pkt;
}

/* ── Battery validation tests ───────────────────────────────────────────── */

void test_battery_mv_nominal_is_valid(void)
{
    TEST_ASSERT_TRUE(validation_check_battery_mv(3700U));
}

void test_battery_mv_at_minimum_is_valid(void)
{
    TEST_ASSERT_TRUE(validation_check_battery_mv(BATTERY_MV_MIN));
}

void test_battery_mv_at_maximum_is_valid(void)
{
    TEST_ASSERT_TRUE(validation_check_battery_mv(BATTERY_MV_MAX));
}

void test_battery_mv_below_minimum_is_invalid(void)
{
    TEST_ASSERT_FALSE(validation_check_battery_mv(BATTERY_MV_MIN - 1U));
}

void test_battery_mv_above_maximum_is_invalid(void)
{
    TEST_ASSERT_FALSE(validation_check_battery_mv(BATTERY_MV_MAX + 1U));
}

void test_battery_mv_zero_is_invalid(void)
{
    TEST_ASSERT_FALSE(validation_check_battery_mv(0U));
}

/* ── Packet validation tests ─────────────────────────────────────────────── */

void test_valid_packet_passes(void)
{
    SensorPacket pkt = make_valid_packet();
    TEST_ASSERT_TRUE(validation_check_packet(&pkt));
}

void test_wrong_magic_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.magic = 0x00U;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_wrong_version_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.version = 0xFFU;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_low_battery_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.battery_mv = BATTERY_MV_MIN - 1U;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_high_battery_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.battery_mv = BATTERY_MV_MAX + 1U;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_accel_x_out_of_range_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.imu.accel_x = IMU_ACCEL_RAW_MAX + 1;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_accel_y_below_range_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.imu.accel_y = IMU_ACCEL_RAW_MIN - 1;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_gyro_z_out_of_range_fails(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.imu.gyro_z = IMU_GYRO_RAW_MAX + 1;
    TEST_ASSERT_FALSE(validation_check_packet(&pkt));
}

void test_boundary_accel_max_passes(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.imu.accel_x = IMU_ACCEL_RAW_MAX;
    pkt.imu.accel_y = IMU_ACCEL_RAW_MAX;
    pkt.imu.accel_z = IMU_ACCEL_RAW_MAX;
    TEST_ASSERT_TRUE(validation_check_packet(&pkt));
}

void test_boundary_accel_min_passes(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.imu.accel_x = IMU_ACCEL_RAW_MIN;
    pkt.imu.accel_y = IMU_ACCEL_RAW_MIN;
    pkt.imu.accel_z = IMU_ACCEL_RAW_MIN;
    TEST_ASSERT_TRUE(validation_check_packet(&pkt));
}

/* ── Unity boilerplate ──────────────────────────────────────────────────── */

void setUp(void)    { /* nothing */ }
void tearDown(void) { /* nothing */ }
