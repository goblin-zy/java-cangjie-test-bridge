"""Deterministic assembly for per-class Cangjie skeleton shards."""
from __future__ import annotations

from dataclasses import dataclass
import re


_TOKEN = re.compile(
    r'''(?P<comment>//[^\r\n]*|/\*[\s\S]*?\*/)|"""[\s\S]*?"""|"(?:\\.|[^"\\])*"'''
    r'''|'(?:\\.|[^'\\])*'|[^\W\d]\w*|[^\s]'''
)


@dataclass(frozen=True)
class ClassBody:
    opening: int
    closing: int


def _tokens(source):
    return [token for token in _TOKEN.finditer(source) if token.lastgroup != "comment"]


def class_body(source: str, name: str) -> ClassBody:
    """Find the exact outer class braces, ignoring comments and quoted text."""
    tokens = _tokens(source)
    depth = 0
    opening = None
    closing = None
    pending = False
    for i, token in enumerate(tokens):
        value = token[0]
        if depth == 0 and value == "class" and i + 1 < len(tokens) and tokens[i+1][0] == name:
            if opening is not None or pending:
                raise ValueError(f"重复的仓颉测试类声明: {name}")
            pending = True
        elif value == "{":
            if pending:
                opening = token.start()
                pending = False
            depth += 1
        elif value == "}":
            depth -= 1
            if depth < 0:
                raise ValueError(f"多余的右花括号: {name}")
            if depth == 0 and opening is not None and closing is None:
                closing = token.start()
    if pending or depth or opening is None or closing is None:
        raise ValueError(f"缺少完整仓颉测试类花括号: {name}")
    return ClassBody(opening, closing)


def _import_spans(source: str):
    """Return top-level import ranges, including multiline grouped imports."""
    tokens = _tokens(source)
    depth = 0
    for index, token in enumerate(tokens):
        if token[0] == "import" and depth == 0:
            end = token.end()
            braces = 0
            for item in tokens[index+1:]:
                if braces == 0 and "\n" in source[end:item.start()]:
                    break
                end = item.end()
                if item[0] == ";":
                    break
                if item[0] == "{":
                    braces += 1
                elif item[0] == "}":
                    braces -= 1
            yield token.start(), end, source[token.start():end]
        if token[0] == "{":
            depth += 1
        elif token[0] == "}":
            depth -= 1


def _package(source: str, *, required: bool = True) -> str | None:
    match = re.search(r"(?m)^[ \t]*package[ \t]+([\w.:]+)[ \t]*;?[ \t]*$", source)
    if not match:
        if required:
            raise ValueError("骨架分片缺少 package 声明")
        return None
    return match[1]


def merge_class_parts(parts: list[str], name: str) -> str:
    bodies = [class_body(part, name) for part in parts]
    base, boundary = parts[0], bodies[0]
    package = _package(base, required=True)
    newline = "\n"
    for part, body in zip(parts[1:], bodies[1:]):
        # 增量分片按提示只输出同名测试类外壳与本片成员，允许省略重复 package 声明；
        # 若增量片显式声明了 package，仍强制要求与基座分片一致。
        part_package = _package(part, required=False)
        if part_package is not None and part_package != package:
            raise ValueError(f"骨架分片的 package 不一致: {name}")
        if _tokens(part[body.closing+1:]):
            raise ValueError(f"增量骨架分片包含类外声明: {name}")
        # Incremental files must not carry another completed top-level body
        # before the selected class. Grouped imports are checked separately.
        spans = list(_import_spans(part))
        prefix = part[:body.opening]
        for start, end, _ in reversed(spans):
            if end <= body.opening:
                prefix = prefix[:start] + prefix[end:]
        if any(token[0] in {"{", "}"} for token in _tokens(prefix)):
            raise ValueError(f"增量骨架分片包含额外的顶层声明: {name}")
    additions = [part[body.opening+1:body.closing].strip("\r\n") for part, body in zip(parts[1:], bodies[1:])]
    if any(text.strip() for text in additions):
        base = base[:boundary.closing].rstrip() + newline + newline
        base += (newline + newline).join(text.rstrip() for text in additions if text.strip())
        base += newline + parts[0][boundary.closing:]

    imports = {}
    for part in parts:
        for _, _, raw in _import_spans(part):
            key = tuple(token[0] for token in _tokens(raw) if token[0] != ";")
            imports.setdefault(key, raw)
    for start, end, _ in reversed(list(_import_spans(base))):
        before = base.rfind("\n", 0, start) + 1
        after = base.find("\n", end)
        # Remove only import tokens when there is also a trailing comment.
        if after != -1 and not base[before:start].strip() and not base[end:after].strip():
            base = base[:before] + base[after+1:]
        else:
            base = base[:start] + base[end:]
    if imports:
        anchor = re.search(r"(?m)^[ \t]*package[ \t]+[\w.:]+[ \t]*;?[ \t]*$", base).end()
        base = base[:anchor] + newline + newline.join(imports.values()) + base[anchor:]
    class_body(base, name)
    return base
