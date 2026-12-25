"""Executes all modular SQL scripts against DuckDB and exports validated outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Tuple

import duckdb
import pandas as pd

from src.data_loader import DATA_PROCESSED_DIR, REPORTS_DIR, SQL_DIR, ensure_output_dirs


def parse_named_queries(sql_path: Path) -> List[Tuple[str, str]]:
    """Split a SQL file into (label, query) tuples using '-- TAG:' header comments."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"(?=^--\s*([A-Z]{1,4}\d+)\s*:)", re.MULTILINE)
    parts = pattern.split(text)
    queries: List[Tuple[str, str]] = []
    # parts[0] is preamble before first match, then alternating (label, chunk)
    i = 1
    while i + 1 < len(parts):
        label = parts[i].strip()
        chunk = parts[i + 1]
        # Extract SQL statements (up to the first semicolon)
        stmt_lines = []
        found_sql = False
        for line in chunk.splitlines():
            stripped = line.strip()
            if not found_sql and (stripped.startswith("--") or stripped == ""):
                continue
            found_sql = True
            stmt_lines.append(line)
            if ";" in stripped:
                break
        sql = "\n".join(stmt_lines).strip()
        # Strip trailing comment after semicolon if any
        if ";" in sql:
            sql = sql.split(";", 1)[0].strip()
        if sql:
            queries.append((label, sql))
        i += 2
    return queries


def run_all_sql_scripts() -> Dict[str, dict]:
    ensure_output_dirs()
    db_path = DATA_PROCESSED_DIR / "zippto.duckdb"
    if not db_path.exists():
        raise FileNotFoundError(f"DuckDB database not found at {db_path}. Run src.data_cleaning first.")

    con = duckdb.connect(str(db_path), read_only=True)
    all_results: Dict[str, dict] = {}

    sql_files = [
        "01_data_quality.sql",
        "02_business_questions.sql",
        "03_unit_economics.sql",
        "04_experiment_analysis.sql",
    ]
    try:
        for fname in sql_files:
            fpath = SQL_DIR / fname
            named = parse_named_queries(fpath)
            for label, query in named:
                df = con.execute(query).df()
                # Serialize records safely
                records = json.loads(df.to_json(orient="records", date_format="iso"))
                all_results[label] = {
                    "file": fname,
                    "query": query,
                    "columns": list(df.columns),
                    "rows": records,
                }
                print(f"\n=== [{label}] ({fname}) ===")
                print(df.to_string(index=False))
    finally:
        con.close()

    with open(REPORTS_DIR / "sql_results.json", "w", encoding="utf-8") as fh:
        json.dump(all_results, fh, indent=2)
    print(f"\nSaved {len(all_results)} SQL query results to {REPORTS_DIR / 'sql_results.json'}")
    return all_results


if __name__ == "__main__":
    run_all_sql_scripts()
