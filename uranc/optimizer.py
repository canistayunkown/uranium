"""Conservative scheduling over checked operations, never over C text."""
import os
from dataclasses import replace
from .ir import Block, Expr, LoopPlan
from .effects import summarize
from .ranges import square_guard, count_guard
from .filters import filtered_count, remainder_index, histogram

PASSES = ('inline','schedule','local','kernel','fusion','bounds','grid','count','filter','buckets','histogram','byte-index','lookup','maintain','interval','stack','parallel','reduction','reuse')


def substitute(x, values):
    if isinstance(x, Expr):
        return replace(x, args=tuple(substitute(y, values) for y in x.args))
    return values.get(x,x)


def inline(unit, block):
    # Only straight-line, nonrecursive scalar helpers. Arguments already evaluated.
    out = []
    for ins in block.ops:
        x = ins.args[0]
        if ins.op == 'value' and isinstance(x, Expr) and x.op == 'call':
            f = unit.functions_by_id[x.args[0]]
            ops = f.body.ops
            if (not f.summary and len(ops) <= 16 and f.result == 'float'
                    and ops[-1].op == 'return' and all(i.op == 'value' and i.typ == 'float'
                    and (not isinstance(i.args[0], Expr) or i.args[0].op != 'call') for i in ops[:-1])):
                ids = {v.name:a for (_,v),a in zip(f.params,x.args[1:])}
                for i in ops[:-1]:
                    fresh = unit.fresh()
                    out.append(replace(i, dest=fresh, args=(substitute(i.args[0],ids),)))
                    ids[i.dest] = fresh
                ins = replace(ins,args=(substitute(ops[-1].args[0],ids),))
        out.append(ins)
    block.ops = out


def analyze(unit, loop):
    storage, idx = unit.rows[loop.dest]
    p = LoopPlan(storage)
    local = set()

    def visit(x, write=False):
        if isinstance(x, Expr):
            if x.op == 'field' and x.typ == 'float' and (x.args[0], x.args[2]) == (storage,idx):
                f = x.args[1]
                if write:
                    p.writes.add(f)
                else:
                    p.reads.add(f)
                    if f not in p.writes:
                        p.inputs.add(f)
            elif x.op in ('+','-','*','/','neg','fabs') and x.typ == 'float' and not write:
                for operand in x.args:
                    visit(operand)
            else:
                p.reason = 'unproven operation ' + x.op
        elif write:
            if x not in local:
                p.reason = 'external write'
        elif x not in local and x in unit.symbols:
            v = unit.symbols[x]
            if v.kind != 'scalar' or v.typ != 'float':
                p.reason = 'non-float capture'
            p.captures.add(x)

    for i in loop.args[2].ops:
        if i.op == 'value' and i.typ == 'float':
            visit(i.args[0])
            local.add(i.dest)
        elif i.op == 'assign':
            visit(i.args[1])
            visit(i.args[0], True)
        else:
            p.reason = 'control flow, checked operation or non-float data'
        if p.reason:
            break
    if not p.reason and not p.writes:
        p.reason = 'no dirty fields'
    return p


