#!/usr/bin/env python3
"""Scan a Python tree for the mechanical bug patterns in METHODOLOGY.md.

Stdlib only, Python 3.8+. High precision, deliberately low recall: every
hit is a candidate to read, not a verdict.

Usage:
    python scan_patterns.py PATH [PATH ...]
    python scan_patterns.py PATH --only W001,W007
    python scan_patterns.py PATH --json
"""
import argparse
import ast
import json
import sys
from pathlib import Path

SKIP_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "node_modules",
    "__pycache__", "build", "dist", ".mypy_cache", ".pytest_cache",
    ".tox", ".ruff_cache", "site-packages",
}

# str methods that return a new string and never mutate in place.
DROPPED_STR_METHODS = {
    "replace", "strip", "lstrip", "rstrip", "lower", "upper", "title",
    "capitalize", "casefold", "translate", "removeprefix", "removesuffix",
}

MUTABLE_FACTORIES = {"list", "dict", "set", "bytearray"}


def _is_mutable_default(node):
    if isinstance(node, (ast.List, ast.Dict, ast.Set)):
        return True
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in MUTABLE_FACTORIES
        and not node.args
        and not node.keywords
    )


def _walk_scoped(stmts):
    """Yield every node inside these statements, skipping nested scoped definitions.

    A sleep inside a nested sync def runs in that function's own frame, and a
    return inside a nested def cannot mask the surrounding finally.
    """
    stack = list(stmts)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        yield node
        stack.extend(ast.iter_child_nodes(node))


def _returns_in_finally(stmts):
    """Yield return/break/continue reachable inside a finally block."""
    for node in _walk_scoped(stmts):
        if isinstance(node, (ast.Return, ast.Break, ast.Continue)):
            yield node


class Scanner(ast.NodeVisitor):
    def __init__(self, source, path):
        self.source = source
        self.path = str(path)
        self.findings = []

    def _add(self, node, rule, message):
        snippet = ast.get_source_segment(self.source, node) or ""
        self.findings.append({
            "path": self.path,
            "line": getattr(node, "lineno", 0),
            "col": getattr(node, "col_offset", 0) + 1,
            "rule": rule,
            "message": message,
            "snippet": snippet.splitlines()[0].strip() if snippet else "",
        })

    def visit_Try(self, node):
        for stmt in _returns_in_finally(node.finalbody):
            self._add(stmt, "W001", "return/break/continue inside finally swallows the exception")
        for handler in node.handlers:
            if (
                handler.type is None
                and handler.body
                and all(isinstance(s, ast.Pass) for s in handler.body)
            ):
                self._add(handler, "W006", "bare except with only pass hides every error")
        self.generic_visit(node)

    # Same node shape on Python 3.11+; never dispatched on older versions.
    visit_TryStar = visit_Try

    def visit_Expr(self, node):
        call = node.value
        if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
            if call.func.attr in DROPPED_STR_METHODS:
                self._add(node, "W002",
                          ".%s() result is discarded (str methods are pure)" % call.func.attr)
        self.generic_visit(node)

    def visit_Call(self, node):
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr in ("lstrip", "rstrip")
            and len(node.args) == 1
            and not node.keywords
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            literal = node.args[0].value
            # A whitespace-only or single-char literal is a normal char-set strip.
            if len(literal) >= 2 and len(set(literal)) >= 2 and any(c.isalnum() for c in literal):
                self._add(node, "W003",
                          ".%s(%r) strips a character set, not a prefix/suffix"
                          % (func.attr, literal))
        self.generic_visit(node)

    def visit_For(self, node):
        iterable = node.iter
        if isinstance(iterable, ast.Name):
            name = iterable.id
            for child in _walk_scoped(node.body):
                if (
                    isinstance(child, ast.Call)
                    and isinstance(child.func, ast.Attribute)
                    and child.func.attr in ("remove", "pop")
                    and isinstance(child.func.value, ast.Name)
                    and child.func.value.id == name
                ):
                    self._add(child, "W007",
                              "mutating %r while iterating it skips elements" % name)
        self.generic_visit(node)

    def _check_defaults(self, node):
        args = node.args
        positional = getattr(args, "posonlyargs", []) + args.args
        offset = len(positional) - len(args.defaults)
        for i, default in enumerate(args.defaults):
            if _is_mutable_default(default):
                self._add(default, "W004",
                          "mutable default for parameter %r is shared across calls"
                          % positional[offset + i].arg)
        for arg, default in zip(args.kwonlyargs, args.kw_defaults):
            if default is not None and _is_mutable_default(default):
                self._add(default, "W004",
                          "mutable default for parameter %r is shared across calls" % arg.arg)

    def visit_FunctionDef(self, node):
        self._check_defaults(node)
        self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        self._check_defaults(node)
        nodes = list(_walk_scoped(node.body))
        awaited = {id(n.value) for n in nodes if isinstance(n, ast.Await)}
        for n in nodes:
            if (
                isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr == "sleep"
                and isinstance(n.func.value, ast.Name)
                and n.func.value.id == "time"
                and id(n) not in awaited
            ):
                self._add(n, "W005",
                          "time.sleep inside async def blocks the event loop (use asyncio.sleep)")
        self.generic_visit(node)


