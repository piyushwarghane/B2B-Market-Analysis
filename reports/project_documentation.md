# Complete Technical Documentation

## 1. Project Overview & Business Objective

This project provides an end-to-end **B2B Sales Analytics, Market Penetration, and Opportunity Scoring Pipeline** for an industrial distributor operating across the **Pune Region of Maharashtra, India**. 

The core business objective is to solve the critical strategic question:
> **“Which industrial districts/talukas have the greatest untapped B2B sales potential, and why are underperforming areas failing to meet expectations?”**

The system processes simulated B2B transaction records, customer master data, product catalogues, dealer networks, and service delivery performance metrics to deliver clean data engineering, SQL aggregations, predictive scoring, root-cause diagnostics, and interactive visualizations.

---

## 2. System Architecture

```text
 ┌──────────────────────────────┐
 │        Simulated Data        │
 │ Areas, Customers, Products,  │
 │ Dealers, Transactions (8.5k),│
 │ Service Records              │
 │  (src/data_generation.py)    │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │        Data Cleaning         │
 │    (src/data_cleaning.py)    │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │ SQLite DB + CTE Aggregation  │
 │    (database/schema.sql,     │
 │  src/feature_engineering.py) │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │      Opportunity Model       │
 │  (src/opportunity_model.py)  │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │      Root-Cause Engine       │
 │     (src/root_cause.py)      │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │     Scikit-Learn K-Means     │
 │     (src/clustering.py)      │
 └──────────────┬───────────────┘
                ▼
 ┌──────────────────────────────┐
 │  Web Dashboard / Tableau     │
 │ (data/processed/             │
 │      dashboard_data.csv)     │
 └──────────────────────────────┘
```

---

## 3. Database Schema & Entity Relationships

```mermaid
erDiagram
    AREAS ||--o{ CUSTOMERS : contains
    AREAS ||--o{ DEALERS : hosts
    AREAS ||--o{ TRANSACTIONS : located_in
    AREAS ||--o{ SERVICE_RECORDS : tracked_in
    CUSTOMERS ||--o{ TRANSACTIONS : places
    PRODUCTS ||--o{ TRANSACTIONS : ordered_in
    DEALERS ||--o{ TRANSACTIONS : fulfills
    TRANSACTIONS ||--|| SERVICE_RECORDS : linked_to
```

---

## 4. Opportunity Scoring Methodology

The Opportunity Score measures **how much winnable business an area holds**. Each input is min-max normalized to 0–100 across the 13 areas. *Why* an area underperforms (Demand, Distribution or Service gap) is diagnosed separately by the root-cause engine (`src/root_cause.py`).

### 1. Market Potential Score (0–100): size and structure of the market
$$
\text{Market Potential} = 0.35(\text{Density}) + 0.30(\text{Market Size}) + 0.25(\text{MIDC}) + 0.10(\text{Unit Count})
$$
Growth is excluded here so that it is counted only once, in the composite below.

### 2. Growth Score (0–100)
$$
\text{Growth Score} = \text{Norm}(\text{YoY Growth Rate})
$$

### 3. Penetration Gap Score (0–100)
$$
\text{Penetration Gap} = 100 - \text{Current Penetration Rate (\%)}, \qquad \text{Penetration Gap Score} = \text{Norm}(\text{Penetration Gap})
$$
The raw gap only ranges from about 77 to 93 points, so it is normalized; otherwise it would add a near-constant amount to every area's score.

### 4. Final Composite Opportunity Score
$$
\text{Opportunity Score} = 0.40(\text{Market Potential}) + 0.35(\text{Growth Score}) + 0.25(\text{Penetration Gap Score})
$$
Tiers are relative, by rank terciles: the top third of areas are **High**, the bottom third **Low**, the rest **Medium** (4 / 5 / 4 for 13 areas). Fixed cutoffs would carry no absolute meaning because every input is itself relative.

### Reference: Service Performance Score (not part of the Opportunity Score)
$$
\text{Service Score} = 0.50(100 - \text{Norm Delay Days}) + 0.50(100 - \text{Norm Response Time})
$$
Poor service is a fixable bottleneck, so it feeds the Service Gap diagnosis rather than lowering an area's opportunity.

---

## 5. Root-Cause Diagnosis

`src/root_cause.py` scores three gaps from 0 to 100 with threshold rules:
- **Demand Gap**: industrial density < 60, market size < ₹45M, YoY growth < 7.5%
- **Distribution Gap**: active dealers per 100 industrial units, and the absolute dealer count
- **Service Gap**: average delivery delay, average response time, share of late orders

The highest severity is the primary root cause (ties: Distribution > Service > Demand). If no gap reaches 25, the area is a **Core Market (No Critical Gap)**. Wording and actions scale with severity:
- **Severe (≥ 70)** supply-side gaps get capital-level actions (local micro-warehouse, new distributors). A severe secondary supply gap is reported next to the primary one.
- **Moderate (25–69)** gaps get operational fixes (SLAs, buffer stock, an extra dealer).
- **Low Opportunity** areas never get capital-investment actions.
- **Demand Gap** areas get a low-cost coverage model (remote catalog, third-party logistics, key accounts) and no distribution expansion.

---

## 6. Machine Learning (Scikit-Learn K-Means)

Unsupervised $K$-Means clustering ($K=4$) is applied to standardized area metrics (`StandardScaler`):
- `industrial_density`
- `estimated_market_size`
- `total_sales`
- `yoy_growth_rate`
- `current_penetration_rate`
- `dealers_per_100_units`
- `avg_delivery_delay_days`

Cluster quality: silhouette score **0.45** for $K=4$ (scores for $K$ = 2–6: 0.39, 0.49, 0.45, 0.39, 0.38). $K=4$ is kept because it gives four interpretable profiles at nearly the best separation. With only 13 areas, the segments are descriptive rather than statistically robust.

### Resulting Clusters
Segment names are assigned relatively (see `name_clusters` in `src/clustering.py`), so each of the 4 clusters gets a distinct profile:
- **Mature Market Leaders**: Chakan, Pimpri-Chinchwad, Bhosari
- **High Untapped Opportunity**: Ranjangaon, Shirur
- **Emerging Growth Markets**: Talegaon, Khed, Maval, Baramati
- **Low Potential / Niche Markets**: Mulshi, Haveli, Purandar, Daund
