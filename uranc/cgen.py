"""Render checked blocks with deterministic scope cleanup."""
from pathlib import Path
from .lexer import TYPES
from .ir import Expr
from . import library, indexplan


def ct(typ):
    if typ in library.OWNERS | library.VALUES:
        return "rt_"+typ
    return TYPES.get(typ, 'void' if typ == 'void' else 'R_' + typ)


def signature(fn, records):
    if fn.id == 'main':
        return 'int main(int argc, char **argv)'
    args = []
    for _, v in fn.params:
        if v.kind == 'array':
            args.append(f'int64_t {v.name}_n')
            ptr = ct(v.typ) + ' *restrict ' if v.writable else 'const ' + ct(v.typ) + ' *'
            args.append(ptr + v.name)
        elif v.kind == 'batch':
            args.append(f'int64_t {v.name}_n')
            for f, typ in records[v.typ].items():
                ptr = ct(typ) + ' *restrict ' if v.writable else 'const ' + ct(typ) + ' *'
                args.append(ptr + v.name + '_m_' + f)
        else:
            args.append(ct(v.typ) + (' *' if v.writable else ' ') + v.name)
    return f'static {ct(fn.result)} f_{fn.id}(' + (', '.join(args) or 'void') + ')'


def generate(unit):
    root = Path(__file__).resolve().parents[1] / 'runtime'
    lines = [(root / 'runtime.h').read_text(encoding='utf8')]
    if unit.search:lines.insert(0,'#define RT_SEARCH 1')
    if unit.trace:
        lines.append('#define RT_TRACE 1')
    if unit.library and unit.maintain:
        lines.append('#define RT_MAINTAIN 1')
    if unit.library:
        lines.append((root/'library.h').read_text(encoding='utf8'))
    for name in sorted(unit.headers | ({'pool.h'} if unit.pooled else set())):
        lines.append((root/name).read_text(encoding='utf8'))
    for header in unit.extra:
        lines.append((root/header).read_text(encoding='utf8'))
    for name in unit.enums:
        lines.append('typedef int64_t R_'+name+';')
    for name, fields in unit.records.items():
        layout = ' '.join(f'{ct(t)} m_{f};' for f,t in fields.items())
        lines.append('typedef struct { ' + layout + ' } R_' + name + ';')
    for fn in unit.functions:
        lines.append(signature(fn, unit.records) + ';')
    for row in unit.kernels:
        lines.append('static __attribute__((noinline)) void ' + kernel_args(row,True)+' {')
        i = row.dest
        lines.append(f'    for (int64_t {i}=0; {i}<{row.args[1]}; ++{i}) {{')
        render(lines,row.args[2],[],2,unit)
        lines.extend(['    }','}'])
    for fn in unit.functions:
        lines.append(signature(fn, unit.records) + ' {')
        if fn.id == 'main':
            lines.append('    rt_argc = argc; rt_argv = argv;')
            if unit.library:
                lines.extend(['#ifdef _WIN32','    _setmode(_fileno(stdout),_O_BINARY);','#endif'])
        for slot in fn.slots:lines.append('    rt_slot '+slot+' = {0};')
        render(lines, fn.body, [('slot',s) for s in fn.slots], 1, unit)
        if not fn.body.returns:
            for slot in fn.slots:lines.append('    rt_close_slot(&'+slot+');')
        if fn.id == 'main':
            lines.append('    return (fflush(stdout) || ferror(stdout)) ? 3 : rt_status;' if unit.library else '    return 0;')
        lines.append('}')
    lines.append('static const char *rt_location(int site) { switch (site) {')
    sources = {}
    for t, site in unit.sites.items():
        if t.file not in sources:
            sources[t.file] = t.source.split('\n')
        src = sources[t.file][t.line-1].expandtabs(1)
        start = max(0, t.col-61)
        location = (f'on line {t.line} ({Path(t.file).name}:{t.line}:{t.col})\n'
                    + src[start:start+140] + '\n' + ' '*(t.col-1-start) + '^')
        literal = ''.join(f'\\{b:03o}' for b in location.encode('utf8', 'replace'))
        lines.append(f'case {site}: return "{literal}";')
    lines.append('default: return "in runtime"; } }')
    return '\n'.join(lines) + '\n'


