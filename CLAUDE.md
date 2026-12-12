# CLAUDE.md

Guidance for working in this repository, plus the results of a full code and data audit (December 2026).

## What this project is

A synthetic analytics project for an industrial distributor across 13 talukas in the Pune region (Maharashtra). It answers: which areas have the most untapped B2B sales potential, and is each underperforming area held back by a **Demand**, **Distribution**, or **Service** gap?

All data is simulated by `src/data_generation.py` (seed 42). Penetration levels and service delays are planted by the generator, so the analysis "discovers" patterns that were designed in.

## Commands

```bash
pip install -r requirements-dev.txt # runtime deps + pytest
python main.py                      # full pipeline: regenerates data/raw, database, data/processed
python -m pytest                    # 33 tests (pytest.ini sets pythonpath and testpaths)
python -m src.opportunity_model     # run a single stage (each src module has a __main__ block)
```

Dashboard: run `python -m http.server 8000` from the repo root and open `http://localhost:8000/dashboard/`. It fetches `../data/processed/dashboard_data.csv` at load time. Opened via `file://` the fetch is blocked, so it shows a notice with a manual file picker. There is no build step. The CSV parser in `dashboard/app.js` is exported for Node (`require('./dashboard/app.js')`) and tested from `tests/test_dashboard.py` (skipped if Node.js is missing).

The pipeline is deterministic: re-running `main.py` reproduces `data/raw/*.csv` byte-for-byte. `database/b2b_analytics.db` is git-ignored and rebuilt on every run.

## Pipeline (`main.py`)

1. **`src/data_generation.py`**: writes 6 raw CSVs (13 areas, 15 products, 41 dealers, 1,900 customers, 8,500 transactions, 8,500 service records). Penetration is set by the `penetration_targets` dict; A003 (Ranjangaon) and A006 (Shirur) get deliberately bad delays and response times. `main()` seeds both RNGs first, so repeated calls give identical data. Integrity rules: every area keeps at least one active dealer, orders go only through active dealers, every customer has at least one order, and no order predates the customer's `customer_since`.
2. **`src/data_cleaning.py`**: `validate_datasets()` first checks required columns, nulls, duplicate primary keys, foreign-key references (`FOREIGN_KEYS`) and non-positive quantities/prices/unit counts, raising one `ValueError` that lists every problem. Then it parses dates and computes `delivery_delay_days` (clipped at 0) and `service_delay_flag`. Note: pandas reads the literal `service_issue` value "None" as NaN; cleaning fills it back.
3. **`src/feature_engineering.py`**: loads into SQLite using `database/schema.sql` with `PRAGMA foreign_keys = ON`, storing dates as `YYYY-MM-DD`, then one CTE query aggregates to one row per area (sales, customers, penetration, active dealers, delay metrics).
4. **`src/opportunity_model.py`**: min-max normalizes every input to 0-100 across areas. The Opportunity Score measures the size of the prize; why an area underperforms is left to step 5.
   - Market potential = 0.35 density + 0.30 market size + 0.25 MIDC + 0.10 unit count (no growth)
   - Growth score = norm(YoY growth); penetration gap score = norm(100 - penetration)
   - **Opportunity = 0.40 potential + 0.35 growth + 0.25 penetration gap score**
   - Tiers are rank terciles (`classify_opportunity`): top third High, bottom third Low, rest Medium (4 / 5 / 4 for 13 areas).
   - `service_performance_score` = 0.5 (100 - norm delay) + 0.5 (100 - norm response time) is still exported for reference but is not in the composite.
