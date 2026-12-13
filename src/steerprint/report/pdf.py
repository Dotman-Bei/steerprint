"""HTML to PDF with headless Chrome or Edge (spec 8.1). No network: the HTML is a local file."""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from collections.abc import Mapping
from pathlib import Path

from pypdf import PdfReader

CHROME_PATHS = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
)
EDGE_PATHS = (
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
)
PATH_NAMES = ("chrome", "google-chrome", "chromium", "msedge")


def find_browser(env: Mapping[str, str] | None = None) -> Path | None:
    """$STEERPRINT_CHROME, else a browser on PATH, else the default Chrome paths, else Edge."""
    env = os.environ if env is None else env
    given = env.get("STEERPRINT_CHROME")
    if given:
        return Path(given) if Path(given).exists() else None
    for name in PATH_NAMES:
        found = shutil.which(name)
        if found:
            return Path(found)
    for candidate in CHROME_PATHS + EDGE_PATHS:
        if Path(candidate).exists():
            return Path(candidate)
    return None


def html_to_pdf(html: Path, pdf: Path, browser: Path | None = None, timeout: int = 180) -> Path:
    """Print `html` to `pdf`. A throwaway profile keeps a running browser window out of it."""
    browser = browser or find_browser()
    if browser is None:
        raise RuntimeError("no Chrome or Edge found; set STEERPRINT_CHROME to the browser's path")
    pdf.parent.mkdir(parents=True, exist_ok=True)
    if pdf.exists():
        pdf.unlink()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        cmd = [
            str(browser), "--headless=new", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
            "--disable-extensions", "--no-pdf-header-footer", f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf.resolve()}", html.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=False, capture_output=True, timeout=timeout)
    if not pdf.exists() or pdf.stat().st_size == 0:
        raise RuntimeError(f"the browser wrote no PDF: {pdf}")
    return pdf


def page_count(pdf: Path) -> int:
    return len(PdfReader(str(pdf)).pages)


def pdf_pages(pdf: Path) -> list[str]:
    return [page.extract_text() or "" for page in PdfReader(str(pdf)).pages]
