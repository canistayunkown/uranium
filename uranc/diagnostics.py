from dataclasses import dataclass
import difflib


@dataclass(frozen=True)
class Token:
    text: str
    line: int
    col: int
    file: str = "<source>"
    source: str = ""


class Problem(Exception):
    def __init__(self, token, message):
        self.token = token
        super().__init__(message)


def require(test, token, message):
    if not test:
        raise Problem(token, message)


def lookup(table, t, what):
    if t.text not in table:
        close = difflib.get_close_matches(t.text, table, n=1)
        hint = f" Did you mean '{close[0]}'?" if close else ' Check spelling and scope.'
        raise Problem(t, f"Unknown {what} '{t.text}'." + hint)
    return table[t.text]


def same(t, expected, got):
    hint = ' Use float(value) to convert an int.' if expected == 'float' and got == 'int' else ''
    require(expected == got, t, f'Expected {expected}, found {got}.' + hint)



def diagnostic(e):
    t = e.token
    line = (t.source.split('\n') + [''])[t.line-1].expandtabs(1)
    return f"{t.file}:{t.line}:{t.col}  {e}\n{line}\n{' ' * (t.col-1)}^"
