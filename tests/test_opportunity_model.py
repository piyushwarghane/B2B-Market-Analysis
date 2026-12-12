from collections import Counter

import pytest

from src.opportunity_model import classify_opportunity, compute_opportunity_scoring


def test_scores_are_bounded_and_ranked(area_metrics):
    df = compute_opportunity_scoring(area_metrics)
    for col in ["market_potential_score", "growth_score", "penetration_gap_score", "opportunity_score"]:
        assert df[col].between(0, 100).all(), col
    assert list(df["opportunity_rank"]) == list(range(1, len(df) + 1))
    assert df["opportunity_score"].is_monotonic_decreasing


def test_growth_is_not_in_market_potential(area_metrics):
    changed = area_metrics.copy()
    changed["yoy_growth_rate"] = changed["yoy_growth_rate"].iloc[::-1].values
    a = compute_opportunity_scoring(area_metrics).set_index("area_id")
    b = compute_opportunity_scoring(changed).set_index("area_id")
    assert a["market_potential_score"].equals(b["market_potential_score"].loc[a.index])


def test_service_metrics_do_not_change_the_opportunity_score(area_metrics):
    changed = area_metrics.copy()
    changed["avg_delivery_delay_days"] = changed["avg_delivery_delay_days"].iloc[::-1].values
    changed["avg_response_time_hours"] = changed["avg_response_time_hours"].iloc[::-1].values
    a = compute_opportunity_scoring(area_metrics).set_index("area_id")
    b = compute_opportunity_scoring(changed).set_index("area_id")
    assert a["opportunity_score"].equals(b["opportunity_score"].loc[a.index])


def test_penetration_gap_is_normalized(area_metrics):
    df = compute_opportunity_scoring(area_metrics)
    assert df["penetration_gap_score"].min() == 0 and df["penetration_gap_score"].max() == 100


def test_tiers_are_rank_terciles(area_metrics):
    df = compute_opportunity_scoring(area_metrics)
    assert Counter(df["opportunity_category"]) == {
        "High Opportunity": 4, "Medium Opportunity": 5, "Low Opportunity": 4}


@pytest.mark.parametrize("n, expected", [
    (13, ["High"] * 4 + ["Medium"] * 5 + ["Low"] * 4),
    (6, ["High"] * 2 + ["Medium"] * 2 + ["Low"] * 2),
    (1, ["Medium"]),
])
def test_classify_opportunity(n, expected):
    assert [classify_opportunity(r, n).split()[0] for r in range(1, n + 1)] == expected
