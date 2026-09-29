/**
 * @file test_packet.c
 * @brief Unit tests for packet serialisation, deserialisation and CRC-16.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_001, DD_002, DD_003
 */
#include "unity.h"
#include "packet.h"
#include <string.h>
#include <limits.h>

/* ── Helpers ────────────────────────────────────────────────────────────── */

static SensorPacket make_valid_packet(void)
{
    SensorPacket pkt;
    memset(&pkt, 0, sizeof(pkt));
    pkt.magic      = PACKET_MAGIC;
    pkt.version    = PACKET_VERSION;
    pkt.sequence   = 42U;
    pkt.timestamp  = 12345678U;
    pkt.accel_x    =  100;
    pkt.accel_y    = -200;
    pkt.accel_z    =  300;
    pkt.gyro_x     = -400;
    pkt.gyro_y     =  500;
    pkt.gyro_z     = -600;
    pkt.encoder    = -12345;
    pkt.battery_mv = 3700U;
    pkt.crc16      = 0U;  /* filled by serialise */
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

void test_serialise_buffer_too_small_returns_false(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE - 1U];
    TEST_ASSERT_FALSE(packet_serialise(&pkt, buf, sizeof(buf)));
}

void test_deserialise_buffer_too_small_returns_false(void)
{
    uint8_t buf[PACKET_WIRE_SIZE - 1U];
    memset(buf, 0, sizeof(buf));
    SensorPacket recovered;
    TEST_ASSERT_FALSE(packet_deserialise(buf, sizeof(buf), &recovered));
}

void test_serialise_deserialise_roundtrip(void)
{
    SensorPacket original = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE];
    SensorPacket recovered;

    TEST_ASSERT_TRUE(packet_serialise(&original, buf, sizeof(buf)));
    TEST_ASSERT_TRUE(packet_deserialise(buf, sizeof(buf), &recovered));

    TEST_ASSERT_EQUAL_UINT8(original.magic,      recovered.magic);
    TEST_ASSERT_EQUAL_UINT8(original.version,    recovered.version);
    TEST_ASSERT_EQUAL_UINT16(original.sequence,  recovered.sequence);
    TEST_ASSERT_EQUAL_UINT32(original.timestamp, recovered.timestamp);
    TEST_ASSERT_EQUAL_INT16(original.accel_x,    recovered.accel_x);
    TEST_ASSERT_EQUAL_INT16(original.accel_y,    recovered.accel_y);
    TEST_ASSERT_EQUAL_INT16(original.accel_z,    recovered.accel_z);
    TEST_ASSERT_EQUAL_INT16(original.gyro_x,     recovered.gyro_x);
    TEST_ASSERT_EQUAL_INT16(original.gyro_y,     recovered.gyro_y);
    TEST_ASSERT_EQUAL_INT16(original.gyro_z,     recovered.gyro_z);
    TEST_ASSERT_EQUAL_INT32(original.encoder,    recovered.encoder);
    TEST_ASSERT_EQUAL_UINT16(original.battery_mv, recovered.battery_mv);
}

void test_serialise_fills_magic_byte(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    TEST_ASSERT_EQUAL_HEX8(PACKET_MAGIC, buf[0]);
}

void test_serialise_fills_version_byte(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    TEST_ASSERT_EQUAL_UINT8(PACKET_VERSION, buf[1]);
}

void test_serialise_sequence_little_endian(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.sequence = 0x1234U;
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    TEST_ASSERT_EQUAL_HEX8(0x34U, buf[2]); /* LSB first */
    TEST_ASSERT_EQUAL_HEX8(0x12U, buf[3]);
}

void test_serialise_timestamp_little_endian(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.timestamp = 0x12345678U;
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    TEST_ASSERT_EQUAL_HEX8(0x78U, buf[4]);
    TEST_ASSERT_EQUAL_HEX8(0x56U, buf[5]);
    TEST_ASSERT_EQUAL_HEX8(0x34U, buf[6]);
    TEST_ASSERT_EQUAL_HEX8(0x12U, buf[7]);
}

void test_wire_size_is_28_bytes(void)
{
    TEST_ASSERT_EQUAL_UINT(28U, PACKET_WIRE_SIZE);
}

void test_deserialise_fails_on_corrupt_crc(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    buf[26] ^= 0x01U; /* flip one bit in the CRC */
    SensorPacket recovered;
    TEST_ASSERT_FALSE(packet_deserialise(buf, sizeof(buf), &recovered));
}

void test_deserialise_fails_on_corrupt_data(void)
{
    SensorPacket pkt = make_valid_packet();
    uint8_t buf[PACKET_WIRE_SIZE];
    packet_serialise(&pkt, buf, sizeof(buf));
    buf[4] ^= 0xFFU; /* corrupt accel_x LSB */
    SensorPacket recovered;
    TEST_ASSERT_FALSE(packet_deserialise(buf, sizeof(buf), &recovered));
}

void test_serialise_negative_encoder_roundtrip(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.encoder = INT32_MIN;
    uint8_t buf[PACKET_WIRE_SIZE];
    SensorPacket recovered;
    TEST_ASSERT_TRUE(packet_serialise(&pkt, buf, sizeof(buf)));
    TEST_ASSERT_TRUE(packet_deserialise(buf, sizeof(buf), &recovered));
    TEST_ASSERT_EQUAL_INT32(INT32_MIN, recovered.encoder);
}

void test_serialise_max_sequence_roundtrip(void)
{
    SensorPacket pkt = make_valid_packet();
    pkt.sequence = 0xFFFFU;
    uint8_t buf[PACKET_WIRE_SIZE];
    SensorPacket recovered;
    TEST_ASSERT_TRUE(packet_serialise(&pkt, buf, sizeof(buf)));
    TEST_ASSERT_TRUE(packet_deserialise(buf, sizeof(buf), &recovered));
    TEST_ASSERT_EQUAL_UINT16(0xFFFFU, recovered.sequence);
}

/* ── Unity boilerplate ──────────────────────────────────────────────────── */

void setUp(void)    { /* nothing */ }
void tearDown(void) { /* nothing */ }
