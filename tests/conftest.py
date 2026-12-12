import os

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROCESSED = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw")


@pytest.fixture(scope="session")
def area_metrics():
    """Committed area-level metrics (output of the SQL feature-engineering step)."""
    return pd.read_csv(os.path.join(PROCESSED, "area_metrics.csv"))


@pytest.fixture(scope="session")
def pipeline_output(area_metrics):
    """Scoring -> root cause -> clustering, run in memory on the committed metrics."""
    from src.clustering import run_kmeans_clustering
    from src.opportunity_model import compute_opportunity_scoring
    from src.root_cause import evaluate_root_causes

    df, _, _ = run_kmeans_clustering(evaluate_root_causes(compute_opportunity_scoring(area_metrics)))
    return df.set_index("taluka", drop=False)
