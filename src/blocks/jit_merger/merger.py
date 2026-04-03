from __future__ import annotations

from typing import Any, Dict, List, Optional


class JITMerger:
    """Replaces SQL UUID placeholders in narrative text with resolved values."""

    def merge(
        self,
        narrative_skeleton: str,
        sql_queries: Dict[str, str],
        query_rows: Optional[Dict[str, List[Dict[str, Any]]]],
    ) -> str:
        # Ensure merger receives both artifacts from async fan-out.
        _ = sql_queries
        if not query_rows:
            return narrative_skeleton

        merged = narrative_skeleton
        for sql_query_uuid, rows in query_rows.items():
            if not rows:
                continue
            value = self._extract_value(rows)
            placeholder = f"{{{{{sql_query_uuid}}}}}"
            merged = merged.replace(placeholder, str(value))
            # Fallback for cases where UUID appears without braces.
            merged = merged.replace(sql_query_uuid, str(value))
        return merged

    def _extract_value(self, rows: List[Dict[str, Any]]) -> Any:
        if len(rows) == 1 and len(rows[0]) == 1:
            return next(iter(rows[0].values()))
        return rows
