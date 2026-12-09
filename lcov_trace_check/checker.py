"""Validate the supported LCOV records and their summary counts."""
import re
from typing import Dict, List, Optional, Set, Tuple, TypedDict


class Section(TypedDict):
    path: str
    summary: Dict[str, Tuple[int, int]]
    da: int
    hit: int
    fn: Set[str]
    fn_count: int
    fnda: Set[str]
    fn_hit: int
    br: int
    br_hit: int
    da_seen: Set[int]
    br_seen: Set[Tuple[int, str, str]]
    line: bool
    function: bool
    branch: bool
    unchecked: Dict[str, int]
    unchecked_at: int

NUMBER = re.compile(r"[0-9]+\Z")
NAME = re.compile(r"[^\s,]+\Z")
PATH = re.compile(r"[^\s,]+\Z")
BLOCK = re.compile(r"(?:[0-9]+|[eUu]+[0-9]+)(?:\^([0-9]+))?\Z")
SUMMARIES = {"LF": "line", "LH": "line", "FNF": "function", "FNH": "function", "BRF": "branch", "BRH": "branch"}
UNCHECKED = {"FNL", "FNA", "VER"}
FUNCTION_UNCHECKED = {"FNL", "FNA"}


def number(value: str, positive: bool = False) -> bool:
    return bool(NUMBER.fullmatch(value)) and (not positive or int(value) > 0)


