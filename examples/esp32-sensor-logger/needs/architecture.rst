Software Architecture
=====================

.. contents:: Table of Contents
   :local:

This file defines the SWA_ (Software Architecture) elements for the ESP32
sensor-logger reference project. Each element allocates one or more SWRQ_
requirements to a software component.

Sensor Acquisition Layer
------------------------

.. sw_architecture:: SWA_001 IMU Sensor Acquisition
   :status: approved
   :satisfies: SWRQ_001

   Acquires accelerometer and gyroscope data from the IMU via the HAL interface
   ``hal_imu_read()``. Runs at 100 Hz in a dedicated FreeRTOS task. Validates
   raw data against the limits defined in ``validation_check_packet()`` before
   forwarding to the ring buffer.

   **Interface:** ``hal_imu.h`` / ``hal_imu_stub.c`` (host-test stub)

   **Constraints:**
   - MUST call ``hal_imu_read()`` every 10 ms ± 1 ms.
   - MUST discard and count invalid frames (saturation, out-of-range).

.. sw_architecture:: SWA_002 Encoder Position Acquisition
   :status: approved
   :satisfies: SWRQ_002

   Acquires wheel encoder tick counts via ``hal_encoder_read()``. Accumulates
   ticks into a signed 32-bit odometry counter with rollover handling. Runs in
   the same acquisition task as SWA_001, sampled at 100 Hz.

   **Interface:** ``hal_encoder.h`` / ``hal_encoder_stub.c``

.. sw_architecture:: SWA_003 Battery Monitor
   :status: approved
   :satisfies: SWRQ_003, SWRQ_007

   Reads battery voltage in millivolts via ``hal_battery_read_mv()``. Checks
   the value against the range [3000 mV, 4200 mV]. When voltage drops below
   BATTERY_MV_MIN (3000 mV), signals a LOW_BATTERY condition to the transport
   layer.

   **Interface:** ``hal_battery.h`` / ``hal_battery_stub.c``

Data Packaging and Integrity
-----------------------------

.. sw_architecture:: SWA_004 Sensor Packet Serialisation
   :status: approved
   :satisfies: SWRQ_004

   Serialises the ``SensorPacket`` struct to a fixed-size 28-byte wire frame
   using ``packet_serialise()``. Computes CRC-16/CCITT-FALSE over the first 26
   bytes using ``packet_crc16()``. The receiver verifies the CRC and discards
   corrupt frames using ``packet_deserialise()``.

   **Interface:** ``packet.h``

   **CRC parameters:** Poly=0x1021, Init=0xFFFF, RefIn=false, RefOut=false, XorOut=0x0000

.. sw_architecture:: SWA_005 Data Validation
   :status: approved
   :satisfies: SWRQ_005

   Validates each ``SensorPacket`` frame before enqueue:

   - Magic number matches ``PACKET_MAGIC`` (0xA5).
   - Version matches ``PACKET_VERSION`` (0x01).
   - IMU values within ±16384 LSB (accelerometer) and ±32767 LSB (gyroscope).
   - Battery voltage in [3000, 4200] mV.

   **Interface:** ``validation.h``

Buffering and Transport
-----------------------

.. sw_architecture:: SWA_006 SPSC Ring Buffer
   :status: approved
   :satisfies: SWRQ_006

   A lock-free single-producer single-consumer ring buffer (capacity must be a
   power-of-two) holds ``SensorPacket`` frames between the acquisition task
   (producer) and the transport task (consumer). Uses volatile ``head``/``tail``
   counters with memory barrier semantics to avoid data races on Cortex-M.

   **Interface:** ``ringbuf.h``

   **Invariants:**
   - Capacity is always a power of two (enforced by ``ringbuf_init``).
   - ``ringbuf_write`` returns false (does not overwrite) when full.
   - ``ringbuf_read`` returns false when empty.

.. sw_architecture:: SWA_007 Transport Layer (UART)
   :status: proposed
   :satisfies: SWRQ_008

   Dequeues serialised packets from the ring buffer and transmits them over
   UART0 at 921600 baud, 8N1, no flow control (DD_010).

   **Interface:** ``main.c`` / ``driver/uart.h`` (ESP-IDF)
