import pandas as pd

from src.clustering import name_clusters


def test_segments_are_unique_and_sensible(pipeline_output):
    df = pipeline_output
    names_per_cluster = df.groupby("cluster_id")["cluster_segment"].first()
    assert names_per_cluster.is_unique and len(names_per_cluster) == 4
    assert df.loc["Ranjangaon", "cluster_segment"] == "High Untapped Opportunity"
    assert df.loc["Shirur", "cluster_segment"] == "High Untapped Opportunity"
    assert -1 <= df.attrs["silhouette_score"] <= 1


def test_name_clusters_is_relative():
    df = pd.DataFrame({
        "cluster_id": [0, 1, 2, 3],
        "total_sales": [9e8, 1e8, 2e8, 3e8],
        "current_penetration_rate": [22, 7, 12, 16],
        "market_potential_score": [90, 70, 5, 50],
    })
    assert name_clusters(df) == {
        0: "Mature Market Leaders", 1: "High Untapped Opportunity",
        2: "Low Potential / Niche Markets", 3: "Emerging Growth Markets",
    }


def test_extra_clusters_get_generic_names():
    df = pd.DataFrame({
        "cluster_id": range(5), "total_sales": [5, 4, 3, 2, 1],
        "current_penetration_rate": [5, 1, 4, 3, 2], "market_potential_score": [5, 4, 1, 3, 2],
    })
    names = name_clusters(df)
    assert len(set(names.values())) == 5 and "Segment" in " ".join(names.values())
