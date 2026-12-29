"""Non-escaping, statically dispatched numeric closures with value capture."""
from dataclasses import replace
from .ir import Binding,Block
from .diagnostics import lookup,require
from .optimizer import substitute
from .parser import Node

def capture(c,name,params,body):
    # Limit to a straight-line expression. Capture each free scalar once.
    free={}
    def visit(n):
        if n.kind=='access':
            require(n.parts==(None,None),n.t,'Capture numeric locals, not storage.')
            if n.t.text!=params[0].text:free[n.t.text]=n.t
        elif n.kind=='call':
            require(n.t.text in ('float','sqrt','abs'),n.t,'Use numeric expressions inside a local function.')
        elif n.kind=='binary':
            require(n.t.text in ('+','-','*','/','%'),n.t,'Use arithmetic in a numeric function.')
        else:require(n.kind in ('literal','unary'),n.t,'Expected a numeric expression.')
        for child in n.parts:
            if isinstance(child,Node):visit(child)
    visit(body)
    arg,argtype=params
    require(argtype in ('int','float'),arg,'Use int or float here.')
    context={}
    for key,t in free.items():
        v=lookup(c.names,t,'captured local')
        require(v.kind=='scalar' and v.typ in ('int','float'),t,'Capture an integer or float.')
        context[key]=Binding('scalar',v.typ,c.temp(t,v.typ,v.name))
    param=c.fresh()
    context[arg.text]=Binding('scalar',argtype,param)
    old=c.names,c.current
    block=Block()
    c.names,c.current=context,block
    try:ty,result=c.value(body)
    finally:c.names,c.current=old
    require(ty in ('int','float') and all(op.op=='value' for op in block.ops),name,'Return a numeric expression.')
    v=Binding('closure',ty,c.fresh())
    v.template=argtype,param,block.ops,result
    c.bind(name,v)

def apply(c,v,a):
    require(len(a.parts)==1,a.t,'A local function takes one argument.')
    argtype,param,ops,result=v.template
    values={param:c.expect(a.parts[0],argtype)}
    for op in ops:
        fresh=c.fresh()
        c.current.ops.append(replace(op,dest=fresh,args=tuple(substitute(x,values) for x in op.args)))
        values[op.dest]=fresh
    return v.typ,substitute(result,values)
