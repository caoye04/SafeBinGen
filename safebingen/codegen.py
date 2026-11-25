"""Deterministic C99 emitter. Only a validated AST can reach emission."""
from .check import scalar_info, validate


def cexpr(e):
    op, a = e.op, e.args
    if op == 'num': return f'UINT64_C({a[0]})'
    if op == 'ref': return f'((uint64_t)p.f_{a[0]})'
    if op == 'as': return cexpr(a[0])  # checker proved it preserves value
    return f'({cexpr(a[0])} {op} {cexpr(a[1])})'


def generate(packet):
    validate(packet)
    name = packet.name
    decl, body = [], []
    needs_bits = any(f.kind == 'bits' for f in packet.fields)
    for f in packet.fields:
        dest = f'p.f_{f.name}'
        if f.kind == 'bytes':
            decl.append(f'    struct {{ const uint8_t *ptr; size_t len; }} f_{f.name};')
            body += [f'    {{ uint64_t n = {cexpr(f.arg)};',
                     '      if (n > len - pos) return SBG_TRUNCATED;',
                     f'      {dest}.len = (size_t)n; {dest}.ptr = n ? buf + pos : NULL;',
                     '      pos += (size_t)n; }']
        elif f.kind == 'bits':
            decl.append(f'    uint64_t f_{f.name};')
            body += [f'    for (unsigned i = 0; i < {f.arg}; ++i) {{',
                     '        if (pos == len) return SBG_TRUNCATED;',
                     f'        {dest} = ({dest} << 1) | ((buf[pos] >> (7 - bit)) & 1u);',
                     '        if (++bit == 8) { bit = 0; ++pos; }', '    }']
        else:
            width, order = scalar_info(f.arg, packet.order)
            n = width // 8
            decl.append(f'    uint{width}_t f_{f.name};')
            offsets = range(n) if order == 'little' else reversed(range(n))
            pieces = [f'((uint64_t)buf[pos + {i}] << {8*shift})' for shift,i in enumerate(offsets)]
            body += [f'    if (len - pos < {n}) return SBG_TRUNCATED;',
                     f'    {dest} = (uint{width}_t)(' + ' | '.join(pieces) + ');', f'    pos += {n};']
        if f.predicate:
            body.append(f'    if (!{cexpr(f.predicate)}) return SBG_CONSTRAINT;')
    signature = f'int sbg_parse_{name}(const uint8_t *buf, size_t len, sbg_pkt_{name} *out, size_t *consumed)'
    h = [f'#ifndef SBG_HEADER_{name}_INCLUDED', f'#define SBG_HEADER_{name}_INCLUDED',
         '#include <stddef.h>', '#include <stdint.h>', '#ifndef SBG_STATUS_DEFINED',
         '#define SBG_STATUS_DEFINED', 'enum { SBG_OK, SBG_TRUNCATED, SBG_CONSTRAINT, SBG_ARGUMENT };',
         '#endif', 'typedef struct {', *decl, f'}} sbg_pkt_{name};', signature + ';', '#endif', '']
    c = [f'#include "{name}.h"', signature + ' {', f'    sbg_pkt_{name} p = {{0}};',
         '    size_t pos = 0;', *(['    unsigned bit = 0;'] if needs_bits else []),
         '    if ((!buf && len) || !out || !consumed) return SBG_ARGUMENT;', *body,
         '    *consumed = pos; *out = p; return SBG_OK;', '}', '']
    return '\n'.join(h), '\n'.join(c)
