#!/usr/bin/env python3
"""Extract UTF-8 per-page text from a PDF with an available common local tool."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "1.1.0"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf", type=Path)
    parser.add_argument("output_txt", type=Path)
    parser.add_argument("--backend", choices=("auto", "pdftotext", "pymupdf"), default="auto")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    if not args.input_pdf.is_file():
        parser.error(f"input PDF not found: {args.input_pdf}")

    args.output_txt.parent.mkdir(parents=True, exist_ok=True)
    choices = ("pdftotext", "pymupdf") if args.backend == "auto" else (args.backend,)
    errors = []
    for backend in choices:
        if backend == "pdftotext":
            executable = shutil.which("pdftotext")
            if not executable:
                errors.append("pdftotext executable unavailable")
                continue
            completed = subprocess.run(
                [executable, "-layout", "-enc", "UTF-8", str(args.input_pdf), str(args.output_txt)],
                text=True, capture_output=True, check=False
            )
            if completed.returncode == 0:
                print("backend=pdftotext; pages are separated by form-feed when emitted by the tool")
                return 0
            errors.append(f"pdftotext failed: {completed.stderr.strip()}")
        else:
            try:
                import fitz  # PyMuPDF, optional
            except ImportError:
                errors.append("PyMuPDF unavailable")
                continue
            try:
                with fitz.open(args.input_pdf) as document:
                    text = "\f".join(page.get_text("text") for page in document)
                args.output_txt.write_text(text, encoding="utf-8")
            except (OSError, RuntimeError, ValueError) as exc:
                errors.append(f"PyMuPDF failed: {exc}")
                continue
            print("backend=pymupdf; pages separated by form-feed")
            return 0
    print("; ".join(errors), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
