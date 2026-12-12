"""
Market Penetration and Opportunity Scoring Model Module.
Calculates normalized Market Potential, Growth and Penetration Gap scores and the
composite Opportunity Score (0-100 scale), plus a reference Service Performance Score.
Ranks areas and classifies them into High, Medium, or Low Opportunity tiers.
"""

import pandas as pd
import numpy as np


def min_max_normalize(series):
    """Normalizes a numeric series to 0-100 scale."""
    min_val = series.min()
    max_val = series.max()
    if max_val == min_val:
        return pd.Series(100.0, index=series.index)
    return ((series - min_val) / (max_val - min_val)) * 100.0


def calculate_market_potential_score(df):
    """
    Computes Market Potential Score (0-100): the size and structure of the market.
    - 35% Industrial Density
    - 30% Estimated Market Size
    - 25% MIDC Presence (100 or 0)
    - 10% Customer Density (estimated units normalized)

    Growth is deliberately excluded here; it enters the Opportunity Score once,
    on its own (previously it was counted both here and in the composite).
    """
    ind_density_norm = min_max_normalize(df["industrial_density"])
    mkt_size_norm = min_max_normalize(df["estimated_market_size"])
    midc_score = df["midc_presence"].apply(lambda x: 100.0 if x == 1 else 0.0)
    cust_density_norm = min_max_normalize(df["estimated_industrial_units"])

    market_potential_score = (
        0.35 * ind_density_norm +
        0.30 * mkt_size_norm +
        0.25 * midc_score +
        0.10 * cust_density_norm
    )
    return market_potential_score.round(2)


def calculate_service_performance_score(df):
    """
    Computes Service Performance Score (0-100).
    Higher delays / higher response time -> lower score.

    Reported for reference only; it is not part of the Opportunity Score. Poor
    service is a fixable bottleneck diagnosed by root_cause.py, not a reason to
    rank a market's potential lower.
    """
    delay_norm = min_max_normalize(df["avg_delivery_delay_days"])
    resp_time_norm = min_max_normalize(df["avg_response_time_hours"])

    # Invert so higher performance gets higher score
    service_score = (
        0.50 * (100.0 - delay_norm) +
        0.50 * (100.0 - resp_time_norm)
    )
    return service_score.round(2)


def compute_opportunity_scoring(area_df):
    """
    Calculates the composite Opportunity Score (0-100), i.e. how much winnable
    business an area holds:
        0.40 * Market Potential Score
      + 0.35 * Growth Score            (min-max normalized YoY growth)
      + 0.25 * Penetration Gap Score   (min-max normalized 100 - penetration)

    All three inputs are on a 0-100 scale relative to the other areas. The raw
    penetration gap (77-93 points across areas) is normalized so it actually
    separates areas instead of adding a near-constant ~17 points to every score.
    Why an area underperforms (demand, distribution, service) is diagnosed
    separately by root_cause.py.
    """
    df = area_df.copy()

    # 1. Market Potential Score & Growth Score
    df["market_potential_score"] = calculate_market_potential_score(df)
    df["growth_score"] = min_max_normalize(df["yoy_growth_rate"]).round(2)

    # 2. Penetration Gap (raw, in % points) and its normalized score
    df["penetration_gap"] = (100.0 - df["current_penetration_rate"]).clip(0, 100).round(2)
    df["penetration_gap_score"] = min_max_normalize(df["penetration_gap"]).round(2)

    # 3. Service Performance Score (reference only, not in the composite)
    df["service_performance_score"] = calculate_service_performance_score(df)

    # 4. Opportunity Score Composite Calculation
    opportunity_score = (
        0.40 * df["market_potential_score"] +
        0.35 * df["growth_score"] +
        0.25 * df["penetration_gap_score"]
    )
    df["opportunity_score"] = opportunity_score.round(2)

    # 5. Ranking and Classification
    df = df.sort_values(by="opportunity_score", ascending=False).reset_index(drop=True)
    df["opportunity_rank"] = df.index + 1

    df["opportunity_category"] = df["opportunity_rank"].apply(
        lambda rank: classify_opportunity(rank, len(df))
    )

    return df


def classify_opportunity(rank, n_areas):
    """
    Relative tiers by rank terciles: the top third of areas are High, the bottom
    third Low, the rest Medium (13 areas -> 4 / 5 / 4).

    The score is itself relative (every input is min-max normalized across areas),
    so fixed cutoffs such as 75 / 50 carry no absolute meaning; tiers by rank stay
    stable if the score's spread changes.
    """
    tier_size = round(n_areas / 3)
    if rank <= tier_size:
        return "High Opportunity"
    if rank > n_areas - tier_size:
        return "Low Opportunity"
    return "Medium Opportunity"


if __name__ == "__main__":
    from src.feature_engineering import run_feature_engineering_pipeline
    area_metrics = run_feature_engineering_pipeline()
    scored_df = compute_opportunity_scoring(area_metrics)
    print("\nOpportunity Scoring & Ranking Summary:")
    print(scored_df[[
        "opportunity_rank", "taluka", "opportunity_score", "opportunity_category",
        "market_potential_score", "growth_score", "penetration_gap_score"
    ]].to_string())
