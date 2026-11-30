#!/usr/bin/env python3
"""Extract UTF-8 text while preserving one slot per physical PDF page."""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "1.3.0"
BACKENDS = ("pdftotext", "pymupdf", "pypdf")


class ExtractionError(Exception):
    """A backend was unavailable or could not read the PDF."""


def _pages_from_pdftotext(text):
    # pdftotext normally emits a terminal form feed. Removing exactly that
    # terminator retains interior empty page slots.
    if text.endswith("\f"):
        text = text[:-1]
    return text.split("\f")


def extract_pdftotext(input_pdf):
    executable = shutil.which("pdftotext")
    if not executable:
        raise ExtractionError("pdftotext executable unavailable")
    completed = subprocess.run(
        [executable, "-layout", "-enc", "UTF-8", str(input_pdf), "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False
    )
    if completed.returncode != 0:
        detail = completed.stderr.decode("utf-8", errors="replace").strip()
        raise ExtractionError(f"pdftotext failed: {detail or 'unknown error'}")
    try:
        text = completed.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ExtractionError(f"pdftotext returned invalid UTF-8: {exc}") from exc
    return _pages_from_pdftotext(text)


def extract_pymupdf(input_pdf):
    try:
        import fitz  # PyMuPDF, optional
    except ImportError as exc:
        raise ExtractionError("PyMuPDF unavailable") from exc
    try:
        with fitz.open(input_pdf) as document:
            if document.needs_pass:
                raise ExtractionError("PyMuPDF: encrypted PDF requires a password")
            return [page.get_text("text") for page in document]
    except ExtractionError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise ExtractionError(f"PyMuPDF failed: {exc}") from exc


def extract_pypdf(input_pdf):
    try:
        from pypdf import PdfReader  # optional final fallback
    except ImportError as exc:
        raise ExtractionError("pypdf unavailable") from exc
    try:
        reader = PdfReader(str(input_pdf), strict=False)
        if reader.is_encrypted:
            raise ExtractionError("pypdf: encrypted PDF requires a password")
        return [(page.extract_text() or "") for page in reader.pages]
    except ExtractionError:
        raise
    except Exception as exc:  # pypdf exposes several version-specific errors
        raise ExtractionError(f"pypdf failed: {exc}") from exc


EXTRACTORS = {
    "pdftotext": extract_pdftotext,
    "pymupdf": extract_pymupdf,
    "pypdf": extract_pypdf,
}


def _atomic_write(output_txt, pages):
    output_txt.parent.mkdir(parents=True, exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=output_txt.parent,
        prefix=f".{output_txt.name}.", suffix=".tmp", delete=False
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write("\f".join(pages))
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, output_txt)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise


def extract(input_pdf, output_txt, backend="auto", extractors=None):
    """Return (status, backend, page_count, errors); status is text or empty."""
    extractors = extractors or EXTRACTORS
    output_txt.unlink(missing_ok=True)  # never leave a previous run looking current
    choices = BACKENDS if backend == "auto" else (backend,)
    errors = []
    for name in choices:
        try:
            pages = extractors[name](input_pdf)
            if not isinstance(pages, list) or not pages or not all(isinstance(p, str) for p in pages):
                raise ExtractionError("backend returned no physical pages")
            _atomic_write(output_txt, pages)
            status = "text" if any(page.strip() for page in pages) else "empty"
            return status, name, len(pages), errors
        except ExtractionError as exc:
            errors.append(str(exc))
        except (OSError, UnicodeError) as exc:
            errors.append(f"{name} failed: {exc}")
    return "error", None, 0, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_pdf", type=Path)
    parser.add_argument("output_txt", type=Path)
    parser.add_argument("--backend", choices=("auto",) + BACKENDS, default="auto")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args(argv)
    if not args.input_pdf.is_file():
        parser.error(f"input PDF not found: {args.input_pdf}")

    status, backend, page_count, errors = extract(args.input_pdf, args.output_txt, args.backend)
    if status == "text":
        print(f"status=extracted; backend={backend}; pages={page_count}; verification=unverified")
        return 0
    if status == "empty":
        print(
            f"status=no_extractable_text; backend={backend}; pages={page_count}; verification=unverified",
            file=sys.stderr,
        )
        return 1
    print("; ".join(errors), file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
