from __future__ import annotations

import re
from typing import List


def expected_ops(query: str, category: str) -> set[str]:
    q = query.lower()
    if category == "Management":
        return {"management"}

    ops: set[str] = set()
    if "how many" in q or "count" in q or "number of" in q:
        ops.add("count")
    if "average" in q or "avg" in q:
        ops.add("avg")
    if "total" in q or "combined" in q or "sum" in q:
        ops.add("sum")
    if any(token in q for token in ["cheapest", "lowest", "minimum", "least"]):
        ops.add("min_like")
    if any(token in q for token in ["highest", "most expensive", "top", "best", "maximum", "worst"]):
        ops.add("max_like")
    return ops


def detected_ops(sql_text: str) -> set[str]:
    s = re.sub(r"\s+", " ", sql_text.lower()).strip()
    ops: set[str] = set()
    if re.search(r"\bcount\s*\(", s):
        ops.add("count")
    if re.search(r"\bavg\s*\(", s):
        ops.add("avg")
    if re.search(r"\bsum\s*\(", s):
        ops.add("sum")

    has_min = re.search(r"\bmin\s*\(", s) is not None
    has_max = re.search(r"\bmax\s*\(", s) is not None
    has_asc_limit = re.search(r"\border\s+by\b.+\basc\b", s) is not None and re.search(r"\blimit\s+1\b", s) is not None
    has_desc_limit = re.search(r"\border\s+by\b.+\bdesc\b", s) is not None and re.search(r"\blimit\s+1\b", s) is not None
    if has_min or has_asc_limit:
        ops.add("min_like")
    if has_max or has_desc_limit:
        ops.add("max_like")

    if re.search(r"^\s*(insert|update|delete|create|alter|drop)\b", s):
        ops.add("management")
    if s.startswith("select"):
        ops.add("select")
    return ops


def evaluate_semantics(query: str, category: str, sql_texts: List[str], sql_valid: bool) -> tuple[bool, str]:
    if not sql_texts:
        return False, "no_sql_generated"

    expected = expected_ops(query, category)
    detected: set[str] = set()
    for sql_text in sql_texts:
        detected |= detected_ops(sql_text)

    if category == "Management":
        return ("management" in detected), "management_expected"

    if not sql_valid:
        return False, "invalid_sql"

    missing = sorted(op for op in expected if op not in detected)
    if missing:
        return False, f"missing_ops:{','.join(missing)}"
    return True, "ok"
