.. _swrq:

Software Requirements
=====================

.. need:: Sample IMU at 100 Hz
   :id: SWRQ_001
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_001

   The firmware shall sample the IMU (accelerometer + gyroscope, 3-axis each)
   at 100 Hz ± 2 Hz using the SPI interface.

.. need:: Sample rotary encoder at 100 Hz
   :id: SWRQ_002
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_001

   The firmware shall read the rotary encoder count at 100 Hz ± 2 Hz.

.. need:: Sample battery voltage at 1 Hz
   :id: SWRQ_003
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_001, derives_from:SHUC_003

   The firmware shall sample the battery ADC channel at 1 Hz ± 100 ms.

.. need:: Pack sensor data into a validated 24-byte packet
   :id: SWRQ_004
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_001, derives_from:SHUC_004

   The firmware shall assemble each IMU sample, encoder count and battery
   reading into a 24-byte SensorPacket as defined in DD_PACKET.
   The packet shall include a CRC-16/CCITT-FALSE checksum over the first 22
   bytes.

.. need:: Validate packet fields before transmission
   :id: SWRQ_005
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_002

   The firmware shall validate each packet against the range checks defined
   in DD_VALIDATION before placing it in the transmit ring buffer.
   Invalid packets shall be discarded and a counter incremented.

.. need:: Buffer packets in a power-of-two SPSC ring buffer
   :id: SWRQ_006
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_001, derives_from:SHUC_004

   The firmware shall use a lock-free SPSC ring buffer of capacity 64 packets
   (DD_RINGBUF) between the sampling task and the UART transmit task.

.. need:: Alert host on battery under-voltage
   :id: SWRQ_007
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_003

   When battery_mv < BATTERY_MV_MIN (3000 mV), the firmware shall transmit a
   LOW_BATTERY alert packet within 500 ms of detecting the condition.

.. need:: Transmit packets over UART at 921600 baud
   :id: SWRQ_008
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0
   :links: derives_from:SHUC_004

   The firmware shall transmit SensorPackets over UART0 at 921600 baud, 8N1,
   with no flow control. Each packet is preceded by the magic byte 0xA5.
