"""Build local generated parsers and compare their output with offline golden data."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
from importlib.metadata import version
from datetime import datetime, timezone

from experiments.boundaries import synthesize
from safebingen.frontend import parse
from safebingen.codegen import generate

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / 'tests/golden/cases.json'


def driver(ast):
    # Fixed-size input is a limit of this smoke fixture reader, not of BinSpec.
    name = ast.name
    lines = [f'#include "{name}.h"', '#include <stdio.h>', '#include <inttypes.h>',
             'int main(void) {', 'uint8_t buf[65536]; size_t used = 0;',
             'size_t n = fread(buf, 1, sizeof buf, stdin);',
             'if (ferror(stdin) || !feof(stdin)) return 2;',
             f'sbg_pkt_{name} p; int rc = sbg_parse_{name}(buf,n,&p,&used);',
             'if (rc == SBG_TRUNCATED) { puts("TRUNCATED"); return 0; }',
             'if (rc == SBG_CONSTRAINT) { puts("CONSTRAINT"); return 0; }',
             'if (rc != SBG_OK) return 3;',
             'printf("%s\\n%zu\\n", used == n ? "OK" : "TRAILING", used);']
    for f in ast.fields:
        dest = f'p.f_{f.name}'
        if f.kind == 'bytes':
            lines += [f'for(size_t i=0;i<{dest}.len;++i) printf("%02x",(unsigned){dest}.ptr[i]);', 'puts("");']
        else:
            lines += [f'printf("%" PRIu64 "\\n", (uint64_t){dest});']
    return '\n'.join(lines + ['return 0;', '}', ''])


def build(spec, target, cc, flags):
    ast = parse(spec.read_text())
    h, c = generate(ast)
    (target / f'{ast.name}.h').write_text(h)
    (target / f'{ast.name}.c').write_text(c)
    wrapper = target / f'run_{ast.name}.c'
    wrapper.write_text(driver(ast))
    exe = target / f'run_{ast.name}'
    subprocess.run([cc, *flags, '-o', exe, target / f'{ast.name}.c', wrapper], check=True)
    return ast, exe


def observe(ast, exe, data):
    try:
        p = subprocess.run([exe], input=data, capture_output=True, timeout=5)
    except subprocess.TimeoutExpired:
        return {'status': 'TIMEOUT'}
    if p.returncode or p.stderr:
        return {'status': 'EXEC_ERROR', 'returncode': p.returncode, 'stderr': p.stderr.decode(errors='replace')}
    lines = p.stdout.decode().splitlines()
    out = {'status': lines[0]}
    if out['status'] in ('OK','TRAILING'):
        out['consumed'] = int(lines[1])
        if out['status'] == 'OK':
            out['fields'] = {f.name: s if f.kind == 'bytes' else int(s) for f,s in zip(ast.fields, lines[2:])}
    return out


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--sanitize', action='store_true')
    cli.add_argument('--ubsan', action='store_true', help='UBSan only; not an ASan run')
    cli.add_argument('--generated', action='store_true', help='also test bounded AST-derived cases')
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    now = datetime.now(timezone.utc)
    out = args.out or ROOT / 'build/runs' / now.strftime('%Y%m%dT%H%M%S.%fZ')
    cc = os.environ.get('CC', 'clang')
    flags = ['-std=c99','-pedantic','-Wall','-Wextra','-Werror']
    if args.sanitize and args.ubsan: cli.error('choose one sanitizer mode')
    if args.sanitize or args.ubsan:
        flags += ['-g', '-fsanitize=' + ('address,undefined' if args.sanitize else 'undefined'), '-fno-sanitize-recover=all']
    cases = json.loads(GOLD.read_text())
    rows = []
    with tempfile.TemporaryDirectory() as d:
        if args.sanitize or args.ubsan:
            probe = Path(d) / 'probe'
            subprocess.run([cc, *flags, '-x','c','-','-o',probe], input=b'int main(void){return 0;}\n', check=True)
            try:
                subprocess.run([probe], timeout=5, check=True)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
                cli.exit(2, f'ENV_ERROR: empty sanitizer program failed before testing any parser: {e}\n')
        bins = {s: build(ROOT / f'examples/{s}.binspec', Path(d), cc, flags) for s in sorted({c['spec'] for c in cases})}
        if args.generated:
            for spec, (ast, _) in bins.items():
                cases.extend(synthesize(ast, spec))
        for c in cases:
            observed = observe(*bins[c['spec']], bytes.fromhex(c['hex']))
            expected = {k:c[k] for k in ('status','consumed','fields') if k in c}
            ok = expected == observed
            print(f"{'PASS' if ok else 'FAIL'} {c['id']}: {observed}")
            rows.append((c['id'], c['spec'], c.get('source', 'handwritten'), json.dumps(expected), json.dumps(observed), ok))
    out.mkdir(parents=True, exist_ok=False)
    with (out / 'cases.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['id','spec','source','expected','actual','pass']); w.writerows(rows)
    sources = sorted([*ROOT.glob('safebingen/*.py'), *ROOT.glob('examples/*.binspec'), *ROOT.glob('experiments/*.py'), ROOT / 'requirements.txt', GOLD])
    head = subprocess.run(['git','rev-parse','--verify','HEAD'], cwd=ROOT, capture_output=True, text=True)
    (out / 'inputs.json').write_text(json.dumps(cases, indent=2)+'\n')
    manifest = dict(git_head=head.stdout.strip() or None, generated=args.generated, utc=now.isoformat(), python=sys.version.split()[0], platform=platform.platform(),
                    compiler=subprocess.check_output([cc,'--version'], text=True).splitlines()[0], flags=flags,
                    packages={p:version(p) for p in ('lark','z3-solver')}, seed=None,
                    files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    passed = sum(row[-1] for row in rows)
    print(f'{passed}/{len(rows)} passed; results: {out}')
    return int(passed != len(rows))


if __name__ == '__main__': sys.exit(main())
