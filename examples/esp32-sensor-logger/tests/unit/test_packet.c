/**
 * @file test_packet.c
 * @brief Unit tests for packet serialisation, deserialisation and CRC-16.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_PACKET
 */
#include "unity.h"
#include "packet.h"
#include <string.h>

/* ── Helpers ────────────────────────────────────────────────────────────── */

static SensorPacket make_valid_packet(void)
{
    SensorPacket pkt = {
        .magic      = PACKET_MAGIC,
        .version    = PACKET_VERSION,
        .sequence   = 42U,
        .imu        = { 100, -200, 300, -400, 500, -600 },
        .encoder    = -12345,
        .battery_mv = 3700U,
        .crc16      = 0U  /* filled by serialise */
    };
    return pkt;
}

/* ── CRC-16 tests ───────────────────────────────────────────────────────── */

void test_crc16_empty_buffer_returns_initial_value(void)
{
    /* CRC of zero bytes is the initial value 0xFFFF */
    uint16_t crc = packet_crc16(NULL, 0U);
    TEST_ASSERT_EQUAL_HEX16(0xFFFFU, crc);
}

void test_crc16_known_vector(void)
{
    /* "123456789" -> CRC-16/CCITT-FALSE = 0x29B1 */
    const uint8_t data[] = "123456789";
    uint16_t crc = packet_crc16(data, 9U);
    TEST_ASSERT_EQUAL_HEX16(0x29B1U, crc);
}

void test_crc16_single_byte(void)
{
    const uint8_t b = 0xA5U;
    uint16_t crc = packet_crc16(&b, 1U);
    /* Computed reference value */
    TEST_ASSERT_NOT_EQUAL(0xFFFFU, crc);
    TEST_ASSERT_NOT_EQUAL(0x0000U, crc);
}

void test_crc16_different_bytes_produce_different_crcs(void)
{
    const uint8_t a = 0x01U;
    const uint8_t b = 0x02U;
    TEST_ASSERT_NOT_EQUAL(packet_crc16(&a, 1U), packet_crc16(&b, 1U));
}

/* ── Serialise / deserialise round-trip ─────────────────────────────────── */

void test_serialise_deserialise_roundtrip(void)
{
    SensorPacket original = make_valid_packet();
    uint8_t buf[PACKET_SIZE_BYTES];
    SensorPacket recovered;

    packet_serialise(&original, buf);
    bool ok = packet_deserialise(buf, &recovered);

    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_UINT8(original.magic,      recovered.magic);
    TEST_ASSERT_EQUAL_UINT8(original.version,    recovered.version);
    TEST_ASSERT_EQUAL_UINT16(original.sequence,  recovered.sequence);
    TEST_ASSERT_EQUAL_INT16(original.imu.accel_x, recovered.imu.accel_x);
    TEST_ASSERT_EQUAL_INT16(original.imu.accel_y, recovered.imu.accel_y);
    TEST_ASSERT_EQUAL_INT16(original.imu.accel_z, recovered.imu.accel_z);
    TEST_ASSERT_EQUAL_INT16(original.imu.gyro_x,  recovered.imu.gyro_x);
    TEST_ASSERT_EQUAL_INT16(original.imu.gyro_y,  recovered.imu.gyro_y);
    TEST_ASSERT_EQUAL_INT16(original.imu.gyro_z,  recovered.imu.gyro_z);
    TEST_ASSERT_EQUAL_INT32(original.encoder,    recovered.encoder);
    TEST_ASSERT_EQUAL_UINT16(original.battery_mv, recovered.battery_mv);
}

void test_serialise_fills_magic_byte(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_SIZE_BYTES];
    packet_serialise(&pkt, buf);
    TEST_ASSERT_EQUAL_HEX8(PACKET_MAGIC, buf[0]);
}

void test_serialise_fills_version_byte(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_SIZE_BYTES];
    packet_serialise(&pkt, buf);
    TEST_ASSERT_EQUAL_UINT8(PACKET_VERSION, buf[1]);
}

void test_serialise_sequence_little_endian(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.sequence = 0x1234U;
    uint8_t buf[PACKET_SIZE_BYTES];
    packet_serialise(&pkt, buf);
    TEST_ASSERT_EQUAL_HEX8(0x34U, buf[2]); /* LSB first */
    TEST_ASSERT_EQUAL_HEX8(0x12U, buf[3]);
}

void test_deserialise_fails_on_corrupt_crc(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_SIZE_BYTES];
    packet_serialise(&pkt, buf);

    /* Flip one bit in the CRC bytes */
    buf[22] ^= 0x01U;

    SensorPacket recovered;
    bool ok = packet_deserialise(buf, &recovered);
    TEST_ASSERT_FALSE(ok);
}

void test_deserialise_fails_on_corrupt_data(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_SIZE_BYTES];
    packet_serialise(&pkt, buf);

    /* Corrupt a payload byte */
    buf[4] ^= 0xFFU;

    SensorPacket recovered;
    bool ok = packet_deserialise(buf, &recovered);
    TEST_ASSERT_FALSE(ok);
}

void test_serialise_negative_encoder_roundtrip(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.encoder = INT32_MIN;
    uint8_t buf[PACKET_SIZE_BYTES];
    SensorPacket recovered;
    packet_serialise(&pkt, buf);
    bool ok = packet_deserialise(buf, &recovered);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_INT32(INT32_MIN, recovered.encoder);
}

void test_serialise_max_sequence_roundtrip(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.sequence = 0xFFFFU;
    uint8_t buf[PACKET_SIZE_BYTES];
    SensorPacket recovered;
    packet_serialise(&pkt, buf);
    bool ok = packet_deserialise(buf, &recovered);
    TEST_ASSERT_TRUE(ok);
    TEST_ASSERT_EQUAL_UINT16(0xFFFFU, recovered.sequence);
}

/* ── Unity boilerplate ──────────────────────────────────────────────────── */

void setUp(void)    { /* nothing */ }
void tearDown(void) { /* nothing */ }
