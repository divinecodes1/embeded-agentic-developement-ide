/**
 * @file  it_SWA_004_packet_pipeline.c
 * @brief Integration test: packet serialise → ring buffer → deserialise pipeline.
 *
 * @verifies SWA_004, SWA_006, SWRQ_005, SWRQ_006, SWRQ_008
 * @env      host
 *
 * Tests the full data path: acquisition produces a SensorPacket, serialises it,
 * the ring buffer stores it, and the consumer deserialises it correctly.
 */
#include "unity.h"
#include "packet.h"
#include "ringbuf.h"
#include "validation.h"
#include <string.h>
#include <stdint.h>

/* ── Test fixtures ─────────────────────────────────────────────────────────── */

#define BUF_CAPACITY 16u

static SensorPacket  storage[BUF_CAPACITY];
static RingBuf       rb;
static uint8_t       wire[PACKET_WIRE_SIZE];

static SensorPacket make_valid_packet(uint32_t ts) {
    SensorPacket p;
    memset(&p, 0, sizeof(p));
    p.magic       = PACKET_MAGIC;
    p.version     = PACKET_VERSION;
    p.timestamp   = ts;
    p.accel_x     = 100;
    p.accel_y     = -200;
    p.accel_z     = 300;
    p.gyro_x      = 50;
    p.gyro_y      = -60;
    p.gyro_z      = 70;
    p.battery_mv  = 3800;
    p.encoder     = 12345;
    return p;
}

void setUp(void)    { TEST_ASSERT_TRUE(ringbuf_init(&rb, storage, BUF_CAPACITY)); }
void tearDown(void) {}

/* ── TC_013: Nominal acquisition pipeline ─────────────────────────────────── */

void test_nominal_packet_through_ring_buffer(void) {
    SensorPacket tx = make_valid_packet(1000u);

    /* Producer: validate → serialise → write to ring buffer */
    TEST_ASSERT_EQUAL(VAL_OK, validation_check_packet(&tx));
    TEST_ASSERT_TRUE(packet_serialise(&tx, wire, PACKET_WIRE_SIZE));
    SensorPacket wire_decoded;
    TEST_ASSERT_TRUE(packet_deserialise(wire, PACKET_WIRE_SIZE, &wire_decoded));
    TEST_ASSERT_TRUE(ringbuf_write(&rb, &wire_decoded));

    /* Consumer: read from ring buffer and verify */
    SensorPacket rx;
    TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
    TEST_ASSERT_EQUAL(tx.timestamp,  rx.timestamp);
    TEST_ASSERT_EQUAL(tx.accel_x,    rx.accel_x);
    TEST_ASSERT_EQUAL(tx.battery_mv, rx.battery_mv);
    TEST_ASSERT_EQUAL(tx.encoder,    rx.encoder);
}

void test_multiple_packets_maintain_order(void) {
    for (uint32_t i = 0; i < 8u; i++) {
        SensorPacket tx = make_valid_packet(i * 10u);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &tx));
    }
    for (uint32_t i = 0; i < 8u; i++) {
        SensorPacket rx;
        TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
        TEST_ASSERT_EQUAL(i * 10u, rx.timestamp);
    }
}

/* ── TC_014: Fault injection — invalid packets discarded ──────────────────── */

void test_invalid_packet_not_enqueued(void) {
    SensorPacket bad = make_valid_packet(500u);
    bad.accel_x = 16385;  /* out of range per DD_004 */

    TEST_ASSERT_NOT_EQUAL(VAL_OK, validation_check_packet(&bad));
    /* Simulated acquisition task behaviour: discard if invalid */
    if (validation_check_packet(&bad) == VAL_OK) {
        ringbuf_write(&rb, &bad);  /* must NOT be reached */
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));  /* ring buffer must remain empty */
}

void test_bad_magic_rejected(void) {
    SensorPacket bad = make_valid_packet(600u);
    bad.magic = 0xDE;  /* wrong magic */
    TEST_ASSERT_NOT_EQUAL(VAL_OK, validation_check_packet(&bad));
}

/* ── TC_015: Ring buffer overflow recovery ────────────────────────────────── */

void test_overflow_does_not_corrupt_existing_data(void) {
    /* Fill buffer to capacity-1 (BUF_CAPACITY-1 is max writable slots) */
    for (uint32_t i = 0; i < BUF_CAPACITY - 1u; i++) {
        SensorPacket p = make_valid_packet(i);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &p));
    }
    TEST_ASSERT_TRUE(ringbuf_full(&rb));

    /* One more write must be rejected */
    SensorPacket overflow = make_valid_packet(0xDEADu);
    TEST_ASSERT_FALSE(ringbuf_write(&rb, &overflow));

    /* Existing data must be intact — read all and verify sequence */
    for (uint32_t i = 0; i < BUF_CAPACITY - 1u; i++) {
        SensorPacket rx;
        TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
        TEST_ASSERT_EQUAL(i, rx.timestamp);
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

void test_consumer_resume_after_full_buffer(void) {
    /* Stall consumer: fill to capacity */
    for (uint32_t i = 0; i < BUF_CAPACITY - 1u; i++) {
        SensorPacket p = make_valid_packet(i + 100u);
        ringbuf_write(&rb, &p);
    }
    /* Consumer resumes: drain all */
    uint32_t count = 0;
    SensorPacket rx;
    while (ringbuf_read(&rb, &rx)) count++;
    TEST_ASSERT_EQUAL(BUF_CAPACITY - 1u, count);
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));

    /* Producer can write again after drain */
    SensorPacket p2 = make_valid_packet(9999u);
    TEST_ASSERT_TRUE(ringbuf_write(&rb, &p2));
}

/* ── CRC integrity in pipeline ───────────────────────────────────────────── */

void test_crc_error_in_wire_frame_rejected(void) {
    SensorPacket tx = make_valid_packet(777u);
    TEST_ASSERT_TRUE(packet_serialise(&tx, wire, PACKET_WIRE_SIZE));
    wire[5] ^= 0xFF;  /* corrupt one byte */
    SensorPacket rx;
    TEST_ASSERT_FALSE(packet_deserialise(wire, PACKET_WIRE_SIZE, &rx));
}

/* ── Test runner ─────────────────────────────────────────────────────────── */

int main(void)
{
    UNITY_BEGIN();
    RUN_TEST(test_nominal_packet_through_ring_buffer);
    RUN_TEST(test_multiple_packets_maintain_order);
    RUN_TEST(test_invalid_packet_not_enqueued);
    RUN_TEST(test_bad_magic_rejected);
    RUN_TEST(test_overflow_does_not_corrupt_existing_data);
    RUN_TEST(test_consumer_resume_after_full_buffer);
    RUN_TEST(test_crc_error_in_wire_frame_rejected);
    return UNITY_END();
}