5. **`src/root_cause.py`**: threshold rules give each area a 0-100 severity for each gap. `diagnose()` picks the highest as `primary_root_cause` (tie-break: Distribution > Service > Demand); below `MIN_GAP_SEVERITY` (25) the area is `Core Market (No Critical Gap)`. Text scales with severity: `SEVERE_GAP_SEVERITY` (70) and above gets capital actions (micro-warehouse, distributors) and a severe secondary supply gap is reported too; moderate gaps get operational fixes; Low Opportunity areas never get capital actions; Demand Gap areas get a low-cost coverage model with no distribution expansion.
6. **`src/clustering.py`**: StandardScaler + KMeans (k=4, `random_state=42`, fit under a 1-thread OpenMP limit to avoid sklearn's Windows MKL warning) on 7 features. The silhouette score is stored in `df.attrs["silhouette_score"]` (0.45; k=3 scores 0.49, k=2/5/6 lower). `name_clusters()` gives each cluster a unique segment name by comparing clusters with each other.
7. Exports to `data/processed/`: `area_metrics`, `opportunity_scores`, `root_cause_summary`, `dashboard_data` (the final, clustered dataset; also the Tableau source).
8. **`dashboard/`** (`index.html`, `app.js`, `styles.css`): loads `dashboard_data.csv` and derives everything from it: KPIs, the potential-vs-penetration scatter chart (Chart.js 4.4.1, pinned), the ranking table, filters (root-cause options are built from the data), and the drill-down card. Any column listed in `REQUIRED_FIELDS` in `app.js` must stay in the pipeline export.

## Current results

| Rank | Taluka | Score | Tier | Primary root cause | Segment |
|---:|---|---:|---|---|---|
| 1 | Ranjangaon | 90.9 | High | Service Gap | High Untapped Opportunity |
| 2 | Shirur | 73.1 | High | Service Gap | High Untapped Opportunity |
| 3 | Chakan | 66.2 | High | Core Market (No Critical Gap) | Mature Market Leaders |
| 4 | Talegaon | 56.8 | High | Service Gap | Emerging Growth Markets |
| 5 | Pimpri-Chinchwad | 50.8 | Medium | Core Market (No Critical Gap) | Mature Market Leaders |
| 6 | Khed | 48.1 | Medium | Service Gap | Emerging Growth Markets |
| 7 | Maval | 48.0 | Medium | Service Gap | Emerging Growth Markets |
| 8 | Bhosari | 42.0 | Medium | Core Market (No Critical Gap) | Mature Market Leaders |
| 9 | Baramati | 41.5 | Medium | Service Gap | Emerging Growth Markets |
| 10 | Mulshi | 33.8 | Low | Demand Gap | Low Potential / Niche Markets |
| 11 | Haveli | 27.0 | Low | Service Gap | Low Potential / Niche Markets |
| 12 | Purandar | 22.9 | Low | Demand Gap | Low Potential / Niche Markets |
| 13 | Daund | 15.8 | Low | Demand Gap | Low Potential / Niche Markets |

Totals from the pipeline: sales **Rs 286.8 Cr**, 11,590 addressable units, 1,900 customers, 16.4% weighted penetration.

## Audit findings

### Fixed

- **Root-cause tie-break bug.** Chakan and Pimpri-Chinchwad scored 0 on all three gaps. The "Market Optimized" branch required penetration > 50%, which no area reaches (max 22.7%), so they fell through to the first dict key and were labelled "Distribution Gap". Chakan's text said "severe channel under-coverage with only 7 dealer(s)", even though 7 is tied for the most of any area. Now any area whose top severity is < 25 is labelled `Core Market (No Critical Gap)`; Bhosari also falls into this group.
- **Dashboard did not use the pipeline output.** `dashboard/app.js` used to hardcode every figure, and they had drifted (e.g. total sales Rs 68.4 Cr vs Rs 291.5 Cr in the pipeline output at the time; Chakan Rs 12.8 Cr vs Rs 48.8 Cr; made-up gap scores and recommendations). It now loads `dashboard_data.csv`. Also fixed: the filters update the chart as well as the table, the root-cause filter includes `Core Market`, Chart.js is pinned, and CSV text is HTML-escaped.
- **Dashboard froze the browser tab.** The chart was `responsive` with `maintainAspectRatio: false` but sat directly in a card whose height depended on the canvas, so Chart.js and the card kept resizing each other until the renderer locked up. The canvas now sits in a fixed-height `.chart-container`.
- **`reports/business_recommendations.md` used stale and invented figures** (Chakan Rs 12.8 Cr, Ranjangaon 4.2 days and 1 dealer, Chakan framed as a distribution problem, unsupported impacts such as "+350% customers / Rs 18.5 Cr"). It now uses pipeline figures throughout. Impact columns are illustrative scenarios with a stated method: (target penetration x units - customers) x sales per customer, over the 32-month data window.
- **Time-reduction claims were overstated.** `reports/time_reduction_analysis.md` and the dashboard card called the 93.3% saving "verified/empirical", the automated steps summed to ~3.6 min but were totalled as "~10 mins", and the report claimed a refresh "under 2 seconds". The pipeline runtime is now measured (latest: median 6.9 s end to end over 5 runs; ~4.1 s is library imports and 1.4 s is synthetic data generation). The manual baseline is labelled an estimate, and the ~93% figure is shown as the conservative scenario next to the hands-on-only ~97.6%.
- **Documentation leftovers.** The README listed four notebooks and `src/market_analysis.py` that never existed (`notebooks/` is an empty placeholder) and used a `your-username` clone URL. The README and `project_documentation.md` diagrams used wrong file names (`feature_eng.py`, `opportunity_mod.py`), and the latter showed root-cause running before scoring. `tableau/workbook_spec.json` credited "Antigravity Data Analytics Team". Unused `matplotlib` and `seaborn` were removed from `requirements.txt`. The Tableau guide's quadrant reference lines were mislabelled as the median potential (actual 52.3) and regional average penetration (actual 15.1% mean, 16.4% weighted).
- **Data generation integrity.** Ranjangaon's only dealer (D012) was randomly drawn `Inactive`, leaving the area with 0 active dealers while 392 orders still went through it. 271 transactions were dated before the customer's `customer_since`. 502 customers never ordered but still counted toward penetration. The generator docstring said ~750 customers (it creates 1,900), and seeding at import meant a second `main()` call in the same process produced different data. All five are fixed in `src/data_generation.py`. Rankings, root causes and segments were unchanged by the regeneration; scores moved by at most 0.4 points and total sales went from Rs 291.5 Cr to Rs 286.8 Cr.
- **Scoring model.** Three problems in `src/opportunity_model.py`: growth was counted twice (15% inside market potential plus 30% on its own); the raw penetration gap only ranged 77-93, so its 20% weight added a near-constant ~17 points; and the service score raised the opportunity score, penalizing Ranjangaon and Shirur for the very service gap that makes them opportunities. Now growth enters once (0.35, the same effective weight as before), the penetration gap is normalized, and service is diagnosed by the root-cause engine instead of scored. Effect: Ranjangaon moved from #2 to #1 (90.9), Shirur from #6 to #2 (73.1), Chakan from #1 to #3 (66.2), Pimpri-Chinchwad #3 to #5 and Bhosari #5 to #8; root causes and segments are unchanged.
- **Cluster naming bug.** The absolute rule `avg_sales > 100e6` matched almost every cluster (every area's sales are above Rs 60M), so 3 of the 4 K-Means clusters were all called "Mature Market Leaders", including Ranjangaon. "High Untapped Opportunity" was never used, and the "Cluster N:" prefixes did not match the real `cluster_id`. Names are now assigned relatively and are unique, without the misleading prefix.

- **Recommendations ignored severity and tier.** Every Service Gap area got the same "High fulfillment bottleneck" text and micro-warehouse advice, whether its severity was 100 (Ranjangaon, Shirur: 3.4-3.8 day delays) or 40 (Talegaon, Khed, Maval, Baramati, Haveli: under 1 day). Low-tier Haveli was told to invest capital, contradicting the business report, and Ranjangaon/Shirur's severe distribution gap (90) never reached their advice. The README's per-area actions were hand-written and differed from the dashboard. Now `diagnose()` scales by severity and tier, and the README table uses the pipeline's `recommended_action`.
- **Tier cutoffs.** Fixed 75 / 50 cutoffs on a relative score gave 1 / 4 / 8 High / Medium / Low after the scoring fix. Tiers are now rank terciles: 4 / 5 / 4 (High: Ranjangaon, Shirur, Chakan, Talegaon).
- **Minor items.** No raw-data validation (a `# Check nulls` comment with no check), SQLite foreign keys not enforced, dates stored as `2024-01-01 00:00:00`, `dashboard_data.csv` duplicated as `cluster_segments.csv` (removed), SQL query 5 titled "Top Untapped Areas" while covering all areas, a scikit-learn memory-leak warning on every Windows run, CRLF warnings on every commit (`.gitattributes` now enforces LF), and no tests (33 pytest tests now).

### Known limitations

- **Synthetic data.** Penetration and service problems are planted by the generator, so the analysis confirms a designed scenario rather than discovering one.
- **K-Means on 13 areas** (silhouette 0.45) is descriptive, not statistically robust.
- **Weights and thresholds are judgment calls** (score weights, gap thresholds, severity bands); they are documented in `reports/project_documentation.md` but not fitted to outcomes.

## Conventions

- After changing any `src/` logic, re-run `python main.py` and `python -m pytest`, and commit the regenerated `data/processed/*.csv` so committed outputs match the code (`tests/test_data_generation.py` also checks that `data/raw` matches the generator).
- Keep the README ranking table and `reports/` numbers in sync with `data/processed/dashboard_data.csv`; do not hand-edit figures.
