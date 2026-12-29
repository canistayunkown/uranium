from .diagnostics import require
from .parser import Node


def accesses(a):
    if a.kind in ('access', 'edit'):
        yield a.t
    for child in a.parts:
        if isinstance(child, Node):
            yield from accesses(child)


def exclusive(args):
    seen, edited = set(), set()
    for arg in args:
        for t in accesses(arg):
            require(t.text not in edited and not (arg.kind == 'edit' and t.text in seen),
                    t, f"Exclusive edit of '{t.text}' conflicts with another argument. Save the other value before calling.")
            seen.add(t.text)
        if arg.kind == 'edit':
            edited.add(arg.t.text)


def verify(functions):
    # A finite union reaches a fixed point even for mutually recursive helpers.
    changed = True
    while changed:
        changed = False
        for fn in functions:
            before = len(fn.effects)
            for callee, _, _ in fn.calls:
                fn.effects.update(callee.effects)
            changed |= before != len(fn.effects)
    for fn in functions:
        for callee, t, inside in fn.calls:
            require(not inside or not callee.effects, t,
                    'Use a pure scalar helper inside each. Move these effects to for: ' +
                    ', '.join(sorted(callee.effects)))

def summarize(functions):
    """Separate scheduling hazards from the stricter language rules inside each."""
    from .ir import Block, Expr

    def scan(block, summary):
        for ins in block.ops:
            for x in ins.args:
                if isinstance(x, Block):
                    scan(x, summary)
                if isinstance(x, Expr) and x.op in ('checked','index','text_index','slice'):
                    summary.add('trap')
            if ins.op in ('alloc','size','file'):
                summary.update(('allocation','trap'))
            if ins.op == 'assign' and isinstance(ins.args[0], Expr):
                summary.add('visible write')

    for f in functions:
        f.summary = f.effects & {'time','input','output','allocation','divergence'}
        if 'library' in f.effects:
            f.summary.update(('trap','alias','visible write'))
        if 'input' in f.summary:
            f.summary.add('trap')
        if any(v.kind != 'scalar' for _,v in f.params):
            f.summary.add('alias')
        if any(v.writable for _,v in f.params):
            f.summary.add('visible write')
        scan(f.body, f.summary)
        pending, visited = [x for x,_,_ in f.calls], set()
        while pending:
            g = pending.pop()
            if g is f:
                f.summary.add('divergence')
                break
            if g.id not in visited:
                visited.add(g.id)
                pending.extend(x for x,_,_ in g.calls)
    changed = True
    while changed:
        changed = False
        for f in functions:
            for g,_,_ in f.calls:
                if not g.summary <= f.summary:
                    f.summary.update(g.summary)
                    changed = True
