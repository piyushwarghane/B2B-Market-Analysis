"""
Root Cause Analysis Module.
Diagnoses why underperforming high-potential areas have low sales or penetration.
Evaluates 3 primary dimensions: Demand Gap, Distribution Gap, and Service Gap.
Generates automated root-cause diagnoses and actionable business recommendations.
"""

import pandas as pd
import numpy as np

# Top gap severity (0-100) below which an area is treated as having no critical bottleneck.
MIN_GAP_SEVERITY = 25.0

# Severity (0-100) at or above which a gap is "severe": it gets capital-level actions
# (micro-warehouse, new distributors) and is reported even when it is not the primary gap.
SEVERE_GAP_SEVERITY = 70.0

SUPPLY_GAPS = ("Service Gap", "Distribution Gap")


def evaluate_root_causes(scored_df):
    """
    Performs multi-vector root cause analysis for each area.
    
    Inputs evaluated:
    - Demand Gap: Industrial density, estimated market size, YoY growth rate.
    - Distribution Gap: Active dealers, dealers per 100 industrial units.
    - Service Gap: Avg delivery delay days, avg response time hours, service delay %.
    """
    df = scored_df.copy()
    
    primary_gaps = []
    gap_details = []
    recommendations = []
    demand_gap_scores = []
    dist_gap_scores = []
    service_gap_scores = []

    for _, row in df.iterrows():
        # 1. Demand Gap Indicator (0-100 severity, 100 = severe demand constraint)
        # Low industrial density, low market size, low growth -> high demand gap
        demand_severity = 0.0
        if row["industrial_density"] < 60:
            demand_severity += 40.0
        if row["estimated_market_size"] < 45000000.0:
            demand_severity += 35.0
        if row["yoy_growth_rate"] < 7.5:
            demand_severity += 25.0
        demand_gap_scores.append(round(demand_severity, 2))

        # 2. Distribution Gap Indicator (0-100 severity, 100 = severe distribution bottleneck)
        # Low dealer count or dealers per 100 units < 0.25 -> high distribution gap
        dist_severity = 0.0
        dealers_per_100 = row["dealers_per_100_units"]
        if dealers_per_100 < 0.15:
            dist_severity += 50.0
        elif dealers_per_100 < 0.30:
            dist_severity += 30.0
            
        if row["dealer_count"] <= 1:
            dist_severity += 40.0
        elif row["dealer_count"] <= 2:
            dist_severity += 20.0
        dist_gap_scores.append(round(dist_severity, 2))

        # 3. Service Gap Indicator (0-100 severity, 100 = severe delivery & service failure)
        service_severity = 0.0
        if row["avg_delivery_delay_days"] > 2.5:
            service_severity += 45.0
        elif row["avg_delivery_delay_days"] > 1.0:
            service_severity += 25.0
            
        if row["avg_response_time_hours"] > 36.0:
            service_severity += 35.0
        elif row["avg_response_time_hours"] > 20.0:
            service_severity += 20.0
            
        if row["service_delay_pct"] > 20.0:
            service_severity += 20.0
        service_gap_scores.append(round(service_severity, 2))

        primary_gap, detail, rec = diagnose(row, dist_severity, service_severity, demand_severity)

        primary_gaps.append(primary_gap)
        gap_details.append(detail)
        recommendations.append(rec)

    df["demand_gap_score"] = demand_gap_scores
    df["distribution_gap_score"] = dist_gap_scores
    df["service_gap_score"] = service_gap_scores
    df["primary_root_cause"] = primary_gaps
    df["root_cause_details"] = gap_details
    df["recommended_action"] = recommendations

    return df