def optimize(unit, disabled, width, report, isolate):
    if width not in (0,8,16,32):
        raise ValueError('Choose width 8, 16 or 32.')
    summarize(unit.functions)
    enabled = set(PASSES) - set(disabled)
    if 'clang' not in os.getenv('CC','gcc').lower() and not os.getenv('URAN_TRY_COUNT'):
        try_scalar_count = False
    else:
        try_scalar_count = True
    events = []
    unit.kernels = []

    def event(ins, name, reason, **details):
        t = ins.token
        events.append(dict(file=t.file,line=t.line,column=t.col,operation=name,reason=reason,**details))
        unit.note(t, name + ' — ' + reason)

    def walk(block, lengths, ranges, facts, versioned=False):
        facts = facts.copy()
        ranges = ranges.copy()
        lengths = lengths.copy()
        out = []
        for ins in block.ops:
            a = ins.args
            if ins.op == 'value' and ins.typ=='int':
                x = a[0]
                if isinstance(x,str) and x in ranges and ins.dest not in unit.symbols:
                    ranges[ins.dest] = ranges[x]
                if ins.dest not in unit.symbols:
                    facts[ins.dest] = facts.get(x,x)
            if ins.op == 'value' and isinstance(a[0], Expr):
                x = a[0]
                if x.op in ('len','text_len'):
                    lengths[ins.dest] = x.args[0]
                if x.op in ('index','text_index'):
                    index, storage, _ = x.args
                    bucket = remainder_index(x, facts, unit.literal_lengths) if 'buckets' in enabled else None
                    if bucket is not None:
                        ins.args = (bucket,)
                        event(ins,'buckets','constant power-of-two remainder with signed negative-index check')
                    elif 'bounds' in enabled and ranges.get(index) == storage:
                        ins.args = (index,)
                        event(ins, 'bounds', 'removed by 0..len of same storage')
                    else:
                        event(ins, 'bounds', 'retained, disabled or no matching induction proof')
            if ins.op == 'each':
                calls = [i for i in a[2].ops if i.op=='value' and isinstance(i.args[0],Expr)
                         and i.args[0].op=='call']
                if 'inline' in enabled:
                    inline(unit,a[2])
                for call in calls:
                    applied = all(i is not call for i in a[2].ops)
                    event(call,'inline','inlined straight-line scalar helper' if applied else
                          'disabled or helper exceeds verified subset')
                ins.plan = analyze(unit, ins)
                p = ins.plan
                if (out and out[-1].op == 'each' and 'fusion' in enabled and not p.reason
                        and not out[-1].plan.reason and out[-1].plan.storage == p.storage):
                    prev = out[-1]
                    for op in a[2].ops:
                        prev.args[2].ops.append(replace(op,args=tuple(substitute(x,{ins.dest:prev.dest}) for x in op.args)))
                    prev.plan = analyze(unit,prev)
                    event(ins,'fusion','adjacent nontrapping traversals of the same binding')
                    continue
                event(ins,'each',p.reason or 'independent, no eligible preceding pass or fusion disabled',
                      storage=p.storage,reads=sorted(p.reads),writes=sorted(p.writes),captures=sorted(p.captures))
            if ins.op == 'for':
                inner = ranges.copy()
                if a[0] == 'INT64_C(0)' and a[1] in lengths:
                    inner[ins.dest] = lengths[a[1]]
                if not versioned:
                    for tag,proof in [('grid',lambda:square_guard(ins,facts,unit.symbols)),('count',lambda:count_guard(ins))]:
                        if tag in enabled and (tag != 'count' or try_scalar_count):
                            guard=proof()
                            if guard:
                                ins.guard=guard
                                event(ins,tag,'guarded fast path with checked fallback',guard=guard)
                                break
                walk(a[2], lengths, inner, facts, versioned or hasattr(ins,'guard'))
                if not versioned and 'histogram' in enabled and 'bounds' in enabled:
                    hist = histogram(ins,lengths.get(a[1]),unit)
                    if hist:
                        ins.histogram = hist
                        event(ins,'histogram','local counts, checked fallback for negative inputs and overflow',bins=hist[2])
                if (not versioned and 'filter' in enabled and 'count' in enabled
                        and a[1] in lengths and 'bounds' in enabled):
                    fast = filtered_count(ins,unit.symbols)
                    if fast:
                        ins.filtered = fast
                        event(ins,'filter','pure predicate and bounded increment, checked fallback')
                if not versioned and 'reduction' in enabled and 'interval' in enabled:
                    from .semantic import reduction
                    guard=reduction(ins,unit)
                    if guard:
                        ins.guard=guard
                        event(ins,'reduction','one bounded nonnegative add per iteration, checked fallback on overflow risk',guard=guard)
                body = a[2].ops
                if len(body) == 1 and body[0].op == 'each':
                    row = body[0]
                    p = row.plan
                    count = len(p.reads | p.writes)
                    if not p.reason and count <= 16 and 'schedule' in enabled:
                        # Budget about 128 double lanes across live columns.
                        w = width or max([8]+[v for v in (8,16,32) if v*count <= 128])
                        p.width = w if 'local' in enabled else -w
                        ins.plan = p
                        event(ins,'schedule',f'guarded groups of {w}, direct fallback for short ranges',
                              width=w,local=p.width>0,live_in=sorted(p.inputs),dirty=sorted(p.writes))
                    else:
                        event(ins,'schedule',p.reason or 'disabled or exceeds scratch budget')
                else:
                    event(ins,'schedule','not one isolated traversal, preserve observation order')
            else:
                for child in a:
                    if isinstance(child,Block):
                        walk(child,lengths,ranges,facts,versioned)
            out.append(ins)
        block.ops = out
        for i in out:
            if i.op == 'each' and not i.plan.reason:
                if isolate and 'kernel' in enabled:
                    i.plan.kernel = True
                    unit.kernels.append(i)
                    event(i,'kernel','isolated owned columns and scalar captures')
                else:
                    event(i,'kernel','inline direct path')

    from .semantic import analyze as semantic_analysis
    if unit.memory=='heap':enabled.difference_update(('stack','reuse'))
    graph=semantic_analysis(unit,enabled,event)
    if report is not None:report['ssa']=graph
    unit.parallel='parallel' in enabled
    for fn in unit.functions:
        walk(fn.body, {}, {}, {})
    from .indexplan import install
    if not unit.experimental:
        enabled.difference_update(('byte-index','lookup','maintain'))
    install(unit,event,enabled)
    from .memory import plan
    plan(unit,enabled,event,report)
    if report is not None:
        report.update(isolate=isolate,width=width,passes=sorted(enabled),loops=events,effects={f.id:sorted(f.summary) for f in unit.functions})
