/**
 * @file test_ringbuf.c
 * @brief Unit tests for the SPSC ring buffer.
 *
 * Test framework: Unity (via Ceedling)
 *
 * @verifies DD_RINGBUF
 */
#include "unity.h"
#include "ringbuf.h"
#include <string.h>
#include <stdint.h>

/* ── Fixtures ───────────────────────────────────────────────────────────── */

#define BUF_SIZE 16U   /* must be power of two */
static uint8_t storage[BUF_SIZE];
static RingBuf rb;

void setUp(void)
{
    memset(storage, 0, sizeof(storage));
    int rc = ringbuf_init(&rb, storage, BUF_SIZE);
    TEST_ASSERT_EQUAL_INT(0, rc);
}

void tearDown(void) { /* nothing */ }

/* ── Init tests ─────────────────────────────────────────────────────────── */

void test_init_succeeds_with_power_of_two_capacity(void)
{
    RingBuf r;
    uint8_t buf[8];
    TEST_ASSERT_EQUAL_INT(0, ringbuf_init(&r, buf, 8U));
}

void test_init_fails_with_non_power_of_two(void)
{
    RingBuf r;
    uint8_t buf[10];
    TEST_ASSERT_EQUAL_INT(-1, ringbuf_init(&r, buf, 10U));
}

void test_init_fails_with_zero_capacity(void)
{
    RingBuf r;
    uint8_t buf[4];
    TEST_ASSERT_EQUAL_INT(-1, ringbuf_init(&r, buf, 0U));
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

void test_write_single_byte_returns_one(void)
{
    const uint8_t data = 0xABU;
    size_t written = ringbuf_write(&rb, &data, 1U);
    TEST_ASSERT_EQUAL_size_t(1U, written);
}

void test_write_makes_buffer_non_empty(void)
{
    const uint8_t data = 0x01U;
    ringbuf_write(&rb, &data, 1U);
    TEST_ASSERT_FALSE(ringbuf_empty(&rb));
}

void test_write_full_capacity(void)
{
    uint8_t data[BUF_SIZE];
    memset(data, 0x55U, BUF_SIZE);
    size_t written = ringbuf_write(&rb, data, BUF_SIZE);
    TEST_ASSERT_EQUAL_size_t(BUF_SIZE, written);
    TEST_ASSERT_TRUE(ringbuf_full(&rb));
}

void test_write_beyond_capacity_is_clamped(void)
{
    uint8_t data[BUF_SIZE + 4U];
    memset(data, 0x55U, sizeof(data));
    size_t written = ringbuf_write(&rb, data, sizeof(data));
    TEST_ASSERT_EQUAL_size_t(BUF_SIZE, written);
    TEST_ASSERT_TRUE(ringbuf_full(&rb));
}

void test_write_to_full_buffer_returns_zero(void)
{
    uint8_t data[BUF_SIZE];
    ringbuf_write(&rb, data, BUF_SIZE);  /* fill */
    const uint8_t extra = 0xFFU;
    size_t written = ringbuf_write(&rb, &extra, 1U);
    TEST_ASSERT_EQUAL_size_t(0U, written);
}

/* ── Read tests ─────────────────────────────────────────────────────────── */

void test_read_from_empty_returns_zero(void)
{
    uint8_t out;
    size_t read = ringbuf_read(&rb, &out, 1U);
    TEST_ASSERT_EQUAL_size_t(0U, read);
}

void test_read_returns_written_data(void)
{
    const uint8_t data[] = { 0x11U, 0x22U, 0x33U };
    uint8_t out[3];
    ringbuf_write(&rb, data, sizeof(data));
    size_t read = ringbuf_read(&rb, out, sizeof(out));
    TEST_ASSERT_EQUAL_size_t(3U, read);
    TEST_ASSERT_EQUAL_MEMORY(data, out, sizeof(data));
}

void test_read_after_full_write_drains_buffer(void)
{
    uint8_t data[BUF_SIZE];
    uint8_t out[BUF_SIZE];
    for (uint8_t i = 0U; i < BUF_SIZE; i++) { data[i] = i; }
    ringbuf_write(&rb, data, BUF_SIZE);
    size_t read = ringbuf_read(&rb, out, BUF_SIZE);
    TEST_ASSERT_EQUAL_size_t(BUF_SIZE, read);
    TEST_ASSERT_EQUAL_MEMORY(data, out, BUF_SIZE);
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}

void test_available_matches_written_minus_read(void)
{
    uint8_t data[6];
    uint8_t out[4];
    ringbuf_write(&rb, data, 6U);
    ringbuf_read(&rb, out, 4U);
    TEST_ASSERT_EQUAL_size_t(2U, ringbuf_available(&rb));
}

/* ── Wrap-around tests ──────────────────────────────────────────────────── */

void test_write_read_wrap_around_preserves_data(void)
{
    /* Fill half, drain half, fill again — exercises the wrap-around path */
    uint8_t half[BUF_SIZE / 2U];
    uint8_t out[BUF_SIZE / 2U];

    for (uint8_t i = 0U; i < BUF_SIZE / 2U; i++) { half[i] = i; }

    ringbuf_write(&rb, half, BUF_SIZE / 2U);  /* head = 8 */
    ringbuf_read(&rb, out, BUF_SIZE / 2U);    /* tail = 8 */

    for (uint8_t i = 0U; i < BUF_SIZE / 2U; i++) { half[i] = (uint8_t)(i + 100U); }

    ringbuf_write(&rb, half, BUF_SIZE / 2U);  /* head wraps: 8+8=16 % 16 */
    size_t read = ringbuf_read(&rb, out, BUF_SIZE / 2U);

    TEST_ASSERT_EQUAL_size_t(BUF_SIZE / 2U, read);
    TEST_ASSERT_EQUAL_UINT8(100U, out[0]);
    TEST_ASSERT_EQUAL_UINT8(107U, out[7]);
}

void test_multiple_write_read_cycles(void)
{
    for (uint32_t cycle = 0U; cycle < 4U; cycle++) {
        uint8_t data[4];
        uint8_t out[4];
        for (uint8_t i = 0U; i < 4U; i++) { data[i] = (uint8_t)(cycle * 4U + i); }
        ringbuf_write(&rb, data, 4U);
        ringbuf_read(&rb, out, 4U);
        TEST_ASSERT_EQUAL_MEMORY(data, out, 4U);
    }
    TEST_ASSERT_TRUE(ringbuf_empty(&rb));
}
