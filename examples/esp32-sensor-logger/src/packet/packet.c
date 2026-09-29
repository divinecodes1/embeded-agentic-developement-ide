/**
 * @file packet.c
 * @brief Sensor data packet serialisation and CRC-16 implementation.
 *
 * @implements DD_001, DD_002, DD_003
 */
#include "packet.h"
#include <string.h>

/* ── CRC-16/CCITT-FALSE ────────────────────────────────────────────────────
 * Poly 0x1021, init 0xFFFF, no reflect, no final XOR.
 * Known vector: "123456789" (9 bytes) -> 0x29B1.
 */
uint16_t packet_crc16(const uint8_t *data, size_t len)
{
    uint16_t crc = 0xFFFFU;
    if (data == NULL) {
        return crc;
    }
    for (size_t i = 0U; i < len; i++) {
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
 * Wire format (little-endian, PACKET_WIRE_SIZE bytes):
 *  [0]     magic
 *  [1]     version
 *  [2:3]   sequence
 *  [4:7]   timestamp
 *  [8:9]   accel_x
 *  [10:11] accel_y
 *  [12:13] accel_z
 *  [14:15] gyro_x
 *  [16:17] gyro_y
 *  [18:19] gyro_z
 *  [20:23] encoder
 *  [24:25] battery_mv
 *  [26:27] crc16 (over bytes [0..25])
 */
bool packet_serialise(const SensorPacket *pkt, uint8_t *buf, size_t buf_len)
{
    if (buf_len < PACKET_WIRE_SIZE) {
        return false;
    }

    buf[0] = pkt->magic;
    buf[1] = pkt->version;
    buf[2] = (uint8_t)(pkt->sequence & 0xFFU);
    buf[3] = (uint8_t)((pkt->sequence >> 8U) & 0xFFU);

    buf[4] = (uint8_t)(pkt->timestamp & 0xFFU);
    buf[5] = (uint8_t)((pkt->timestamp >> 8U)  & 0xFFU);
    buf[6] = (uint8_t)((pkt->timestamp >> 16U) & 0xFFU);
    buf[7] = (uint8_t)((pkt->timestamp >> 24U) & 0xFFU);

    buf[8]  = (uint8_t)((uint16_t)pkt->accel_x & 0xFFU);
    buf[9]  = (uint8_t)(((uint16_t)pkt->accel_x >> 8U) & 0xFFU);
    buf[10] = (uint8_t)((uint16_t)pkt->accel_y & 0xFFU);
    buf[11] = (uint8_t)(((uint16_t)pkt->accel_y >> 8U) & 0xFFU);
    buf[12] = (uint8_t)((uint16_t)pkt->accel_z & 0xFFU);
    buf[13] = (uint8_t)(((uint16_t)pkt->accel_z >> 8U) & 0xFFU);

    buf[14] = (uint8_t)((uint16_t)pkt->gyro_x & 0xFFU);
    buf[15] = (uint8_t)(((uint16_t)pkt->gyro_x >> 8U) & 0xFFU);
    buf[16] = (uint8_t)((uint16_t)pkt->gyro_y & 0xFFU);
    buf[17] = (uint8_t)(((uint16_t)pkt->gyro_y >> 8U) & 0xFFU);
    buf[18] = (uint8_t)((uint16_t)pkt->gyro_z & 0xFFU);
    buf[19] = (uint8_t)(((uint16_t)pkt->gyro_z >> 8U) & 0xFFU);

    buf[20] = (uint8_t)((uint32_t)pkt->encoder & 0xFFU);
    buf[21] = (uint8_t)(((uint32_t)pkt->encoder >> 8U)  & 0xFFU);
    buf[22] = (uint8_t)(((uint32_t)pkt->encoder >> 16U) & 0xFFU);
    buf[23] = (uint8_t)(((uint32_t)pkt->encoder >> 24U) & 0xFFU);

    buf[24] = (uint8_t)(pkt->battery_mv & 0xFFU);
    buf[25] = (uint8_t)((pkt->battery_mv >> 8U) & 0xFFU);

    uint16_t crc = packet_crc16(buf, 26U);
    buf[26] = (uint8_t)(crc & 0xFFU);
    buf[27] = (uint8_t)((crc >> 8U) & 0xFFU);

    return true;
}

bool packet_deserialise(const uint8_t *buf, size_t buf_len, SensorPacket *pkt)
{
    if (buf_len < PACKET_WIRE_SIZE) {
        return false;
    }

    /* Verify CRC before touching any fields */
    uint16_t expected = packet_crc16(buf, 26U);
    uint16_t received = (uint16_t)((uint16_t)buf[26] | ((uint16_t)buf[27] << 8U));
    if (expected != received) {
        return false;
    }

    pkt->magic    = buf[0];
    pkt->version  = buf[1];
    pkt->sequence = (uint16_t)((uint16_t)buf[2] | ((uint16_t)buf[3] << 8U));

    pkt->timestamp = (uint32_t)(
        (uint32_t)buf[4] |
        ((uint32_t)buf[5] << 8U) |
        ((uint32_t)buf[6] << 16U) |
        ((uint32_t)buf[7] << 24U)
    );

    pkt->accel_x = (int16_t)((uint16_t)buf[8]  | ((uint16_t)buf[9]  << 8U));
    pkt->accel_y = (int16_t)((uint16_t)buf[10] | ((uint16_t)buf[11] << 8U));
    pkt->accel_z = (int16_t)((uint16_t)buf[12] | ((uint16_t)buf[13] << 8U));
    pkt->gyro_x  = (int16_t)((uint16_t)buf[14] | ((uint16_t)buf[15] << 8U));
    pkt->gyro_y  = (int16_t)((uint16_t)buf[16] | ((uint16_t)buf[17] << 8U));
    pkt->gyro_z  = (int16_t)((uint16_t)buf[18] | ((uint16_t)buf[19] << 8U));

    pkt->encoder = (int32_t)(
        (uint32_t)buf[20] |
        ((uint32_t)buf[21] << 8U)  |
        ((uint32_t)buf[22] << 16U) |
        ((uint32_t)buf[23] << 24U)
    );

    pkt->battery_mv = (uint16_t)((uint16_t)buf[24] | ((uint16_t)buf[25] << 8U));
    pkt->crc16      = received;

    return true;
}
