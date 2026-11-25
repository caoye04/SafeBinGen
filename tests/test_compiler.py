import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import z3

from experiments.smoke import ROOT, build, observe
from experiments.boundaries import synthesize
from safebingen.check import validate, check_structure_only
from safebingen.codegen import generate
from safebingen.frontend import parse, SpecError


class CompilerTests(unittest.TestCase):
    def rejected(self, fields, reason):
        with self.assertRaisesRegex(SpecError, reason): generate(parse(f'packet T {{ {fields} }}'))

    def test_bad_specs(self):
        for fields, reason in [ ('a:u8; a:u16;', 'duplicate'), ('a:bytes[n]; n:u8;', 'available scalar'),
                ('a:bytes[0]; b:bytes[a];', 'available scalar'), ('a:bits[7]; b:u8;', 'byte-aligned'),
                ('a:bits[9];', 'byte-aligned'), ('a:bits[65];','width'),('a:u8 where a > 255;', 'unsatisfiable'),
                ('a:u8; b:bytes[(a-1)+1];','counterexample'), ('a:u64; b:bytes[a+1];','counterexample'),
                ('a:u16; b:bytes[(a as u8)];','counterexample'), ('a:u8; b:bytes[a*a];','constant'),
                ('a:u8; b:bytes[18446744073709551616];','literal'), ('a:u8; optional(a) {}', 'syntax')]:
            with self.subTest(fields=fields): self.rejected(fields,reason)

    def test_ipv4_missing_guard(self):
        text = (ROOT/'examples/ipv4.binspec').read_text().replace('where ihl >= 5','')
        with self.assertRaisesRegex(SpecError,r'IPv4Header.options'): validate(parse(text))

    def test_solver_unknown_fails_closed(self):
        with patch.object(z3.Solver, 'check', return_value=z3.unknown):
            self.rejected('n:u8; b:bytes[n+1];', 'proof incomplete')

    def test_ablation_never_bypasses_codegen(self):
        ast = parse((ROOT/'examples/invalid/udp_missing_bound.binspec').read_text()); check_structure_only(ast)
        with self.assertRaisesRegex(SpecError,'UDP.payload'): generate(ast)

    def test_reproducible(self):
        text = (ROOT/'examples/ipv4.binspec').read_text()
        self.assertEqual(generate(parse(text)), generate(parse(text)))
        self.assertEqual(synthesize(parse(text),'ipv4'), synthesize(parse(text),'ipv4'))

    def test_new_spec_endianness(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'other.binspec'
            path.write_text('endian=little; packet Other { a:u32; b:u16be; c:u64le; }')
            ast, exe = build(path, Path(d), os.environ.get('CC','clang'), ['-std=c99','-Werror','-Wall'])
            got = observe(ast,exe,bytes.fromhex('0403020105060100000000000080'))
            self.assertEqual(got, dict(status='OK', consumed=14, fields=dict(a=0x01020304,b=0x0506,c=2**63+1)))


if __name__ == '__main__': unittest.main()
