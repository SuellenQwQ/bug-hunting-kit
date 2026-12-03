"""Tests for scan_patterns.py — no repo checkout required."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import scan_patterns  # noqa: E402


def rules(source):
    return [f["rule"] for f in scan_patterns.scan_source(source)]


def test_finally_return_is_flagged():
    src = """
def f():
    try:
        g()
    finally:
        return 1
"""
    assert rules(src).count("W001") == 1


def test_return_in_nested_function_is_not_flagged():
    src = """
def f():
    try:
        g()
    finally:
        def inner():
            return 1
        inner()
"""
    assert "W001" not in rules(src)


def test_clean_finally_is_not_flagged():
    src = """
def f():
    try:
        g()
    finally:
        cleanup()
"""
    assert "W001" not in rules(src)


def test_discarded_str_result_is_flagged():
    src = 's.replace("a", "b")\n'
    assert rules(src) == ["W002"]


def test_assigned_str_result_is_not_flagged():
    src = 's = s.replace("a", "b")\n'
    assert rules(src) == []


def test_lstrip_with_multichar_literal_is_flagged():
    src = 'host.lstrip("proxy.")\n'
    hits = [f for f in scan_patterns.scan_source(src) if f["rule"] == "W003"]
    assert len(hits) == 1
    assert "character set" in hits[0]["message"]


def test_normal_strip_is_not_flagged_as_charset():
    src = 'host.lstrip(" ")\ntext.strip("()")\ntext.rstrip("\\n")\n'
    assert "W003" not in rules(src)


def test_mutable_defaults_are_flagged():
    src = """
def a(items=[]):
    pass

def b(options=None, *, cache={}):
    pass
"""
    assert rules(src).count("W004") == 2


def test_immutable_defaults_are_not_flagged():
    src = """
def a(items=(), when=None, flags=frozenset()):
    pass
"""
    assert rules(src) == []


def test_annotated_mutable_default_is_still_flagged():
    src = "def b(items: list = []) -> None:\n    pass\n"
    assert rules(src) == ["W004"]


def test_time_sleep_in_async_is_flagged():
    src = """
async def worker():
    time.sleep(1)
"""
    assert rules(src) == ["W005"]


def test_awaited_sleep_is_not_flagged():
    src = """
async def worker():
    await time.sleep(1)
"""
    assert rules(src) == []


def test_sleep_in_nested_sync_def_is_not_flagged():
    src = """
async def worker():
    def helper():
        time.sleep(1)
    helper()
"""
    assert rules(src) == []


def test_sleep_in_plain_function_is_not_flagged():
    src = """
def worker():
    time.sleep(1)
"""
    assert rules(src) == []


def test_bare_except_pass_is_flagged():
    src = """
try:
    risky()
except:
    pass
"""
    assert rules(src) == ["W006"]


def test_bare_except_with_body_is_not_flagged():
    src = """
try:
    risky()
except:
    log.exception("failed")
    raise
"""
    assert rules(src) == []


def test_typed_except_pass_is_not_flagged():
    src = """
try:
    risky()
except ValueError:
    pass
"""
    assert rules(src) == []


def test_syntax_error_is_reported(tmp_path):
    path = tmp_path / "broken.py"
    path.write_text("def f(:\n", encoding="utf-8")
    findings = scan_patterns.scan_file(path)
    assert [f["rule"] for f in findings] == ["E001"]


def test_skip_dirs_are_not_walked(tmp_path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "good.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "bad.py").write_text("s.replace('a', 'b')\n", encoding="utf-8")
    files = [p.name for p in scan_patterns.iter_python_files(tmp_path)]
    assert files == ["good.py"]


def test_snippet_is_first_line_of_node():
    src = 's.replace(\n    "a",\n    "b",\n)\n'
    hits = scan_patterns.scan_source(src)
    assert hits[0]["snippet"] == 's.replace('


def test_remove_while_iterating_is_flagged():
    src = """
def drop(items):
    for item in items:
        if bad(item):
            items.remove(item)
"""
    assert rules(src) == ["W007"]


def test_pop_while_iterating_is_flagged():
    src = """
def drop(items):
    for item in items:
        items.pop()
"""
    assert rules(src) == ["W007"]


def test_remove_from_other_list_is_not_flagged():
    src = """
def drop(items, junk):
    for item in items:
        junk.remove(item)
"""
    assert rules(src) == []


def test_iterating_a_copy_is_not_flagged():
    src = """
def drop(items):
    for item in list(items):
        if bad(item):
            items.remove(item)
"""
    assert rules(src) == []


def test_remove_in_nested_function_is_not_flagged():
    src = """
def drop(items):
    for item in items:
        def cleanup():
            items.remove(item)
        cleanup()
"""
    assert rules(src) == []


def test_filter_findings_limits_rules():
    findings = [
        {"rule": "W001", "path": "a.py", "line": 1, "col": 1, "message": "m", "snippet": ""},
        {"rule": "W007", "path": "b.py", "line": 2, "col": 1, "message": "m", "snippet": ""},
    ]
    assert [f["rule"] for f in scan_patterns.filter_findings(findings, "w001")] == ["W001"]
    assert scan_patterns.filter_findings(findings, " W007 ") == [findings[1]]
    assert scan_patterns.filter_findings(findings, None) == findings


def test_exit_code_ignores_parse_errors_by_default():
    parse_error = {"rule": "E001", "path": "a.py", "line": 1, "col": 1, "message": "m", "snippet": ""}
    real = {"rule": "W007", "path": "a.py", "line": 2, "col": 1, "message": "m", "snippet": ""}
    assert scan_patterns.exit_code([parse_error]) == 0
    assert scan_patterns.exit_code([parse_error], strict=True) == 1
    assert scan_patterns.exit_code([real]) == 1
    assert scan_patterns.exit_code([]) == 0
