# Experimental results

## Normal operation

The eight inputs have no non-finite values or duplicate rows within each file. All 52 channels vary in the fitting prefix. Across its 18,200 scalar readings, 164 lie outside their channel's Tukey fences .

Ten of 1,326 channel pairs have absolute Pearson correlation above 0.90. XMEAS(12) and XMV(7) have r = 0.99999996. Shared variation motivates a low-dimensional reference. Thirty of 52 channels have absolute lag-one autocorrelation above 0.5. For XMV(9) it is 0.995. This motivates testing process history. Feedback and repeated measurements may also produce persistence. The autocorrelation estimate divides the sum of lagged centered products by the full centered sum of squares.

## Fixed experiment

PCA and DPCA use Q limits of 9.301398 and 26.711101. Their independent normal FARs are 3.97% and 6.47%. The two models therefore operate at different observed false alarm rates even though they share a calibration percentile. Each entry below reports PCA followed by DPCA.

| Fault | Pre-fault FAR (%) | FDR (%) | First delay (min) | Three-point confirmation (min) |
| --- | ---: | ---: | ---: | ---: |
| 01 | 3.80 / 6.96 | 99.625 / 99.875 | 6 / 3 | 12 / 9 |
| 04 | 5.06 / 5.06 | 99.875 / 100 | 3 / 0 | 9 / 6 |
| 06 | 0 / 3.16 | 100 / 100 | 0 / 0 | 6 / 6 |
| 11 | 6.96 / 3.16 | 63.125 / 90.875 | 0 / 15 | 21 / 21 |
| 13 | 0.63 / 6.33 | 95.500 / 95.375 | 108 / 3 | 114 / 120 |
| 15 | 0 / 3.80 | 13.250 / 11.750 | 24 / 63 | 285 / 1713 |

For Fault 04, the PCA window covers samples 162 to 164. Reactor temperature XMEAS(9) accounts for 37.21% of Q energy and cooling water manipulation XMV(10) accounts for 32.78%. Check the reactor cooling loop and controller history first. A controller response can contribute to the residual even if the original disturbance occurred upstream.

## One-factor experiments

All sweeps are descriptive. No setting was selected on the six test runs for a new performance claim. Each CSV retains individual fault results, denominators, active counts, delays, limits and component counts. FAR on the independent normal run is repeated for readability across faults and should only be counted once per configuration.

### Lag order

Vary lags from 0 to 5. Retain the 95% variance target, 95th percentile Q limit and single-point rule. Training provides 350 minus the lag in valid windows. Each model uses the same underlying normal prefix. All calibration and test series in this sweep begin at point 6, leaving 145 calibration points, 955 independent normal points and 155 pre-fault points. Recalibration changes some rates relative to the primary comparison.

| Lag | Components | Normal FAR (%) | Fault 11 FDR (%) | Fault 11 delay (min) |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 36 | 3.77 | 63.125 | 0 |
| 1 | 59 | 12.25 | 89.125 | 6 |
| 2 | 79 | 6.49 | 90.750 | 15 |
| 3 | 96 | 6.60 | 92.750 | 15 |
| 4 | 112 | 6.39 | 93.750 | 18 |
| 5 | 126 | 9.11 | 95.250 | 18 |

Longer history increases Fault 11 coverage in these runs. At lag 5 the feature count reaches 312 for 345 windows. The added dimensions, overlapping windows and higher normal FAR warrant validation on new runs.

### Q percentile

Keep the original models, warm-up and one-point rule. Raising DPCA's percentile from 90 to 95, 97.5 and 99 reduces independent normal FAR from 10.86% to 6.47%, 3.44% and 1.77%. Fault 11 FDR falls from 92.375% to 90.875%, 88.625% and 86.375%. At the 99th percentile Fault 15 coverage is only 4.75%. With 148 calibration scores the upper tail carries substantial uncertainty.

### Consecutive exceedances

Require k = 1, 2, 3 or 5 successive Q exceedances at the original 95th percentile. A signal is active at the kth point and stays active until the next non-exceedance. Counts are active points, so a long run can contribute several points. The first k−1 positions are inactive and remain in the denominator. The live stream carries history across onset. For the archived timing convention, run_start_min and delay_min require all k points to fall after or at onset. live_delay_min also permits a run that straddles onset.

Three-point confirmation cuts normal false alarms to 1/958 for PCA and 2/958 for DPCA. Fault 11 coverage falls to 45.000% and 84.375%. Both confirm at 21 minutes. For Fault 13 the DPCA alert at minute 3 is isolated. The first sustained sequence begins at minute 114 and confirms at minute 120. For Fault 15 DPCA confirms at minute 1713 and covers only 2.5% of the affected interval. 

## Operational interpretation

An operator could review a single exceedance as an early warning and inspect the trend and leading residual contributors when the signal persists. Relying exclusively on three consecutive points risks missing intermittent disturbances like Fault 15. Investigate valve and controller histories separately. A deployment decision needs independent repeated simulations, a target false alarm budget, tests across operating conditions and explicit costs for false alarms versus missed or late detections. Adjacent samples are correlated.
