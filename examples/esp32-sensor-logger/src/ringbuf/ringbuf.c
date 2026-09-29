/**
 * @file ringbuf.c
 * @brief Lock-free SPSC ring buffer for SensorPackets.
 *
 * @implements DD_006, DD_007, DD_008
 */
#include "ringbuf.h"
#include <stdatomic.h>
#include <string.h>

static bool is_power_of_two(size_t n)
{
    return (n > 0U) && ((n & (n - 1U)) == 0U);
}

bool ringbuf_init(RingBuf *rb, SensorPacket *storage, size_t capacity)
{
    /* DD_006: reject a NULL handle or backing store before any write. */
    if ((rb == NULL) || (storage == NULL)) {
        return false;
    }
    if (!is_power_of_two(capacity)) {
        return false;
    }
    rb->storage  = storage;
    rb->capacity = capacity;
    rb->mask     = capacity - 1U;
    rb->head     = 0U;
    rb->tail     = 0U;
    return true;
}

size_t ringbuf_available(const RingBuf *rb)
{
    return rb->head - rb->tail;
}

bool ringbuf_empty(const RingBuf *rb)
{
    return rb->head == rb->tail;
}

/*
 * DD_007: the buffer is full when advancing the write index by one would
 * collide with the read index, so at most (capacity - 1) items are held.
 * This keeps the empty and full states distinguishable without a separate
 * count, as documented in ringbuf.h.
 */
bool ringbuf_full(const RingBuf *rb)
{
    return (rb->head - rb->tail) >= (rb->capacity - 1U);
}

bool ringbuf_write(RingBuf *rb, const SensorPacket *pkt)
{
    if (ringbuf_full(rb)) {
        return false;
    }
    rb->storage[rb->head & rb->mask] = *pkt;
    /* DD_007 step 5: publish the payload before the index that exposes it. */
    atomic_thread_fence(memory_order_release);
    rb->head++;
    return true;
}

bool ringbuf_read(RingBuf *rb, SensorPacket *pkt)
{
    if (ringbuf_empty(rb)) {
        return false;
    }
    /* DD_008 step 4: observe the producer's payload before consuming it. */
    atomic_thread_fence(memory_order_acquire);
    *pkt = rb->storage[rb->tail & rb->mask];
    rb->tail++;
    return true;
}
