#!/usr/bin/env python3
"""Lint an issue draft before filing it.

Three things go wrong often enough to check mechanically:

* an @mention pings a real person
* a one-line bug written up as an essay
* a report with no code or file:line to look at

Usage:
    python issue_lint.py issue.md
    python issue_lint.py issue.md --json
"""
import argparse
import json
import re
import sys
from pathlib import Path

FENCE_RE = re.compile(r"```.*?```", re.S)
INLINE_CODE_RE = re.compile(r"`[^`\n]*`")
MENTION_RE = re.compile(r"(?<![\w@])@([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)")
PATH_LINE_RE = re.compile(r"[\w./\\-]+\.[A-Za-z0-9]{1,10}:\d+")

PROSE_LIMIT = 1200
CODE_LINES_LIMIT = 5


def _blank_code(body):
    """Replace fenced and inline code with spaces, keeping newlines in place."""
    def blank(match):
        return re.sub(r"[^\n]", " ", match.group(0))

    body = FENCE_RE.sub(blank, body)
    return INLINE_CODE_RE.sub(blank, body)


def code_line_count(body):
    """Count non-blank lines inside fenced code blocks."""
    return sum(
        1
        for block in FENCE_RE.findall(body)
        for line in block.splitlines()[1:-1]
        if line.strip()
    )


def check_body(body):
    """Return lint findings for one issue draft."""
    findings = []
    prose = _blank_code(body)

    for match in MENTION_RE.finditer(prose):
        line = prose.count("\n", 0, match.start()) + 1
        findings.append({
            "line": line,
            "rule": "L001",
            "message": "@%s pings a real person; drop it unless you need them" % match.group(1),
        })

    prose_chars = len(prose.strip())
    code_lines = code_line_count(body)
    if prose_chars > PROSE_LIMIT and code_lines <= CODE_LINES_LIMIT:
        findings.append({
            "line": 0,
            "rule": "L002",
            "message": "%d chars of prose for %d code line(s); trim to match the bug"
                       % (prose_chars, code_lines),
        })

    if (not FENCE_RE.search(body) and not INLINE_CODE_RE.search(body)
            and not PATH_LINE_RE.search(body)):
        findings.append({
            "line": 0,
            "rule": "L003",
            "message": "no code block or file:line reference; quote the source",
        })
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Lint an issue draft before filing")
    parser.add_argument("path", type=Path, help="markdown draft to check")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    args = parser.parse_args(argv)

    body = args.path.read_text(encoding="utf-8")
    findings = check_body(body)

    if args.json:
        print(json.dumps({"path": str(args.path), "findings": findings},
                         indent=2, ensure_ascii=False))
    else:
        for finding in findings:
            where = "%s:%d" % (args.path, finding["line"]) if finding["line"] else str(args.path)
            print("%s: %s %s" % (where, finding["rule"], finding["message"]))
        print("%d finding(s)" % len(findings), file=sys.stderr)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
