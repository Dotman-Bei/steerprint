"""steerprint report: render report/build/report.md, report.html and report.pdf from results/ (spec 8.1)."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.config import home, results_dir
from steerprint.report.pdf import html_to_pdf, page_count
from steerprint.report.render import rel_dir, render_document

TITLE = "Steerprint: Who Pulled the Trigger? Telling Scheduled from Human-Triggered AI Agents by Public Timing"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--results", default=None, help="results folder (default: results/)")
    parser.add_argument("--out", default=None, help="output folder (default: report/build/)")
    parser.add_argument("--no-pdf", action="store_true", help="write Markdown and HTML only")


def run(args: argparse.Namespace) -> int:
    root = home()
    results = Path(args.results) if args.results else results_dir()
    out = Path(args.out) if args.out else root / "report" / "build"
    md_path, html_path = render_document(
        root / "report" / "template.md.j2", root / "report" / "style.css", results, out, "report", TITLE
    )
    if args.no_pdf:
        print(f"report: written {rel_dir(md_path, Path.cwd())} and {html_path.name}")
        return 0
    pdf = html_to_pdf(html_path, out / "report.pdf")
    print(f"report: written {rel_dir(pdf, Path.cwd())} ({page_count(pdf)} pages)")
    return 0
