"""One-factor experiments. Fit on the normal prefix and calibrate only on its suffix."""
from hashlib import sha256
import numpy as np

from .core import (FAULTS, LAGS, LAG_GRID, MINUTES, MODELS, NAMES, QUANTILE,
                   QUANTILES, RUN_LENGTHS, START, Monitor, explain, save_csv, save_json)


def confirmed(flags, k):
    """A causal signal stays on while the trailing k points all exceed the limit."""
    if k < 1 or k > len(flags):
        raise ValueError("Invalid confirmation length.")
    counts = np.cumsum(np.r_[0, flags])
    return np.r_[np.zeros(k - 1, bool), counts[k:] - counts[:-k] == k]


def first_true(flags):
    """Return None on a miss. Index zero is a valid detection."""
    where = np.flatnonzero(flags)
    return int(where[0]) if len(where) else None


def performance(flags, sample, k):
    """Score a live stream and separately time a complete post-onset run."""
    live = confirmed(flags, k)
    pre = sample < START
    post = flags[~pre]
    # The offline timing convention matches the archived three-hit analysis.
    # No known onset is supplied to the live monitor.
    index = first_true(confirmed(post, k))
    live_index = first_true(live[~pre])
    return dict(
        pre_points=int(pre.sum()), fault_points=len(post),
        pre_alarms=int(live[pre].sum()), fault_alarms=int(live[~pre].sum()),
        pre_far_pct=float(100 * live[pre].mean()), fdr_pct=float(100 * live[~pre].mean()),
        first_alarm_sample=None if index is None else START + index,
        delay_min=None if index is None else index * MINUTES,
        run_start_min=None if index is None else (index - k + 1) * MINUTES,
        live_delay_min=None if live_index is None else live_index * MINUTES)


def explore(train, out):
    """Describe only the fitting prefix. Preserve extremes and repeated readings."""
    rows = []
    for name, x in zip(NAMES, train.T):
        q1, median, q3 = np.percentile(x, [25, 50, 75])
        fence = 1.5 * (q3 - q1)
        # Use the same whole-series denominator at every autocorrelation lag.
        centered = x - x.mean()
        ss = centered @ centered
        acf = {f"acf_{i}": float(centered[i:] @ centered[:-i] / ss) if ss else None
               for i in range(1, 11)}
        rows.append(dict(variable=name, mean=x.mean(), sd=x.std(ddof=1),
                         minimum=x.min(), q1=q1, median=median, q3=q3, maximum=x.max(),
                         outside_fences=int(((x < q1 - fence) | (x > q3 + fence)).sum()),
                         unique_values=len(np.unique(x)), **acf))
    save_csv(out / "eda.csv", rows)
    corr = np.corrcoef(train.T)
    pairs = [dict(left=NAMES[i], right=NAMES[j], r=corr[i, j])
             for i, j in zip(*np.triu_indices(len(NAMES), 1))]
    save_csv(out / "correlations.csv", sorted(pairs, key=lambda x: -abs(x["r"])))
    return rows, corr


def evaluate(data, train, calibration, out):
    """Score each model once. Reuse the scores for all thresholds and policies."""
    tables = {key: [] for key in ("lag", "threshold", "persistence")}
    rows, events, params, hashes, streams = [], [], {}, {}, {}
    sample = np.arange(LAGS + 1, len(data["d00_te.dat"]) + 1)
    for fault in FAULTS:
        streams[fault] = dict(sample=sample, minutes_from_onset=(sample - START) * MINUTES,
                              fault_active=(sample >= START).astype(int))

    for lag in LAG_GRID:
        model = Monitor.fit(train, lag)
        label = "PCA" if lag == 0 else "DPCA"
        # Obtain all valid scores and then slice to the common horizon of each study.
        scores = {i: model.score(data[f"d{i:02}_te.dat"], lag) for i in (0, *FAULTS)}
        cal_t, cal_q, _ = model.score(calibration, lag)
        designs = [("lag", max(LAG_GRID), QUANTILE, 1)]
        if lag in MODELS.values():
            designs += [("threshold", LAGS, p, 1) for p in QUANTILES]
            designs += [("persistence", LAGS, QUANTILE, k) for k in RUN_LENGTHS]

        for study, warmup, p, k in designs:
            cut = warmup - lag
            times = sample[warmup - LAGS:]
            limit = float(np.quantile(cal_q[cut:], p, method="linear"))
            if not np.isfinite(limit) or limit <= 0:
                raise ValueError("Invalid calibration limit.")
            normal = confirmed(scores[0][1][cut:] > limit, k)
            far = float(100 * normal.mean())
            base = study == "threshold" and p == QUANTILE
            if base:
                params[label] = dict(
                    lag=lag, components=len(model.loadings), variance=model.variance,
                    t2_limit=float(np.quantile(cal_t[cut:], p)), q_limit=limit,
                    validation_far_pct=float(100 * np.mean(cal_q[cut:] > limit)),
                    normal_far_pct=far, excluded=[n for n, keep in zip(NAMES, model.keep) if not keep])

            for fault in FAULTS:
                t2, q, energy = (v[cut:] for v in scores[fault])
                flags = q > limit
                result = performance(flags, times, k)
                tables[study].append(dict(
                    fault=fault, model=label, lag=lag, dimensions=len(model.center),
                    components=len(model.loadings), fit_windows=len(train)-lag,
                    calibration_windows=len(cal_q)-cut, first_sample=warmup+1,
                    quantile=p, consecutive=k, q_limit=limit, normal_points=len(normal),
                    normal_alarms=int(normal.sum()), normal_far_pct=far, **result))
                if not base:
                    continue

                # Keep the presentation metrics separate from exploratory settings.
                keys = ("pre_far_pct", "fdr_pct", "first_alarm_sample", "delay_min")
                rows.append(dict(fault=fault, model=label, normal_far_pct=far,
                                 **{key: result[key] for key in keys}))
                first = result["first_alarm_sample"]
                pos = None if first is None else first - int(times[0])
                event = explain(pos, energy, times, data[f"d{fault:02}_te.dat"], model)
                events.append(dict(fault=fault, model=label, first_alarm_window=event))
                hashes[f"{fault:02}_{label}"] = sha256(flags.astype("uint8").tobytes()).hexdigest()
                streams[fault].update({label + "_T2": t2, label + "_Q": q,
                                       label + "_alarm": flags.astype(int)})

    for study, table in tables.items():
        save_csv(out / f"{study}.csv", table)
    for fault, stream in streams.items():
        save_csv(out / f"fault_{fault:02}_scores.csv",
                 [dict(zip(stream, values)) for values in zip(*stream.values())])
    rows.sort(key=lambda r: (r["fault"], r["model"] != "PCA"))
    events.sort(key=lambda r: (r["fault"], r["model"] != "PCA"))
    three = {(r["fault"], r["model"]): r for r in tables["persistence"] if r["consecutive"] == 3}
    timing = []
    for row in rows:
        policy = three[row["fault"], row["model"]]
        timing.append(dict(fault=row["fault"], model=row["model"],
                           single_point_delay_min=row["delay_min"],
                           first_three_consecutive_start_min=policy["run_start_min"],
                           third_point_confirmation_min=policy["delay_min"]))
    save_csv(out / "comparison.csv", rows)
    save_csv(out / "alarm_persistence.csv", timing)
    save_json(out / "alarm_events.json", events)
    return params, hashes, rows, timing, events, tables, streams
