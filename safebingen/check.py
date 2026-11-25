"""Prove arithmetic over mathematical integers before lowering to uint64_t."""
import re
import z3
from .frontend import SpecError

MAX = (1 << 64) - 1


def scalar_info(token, default):
    m = re.fullmatch(r'u(8|16|32|64)(be|le)?', token)
    return int(m[1]), {None: default, 'be': 'big', 'le': 'little'}[m[2]]


def validate(packet):
    _check(packet, prove=True)


def check_structure_only(packet):
    """Experimental baseline only. This result is never used by code generation."""
    _check(packet, prove=False)


def _check(packet, prove):
    solver = z3.Solver()
    solver.set(timeout=2000)
    symbols, names = {}, set()
    offset = 0

    def fail(msg):
        raise SpecError(f'line {f.line} ({packet.name}.{f.name}): {msg}')

    def result():
        r = solver.check()
        if r == z3.unknown:
            fail('proof incomplete: ' + solver.reason_unknown())
        return r

    def prove_range(v, hi):
        if not prove: return
        solver.push()
        try:
            solver.add(z3.Or(v < 0, v > hi))
            if result() == z3.sat:
                m = solver.model()
                vals = ', '.join(f'{k}={m.eval(x, model_completion=True)}' for k, x in symbols.items())
                fail(f'arithmetic out of range [0,{hi}]; counterexample: {vals}')
        finally:
            solver.pop()

    def value(e):
        op, a = e.op, e.args
        if op == 'num':
            if a[0] > MAX: fail('integer literal exceeds uint64')
            return z3.IntVal(a[0])
        if op == 'ref':
            if a[0] not in symbols: fail('not an available scalar: ' + a[0])
            return symbols[a[0]]
        x = value(a[0])
        if op == 'as':
            prove_range(x, (1 << a[1]) - 1)
            return x
        y = value(a[1])
        if op == '*' and all(t.op != 'num' for t in a): fail('multiplication needs a constant operand')
        v = {'+': lambda: x+y, '-': lambda: x-y, '*': lambda: x*y,
             '==': lambda: x==y, '!=': lambda: x!=y, '<': lambda: x<y,
             '<=': lambda: x<=y, '>': lambda: x>y, '>=': lambda: x>=y}[op]()
        if op in ('+', '-', '*'): prove_range(v, MAX)
        return v

    for f in packet.fields:
        if f.name in names: fail('duplicate field')
        names.add(f.name)
        if f.kind != 'bits' and offset: fail('previous bit group is not byte-aligned')
        if f.kind == 'bytes':
            value(f.arg)
        else:
            width = f.arg if f.kind == 'bits' else scalar_info(f.arg, packet.order)[0]
            if not 1 <= width <= 64: fail('bit width must be in 1..64')
            if f.kind == 'bits': offset = (offset + width) % 8
            x = symbols[f.name] = z3.Int(f.name)
            solver.add(x >= 0, x < 1 << width)
        if f.predicate:
            solver.add(value(f.predicate))
            if prove and result() == z3.unsat: fail('unsatisfiable where constraint')
    if offset: fail('final bit group is not byte-aligned')
