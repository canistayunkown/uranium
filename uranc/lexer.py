import re
from .diagnostics import Token, require
LEX = re.compile(r'//[^\n]*|[ \t\r]+|\n|[A-Za-z_][A-Za-z_0-9]*|[0-9]+(?:\.[0-9]+)?'
                 r'|"(?:[^"\\\n]|\\[^\n])*"|->|\.\.|[=!<>+\-*/]=|[+*/%<>()=,{}.:\[\]\-;]|.')
TYPES = {'int': 'int64_t', 'float': 'double', 'bool': 'bool', 'text': 'rt_text'}
RESERVED = set(('struct fn return for in each if else while true false and or not '
                'var let batch print len int float bool sqrt abs seconds arg read_int').split())
PREC = {'or': 1, 'and': 2, '==': 3, '!=': 3, '<': 4, '<=': 4, '>': 4, '>=': 4,
        '+': 5, '-': 5, '*': 6, '/': 6, '%': 6}
IDENT = re.compile('[A-Za-z_][A-Za-z_0-9]*')


def lex(src, file):
    line, start, depth = 1, 0, 0
    for m in LEX.finditer(src):
        s = m[0]
        t = Token(s, line, m.start() - start + 1, file, src)
        if s == '\n':
            line, start = line + 1, m.end()
            if not depth:
                yield t
        elif not (s.isspace() or s.startswith('//')):
            if s in ('(', '['):
                depth += 1
            if s in (')', ']'):
                depth = max(0, depth - 1)
            require(s != '"', t, 'Close the text with a double quote on this line.')
            yield t
    yield Token('<end>', line, len(src) - start + 1, file, src)
