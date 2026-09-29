/**
 * @file packet.h
 * @brief Sensor data packet definition and serialisation.
 *
 * A validated packet bundles one IMU sample, one encoder count and one
 * battery reading with a CRC-16 checksum. The packet is the primary
 * data unit exchanged between the ESP32 firmware and the Linux-side
 * diagnostics service.
 *
 * @implements DD_001, DD_002, DD_003
 */
#ifndef PACKET_H
#define PACKET_H

#include <stdint.h>
#include <stdbool.h>
#include <stddef.h>

/** Packet magic byte identifying the start of a frame. */
#define PACKET_MAGIC    0xA5U

/** Protocol version — incremented on breaking changes. */
#define PACKET_VERSION  0x01U

/**
 * Total serialised wire size in bytes.
 *
 * Wire layout (little-endian):
 *  Offset  Len  Field
 *   0       1   magic
 *   1       1   version
 *   2       2   sequence
 *   4       4   timestamp (ms since boot)
 *   8       2   accel_x
 *  10       2   accel_y
 *  12       2   accel_z
 *  14       2   gyro_x
 *  16       2   gyro_y
 *  18       2   gyro_z
 *  20       4   encoder
 *  24       2   battery_mv
 *  26       2   crc16 (over bytes [0..25])
 */
#define PACKET_WIRE_SIZE 28U

/**
 * @brief Sensor data packet (host-endian, in memory).
 *
 * Fields are flat (no nested structs) so callers can initialise with
 * designated initialisers and copy struct values efficiently.
 */
typedef struct {
    uint8_t  magic;        /**< Always PACKET_MAGIC */
    uint8_t  version;      /**< PACKET_VERSION */
    uint16_t sequence;     /**< Rolling sequence number (wraps at 0xFFFF) */
    uint32_t timestamp;    /**< Milliseconds since boot */
    int16_t  accel_x;      /**< Accelerometer X axis (raw ADC) */
    int16_t  accel_y;      /**< Accelerometer Y axis (raw ADC) */
    int16_t  accel_z;      /**< Accelerometer Z axis (raw ADC) */
    int16_t  gyro_x;       /**< Gyroscope X axis (raw ADC) */
    int16_t  gyro_y;       /**< Gyroscope Y axis (raw ADC) */
    int16_t  gyro_z;       /**< Gyroscope Z axis (raw ADC) */
    int32_t  encoder;      /**< Encoder count */
    uint16_t battery_mv;   /**< Battery voltage in mV */
    uint16_t crc16;        /**< CRC-16/CCITT-FALSE over bytes [0..25] */
} SensorPacket;

/**
 * @brief Serialise a packet to a byte buffer (little-endian on wire).
 *
 * @param[in]  pkt      Source packet.
 * @param[out] buf      Output buffer.
 * @param[in]  buf_len  Must be >= PACKET_WIRE_SIZE.
 * @return true on success, false if buf_len < PACKET_WIRE_SIZE.
 */
bool packet_serialise(const SensorPacket *pkt, uint8_t *buf, size_t buf_len);

/**
 * @brief Deserialise a byte buffer into a packet struct.
 *
 * @param[in]  buf      Input buffer.
 * @param[in]  buf_len  Must be >= PACKET_WIRE_SIZE.
 * @param[out] pkt      Destination packet.
 * @return true if buf_len is sufficient and CRC is valid, false otherwise.
 */
bool packet_deserialise(const uint8_t *buf, size_t buf_len, SensorPacket *pkt);

/**
 * @brief Compute CRC-16/CCITT-FALSE over a byte range.
 *
 * Algorithm: poly 0x1021, init 0xFFFF, no reflect, no final XOR.
 * Known vector: "123456789" -> 0x29B1.
 *
 * @param[in] data  Pointer to data (may be NULL if len == 0).
 * @param[in] len   Number of bytes.
 * @return CRC-16 value.
 */
uint16_t packet_crc16(const uint8_t *data, size_t len);

#endif /* PACKET_H */
