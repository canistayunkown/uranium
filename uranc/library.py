"""Library signatures. & consumes a whole binding, ! requires explicit edit."""
from .diagnostics import require,lookup
from .effects import exclusive
from .ir import Binding,Expr

OWNERS={'shared','weak','arena','graph','queue','heap','buffer','dir','reader','list','dict','set'}
VALUES={'view','ref','parsed'}
def require_header(c,typ):
    header={'shared':'shared.h','weak':'shared.h','graph':'graph.h','arena':'arena.h',
            'buffer':'collections.h','heap':'collections.h','queue':'collections.h'}.get(typ)
    if header:c.headers.add(header)

SIG={
 'sorted_worker':'list !list','move':'list !list','extend':'void !list &list','pop':'parsed !list',
 'share':'shared !list','clone_shared':'shared &shared','downgrade':'weak &shared',
 'upgrade':'shared &weak','live':'bool &shared','shared_size':'int &shared','shared_item':'int &shared int',
 'arena_new':'arena int','bump_words':'int !arena int','arena_read':'int &arena int',
 'arena_write':'void !arena int int','arena_left':'int &arena',
 'graph_new':'graph','node':'int !graph int','edge':'void !graph int int int',
 'pin':'void !graph int','unpin':'void !graph int','collect':'int !graph',
 'alive':'bool &graph int','payload':'int &graph int',
 'queue_new':'queue','enqueue':'void !queue int','prepend':'void !queue int','dequeue':'parsed !queue','queue_size':'int &queue',
 'heap_new':'heap','offer':'void !heap int','poll':'parsed !heap',
 'buffer_new':'buffer','append_text':'void !buffer text','append_byte':'void !buffer int',
 'buffer_size':'int &buffer','finish':'text !buffer',

 'open_dir':'dir text','dir_failed':'bool &dir','next_entry':'bool !dir','entry_name':'view &dir',
 'set_new':'set','include':'void !set int','member_of':'bool &set int','cardinality':'int &set',
 'reserve':'void !list int','reserve_keys':'void !dict int','key_count':'int &dict',
 'sort':'void !list','lower_bound':'int &list int','get_item':'parsed &list int','get_key':'parsed &dict int',
 'utf8_length':'parsed text','sin':'float float','cos':'float float','hypot':'float float float',
 'open_lines':'reader text','opened':'bool &reader','failed':'bool &reader',
 'advance':'bool !reader','line':'view &reader','line_number':'int &reader',
 'has_bytes':'bool view text','byte_at':'int view int','byte_count':'int view',
 'retain':'text view','write_line':'void view','parse_line':'parsed view',
 'parse_int':'parsed text','valid_int':'bool parsed','or_int':'int parsed int',
 'write_int':'void int','write_text':'void text','warn':'void text',
 'status_code':'void int','arg_count':'int',
 'list_new':'list','size':'int &list','push':'void !list int',
 'item':'int &list int','replace':'void !list int int','item_view':'ref &list int',
 'first_index':'int &list int','below':'int &list int','edit_batch':'void !list int',
 'dictionary':'dict','put':'void !dict int int','lookup':'int &dict int int',
 'entry_view':'ref &dict int','has_key':'bool &dict int','value_of':'int ref'
}
IO={'open_dir','next_entry','open_lines','advance','write_int','write_text','write_line','warn','status_code','arg_count'}


def lower(c,a,binding=False):
    t=a.t
    s=t.text
    typ,*params=SIG[s].split()
    require(not c.inside,t,'Use collection and reader operations outside each.')
    require_header(c,typ)
    if s in IO or s in ('retain','finish'):
        require(c.fn.id=='main',t,'Use I/O and retained lines inside main.')
    require(binding or (typ not in OWNERS and s not in ('retain','finish')),t,'Bind this owner directly in a declaration.')
    require(len(params)==len(a.parts),t,f'{s} expects {len(params)} arguments.')
    exclusive(a.parts)
    args=[]
    for p,x in zip(params,a.parts):
        if p[0] not in '&!':
            args.append(c.expect(x,p))
            continue
        edit=p[0]=='!'
        require(x.kind=='edit' if edit else x.kind=='access' and x.parts==(None,None),
                x.t,'Add edit before a mutable whole binding.' if edit else 'Pass a whole binding without edit.')
        v=lookup(c.names,x.t,'binding')
        require(v.kind==p[1:],x.t,'Expected '+p[1:]+'.')
        require(not edit or v.writable,x.t,'Use var for an editable owner.')
        args.append(v.name)
    if s=='sorted_worker':c.headers.add('worker.h')
    if s=='has_bytes':c.search=True
    c.library=True
    c.fn.effects.add('library')
    if s in IO:
        c.fn.effects.add('output' if s.startswith('write') or s in ('warn','status_code') else 'input')
    if typ in OWNERS or s in ('push','put','retain','reserve','reserve_keys','include','sort'):
        c.fn.effects.add('allocation')
    return typ,Expr('library',(s,*args,c.site(t)),typ)


def declare(c,t,k,val):
    if val.t.text in c.names and c.names[val.t.text].kind=='closure':return False
    if val.kind!='call' or val.t.text not in SIG or val.t.text in c.fn.module.decls:
        return False
    s=val.t.text
    typ=SIG[s].split()[0]
    if typ not in OWNERS and s not in ('retain','finish'):
        return False
    require(k==('let' if s in ('retain','finish') else 'var'),t,'Use let for retain, var for a collection or reader.')
    typ,expr=lower(c,val,True)
    return bind_owner(c,t,k,val,typ,expr)

def bind_owner(c,t,k,val,typ,expr):
    name=c.fresh()
    c.emit('owner',val.t,expr,typ=typ,dest=name)
    c.current.cleanup.append((typ,name))
    c.bind(t,Binding('scalar' if typ=='text' else typ,typ,name,k=='var'))
    return True


def render(a):
    name,*args,site=a
    _,*sig=SIG[name].split()
    actual=[('&' if p[0] in '&!' else '')+str(x) for p,x in zip(sig,args)]
    return 'rt_'+name+'('+', '.join(actual+[str(site)])+')'


def drop(owner):
    if isinstance(owner,str):
        return f'free({owner});'
    typ,x=owner
    return f'free((void*){x}.data);' if typ=='text' else f'rt_close_{typ}(&{x});'