def scan_source(source, path="<memory>"):
    """Return findings for one source string, sorted and de-duplicated."""
    tree = ast.parse(source, filename=str(path))
    scanner = Scanner(source, path)
    scanner.visit(tree)
    unique = {(f["rule"], f["path"], f["line"], f["col"]): f for f in scanner.findings}
    return sorted(unique.values(), key=lambda f: (f["path"], f["line"], f["col"], f["rule"]))


def scan_file(path):
    path = Path(path)
    try:
        source = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        source = path.read_text(encoding="utf-8", errors="replace")
    try:
        return scan_source(source, path)
    except SyntaxError as exc:
        return [{
            "path": str(path),
            "line": exc.lineno or 0,
            "col": exc.offset or 0,
            "rule": "E001",
            "message": "could not parse: %s" % exc.msg,
            "snippet": "",
        }]


def iter_python_files(target):
    target = Path(target)
    if target.is_file():
        yield target
        return
    for path in sorted(target.rglob("*.py")):
        if any(part in SKIP_DIRS for part in path.relative_to(target).parts):
            continue
        yield path


def filter_findings(findings, only=None):
    """Keep only the requested rule codes when --only is given."""
    if not only:
        return findings
    wanted = {code.strip().upper() for code in only.split(",") if code.strip()}
    return [f for f in findings if f["rule"] in wanted]


def exit_code(findings, strict=False):
    """Parse errors (E001) are informational unless --strict."""
    if any(f["rule"] != "E001" for f in findings):
        return 1
    if strict and findings:
        return 1
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Scan Python files for known bug patterns")
    parser.add_argument("paths", nargs="+", type=Path, help="files or directories to scan")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--only", help="comma-separated rule codes to keep, e.g. W001,W007")
    parser.add_argument("--strict", action="store_true",
                        help="parse errors (E001) also fail the run")
    args = parser.parse_args(argv)

    findings = []
    for target in args.paths:
        if not target.exists():
            print("no such path: %s" % target, file=sys.stderr)
            continue
        for path in iter_python_files(target):
            findings.extend(scan_file(path))
    findings = filter_findings(findings, args.only)
    findings.sort(key=lambda f: (f["path"], f["line"], f["col"], f["rule"]))

    if args.json:
        print(json.dumps(findings, indent=2, ensure_ascii=False))
    else:
        for f in findings:
            print("%s:%d:%d: %s %s" % (f["path"], f["line"], f["col"], f["rule"], f["message"]))
            if f["snippet"]:
                print("    " + f["snippet"])
        print("%d finding(s)" % len(findings), file=sys.stderr)

    return exit_code(findings, args.strict)


if __name__ == "__main__":
    sys.exit(main())
