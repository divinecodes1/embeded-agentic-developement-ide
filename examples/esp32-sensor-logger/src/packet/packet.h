/**
 * @file packet.h
 * @brief Sensor data packet definition and serialisation.
 *
 * A validated packet bundles one IMU sample, one encoder count and one
 * battery reading with a CRC-16 checksum. The packet is the primary
 * data unit exchanged between the ESP32 firmware and the Linux-side
 * diagnostics service.
 *
 * @implements DD_PACKET
 */
#ifndef PACKET_H
#define PACKET_H

#include <stdint.h>
#include <stdbool.h>
#include "hal_imu.h"

/** Packet magic byte identifying the start of a frame. */
#define PACKET_MAGIC  0xA5U

/** Protocol version — incremented on breaking changes. */
#define PACKET_VERSION 1U

/** Total serialised packet size in bytes. */
#define PACKET_SIZE_BYTES 24U

/**
 * @brief Sensor data packet (host-endian, in memory).
 */
typedef struct {
    uint8_t      magic;        /**< Always PACKET_MAGIC */
    uint8_t      version;      /**< PACKET_VERSION */
    uint16_t     sequence;     /**< Rolling sequence number (wraps at 0xFFFF) */
    HalImuSample imu;          /**< Raw IMU sample */
    int32_t      encoder;      /**< Encoder count */
    uint16_t     battery_mv;   /**< Battery voltage in mV */
    uint16_t     crc16;        /**< CRC-16/CCITT-FALSE over bytes [0..21] */
} SensorPacket;

/**
 * @brief Serialise a packet to a byte buffer (little-endian on wire).
 * @param[in]  pkt  Source packet.
 * @param[out] buf  Output buffer, must be at least PACKET_SIZE_BYTES bytes.
 */
void packet_serialise(const SensorPacket *pkt, uint8_t *buf);

/**
 * @brief Deserialise a byte buffer into a packet struct.
 * @param[in]  buf  Input buffer of at least PACKET_SIZE_BYTES bytes.
 * @param[out] pkt  Destination packet.
 * @return true if CRC is valid, false otherwise.
 */
bool packet_deserialise(const uint8_t *buf, SensorPacket *pkt);

/**
 * @brief Compute CRC-16/CCITT-FALSE over a byte range.
 * @param[in] data  Pointer to data.
 * @param[in] len   Number of bytes.
 * @return CRC-16 value.
 */
uint16_t packet_crc16(const uint8_t *data, uint32_t len);

#endif /* PACKET_H */
