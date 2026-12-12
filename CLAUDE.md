# CLAUDE.md

Guidance for working in this repository, plus the results of a full code and data audit (December 2026).

## What this project is

A synthetic analytics project for an industrial distributor across 13 talukas in the Pune region (Maharashtra). It answers: which areas have the most untapped B2B sales potential, and is each underperforming area held back by a **Demand**, **Distribution**, or **Service** gap?

All data is simulated by `src/data_generation.py` (seed 42). Penetration levels and service delays are planted by the generator, so the analysis "discovers" patterns that were designed in.

## Commands

```bash
pip install -r requirements.txt
python main.py                      # full pipeline: regenerates data/raw, database, data/processed
python -m src.opportunity_model     # run a single stage (each src module has a __main__ block)
```

Open `dashboard/index.html` directly in a browser. There is no build step and there are no tests.

The pipeline is deterministic: re-running `main.py` reproduces `data/raw/*.csv` byte-for-byte. `database/b2b_analytics.db` is git-ignored and rebuilt on every run.

## Pipeline (`main.py`)

1. **`src/data_generation.py`**: writes 6 raw CSVs (13 areas, 15 products, 41 dealers, 1,900 customers, 8,500 transactions, 8,500 service records). Penetration is set by the `penetration_targets` dict; A003 (Ranjangaon) and A006 (Shirur) get deliberately bad delays and response times. Randomness is seeded at module import, so calling `main()` twice in one process gives different data.
2. **`src/data_cleaning.py`**: parses dates, computes `delivery_delay_days` (clipped at 0) and `service_delay_flag`. Little actual validation (no null or foreign-key checks).
3. **`src/feature_engineering.py`**: loads into SQLite using `database/schema.sql`, then one CTE query aggregates to one row per area (sales, customers, penetration, active dealers, delay metrics). Foreign keys are declared but not enforced (`PRAGMA foreign_keys` is off).
4. **`src/opportunity_model.py`**: min-max normalizes to 0-100.
   - Market potential = 0.30 density + 0.25 market size + 0.20 MIDC + 0.15 growth + 0.10 unit count
   - Service score = 0.5 (100 - norm delay) + 0.5 (100 - norm response time)
   - **Opportunity = 0.35 potential + 0.30 growth + 0.20 penetration gap + 0.15 service**
   - Tiers: High >= 75, Medium >= 50, else Low.
5. **`src/root_cause.py`**: threshold rules give each area a 0-100 severity for each gap. The highest one becomes `primary_root_cause` (tie-break priority: Distribution > Service > Demand). If the top severity is below `MIN_GAP_SEVERITY` (25), the area is labelled `Core Market (No Critical Gap)`.
6. **`src/clustering.py`**: StandardScaler + KMeans (k=4, `random_state=42`) on 7 features. `name_clusters()` gives each cluster a unique segment name by comparing clusters with each other.
7. Exports to `data/processed/`: `area_metrics`, `opportunity_scores`, `root_cause_summary`, `cluster_segments`, `dashboard_data` (the last two are identical).

## Current results

| Rank | Taluka | Score | Primary root cause | Segment |
|---:|---|---:|---|---|
| 1 | Chakan | 86.1 | Core Market (No Critical Gap) | Mature Market Leaders |
| 2 | Ranjangaon | 77.0 | Service Gap | High Untapped Opportunity |
| 3 | Pimpri-Chinchwad | 71.1 | Core Market (No Critical Gap) | Mature Market Leaders |
| 4 | Talegaon | 68.6 | Service Gap | Emerging Growth Markets |
| 5 | Bhosari | 62.2 | Core Market (No Critical Gap) | Mature Market Leaders |
| 6 | Shirur | 61.4 | Service Gap | High Untapped Opportunity |
| 7 | Khed | 61.0 | Service Gap | Emerging Growth Markets |
| 8 | Maval | 60.4 | Service Gap | Emerging Growth Markets |
| 9 | Baramati | 56.0 | Service Gap | Emerging Growth Markets |
| 10 | Mulshi | 45.6 | Demand Gap | Low Potential / Niche Markets |
| 11 | Haveli | 40.2 | Service Gap | Low Potential / Niche Markets |
| 12 | Purandar | 34.6 | Demand Gap | Low Potential / Niche Markets |
| 13 | Daund | 29.8 | Demand Gap | Low Potential / Niche Markets |

