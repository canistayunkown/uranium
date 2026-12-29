"""Research pass for repeated, independent byte comparisons in main.

All decisions use checked IR. We only specialize a known-zero counter, on
an immutable text binding outside the outer loop. No rewriting of C text.
"""
from dataclasses import dataclass
from .ir import Expr
from .ranges import ZERO

@dataclass(frozen=True)
class Plan:
    name: str
    source: str
    bound: str
    op: str
    count: str

FLIP={'<':'>','<=':'>=','>':'<','>=':'<=','==':'==','!=':'!='}


def select(unit, outer, visible):
    """Return one direct, fully captured scan or decline."""
    if outer.op != 'for' or outer.args[0] != ZERO or hasattr(outer,'guard') or hasattr(outer,'plan'):
        return
    ops=outer.args[2].ops
    loops=[i for i in ops if i.op=='for']
    if len(loops)!=1 or any(i.op not in ('value','assign','for') for i in ops):
        return
    inner=loops[0]
    if not hasattr(inner,'filtered') or inner.args[0]!=ZERO:
        return
    _,counter,flat,pred=inner.filtered
    # No intervening write to count. No unknown effect before or after a scan.
    before={}
    reached=False
    for inst in ops:
        if inst is inner:
            reached=True
            continue
        if inst.op=='assign':
            if not reached or not isinstance(inst.args[0],Expr) or inst.args[0].op!='element':
                return
        for val in inst.args:
            if isinstance(val,Expr) and val.op not in ('text_len','byte','element','index','text_index'):
                return
            if isinstance(val,str) and not (val in unit.symbols or val in before or
                                            val in visible or val==ZERO or val==outer.dest):
                return
        if inst.op=='value':
            before[inst.dest]=inst.args[0]
    length=before.get(inner.args[1])
    if not isinstance(length,Expr) or length.op!='text_len' or before.get(counter)!=ZERO:
        return
    source=length.args[0]
    sym=unit.symbols.get(source)
    if source not in visible or not sym or sym.typ!='text' or sym.writable:
        return
    # Trace aliases of the byte, induction variable, and outside integer
    # binding. Other expressions and any additional conditional logic decline.
    defs={inner.dest:('index',)}
    for inst in flat.ops:
        if inst.op!='value':
            return
        x=inst.args[0]
        if isinstance(x,str):
            d=defs.get(x)
            if d is None:
                slot=unit.symbols.get(x)
                if not slot or slot.typ!='int' or slot.kind!='scalar' or x==counter:
                    return
                d=('limit',x)
        elif isinstance(x,Expr) and x.op=='byte':
            if x.args[0]!=source or defs.get(x.args[1])!=('index',):
                return
            d=('byte',)
        elif isinstance(x,Expr) and x.op in FLIP:
            lhs,rhs=(defs.get(a) for a in x.args)
            if not lhs or not rhs:
                return
            if lhs[0]=='byte' and rhs[0]=='limit':
                d=('test',x.op,rhs[1])
            elif rhs[0]=='byte' and lhs[0]=='limit':
                d=('test',FLIP[x.op],lhs[1])
            else:
                return
        else:
            return
        defs[inst.dest]=d
    result=defs.get(pred)
    if not result or result[0]!='test':
        return
    _,op,limit=result
    if limit not in visible and limit not in before and limit!=outer.dest:
        return
    return inner, Plan('idx_'+outer.dest,source,limit,op,counter)


def answer_code(inst, emit):
    p=inst.use_prefix
    name=p.name
    low=f'{name}[lo]'
    high=f'{name}[hi]'
    end=f'{name}[256]'
    rhs={'<':low,'<=':high,'>':f'{end}-{high}','>=':f'{end}-{low}',
         '==':f'{high}-{low}','!=':f'{end}-({high}-{low})'}[p.op]
    emit(f'if ({name}_use) {{')
    emit(f'    int64_t limit={p.bound};')
    emit('    int lo = limit < 0 ? 0 : (limit >= 256 ? 256 : (int)limit);')
    emit('    int hi = limit < 0 ? 0 : (limit >= 255 ? 256 : (int)limit+1);')
    emit(f'    {p.count} = {rhs};')
    emit('} else {')


def lookup_candidate(unit,outer,visible):
    """No mutable alias can reach the owner in this closed straight-line region."""
    if outer.args[0]!=ZERO or hasattr(outer,'guard') or hasattr(outer,'plan'):
        return
    hit=None
    for ins in outer.args[2].ops:
        if ins.op=='assign':
            if not isinstance(ins.args[0],Expr) or ins.args[0].op!='element':
                return
        elif ins.op!='value':
            return
        for x in ins.args:
            if isinstance(x,Expr):
                if x.op=='library':
                    if x.args[0]=='first_index' and ins.op=='value' and hit is None:
                        hit=ins
                    elif x.args[0]!='item':
                        return
                elif x.op not in ('index','element','text_index','byte','field'):
                    return
            elif not isinstance(x,str):
                return
    if hit:
        src=hit.args[0].args[1]
        if src in visible and unit.symbols[src].kind=='list':
            return hit


