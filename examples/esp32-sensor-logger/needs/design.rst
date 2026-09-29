Software Detailed Design
========================

.. contents:: Table of Contents
   :local:

This file contains DD_ (Detailed Design) items for the ESP32 sensor-logger.
Each item maps to a C function or module and carries a ``refines`` link to
its parent SWA_ element.

Packet Module
-------------

.. sw_design:: DD_001 packet_crc16
   :status: approved
   :refines: SWA_004

   **Function:** ``uint16_t packet_crc16(const uint8_t *data, size_t len)``

   **Algorithm:** CRC-16/CCITT-FALSE
   - Polynomial: 0x1021 (x^16 + x^12 + x^5 + 1)
   - Initial value: 0xFFFF
   - Input reflection: false
   - Output reflection: false
   - XOR output: 0x0000

   **Preconditions:** ``data != NULL``, ``len > 0``

   **Postconditions:** Returns 16-bit CRC. Known-vector: ``crc16("123456789") == 0x29B1``

   **Complexity:** O(n) where n = len

   **@implements DD_001**

.. sw_design:: DD_002 packet_serialise
   :status: approved
   :refines: SWA_004

   **Function:** ``bool packet_serialise(const SensorPacket *pkt, uint8_t *buf, size_t buf_len)``

   **Algorithm:**
   1. Check ``buf_len >= PACKET_WIRE_SIZE``.
   2. Write magic (1 byte), version (1 byte), timestamp (4 bytes LE), IMU fields
      (6 × int16 LE), battery (2 bytes LE), encoder (4 bytes LE).
   3. Compute CRC-16 over bytes [0, PACKET_WIRE_SIZE-3].
   4. Write CRC big-endian into bytes [PACKET_WIRE_SIZE-2, PACKET_WIRE_SIZE-1].

   **Postconditions:** Returns true on success; ``buf`` contains the full wire frame.

   **@implements DD_002**

.. sw_design:: DD_003 packet_deserialise
   :status: approved
   :refines: SWA_004

   **Function:** ``bool packet_deserialise(const uint8_t *buf, size_t buf_len, SensorPacket *pkt)``

   **Algorithm:**
   1. Check ``buf_len >= PACKET_WIRE_SIZE``.
   2. Verify CRC-16 over bytes [0, PACKET_WIRE_SIZE-3] matches bytes [-2:].
   3. Unpack all fields (inverse of serialise).

   **Postconditions:** Returns false on CRC mismatch or bad length.

   **@implements DD_003**

Validation Module
-----------------

.. sw_design:: DD_004 validation_check_packet
   :status: approved
   :refines: SWA_005

   **Function:** ``ValidationResult validation_check_packet(const SensorPacket *pkt)``

   **Algorithm:**
   1. Check ``pkt->magic == PACKET_MAGIC`` (0xA5) → ``VAL_ERR_MAGIC`` on failure.
   2. Check ``pkt->version == PACKET_VERSION`` (0x01) → ``VAL_ERR_VERSION``.
   3. For each accel axis: ``|value| <= 16384`` → ``VAL_ERR_ACCEL_RANGE``.
   4. For each gyro axis: ``|value| <= 32767`` → ``VAL_ERR_GYRO_RANGE``.
   5. Check battery: ``3000 <= pkt->battery_mv <= 4200`` → ``VAL_ERR_BATTERY``.

   **Postconditions:** Returns ``VAL_OK`` (0) if all checks pass.

   **@implements DD_004**

.. sw_design:: DD_005 validation_check_battery_mv
   :status: approved
   :refines: SWA_003, SWA_005

   **Function:** ``bool validation_check_battery_mv(uint16_t mv)``

   **Algorithm:** Returns ``mv >= BATTERY_MV_MIN && mv <= BATTERY_MV_MAX``
   where MIN=3000, MAX=4200.

   **@implements DD_005**

Ring Buffer Module
------------------

.. sw_design:: DD_006 ringbuf_init
   :status: approved
   :refines: SWA_006

   **Function:** ``bool ringbuf_init(RingBuf *rb, SensorPacket *storage, size_t capacity)``

   **Algorithm:**
   1. Verify ``capacity`` is a power of two (``capacity && !(capacity & (capacity-1))``).
   2. Set ``rb->storage = storage``, ``rb->capacity = capacity``,
      ``rb->mask = capacity - 1``.
   3. Set ``rb->head = rb->tail = 0``.

   **Postconditions:** Returns false if capacity is not power-of-two or storage is NULL.

   **@implements DD_006**

.. sw_design:: DD_007 ringbuf_write
   :status: approved
   :refines: SWA_006

   **Function:** ``bool ringbuf_write(RingBuf *rb, const SensorPacket *pkt)``

   **Algorithm:** SPSC lock-free write.
   1. Load ``tail`` (producer-owned).
   2. Compute ``next = (tail + 1) & mask``.
   3. If ``next == head`` (consumer-owned, volatile read): buffer full → return false.
   4. Copy ``*pkt`` into ``storage[tail & mask]``.
   5. Memory barrier (``__DMB()`` on Cortex-M, ``atomic_thread_fence`` on host).
   6. Store ``tail = next``.

   **Postconditions:** Returns true if pkt was enqueued; false if full (no overwrite).

   **@implements DD_007**

.. sw_design:: DD_008 ringbuf_read
   :status: approved
   :refines: SWA_006

   **Function:** ``bool ringbuf_read(RingBuf *rb, SensorPacket *pkt)``

   **Algorithm:** SPSC lock-free read.
   1. Load ``head`` (consumer-owned).
   2. If ``head == tail`` (volatile read): buffer empty → return false.
   3. Copy ``storage[head & mask]`` into ``*pkt``.
   4. Memory barrier.
   5. Store ``head = (head + 1) & mask``.

   **Postconditions:** Returns true if pkt was dequeued; false if empty.

   **@implements DD_008**

IMU Acquisition Module
----------------------

.. sw_design:: DD_009 sensor_acquisition_task
   :status: proposed
   :refines: SWA_001, SWA_002

   **Function:** ``void sensor_acquisition_task(void *pvParams)``

   **Algorithm:**
   1. Initialise HAL (``hal_imu_init()``, ``hal_encoder_init()``).
   2. Loop forever:
      a. Block on FreeRTOS tick timer for 10 ms.
      b. Call ``hal_imu_read(&imu)`` and ``hal_encoder_read(&enc)``.
      c. Assemble ``SensorPacket``: fill magic, version, timestamp, IMU, encoder.
      d. Call ``validation_check_packet()``; if fails, increment error counter and skip.
      e. Call ``packet_serialise()``; call ``ringbuf_write()``.
      f. If ring buffer full: increment overflow counter, discard frame.

   **@implements DD_009**

UART Transport Module
---------------------

.. sw_design:: DD_010 uart_transport_task
   :status: proposed
   :refines: SWA_007

   **Function:** ``void uart_transport_task(void *pvParams)``

   **Algorithm:**
   1. Configure ESP-IDF UART0 driver (921600 baud, 8N1, no flow-control).
   2. Loop forever:
      a. Call ``ringbuf_read(&g_ring, &pkt)``; if empty, block for 1 ms and retry.
      b. Call ``packet_serialise(&pkt, wire, PACKET_WIRE_SIZE)``.
      c. Call ``uart_write_bytes(UART_PORT, wire, PACKET_WIRE_SIZE)``.

   **Postconditions:** Each wire frame is exactly ``PACKET_WIRE_SIZE`` bytes.
   The host framer can resynchronise on ``PACKET_MAGIC`` (0xA5) after a loss.

   **@implements DD_010**
