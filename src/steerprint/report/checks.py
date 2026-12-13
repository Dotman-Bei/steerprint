"""Checks on the report and the public text files (spec 7.1, 8.1). Each returns a list of
problems; an empty list means the check passed."""

from __future__ import annotations

import re
from pathlib import Path

from steerprint.report.pdf import pdf_pages

REQUIRED_HEADINGS = (
    "Abstract",
    "Introduction",
    "Related Work",
    "Methods",
    "Results",
    "Discussion and Limitations",
    "Conclusion",
    "Code and Data",
    "References",
    "Limitations and Dual-Use",
    "LLM Usage Statement",
)
FINAL_PHRASES = ("label audit found", "Limitations and Dual-Use")
BANNED = re.compile(r"anonymi[sz]ed", re.IGNORECASE)
LEFTOVERS = ("{{", "{%", "TBD")
MAX_REFERENCES_PAGE = 9
ABSTRACT_WORDS = (150, 250)
_PREFIX = r"^[#\s]*(?:appendix\s+[a-z][.:]?\s+|[a-z][.:]\s+|\d+(?:\.\d+)*\.?\s+)?"


def heading_re(heading: str) -> re.Pattern[str]:
    """A line that starts with `heading`, after optional '#'s and a number such as '5', '5.1', 'A.' or 'Appendix A:'."""
    return re.compile(_PREFIX + re.escape(heading), re.IGNORECASE | re.MULTILINE)


def abstract_text(text: str) -> str | None:
    start = re.search(r"^[#\s]*Abstract\s*$", text, re.IGNORECASE | re.MULTILINE)
    if not start:
        return None
    end = re.compile(_PREFIX + r"Introduction\s*$", re.IGNORECASE | re.MULTILINE).search(text, start.end())
    return text[start.end(): end.start() if end else len(text)]


def count_words(text: str) -> int:
    return sum(1 for tok in text.split() if re.search(r"[A-Za-z0-9]", tok))


def references_page(pages: list[str]) -> int | None:
    pat = re.compile(_PREFIX + r"References\s*$", re.IGNORECASE | re.MULTILINE)
    for i, page in enumerate(pages, start=1):
        if pat.search(page):
            return i
    return None


def check_pages(pages: list[str], final: bool = False) -> list[str]:
    text = "\n".join(pages)
    flat = re.sub(r"\s+", " ", text)
    problems: list[str] = []
    abstract = abstract_text(text)
    if abstract is None:
        problems.append("no Abstract heading")
    else:
        n = count_words(abstract)
        if not ABSTRACT_WORDS[0] <= n <= ABSTRACT_WORDS[1]:
            problems.append(f"abstract has {n} words (needs {ABSTRACT_WORDS[0]}-{ABSTRACT_WORDS[1]})")
    for h in REQUIRED_HEADINGS:
        if not heading_re(h).search(text):
            problems.append(f"missing heading: {h}")
    for token in LEFTOVERS:
        if token in text:
            problems.append(f"leftover template text: {token}")
    if BANNED.search(text):
        problems.append("the word 'anonymised' appears; the release is pseudonymised")
    page = references_page(pages)
    if page is not None and page > MAX_REFERENCES_PAGE:
        problems.append(f"References starts on page {page} (main body over 8 pages)")
    if final:
        for phrase in FINAL_PHRASES:
            if phrase.lower() not in flat.lower():
                problems.append(f"missing phrase: {phrase}")
    return problems


def check_words(paths: list[Path]) -> tuple[list[str], list[str]]:
    """(problems, skipped): a problem for each file containing 'anonymised'/'anonymized'."""
    problems: list[str] = []
    skipped: list[str] = []
    for path in paths:
        if not path.exists():
            skipped.append(str(path))
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if BANNED.search(text):
            problems.append(f"{path}: contains 'anonymised' or 'anonymized'")
    return problems, skipped


def run_check(name: str, path: Path, final: bool) -> int:
    """The body of `check-report` and `check-final`: a PDF, or a Markdown file as one page."""
    if not path.exists():
        print(f"{name}: FAIL no file at {path.as_posix()}")
        return 1
    pages = pdf_pages(path) if path.suffix.lower() == ".pdf" else [path.read_text(encoding="utf-8")]
    problems = check_pages(pages, final=final)
    for p in problems:
        print(f"{name}: FAIL {p}")
    if problems:
        return 1
    words = count_words(abstract_text("\n".join(pages)) or "")
    print(f"{name}: PASS ({len(pages)} pages, abstract {words} words)")
    return 0
