/**
 * @file ringbuf.h
 * @brief Lock-free single-producer single-consumer ring buffer.
 *
 * @implements DD_RINGBUF
 */
#ifndef RINGBUF_H
#define RINGBUF_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/** Ring buffer handle — opaque to callers, defined in ringbuf.c */
typedef struct RingBuf RingBuf;

/**
 * @brief Initialise a ring buffer over a caller-supplied backing array.
 * @param[out] rb       Ring buffer handle to initialise.
 * @param[in]  storage  Caller-allocated byte array.
 * @param[in]  capacity Number of bytes in storage (must be power of two).
 * @return 0 on success, -1 if capacity is not a power of two.
 */
int ringbuf_init(RingBuf *rb, uint8_t *storage, size_t capacity);

/**
 * @brief Write bytes into the ring buffer (producer side).
 * @param[in,out] rb   Ring buffer.
 * @param[in]     data Bytes to write.
 * @param[in]     len  Number of bytes to write.
 * @return Number of bytes actually written (may be less than len if full).
 */
size_t ringbuf_write(RingBuf *rb, const uint8_t *data, size_t len);

/**
 * @brief Read bytes from the ring buffer (consumer side).
 * @param[in,out] rb   Ring buffer.
 * @param[out]    buf  Destination buffer.
 * @param[in]     len  Maximum bytes to read.
 * @return Number of bytes actually read.
 */
size_t ringbuf_read(RingBuf *rb, uint8_t *buf, size_t len);

/** @brief Return number of bytes available to read. */
size_t ringbuf_available(const RingBuf *rb);

/** @brief Return true if ring buffer is empty. */
bool ringbuf_empty(const RingBuf *rb);

/** @brief Return true if ring buffer is full. */
bool ringbuf_full(const RingBuf *rb);

/* Concrete struct so callers can allocate on the stack (no heap in firmware) */
struct RingBuf {
    uint8_t *storage;
    size_t   capacity;  /**< Must be power of two */
    size_t   mask;      /**< capacity - 1 */
    volatile size_t head; /**< Write index (producer) */
    volatile size_t tail; /**< Read index (consumer) */
};

#endif /* RINGBUF_H */
