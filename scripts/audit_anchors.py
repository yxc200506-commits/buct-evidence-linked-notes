#!/usr/bin/env python3
"""Deterministically audit evidence links in structured scientific notes."""

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

VERSION = "1.1.0"
ALLOWED_STATUSES = {"success", "partial", "unable_to_determine", "refused"}
NUMBER = r"[+\-−]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+\-]?\d+)?"
# Conservative scientific quantities: number plus %, a named/symbol unit, or ×10^n form.
QUANTITY = re.compile(
    rf"(?<![\w.])({NUMBER}(?:\s*[×x]\s*10\s*(?:\^?\s*[+\-−]?\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+))?)"
    r"\s*(%|(?:°[CFK]|[µμu]?[A-Za-zΩ]+)(?:\s*(?:[·*/]|\s)\s*[A-Za-zµμΩ]+(?:\s*(?:\^?\s*[+\-−]?\d+|[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+))?)*)?"
)


def norm(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def quantities(value):
    result = set()
    for match in QUANTITY.finditer(norm(value)):
        number = re.sub(r"\s+", "", match.group(1)).replace("−", "-")
        unit = re.sub(r"\s+", " ", match.group(2) or "dimensionless").strip()
        result.add((number, unit))
    return result


def iter_records(notes):
    """Yield supported evidence-bearing records without making them mandatory."""
    specs = (
        ("claim", "claims", "claim_id", "statement", "evidence_ids"),
        ("answer", "task_answer", "answer_id", "answer", "evidence_ids"),
        ("section", "sections", "section_id", None, "anchors"),
        ("knowledge", "knowledge_entries", "entry_id", "statement", "evidence_ids"),
        ("finding", "findings", "finding_id", "statement", "evidence_ids"),
    )
    for kind, key, id_key, text_key, refs_key in specs:
        value = notes.get(key, [])
        if isinstance(value, dict):
            value = value.get("items", [value])
        if not isinstance(value, list):
            continue
        for item in value:
            if isinstance(item, dict):
                text = item.get(text_key, "") if text_key else ""
                if kind == "section":
                    text = " ".join(norm(item.get(k)) for k in ("purpose", "methods_or_evidence", "findings", "limitations"))
                yield kind, item.get(id_key), text, item.get(refs_key, []) or []


def load_notes(notes_path):
    if not notes_path.is_file():
        raise FileNotFoundError(f"notes input not found: {notes_path}")
    return json.loads(notes_path.read_text(encoding="utf-8"))


def contained_file(root, relative):
    if not relative or Path(relative).is_absolute():
        return None
    root_real = root.resolve()
    candidate = (root_real / relative).resolve()
    try:
        candidate.relative_to(root_real)
    except ValueError:
        return None
    return candidate


def audit(notes_path, source_root):
    notes = load_notes(notes_path)
    findings = []
    evidence = notes.get("evidence_ledger", [])
    if not isinstance(evidence, list):
        evidence = []
        findings.append({"code": "INVALID_EVIDENCE_LEDGER", "severity": "error"})
    if not evidence:
        findings.append({"code": "EMPTY_EVIDENCE_LEDGER", "severity": "error"})

    records = {}
    record_refs = defaultdict(list)
    record_text = {}
    for kind, rid, statement, refs in iter_records(notes):
        if not rid:
            findings.append({"code": "MISSING_RECORD_ID", "record_type": kind, "severity": "warning"})
            continue
        key = (kind, rid)
        records[key] = True
        record_text[key] = statement
        if not isinstance(refs, list):
            findings.append({"code": "INVALID_EVIDENCE_REFS", "record_type": kind, "record_id": rid, "severity": "error"})
            continue
        record_refs[key].extend(refs)

    evidence_by_id = {}
    evidence_quotes = {}
    reverse_support = defaultdict(list)
    for ev in evidence:
        if not isinstance(ev, dict):
            findings.append({"code": "INVALID_EVIDENCE_ENTRY", "severity": "error"})
            continue
        eid = ev.get("evidence_id") or "<missing>"
        if eid in evidence_by_id:
            findings.append({"code": "DUPLICATE_EVIDENCE_ID", "evidence_id": eid, "severity": "error"})
        evidence_by_id[eid] = ev
        quote = norm(ev.get("quote"))
        evidence_quotes[eid] = quote

        path = contained_file(source_root, ev.get("source_file"))
        if path is None:
            findings.append({"code": "SOURCE_OUTSIDE_ROOT", "evidence_id": eid, "severity": "error"})
        elif not path.is_file():
            findings.append({"code": "SOURCE_NOT_FOUND", "evidence_id": eid, "severity": "error", "source_file": ev.get("source_file")})
        elif not quote:
            findings.append({"code": "EMPTY_QUOTE", "evidence_id": eid, "severity": "error"})
        else:
            full = path.read_text(encoding="utf-8")
            pages = full.split("\f")
            page_no = ev.get("pdf_page")
            if page_no is None:
                page_indexes = list(range(len(pages)))
            elif type(page_no) is not int or page_no < 1 or page_no > len(pages):
                findings.append({"code": "PAGE_OUT_OF_RANGE", "evidence_id": eid, "severity": "error", "pdf_page": page_no})
                page_indexes = []
            else:
                page_indexes = [page_no - 1]
            local_counts = [norm(pages[i]).count(quote) for i in page_indexes]
            local_count = sum(local_counts)
            per_page_count = sum(norm(page).count(quote) for page in pages)
            joined_count = norm(full).count(quote)
            if local_count == 0:
                code = "CROSS_PAGE_QUOTE" if per_page_count == 0 and joined_count > 0 else "QUOTE_NOT_AT_ANCHOR"
                findings.append({"code": code, "evidence_id": eid, "severity": "error", "occurrences_elsewhere": per_page_count})
            elif local_count > 1:
                locator = ev.get("locator")
                occurrence = locator.get("occurrence") if isinstance(locator, dict) else None
                if type(occurrence) is not int or occurrence < 1 or occurrence > local_count:
                    findings.append({"code": "AMBIGUOUS_REPEATED_QUOTE", "evidence_id": eid, "severity": "error", "occurrences_on_anchor": local_count, "required": "locator.occurrence"})

        supports = ev.get("supports", []) or []
        if not isinstance(supports, list):
            findings.append({"code": "INVALID_SUPPORTS", "evidence_id": eid, "severity": "error"})
            supports = []
        for target in supports:
            if isinstance(target, dict):
                kind, rid = target.get("type"), target.get("id")
            else:
                matches = [key for key in records if key[1] == target]
                if len(matches) == 1:
                    kind, rid = matches[0]
                else:
                    kind, rid = None, target
            if (kind, rid) not in records:
                findings.append({"code": "DANGLING_SUPPORT_TARGET", "evidence_id": eid, "severity": "error", "target": target})
            else:
                reverse_support[(kind, rid)].append(eid)

    evidence_ids = set(evidence_by_id)
    for key, refs in record_refs.items():
        for ref in refs:
            if ref not in evidence_ids:
                findings.append({"code": "DANGLING_EVIDENCE_REFERENCE", "record_type": key[0], "record_id": key[1], "evidence_id": ref, "severity": "error"})
        usable = set(refs) & evidence_ids
        usable.update(reverse_support.get(key, []))
        claim_q = quantities(record_text.get(key, ""))
        if claim_q and not usable and key[0] in {"claim", "finding", "answer"}:
            findings.append({"code": "UNBOUND_NUMERIC_RECORD", "record_type": key[0], "record_id": key[1], "severity": "warning"})
        if claim_q and usable:
            evidence_q = set().union(*(quantities(evidence_quotes[eid]) for eid in usable))
            missing = sorted(claim_q - evidence_q)
            if missing:
                findings.append({"code": "QUANTITY_NOT_IN_LINKED_EVIDENCE", "record_type": key[0], "record_id": key[1], "severity": "warning", "unsupported": missing})

    status = notes.get("run_status")
    if isinstance(status, dict):
        status = status.get("status")
    if status is not None and status not in ALLOWED_STATUSES:
        findings.append({"code": "UNSUPPORTED_RUN_STATUS", "severity": "warning", "status": status, "allowed": sorted(ALLOWED_STATUSES)})

    counts = {level: sum(f.get("severity") == level for f in findings) for level in ("error", "warning")}
    return {"auditor_version": VERSION, "ok": counts["error"] == 0, "evidence_count": len(evidence), "counts": counts, "findings": findings}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", action="version", version=VERSION)
    parser.add_argument("--notes", required=True, type=Path)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    try:
        report = audit(args.notes, args.source_root)
        rendered = json.dumps(report, ensure_ascii=False, indent=2)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
        print(rendered)
        return 0 if report["ok"] else 1
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(json.dumps({"ok": False, "fatal": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
