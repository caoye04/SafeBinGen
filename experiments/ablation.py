"""Compile-time-only ablation on labeled specifications; no C is emitted."""
import csv
import sys
from pathlib import Path
from safebingen.check import check_structure_only, validate
from safebingen.frontend import parse, SpecError


def main():
    root = Path(__file__).resolve().parents[1] / 'examples'
    w = csv.writer(sys.stdout)
    w.writerow(['spec','label','mode','decision','diagnostic'])
    for path in sorted(root.rglob('*.binspec')):
        for fn in (check_structure_only, validate):
            decision, diagnostic = 'accept', ''
            try: fn(parse(path.read_text()))
            except SpecError as e: decision, diagnostic = 'reject', str(e)
            w.writerow([path.relative_to(root), 'reject' if path.parent.name=='invalid' else 'accept', fn.__name__, decision, diagnostic])


if __name__ == '__main__': main()
