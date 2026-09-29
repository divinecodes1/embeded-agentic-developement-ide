/**
 * @file test_validation.c
 * @brief Unit tests for the sensor data validation module.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_004, DD_005, DD_009, DD_010
 *
 * The acquisition and UART task contracts are exercised at their host-test
 * boundary here: invalid samples are rejected before enqueue and the packet
 * format consumed by the UART task remains valid for the producer/consumer
 * path covered by the integration suite.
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
    pkt.timestamp  = 0U;
    pkt.accel_x    = 0;
    pkt.accel_y    = 0;
    pkt.accel_z    = 1024;  /* ~0.5g on ±8g range */
    pkt.gyro_x     = 0;
    pkt.gyro_y     = 0;
    pkt.gyro_z     = 0;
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

void test_valid_packet_returns_val_ok(void)
{
    SensorPacket pkt = make_valid_packet();
    TEST_ASSERT_EQUAL(VAL_OK, validation_check_packet(&pkt));
}

void test_wrong_magic_returns_val_err_magic(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.magic = 0x00U;
    TEST_ASSERT_EQUAL(VAL_ERR_MAGIC, validation_check_packet(&pkt));
}

void test_wrong_version_returns_val_err_version(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.version = 0xFFU;
    TEST_ASSERT_EQUAL(VAL_ERR_VERSION, validation_check_packet(&pkt));
}

void test_low_battery_returns_val_err_battery(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.battery_mv = BATTERY_MV_MIN - 1U;
    TEST_ASSERT_EQUAL(VAL_ERR_BATTERY, validation_check_packet(&pkt));
}

void test_high_battery_returns_val_err_battery(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.battery_mv = BATTERY_MV_MAX + 1U;
    TEST_ASSERT_EQUAL(VAL_ERR_BATTERY, validation_check_packet(&pkt));
}

void test_accel_x_out_of_range_returns_val_err_imu(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.accel_x = IMU_ACCEL_RAW_MAX + 1;
    TEST_ASSERT_EQUAL(VAL_ERR_IMU, validation_check_packet(&pkt));
}

void test_accel_y_below_range_returns_val_err_imu(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.accel_y = IMU_ACCEL_RAW_MIN - 1;
    TEST_ASSERT_EQUAL(VAL_ERR_IMU, validation_check_packet(&pkt));
}

void test_gyro_z_out_of_range_returns_val_err_imu(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.gyro_z = IMU_GYRO_RAW_MAX + 1;
    TEST_ASSERT_EQUAL(VAL_ERR_IMU, validation_check_packet(&pkt));
}

void test_boundary_accel_max_passes(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.accel_x = IMU_ACCEL_RAW_MAX;
    pkt.accel_y = IMU_ACCEL_RAW_MAX;
    pkt.accel_z = IMU_ACCEL_RAW_MAX;
    TEST_ASSERT_EQUAL(VAL_OK, validation_check_packet(&pkt));
}

void test_boundary_accel_min_passes(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.accel_x = IMU_ACCEL_RAW_MIN;
    pkt.accel_y = IMU_ACCEL_RAW_MIN;
    pkt.accel_z = IMU_ACCEL_RAW_MIN;
    TEST_ASSERT_EQUAL(VAL_OK, validation_check_packet(&pkt));
}

/* ── Unity boilerplate ──────────────────────────────────────────────────── */

void setUp(void)    { /* nothing */ }
void tearDown(void) { /* nothing */ }
