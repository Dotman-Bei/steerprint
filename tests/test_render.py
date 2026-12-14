import pytest
from fake_results import write_fake_results

from steerprint.config import CANARY
from steerprint.report.render import (
    build_context,
    fmt_ci,
    fmt_int,
    fmt_min,
    fmt_num,
    fmt_pct,
    load_results,
    md_to_html,
    render_document,
    render_template,
    results_table,
)


def test_formatters():
    assert fmt_num(0.6234) == "0.62" and fmt_num(None) == "n/a" and fmt_num(1, 3) == "1.000"
    assert fmt_pct(0.0712) == "7%" and fmt_pct(0.0712, 1) == "7.1%"
    assert fmt_ci([0.551, 0.672]) == "[0.55, 0.67]" and fmt_ci(None) == "(no interval)"
    assert fmt_int(12345) == "12,345" and fmt_min(28.4) == "28 minutes" and fmt_min(None) == "not reached"


def test_load_results_requires_files_and_tolerates_missing_audit(tmp_path):
    write_fake_results(tmp_path / "results", "A", audit=False)
    res = load_results(tmp_path / "results")
    assert res["label_audit"] is None and res["claim"]["tier"] == "A"
    (tmp_path / "results" / "lopo.json").unlink()
    with pytest.raises(FileNotFoundError, match="lopo.json"):
        load_results(tmp_path / "results")


@pytest.mark.parametrize("tier", ["A", "B", "C", "D"])
def test_context_for_every_tier(tmp_path, tier):
    write_fake_results(tmp_path / "results", tier)
    ctx = build_context(load_results(tmp_path / "results"), "../results/figures")
    assert ctx["tier"] == tier and ctx["canary"] == CANARY
    assert ctx["head"]["ok"] is (tier != "D")
    assert ctx["early_ok"] is ctx["three_scored"] is (tier in ("A", "B"))
    # Tier C shows the binary evasion run (added after the freeze); D shows none.
    assert ctx["ev_ok"] is (tier != "D") and ctx["ev_binary"] is (tier == "C")
    assert ctx["three"]["ok"] is ctx["optp"]["ok"] is (tier in ("A", "B"))
    assert len(ctx["table_first"]["headers"]) == {"A": 4, "B": 4, "C": 1, "D": 0}[tier]
    assert ctx["head_above"] is (tier != "D") and ctx["lag_rows"][0]["product"] == "claude_code"
    assert ctx["figs"]["fig1"] == "../results/figures/fig1_timeline.png"
    assert ctx["sprint_words"] == "highly unlikely"
    assert len(ctx["table_first"]["rows"]) == (0 if tier == "D" else 8)


def test_results_table_marks_insufficient_tasks(tmp_path):
    write_fake_results(tmp_path / "results", "C", all_ok=False)
    table = results_table(load_results(tmp_path / "results")["metrics"]["first_output"])
    assert table["headers"][0].startswith("three-way")
    assert table["rows"][0]["cells"][0] == "–" and table["n"][0].startswith("insufficient")
    assert table["rows"][3]["cells"][1].startswith("0.89 [")
    lines = table["md"].splitlines()
    assert lines[1] == "|---|---|---|---|---|" and len(lines) == 11 and lines[-1].startswith("| Episodes / repos |")


def test_strict_templates_and_html(tmp_path):
    write_fake_results(tmp_path / "results", "A")
    tpl = tmp_path / "t.md.j2"
    tpl.write_text("# T\n\nTier {{ tier }}: {{ head.hgb.point | num }} {{ head.hgb.ci | ci }} ({{ head.hgb.point | words }})\n", encoding="utf-8")
    ctx = build_context(load_results(tmp_path / "results"), "figs")
    assert render_template(tpl, ctx) == "# T\n\nTier A: 0.71 [0.65, 0.76] (likely)\n"
    bad = tmp_path / "bad.md.j2"
    bad.write_text("{{ no_such_field }}\n", encoding="utf-8")
    with pytest.raises(Exception, match="no_such_field"):
        render_template(bad, ctx)
    html = md_to_html("| a | b |\n|---|---|\n| 1 | 2 |\n", "T", "body{}")
    assert "<table>" in html and "<title>T</title>" in html
    css = tmp_path / "s.css"
    css.write_text("body{}", encoding="utf-8")
    md_path, html_path = render_document(tpl, css, tmp_path / "results", tmp_path / "out", "doc", "Doc")
    assert md_path.read_text(encoding="utf-8").startswith("# T") and html_path.exists()
