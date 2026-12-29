"""Resolve types and permissions, lowering expressions into sequenced operations."""
import math
import json
from pathlib import Path
from copy import copy
from dataclasses import replace
from .lexer import TYPES
from .diagnostics import Problem, require, lookup, same, Token
from .ir import Binding, Instruction, Block, Expr
from . import effects, cgen, library, closures
from .source import project


def record(mod, token):
    decl = mod.resolve(token)
    require(decl.kind == 'struct', token, 'Use a struct name here.')
    return decl.id


def whole(a):
    return a.kind == 'access' and a.parts == (None, None)


class Checker:
    def __init__(self, decls):
        self.depth = 0
        self.library=False
        self.search=False
        self.headers=set()
        self.records = {}
        self.functions = []
        self.notes = ['Checks: integer overflow and division, allocation sizes and indexes. '
                      'Serial by default. Independent each loops can use --threads. Traps, recursion and dependencies may prevent SIMD.']
        self.counter = 0
        self.sites = {}
        self.symbols = {}
        self.rows = {}
        self.literal_lengths = {}
        self.functions_by_id = {}
        self.enums={}
        for d in list(decls):
            if d.kind=='enum':
                labels={}
                for j,t in enumerate(d.parts[0]):
                    require(t.text not in labels,t,'Duplicate variant.')
                    labels[t.text]=j
                self.enums[d.id]=labels
                continue
            if getattr(d,'generic',None):
                params,ret,body=d.parts
                require(d.id!='main' and params and ret==d.generic and
                        all(t.text==d.generic and not b and not e for _,t,b,e in params),
                        d.t,'A numeric generic takes one or more T values and returns T.')
                d.variants={}
                for typ in ('int','float'):
                    clone=copy(d)
                    clone.id='generic_'+d.id+'_'+typ
                    clone.generic=None
                    clone.parts=([(p,replace(t,text=typ),b,e) for p,t,b,e in params],typ,body)
                    d.variants[typ]=clone
                    decls.append(clone)
        for d in decls:
            if d.kind=='enum' or getattr(d,'generic',None):continue
            if d.kind == 'struct':
                fields = {}
                for t, typ in d.parts[0]:
                    require(t.text not in fields, t, 'Duplicate field. Rename it.')
                    require(typ != 'text',t,'Keep text in a local or parameter in this preview.')
                    fields[t.text] = typ
                self.records[d.id] = fields
                self.note(d.t, d.t.text + ' fields: ' + ', '.join(f'{k} {v}' for k,v in fields.items()))
            else:
                self.functions.append(d)
                self.functions_by_id[d.id] = d
                params, d.result, _ = d.parts
                if d.result in library.OWNERS:
                    self.library=True
                    library.require_header(self,d.result)
                require(d.id != 'main' or (not params and d.result == 'void'), d.t, 'Use fn main() { ... }.')
                d.params, d.effects, d.calls = [], set(), []
                for p, token, batch, edit in params:
                    scalar = token.text in TYPES
                    if batch == 'array':
                        require(scalar and token.text != 'text', token, 'Use array int, array float or array bool.')
                        typ, kind = token.text, 'array'
                    else:
                        require(not scalar or not (batch or edit), token, 'Use edit with a record, array or batch.')
                        typ = token.text if scalar else record(d.module, token)
                        kind = 'scalar' if scalar else 'batch' if batch else 'record'
                    if edit or kind != 'scalar':
                        d.effects.add('edit' if edit else 'non-scalar parameter')
                    d.params.append((p, Binding(kind, typ, self.fresh(), edit)))
        for fn in self.functions:
            self.fn = fn
            self.names = {}
            self.inside = False
            for p, binding in fn.params:
                if binding.kind == 'record' and binding.writable:
                    binding = Binding('record', binding.typ, '(*' + binding.name + ')', True)
                self.bind(p, binding)
            fn.body = self.block(fn.parts[2])
            require(fn.result == 'void' or fn.body.returns, fn.t, 'Return a value on every path through this function.')
        effects.verify(self.functions)

    def note(self, t, msg):
        self.notes.append(f'{Path(t.file).name}:{t.line}  {msg}')

    def site(self, t):
        return self.sites.setdefault(t, len(self.sites)+1)

    def fresh(self):
        self.counter += 1
        return f'r_{self.counter}'

    def bind(self, t, binding):
        require(t.text not in self.names and t.text not in self.fn.module.imports, t,
                f"'{t.text}' is already in use. Choose another name.")
        self.names[t.text] = binding
        self.symbols[binding.name] = binding

    def emit(self, op, t, *args, typ='void', dest=''):
        self.current.ops.append(Instruction(op, t, args, typ, dest))
        return dest

    def temp(self, t, typ, expr):
        return self.emit('value', t, expr, typ=typ, dest=self.fresh())

    def block(self, body):
        old, names = getattr(self, 'current', None), self.names.copy()
        self.depth += 1
        b = self.current = Block()
        for a in body:
            require(not b.returns, a.t, 'This line cannot run after return. Move it earlier.')
            b.returns = bool(self.statement(a))
        self.depth -= 1
        self.current, self.names = old, names
        return b

    def access(self, a, write=False):
        t = a.t
        require(a.kind == 'access', t, 'Assign to a variable or field.')
        v = lookup(self.names, t, 'variable')
        ix, field = a.parts
        if write:
            require(v.writable, t, f"'{t.text}' is read-only. Use var or edit.")
            require(not self.inside or v.local, t, 'Each row must be independent. Use a for loop to change an outer value.')
        require(v.kind!='closure',t,'Call this local function with a numeric argument.')
        require(v.kind not in library.OWNERS,t,'Use a collection or reader function instead of copying the owner.')
        name = v.name
        if v.typ == 'text' and v.kind == 'scalar' and ix is not None:
            require(not write and not field,t,'Text bytes are read-only integers.')
            index = self.temp(t,'int',Expr('text_index',(self.expect(ix,'int'),name,self.site(t)),'int'))
            return 'int', Expr('byte',(name,index),'int')
        if v.kind in ('batch', 'array'):
            require(not self.inside, t, 'Only access the current row inside each. Use for to read neighbors.')
            require(ix is not None, t, 'Use an index or pass the whole storage as a view.')
            index = self.temp(t, 'int', Expr('index', (self.expect(ix, "int"), name, self.site(t)), 'int'))
            if v.kind == 'array':
                require(not field, t, 'Remove the field from this scalar array element.')
                return v.typ, Expr('element', (name, index), v.typ)
        else:
            require(ix is None, t, 'Only index an array or batch.')
        if v.kind == 'scalar':
            require(not field, t, 'Remove the field from this scalar.')
            return v.typ, name
        if v.kind == 'record' and not field:
            return v.typ, name
        require(field, t, 'Choose a field with a dot. Rows cannot escape.')
        typ = lookup(self.records[v.typ], field, 'field')
        if v.kind == 'record':
            return typ, Expr('member', (name, field.text), typ)
        if v.kind == 'row':
            name, index = self.rows[name]
        return typ, Expr('field', (name, field.text, index), typ)

    def expect(self, a, typ):
        got, x = self.value(a)
        same(a.t, typ, got)
        return x

    def value(self, a):
        typ, expr = self.expression(a)
        require(typ != 'void', a.t, 'Use a void call as its own statement.')
        require(typ not in library.OWNERS,a.t,'Bind the returned owner directly with var.')
        if a.kind == 'literal':
            return typ, expr
        return typ, self.temp(a.t, typ, expr)


    def binary(self, t, op, left, right):
        k, x = left
        same(t, k, right[0])
        y = right[1]
        if k in self.enums:
            require(op in ('==','!='),t,'Enums support equality only.')
            return 'bool',Expr(op,(x,y),'bool')
        require(k in TYPES, t, 'Use scalar operands.')
        if k == 'text':
            require(op in ('==','!='), t,'Compare text with == or !=.')
            return 'bool',Expr('eq_text' if op == '==' else 'ne_text',(x,y),'bool')
        if op in ('==', '!=', '<', '<=', '>', '>='):
            require(k != 'bool' or op in ('==', '!='), t, 'Booleans only support equality.')
            return 'bool', Expr(op, (x, y), 'bool' if op in ('==','!=','>','<','>=','<=') else 'float')
        require(k in ('int', 'float'), t, 'Arithmetic needs two numbers.')
        if k == 'int':
            fn = {'+': 'add', '-': 'sub', '*': 'mul', '/': 'div', '%': 'mod'}[op]
            return k, Expr('checked', (fn, x, y, self.site(t)), 'int')
        require(op != '%', t, 'Remainder needs two integers.')
        return k, Expr(op, (x, y), 'bool' if op in ('==','!=','>','<','>=','<=') else 'float')

    def expression(self, a):
        t, p = a.t, a.parts
        s = t.text
        if a.kind == 'literal':
            if s in ('true', 'false'):
                return 'bool', s
            if s.startswith('"'):
                return 'text', 'RT_LITERAL(' + c_string(t) + ')'
            if '.' in s:
                require(math.isfinite(float(s)), t, 'Float literal is out of range.')
                return 'float', float(s).hex()
            digits = s.lstrip('0') or '0'
            require(len(digits) <= 19 and int(digits) < 2**63, t, 'Integer literal exceeds 64 bits.')
            return 'int', 'INT64_C(' + digits + ')'
        if a.kind == 'access':
            ix,field=p
            if field and ix is None and s not in self.names:
                enum=self.fn.module.decls.get(s)
                if enum and enum.kind=='enum':
                    value=lookup(self.enums[enum.id],field,'variant')
                    return enum.id,'INT64_C('+str(value)+')'
            return self.access(a)
        if a.kind == 'unary':
            if s == 'not':
                return 'bool', f'(!{self.expect(p[0], "bool")})'
            if p[0].kind == 'literal' and p[0].t.text.lstrip('0') == str(2**63):
                return 'int', 'INT64_MIN'
            k, v = self.value(p[0])
            require(k in ('int', 'float'), t, 'Negation needs a number.')
            return k, (Expr('checked', ('sub', '0', v, self.site(t)), 'int') if k == 'int' else Expr('neg', (v,)))
        if a.kind == 'binary':
            if s in ('and', 'or'):
                x = self.temp(t, 'bool', self.expect(p[0], 'bool'))
                parent = self.current
                right = self.current = Block()
                self.emit('assign', t, x, self.expect(p[1], 'bool'))
                self.current = parent
                self.emit('if', t, x if s == 'and' else '!' + x, right, None)
                return 'bool', x
            return self.binary(t, s, self.value(p[0]), self.value(p[1]))

        require(a.kind == 'call', t, 'Use named fields in constructors and edit only in calls.')
        if s in self.names and self.names[s].kind=='closure':
            return closures.apply(self,self.names[s],a)
        if s in library.SIG and s not in self.fn.module.decls:
            return library.lower(self,a)
        if s == 'read_file' and s not in self.fn.module.decls:
            raise Problem(t, 'Use let data = read_file(path) directly inside main.')
        if s in ('find','contains','slice','arg_text') and s not in self.fn.module.decls:
            arity = 3 if s == 'slice' else 2
            require(len(p) == arity,t,f'{s} expects {arity} arguments.')
            if s == 'arg_text':
                require(self.fn.id == 'main' and not self.inside,t,'Read arguments in main outside each.')
                self.fn.effects.add('input')
                return 'text', Expr(s,(self.expect(p[0],'int'),self.expect(p[1],'text'),self.site(t)),'text')
            if s in ('find','contains'):self.search=True
            base = self.expect(p[0],'text')
            if s == 'slice':
                return 'text',Expr(s,(base,self.expect(p[1],'int'),self.expect(p[2],'int'),self.site(t)),'text')
            typ = 'bool' if s == 'contains' else 'int'
            return typ,Expr(s,(base,self.expect(p[1],'text')),typ)
        if s in ('len', 'float', 'sqrt', 'abs'):
            require(len(p) == 1, t, f'{s} needs one argument.')
            x = p[0]
            if s == 'len':
                if whole(x):
                    v = lookup(self.names, x.t, 'storage')
                    if v.kind in ('batch','array'):
                        return 'int', Expr('len', (v.name,), 'int')
                    if v.kind == 'scalar' and v.typ == 'text':
                        return 'int', Expr('text_len',(v.name,),'int')
                    raise Problem(t,'len needs an array, batch or text.')
                typ, item = self.value(x)
                require(typ == 'text',t,'len needs an array, batch or text.')
                return 'int',Expr('text_len',(item,),'int')
            if s == 'float':
                return 'float', Expr('convert', (self.expect(x, 'int'),))
            return 'float', Expr('sqrt' if s == 'sqrt' else 'fabs', (self.expect(x, 'float'),))
        if s in ('arg', 'seconds', 'read_int'):
            require(not self.inside and self.fn.id == 'main' and len(p) == (2 if s == 'arg' else 0),
                    t, f'Use {s} in main outside each with {2 if s == "arg" else 0} arguments.')
            self.fn.effects.add('time' if s == 'seconds' else 'input')
            if s == 'seconds':
                return 'float', Expr('clock',(), 'float')
            if s == 'read_int':
                return 'int', Expr('input_int',(self.site(t),),'int')
            return 'int', Expr('argument',(self.expect(p[0],"int"),self.expect(p[1],"int"),self.site(t)),'int')
        d = self.fn.module.resolve(t)
        require(d.kind!='enum',t,'Use the enum name followed by a variant.')
        if getattr(d,'generic',None):
            require(len(p)==len(d.parts[0]),t,'Wrong number of generic arguments.')
            ty,first=self.value(p[0])
            require(ty in d.variants,t,'Use int or float arguments of the same type.')
            fn=d.variants[ty]
            args=[first]+[self.expect(x,ty) for x in p[1:]]
            self.fn.calls.append((fn,t,self.inside))
            return ty,Expr('call',(fn.id,*args),ty)
        if d.kind == 'struct':
            fields = self.records[d.id]
            values = {}
            for x in p:
                require(x.kind == 'named', x.t, 'Name each field, for example x: 1.0.')
                typ = lookup(fields, x.t, 'field')
                require(x.t.text not in values, x.t, 'Duplicate field. Supply it once.')
                values[x.t.text] = self.expect(x.parts[0], typ)
            missing = fields.keys() - values.keys()
            require(not p or not missing, t, 'Supply missing fields: ' + ', '.join(sorted(missing)))
            init = ', '.join(f'.m_{k} = {v}' for k,v in values.items()) or '0'
            return d.id, '{' + init + '}'
        require(d.id != 'main', t, 'The entry point cannot be called.')
        require(len(p) == len(d.params), t, f'{s} needs {len(d.params)} argument(s).')
        effects.exclusive(p)
        self.fn.calls.append((d, t, self.inside))
        args = []
        for x, (_, param) in zip(p, d.params):
            require((x.kind == 'edit') == param.writable, x.t,
                    'Add edit before a mutable whole binding.' if param.writable else 'Remove edit here.')
            if param.writable or param.kind in ('batch','array'):
                require(not self.inside, x.t, 'Use scalar arguments inside each.')
                require(whole(x) or x.kind == 'edit', x.t, 'Pass a whole binding.')
                v = lookup(self.names, x.t, 'variable')
                require(v.kind == param.kind, x.t, f'Pass a whole {param.kind}.')
                same(x.t, param.typ, v.typ)
                require(not param.writable or v.writable, x.t, 'Cannot edit read-only data. Use var or edit.')
                if param.kind == 'array':
                    args.extend((v.name + '_n',v.name))
                elif param.kind == 'batch':
                    args.append(v.name + '_n')
                    args.extend(v.name + '_m_' + f for f in self.records[v.typ])
                else:
                    args.append('&' + v.name)
            else:
                args.append(self.expect(x, param.typ))
        return d.result, Expr('call', (d.id, *args), d.result)

    def statement(self, a):
        k, t, p = a.kind, a.t, a.parts
        if k=='closure':
            require(not self.inside,t,'Declare the function outside each.')
            closures.capture(self,t,*p)
            return
        if k in ('let', 'var'):
            val = p[0]
            if whole(val) and val.t.text in self.names and self.names[val.t.text].kind=='closure':
                require(k=='let',t,'Bind a local function with let.')
                self.bind(t,self.names[val.t.text])
                return
            if val.kind=='call' and ('.' in val.t.text or val.t.text in self.fn.module.decls) and not (val.t.text in self.names and self.names[val.t.text].kind=='closure'):
                target=self.fn.module.resolve(val.t)
                if getattr(target,'result',None) in library.OWNERS:
                    require(k=='var' and not self.inside,t,'Use var to receive an owner outside each.')
                    ty,expr=self.expression(val)
                    library.bind_owner(self,t,k,val,ty,expr)
                    return
            if library.declare(self,t,k,val):
                return
            if val.kind == 'call' and val.t.text == 'read_file' and 'read_file' not in self.fn.module.decls:
                require(k == 'let' and self.depth == 1 and self.fn.id == 'main' and len(val.parts)==1,
                        t,'Use let data = read_file(path) directly inside main.')
                path = self.expect(val.parts[0],'text')
                name = self.fresh()
                self.emit('file',val.t,path,self.site(val.t),typ='text',dest=name)
                self.current.cleanup.append('(void*)'+name+'.data')
                self.bind(t,Binding('scalar','text',name,False))
                self.fn.effects.update(('input','allocation'))
                return
            typ, x = self.value(val)
            require(typ not in library.VALUES or k=='let',t,'Use let for a temporary view or result.')
            require(typ != 'text' or k == 'let', t, 'Use let for immutable text.')
            name = self.temp(t, typ, x)
            self.bind(t, Binding('scalar' if typ in TYPES or typ in library.VALUES or typ in self.enums else 'record', typ, name, k == 'var', self.inside))
        elif k in ('batch', 'array'):
            decl, rec, size = p
            require(not self.inside and decl == 'var', t, 'Allocate with var outside each.')
            self.fn.effects.add('allocation')
            typ = record(self.fn.module, rec) if k == 'batch' else rec
            require(typ != 'text',t,'Text arrays are not supported yet.')
            name = self.fresh()
            n = self.expect(size, 'int')
            self.bind(t, Binding(k, typ, name, True))
            self.emit('size', t, n, k, dest=name)
            fields = self.records[typ] if k == 'batch' else {'': typ}
            width = 0
            for f, ty in fields.items():
                col = name + ('_m_' + f if f else '')
                width += 1 if ty == 'bool' else 8
                self.emit('alloc', t, name, k, typ=ty, dest=col)
                self.current.cleanup.append(col)
            if size.kind == 'literal':
                self.literal_lengths[name] = int(size.t.text.lstrip('0') or '0')
            cost = max(1, self.literal_lengths[name]) * width if name in self.literal_lengths else f'{width} × max(1, length)'
            self.note(t, f'{t.text} uses {len(fields)} separate field arrays. {cost} bytes per allocation site execution.')
        elif k == 'assign':
            typ, target = self.access(p[0], True)
            if t.text == '=':
                expr = self.expect(p[1], typ)
            else:
                old = self.temp(t, typ, target)
                _, expr = self.binary(t, t.text[0], (typ, old), self.value(p[1]))
            self.emit('assign', t, target, expr)
        elif k == 'invoke':
            typ, expr = self.expression(p[0])
            require(typ == 'void', t, 'Store the result in a variable.')
            self.emit('invoke', t, expr)
        elif k == 'return':
            require(not self.inside and self.fn.id != 'main', t, 'Return only in helpers outside each.')
            require(bool(p) == (self.fn.result != 'void'), t, 'Return a value only for a declared result.')
            if self.fn.result in library.OWNERS:
                require(whole(p[0]),t,'Return the name of a locally owned collection.')
                binding=lookup(self.names,p[0].t,'collection')
                require(binding.kind==self.fn.result,t,'Return a local owner of type '+self.fn.result+'.')
                self.emit('return',t,binding.name)
                self.current.ops[-1].transfer=True
            else:
                self.emit('return', t, self.expect(p[0], self.fn.result) if p else '')
            return True
        elif k == 'print':
            self.fn.effects.add('output')
            require(self.fn.id == 'main' and not self.inside, t, 'Print in main outside each.')
            typ, x = self.value(p[0])
            require(typ in TYPES or typ == 'text', t, 'Print a scalar field.')
            self.emit('print', t, x, typ=typ)
        elif k=='match':
            ty,selector=self.value(p[0])
            require(ty in self.enums,t,'Match an enum value.')
            labels=self.enums[ty]
            arms={}
            for label,body in p[1]:
                require(label.text in labels and label.text not in arms,label,'Unknown or repeated variant.')
                arms[label.text]=self.block(body)
            require(len(arms)==len(labels),t,'Add an arm for every variant.')
            exhaust=all(b.returns for b in arms.values())
            tail=arms.popitem()[1]
            for label,b in reversed(list(arms.items())):
                cond=self.fresh()
                val=Expr('==',(selector,'INT64_C('+str(labels[label])+')'),'bool')
                tail=Block([Instruction('value',t,(val,),'bool',cond),Instruction('if',t,(cond,b,tail))],[],b.returns and tail.returns)
            if len(labels)==1:
                self.emit('if',t,'true',tail,None)
            else:self.current.ops.extend(tail.ops)
            return exhaust
        elif k == 'if':
            test = self.expect(p[0], 'bool')
            yes, no = self.block(p[1]), self.block(p[2])
            self.emit('if', t, test, yes, no)
            return yes.returns and no.returns
        elif k == 'while':
            self.fn.effects.add('divergence')
            parent = self.current
            check = self.current = Block()
            test = self.expect(p[0], 'bool')
            self.current = parent
            self.emit('while', t, check, test, self.block(p[1]))
        elif k == 'for':
            index, lo, hi, body = p
            start, stop = self.expect(lo, 'int'), self.expect(hi, 'int')
            i = self.fresh()
            self.bind(index, Binding('scalar', 'int', i, False, self.inside))
            self.emit('for', t, start, stop, self.block(body), dest=i)
            del self.names[index.text]
        elif k == 'each':
            row, ix, batch, body = p
            v = lookup(self.names, batch, 'batch')
            require(v.kind == 'batch' and not self.inside, t, 'Use each on one batch at a time.')
            self.fn.effects.add('batch traversal')
            self.inside = True
            i = self.fresh()
            self.rows[i] = (v.name, i)
            self.bind(row, Binding('row', v.typ, i, v.writable, True))
            if ix:
                self.bind(ix, Binding('scalar', 'int', i, False, True))
            self.emit('each', t, '0', v.name + '_n', self.block(body), dest=i)
            self.note(t, f'each over {batch.text} has independent row writes. SIMD opportunity only.')
            del self.names[row.text]
            if ix:
                del self.names[ix.text]
            self.inside = False