def diagnose(row, dist_severity, service_severity, demand_severity):
    """
    Returns (primary_root_cause, details, recommended_action) for one area.

    - Primary gap = highest severity; ties resolve Distribution > Service > Demand.
    - Top severity below MIN_GAP_SEVERITY -> "Core Market (No Critical Gap)".
    - Supply-side gaps (Service, Distribution) are worded by severity: severe gaps
      get capital-level actions, moderate gaps get operational fixes. A severe
      secondary supply gap is reported alongside the primary one.
    - Low Opportunity areas never get capital-investment actions.
    - Demand Gap areas get a low-cost coverage model; their thin dealer coverage
      is a consequence of low demand, so it is not flagged for expansion.
    """
    severities = {
        "Distribution Gap": dist_severity,
        "Service Gap": service_severity,
        "Demand Gap": demand_severity,
    }
    top_gap, top_score = sorted(severities.items(), key=lambda x: x[1], reverse=True)[0]

    if top_score < MIN_GAP_SEVERITY:
        detail = (
            f"No significant demand, distribution, or service constraint: "
            f"{int(row['dealer_count'])} active dealer(s), {row['avg_delivery_delay_days']:.1f} days average delay, "
            f"{row['current_penetration_rate']:.1f}% penetration."
        )
        rec = ("Defend and deepen the core: maintain dealer incentives, grow share of wallet "
               "in key enterprise accounts, and cross-sell high-margin categories.")
        return "Core Market (No Critical Gap)", detail, rec

    if top_gap == "Demand Gap":
        detail = (
            f"Limited demand: market size {row['estimated_market_size'] / 1e6:.1f}M INR, "
            f"industrial density {row['industrial_density']}, {row['yoy_growth_rate']:.1f}% YoY growth."
        )
        rec = ("Serve through remote catalog ordering and third-party logistics, with key-account "
               "coverage for the largest buyers; do not expand distribution.")
        return "Demand Gap", detail, rec

    low_tier = row.get("opportunity_category") == "Low Opportunity"
    other_gap = SUPPLY_GAPS[1] if top_gap == SUPPLY_GAPS[0] else SUPPLY_GAPS[0]
    gaps = [(top_gap, severities[top_gap])]
    if severities[other_gap] >= SEVERE_GAP_SEVERITY:
        gaps.append((other_gap, severities[other_gap]))

    details = [_supply_gap_detail(gap, score, row) for gap, score in gaps]
    if low_tier:
        actions = ["Low opportunity tier: fix within existing channels (SLA enforcement, buffer stock, "
                   "third-party logistics) rather than new capital investment."]
    else:
        actions = [_supply_gap_action(gap, score) for gap, score in gaps]
    return top_gap, " ".join(details), " ".join(actions)


def _supply_gap_detail(gap, score, row):
    severe = score >= SEVERE_GAP_SEVERITY
    if gap == "Service Gap":
        label = "Severe fulfillment bottleneck" if severe else "Moderate service lag"
        return (f"{label}: {row['avg_delivery_delay_days']:.1f} days average delay, "
                f"{row['avg_response_time_hours']:.0f}h response time, {row['service_delay_pct']:.0f}% of orders late.")
    label = "Severe channel under-coverage" if severe else "Thin channel coverage"
    return f"{label}: {int(row['dealer_count'])} active dealer(s) for {row['estimated_industrial_units']} industrial units."


def _supply_gap_action(gap, score):
    severe = score >= SEVERE_GAP_SEVERITY
    if gap == "Service Gap":
        if severe:
            return ("Establish a local micro-warehouse, enforce delivery SLAs with penalties, "
                    "and optimize dispatch logistics.")
        return ("Tighten dispatch SLAs and hold buffer stock of fast-moving items at existing dealers; "
                "no new facilities needed.")
    if severe:
        return "Onboard 2+ local authorized distributors with stocking capacity."
    return "Recruit one additional dealer or extend a neighbouring dealer's coverage."


if __name__ == "__main__":
    from src.feature_engineering import run_feature_engineering_pipeline
    from src.opportunity_model import compute_opportunity_scoring

    area_metrics = run_feature_engineering_pipeline()
    scored_df = compute_opportunity_scoring(area_metrics)
    root_cause_df = evaluate_root_causes(scored_df)

    print("\nRoot Cause Analysis Summary:")
    print(root_cause_df[[
        "opportunity_rank", "taluka", "opportunity_score", "primary_root_cause", "recommended_action"
    ]].to_string())
