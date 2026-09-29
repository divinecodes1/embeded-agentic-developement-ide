/**
 * @file  contract_ringbuf.c
 * @brief CBMC proof harness for the SPSC ring buffer (Gate G5).
 *
 * @verifies DD_006, DD_007, DD_008
 *
 * Proven exhaustively for every input the harness admits:
 *   - DD_006: initialisation rejects a NULL handle, a NULL backing store,
 *     a zero capacity and any capacity that is not a power of two.
 *   - DD_007: a full buffer refuses the write rather than overwriting, and
 *     the buffer holds at most (capacity - 1) items.
 *   - DD_008: a written packet is read back with identical field values, and
 *     a drained buffer reports empty.
 *   - Every indexed access stays inside the caller's storage array
 *     (--bounds-check), including across index wrap-around.
 */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "../../src/ringbuf/ringbuf.c"

#define CAPACITY 4U

uint16_t nondet_u16(void);
uint32_t nondet_u32(void);
int32_t  nondet_i32(void);
size_t   nondet_size(void);

int main(void)
{
    SensorPacket storage[CAPACITY];
    RingBuf rb;

    /* DD_006: invalid configurations are all rejected. */
    assert(ringbuf_init(NULL, storage, CAPACITY) == false);
    assert(ringbuf_init(&rb, NULL, CAPACITY) == false);
    assert(ringbuf_init(&rb, storage, 0U) == false);

    size_t bad = nondet_size();
    __CPROVER_assume(bad > 0U && (bad & (bad - 1U)) != 0U);
    assert(ringbuf_init(&rb, storage, bad) == false);

    /* A valid buffer starts empty and not full. */
    assert(ringbuf_init(&rb, storage, CAPACITY) == true);
    assert(ringbuf_empty(&rb) == true);
    assert(ringbuf_full(&rb) == false);
    assert(ringbuf_available(&rb) == 0U);

    /* DD_008: reading an empty buffer fails and leaves it empty. */
    SensorPacket drained;
    assert(ringbuf_read(&rb, &drained) == false);
    assert(ringbuf_empty(&rb) == true);

    /* DD_007 + DD_008: a written packet is recovered unchanged. */
    SensorPacket in;
    in.magic = PACKET_MAGIC;
    in.version = PACKET_VERSION;
    in.sequence = nondet_u16();
    in.timestamp = nondet_u32();
    in.encoder = nondet_i32();
    in.battery_mv = nondet_u16();

    assert(ringbuf_write(&rb, &in) == true);
    assert(ringbuf_available(&rb) == 1U);
    assert(ringbuf_empty(&rb) == false);

    SensorPacket out;
    assert(ringbuf_read(&rb, &out) == true);
    assert(out.sequence   == in.sequence);
    assert(out.timestamp  == in.timestamp);
    assert(out.encoder    == in.encoder);
    assert(out.battery_mv == in.battery_mv);
    assert(ringbuf_empty(&rb) == true);

    /* DD_007: at most (capacity - 1) items, then the write is refused.
     * The single prior write/read cycle has already advanced both indices,
     * so this also exercises wrap-around. */
    for (size_t i = 0U; i < (CAPACITY - 1U); i++) {
        assert(ringbuf_write(&rb, &in) == true);
    }
    assert(ringbuf_full(&rb) == true);
    assert(ringbuf_available(&rb) == (CAPACITY - 1U));
    assert(ringbuf_write(&rb, &in) == false);
    assert(ringbuf_available(&rb) == (CAPACITY - 1U));
    return 0;
}