def check(lines: List[str]) -> Tuple[str, int]:
    findings: List[Tuple[int, int, str, str, str, bool]] = []
    sections = da_total = hit_total = 0
    current: Optional[Section] = None
    test_name = ""
    pending = False
    seen: Set[Tuple[str, str]] = set()
    paths: Set[str] = set()

    def report(line: int, path: str, code: str, detail: str, warning: bool = False) -> None:
        findings.append((line, len(findings), path, code, detail, warning))

    def close(line: int) -> None:
        nonlocal current
        s = current
        assert s is not None
        for group, keys, count, hits in (("line", ("LF", "LH"), s["da"], s["hit"]),
                                         ("function", ("FNF", "FNH"), s["fn_count"], s["fn_hit"]),
                                         ("branch", ("BRF", "BRH"), s["br"], s["br_hit"])):
            present = [key in s["summary"] for key in keys]
            if (s[group] or any(present)) and not all(present):
                report(line, s["path"], "summary-missing", group)
            for key, actual in zip(keys, (count, hits)):
                if key in s["summary"]:
                    value, at = s["summary"][key]
                    if value != actual and not (group == "function" and FUNCTION_UNCHECKED.intersection(s["unchecked"])):
                        report(at, s["path"], "summary-mismatch", "%s claimed %d recomputed %d" % (key, value, actual))
        if s["unchecked"]:
            tags = sorted(s["unchecked"])
            report(s["unchecked_at"], s["path"], "unchecked-records", "%d %s" % (sum(s["unchecked"].values()), ",".join(tags)), True)
        current = None

    for line_no, line in enumerate(lines, 1):
        path = current["path"] if current else "-"
        if not line or line.startswith("#"):
            continue
        if any(ord(c) < 32 or ord(c) > 126 for c in line):
            report(line_no, path, "bad-line", "line is not printable ASCII")
            continue
        tag, sep, value = line.partition(":")
        if line == "end_of_record":
            if current:
                close(line_no)
            else:
                report(line_no, path, "stray-end-of-record", "no section is open")
            continue
        if tag == "TN" and sep:
            if current:
                report(line_no, path, "tn-inside-section", "test name inside a section")
            elif value and not NAME.fullmatch(value):
                report(line_no, path, "bad-tn", "test name is not allowed")
            else:
                if pending:
                    report(line_no, path, "dup-tn", "second test name")
                test_name = value
                pending = True
            continue
        if tag in ("SF", "KF") and sep:
            source = value
            if "," in source and number(source.split(",", 1)[0]):
                source = source.split(",", 1)[1]
            if not PATH.fullmatch(source):
                report(line_no, path, "bad-sf", "source path is not allowed")
                continue
            if current:
                report(line_no, path, "unterminated-section", "section open")
                close(line_no)
            sections += 1
            if (source, test_name) in seen:
                report(line_no, source, "dup-section", "same path and test name")
            elif source in paths:
                report(line_no, source, "same-path", "same path and another test name", True)
            seen.add((source, test_name))
            paths.add(source)
            pending = False
            current = {"path": source, "summary": {}, "da": 0, "hit": 0, "fn": set(), "fn_count": 0, "fnda": set(), "fn_hit": 0, "br": 0, "br_hit": 0, "da_seen": set(), "br_seen": set(), "line": False, "function": False, "branch": False, "unchecked": {}, "unchecked_at": 0}
            continue
        known = tag in SUMMARIES or tag in UNCHECKED or tag in ("DA", "FN", "FNDA", "BRDA")
        if not sep or not known:
            report(line_no, path, "unknown-record", tag if sep else "no record tag")
            continue
        if current is None:
            report(line_no, path, "record-outside-section", tag)
            continue
        s = current
        if tag in UNCHECKED:
            s["unchecked"][tag] = s["unchecked"].get(tag, 0) + 1
            if not s["unchecked_at"]:
                s["unchecked_at"] = line_no
        elif tag in SUMMARIES:
            if not number(value):
                report(line_no, path, "bad-summary", tag)
            elif tag in s["summary"]:
                report(line_no, path, "dup-summary", tag)
            else:
                s["summary"][tag] = (int(value), line_no)
        elif tag == "DA":
            parts = value.split(",")
            if len(parts) not in (2, 3, 4) or not number(parts[0], True) or not number(parts[1]):
                report(line_no, path, "bad-da", "line or count")
            elif len(parts) == 4 and (not number(parts[3], True) or int(parts[3]) <= int(parts[0]) or int(parts[3]) - int(parts[0]) > 127):
                report(line_no, path, "bad-da", "end line")
            else:
                n, count = int(parts[0]), int(parts[1])
                if n in s["da_seen"]:
                    report(line_no, path, "dup-da-line", "line %d" % n)
                s["da_seen"].add(n)
                s["line"] = True
                s["da"] += 1
                s["hit"] += count > 0
                da_total += 1
                hit_total += count > 0
        elif tag == "FN":
            parts = value.split(",", 2)
            if len(parts) < 2 or not number(parts[0], True) or not parts[-1]:
                report(line_no, path, "bad-fn", "field count")
            elif len(parts) == 3 and (not number(parts[1], True) or int(parts[1]) <= int(parts[0])):
                report(line_no, path, "bad-fn", "end line")
            else:
                name = parts[-1]
                if name in s["fn"]:
                    report(line_no, path, "dup-fn-name", name)
                s["fn"].add(name)
                s["fn_count"] += 1
                s["function"] = True
        elif tag == "FNDA":
            parts = value.split(",", 1)
            if len(parts) != 2 or not number(parts[0]) or not parts[1]:
                report(line_no, path, "bad-fnda", "count or name")
            else:
                count, name = int(parts[0]), parts[1]
                if name in s["fnda"]:
                    report(line_no, path, "dup-fnda", name)
                else:
                    s["fn_hit"] += count > 0 and name in s["fn"]
                s["fnda"].add(name)
                if name not in s["fn"]:
                    report(line_no, path, "fnda-orphan", name)
                s["function"] = True
        else:
            parts = value.split(",", 2)
            if len(parts) != 3 or "," not in parts[2]:
                report(line_no, path, "bad-brda", "line block or branch")
                continue
            branch, taken = parts[2].rsplit(",", 1)
            block = BLOCK.fullmatch(parts[1])
            if not number(parts[0], True) or not block or not branch or (block.group(1) is not None and int(block.group(1)) == 0):
                report(line_no, path, "bad-brda", "line block or branch")
            elif block.group(1) is not None and abs(int(block.group(1)) - int(parts[0])) > 127:
                report(line_no, path, "bad-brda", "location")
            elif taken != "-" and not number(taken):
                report(line_no, path, "bad-brda", "taken")
            else:
                key = (int(parts[0]), parts[1], branch)
                if key in s["br_seen"]:
                    report(line_no, path, "dup-brda", "line %s" % parts[0])
                s["br_seen"].add(key)
                s["branch"] = True
                s["br"] += 1
                s["br_hit"] += taken != "-" and int(taken) > 0
    eof = len(lines) + 1
    if current:
        report(eof, current["path"], "unterminated-section", "section open")
        close(eof)
    if pending:
        report(eof, "-", "tn-orphan", "test name has no section")
    findings.sort()
    output = ["%d %s %s %s" % (line, path, code, detail) for line, _, path, code, detail, _ in findings]
    bad = any(not item[-1] for item in findings)
    output.append("totals sections=%d da=%d hit=%d" % (sections, da_total, hit_total))
    output.append("verdict " + ("findings" if bad else "clean"))
    return "\n".join(output), int(bad)
