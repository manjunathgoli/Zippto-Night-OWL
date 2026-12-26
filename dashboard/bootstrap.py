"""Prepare dashboard data on first launch without committing assignment data."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from src.data_loader import AUDIT_DIR, DATA_PROCESSED_DIR, PROJECT_ROOT, REPORTS_DIR, REQUIRED_FILES

DATASET_URL = (
    "https://d2ufls9ug2ki79.cloudfront.net/uploaded/"
    "1797833337810-zippto_night_owl_v1.1.zip"
)
RAW_DIR = PROJECT_ROOT / "data" / "raw"
READY_FILES = (
    DATA_PROCESSED_DIR / "fact_orders.parquet",
    DATA_PROCESSED_DIR / "fact_store_nights.parquet",
    AUDIT_DIR / "pipeline_summary.json",
    REPORTS_DIR / "unit_economics_results.json",
    REPORTS_DIR / "experiment_results.json",
    REPORTS_DIR / "forecast_results.json",
    REPORTS_DIR / "reconciliation_audit.json",
    REPORTS_DIR / "sql_results.json",
)


def ensure_dashboard_data() -> None:
    """Download and build the public assignment data only when artifacts are absent."""
    if all(path.is_file() for path in READY_FILES):
        return

    if sys.version_info[:2] >= (3, 14):
        running = f"{sys.version_info[0]}.{sys.version_info[1]}"
        raise RuntimeError(
            f"The first-launch analytics build is verified on Python 3.12, but this app is running Python {running}. "
            "Redeploy it with Python 3.12 selected in Streamlit Community Cloud Advanced settings. "
            "Community Cloud cannot change the Python version of an existing app; delete and redeploy it."
        )

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if not all((RAW_DIR / name).is_file() for name in REQUIRED_FILES):
        archive_path = RAW_DIR / "zippto_night_owl_v1.1.zip"
        request = Request(DATASET_URL, headers={"User-Agent": "Zippto-Night-Owl-Dashboard/1.0"})
        with urlopen(request, timeout=120) as response, archive_path.open("wb") as target:
            shutil.copyfileobj(response, target)

        found: set[str] = set()
        with zipfile.ZipFile(archive_path) as archive:
            allowed = set(REQUIRED_FILES)
            for member in archive.infolist():
                if member.is_dir():
                    continue
                filename = Path(member.filename).name
                if filename not in allowed:
                    continue
                destination = RAW_DIR / filename
                with archive.open(member) as source, destination.open("wb") as target:
                    shutil.copyfileobj(source, target)
                found.add(filename)
        archive_path.unlink(missing_ok=True)
        missing = sorted(set(REQUIRED_FILES) - found)
        if missing:
            raise RuntimeError(f"Dataset archive is missing required files: {', '.join(missing)}")

    try:
        result = subprocess.run(
            [sys.executable, "-m", "src.run_pipeline"],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=900,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        output = "\n".join(
            part.decode("utf-8", errors="replace") if isinstance(part, bytes) else (part or "")
            for part in (exc.stdout, exc.stderr)
        )
        raise RuntimeError(f"Analytics build exceeded 15 minutes. Last output:\n{output[-12000:]}") from exc

    if result.returncode:
        details = (result.stdout + "\n" + result.stderr)[-16000:]
        raise RuntimeError(
            f"Analytics build exited with status {result.returncode}. Last pipeline output:\n{details}"
        )

    missing_outputs = [str(path.relative_to(PROJECT_ROOT)) for path in READY_FILES if not path.is_file()]
    if missing_outputs:
        raise RuntimeError(f"Analytics pipeline did not create required dashboard files: {', '.join(missing_outputs)}")
