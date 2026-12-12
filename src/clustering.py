"""
Scikit-learn K-Means Area Clustering Module.
Uses unsupervised machine learning to segment industrial areas in Pune region
based on market, sales, penetration, and service logistics features.
Compares ML cluster assignments with heuristic Opportunity Scores.
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits


def run_kmeans_clustering(root_cause_df, n_clusters=4, random_state=42):
    """
    Applies StandardScaler and KMeans clustering to segment areas into 4 business profiles:
    - High Untapped Opportunity
    - Mature Market Leaders
    - Emerging Growth Markets
    - Low Potential / Niche Markets
    """
    df = root_cause_df.copy()

    # Features selected for ML segmentation
    feature_cols = [
        "industrial_density",
        "estimated_market_size",
        "total_sales",
        "yoy_growth_rate",
        "current_penetration_rate",
        "dealers_per_100_units",
        "avg_delivery_delay_days"
    ]

    X = df[feature_cols].values

    # Standardize features
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    # Fit K-Means. A single OpenMP thread is plenty for 13 rows and avoids
    # scikit-learn's MKL memory-leak warning on Windows.
    kmeans = KMeans(n_clusters=n_clusters, random_state=random_state, n_init=10)
    with threadpool_limits(limits=1, user_api="openmp"):
        cluster_labels = kmeans.fit_predict(X_scaled)

    df["cluster_id"] = cluster_labels

    # Cluster quality: silhouette ranges -1..1; ~0.45 means reasonable but not strong
    # separation. With only 13 areas, treat segments as descriptive, not definitive.
    silhouette = silhouette_score(X_scaled, cluster_labels)
    df.attrs["silhouette_score"] = round(float(silhouette), 3)

    cluster_name_map = name_clusters(df)
    df["cluster_segment"] = df["cluster_id"].map(cluster_name_map)

    print(f"K-Means Clustering complete across {len(df)} Pune industrial areas "
          f"(k={n_clusters}, silhouette={df.attrs['silhouette_score']:.3f}).")
    return df, kmeans, scaler


def name_clusters(df):
    """
    Assigns each K-Means cluster a unique business segment name by ranking the
    clusters against each other (relative), instead of absolute thresholds.

    Previously, absolute rules such as `avg_sales > 100e6` matched almost every
    cluster (area sales are Rs 90M-626M), so three different clusters were all
    labelled "Mature Market Leaders" and "High Untapped Opportunity" was never used.

    Greedy assignment, each step picking from the clusters not yet named:
      1. Mature Market Leaders       -> highest mean total_sales
      2. High Untapped Opportunity   -> lowest mean current_penetration_rate
      3. Low Potential / Niche       -> lowest mean market_potential_score
      4. Emerging Growth Markets     -> the remaining cluster
    Any clusters beyond four get a generic "Segment <id>" name.
    """
    profile = df.groupby("cluster_id").agg(
        total_sales=("total_sales", "mean"),
        penetration=("current_penetration_rate", "mean"),
        potential=("market_potential_score", "mean"),
    )

    rules = [
        ("Mature Market Leaders", "total_sales", "max"),
        ("High Untapped Opportunity", "penetration", "min"),
        ("Low Potential / Niche Markets", "potential", "min"),
        ("Emerging Growth Markets", "potential", "max"),
    ]

    name_map = {}
    remaining = profile.copy()
    for name, metric, how in rules:
        if remaining.empty:
            break
        cid = remaining[metric].idxmax() if how == "max" else remaining[metric].idxmin()
        name_map[cid] = name
        remaining = remaining.drop(index=cid)

    for cid in remaining.index:
        name_map[cid] = f"Segment {cid}"

    return name_map


if __name__ == "__main__":
    from src.feature_engineering import run_feature_engineering_pipeline
    from src.opportunity_model import compute_opportunity_scoring
    from src.root_cause import evaluate_root_causes

    area_metrics = run_feature_engineering_pipeline()
    scored_df = compute_opportunity_scoring(area_metrics)
    rc_df = evaluate_root_causes(scored_df)
    clustered_df, _, _ = run_kmeans_clustering(rc_df)

    print("\nML Clustering vs Opportunity Score Alignment:")
    print(clustered_df[[
        "taluka", "opportunity_score", "opportunity_category", "cluster_id", "cluster_segment"
    ]].to_string())
