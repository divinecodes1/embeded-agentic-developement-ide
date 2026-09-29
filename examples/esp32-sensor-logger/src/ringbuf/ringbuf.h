/**
 * @file ringbuf.h
 * @brief Lock-free single-producer single-consumer ring buffer for SensorPackets.
 *
 * Stores fixed-size SensorPacket items. Capacity must be a power of two.
 * The buffer can hold at most (capacity - 1) items simultaneously.
 *
 * @implements DD_006, DD_007, DD_008
 */
#ifndef RINGBUF_H
#define RINGBUF_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>
#include "packet.h"

/** Ring buffer handle. Concrete struct so callers can allocate on the stack. */
typedef struct RingBuf {
    SensorPacket    *storage;       /**< Caller-allocated item array */
    size_t           capacity;      /**< Number of slots (power of two) */
    size_t           mask;          /**< capacity - 1 */
    volatile size_t  head;          /**< Write index (producer) */
    volatile size_t  tail;          /**< Read index (consumer) */
} RingBuf;

/**
 * @brief Initialise a ring buffer over a caller-supplied SensorPacket array.
 *
 * @param[out] rb        Ring buffer handle to initialise.
 * @param[in]  storage   Caller-allocated SensorPacket array.
 * @param[in]  capacity  Number of elements in storage (must be power of two).
 * @return true on success, false if capacity is not a power of two or is zero.
 */
bool ringbuf_init(RingBuf *rb, SensorPacket *storage, size_t capacity);

/**
 * @brief Write one SensorPacket into the ring buffer (producer side).
 *
 * @param[in,out] rb   Ring buffer.
 * @param[in]     pkt  Packet to copy into the buffer.
 * @return true if the packet was written, false if the buffer is full.
 */
bool ringbuf_write(RingBuf *rb, const SensorPacket *pkt);

/**
 * @brief Read one SensorPacket from the ring buffer (consumer side).
 *
 * @param[in,out] rb   Ring buffer.
 * @param[out]    pkt  Destination to copy the packet into.
 * @return true if a packet was read, false if the buffer is empty.
 */
bool ringbuf_read(RingBuf *rb, SensorPacket *pkt);

/** @brief Return the number of packets currently available to read. */
size_t ringbuf_available(const RingBuf *rb);

/** @brief Return true if no packets are available to read. */
bool ringbuf_empty(const RingBuf *rb);

/** @brief Return true if no more packets can be written (capacity - 1 used). */
bool ringbuf_full(const RingBuf *rb);

#endif /* RINGBUF_H */
