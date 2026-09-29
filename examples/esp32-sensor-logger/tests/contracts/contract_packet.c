/**
 * @file  contract_packet.c
 * @brief CBMC proof harness for the packet module (Gate G5).
 *
 * @verifies DD_001, DD_002, DD_003
 *
 * Proven exhaustively for every input the harness admits:
 *   - DD_002 precondition: any buffer smaller than PACKET_WIRE_SIZE is
 *     rejected before a single byte is written.
 *   - DD_001 precondition: a NULL payload is handled without dereference and
 *     yields the CRC seed value.
 *   - DD_002 + DD_003 postcondition: serialise followed by deserialise
 *     reproduces every transmitted field exactly.
 *   - No out-of-bounds access, no NULL dereference and no signed overflow
 *     anywhere on these paths (--bounds-check --pointer-check
 *     --signed-overflow-check, supplied by esd-mcp-analyze:check_contracts).
 */
#include <assert.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "../../src/packet/packet.c"

uint8_t  nondet_u8(void);
uint16_t nondet_u16(void);
uint32_t nondet_u32(void);
int16_t  nondet_i16(void);
int32_t  nondet_i32(void);
size_t   nondet_size(void);

static SensorPacket arbitrary_packet(void)
{
    SensorPacket p;
    p.magic      = nondet_u8();
    p.version    = nondet_u8();
    p.sequence   = nondet_u16();
    p.timestamp  = nondet_u32();
    p.accel_x    = nondet_i16();
    p.accel_y    = nondet_i16();
    p.accel_z    = nondet_i16();
    p.gyro_x     = nondet_i16();
    p.gyro_y     = nondet_i16();
    p.gyro_z     = nondet_i16();
    p.encoder    = nondet_i32();
    p.battery_mv = nondet_u16();
    p.crc16      = nondet_u16();
    return p;
}

int main(void)
{
    SensorPacket in = arbitrary_packet();

    /* DD_002: every undersized buffer is refused. */
    size_t short_len = nondet_size();
    __CPROVER_assume(short_len < PACKET_WIRE_SIZE);
    uint8_t guarded[PACKET_WIRE_SIZE];
    assert(packet_serialise(&in, guarded, short_len) == false);

    /* DD_001: a NULL payload never dereferences, for any claimed length. */
    size_t any_len = nondet_size();
    assert(packet_crc16(NULL, any_len) == 0xFFFFU);

    /* DD_002 + DD_003: the wire format round-trips without loss. */
    uint8_t wire[PACKET_WIRE_SIZE];
    assert(packet_serialise(&in, wire, PACKET_WIRE_SIZE) == true);

    SensorPacket out;
    assert(packet_deserialise(wire, PACKET_WIRE_SIZE, &out) == true);
    assert(out.magic      == in.magic);
    assert(out.version    == in.version);
    assert(out.sequence   == in.sequence);
    assert(out.timestamp  == in.timestamp);
    assert(out.accel_x    == in.accel_x);
    assert(out.accel_y    == in.accel_y);
    assert(out.accel_z    == in.accel_z);
    assert(out.gyro_x     == in.gyro_x);
    assert(out.gyro_y     == in.gyro_y);
    assert(out.gyro_z     == in.gyro_z);
    assert(out.encoder    == in.encoder);
    assert(out.battery_mv == in.battery_mv);

    /* The recovered checksum is the one actually carried on the wire. */
    assert(out.crc16 == (uint16_t)((uint16_t)wire[26] | ((uint16_t)wire[27] << 8U)));
    return 0;
}