def c_string(t):
    try:
        b = json.loads(t.text).encode('utf-8')
    except (ValueError, UnicodeError):
        raise Problem(t, 'Use a valid quoted string with JSON escapes.') from None
    require(0 not in b, t, 'Remove the zero byte in this text.')
    return '"' + ''.join(f'\\{x:03o}' for x in b) + '"'


def compile_project(path, source, *, disabled=(), width=0, report=None, isolate=False, experimental=False, trace=False, budget=524288, policy="sample", memory="auto", managed=False):
    try:
        if source is None:
            parent=Path(path).resolve().parent
            if (parent/'uran.json').is_file():
                from .project import inspect
                inspect(parent)
        checked = Checker(project(path, source))
        if memory not in ('auto','heap','reuse'):raise ValueError('Invalid memory strategy.')
        checked.memory=memory
        if 'graph.h' in checked.headers and not managed:
            raise Problem(Token('',1,1,str(path),source or ''),'Managed graphs are experimental. Add --managed.')
        if not isinstance(budget,int) or not 0 <= budget <= 524288 or policy not in ('sample','guard','striped','wide'):
            raise ValueError('Use a scratch budget from 0 to 524288 bytes and sample, guard, striped or wide policy.')
        checked.experimental,checked.trace,checked.budget,checked.policy=experimental,trace,int(budget),policy
        from .optimizer import optimize
        optimize(checked, disabled, width, report, isolate)
        return cgen.generate(checked), checked.notes
    except RecursionError:
        raise Problem(Token('', 1, 1, str(path), source or ''), 'Nesting too deep. Split expressions into locals.') from None


def translate(source, **options):
    return compile_project('main.ur', source, **options)


def translate_file(path, **options):
    return compile_project(path, None, **options)
