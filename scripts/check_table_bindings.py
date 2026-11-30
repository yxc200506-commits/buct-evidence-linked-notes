#!/usr/bin/env python3
"""Check explicit claim fields against one physical row of a page-delimited source."""

import argparse
import json
import re
import sys
from pathlib import Path

ROLES = ("object", "condition", "result")
UNRESOLVED_CELLS = {"—", "–", "-", "…", "...", "〃", "n/a", "na", "not reported", "未报告", "同上"}
RULE_CELL = re.compile(r":?-{3,}:?")
UNSUPPORTED = re.compile(r"\\[|]|`|<\s*(?:br|t[rdh])\b|\\(?:multirow|multicolumn)\b", re.I)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip()) and not any(c in value for c in "\n\r\t\f")


def validate(manifest, source_name):
    if not isinstance(manifest, dict) or manifest.get("source_file") != source_name:
        raise ValueError("source_file must match the supplied source filename")
    bindings = manifest.get("bindings")
    if not isinstance(bindings, list) or not bindings:
        raise ValueError("bindings must be a nonempty list")
    seen = set()
    for row in bindings:
        if not isinstance(row, dict) or not nonempty(row.get("claim_id")) or row["claim_id"] in seen:
            raise ValueError("each binding needs a distinct claim_id")
        seen.add(row["claim_id"])
        for field in ("page", "header_line", "row_line"):
            value = row.get(field)
            if type(value) is not int or value < 1:
                raise ValueError(f"{row['claim_id']}: {field} must be a positive integer")
        if row["row_line"] <= row["header_line"]:
            raise ValueError(f"{row['claim_id']}: row_line must follow header_line")
        for role in ROLES:
            cell = row.get(role)
            if not isinstance(cell, dict) or any(not nonempty(cell.get(k)) for k in ("column", "value")):
                raise ValueError(f"{row['claim_id']}: {role} needs a nonempty column and value")
        if len({row[role]["column"].strip() for role in ROLES}) != len(ROLES):
            raise ValueError(f"{row['claim_id']}: object, condition and result must refer to different columns")
    return bindings


def split_cells(line, delimiter):
    if delimiter not in line or UNSUPPORTED.search(line):
        return None
    if delimiter == "|":
        if "\t" in line:
            return None
        line = line.strip().removeprefix("|").removesuffix("|")
    elif '"' in line:
        return None
    return [cell.strip() for cell in line.split(delimiter)]


def is_rule(cells):
    return bool(cells) and all(RULE_CELL.fullmatch(cell) for cell in cells)


def locate(lines, header_line, row_line):
    if row_line > len(lines):
        return None, None, "line_out_of_range"
    raw = lines[header_line - 1]
    delimiter = "\t" if "\t" in raw else "|"
    header = split_cells(raw, delimiter)
    if not header or len(header) < 3 or not all(header) or len(set(header)) != len(header) or is_rule(header):
        return None, None, "unresolved_header"
    # A Markdown header delimiter distinguishes an actual table from prose with pipes.
    first_data = header_line
    if delimiter == "|":
        divider = split_cells(lines[header_line], delimiter)
        if not is_rule(divider) or len(divider) != len(header):
            return None, None, "unresolved_markdown_header"
        first_data += 1
    if row_line <= first_data:
        return None, None, "not_a_data_row"
    for line in lines[first_data:row_line]:
        cells = split_cells(line, delimiter)
        if not cells or len(cells) != len(header) or is_rule(cells) or cells == header:
            return None, None, "interrupted_or_ambiguous_table"
    return header, cells, None


def check_binding(pages, claim):
    page = claim["page"]
    entry = {key: claim[key] for key in ("claim_id", "page", "header_line", "row_line")}
    if page > len(pages):
        return dict(entry, status="review", reason="page_out_of_range")
    header, cells, reason = locate(pages[page - 1], claim["header_line"], claim["row_line"])
    if reason:
        return dict(entry, status="review", reason=reason)
    observations = {}
    for role in ROLES:
        column = claim[role]["column"].strip()
        if column not in header:
            return dict(entry, status="review", reason="column_unresolved", role=role, column=column)
        index = header.index(column)
        if not cells[index]:
            return dict(entry, status="review", reason="empty_cell", role=role, column=column)
        if cells[index].casefold() in UNRESOLVED_CELLS:
            return dict(entry, status="review", reason="placeholder_or_inherited_cell", role=role, column=column)
        observations[role] = {"column": column, "column_number": index + 1,
                              "expected": claim[role]["value"].strip(), "observed": cells[index]}
    mismatches = [role for role, value in observations.items() if value["expected"] != value["observed"]]
    return dict(entry, status="mismatch" if mismatches else "verified", cells=observations,
                mismatched_roles=mismatches)


def audit(source, manifest, source_name):
    if not source.strip() or "\x00" in source:
        raise ValueError("source must be a nonempty UTF-8 text extract")
    bindings = validate(manifest, source_name)
    # pdftotext may write one terminal form feed after the last physical page.
    raw_pages = source.removesuffix("\f").split("\f")
    pages = [page.splitlines() for page in raw_pages]
    checks = [check_binding(pages, claim) for claim in bindings]
    statuses = {check["status"] for check in checks}
    overall = "mismatch" if "mismatch" in statuses else ("partial" if "review" in statuses else "verified")
    return {"source_file": source_name, "status": overall, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="UTF-8 extract; form feed separates physical pages")
    parser.add_argument("--claims", type=Path, required=True, help="UTF-8 binding manifest (JSON)")
    args = parser.parse_args()
    try:
        source = args.source.read_text(encoding="utf-8-sig")
        manifest = json.loads(args.claims.read_text(encoding="utf-8-sig"))
        report = audit(source, manifest, args.source.name)
    except (OSError, UnicodeError, ValueError) as exc:
        print(json.dumps({"status": "invalid_input", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "verified" else 1


if __name__ == "__main__":
    sys.exit(main())
