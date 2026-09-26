/**
 * @file packet.c
 * @brief Sensor data packet serialisation and CRC-16 implementation.
 *
 * @implements DD_PACKET
 */
#include "packet.h"
#include <string.h>

/* ── CRC-16/CCITT-FALSE ────────────────────────────────────────────────────
 * Poly 0x1021, init 0xFFFF, no reflect, no final XOR.
 * This matches the CRC used by the Linux-side diagnostics service.
 */
uint16_t packet_crc16(const uint8_t *data, uint32_t len)
{
    uint16_t crc = 0xFFFFU;

    for (uint32_t i = 0U; i < len; i++) {
        crc ^= ((uint16_t)data[i] << 8U);
        for (uint8_t bit = 0U; bit < 8U; bit++) {
            if ((crc & 0x8000U) != 0U) {
                crc = (uint16_t)((crc << 1U) ^ 0x1021U);
            } else {
                crc = (uint16_t)(crc << 1U);
            }
        }
    }
    return crc;
}

/* ── Serialisation ─────────────────────────────────────────────────────────
 * Wire format (little-endian, 24 bytes total):
 *  Offset  Len  Field
 *   0       1   magic
 *   1       1   version
 *   2       2   sequence
 *   4       2   imu.accel_x
 *   6       2   imu.accel_y
 *   8       2   imu.accel_z
 *  10       2   imu.gyro_x
 *  12       2   imu.gyro_y
 *  14       2   imu.gyro_z
 *  16       4   encoder
 *  20       2   battery_mv
 *  22       2   crc16 (over bytes 0..21)
 */
void packet_serialise(const SensorPacket *pkt, uint8_t *buf)
{
    buf[0] = pkt->magic;
    buf[1] = pkt->version;
    buf[2] = (uint8_t)(pkt->sequence & 0xFFU);
    buf[3] = (uint8_t)((pkt->sequence >> 8U) & 0xFFU);

    buf[4]  = (uint8_t)((uint16_t)pkt->imu.accel_x & 0xFFU);
    buf[5]  = (uint8_t)(((uint16_t)pkt->imu.accel_x >> 8U) & 0xFFU);
    buf[6]  = (uint8_t)((uint16_t)pkt->imu.accel_y & 0xFFU);
    buf[7]  = (uint8_t)(((uint16_t)pkt->imu.accel_y >> 8U) & 0xFFU);
    buf[8]  = (uint8_t)((uint16_t)pkt->imu.accel_z & 0xFFU);
    buf[9]  = (uint8_t)(((uint16_t)pkt->imu.accel_z >> 8U) & 0xFFU);
    buf[10] = (uint8_t)((uint16_t)pkt->imu.gyro_x & 0xFFU);
    buf[11] = (uint8_t)(((uint16_t)pkt->imu.gyro_x >> 8U) & 0xFFU);
    buf[12] = (uint8_t)((uint16_t)pkt->imu.gyro_y & 0xFFU);
    buf[13] = (uint8_t)(((uint16_t)pkt->imu.gyro_y >> 8U) & 0xFFU);
    buf[14] = (uint8_t)((uint16_t)pkt->imu.gyro_z & 0xFFU);
    buf[15] = (uint8_t)(((uint16_t)pkt->imu.gyro_z >> 8U) & 0xFFU);

    buf[16] = (uint8_t)((uint32_t)pkt->encoder & 0xFFU);
    buf[17] = (uint8_t)(((uint32_t)pkt->encoder >> 8U) & 0xFFU);
    buf[18] = (uint8_t)(((uint32_t)pkt->encoder >> 16U) & 0xFFU);
    buf[19] = (uint8_t)(((uint32_t)pkt->encoder >> 24U) & 0xFFU);

    buf[20] = (uint8_t)(pkt->battery_mv & 0xFFU);
    buf[21] = (uint8_t)((pkt->battery_mv >> 8U) & 0xFFU);

    uint16_t crc = packet_crc16(buf, 22U);
    buf[22] = (uint8_t)(crc & 0xFFU);
    buf[23] = (uint8_t)((crc >> 8U) & 0xFFU);
}

bool packet_deserialise(const uint8_t *buf, SensorPacket *pkt)
{
    /* Verify CRC before touching any fields */
    uint16_t expected_crc = packet_crc16(buf, 22U);
    uint16_t received_crc = (uint16_t)(buf[22] | ((uint16_t)buf[23] << 8U));
    if (expected_crc != received_crc) {
        return false;
    }

    pkt->magic    = buf[0];
    pkt->version  = buf[1];
    pkt->sequence = (uint16_t)(buf[2] | ((uint16_t)buf[3] << 8U));

    pkt->imu.accel_x = (int16_t)(buf[4]  | ((uint16_t)buf[5]  << 8U));
    pkt->imu.accel_y = (int16_t)(buf[6]  | ((uint16_t)buf[7]  << 8U));
    pkt->imu.accel_z = (int16_t)(buf[8]  | ((uint16_t)buf[9]  << 8U));
    pkt->imu.gyro_x  = (int16_t)(buf[10] | ((uint16_t)buf[11] << 8U));
    pkt->imu.gyro_y  = (int16_t)(buf[12] | ((uint16_t)buf[13] << 8U));
    pkt->imu.gyro_z  = (int16_t)(buf[14] | ((uint16_t)buf[15] << 8U));

    pkt->encoder = (int32_t)(
        (uint32_t)buf[16] |
        ((uint32_t)buf[17] << 8U) |
        ((uint32_t)buf[18] << 16U) |
        ((uint32_t)buf[19] << 24U)
    );

    pkt->battery_mv = (uint16_t)(buf[20] | ((uint16_t)buf[21] << 8U));
    pkt->crc16      = received_crc;

    return true;
}
