#!/usr/bin/env python3
"""Run the formal RQ1-RQ4 experiments on the frozen SafeBinGen baseline.

This script lives under experiments/formal/ so it is not part of the
compiler manifest's top-level experiments/*.py hash set.  It imports the
frozen runner and never modifies the compiler or the golden baseline.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from importlib.metadata import version
from collections import defaultdict

from experiments.smoke import ROOT, GOLD, build, observe, driver
from experiments.boundaries import synthesize
from safebingen.frontend import parse, SpecError
from safebingen.check import validate, check_structure_only
from safebingen.codegen import generate

BASE_FLAGS = ['-std=c99', '-pedantic', '-Wall', '-Wextra', '-Werror']
SAN_FLAGS = ['-g', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']
HOLDOUT = ROOT / 'experiments/formal/holdout.json'
SPECS_DIR = ROOT / 'experiments/formal/specs'
DEV_IDS = ['udp-data', 'udp-empty', 'udp-length', 'udp-short']


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def median_ms(fn, repeats):
    vals = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        vals.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(vals), 3)


def expected_of(c):
    return {k: c[k] for k in ('status', 'consumed', 'fields') if k in c}


def eval_cases(cases, bins):
    rows = []
    for c in cases:
        got = observe(*bins[c['spec']], bytes.fromhex(c['hex']))
        exp = expected_of(c)
        rows.append(dict(
            id=c['id'], spec=c['spec'], source=c.get('source', 'handwritten'), hex=c['hex'],
            expected=exp, actual=got, passed=(got == exp),
        ))
    return rows


def summarize_rows(rows):
    legal = [r for r in rows if r['expected'].get('status') == 'OK']
    invalid = [r for r in rows if r['expected'].get('status') in ('CONSTRAINT', 'TRUNCATED')]
    trailing = [r for r in rows if r['expected'].get('status') == 'TRAILING']
    field_compared = [r for r in legal if 'fields' in r['expected']]
    return {
        'total': len(rows),
        'legal_total': len(legal),
        'legal_status_accepted': sum(r['actual'].get('status') == 'OK' for r in legal),
        'legal_exact_match': sum(r['passed'] for r in legal),
        'fields_compared': len(field_compared),
        'fields_matched': sum(r['actual'].get('fields') == r['expected']['fields'] for r in field_compared),
        'invalid_total': len(invalid),
        'invalid_correct_reject': sum(r['actual'].get('status') == r['expected'].get('status') for r in invalid),
        'constraint_total': sum(r['expected'].get('status') == 'CONSTRAINT' for r in invalid),
        'constraint_correct': sum(r['expected'].get('status') == 'CONSTRAINT' and r['actual'].get('status') == 'CONSTRAINT' for r in invalid),
        'truncated_total': sum(r['expected'].get('status') == 'TRUNCATED' for r in invalid),
        'truncated_correct': sum(r['expected'].get('status') == 'TRUNCATED' and r['actual'].get('status') == 'TRUNCATED' for r in invalid),
        'trailing_total': len(trailing),
        'trailing_exact_match': sum(r['passed'] for r in trailing),
        'exec_error': sum(r['actual'].get('status') == 'EXEC_ERROR' for r in rows),
        'timeout': sum(r['actual'].get('status') == 'TIMEOUT' for r in rows),
        'skipped': 0,
    }


def write_cases_csv(path, rows):
    with path.open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['id', 'spec', 'source', 'expected', 'actual', 'pass'])
        for r in rows:
            w.writerow([r['id'], r['spec'], r['source'],
                        json.dumps(r['expected'], ensure_ascii=False),
                        json.dumps(r['actual'], ensure_ascii=False),
                        r['passed']])


def rq1(out, cc, no_sanitize):
    golden = json.loads(GOLD.read_text())
    for c in golden:
        c.setdefault('source', 'handwritten')
    holdout = json.loads(HOLDOUT.read_text())
    for c in holdout:
        c['source'] = 'holdout'
    specs = sorted({c['spec'] for c in golden} | {c['spec'] for c in holdout})
    with tempfile.TemporaryDirectory() as td:
        bins = {s: build(ROOT / f'examples/{s}.binspec', Path(td), cc, BASE_FLAGS) for s in specs}
        cases = list(golden)
        for s in sorted({c['spec'] for c in golden}):
            cases.extend(synthesize(bins[s][0], s))
        cases.extend(holdout)
        assert len({c['id'] for c in cases}) == len(cases)
        rows = eval_cases(cases, bins)

    write_cases_csv(out / 'rq1/cases.csv', rows)
    summary = {'overall': summarize_rows(rows), 'by_source': {}, 'by_source_spec': {}}
    srows = None
    for src in sorted({r['source'] for r in rows}):
        summary['by_source'][src] = summarize_rows([r for r in rows if r['source'] == src])
    for key in sorted({(r['source'], r['spec']) for r in rows}):
        summary['by_source_spec']['/'.join(key)] = summarize_rows(
            [r for r in rows if (r['source'], r['spec']) == key])
    san_summary = None
    if not no_sanitize:
        with tempfile.TemporaryDirectory() as td:
            probe = Path(td) / 'probe'
            subprocess.run([cc, *BASE_FLAGS, *SAN_FLAGS, '-x', 'c', '-', '-o', probe],
                           input=b'int main(void){return 0;}\n', check=True)
            try:
                subprocess.run([probe], timeout=5, check=True)
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as e:
                raise SystemExit(f'ENV_ERROR: sanitizer probe failed: {e}')
            sbins = {s: build(ROOT / f'examples/{s}.binspec', Path(td), cc, BASE_FLAGS + SAN_FLAGS) for s in specs}
            srows = eval_cases(cases, sbins)
            write_cases_csv(out / 'rq1/sanitized_cases.csv', srows)
            san_summary = {'overall': summarize_rows(srows), 'by_source': {}}
            for src in sorted({r['source'] for r in srows}):
                san_summary['by_source'][src] = summarize_rows([r for r in srows if r['source'] == src])
            san_summary['sanitizer_reports'] = sum(
                any(k in json.dumps(r['actual']) for k in ('AddressSanitizer', 'UndefinedBehaviorSanitizer', 'runtime error:'))
                for r in srows)
    (out / 'rq1/summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    (out / 'rq1/sanitized_summary.json').write_text(json.dumps(san_summary, ensure_ascii=False, indent=2) + '\n')
    return rows, srows, san_summary


def labeled_specs():
    rows = []
    for label in ('accept', 'reject'):
        for p in sorted((SPECS_DIR / label).glob('*.binspec')):
            rows.append(('synthetic', label, p))
    for p in sorted((ROOT / 'examples').glob('*.binspec')):
        rows.append(('baseline', 'accept', p))
    for p in sorted((ROOT / 'examples/invalid').glob('*.binspec')):
        rows.append(('baseline', 'reject', p))
    return rows


def check_once(fn, ast, repeats=5):
    decision, diagnostic, vals = None, '', []
    for _ in range(repeats):
        t0 = time.perf_counter()
        try:
            fn(ast)
            this = ('accept', '')
        except SpecError as e:
            this = ('reject', str(e))
        vals.append((time.perf_counter() - t0) * 1000.0)
        if decision is None:
            decision, diagnostic = this
        elif decision != this[0]:
            raise RuntimeError('non-deterministic check result')
    return decision, diagnostic, round(statistics.median(vals), 3)


def rq2(out):
    rows = []
    for group, label, path in labeled_specs():
        rel = str(path.relative_to(ROOT))
        text = path.read_text(encoding='utf-8')
        parse_ok, parse_diag = True, ''
        t0 = time.perf_counter()
        try:
            ast = parse(text)
        except SpecError as e:
            parse_ok = False
            parse_diag = str(e)
            ast = None
        parse_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        if parse_ok:
            sd, sdiag, sms = check_once(check_structure_only, ast)
            vd, vdiag, vms = check_once(validate, ast)
        else:
            sd = vd = 'reject'
            sdiag = vdiag = parse_diag
            sms = vms = None
        rows.append(dict(group=group, spec=rel, label=label, parse_ok=parse_ok,
                         structure_decision=sd, validate_decision=vd,
                         structure_ms=sms, validate_ms=vms,
                         structure_diagnostic=sdiag, validate_diagnostic=vdiag,
                         parse_ms=parse_ms))
    with (out / 'rq2/specs.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['group', 'spec', 'label', 'parse_ok', 'structure_decision', 'validate_decision',
                    'structure_ms', 'validate_ms', 'structure_diagnostic', 'validate_diagnostic'])
        for r in rows:
            w.writerow([r[k] for k in ('group', 'spec', 'label', 'parse_ok', 'structure_decision', 'validate_decision',
                                       'structure_ms', 'validate_ms', 'structure_diagnostic', 'validate_diagnostic')])
    summary = {}
    for group in sorted({r['group'] for r in rows}):
        gr = [r for r in rows if r['group'] == group]
        accept = [r for r in gr if r['label'] == 'accept']
        reject = [r for r in gr if r['label'] == 'reject']
        timing_structure = [r['structure_ms'] for r in gr if r['structure_ms'] is not None]
        timing_validate = [r['validate_ms'] for r in gr if r['validate_ms'] is not None]
        summary[group] = {
            'accept_total': len(accept),
            'structure_false_rejects': sum(r['structure_decision'] == 'reject' for r in accept),
            'validate_false_rejects': sum(r['validate_decision'] == 'reject' for r in accept),
            'reject_total': len(reject),
            'structure_missed_detections': sum(r['structure_decision'] == 'accept' for r in reject),
            'validate_missed_detections': sum(r['validate_decision'] == 'accept' for r in reject),
            'structure_missed_specs': [r['spec'] for r in reject if r['structure_decision'] == 'accept'],
            'validate_missed_specs': [r['spec'] for r in reject if r['validate_decision'] == 'accept'],
            'structure_ms_median': round(statistics.median(timing_structure), 3) if timing_structure else None,
            'validate_ms_median': round(statistics.median(timing_validate), 3) if timing_validate else None,
            'parse_failures': sum(not r['parse_ok'] for r in gr),
        }
    (out / 'rq2/summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return rows, summary


def rq3(out, cc):
    feedback_out = out / 'rq3/offline_feedback'
    cmd = [sys.executable, '-m', 'experiments.feedback', '--out', str(feedback_out)]
    env = dict(os.environ, CC=cc)
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=180, env=env)
    (out / 'rq3/feedback.log').write_text((p.stdout or '') + (p.stderr or ''))
    trace = json.loads((feedback_out / 'trace.json').read_text()) if (feedback_out / 'trace.json').exists() else []
    summary = {
        'real_model_run': False,
        'real_model_status': 'not_conducted',
        'real_model_reason': 'no model access/key was provided; only the offline authored replay was run',
        'offline_replay': {
            'command': ' '.join(cmd),
            'returncode': p.returncode,
            'mode': trace[0].get('mode') if trace else None,
            'rounds': len(trace),
            'trace': [{'round': t.get('round'), 'passed': t.get('passed'),
                       'compile_errors': len([x for x in t.get('feedback', []) if 'compile' in x]),
                       'mismatched_cases': [x.get('case') for x in t.get('feedback', []) if 'case' in x]}
                      for t in trace],
            'dev_ids': DEV_IDS,
            'holdout_for_feedback': 'not evaluated (no model-generated candidate)',
        },
    }
    (out / 'rq3/summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    return summary


def loc_count(text):
    return sum(1 for line in text.splitlines() if line.strip() and not line.strip().startswith('//'))


def compile_ms(ast, h, c, target, cc, flags, repeats=3):
    (target / f'{ast.name}.h').write_text(h)
    (target / f'{ast.name}.c').write_text(c)
    wrapper = target / f'run_{ast.name}.c'
    wrapper.write_text(driver(ast))
    vals = []
    for i in range(repeats):
        exe = target / f'bench_{i}'
        t0 = time.perf_counter()
        subprocess.run([cc, *flags, '-o', exe, target / f'{ast.name}.c', wrapper], check=True)
        vals.append((time.perf_counter() - t0) * 1000.0)
    return round(statistics.median(vals), 3), target / 'bench_0'


def rq4(out, cc, rq1_rows, san_rows, san_summary, no_sanitize):
    protocol_specs = ['udp', 'ipv4', 'tpkt']
    rows = []
    with tempfile.TemporaryDirectory() as td:
        for spec in protocol_specs:
            spec_path = ROOT / f'examples/{spec}.binspec'
            text = spec_path.read_text(encoding='utf-8')
            ast = parse(text)
            h, c = generate(ast)
            target = Path(td) / spec
            target.mkdir()
            cms, exe = compile_ms(ast, h, c, target, cc, BASE_FLAGS)
            # generation timing: parse+generate pipeline
            gen_ms = median_ms(lambda: generate(parse(text)), repeats=15)
            # runtime timing: observe over this protocol's RQ1 cases (5 passes)
            own = [r for r in rq1_rows if r['spec'] == spec]
            t0 = time.perf_counter()
            for _ in range(5):
                for r in own:
                    observe(ast, exe, bytes.fromhex(r['hex']))
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            per_case = round(elapsed_ms / (len(own) * 5), 3) if own else None
            # sanitizer counters for this spec
            san_reports = abnormal = timeouts = 0
            if san_rows is not None:
                s_own = [r for r in san_rows if r['spec'] == spec]
                san_reports = sum(
                    any(k in json.dumps(r['actual']) for k in ('AddressSanitizer', 'UndefinedBehaviorSanitizer', 'runtime error:'))
                    for r in s_own)
                abnormal = sum(r['actual'].get('status') == 'EXEC_ERROR' for r in s_own)
                timeouts = sum(r['actual'].get('status') == 'TIMEOUT' for r in s_own)
            rows.append(dict(spec=spec, dsl_loc=loc_count(text),
                             generated_h_loc=loc_count(h), generated_c_loc=loc_count(c),
                             generated_total_loc=loc_count(h) + loc_count(c),
                             generation_ms_median=gen_ms, compile_ms_median=cms,
                             run_ms_per_case=per_case,
                             sanitized_cases=len([r for r in san_rows if r['spec'] == spec]) if san_rows else None,
                             sanitized_pass=sum(r['passed'] for r in san_rows if r['spec'] == spec) if san_rows else None,
                             sanitizer_reports=san_reports, abnormal_exits=abnormal, timeouts=timeouts))
    with (out / 'rq4/loc_and_perf.csv').open('w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['spec', 'dsl_loc', 'generated_h_loc', 'generated_c_loc', 'generated_total_loc',
                    'generation_ms_median', 'compile_ms_median', 'run_ms_per_case',
                    'sanitized_cases', 'sanitized_pass', 'sanitizer_reports', 'abnormal_exits', 'timeouts'])
        for r in rows:
            w.writerow([r[k] for k in ('spec', 'dsl_loc', 'generated_h_loc', 'generated_c_loc',
                                       'generated_total_loc', 'generation_ms_median', 'compile_ms_median',
                                       'run_ms_per_case', 'sanitized_cases', 'sanitized_pass',
                                       'sanitizer_reports', 'abnormal_exits', 'timeouts')])
    (out / 'rq4/summary.json').write_text(json.dumps({
        'definitions': {
            'dsl_loc': 'non-empty, non-//-comment lines in .binspec',
            'generated_loc': 'non-empty, non-comment lines in generated .h + .c; excludes test driver',
            'generation_ms_median': 'median wall time of parse+generate over 15 repetitions',
            'compile_ms_median': 'median wall time of cc invocation compiling generated .c + test driver over 3 repetitions',
            'run_ms_per_case': 'mean wall time per case over 5 processes per case, INCLUDES process startup',
            'sanitizer': 'ASan+UBSan run over all RQ1 cases (handwritten+generated+holdout)',
        },
        'protocols': rows,
        'sanitized_summary': san_summary,
    }, ensure_ascii=False, indent=2) + '\n')
    return rows


def manifest(out, cc, no_sanitize):
    frozen = sorted([*ROOT.glob('safebingen/*.py'), *ROOT.glob('examples/*.binspec'),
                     *ROOT.glob('experiments/*.py'), ROOT / 'requirements.txt', GOLD])
    formal = [HOLDOUT, *sorted(SPECS_DIR.rglob('*.binspec')), Path(__file__).resolve()]
    head = subprocess.run(['git', 'rev-parse', '--verify', 'HEAD'], cwd=ROOT, capture_output=True, text=True)
    data = dict(
        experiment='formal-rq1-rq4',
        utc=datetime.now(timezone.utc).isoformat(),
        git_head=head.stdout.strip() or None,
        python=sys.version.split()[0], platform=platform.platform(),
        compiler=subprocess.check_output([cc, '--version'], text=True).splitlines()[0],
        base_flags=BASE_FLAGS, sanitizer_flags=None if no_sanitize else SAN_FLAGS,
        packages={p: version(p) for p in ('lark', 'z3-solver')}, seed=None,
        frozen_files={str(p.relative_to(ROOT)): sha256(p) for p in frozen},
        formal_files={str(p.relative_to(ROOT)): sha256(p) for p in formal},
    )
    (out / 'manifest.json').write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    return data


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--cc', default=os.environ.get('CC', 'clang'))
    cli.add_argument('--no-sanitize', action='store_true')
    args = cli.parse_args()
    out = args.out.resolve()
    if out.exists():
        cli.exit(2, f'output already exists: {out}')
    for sub in ('rq1', 'rq2', 'rq3', 'rq4'):
        (out / sub).mkdir(parents=True)
    manifest(out, args.cc, args.no_sanitize)
    print('running RQ1 ...')
    rq1_rows, san_rows, san_summary = rq1(out, args.cc, args.no_sanitize)
    print('running RQ2 ...')
    rq2(out)
    print('running RQ3 ...')
    rq3(out, args.cc)
    print('running RQ4 ...')
    rq4(out, args.cc, rq1_rows, san_rows, san_summary, args.no_sanitize)
    print('done:', out)


if __name__ == '__main__':
    main()
