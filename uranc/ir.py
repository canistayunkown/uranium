"""Typed, ordered instructions. Blocks retain their own cleanup lists."""
from dataclasses import dataclass, field
from .diagnostics import Token


@dataclass
class Binding:
    kind: str
    typ: str
    name: str
    writable: bool = False
    local: bool = False


@dataclass
class Instruction:
    op: str
    token: Token
    args: tuple
    typ: str = 'void'
    dest: str = ''


@dataclass
class Block:
    ops: list = field(default_factory=list)
    cleanup: list = field(default_factory=list)
    returns: bool = False

@dataclass(frozen=True)
class Expr:
    """Operands are constants, unique binding IDs or typed subexpressions."""
    op: str
    args: tuple
    typ: str = 'float'

    def __str__(self):
        from .cgen import expression
        return expression(self)


@dataclass
class LoopPlan:
    storage: str
    reads: set = field(default_factory=set)
    writes: set = field(default_factory=set)
    inputs: set = field(default_factory=set)
    captures: set = field(default_factory=set)
    reason: str = ''
    width: int = 0
    kernel: bool = False
