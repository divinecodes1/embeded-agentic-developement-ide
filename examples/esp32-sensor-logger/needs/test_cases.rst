Test Cases
==========

.. contents:: Table of Contents
   :local:

Unit Test Cases (SWE.4)
-----------------------

.. test_case:: TC_001 CRC-16 known vector
   :status: approved
   :verified_by: DD_001
   :satisfies: SWRQ_006

   Verify ``packet_crc16("123456789", 9) == 0x29B1``.
   Failure indicates a polynomial or initialisation constant error.

.. test_case:: TC_002 Packet round-trip
   :status: approved
   :verified_by: DD_002, DD_003
   :satisfies: SWRQ_005, SWRQ_006

   Serialise a known ``SensorPacket`` then deserialise it.
   All fields must match. CRC must be valid.

.. test_case:: TC_003 Corrupt CRC rejected
   :status: approved
   :verified_by: DD_003
   :satisfies: SWRQ_006

   Flip one bit in the serialised payload. ``packet_deserialise()`` must return false.

.. test_case:: TC_004 Battery boundary — minimum valid
   :status: approved
   :verified_by: DD_005
   :satisfies: SWRQ_004

   ``validation_check_battery_mv(3000)`` must return true.

.. test_case:: TC_005 Battery boundary — below minimum
   :status: approved
   :verified_by: DD_005
   :satisfies: SWRQ_004

   ``validation_check_battery_mv(2999)`` must return false.

.. test_case:: TC_006 Battery boundary — maximum valid
   :status: approved
   :verified_by: DD_005
   :satisfies: SWRQ_004

   ``validation_check_battery_mv(4200)`` must return true.

.. test_case:: TC_007 Battery boundary — above maximum
   :status: approved
   :verified_by: DD_005
   :satisfies: SWRQ_004

   ``validation_check_battery_mv(4201)`` must return false.

.. test_case:: TC_008 IMU out-of-range rejection
   :status: approved
   :verified_by: DD_004
   :satisfies: SWRQ_002

   Packet with ``accel_x = 16385`` must fail ``validation_check_packet()``.

.. test_case:: TC_009 Ring buffer init — non-power-of-two rejected
   :status: approved
   :verified_by: DD_006
   :satisfies: SWRQ_008

   ``ringbuf_init(&rb, storage, 3)`` must return false.

.. test_case:: TC_010 Ring buffer write-read round-trip
   :status: approved
   :verified_by: DD_007, DD_008
   :satisfies: SWRQ_008

   Write one packet, read it back; fields must match.

.. test_case:: TC_011 Ring buffer full — no overwrite
   :status: approved
   :verified_by: DD_007
   :satisfies: SWRQ_008

   Fill buffer to capacity; next write must return false without corrupting existing data.

.. test_case:: TC_012 Ring buffer wrap-around
   :status: approved
   :verified_by: DD_007, DD_008
   :satisfies: SWRQ_008

   Write capacity-1 items, read all, then write capacity-1 more. Verify wrap-around
   produces correct sequence.

Integration Test Cases (SWE.5)
-------------------------------

.. test_case:: TC_013 Nominal acquisition pipeline
   :status: proposed
   :verified_by: DD_009
   :satisfies: SWRQ_001, SWRQ_005

   With HAL stubs returning fixed sensor data at 100 Hz, verify that packets
   arrive in the ring buffer with correct content and non-degrading throughput.

.. test_case:: TC_014 Fault injection — invalid IMU data discarded
   :status: proposed
   :verified_by: DD_009
   :satisfies: SWRQ_002

   Configure IMU stub to return out-of-range values for 10 consecutive frames.
   Verify that all 10 are discarded and counted in the error counter; no invalid
   packets enter the ring buffer.

.. test_case:: TC_015 Ring buffer overflow recovery
   :status: proposed
   :verified_by: DD_009
   :satisfies: SWRQ_008

   Stall the consumer for 2× buffer capacity. Verify overflow counter increments
   and ring buffer state remains consistent after consumer resumes.
