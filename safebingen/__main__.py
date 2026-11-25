import argparse
import sys
from pathlib import Path
from .frontend import parse, SpecError
from .check import validate
from .codegen import generate


def main():
    cli = argparse.ArgumentParser(prog='safebingen')
    sub = cli.add_subparsers(dest='command', required=True)
    sub.add_parser('check').add_argument('spec', type=Path)
    gen = sub.add_parser('generate')
    gen.add_argument('spec', type=Path)
    gen.add_argument('-o', '--out', type=Path, required=True)
    args = cli.parse_args()
    try:
        ast = parse(args.spec.read_text(encoding='utf-8'))
        if args.command == 'check':
            validate(ast)
            print(f'OK: {ast.name} ({len(ast.fields)} fields)')
        else:
            h, c = generate(ast)
            args.out.mkdir(parents=True, exist_ok=True)
            for ext, data in [('h', h), ('c', c)]:
                path = args.out / f'{ast.name}.{ext}'
                path.write_text(data, encoding='utf-8')
                print(path)
    except (SpecError, OSError, UnicodeError) as e:
        print(f'{args.spec}: {e}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
