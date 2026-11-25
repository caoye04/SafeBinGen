"""BinSpec v0: parse only the supported subset; retain field source locations."""
from dataclasses import dataclass
from typing import Optional, Tuple

from lark import Lark, Transformer, UnexpectedInput, v_args
from lark.exceptions import VisitError

GRAMMAR = r'''
start: order? "packet" NAME "{" field+ "}"
order: "endian" "=" ORDER ";"
field: NAME ":" typ pred? ";"
?typ: UINT -> scalar
    | "bits" "[" NUMBER "]" -> bits
    | "bytes" "[" expr "]" -> span
pred: "where" expr CMP expr
?expr: expr "+" product -> add
     | expr "-" product -> sub
     | product
?product: product "*" atom -> mul
        | atom
?atom: NAME -> ref
     | NUMBER -> num
     | "(" expr ")"
     | "(" expr "as" WIDTH ")" -> widen
ORDER: "big" | "little"
UINT: /u(8|16|32|64)(be|le)?/
WIDTH: /u(8|16|32|64)/
CMP: "==" | "!=" | ">=" | "<=" | ">" | "<"
NAME: /[a-zA-Z][a-zA-Z0-9_]*/
NUMBER: /0|[1-9][0-9]*/
%ignore /\/\/[^\n]*/
%import common.WS
%ignore WS
'''
PARSER = Lark(GRAMMAR, parser='lalr', propagate_positions=True)


class SpecError(ValueError):
    pass


@dataclass(frozen=True)
class Expr:
    op: str
    args: tuple


@dataclass(frozen=True)
class Field:
    name: str
    kind: str
    arg: object
    predicate: Optional[Expr]
    line: int


@dataclass(frozen=True)
class Packet:
    name: str
    order: str
    fields: Tuple[Field, ...]


class Build(Transformer):
    def start(self, a):
        order = a.pop(0) if type(a[0]) is str else 'big'
        return Packet(str(a[0]), order, tuple(a[1:]))

    def order(self, a): return str(a[0])
    def scalar(self, a): return 'scalar', str(a[0])
    def bits(self, a): return 'bits', int(a[0])
    def span(self, a): return 'bytes', a[0]
    def ref(self, a): return Expr('ref', (str(a[0]),))
    def num(self, a): return Expr('num', (int(a[0]),))
    def add(self, a): return Expr('+', tuple(a))
    def sub(self, a): return Expr('-', tuple(a))
    def mul(self, a): return Expr('*', tuple(a))
    def widen(self, a): return Expr('as', (a[0], int(a[1][1:])))
    def pred(self, a): return Expr(str(a[1]), (a[0], a[2]))

    @v_args(meta=True)
    def field(self, meta, a):
        return Field(str(a[0]), *a[1], a[2] if len(a) > 2 else None, meta.line)


def parse(text):
    try:
        return Build().transform(PARSER.parse(text))
    except UnexpectedInput as e:
        raise SpecError(f'line {e.line}:{e.column}: syntax error\n{e.get_context(text)}') from e
    except VisitError as e:
        raise SpecError(str(e.orig_exc)) from e
