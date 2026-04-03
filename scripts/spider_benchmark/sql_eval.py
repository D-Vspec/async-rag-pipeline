from __future__ import annotations

import shutil
import sqlite3
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


VES_SMOOTHING_MS = 1.0


def spider_sqlite_db_path(dataset_root: Path, selected_database: str) -> Path:
    return dataset_root / "database" / selected_database / f"{selected_database}.sqlite"


def as_sql_list(value: Any) -> List[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value.strip() else []
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    return []


def canonical_rows(rows: List[tuple]) -> List[tuple]:
    return sorted(rows, key=lambda r: repr(r))


def outputs_match_rows_only(pred_out: List[Dict[str, Any]], gold_out: List[Dict[str, Any]]) -> bool:
    if len(pred_out) != len(gold_out):
        return False

    for pred_stmt, gold_stmt in zip(pred_out, gold_out):
        pred_type = pred_stmt.get("type")
        gold_type = gold_stmt.get("type")
        if pred_type != gold_type:
            return False

        if pred_type == "select":
            if pred_stmt.get("rows") != gold_stmt.get("rows"):
                return False
            continue

        if pred_stmt.get("rowcount") != gold_stmt.get("rowcount"):
            return False

    return True


def validate_sql_against_sqlite(sql_text: str, selected_database: str, dataset_root: Path) -> tuple[bool, Optional[str]]:
    db_path = spider_sqlite_db_path(dataset_root, selected_database)
    if not db_path.exists():
        return False, f"SQLite database not found: {db_path}"

    try:
        with sqlite3.connect(str(db_path)) as conn:
            conn.execute("EXPLAIN QUERY PLAN " + sql_text)
        return True, None
    except Exception as exc:
        return False, str(exc)


def run_sql_bundle_on_copy(
    *,
    base_db_path: Path,
    preprocess_sql: List[str],
    sql_list: List[str],
) -> tuple[bool, List[Dict[str, Any]], float, Optional[str]]:
    tmp_file = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
    tmp_path = Path(tmp_file.name)
    tmp_file.close()
    shutil.copy2(base_db_path, tmp_path)

    t0 = time.perf_counter()
    try:
        outputs: List[Dict[str, Any]] = []
        with sqlite3.connect(str(tmp_path)) as conn:
            cur = conn.cursor()
            for stmt in preprocess_sql:
                cur.execute(stmt)

            for stmt in sql_list:
                cur.execute(stmt)
                if cur.description is not None:
                    rows = cur.fetchall()
                    outputs.append(
                        {
                            "type": "select",
                            "columns": [d[0] for d in cur.description],
                            "rows": canonical_rows(rows),
                        }
                    )
                else:
                    outputs.append(
                        {
                            "type": "mutation",
                            "rowcount": cur.rowcount,
                        }
                    )
            conn.commit()

        elapsed_ms = (time.perf_counter() - t0) * 1000
        return True, outputs, round(elapsed_ms, 2), None
    except Exception as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000
        return False, [], round(elapsed_ms, 2), str(exc)
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


def compute_ex_and_ves(
    *,
    selected_database: str,
    dataset_root: Path,
    preprocess_sql: List[str],
    predicted_sql: List[str],
    gold_sql: List[str],
) -> Dict[str, Any]:
    if not gold_sql:
        return {
            "gold_sql_available": False,
            "pred_exec_ok": None,
            "gold_exec_ok": None,
            "pred_exec_ms": None,
            "gold_exec_ms": None,
            "execution_accuracy": None,
            "ves_score": None,
            "generated_sql_result": None,
            "expected_sql_result": None,
            "ex_error": "gold_sql_missing",
        }

    db_path = spider_sqlite_db_path(dataset_root, selected_database)
    if not db_path.exists():
        return {
            "gold_sql_available": True,
            "pred_exec_ok": None,
            "gold_exec_ok": None,
            "pred_exec_ms": None,
            "gold_exec_ms": None,
            "execution_accuracy": None,
            "ves_score": None,
            "generated_sql_result": None,
            "expected_sql_result": None,
            "ex_error": f"sqlite_db_missing:{db_path}",
        }

    pred_ok, pred_out, pred_ms, pred_err = run_sql_bundle_on_copy(
        base_db_path=db_path,
        preprocess_sql=preprocess_sql,
        sql_list=predicted_sql,
    )
    gold_ok, gold_out, gold_ms, gold_err = run_sql_bundle_on_copy(
        base_db_path=db_path,
        preprocess_sql=preprocess_sql,
        sql_list=gold_sql,
    )

    ex = bool(pred_ok and gold_ok and outputs_match_rows_only(pred_out, gold_out))
    ves = 0.0
    if ex:
        ves = min(1.0, (gold_ms + VES_SMOOTHING_MS) / (pred_ms + VES_SMOOTHING_MS))

    err_parts = []
    if pred_err:
        err_parts.append(f"pred:{pred_err}")
    if gold_err:
        err_parts.append(f"gold:{gold_err}")

    return {
        "gold_sql_available": True,
        "pred_exec_ok": pred_ok,
        "gold_exec_ok": gold_ok,
        "pred_exec_ms": pred_ms,
        "gold_exec_ms": gold_ms,
        "execution_accuracy": ex,
        "ves_score": round(ves, 4),
        "generated_sql_result": pred_out,
        "expected_sql_result": gold_out,
        "ex_error": "; ".join(err_parts) if err_parts else None,
    }
