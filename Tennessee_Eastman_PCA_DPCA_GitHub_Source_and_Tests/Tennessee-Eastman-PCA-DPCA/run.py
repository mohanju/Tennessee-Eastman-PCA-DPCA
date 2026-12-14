"""Reproduce the Tennessee Eastman lab with one local, read-only data source."""
import argparse
from datetime import datetime
from importlib.metadata import version
import os
from pathlib import Path
import platform
from zipfile import BadZipFile

# Set these before importing NumPy to reduce BLAS scheduling differences.
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np

from te.core import (FAULTS, LAGS, LAG_GRID, MINUTES, QUANTILE, QUANTILES, RUN_LENGTHS,
                     START, TRAIN_FRACTION, VARIANCE_TARGET, load_data, save_json)
from te.experiments import evaluate, explore
from te.verify import check_inputs, verify

ROOT = Path(__file__).resolve().parent


def run(source, parent, figures=True):
    """Check the input identity before fitting or creating an output directory."""
    data, audit = load_data(source, FAULTS)
    check_inputs(audit)
    normal = data["d00.dat"]
    split = int(len(normal) * TRAIN_FRACTION)
    train, calibration = normal[:split], normal[split:]
    out = parent / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    out.mkdir(parents=True, exist_ok=False)
    print(f"Output directory: {out}", flush=True)

    # All preprocessing, model selection and EDA use only the fit prefix.
    eda, corr = explore(train, out)
    params, hashes, rows, timing, events, tables, streams = evaluate(data, train, calibration, out)
    packages = ["numpy", "reportlab", "pypdfium2", "pillow", "charset-normalizer"]
    save_json(out / "protocol.json", dict(
        source="Braatz TE", files=audit, python=platform.python_version(), os=platform.system(),
        versions={p: version(p) for p in packages}, training_rows=split, calibration_rows=len(calibration),
        variance_target=VARIANCE_TARGET, quantile=QUANTILE, alarm_rule="Q > limit",
        quantile_method="linear", lag_grid=LAG_GRID, quantiles=QUANTILES, persistence=RUN_LENGTHS,
        faults=FAULTS, fault_onset=START, sample_interval_min=MINUTES, first_scored_sample=LAGS+1,
        lag_study_first_sample=max(LAG_GRID)+1, models=params, random_seed=None,
        alarm_hashes=hashes, figures=figures))
    checks = verify(params, hashes, rows, timing, events, tables)
    if figures:
        from te.plots import render
        render(out, eda, corr, params, rows, events, tables, streams)
    # A complete run is identifiable even if an earlier attempt was interrupted.
    save_json(out / "verification.json", checks)
    print(checks)
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True, help="Braatz ZIP or directory of DAT files")
    parser.add_argument("--output", type=Path, default=ROOT / "results", help="Parent for fresh runs")
    parser.add_argument("--no-figures", action="store_true", help="Skip PDF and PNG generation")
    args = parser.parse_args()
    try:
        run(args.data, args.output, not args.no_figures)
    except (OSError, ValueError, BadZipFile, np.linalg.LinAlgError) as exc:
        parser.exit(1, f"Run failed: {exc}\n")
