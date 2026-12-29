"""Classify typed storage sites after scheduling. Never transform emitted text."""
from .ir import Block,Expr
from .ranges import visit,ZERO

def plan(unit,enabled,event,report):
    plans=[]
    unit.pooled=False
    for f in unit.functions:
        escapes={i.args[0] for i in visit(f.body) if i.op=='return' and getattr(i,'transfer',False)}
        def walk(block,repeat=None):
            for i in block.ops:
                if i.op in ('owner','alloc','file'):
                    kind='heap'
                    reason='scope exit or early return'
                    if i.op=='alloc':
                        if hasattr(i,'stack'):
                            kind='stack'
                            reason='literal bound and main frame budget'
                        elif (i.args[1]=='array' and repeat is not None and unit.memory!='heap'
                              and 'reuse' in enabled):
                            # Arrays cannot escape or be stored by a user function.
                            # Each distinct site has private backing in this activation.
                            i.pool='slot_'+i.dest
                            f.slots.append(i.pool)
                            unit.pooled=True
                            kind='reuse'
                            reason='loop-local, no escaping array type, clear before every reuse'
                    elif i.op=='owner':
                        kind=i.typ
                        if i.dest in escapes: reason='ownership transferred on return, other exits destroy locally'
                    info=dict(function=f.id,line=i.token.line,storage=i.dest,kind=kind,
                              escape=i.dest in escapes,reason=reason)
                    plans.append(info)
                    if kind=='reuse' or info['escape']:event(i,'memory',kind+' — '+reason)
                for sub in i.args:
                    if not isinstance(sub,Block):continue
                    next_loop=repeat
                    if i.op in ('for','while'):
                        # Automatic policy only pools known repeated loops. Explicit
                        # reuse also covers unknown trip counts, with lazy allocation.
                        if unit.memory=='reuse' or (i.op=='for' and i.args[0]==ZERO
                              and i.args[1].startswith('INT64_C(') and int(i.args[1][8:-1])>=4):
                            next_loop=i
                    walk(sub,next_loop)
        f.slots=[]
        walk(f.body)
    if report is not None:report['memory']=dict(strategy=unit.memory,sites=plans)
