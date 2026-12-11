"""Tests for issue_lint.py — no network, no files required."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import issue_lint  # noqa: E402


def rules(body):
    return [f["rule"] for f in issue_lint.check_body(body)]


def test_mention_is_flagged_with_line_number():
    body = "intro line\n\nthanks @someone for the hint\n\n```python\nx = 1\n```\n"
    hits = [h for h in issue_lint.check_body(body) if h["rule"] == "L001"]
    assert len(hits) == 1
    assert hits[0]["line"] == 3
    assert "@someone" in hits[0]["message"]


def test_mention_in_inline_code_is_not_flagged():
    body = "Use `@types/node` here.\n\n```js\nimport x from '@y/z';\n```\n"
    assert rules(body) == []


def test_mention_in_fenced_code_is_not_flagged():
    body = "Reproduce with:\n\n```\ngh issue view 12 @repo\n```\n"
    assert rules(body) == []


def test_email_is_not_a_mention():
    body = "Contact foo.bar@example.com if needed.\n\n```\ncode\n```\n"
    assert rules(body) == []


def test_mention_after_punctuation_is_flagged():
    body = "Pinged in ( @nobody ) already.\n\n```\ncode\n```\n"
    assert "L001" in rules(body)


def test_long_prose_for_small_code_is_flagged():
    filler = ("This paragraph explains the context of the bug in great narrative detail. "
              "It wanders, it digresses, and it keeps going well past the point where a "
              "maintainer would have stopped reading. ") * 8
    body = filler + "\n\n```python\nx = 1\n```\n"
    assert len(issue_lint._blank_code(body).strip()) > 1200
    assert rules(body) == ["L002"]


def test_long_prose_with_many_code_lines_is_not_flagged():
    filler = ("This paragraph explains the context of the bug in great narrative detail. "
              "It wanders, it digresses, and it keeps going well past the point where a "
              "maintainer would have stopped reading. ") * 8
    code = "\n".join("line_%d = %d" % (i, i) for i in range(8))
    body = filler + "\n\n```python\n" + code + "\n```\n"
    assert issue_lint.code_line_count(body) == 8
    assert rules(body) == []


def test_short_body_is_not_flagged_as_long():
    body = "One short line about the bug.\n\n```\ncode\n```\n"
    assert rules(body) == []


def test_plain_prose_without_evidence_is_flagged():
    body = "It crashes sometimes, please fix it soon because it is very annoying."
    assert rules(body) == ["L003"]


def test_path_line_reference_counts_as_evidence():
    body = "The loop skips items at src/util.py:42 when the list shrinks."
    assert rules(body) == []


def test_code_line_count_ignores_blank_lines_and_markers():
    body = "```python\n\na = 1\n\nb = 2\n\n```\n"
    assert issue_lint.code_line_count(body) == 2
