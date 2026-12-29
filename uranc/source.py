"""Canonical, project-local module graph. No search path."""
from pathlib import Path
from functools import lru_cache
from copy import copy
from .parser import Parser
from .diagnostics import Problem, Token, lookup, require


@lru_cache(maxsize=64)
def parsed(file,src):
    return Parser(src,file).program()


class Module:
    def __init__(self, path, src, number):
        self.start = Token('', 1, 1, str(path), src)
        self.imports = {}
        self.decls = {}
        for item in ([copy(node) for node in parsed(str(path),src)] if len(src)<=32768 else Parser(src,str(path)).program()):
            name = item.t.text
            require(name not in self.imports and name not in self.decls, item.t,
                    'Duplicate declaration. Choose a different name.')
            if item.kind == 'use':
                self.imports[name] = item.t
            else:
                require(name != 'main' or (not number and item.kind == 'fn'),
                        item.t, 'Define fn main only in the entry file.')
                item.id = 'main' if name == 'main' else f'm{number}_{name}'
                item.module = self
                self.decls[name] = item

    def resolve(self, t):
        if '.' not in t.text:
            return lookup(self.decls, t, 'declaration')
        prefix, name = t.text.split('.')
        require(prefix in self.imports, t, f"Unknown module '{prefix}'. Add use {prefix}.")
        item = self.imports[prefix].decls.get(name)
        require(item, t, f'Unknown {t.text}. Check the exported name.')
        require(item.public, t, f'{t.text} is private. Add pub to its declaration.')
        return item


def project(entry, source=None):
    entry = Path(entry).resolve()
    modules, stack = {}, []

    def visit(path, src, token):
        require(path not in stack, token, 'Import cycle. Remove one use from ' +
                ' -> '.join(p.stem for p in stack+[path]))
        if path in modules:
            return modules[path]
        if src is None:
            try:
                src = path.read_text(encoding='utf-8-sig')
            except (ValueError, OSError) as exc:
                raise Problem(token, f'Cannot load {path.name}. Check filename and UTF-8 encoding. {exc}') from None
        mod = Module(path if source is None or stack else '<source>', src, len(modules))
        modules[path] = mod
        stack.append(path)
        for name, t in mod.imports.items():
            candidate = entry.parent / (name + '.ur')
            try:
                target = candidate.resolve(strict=True)
            except (OSError, RuntimeError):
                raise Problem(t, f'Cannot resolve {name}. Put {candidate.name} beside the entry file.') from None
            require(target.parent == entry.parent and target.is_file(), t,
                    'Module escapes project root. Use a sibling file.')
            require(candidate.name in {p.name for p in entry.parent.iterdir()}, t,
                    'Wrong module name. Match filename case exactly.')
            child = visit(target, None, t)
            require(child not in mod.imports.values(), t, 'Duplicate module. Import it once.')
            mod.imports[name] = child
        stack.pop()
        return mod

    root = visit(entry, source, Token('', 1, 1, str(entry)))
    require('main' in root.decls, root.start, 'Add fn main() { ... } to start the program.')
    return [d for m in modules.values() for d in m.decls.values()]
