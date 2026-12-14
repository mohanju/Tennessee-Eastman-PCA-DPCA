# Does process history improve fault detection?

MFE411TC · Case 4 · Tennessee Eastman process monitoring

This repository compares static PCA with dynamic PCA (DPCA) on six simulated disturbances. Both models learn from normal operation. The primary question is whether including the two previous observations improves fault-period coverage and shortens the time to an alarm at an acceptable false alarm rate.

**Main result.** On Fault 11, DPCA flagged 727 of 800 affected points versus 505 for PCA. Its first alarm arrived 15 minutes later. On an independent normal run it flagged 62 of 958 points versus 38 for PCA. These figures describe one realization of each fault.

## Reproduce the experiment

Use 64-bit CPython 3.12 (tested on Windows with 3.12.14). Run commands from the repository root.

1. Obtain the [Braatz benchmark mirror at the tested revision](https://github.com/camaramm/tennessee-eastman-profBraatz/tree/0643318858ce7c87292bd59820b459e12a13d009) separately under the applicable data terms. Keep the [ZIP](https://github.com/camaramm/tennessee-eastman-profBraatz/archive/0643318858ce7c87292bd59820b459e12a13d009.zip) outside this repository. The commands below assume the local filename `tennessee-eastman-profBraatz-master.zip` one directory above the repository. Substitute the actual path, including the revision suffix if present.
2. Create a clean environment and install the exact package versions below. The unit tests work without the dataset.
3. Run the analysis. Each invocation writes a fresh timestamped subdirectory under `results/`. Look for PASS and `verification.json`.

### Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run.py --data "../tennessee-eastman-profBraatz-master.zip"
$run = Get-ChildItem results -Directory | Sort-Object Name -Descending | Select-Object -First 1
.\.venv\Scripts\python.exe check_run.py $run.FullName
```

### macOS or Linux

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python run.py --data ../tennessee-eastman-profBraatz-master.zip
.venv/bin/python check_run.py "$(ls -d results/run_* | sort | tail -1)"
```

The data argument also accepts a directory directly containing the eight files below. ZIP input is read in memory without extraction. Use `--output results` to specify the parent directory or `--no-figures` for numeric checks only. Keep any custom output outside version control. In PyCharm choose the same interpreter, use `run.py` as the script, set the working directory to this repository and pass `--data "../tennessee-eastman-profBraatz-master.zip"` as parameters.

## Inputs and chronology

| File | Purpose |
| --- | --- |
| d00.dat | Normal data, stored as 52 × 500 and transposed to 500 × 52 |
| d00_te.dat | Independent normal test, 960 observations |
| d01_te.dat | A/C feed ratio step |
| d04_te.dat | Reactor cooling water inlet temperature step |
| d06_te.dat | A feed loss |
| d11_te.dat | Random reactor cooling water inlet temperature variation |
| d13_te.dat | Slow drift in reaction kinetics |
| d15_te.dat | Condenser cooling water valve sticking |

The mirror's generic readme mentions 480 training observations. The actual normal file here contains 500. SHA-256 digests in [the baseline manifest](reference/baseline.json) identify the eight exact inputs. Each test has 41 measurements followed by 11 manipulated variables. All sample indices are one-based. Each fault trajectory starts with 160 normal observations followed by 800 affected observations, sampled every three minutes. The fault begins at sample 161, eight hours into the experiment.

## Design and metrics

- Fit the scaler and PCA basis to the first 350 normal points. Reserve the last 150 for limits. Construct lag windows independently in each split and run. A DPCA row contains the present and two previous standardized vectors. Exclude constant fitting channels. Use sample standard deviations and center the resulting lag matrix.
- Keep the smallest number of singular directions explaining at least 95% of training variance. This gives 36 of 52 dimensions for PCA and 79 of 156 for DPCA. Full SVD is deterministic. No random splitting or sampling is used. The seed is recorded as null. BLAS thread counts are set to one.
- With centered row x, loading rows P, scores t = x Pᵀ and eigenvalues λ, compute T² = Σ t²/λ and Q = ‖x − t P‖². Estimate separate limits using linear empirical quantiles. Only **Q strictly greater than its own limit** raises an alarm. T² provides context. The 95% variance target and 95th calibration percentile serve different purposes.
- Baseline scoring starts at sample 3 for both models. The calibration, independent normal, pre-fault and affected counts are 148, 958, 158 and 800. FAR is the percentage of active alarm points in each normal interval. FDR is the percentage of active points in the affected interval. A zero delay means immediate detection. A blank delay means no detection. Delay in minutes equals (first qualifying sample − 161) × 3.
- Pool squared residuals by physical channel across lags and across the three available samples beginning at the first alarm. Divide by total window energy. The five largest shares identify inspection candidates. Current-value z-scores use the same window without lag pooling. These retrospective windows may contain points below the limit. 

## Trace results to code

| Report topic | Implementation | Files in each run |
| --- | --- | --- |
| Integrity, dimensions, exclusions, protocol | [run.py](run.py), [core.py](te/core.py) | protocol.json |
| Normal-data EDA | [explore](te/experiments.py) | eda.csv, correlations.csv, figures/eda.* |
| Six faults and two detectors | [evaluate](te/experiments.py) | comparison.csv, fault_XX_scores.csv, figures/comparison.* |
| First alarm and interpretation | [explain](te/core.py), [plots](te/plots.py) | alarm_events.json, figures/fault_XX.* |
| Lag, Q limit and persistence | [experiments](te/experiments.py) | lag.csv, threshold.csv, persistence.csv, alarm_persistence.csv and matching study figures |
| Regression and independent checks | [verify](te/verify.py), [check_run.py](check_run.py) | verification.json and console output |

[Results and interpretation](RESULTS.md) gives the report values and limitations. Use PDF for scalable report figures and PNG for presentations. The 11 widescreen charts are accompanied by four single-column report graphics. All 15 charts are exported to PDF and PNG.
 
### Written report cross-reference

| Report element | Reproducible source |
| --- | --- |
| Figure 1, normal autocorrelation | eda.csv → report_autocorrelation |
| Table I, paired results | comparison.csv, in order PCA then DPCA |
| Figure 2, onset of Fault 11 | fault_11_scores.csv and protocol.json → report_onset |
| Figure 3, Fault 04 residual shares | alarm_events.json → report_contributions |
| Table II, Fault 11 at lags 0 to 5 | lag.csv, filter fault 11 |
| Figure 4, calibration percentile | threshold.csv, filter fault 11 → report_thresholds |
| Table III, Fault 15 confirmation | persistence.csv, filter fault 15 |

[Report graphics](te/report_figures.py) run automatically with the standard command. The manuscript, source dataset and detailed score files are deliberately excluded from version control. A separate report reference list identifies the studies below.

- J. J. Downs and E. F. Vogel (1993), [A plant-wide industrial process control problem](https://doi.org/10.1016/0098-1354(93)80018-I).
- S. Yin et al. (2012), [A comparison study of basic data-driven fault diagnosis and process monitoring methods on the benchmark Tennessee Eastman process](https://doi.org/10.1016/j.jprocont.2012.06.009).
- W. Ku, R. H. Storer and C. Georgakis (1995), [Disturbance detection and isolation by dynamic principal component analysis](https://doi.org/10.1016/0169-7439(95)00076-3).

## Validation and troubleshooting

The [frozen comparison](reference/comparison.csv), [three-point timings](reference/alarm_persistence.csv) and manifest were derived from the original project run dated 10 December 2026. They are verification fixtures. Models are refitted from the supplied inputs on every run. The main program checks 12 result rows, 11,496 binary decisions by digest, 12 contribution windows, model settings, 12 three-point timings and study coverage. Floating-point checks allow absolute or relative error of 1e-9. The separate checker uses the Python standard library to reconstruct all 48 persistence cases from exported scores. The 12 unit tests include causal alignment, residual energy, missed alarms, onset crossings and changed input hashes.


## Scope and attribution

This is a statistical monitoring pipeline for a simulated closed-loop chemical process. It extends the project's earlier Python monitor with controlled experiments, reproducibility checks and English figures. The benchmark is attributed to the University of Illinois Large Scale Systems Research Laboratory and Richard Braatz through the mirror linked above. The process originates in Downs and Vogel (1993), *A plant-wide industrial process control problem*. NumPy provides numerical operations. ReportLab, PDFium and Pillow generate the figures.
