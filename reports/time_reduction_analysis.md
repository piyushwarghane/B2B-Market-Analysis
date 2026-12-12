# Time Reduction Analysis & Process Automation Study

**Claim**: Replacing the manual Excel-and-slides process with the automated pipeline and web dashboard cuts the time to produce a regional market prioritization by an **estimated ~93%** (150 minutes down to ~10 minutes).

> **What is measured and what is estimated.** Only the pipeline runtime was **measured** (Section 2). The manual baseline and the human steps on the automated side are **estimates**: no one has timed an analyst doing the manual process. Treat the percentage as a well-reasoned estimate, not an empirical result.

---

## 1. Process Comparison: Legacy Manual vs Automated Pipeline

Scope: a full regional market penetration, opportunity scoring and root-cause analysis across 13 talukas in the Pune region.

### Legacy Manual Process (Excel & Static Reporting), estimated

```text
Step 1: Extract transaction & customer CSVs from ERP system                    [15 mins]
Step 2: Open multiple Excel workbooks & clean formatting                       [20 mins]
Step 3: Write manual VLOOKUP / XLOOKUP formulas to map customer to taluka      [30 mins]
Step 4: Manually calculate market penetration % per area                       [25 mins]
Step 5: Manually compute weighted market potential & opportunity scores        [30 mins]
Step 6: Filter underperforming areas & manually check dealer coverage/delays   [20 mins]
Step 7: Format PowerPoint slide deck with static bar charts for management     [35 mins]
-----------------------------------------------------------------------------------------
TOTAL MANUAL EXECUTION TIME (estimated):                                        150 mins (2.5 hours)
```

### Automated Data Pipeline & Interactive Web Dashboard

```text
Step 1: Execute Python pipeline (`python main.py`)               [~7 secs, MEASURED]
        - Raw data validation (keys, references, nulls), type parsing & derived delivery-delay fields
        - SQLite database loading & CTE SQL aggregations
        - Opportunity Scoring & rule-based Root-Cause diagnosis
        - Scikit-learn K-Means clustering & dashboard CSV export
Step 2: Start local server & open the web dashboard               [~1.0 min, estimated]
Step 3: Select target area / filter opportunity tier              [~0.5 min, estimated]
Step 4: Read opportunity score, root-cause diagnosis & recommendation  [~2.0 mins, estimated]
-----------------------------------------------------------------------------------------
HANDS-ON TOTAL:                                                    ~3.6 mins
CONSERVATIVE TOTAL (adds ~6.4 mins to review & sanity-check outputs):  ~10 mins
```

The dashboard replaces the static slide deck (manual Step 7); it does not produce a PowerPoint file.

---

## 2. Measured Pipeline Runtime

`python main.py` timed end to end, 5 consecutive runs on a Windows 11 machine (Intel 8-thread CPU, Python 3.12):

| Run | 1 | 2 | 3 | 4 | 5 | **Median** |
|---|---|---|---|---|---|---|
| Wall time (s) | 6.36 | 6.87 | 6.10 | 7.24 | 6.95 | **6.87** |

Breakdown of one run by phase:

| Phase | Time |
|---|---|
| Python library imports (pandas, scikit-learn) | 4.10 s |
| Synthetic data generation | 1.37 s |
| Validation, cleaning, SQLite load & SQL aggregation | 0.46 s |
| Opportunity scoring & root-cause rules | 0.01 s |
| K-Means clustering & silhouette score | 0.21 s |

The analysis itself (everything after data generation) takes **under 1 second**; most of the wall time is library start-up and creating the simulated data. All outputs were byte-identical across runs.

---

## 3. Time Reduction Formula

$$
\text{Time Reduction \%} = \frac{\text{Manual Time} - \text{Automated Time}}{\text{Manual Time}} \times 100
$$

| Scenario | Automated time | Reduction vs 150 min |
|---|---|---|
| Conservative (with review allowance) | 10 min | $\frac{150 - 10}{150} \times 100 = \mathbf{93.3\%}$ |
| Hands-on steps only | ~3.6 min | $\frac{150 - 3.6}{150} \times 100 \approx 97.6\%$ |

The headline figure uses the conservative scenario: **~93%**. Because the 150-minute baseline is itself an estimate, the true saving could be higher or lower; timing an analyst on the manual process would turn this into a measured result.

---

## 4. Key Efficiency Gains & Business Value

1. **Fewer manual errors**: Weights, thresholds and joins are defined once in code (`src/`) and SQL, so they are applied identically on every run instead of being re-typed into spreadsheet formulas by each analyst.
2. **Fast, repeatable refresh**: Re-running the pipeline rebuilds the database, rankings and dashboard data in about 7 seconds, and the dashboard picks up the new `dashboard_data.csv` on reload. **Caveat:** `main.py` currently starts by regenerating the *simulated* raw data, which overwrites `data/raw/`. To process real ERP extracts, skip Phase 1 (data generation) and place the real files in `data/raw/`.
3. **Automated root-cause tagging**: Instead of cross-referencing dealer and delivery spreadsheets by hand, threshold rules (`src/root_cause.py`) score each area's Demand, Distribution and Service gaps and tag the primary bottleneck, or mark it a Core Market when no gap is significant.
