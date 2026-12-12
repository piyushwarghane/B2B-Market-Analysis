"""
Data Cleaning and Validation Module.
Performs schema validation, missing value handling, date parsing, outlier checks,
and derived feature computation (delivery delays, service flags).
"""

import os
import pandas as pd
import numpy as np

RAW_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def load_raw_datasets():
    """Loads all 6 raw CSV datasets."""
    datasets = {}
    files = ["areas", "customers", "products", "dealers", "transactions", "service_records"]
    for file_name in files:
        file_path = os.path.join(RAW_DIR, f"{file_name}.csv")
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Raw dataset file missing: {file_path}")
        datasets[file_name] = pd.read_csv(file_path)
    return datasets


def clean_areas(df):
    """Validates and cleans areas master data."""
    df = df.copy()
    df["industrial_density"] = df["industrial_density"].clip(0, 100)
    df["estimated_industrial_units"] = df["estimated_industrial_units"].astype(int)
    df["estimated_market_size"] = df["estimated_market_size"].astype(float)
    df["yoy_growth_rate"] = df["yoy_growth_rate"].round(2)
    return df


def clean_customers(df):
    """Validates and cleans customers dataset."""
    df = df.copy()
    df["customer_name"] = df["customer_name"].str.strip()
    df["annual_revenue"] = df["annual_revenue"].fillna(df["annual_revenue"].median())
    df["customer_since"] = pd.to_datetime(df["customer_since"])
    return df


def clean_products(df):
    """Validates and cleans products dataset."""
    df = df.copy()
    df["unit_price"] = df["unit_price"].astype(float)
    return df


def clean_dealers(df):
    """Validates and cleans dealers dataset."""
    df = df.copy()
    df["dealer_name"] = df["dealer_name"].str.strip()
    return df


def clean_transactions(df):
    """Validates and cleans transaction records."""
    df = df.copy()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    df["quantity"] = df["quantity"].astype(int)
    df["unit_price"] = df["unit_price"].astype(float)
    df["sales_amount"] = (df["quantity"] * df["unit_price"]).round(2)
    # Remove duplicates if any
    df = df.drop_duplicates(subset=["transaction_id"])
    return df


def clean_service_records(df):
    """Validates service records and computes delivery delay metrics."""
    df = df.copy()
    df["service_issue"] = df["service_issue"].fillna("None").astype(str).str.strip()
    df["order_date"] = pd.to_datetime(df["order_date"])
    df["expected_delivery_date"] = pd.to_datetime(df["expected_delivery_date"])
    df["delivery_date"] = pd.to_datetime(df["delivery_date"])
    
    # Derived fields
    df["delivery_delay_days"] = (df["delivery_date"] - df["expected_delivery_date"]).dt.days
    # Negative delay means delivered early (clip at 0 for delay calculation)
    df["delivery_delay_days"] = df["delivery_delay_days"].apply(lambda x: max(0, x))
    df["service_delay_flag"] = (df["delivery_delay_days"] > 0).astype(int)
    
    return df


# Primary key and required (non-null) columns for each dataset.
SCHEMA = {
    "areas": ("area_id", ["area_id", "taluka", "area_name", "industrial_density", "midc_presence",
                          "estimated_industrial_units", "estimated_market_size", "yoy_growth_rate"]),
    "customers": ("customer_id", ["customer_id", "area_id", "industry_type", "company_size",
                                  "annual_revenue", "customer_status", "customer_since"]),
    "products": ("product_id", ["product_id", "product_name", "product_category", "unit_price"]),
    "dealers": ("dealer_id", ["dealer_id", "area_id", "dealer_type", "capacity", "active_status"]),
    "transactions": ("transaction_id", ["transaction_id", "customer_id", "product_id", "dealer_id",
                                        "area_id", "transaction_date", "quantity", "unit_price"]),
    "service_records": ("service_id", ["service_id", "transaction_id", "dealer_id", "area_id", "order_date",
                                       "expected_delivery_date", "delivery_date", "response_time_hours"]),
}

# (child dataset, column, parent dataset, parent key)
FOREIGN_KEYS = [
    ("customers", "area_id", "areas", "area_id"),
    ("dealers", "area_id", "areas", "area_id"),
    ("transactions", "customer_id", "customers", "customer_id"),
    ("transactions", "product_id", "products", "product_id"),
    ("transactions", "dealer_id", "dealers", "dealer_id"),
    ("transactions", "area_id", "areas", "area_id"),
    ("service_records", "transaction_id", "transactions", "transaction_id"),
    ("service_records", "dealer_id", "dealers", "dealer_id"),
    ("service_records", "area_id", "areas", "area_id"),
]


def validate_datasets(data):
    """
    Validates raw datasets before cleaning. Raises ValueError listing every problem:
    missing columns, nulls in required columns, duplicate primary keys, broken
    foreign keys, and non-positive quantities, prices, or industrial unit counts.
    """
    errors = []
    for name, (pk, required) in SCHEMA.items():
        df = data[name]
        missing_cols = [c for c in required if c not in df.columns]
        if missing_cols:
            errors.append(f"{name}: missing columns {missing_cols}")
            continue
        null_counts = df[required].isna().sum()
        for col, n in null_counts[null_counts > 0].items():
            errors.append(f"{name}.{col}: {n} null value(s)")
        dupes = df[pk].duplicated().sum()
        if dupes:
            errors.append(f"{name}.{pk}: {dupes} duplicate key(s)")

    for child, col, parent, key in FOREIGN_KEYS:
        if col in data[child].columns and key in data[parent].columns:
            orphans = ~data[child][col].isin(data[parent][key])
            if orphans.any():
                errors.append(f"{child}.{col}: {orphans.sum()} value(s) not found in {parent}.{key}")

    for name, col in [("transactions", "quantity"), ("transactions", "unit_price"),
                      ("products", "unit_price"), ("areas", "estimated_industrial_units")]:
        if col in data[name].columns and (data[name][col] <= 0).any():
            errors.append(f"{name}.{col}: {(data[name][col] <= 0).sum()} non-positive value(s)")

    if errors:
        raise ValueError("Raw data validation failed:\n  - " + "\n  - ".join(errors))


def run_data_cleaning_pipeline():
    """Runs complete data cleaning pipeline and returns dict of cleaned DataFrames."""
    print("Loading raw datasets...")
    raw = load_raw_datasets()

    print("Validating datasets...")
    validate_datasets(raw)

    print("Cleaning datasets...")
    cleaned = {
        "areas": clean_areas(raw["areas"]),
        "customers": clean_customers(raw["customers"]),
        "products": clean_products(raw["products"]),
        "dealers": clean_dealers(raw["dealers"]),
        "transactions": clean_transactions(raw["transactions"]),
        "service_records": clean_service_records(raw["service_records"])
    }
    
    print("Data cleaning & validation complete!")
    return cleaned


if __name__ == "__main__":
    cleaned_df = run_data_cleaning_pipeline()
    for name, df in cleaned_df.items():
        print(f"{name}: {len(df)} cleaned records")
