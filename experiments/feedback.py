"""Bounded candidate evaluation. Default: authored offline replay, not an LLM run."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile

from experiments.smoke import GOLD, ROOT, build, observe
from safebingen.frontend import parse, SpecError

REPLAY = [ROOT/'examples/invalid/udp_missing_bound.binspec', ROOT/'experiments/replay/udp_wrong_order.binspec', ROOT/'examples/udp.binspec']
DEV_IDS = {'udp-data','udp-empty','udp-length','udp-short'}


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument('--adapter', type=Path, help='trusted local executable, JSON stdin, raw BinSpec stdout')
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    out = args.out or ROOT/'build/feedback'/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ')
    out.mkdir(parents=True, exist_ok=False)
    context = {'description':(ROOT/'experiments/replay/udp.txt').read_text(),
               'language':(ROOT/'docs/binspec-v0.md').read_text(), 'previous':None, 'diagnostic':None}
    cases = [c for c in json.loads(GOLD.read_text()) if c['id'] in DEV_IDS]
    mode = 'external-adapter' if args.adapter else 'offline-authored-replay'
    trace = []
    for index, fixture in enumerate(REPLAY):
        trial = out / f'round-{index}'; trial.mkdir()
        request = json.dumps(context, ensure_ascii=False, indent=2)
        (trial/'request.json').write_text(request+'\n')
        if args.adapter:
            result = subprocess.run([args.adapter.resolve()], input=request, text=True, capture_output=True, timeout=120, check=True)
            candidate = result.stdout
        else:
            candidate = fixture.read_text()
        spec = trial/'candidate.binspec'; spec.write_text(candidate)
        feedback = []
        try:
            if parse(candidate).name != 'UDP': raise SpecError('expected packet UDP')
            with tempfile.TemporaryDirectory() as tmp:
                ast, exe = build(spec, Path(tmp), os.environ.get('CC','clang'), ['-std=c99','-pedantic','-Wall','-Wextra','-Werror'])
                for case in cases:
                    got = observe(ast, exe, bytes.fromhex(case['hex']))
                    expected = {k:case[k] for k in ('status','consumed','fields') if k in case}
                    if got != expected: feedback.append({'case':case['id'],'expected':expected,'actual':got})
        except SpecError as e:
            feedback.append({'compile':str(e)})
        trace.append(dict(round=index, mode=mode, feedback=feedback, passed=not feedback))
        (out/'trace.json').write_text(json.dumps(trace,ensure_ascii=False,indent=2)+'\n')
        print(f'round {index} [{mode}]: {feedback or "PASS"}')
        if not feedback: print(out); return 0
        context.update(previous=candidate, diagnostic=feedback)
    return 1


if __name__ == '__main__': raise SystemExit(main())
