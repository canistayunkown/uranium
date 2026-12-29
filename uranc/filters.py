"""Recognize a pure conditional count after bounds elimination.

Only compiler-generated short-circuit temporaries can be assigned by the
predicate. Eager operations are restricted to Uranium's total, non-observable
subset. Calls, checked arithmetic, remaining bounds checks and writes fail
closed. Keep a checked slow path for any potentially overflowing total.
"""
from dataclasses import replace
from .ir import Block, Expr
from .ranges import ZERO, ONE


def filtered_count(loop, symbols):
    lo, hi, body = loop.args
    if lo != ZERO or not body.ops or body.ops[-1].op != 'if':
        return None
    end = body.ops[-1]
    pred, yes, no = end.args
    if (no and no.ops) or len(yes.ops) != 2 or body.cleanup:
        return None
    old, add = yes.ops
    if old.op != 'value' or old.typ != 'int' or add.op != 'assign':
        return None
    counter, rhs = add.args
    if (not isinstance(counter, str) or counter not in symbols or
            not symbols[counter].writable or symbols[counter].kind != 'scalar' or
            old.args != (counter,) or not isinstance(rhs, Expr) or
            rhs.op != 'checked' or rhs.args[:3] != ('add',old.dest,ONE)):
        return None
    flat = Block()
    defined = {}
    def safe(x):
        if isinstance(x, str):
            if x == counter:
                return False
            if x in defined or x == loop.dest:
                return True
            if x in symbols:
                return symbols[x].kind == 'scalar' and symbols[x].typ in ('int','float','bool')
            # Only literal forms emitted by the front end. Opaque I/O leaves
            # and free-form C expressions are ineligible.
            return (x in ('true','false','INT64_MIN') or x.startswith(('INT64_C(', '0x')))
        if not isinstance(x, Expr):
            return False
        if x.op in ('element','field','byte'):
            # The original index check has already been removed by the
            # same-storage induction proof, or it will fail this whitelist.
            return x.args[-1] in defined
        if x.op in ('==','!=','<','>','<=','>=','+','-','*','neg','fabs','convert'):
            return all(safe(y) for y in x.args)
        return False

    def flatten(ops):
        for inst in ops:
            if inst.op == 'value' and inst.typ in ('bool','float','int'):
                if not safe(inst.args[0]):
                    return False
                defined[inst.dest] = inst.typ
                flat.ops.append(inst)
            elif inst.op == 'if' and inst.args[2] is None:
                # Such a block ends in temp = rhs. A user if has an else
                # Block (possibly empty), never None.
                condition, right, _ = inst.args
                if not right.ops or right.cleanup:
                    return False
                last = right.ops[-1]
                if last.op != 'assign':
                    return False
                dst, value = last.args
                if (not isinstance(dst,str) or dst in symbols or
                        defined.get(dst) != 'bool' or condition not in (dst,'!'+dst)):
                    return False
                if not flatten(right.ops[:-1]) or not safe(value):
                    return False
                combine = '&' if condition == dst else '|'
                flat.ops.append(replace(last,args=(dst,Expr(combine,(dst,value),'bool'))))
            else:
                return False
        return True

    if not flatten(body.ops[:-1]) or counter in defined or defined.get(pred) != 'bool':
        return None
    guard = f'({hi} >= 0 && {counter} <= INT64_MAX - {hi})'
    return guard, counter, flat, pred


def remainder_index(expr, facts, literal_lengths):
    """A power-of-two remainder used as an index. Keep the negative trap."""
    index, storage, site = expr.args
    prev = facts.get(index)
    if not isinstance(prev,Expr) or prev.op != 'checked':
        return None
    op, value, divisor, _ = prev.args
    length = literal_lengths.get(storage,0)
    if op != 'mod' or not length or length & (length-1):
        return None
    if divisor != f'INT64_C({length})':
        return None
    return Expr('bucket',(value,length-1,site),'int')


def histogram(loop, source, unit):
    """Prove the loop is a pure map from a read-only input to a small fixed
    histogram. Scratch updates can be abandoned without observable changes.
    """
    lo, hi, body = loop.args
    if lo != ZERO or not source or not body.ops or body.cleanup:
        return None
    final = body.ops[-1]
    if final.op != 'assign':
        return None
    target, add = final.args
    if not isinstance(target,Expr) or target.op != 'element' or target.typ!='int':
        return None
    dest, bucket = target.args
    size = unit.literal_lengths.get(dest)
    if (dest == source or not size or size > 512 or size & (size-1)
            or not isinstance(add,Expr) or add.op!='checked'
            or add.args[0]!='add' or add.args[2]!=ONE):
        return None
    defs = {}
    for op in body.ops[:-1]:
        if op.op != 'value' or op.typ!='int':
            return None
        val = op.args[0]
        if isinstance(val,str):
            if val==loop.dest:
                typ='index'
            elif val in defs:
                typ=defs[val]
            else:
                return None
        elif isinstance(val, Expr):
            a = val.args
            if val.op in ('byte','element') and a[0]==source and defs.get(a[1])=='index':
                typ = 'byte' if val.op=='byte' else 'word'
            elif val.op=='checked' and a[0]=='mod' and a[2]==f'INT64_C({size})' and defs.get(a[1]) in ('word','byte'):
                typ='remainder'
            elif val.op=='bucket' and a[1]==size-1 and defs.get(a[0]) in ('word','byte'):
                typ='bin'
            elif val.op=='index' and a[1]==dest and size==256 and defs.get(a[0])=='byte':
                typ='bin'
            elif val == target and defs.get(bucket)=='bin':
                typ='old'
            else:
                return None
        else:
            return None
        defs[op.dest]=typ
    if defs.get(add.args[1])!='old' or defs.get(bucket)!='bin':
        return None
    is_text=unit.symbols[source].typ=='text'
    return source, dest, size, is_text
