/**
 * @file test_ringbuf.c
 * @brief Unit tests for the SensorPacket SPSC ring buffer.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_006, DD_007, DD_008
 */
#include "unity.h"
#include "ringbuf.h"
#include "packet.h"
#include <string.h>

/* ── Fixtures ───────────────────────────────────────────────────────────── */

#define BUF_SIZE 16U   /* must be power of two */
static SensorPacket storage[BUF_SIZE];
static RingBuf rb;

static SensorPacket make_pkt(uint32_t ts)
{
    SensorPacket p;
    memset(&p, 0, sizeof(p));
    p.magic      = PACKET_MAGIC;
    p.version    = PACKET_VERSION;
    p.timestamp  = ts;
    p.battery_mv = 3700U;
    return p;
}

void setUp(void)
{
    memset(storage, 0, sizeof(storage));
    TEST_ASSERT_TRUE(ringbuf_init(&rb, storage, BUF_SIZE));
}

void tearDown(void) { /* nothing */ }

/* ── Init tests ─────────────────────────────────────────────────────────── */

void test_init_succeeds_with_power_of_two_capacity(void)
{
    SensorPacket s[8];
    RingBuf r;
    TEST_ASSERT_TRUE(ringbuf_init(&r, s, 8U));
}

void test_init_fails_with_non_power_of_two(void)
{
    SensorPacket s[10];
    RingBuf r;
    TEST_ASSERT_FALSE(ringbuf_init(&r, s, 10U));
}

/* @verifies DD_006 — a NULL handle or backing store is rejected. */
void test_init_fails_with_null_storage(void)
{
    RingBuf r;
    TEST_ASSERT_FALSE(ringbuf_init(&r, NULL, 8U));
}

void test_init_fails_with_null_handle(void)
{
    SensorPacket s[8];
    TEST_ASSERT_FALSE(ringbuf_init(NULL, s, 8U));
}

void test_init_fails_with_zero_capacity(void)
{
    SensorPacket s[4];
    RingBuf r;
    TEST_ASSERT_FALSE(ringbuf_init(&r, s, 0U));
}

void test_newly_initialised_buffer_is_empty(void)
{
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

void test_newly_initialised_buffer_is_not_full(void)
{
    TEST_ASSERT_FALSE(ringbuf_full(&rb));
}

void test_newly_initialised_available_is_zero(void)
{
    TEST_ASSERT_EQUAL_size_t(0U, ringbuf_available(&rb));
}

/* ── Write tests ────────────────────────────────────────────────────────── */

void test_write_single_packet_returns_true(void)
{
    SensorPacket p = make_pkt(1U);
    TEST_ASSERT_TRUE(ringbuf_write(&rb, &p));
}

void test_write_makes_buffer_non_empty(void)
{
    SensorPacket p = make_pkt(2U);
    ringbuf_write(&rb, &p);
    TEST_ASSERT_FALSE(ringbuf_empty(&rb));
    TEST_ASSERT_EQUAL_size_t(1U, ringbuf_available(&rb));
}

void test_write_to_full_buffer_returns_false(void)
{
    /* capacity - 1 is the max writable count */
    for (uint32_t i = 0U; i < BUF_SIZE - 1U; i++) {
        SensorPacket p = make_pkt(i);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &p));
    }
    TEST_ASSERT_TRUE(ringbuf_full(&rb));
    SensorPacket extra = make_pkt(0xDEADU);
    TEST_ASSERT_FALSE(ringbuf_write(&rb, &extra));
}

/* ── Read tests ─────────────────────────────────────────────────────────── */

void test_read_from_empty_returns_false(void)
{
    SensorPacket out;
    TEST_ASSERT_FALSE(ringbuf_read(&rb, &out));
}

void test_read_returns_written_packet(void)
{
    SensorPacket tx = make_pkt(42U);
    tx.battery_mv = 3800U;
    ringbuf_write(&rb, &tx);

    SensorPacket rx;
    TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
    TEST_ASSERT_EQUAL_UINT32(tx.timestamp,  rx.timestamp);
    TEST_ASSERT_EQUAL_UINT16(tx.battery_mv, rx.battery_mv);
}

void test_read_drains_available_count(void)
{
    SensorPacket p = make_pkt(0U);
    ringbuf_write(&rb, &p);
    TEST_ASSERT_EQUAL_size_t(1U, ringbuf_available(&rb));
    ringbuf_read(&rb, &p);
    TEST_ASSERT_EQUAL_size_t(0U, ringbuf_available(&rb));
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

/* ── FIFO ordering tests ─────────────────────────────────────────────────── */

void test_fifo_ordering_preserved(void)
{
    for (uint32_t i = 0U; i < 8U; i++) {
        SensorPacket p = make_pkt(i * 10U);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &p));
    }
    for (uint32_t i = 0U; i < 8U; i++) {
        SensorPacket rx;
        TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
        TEST_ASSERT_EQUAL_UINT32(i * 10U, rx.timestamp);
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

/* ── Wrap-around tests ──────────────────────────────────────────────────── */

void test_write_read_wrap_around_preserves_data(void)
{
    /* Fill half, drain half, fill again — exercises the wrap-around path */
    for (uint32_t i = 0U; i < BUF_SIZE / 2U; i++) {
        SensorPacket p = make_pkt(i);
        ringbuf_write(&rb, &p);
    }
    SensorPacket tmp;
    for (uint32_t i = 0U; i < BUF_SIZE / 2U; i++) {
        ringbuf_read(&rb, &tmp);
    }
    /* head and tail are now both at BUF_SIZE/2, indices will wrap */
    for (uint32_t i = 0U; i < BUF_SIZE / 2U; i++) {
        SensorPacket p = make_pkt(100U + i);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &p));
    }
    for (uint32_t i = 0U; i < BUF_SIZE / 2U; i++) {
        SensorPacket rx;
        TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
        TEST_ASSERT_EQUAL_UINT32(100U + i, rx.timestamp);
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

void test_multiple_write_read_cycles(void)
{
    for (uint32_t cycle = 0U; cycle < 4U; cycle++) {
        SensorPacket tx = make_pkt(cycle * 100U);
        TEST_ASSERT_TRUE(ringbuf_write(&rb, &tx));
        SensorPacket rx;
        TEST_ASSERT_TRUE(ringbuf_read(&rb, &rx));
        TEST_ASSERT_EQUAL_UINT32(tx.timestamp, rx.timestamp);
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

/* ── Overflow / recovery ─────────────────────────────────────────────────── */

void test_consumer_resume_after_full_drain(void)
{
    for (uint32_t i = 0U; i < BUF_SIZE - 1U; i++) {
        SensorPacket p = make_pkt(i + 200U);
        ringbuf_write(&rb, &p);
    }
    uint32_t count = 0U;
    SensorPacket rx;
    while (ringbuf_read(&rb, &rx)) { count++; }
    TEST_ASSERT_EQUAL_UINT32(BUF_SIZE - 1U, count);

    /* Producer can write again after drain */
    SensorPacket p2 = make_pkt(9999U);
    TEST_ASSERT_TRUE(ringbuf_write(&rb, &p2));
    TEST_ASSERT_EQUAL_size_t(1U, ringbuf_available(&rb));
}