Totals from the pipeline: sales **Rs 291.5 Cr**, 11,590 addressable units, 1,900 customers, 16.4% weighted penetration.

## Audit findings

### Fixed

- **Root-cause tie-break bug.** Chakan and Pimpri-Chinchwad scored 0 on all three gaps. The "Market Optimized" branch required penetration > 50%, which no area reaches (max 22.7%), so they fell through to the first dict key and were labelled "Distribution Gap". Chakan's text said "severe channel under-coverage with only 7 dealer(s)", even though 7 is tied for the most of any area. Now any area whose top severity is < 25 is labelled `Core Market (No Critical Gap)`; Bhosari (top severity 20) joins that group as well.
- **Cluster naming bug.** The absolute rule `avg_sales > 100e6` matched almost every cluster (area sales are Rs 90-626M), so 3 of the 4 K-Means clusters were all called "Mature Market Leaders", including Ranjangaon. "High Untapped Opportunity" was never used, and the "Cluster N:" prefixes did not match the real `cluster_id`. Names are now assigned relatively and are unique, without the misleading prefix.

### Open: analysis logic

- **Growth is counted twice.** It is 15% of market potential and another 30% on its own, so its effective weight is about 35%.
- **The penetration gap barely varies** (77-93), so its 20% weight hardly affects the ranking.
- **Good service raises the opportunity score**, so Ranjangaon and Shirur are penalized for the very service gap that is supposed to make them opportunities. This may or may not be intended.
- **Ranjangaon has 0 active dealers.** Its only dealer (D012) is randomly `Inactive`, yet 392 transactions go through it; the generator does not filter inactive dealers. The reports say "1 active direct dealer".
- **Data integrity:** 271 transactions are dated before the customer's `customer_since`; 502 customers have no transactions but still count toward penetration; the generator docstring says ~750 customers but it creates 1,900.
- **K-Means on 13 rows with k=4** is thin; treat the segments as descriptive only.

### Open: dashboard does not use the pipeline output

`dashboard/app.js` hardcodes its data instead of reading `data/processed/dashboard_data.csv`, and the values have drifted:

| Metric | Dashboard / reports | Pipeline |
|---|---|---|
| Total sales KPI | Rs 68.4 Cr | Rs 291.5 Cr |
| Chakan sales | Rs 12.8 Cr | Rs 48.8 Cr |
| Pimpri-Chinchwad sales | Rs 16.2 Cr | Rs 62.6 Cr |
| Ranjangaon delay / response | 4.2 days / 64.5 h | 3.5 days / 66.5 h |
| Ranjangaon active dealers | 1 | 0 |
| Addressable units | 11,670 | 11,590 |
| Root causes / clusters | pre-fix labels (e.g. Chakan "Distribution Gap", every non-low area "Cluster 0") | see table above |

The `gapScore` values and per-area recommendations in `app.js` are made up, not pipeline output. The filters update the table but not the chart, and the "Primary Bottleneck" filter has no `Core Market` option. Chart.js loads from a CDN without a pinned version.

### Open: documentation

- The README lists `notebooks/*.ipynb` and `src/market_analysis.py`; neither exists (`notebooks/` holds only `.gitkeep`).
- `reports/time_reduction_analysis.md` calls the 93.3% saving "verified/empirical", but it is an estimate. Its automated steps add up to ~3.5 minutes, while the total is given as "~10 mins". It also cites a "~40%+" figure.
- `reports/business_recommendations.md` uses the stale dashboard figures (Rs 12.8 Cr, 4.2 days, 1 dealer) and frames Chakan's issue as distribution.
- `reports/project_documentation.md` architecture diagram shows the root-cause step before scoring; the code runs scoring first.
- `tableau/workbook_spec.json` has `"author": "Antigravity Data Analytics Team"`, a leftover from the tool that generated it. The README clone URL still says `your-username`.
- `matplotlib` and `seaborn` are in `requirements.txt` but never imported.

## Conventions

- After changing any `src/` logic, re-run `python main.py` and commit the regenerated `data/processed/*.csv` so committed outputs match the code.
- Keep the README ranking table and `reports/` numbers in sync with `data/processed/dashboard_data.csv`; do not hand-edit figures.
