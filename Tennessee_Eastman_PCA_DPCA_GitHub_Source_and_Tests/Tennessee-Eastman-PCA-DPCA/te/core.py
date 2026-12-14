"""Data checks and PCA operations shared by the reference and sensitivity runs."""
from dataclasses import dataclass
from hashlib import sha256
import csv
import io
import json
from pathlib import Path
import zipfile

import numpy as np

NAMES = [f"XMEAS({i})" for i in range(1, 42)] + [f"XMV({i})" for i in range(1, 12)]
FAULTS = {
    1: "A/C feed ratio step",
    4: "Reactor cooling water temperature step",
    6: "A feed loss",
    11: "Reactor cooling water temperature fluctuations",
    13: "Slow reaction kinetics drift",
    15: "Condenser cooling water valve sticking",
}
START = 161  # One-based first affected sample, after 160 normal samples.
MINUTES = 3
TRAIN_FRACTION = 0.70
VARIANCE_TARGET = 0.95
QUANTILE = 0.95
LAGS = 2


LAG_GRID = tuple(range(6))
QUANTILES = (0.90, 0.95, 0.975, 0.99)
RUN_LENGTHS = (1, 2, 3, 5)
MODELS = {"PCA": 0, "DPCA": LAGS}


def load_data(source, faults):
    """Read data in memory, including transposed normal data in some mirrors."""
    files = ["d00.dat", "d00_te.dat"] + [f"d{fault:02}_te.dat" for fault in faults]
    if source.is_dir():
        payloads = {name: (source / name).read_bytes() for name in files}
    else:
        payloads = {}
        with zipfile.ZipFile(source) as archive:
            for name in files:
                matches = [entry for entry in archive.infolist()
                           if Path(entry.filename).name == name and not entry.is_dir()]
                if len(matches) != 1:
                    raise ValueError(f"Expected one copy of {name}, found {len(matches)}.")
                payloads[name] = archive.read(matches[0])

    data, audit = {}, {}
    for name, raw in payloads.items():
        matrix = np.loadtxt(io.BytesIO(raw), ndmin=2)
        original_shape = matrix.shape
        if matrix.shape[0] == len(NAMES) and matrix.shape[1] != len(NAMES):
            matrix = matrix.T
        expected = (500,) if name == "d00.dat" else (960,)
        if matrix.shape[1] != len(NAMES) or len(matrix) not in expected:
            raise ValueError(f"Unexpected Braatz data shape in {name}: {original_shape}")
        if not np.isfinite(matrix).all():
            raise ValueError(f"Non-finite values in {name}. Check the original data.")
        audit[name] = dict(sha256=sha256(raw).hexdigest(), original_shape=original_shape,
                           samples=len(matrix), variables=len(NAMES), nonfinite=0,
                           duplicate_rows=len(matrix) - len(np.unique(matrix, axis=0)))
        data[name] = matrix
    return data, audit


def lag_matrix(data, lag):
    """Rows are [x(t), x(t-1), ...]. Call separately for every run and split."""
    if lag < 0 or lag >= len(data):
        raise ValueError("Lag must be nonnegative and shorter than the run.")
    return np.hstack([data[lag - k:len(data) - k] for k in range(lag + 1)])


@dataclass
class Monitor:
    lag: int
    mean: np.ndarray
    scale: np.ndarray
    keep: np.ndarray
    center: np.ndarray
    loadings: np.ndarray
    eigenvalues: np.ndarray
    variance: float

    @classmethod
    def fit(cls, train, lag):
        """Use identical normal-training scales for every copy of a variable."""
        keep = np.ptp(train, axis=0) > 0
        active = train[:, keep]
        if active.shape[1] < 2:
            raise ValueError("Too few varying training variables.")
        mean = active.mean(axis=0)
        scale = active.std(axis=0, ddof=1)
        x = lag_matrix((active - mean) / scale, lag)
        center = x.mean(axis=0)
        # Select the smallest basis that explains at least 95% of training variance.
        _, singular, vectors = np.linalg.svd(x - center, full_matrices=False)
        eigenvalues = singular ** 2 / (len(x) - 1)
        explained = np.cumsum(eigenvalues) / eigenvalues.sum()
        count = int(np.searchsorted(explained, VARIANCE_TARGET)) + 1
        if count >= x.shape[1]:
            raise ValueError("No residual dimensions remain at the selected variance target.")
        return cls(lag, mean, scale, keep, center, vectors[:count], eigenvalues[:count],
                   float(explained[count - 1]))

    def score(self, data, warmup=LAGS):
        """Align scored samples after warmup and pool energy over lags."""
        if not self.lag <= warmup < len(data):
            raise ValueError("Warmup must cover the lag and leave scored samples.")
        z = (data[:, self.keep] - self.mean) / self.scale
        x = lag_matrix(z, self.lag)[warmup - self.lag:] - self.center
        scores = x @ self.loadings.T
        t2 = np.sum(scores ** 2 / self.eigenvalues, axis=1)
        residual = x - scores @ self.loadings
        # Reshape in lag-major order so one sensor has a single contribution.
        energy = (residual ** 2).reshape(len(x), self.lag + 1, -1)
        contribution = np.zeros((len(x), len(self.keep)))
        contribution[:, self.keep] = energy.sum(axis=1)
        return t2, contribution.sum(axis=1), contribution


def explain(first, contribution, sample, x, model):
    """Attribute Q over the first three available samples starting at the alarm."""
    if first is None:
        return None
    window = slice(first, first + 3)
    energy = contribution[window].sum(axis=0)
    share = 100 * energy / energy.sum()
    indices = sample[window] - 1
    deviation = np.zeros(len(NAMES))
    deviation[model.keep] = (x[indices][:, model.keep].mean(axis=0) - model.mean) / model.scale
    top = [dict(variable=NAMES[i], q_share_pct=float(share[i]), mean_current_z=float(deviation[i]))
           for i in np.argsort(-share)[:5] if share[i] > 0]
    return dict(start=int(indices[0] + 1), end=int(indices[-1] + 1), top_variables=top)


def save_csv(path, rows):
    """Create a UTF-8 table without replacing an earlier output."""
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def save_json(path, obj):
    """Reject non-finite JSON values so downstream tools can read the audit."""
    with path.open("x", encoding="utf-8") as stream:
        json.dump(obj, stream, indent=2, allow_nan=False)
