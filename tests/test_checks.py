from pathlib import Path

from steerprint.cli import main
from steerprint.report.checks import REQUIRED_HEADINGS, check_pages, check_words, references_page
from steerprint.report.pdf import find_browser, html_to_pdf, page_count, pdf_pages

ABSTRACT = " ".join(["word"] * 180)


def good_doc(audit: bool = True) -> str:
    parts = ["# Title", "", "## Abstract", "", ABSTRACT, "", "## 1 Introduction", "", "Text."]
    for h in REQUIRED_HEADINGS[2:]:
        parts += ["", f"## {h}", "", "Text."]
    if audit:
        parts += ["", "The label audit found 2 wrong labels."]
    return "\n".join(parts) + "\n"


def test_good_document_passes_and_final_needs_the_audit_sentence():
    assert check_pages([good_doc()]) == []
    assert check_pages([good_doc()], final=True) == []
    assert check_pages([good_doc(audit=False)], final=True) == ["missing phrase: label audit found"]


def test_each_failure_is_reported():
    short = good_doc().replace(ABSTRACT, "too short")
    assert check_pages([short]) == ["abstract has 2 words (needs 150-250)"]
    no_rw = good_doc().replace("## Related Work", "## Prior art")
    assert check_pages([no_rw]) == ["missing heading: Related Work"]
    leftover = good_doc() + "{{ x }} TBD\n"
    assert check_pages([leftover]) == ["leftover template text: {{", "leftover template text: TBD"]
    assert check_pages([good_doc() + "Data is anonymised.\n"]) == [
        "the word 'anonymised' appears; the release is pseudonymised"
    ]
    pages = ["## Abstract\n\n" + ABSTRACT + "\n\n## 1 Introduction\n"] + ["body"] * 9 + ["## References\n"]
    assert references_page(pages) == 11
    assert "References starts on page 11 (main body over 8 pages)" in check_pages(pages)
    assert references_page(["see the References", "7 References\nx"]) == 2


def test_check_words_and_commands(tmp_path, capsys, monkeypatch):
    ok = tmp_path / "ok.md"
    ok.write_text("pseudonymised data\n", encoding="utf-8")
    bad = tmp_path / "bad.md"
    bad.write_text("fully Anonymized data\n", encoding="utf-8")
    problems, skipped = check_words([ok, bad, tmp_path / "missing.md"])
    assert len(problems) == 1 and "bad.md" in problems[0] and skipped == [str(tmp_path / "missing.md")]
    doc = tmp_path / "report.md"
    doc.write_text(good_doc(), encoding="utf-8")
    assert main(["check-report", str(doc)]) == 0
    assert capsys.readouterr().out.strip().splitlines()[-1] == "check-report: PASS (1 pages, abstract 180 words)"
    doc.write_text(good_doc(audit=False), encoding="utf-8")
    assert main(["check-final", str(doc)]) == 1
    assert "check-final: FAIL missing phrase: label audit found" in capsys.readouterr().out
    monkeypatch.chdir(tmp_path)
    assert main(["check-words", "ok.md"]) == 0
    assert capsys.readouterr().out.strip() == "check-words: PASS (1 files)"
    assert main(["check-words", "ok.md", "bad.md"]) == 1


def test_browser_prints_html_to_pdf(tmp_path):
    browser = find_browser()
    assert browser is not None, "Chrome or Edge is required; set STEERPRINT_CHROME"
    assert find_browser({"STEERPRINT_CHROME": str(tmp_path / "nope.exe")}) is None
    html = tmp_path / "doc.html"
    html.write_text(
        "<!DOCTYPE html><html><head><meta charset='utf-8'><style>@page{size:A4;margin:2cm}"
        ".brk{break-before:page}</style></head><body><h2>Abstract</h2><p>Hello steering.</p>"
        "<h2 class='brk'>References</h2><p>One.</p></body></html>",
        encoding="utf-8",
    )
    pdf = html_to_pdf(html, tmp_path / "out" / "doc.pdf", browser)
    assert page_count(pdf) == 2
    pages = pdf_pages(pdf)
    assert "Hello steering." in pages[0] and references_page(pages) == 2
    assert Path(pdf).read_bytes().startswith(b"%PDF")