def install(unit,event,enabled):
    from .ranges import visit
    unit.extra=[]
    unit.maintain='maintain' in enabled
    scratch=18440 if unit.policy=='wide' else 10248
    header='wide.h' if unit.policy=='wide' else 'prefix.h'
    policy={'wide':'8 stripes and at least 4 queries','guard':'at least 8 queries','striped':'at least 4 queries',
            'sample':'4+ queries, sample 64 pairs below 10 queries and scan if most repeat'}[unit.policy]
    for fn in unit.functions:
        visible=set()
        for op in visit(fn.body):
            if op.op=='value' and isinstance(op.args[0],Expr) and op.args[0].op=='library' and op.args[0].args[0]=='below':
                event(op,'below','below on an exclusively owned list. Track replacements. Rescan after push, a batch hint over 10% or a new threshold. No temporary table, cache fields stored in the list.'
                      if unit.maintain else 'below scans every item, no scratch. Use --experimental to track replacements.',scratch_bytes=0)
        if fn.id!='main':
            continue
        for outer in fn.body.ops:
            if outer.op=='for':
                candidate=select(unit,outer,visible)
                if candidate:
                    inner,plan=candidate
                    if 'byte-index' in enabled:
                        outer.build_prefix=inner.use_prefix=plan
                        if header not in unit.extra:
                            unit.extra.append(header)
                        event(inner,'byte-index',f'count immutable bytes into a zeroed counter over every row. Prefix table or scan. 4096+ bytes, {policy}. {scratch} scratch bytes. Scan if over budget or allocation fails.',
                              operator=plan.op,scratch_bytes=scratch,budget=unit.budget,policy=unit.policy,storage=plan.source)
                    else:
                        event(inner,'scan','repeated byte scan, 0 scratch bytes. Indexing disabled. Use --experimental.')
                elif any(i.op=='for' for i in outer.args[2].ops):
                    event(outer,'scan','scan, 0 scratch bytes. An index requires a complete pure comparison on immutable bytes, fresh zero counter, proven bounds and no other effects.')
                hit=lookup_candidate(unit,outer,visible)
                if hit is not None:
                    if 'lookup' in enabled:
                        _,src,key,site=hit.args[0].args
                        name='table_'+outer.dest
                        outer.table=(name,src)
                        hit.args=(Expr('cached',(name,src,key,site),'int'),)
                        if 'first.h' not in unit.extra:
                            unit.extra.append('first.h')
                        event(hit,'lookup',f'first matching row, list unchanged throughout. 64+ rows and 8+ probes. Table costs 8 bytes per key in span up to {unit.budget} bytes. Scan on wide keys or allocation failure.',
                              budget=unit.budget,scratch_bytes='8 * (max - min + 1)',storage=src)
                    else:
                        event(hit,'scan','first match scan, 0 scratch bytes. Use --experimental to try a bounded table.')
                elif any(isinstance(v,Expr) and v.op=='library' and v.args[0]=='first_index'
                         for i in visit(outer.args[2]) for v in i.args):
                    event(outer,'scan','first match scan, 0 scratch bytes. Table declined. List may change or loop has unknown effects.')
            if outer.op in ('file','value','size','owner'):
                visible.add(outer.dest)


def start_code(inst,unit,emit):
    if hasattr(inst,'build_prefix'):
        p=inst.build_prefix
        scratch=18440 if unit.policy=='wide' else 10248
        number={'sample':0,'guard':1,'striped':2,'wide':3}[unit.policy]
        emit('{')
        emit(f'int64_t *{p.name}=rt_prefix_build({p.source},{inst.args[1]},{number},{unit.budget});')
        emit(f'bool {p.name}_use = {p.name} != NULL;')
        if unit.trace:
            emit(f'fprintf(stderr,"line {inst.token.line} byte count: %s\\n",{p.name}_use?"prefix {scratch} bytes":"scan");')
    if hasattr(inst,'table'):
        name,src=inst.table
        emit('{')
        emit(f'rt_table {name}=rt_prepare(&{src},{inst.args[1]},{unit.budget});')
        if unit.trace:
            emit(f'fprintf(stderr,"line {inst.token.line} first match: %s, %llu bytes\\n",{name}.slots?"table":"scan",(unsigned long long)({name}.slots?8*({name}.span+1):0));')


def end_code(inst,emit):
    if hasattr(inst,'use_prefix'):
        emit('}')
    if hasattr(inst,'build_prefix'):
        emit(f'free({inst.build_prefix.name});')
        emit('}')
    if hasattr(inst,'table'):
        emit(f'free({inst.table[0]}.slots);')
        emit('}')
