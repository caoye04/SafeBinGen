#ifndef SBG_HEADER_UDP_INCLUDED
#define SBG_HEADER_UDP_INCLUDED
#include <stddef.h>
#include <stdint.h>
#ifndef SBG_STATUS_DEFINED
#define SBG_STATUS_DEFINED
enum { SBG_OK, SBG_TRUNCATED, SBG_CONSTRAINT, SBG_ARGUMENT };
#endif
typedef struct {
    uint16_t f_src_port;
    uint16_t f_dst_port;
    uint16_t f_length;
    uint16_t f_checksum;
    struct { const uint8_t *ptr; size_t len; } f_payload;
} sbg_pkt_UDP;
int sbg_parse_UDP(const uint8_t *buf, size_t len, sbg_pkt_UDP *out, size_t *consumed);
#endif