def render(lines, block, outer, depth, unit, group=None, fast=False):
    active = outer.copy()
    stack_arrays={i.dest for i in block.ops if hasattr(i,'stack')}
    pooled={i.dest:i.pool for i in block.ops if hasattr(i,'pool')}

    def emit(line):
        lines.append('    ' * depth + line)

    def nested(b):
        render(lines, b, active, depth+1, unit,fast=fast)

    for inst in block.ops:
        op, a, x, ty = inst.op, inst.args, inst.dest, inst.typ
        if fast and hasattr(inst,'fast'):
            a=(*a[:-1],inst.fast)
        line = unit.site(inst.token) if op in ('size', 'alloc') else None
        indexplan.start_code(inst,unit,emit)
        if hasattr(inst,'use_prefix'):
            indexplan.answer_code(inst,emit)
        if op == 'value':
            emit(f'{ct(ty)} {x} = {expression(a[0],group)};')
        elif op == 'owner':
            emit(f'{ct(ty)} {x} = {expression(a[0])};')
            active.append((ty,x))
        elif op == 'file':
            emit(f'rt_text {x} = rt_read_file({a[0]}, {a[1]});')
            active.append('(void*)'+x+'.data')
        elif op == 'assign':
            emit(f'{expression(a[0],group)} = {expression(a[1],group)};')
        elif op == 'size':
            emit(f'const int64_t {x}_n = rt_count({a[0]}, {line}, {int(a[1]=="array")});')
        elif op == 'alloc' and hasattr(inst,'stack'):
            emit(f'{ct(ty)} {x}[{inst.stack}] = {{0}};')
        elif op == 'alloc' and hasattr(inst,'pool'):
            emit(f'{ct(ty)} *restrict {x} = rt_reuse(&{inst.pool}, {a[0]}_n, sizeof({ct(ty)}), {line});')
        elif op == 'alloc':
            emit(f'{ct(ty)} *restrict {x} = rt_alloc({a[0]}_n, sizeof({ct(ty)}), {line}, {int(a[1]=="array")});')
            active.append(x)
        elif op == 'invoke':
            emit(str(a[0]) + ';')
        elif op == 'print':
            v = a[0]
            emit({'text': f'rt_print_text({v});', 'int': f'printf("%" PRId64 "\\n", {v});',
                  'float': f'printf("%.17g\\n", {v});', 'bool': f'puts({v} ? "true" : "false");'}[ty])
        elif op == 'if':
            emit('if (' + a[0] + ') {')
            nested(a[1])
            if a[2] and a[2].ops:
                emit('} else {')
                nested(a[2])
            emit('}')
        elif op == 'while':
            emit('for (;;) {')
            nested(a[0])
            emit('    if (!(' + a[1] + ')) break;')
            nested(a[2])
            emit('}')
        elif op=='for' and hasattr(inst,'histogram'):
            histogram_code(lines,inst,active,depth,unit)
        elif op=='for' and hasattr(inst,'filtered'):
            guard,counter,flat,pred = inst.filtered
            emit(f'if ({guard}) {{')
            emit(f'    int64_t matches_{x} = 0;')
            emit(f'    for (int64_t {x}=0; {x}<{a[1]}; ++{x}) {{')
            render(lines,flat,active,depth+2,unit)
            emit(f'        matches_{x} += (int64_t){pred};')
            emit('    }')
            emit(f'    {counter} += matches_{x};')
            emit('} else {')
            emit(f'    for (int64_t {x}=0; {x}<{a[1]}; ++{x}) {{')
            render(lines,a[2],active,depth+2,unit)
            emit('    }')
            emit('}')
        elif op=='for' and hasattr(inst,'guard'):
            emit(f'if ({inst.guard}) {{')
            emit(f'    for (int64_t {x} = {a[0]}; {x} < {a[1]}; ++{x}) {{')
            render(lines,a[2],active,depth+2,unit,fast=True)
            emit('    }')
            emit('} else {')
            emit(f'    for (int64_t {x} = {a[0]}; {x} < {a[1]}; ++{x}) {{')
            render(lines,a[2],active,depth+2,unit)
            emit('    }')
            emit('}')
        elif op == 'for' and hasattr(inst,'plan'):
            schedule(lines,inst,depth,unit)
        elif op == 'each' and inst.plan.kernel:
            emit(kernel_args(inst)+';')
        elif op in ('for', 'each'):
            if op=='each' and unit.parallel and not inst.plan.reason:
                emit('#if defined(_OPENMP) && defined(RT_THREADS)')
                emit(f'#pragma omp parallel for num_threads(RT_THREADS) schedule(static) if({a[1]}>=131072)')
                emit('#endif')
            emit(f'for (int64_t {x} = {a[0]}; {x} < {a[1]}; ++{x}) {{')
            nested(a[2])
            emit('}')
        elif op == 'return':
            for col in reversed(active):
                if getattr(inst,'transfer',False) and isinstance(col,tuple) and col[1]==a[0]:continue
                emit(library.drop(col))
            emit('return ' + a[0] + ';')
        else:
            raise AssertionError(op)
        indexplan.end_code(inst,emit)
    if not block.returns:
        for col in reversed(block.cleanup):
            if col in stack_arrays:continue
            if col in pooled:
                emit('rt_release_slot(&'+pooled[col]+');')
                continue
            emit(library.drop(col))

