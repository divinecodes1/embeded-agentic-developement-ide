.. _shuc:

Stakeholder Use Cases
=====================

.. stakeholder_use_case:: SHUC_001 Log sensor data continuously during vehicle operation
   :id: SHUC_001
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0

   As a test engineer, I want the ESP32 board to continuously capture IMU,
   encoder and battery data at a fixed rate and transmit it to a connected
   Linux laptop so that I can reconstruct the vehicle state during a test run.

.. stakeholder_use_case:: SHUC_002 Validate sensor data before transmission
   :id: SHUC_002
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0

   As a data analyst, I want the firmware to reject out-of-range sensor
   readings before they are transmitted so that the logged dataset does not
   contain artefacts caused by sensor faults.

.. stakeholder_use_case:: SHUC_003 Detect and report battery under-voltage
   :id: SHUC_003
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0

   As a field technician, I want the device to alert the host when the battery
   drops below safe operating voltage so that data loss due to sudden power-off
   can be avoided.

.. stakeholder_use_case:: SHUC_004 Provide reliable packet framing over UART
   :id: SHUC_004
   :status: approved
   :author: human
   :reviewer: parth
   :version: 1.0

   As a software developer on the Linux host side, I want each data
   transmission to be a self-contained framed packet with a checksum so that
   the host parser can detect and discard corrupted packets without losing
   synchronisation.
