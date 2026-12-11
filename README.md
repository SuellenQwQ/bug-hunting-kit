# bug-hunting-kit 🐛

[![CI](https://github.com/SuellenQwQ/bug-hunting-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/SuellenQwQ/bug-hunting-kit/actions/workflows/ci.yml)

The toolkit behind my daily habit: **read one open-source project, file one verified issue.**

## What's inside

| File | Purpose |
|---|---|
| `file_issue.py` | File a GitHub issue from the CLI (stdlib only). Reads `GITHUB_TOKEN` or the stored git credential. |
| `scan_patterns.py` | Static scan for seven mechanical bug patterns (finally-return, discarded str result, `lstrip` charset, mutable default, blocking `time.sleep` in async code, bare `except: pass`, removing items from the list being iterated). Candidates, not verdicts. |
| `issue_lint.py` | Pre-filing lint for a drafted issue: flags @mentions (they ping people), essay-length bodies for tiny bugs, and reports with no code or `file:line` to look at. |
| `METHODOLOGY.md` | The bug patterns I hunt for, ranked by hit rate, each born from a real find. |

## Usage

```bash
python file_issue.py --repo owner/repo --title "fix: ..." --body-file issue.md
python scan_patterns.py path/to/repo
python scan_patterns.py path/to/repo --only W001,W007
python issue_lint.py issue.md
```

## Ground rules

1. Never file what you cannot reproduce or prove from the code path.
2. Quote the exact source lines (file + line number) in the issue.
3. Always propose the one-line fix.
4. Check open issues first; link related ones.
5. Match the maintainer's language.
6. Run `issue_lint.py` before filing: no @mentions, length matches the bug.

## Track record

27 issues and 2 PRs across 27 repos, every one with a minimal repro or a
line-level code-path proof. One PR merged upstream.
# bug-hunting-kit 🐛

[![CI](https://github.com/SuellenQwQ/bug-hunting-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/SuellenQwQ/bug-hunting-kit/actions/workflows/ci.yml)

The toolkit behind my daily habit: **read one open-source project, file one verified issue.**

## What's inside

| File | Purpose |
|---|---|
| `file_issue.py` | File a GitHub issue from the CLI (stdlib only). Reads `GITHUB_TOKEN` or the stored git credential. |
| `scan_patterns.py` | Static scan for seven mechanical bug patterns (finally-return, discarded str result, `lstrip` charset, mutable default, blocking `time.sleep` in async code, bare `except: pass`, removing items from the list being iterated). Candidates, not verdicts. |
| `METHODOLOGY.md` | The bug patterns I hunt for, ranked by hit rate, each born from a real find. |

## Usage

```bash
python file_issue.py --repo owner/repo --title "fix: ..." --body-file issue.md
python scan_patterns.py path/to/repo
python scan_patterns.py path/to/repo --only W001,W007
```

## Ground rules

1. Never file what you cannot reproduce or prove from the code path.
2. Quote the exact source lines (file + line number) in the issue.
3. Always propose the one-line fix.
4. Check open issues first; link related ones.
5. Match the maintainer's language.

## Track record

27 issues and 2 PRs across 27 repos, every one with a minimal repro or a
line-level code-path proof. One PR merged upstream.
