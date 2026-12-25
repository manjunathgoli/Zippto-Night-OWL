"""Generates reproducible Jupyter notebooks wrapping the modular analytics pipeline."""

from __future__ import annotations

from pathlib import Path

import nbformat as nbf

NB_DIR = Path(__file__).resolve().parent.parent / "notebooks"


def build_notebooks() -> None:
    NB_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        (
            "01_data_exploration.ipynb",
            "01 — Data Exploration & Raw Schema Audit",
            "Inspects all 7 raw Zippto Night Owl v1.1 source files, timestamp conventions, city variants, duplicates, refunds, and FK integrity.",
            'from src.explore_raw import run_exploration\n'
            'summary = run_exploration()\n'
            'print("Raw rows:", summary["shapes"]["orders"]["rows"], "| UTC:", summary["utc_ends_with_Z"])\n',
        ),
        (
            "02_data_cleaning.ipynb",
            "02 — Deterministic Data Cleaning & Star Schema",
            "Runs UTC→IST normalization, 13→4 canonical city mapping, audited deduplication (3,702 rows), test-order removal, refund linkage, and 896-row store-night calendar build into DuckDB + Parquet.",
            'from src.data_cleaning import run_cleaning_pipeline\n'
            'ps = run_cleaning_pipeline()\n'
            'for k in ["raw_row_count", "duplicate_rows_removed_total", "test_rows_removed_after_dedup", "delivered_orders_clean_16w", "eligible_store_nights"]:\n'
            '    print(k, ps[k])\n',
        ),
        (
            "03_business_analysis.ipynb",
            "03 — All 12 Mandatory Business Questions (DuckDB SQL)",
            "Executes all 26 DuckDB SQL analytical queries across sql/01..04_*.sql and displays Q1–Q12 results.",
            'import pandas as pd\n'
            'from src.sql_runner import run_all_sql_scripts\n'
            'res = run_all_sql_scripts()\n'
            'for q in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6", "Q7", "Q8", "Q9", "Q12"]:\n'
            '    print("\\n===", q, "===")\n'
            '    print(pd.DataFrame(res[q]["rows"]).to_string(index=False))\n',
        ),
        (
            "04_unit_economics.ipynb",
            "04 — Unit Economics, Break-Even & Sensitivity Analysis",
            "Calculates full revenue/cost waterfall, city & store night break-even volumes, volume-leverage curve, and hypothetical sensitivity scenarios.",
            'import pandas as pd\n'
            'from src.unit_economics import run_unit_economics\n'
            'ue = run_unit_economics()\n'
            'print("Break-even:", ue["breakeven"])\n'
            'print(pd.DataFrame(ue["city_night_ue"]).to_string(index=False))\n'
            'print(pd.DataFrame(ue["sensitivity_scenarios"]).to_string(index=False))\n',
        ),
        (
            "05_experiment_analysis.ipynb",
            "05 — Randomized Experiment, Novelty Decay & Forecast",
            "Validates randomization (SRM + SMD), computes ITT outcomes via B=5,000 customer-level bootstrap with Holm-Bonferroni adjustment, weekly novelty decay, Bonus A, and 4-week demand forecast.",
            'import pandas as pd\n'
            'from src.experiment_analysis import run_experiment_analysis\n'
            'from src.forecasting import run_forecasting\n'
            'exp = run_experiment_analysis()\n'
            'print("SRM:", exp["randomization"]["srm"])\n'
            'print(pd.DataFrame(exp["outcomes"])[["metric", "treatment", "control", "rel_lift_pct", "p_value", "p_value_holm_adjusted"]].to_string(index=False))\n'
            'print("\\nNovelty Trend:", exp["novelty_trend"])\n'
            'print(pd.DataFrame(exp["weekly_novelty"])[["week_num", "treat_night_freq", "ctrl_night_freq", "freq_lift_pct", "freq_p_value"]].to_string(index=False))\n'
            'fc = run_forecasting()\n'
            'print("\\nForecast Backtest:")\n'
            'print(pd.DataFrame(fc["backtest_metrics"]).to_string(index=False))\n',
        ),
    ]
    for fname, title, desc, code in specs:
        nb = nbf.v4.new_notebook()
        nb.cells = [
            nbf.v4.new_markdown_cell(f"# {title}\n\n{desc}"),
            nbf.v4.new_code_cell(
                "import sys\nfrom pathlib import Path\nROOT = Path.cwd().parent\n"
                "if str(ROOT) not in sys.path:\n    sys.path.insert(0, str(ROOT))\n"
            ),
            nbf.v4.new_code_cell(code),
        ]
        nbf.write(nb, NB_DIR / fname)
    print(f"Generated {len(specs)} notebooks in {NB_DIR}")


if __name__ == "__main__":
    build_notebooks()
