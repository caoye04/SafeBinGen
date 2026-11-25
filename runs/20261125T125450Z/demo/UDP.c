#include "UDP.h"
int sbg_parse_UDP(const uint8_t *buf, size_t len, sbg_pkt_UDP *out, size_t *consumed) {
    sbg_pkt_UDP p = {0};
    size_t pos = 0;
    if ((!buf && len) || !out || !consumed) return SBG_ARGUMENT;
    if (len - pos < 2) return SBG_TRUNCATED;
    p.f_src_port = (uint16_t)(((uint64_t)buf[pos + 1] << 0) | ((uint64_t)buf[pos + 0] << 8));
    pos += 2;
    if (len - pos < 2) return SBG_TRUNCATED;
    p.f_dst_port = (uint16_t)(((uint64_t)buf[pos + 1] << 0) | ((uint64_t)buf[pos + 0] << 8));
    pos += 2;
    if (len - pos < 2) return SBG_TRUNCATED;
    p.f_length = (uint16_t)(((uint64_t)buf[pos + 1] << 0) | ((uint64_t)buf[pos + 0] << 8));
    pos += 2;
    if (!(((uint64_t)p.f_length) >= UINT64_C(8))) return SBG_CONSTRAINT;
    if (len - pos < 2) return SBG_TRUNCATED;
    p.f_checksum = (uint16_t)(((uint64_t)buf[pos + 1] << 0) | ((uint64_t)buf[pos + 0] << 8));
    pos += 2;
    { uint64_t n = (((uint64_t)p.f_length) - UINT64_C(8));
      if (n > len - pos) return SBG_TRUNCATED;
      p.f_payload.len = (size_t)n; p.f_payload.ptr = n ? buf + pos : NULL;
      pos += (size_t)n; }
    *consumed = pos; *out = p; return SBG_OK;
}
