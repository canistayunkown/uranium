from dataclasses import dataclass, replace
from .lexer import IDENT, RESERVED, TYPES, PREC, lex
from .diagnostics import Problem, Token, require

@dataclass
class Node:
    kind: str
    t: Token
    parts: tuple = ()
    public: bool = False


class Parser:
    def __init__(self, src, file):
        self.tokens = list(lex(src, file))
        self.i = 0

    @property
    def here(self):
        return self.tokens[self.i]

    def pop(self, expected=None):
        t = self.here
        if expected:
            require(t.text == expected, t, f"Expected '{expected}' here.")
        require(t.text != '<end>', t, 'The file ended too soon.')
        self.i += 1
        return t

    def take(self, s):
        if self.here.text == s:
            return self.pop()

    def name(self):
        t = self.pop()
        require(IDENT.fullmatch(t.text) and t.text not in RESERVED, t, 'Choose a valid name here.')
        return t

    def qualified(self):
        t = self.name()
        if self.take('.'):
            t = replace(t, text=t.text + '.' + self.name().text)
        return t

    def scalar(self):
        t = self.pop()
        require(t.text in TYPES, t, 'Choose int, float, bool or text.')
        return t.text

    def lines(self):
        while self.take('\n') or self.take(';'):
            pass

    def end_statement(self):
        require(self.here.text in ('}', '\n', ';', '<end>'), self.here,
                'Put the next statement on a new line.')
        self.lines()

    def program(self):
        items = []
        self.lines()
        while self.here.text != '<end>':
            if self.take('use'):
                items.append(Node('use', self.name()))
                self.end_statement()
                continue
            public = bool(self.take('pub'))
            k = self.pop()
            require(k.text in ('enum','struct', 'fn'), k, 'Start with struct or fn. Put commands inside fn main() { ... }.')
            name = self.name()
            pairs = []
            if k.text == 'enum':
                self.pop('{')
                self.lines()
                while not self.take('}'):
                    pairs.append(self.name())
                    if not self.take(',') and self.here.text!='}':self.end_statement()
                    self.lines()
                require(pairs,name,'An enum needs a variant.')
                items.append(Node('enum',name,(pairs,)))
            elif k.text == 'struct':
                self.pop('{')
                self.lines()
                while not self.take('}'):
                    field = self.name()
                    self.pop(':')
                    pairs.append((field, self.scalar()))
                    if self.take(','):
                        self.lines()
                    else:
                        self.end_statement()
                require(pairs, name, 'A struct needs at least one field.')
                items.append(Node('struct', name, (pairs,)))
            else:
                generic=None
                if self.take('['):
                    generic=self.name().text
                    self.pop(']')
                self.pop('(')
                if not self.take(')'):
                    while True:
                        edit = self.here.text == 'edit' and self.tokens[self.i+1].text != ':'
                        if edit:
                            self.pop()
                        param = self.name()
                        self.pop(':')
                        batch = bool(self.take('batch'))
                        if not batch and self.here.text == 'array' and self.tokens[self.i+1].text in TYPES:
                            self.pop()
                            batch = 'array'
                        typ = self.pop() if self.here.text in TYPES else self.qualified()
                        pairs.append((param, typ, batch, edit))
                        if self.take(')'):
                            break
                        self.pop(',')
                ret='void'
                if self.take('->'):
                    ret=self.pop().text if (generic and self.here.text==generic) or self.here.text in ('list','dict','set','shared','weak','buffer','queue','heap') else self.scalar()
                items.append(Node('fn', name, (pairs, ret, self.block())))
                items[-1].generic=generic
            items[-1].public = public
            self.lines()
        return items

    def block(self):
        self.pop('{')
        self.lines()
        body = []
        while not self.take('}'):
            require(self.here.text != '<end>', self.here, "Add '}' to close this block.")
            body.append(self.statement())
            self.end_statement()
        return body

    def statement(self):
        t = self.here
        s = t.text
        if s in ('let', 'var'):
            self.pop()
            name = self.name()
            self.pop('=')
            if self.take('fn'):
                require(s=='let',name,'Bind a local function with let.')
                self.pop('(')
                param=self.name()
                self.pop(':')
                typ=self.scalar()
                self.pop(')')
                self.pop('{')
                self.lines()
                self.pop('return')
                body=self.expr()
                self.lines()
                self.pop('}')
                return Node('closure',name,((param,typ),body))
            if self.here.text in ('batch', 'array') and IDENT.fullmatch(self.tokens[self.i+1].text):
                storage = self.pop().text
                rec = self.qualified() if storage == 'batch' else self.scalar()
                self.pop('(')
                size = self.expr()
                self.pop(')')
                return Node(storage, name, (s, rec, size))
            return Node(s, name, (self.expr(),))
        if s=='match' and self.tokens[self.i+1].text not in ('(', '=', '.', '[', '+=', '-=', '*=', '/='):
            self.pop()
            selector=self.expr()
            self.pop('{')
            self.lines()
            arms=[]
            while not self.take('}'):
                label=self.name()
                arms.append((label,self.block()))
                self.lines()
            return Node('match',t,(selector,arms))
        if self.take('print'):
            self.pop('(')
            value = self.expr()
            self.pop(')')
            return Node('print', t, (value,))
        if self.take('return'):
            return Node('return', t, () if self.here.text in ('}', ';', '\n') else (self.expr(),))
        if self.take('for'):
            index = self.name()
            self.pop('in')
            lo = self.expr()
            self.pop('..')
            return Node('for', t, (index, lo, self.expr(), self.block()))
        if self.take('each'):
            row = self.name()
            index = self.name() if self.take(',') else None
            self.pop('in')
            return Node('each', t, (row, index, self.name(), self.block()))
        if self.take('while'):
            return Node('while', t, (self.expr(), self.block()))
        if self.take('if'):
            cond, yes = self.expr(), self.block()
            saved = self.i
            self.lines()
            if self.take('else'):
                no = self.block()
            else:
                self.i, no = saved, []
            return Node('if', t, (cond, yes, no))
        lhs = self.expr()
        if lhs.kind == 'call' and self.here.text in ('}', ';', '\n'):
            return Node('invoke', lhs.t, (lhs,))
        op = self.pop()
        require(op.text in ('=', '+=', '-=', '*=', '/='), op, 'Expected an assignment here.')
        return Node('assign', op, (lhs, self.expr()))

    def expr(self, threshold=1):
        t = self.pop()
        s = t.text
        if s == '(':
            a = self.expr()
            self.pop(')')
        elif s in ('-', 'not'):
            a = Node('unary', t, (self.expr(7),))
        elif s[0] in '0123456789' or s in ('true', 'false') or s.startswith('"'):
            a = Node('literal', t)
        elif IDENT.fullmatch(s):
            if self.here.text == '.' and self.i+2 < len(self.tokens) and self.tokens[self.i+2].text == '(':
                self.pop()
                t = replace(t, text=s + '.' + self.name().text)
            if self.take('('):
                args = []
                if not self.take(')'):
                    while True:
                        if self.here.text != '<end>' and self.tokens[self.i+1].text == ':':
                            label = self.name()
                            self.pop(':')
                            args.append(Node('named', label, (self.expr(),)))
                        elif self.here.text == 'edit' and IDENT.fullmatch(self.tokens[self.i+1].text) and self.tokens[self.i+1].text not in ('and','or'):
                            self.pop()
                            args.append(Node('edit', self.name()))
                        else:
                            args.append(self.expr())
                        if self.take(')'):
                            break
                        self.pop(',')
                a = Node('call', t, tuple(args))
            else:
                ix = field = None
                if self.take('['):
                    ix = self.expr()
                    self.pop(']')
                if self.take('.'):
                    field = self.name()
                a = Node('access', t, (ix, field))
        else:
            raise Problem(t, 'Expected a value here.')
        while PREC.get(self.here.text, 0) >= threshold:
            op = self.pop()
            a = Node('binary', op, (a, self.expr(PREC[op.text] + 1)))
        return a
