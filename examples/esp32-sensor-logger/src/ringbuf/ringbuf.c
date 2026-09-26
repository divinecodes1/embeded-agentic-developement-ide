/**
 * @file ringbuf.c
 * @brief Lock-free SPSC ring buffer implementation.
 *
 * @implements DD_RINGBUF
 */
#include "ringbuf.h"
#include <stddef.h>

static bool is_power_of_two(size_t n)
{
    return (n > 0U) && ((n & (n - 1U)) == 0U);
}

int ringbuf_init(RingBuf *rb, uint8_t *storage, size_t capacity)
{
    if (!is_power_of_two(capacity)) {
        return -1;
    }
    rb->storage  = storage;
    rb->capacity = capacity;
    rb->mask     = capacity - 1U;
    rb->head     = 0U;
    rb->tail     = 0U;
    return 0;
}

size_t ringbuf_available(const RingBuf *rb)
{
    return rb->head - rb->tail;
}

bool ringbuf_empty(const RingBuf *rb)
{
    return rb->head == rb->tail;
}

bool ringbuf_full(const RingBuf *rb)
{
    return (rb->head - rb->tail) >= rb->capacity;
}

size_t ringbuf_write(RingBuf *rb, const uint8_t *data, size_t len)
{
    size_t free_space = rb->capacity - (rb->head - rb->tail);
    size_t to_write   = (len < free_space) ? len : free_space;

    for (size_t i = 0U; i < to_write; i++) {
        rb->storage[rb->head & rb->mask] = data[i];
        rb->head++;
    }
    return to_write;
}

size_t ringbuf_read(RingBuf *rb, uint8_t *buf, size_t len)
{
    size_t available = rb->head - rb->tail;
    size_t to_read   = (len < available) ? len : available;

    for (size_t i = 0U; i < to_read; i++) {
        buf[i] = rb->storage[rb->tail & rb->mask];
        rb->tail++;
    }
    return to_read;
}
