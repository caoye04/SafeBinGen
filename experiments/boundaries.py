"""Bounded, offline test synthesis for the checked BinSpec subset (no target execution)."""
import operator

import z3

from safebingen.check import scalar_info, validate

OPS = {'+': operator.add, '-': operator.sub, '*': operator.mul, '==': operator.eq,
       '!=': operator.ne, '<': operator.lt, '<=': operator.le, '>': operator.gt, '>=': operator.ge}


def evaluate(expr, env):
    a = expr.args
    if expr.op == 'num': return a[0]
    if expr.op == 'ref': return env[a[0]]
    if expr.op == 'as': return evaluate(a[0], env)
    return OPS[expr.op](evaluate(a[0], env), evaluate(a[1], env))


def encode(fields, env, order):
    data, bits, expected = bytearray(), '', {}
    for f in fields:
        if f.kind == 'bits':
            v = expected[f.name] = env[f.name]
            bits += format(v, f'0{f.arg}b')
            while len(bits) >= 8:
                data.append(int(bits[:8], 2)); bits = bits[8:]
        elif f.kind == 'scalar':
            width, endian = scalar_info(f.arg, order)
            expected[f.name] = env[f.name]
            data.extend(env[f.name].to_bytes(width // 8, endian))
        else:
            raw = bytes(i % 256 for i in range(evaluate(f.arg, env)))
            expected[f.name] = raw.hex()
            data.extend(raw)
    if bits: data.append(int(bits.ljust(8, '0'), 2))  # rejected prefix may end mid-byte
    return data, expected


def synthesize(ast, spec, cap=128):
    """Minimum legal frame, tight/adjacent predicate values, rejecting prefixes and truncation."""
    validate(ast)
    env, domains, preds, sizes = {}, [], [], []
    for i, f in enumerate(ast.fields):
        if f.kind == 'bytes':
            sizes.append(evaluate(f.arg, env) * 8)
        else:
            width = f.arg if f.kind == 'bits' else scalar_info(f.arg, ast.order)[0]
            sym = env[f.name] = z3.Int('case_' + f.name)
            domains.extend([sym >= 0, sym < (1 << width)])
            sizes.append(width)
        if f.predicate: preds.append((i, evaluate(f.predicate, env)))

    def sample(stop, constraints, invert=None):
        opt = z3.Optimize(); opt.set(timeout=3000)
        opt.add(*domains, *constraints, sum(sizes[:stop]) <= cap * 8)
        opt.add(*[n >= 0 for n in sizes[:stop]])
        for i, cond in preds:
            opt.add(z3.Not(cond) if i == invert else cond)
        for sym in env.values(): opt.minimize(sym)
        result = opt.check()
        if result == z3.unsat: return None
        if result != z3.sat: raise RuntimeError('boundary solver: ' + opt.reason_unknown())
        model = opt.model()
        values = {k:model.eval(x, model_completion=True).as_long() for k,x in env.items()}
        return encode(ast.fields[:stop], values, ast.order)

    cases, seen = [], set()

    def add(label, data, status, **extra):
        key = status, bytes(data)
        if key not in seen:
            seen.add(key)
            cases.append(dict(id=f'{spec}-auto-{label}', spec=spec, source='generated', hex=data.hex(), status=status, **extra))

    def positive(label, guards):
        result = sample(len(ast.fields), guards)
        if result is not None:
            data, expected = result
            add(label, data, 'OK', consumed=len(data), fields=expected)
            if data: add(label+'-cut', data[:-1], 'TRUNCATED')

    positive('minimum', [])
    for i, _ in preds:
        f = ast.fields[i]
        a, b = (evaluate(e, env) for e in f.predicate.args)
        for delta in (-1, 0, 1):
            positive(f'{f.name}-{delta:+d}', [a == b + delta])
        bad = sample(i + 1, [], invert=i)
        if bad is not None: add(f'{f.name}-reject', bad[0], 'CONSTRAINT')
    return cases