def expression(x, group=None):
    if not isinstance(x, Expr):
        return str(x)
    op, a = x.op, x.args
    if op=='clock':
        return 'rt_seconds()'
    if op in ('input_int','argument'):
        return ('rt_read_int(' if op=='input_int' else 'rt_arg(')+', '.join(map(str,a))+')'
    if op=='cached':
        return f'rt_first_cached({a[0]}, &{a[1]}, {a[2]}, {a[3]})'
    if op == 'library':
        return library.render(a)
    if op == 'field':
        name, field, i = a
        col = name + '_m_' + field
        if group:
            return f'local_{col}[{i}]' if group > 0 else f'{col}[base+{i}]'
        return f'{col}[{i}]'
    if op == 'text_len':
        return f'({a[0]}).size'
    if op == 'text_index':
        return f'rt_index({a[0]}, {a[1]}.size, {a[2]})'
    if op == 'byte':
        return f'((int64_t){a[0]}.data[{a[1]}])'
    if op in ('eq_text','ne_text'):
        return ('!' if op == 'ne_text' else '')+f'rt_equal({a[0]}, {a[1]})'
    if op in ('slice','arg_text','find'):
        return f'rt_{op}(' + ', '.join(map(str,a)) + ')'
    if op == 'contains':
        return f'(rt_find({a[0]}, {a[1]}) >= 0)'
    if op == 'element':
        return f'{a[0]}[{a[1]}]'
    if op == 'member':
        return f'{a[0]}.m_{a[1]}'
    if op == 'index':
        return f'rt_index({a[0]}, {a[1]}_n, {a[2]})'
    if op == 'bucket':
        return f'rt_bucket({a[0]}, UINT64_C({a[1]}), {a[2]})'
    if op == 'len':
        return a[0] + '_n'
    if op == 'checked':
        return f'rt_{a[0]}({a[1]}, {a[2]}, {a[3]})'
    if op == 'call':
        return 'f_' + a[0] + '(' + ', '.join(map(str,a[1:])) + ')'
    if op == 'convert':
        return f'((double){a[0]})'
    if op == 'neg':
        return f'(-{a[0]})'
    if op in ('sqrt','fabs'):
        return f'{op}({a[0]})'
    return f'({expression(a[0],group)} {op} {expression(a[1],group)})'


