"""Version selected loops with a sufficient range proof and an exact slow path."""
from dataclasses import replace
from .ir import Block, Expr

ZERO='INT64_C(0)'
ONE='INT64_C(1)'


def visit(block):
    for op in block.ops:
        yield op
        for arg in op.args:
            if isinstance(arg,Block):
                yield from visit(arg)


def count_guard(loop):
    """At most one conditional unit increment per iteration. No other writers."""
    lo,hi,body=loop.args
    if lo != ZERO:
        return
    ops=list(visit(body))
    if any(i.op not in ('value','assign','if') for i in ops):
        return
    if any(isinstance(x,Expr) and x.op=='call' for i in ops for x in i.args):
        return
    candidates=[i for i in ops if i.op=='assign' and isinstance(i.args[1],Expr)
                and i.args[1].op=='checked' and i.args[1].args[0]=='add' and i.args[1].args[2]==ONE]
    if len(candidates)!=1:
        return
    inc=candidates[0]
    target,x=inc.args
    if not isinstance(target,str) or any(i.dest==target for i in ops):
        return
    if any(i is not inc and i.op=='assign' and i.args[0]==target for i in ops):
        return
    if not any(i.dest==x.args[1] and i.op=='value' and i.args[0]==target for i in ops):
        return
    if any(i.op=='assign' and i.args[0]==x.args[1] for i in ops):
        return
    inc.fast=Expr('+',(x.args[1],ONE),'int')
    return f'({hi} >= 0 && {target} <= INT64_MAX - {hi})'


def square_guard(loop, facts, symbols):
    """Prove row*stride+col and four axial neighbours within a square.

    A signed stride in [3, floor(sqrt(INT64_MAX))] bounds every intermediate.
    The fast branch also checks actual storage extents. A failed proof falls
    through to the original operations before touching any element.
    """
    def limit(lo,hi,defs):
        end=defs.get(hi,hi)
        if lo==ZERO and isinstance(end,str):
            return end,0
        if lo==ONE and isinstance(end,Expr) and end.op=='checked':
            op,left,right,_=end.args
            if op=='sub' and right==ONE:
                return defs.get(left,left),1
        return None,None

    n,margin=limit(*loop.args[:2],facts)
    if n not in symbols or symbols[n].writable or symbols[n].typ!='int':
        return
    changes=[]
    stores=set()
    def scan(body,coords,defs):
        defs=defs.copy()
        for i in body.ops:
            if i.op=='for':
                bound,pad=limit(*i.args[:2],defs)
                if bound!=n or pad!=margin:
                    return False
                if not scan(i.args[2],coords|{i.dest},defs):
                    return False
            elif i.op=='value':
                x=i.args[0]
                if i.typ!='int':
                    continue
                if i.dest in symbols and symbols[i.dest].writable:
                    return False
                if not isinstance(x,Expr):
                    defs[i.dest]=defs.get(x,x)
                elif x.op=='checked':
                    op,a,b,_=x.args
                    left,right=defs.get(a,a),defs.get(b,b)
                    if op=='mul' and left in coords and right==n:
                        defs[i.dest]='product'
                    elif op=='add' and left=='product' and right in coords:
                        defs[i.dest]='cell'
                    elif margin and left=='cell' and right in (ONE,n) and op in ('sub','add'):
                        defs[i.dest]='neighbor'
                    elif margin and left==n and right==ONE and op=='sub':
                        defs[i.dest]=x
                    else:
                        return False
                    changes.append((i,Expr({'sub':'-','add':'+','mul':'*'}[op],(a,b),'int')))
                elif x.op=='index':
                    idx,storage,_=x.args
                    if defs.get(idx) not in ('cell','neighbor'):
                        return False
                    stores.add(storage)
                    changes.append((i,idx))
                else:
                    return False
            elif i.op!='assign':
                return False
        return True
    if not scan(loop.args[2],{loop.dest},facts) or not stores:
        return
    for i,expr in changes:
        i.fast=expr
    return ' && '.join([f'{n} >= 3',f'{n} <= INT64_C(3037000499)']+
                      [f'{storage}_n >= {n}*{n}' for storage in sorted(stores)])
