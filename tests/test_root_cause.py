import pandas as pd
import pytest

from src.root_cause import diagnose

ROW = pd.Series({
    "dealer_count": 1, "estimated_industrial_units": 1000, "avg_delivery_delay_days": 3.5,
    "avg_response_time_hours": 60.0, "service_delay_pct": 85.0, "current_penetration_rate": 8.0,
    "estimated_market_size": 30e6, "industrial_density": 45, "yoy_growth_rate": 5.0,
    "opportunity_category": "High Opportunity",
})


def test_no_significant_gap_is_a_core_market():
    gap, _, rec = diagnose(ROW, dist_severity=0, service_severity=20, demand_severity=0)
    assert gap == "Core Market (No Critical Gap)"
    assert "Defend" in rec


def test_ties_resolve_distribution_first():
    gap, _, _ = diagnose(ROW, dist_severity=40, service_severity=40, demand_severity=40)
    assert gap == "Distribution Gap"


def test_demand_gap_does_not_recommend_expansion():
    gap, _, rec = diagnose(ROW, dist_severity=70, service_severity=40, demand_severity=100)
    assert gap == "Demand Gap"
    assert "do not expand distribution" in rec
    assert "distributors" not in rec


def test_severe_service_and_distribution_both_get_actions():
    gap, detail, rec = diagnose(ROW, dist_severity=90, service_severity=100, demand_severity=0)
    assert gap == "Service Gap"
    assert "Severe fulfillment bottleneck" in detail and "Severe channel under-coverage" in detail
    assert "micro-warehouse" in rec and "distributors" in rec


def test_moderate_service_gap_gets_operational_fix():
    _, detail, rec = diagnose(ROW, dist_severity=0, service_severity=40, demand_severity=0)
    assert detail.startswith("Moderate service lag")
    assert "micro-warehouse" not in rec


def test_low_tier_never_gets_capital_investment():
    low = ROW.copy()
    low["opportunity_category"] = "Low Opportunity"
    _, _, rec = diagnose(low, dist_severity=90, service_severity=100, demand_severity=0)
    assert "micro-warehouse" not in rec and "distributors" not in rec
    assert "rather than new capital investment" in rec


def test_pipeline_diagnoses(pipeline_output):
    df = pipeline_output
    assert df.loc["Chakan", "primary_root_cause"] == "Core Market (No Critical Gap)"
    assert df.loc["Ranjangaon", "primary_root_cause"] == "Service Gap"
    low = df[df["opportunity_category"] == "Low Opportunity"]
    assert not low["recommended_action"].str.contains("micro-warehouse|distributors").any()
