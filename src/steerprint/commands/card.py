"""steerprint card: render card/build/card.md, card.html and card.pdf; the PDF must be one page (spec 8.2)."""

from __future__ import annotations

import argparse
from pathlib import Path

from steerprint.config import home, results_dir
from steerprint.report.pdf import html_to_pdf, page_count
from steerprint.report.render import rel_dir, render_document

TITLE = "Steerprint card"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--results", default=None, help="results folder (default: results/)")
    parser.add_argument("--out", default=None, help="output folder (default: card/build/)")


def run(args: argparse.Namespace) -> int:
    root = home()
    results = Path(args.results) if args.results else results_dir()
    out = Path(args.out) if args.out else root / "card" / "build"
    _, html_path = render_document(root / "card" / "card.md.j2", root / "card" / "style.css", results, out, "card", TITLE)
    pdf = html_to_pdf(html_path, out / "card.pdf")
    pages = page_count(pdf)
    if pages != 1:
        print(f"card: FAIL {pages} pages (must be exactly 1)")
        return 1
    print(f"card: written {rel_dir(pdf, Path.cwd())} (1 page)")
    return 0