def kernel_args(row, signature=False):
    p = row.plan
    args = [('int64_t ',p.storage+'_n')]
    for f in sorted(p.writes|p.reads):
        args.append(('double *restrict ' if f in p.writes else 'const double *',p.storage+'_m_'+f))
    args.extend(('double ',s) for s in sorted(p.captures))
    return 'kernel_'+row.dest+'('+', '.join((ty if signature else '')+s for ty,s in args)+')'


def schedule(lines, ins, depth, unit):
    lo, hi, body = ins.args
    row = body.ops[0]
    p = ins.plan
    w, n, s, i = abs(p.width), row.args[1], ins.dest, row.dest
    def emit(text):
        lines.append('    '*depth+text)
    def loop(start):
        emit(f'for (int64_t {s}={lo}; {s}<{hi}; ++{s}) {{')
        emit(f'    for (int64_t {i}={start}; {i}<{n}; ++{i}) {{')
        render(lines,row.args[2],[],depth+2,unit)
        emit('    }')
        emit('}')
    emit(f'if ({hi} > {lo}) {{')
    depth += 1
    # Unsigned difference is exact after the signed ordering guard.
    emit(f'if ((uint64_t){hi} - (uint64_t){lo} >= 8 && {n} >= {w*2}) {{')
    depth += 1
    emit('int64_t base = 0;')
    emit(f'for (; base <= {n} - {w}; base += {w}) {{')
    depth += 1
    if p.width > 0:
        for f in sorted(p.writes | p.reads):
            emit(f'double local_{p.storage}_m_{f}[{w}];')
        for f in sorted(p.inputs):
            col = p.storage+'_m_'+f
            emit(f'for (int j=0;j<{w};++j) local_{col}[j]={col}[base+j];')
    emit(f'for (int64_t {s}={lo}; {s}<{hi}; ++{s}) {{')
    emit(f'    for (int {i}=0; {i}<{w}; ++{i}) {{')
    render(lines,row.args[2],[],depth+2,unit,p.width)
    emit('    }')
    emit('}')
    if p.width > 0:
        for f in sorted(p.writes):
            col = p.storage+'_m_'+f
            emit(f'for (int j=0;j<{w};++j) {col}[base+j]=local_{col}[j];')
    depth -= 1
    emit('}')
    loop('base')
    depth -= 1
    emit('} else {')
    if p.kernel:
        emit(f'    for (int64_t {s}={lo}; {s}<{hi}; ++{s}) '+kernel_args(row)+';')
    else:
        loop('0')
    emit('}')
    depth -= 1
    emit('}')



def histogram_code(lines, inst, active, depth, unit):
    """Use a temporary histogram and retry the original loop on any doubt."""
    source,dest,size,is_text = inst.histogram
    _,hi,body=inst.args
    x=inst.dest
    src = source+'.data' if is_text else source

    def emit(line):
        lines.append('    '*depth+line)

    emit('{')
    emit('    bool committed = false;')
    emit(f'    if ({hi} >= {size*4}) {{')
    emit(f'        int64_t histogram[{size}] = {{0}};')
    emit('        int64_t signs = 0;')
    emit(f'        for (int64_t j=0; j<{hi}; ++j) {{')
    emit(f'            int64_t v = {src}[j];')
    if not is_text:
        emit('            signs |= v;')
    emit(f'            ++histogram[(uint64_t)v & UINT64_C({size-1})];')
    emit('        }')
    emit(f'        int64_t largest = {dest}[0];')
    emit(f'        for (int j=1; j<{size}; ++j) if ({dest}[j]>largest) largest={dest}[j];')
    emit(f'        if (signs>=0 && largest <= INT64_MAX - {hi}) {{')
    emit(f'            for (int j=0; j<{size}; ++j) {dest}[j]+=histogram[j];')
    emit('            committed = true;')
    emit('        }')
    emit('    }')
    emit('    if (!committed) {')
    emit(f'        for (int64_t {x}=0; {x}<{hi}; ++{x}) {{')
    render(lines,body,active,depth+3,unit)
    emit('        }')
    emit('    }')
    emit('}')
