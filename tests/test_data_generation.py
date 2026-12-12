import filecmp
import os

import pandas as pd
import pytest

from src import data_generation as gen
from src.data_cleaning import validate_datasets
from tests.conftest import RAW


def _generate():
    gen.seed_everything()
    areas = gen.generate_areas()
    products = gen.generate_products()
    dealers = gen.generate_dealers(areas)
    customers = gen.generate_customers(areas)
    transactions, services = gen.generate_transactions_and_services(customers, products, dealers)
    return {"areas": areas, "products": products, "dealers": dealers, "customers": customers,
            "transactions": transactions, "service_records": services}


@pytest.fixture(scope="module")
def data():
    return _generate()


def test_every_area_has_an_active_dealer(data):
    active = data["dealers"][data["dealers"]["active_status"] == "Active"]
    assert set(data["areas"]["area_id"]) <= set(active["area_id"])


def test_orders_only_use_active_dealers_in_the_customers_area(data):
    dealers = data["dealers"].set_index("dealer_id")
    tx = data["transactions"]
    assert (dealers.loc[tx["dealer_id"], "active_status"] == "Active").all()
    assert (dealers.loc[tx["dealer_id"], "area_id"].values == tx["area_id"].values).all()


def test_every_customer_has_at_least_one_order(data):
    assert set(data["customers"]["customer_id"]) == set(data["transactions"]["customer_id"])


def test_no_order_predates_the_customer_relationship(data):
    tx = data["transactions"].merge(data["customers"][["customer_id", "customer_since"]], on="customer_id")
    assert (pd.to_datetime(tx["transaction_date"]) >= pd.to_datetime(tx["customer_since"])).all()


def test_one_service_record_per_transaction(data):
    assert list(data["service_records"]["transaction_id"]) == list(data["transactions"]["transaction_id"])


def test_generated_data_passes_validation(data):
    validate_datasets(data)


def test_generation_is_deterministic():
    first, second = _generate(), _generate()
    for name in first:
        pd.testing.assert_frame_equal(first[name], second[name])


def test_committed_raw_data_matches_generator(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "OUTPUT_DIR", str(tmp_path))
    gen.main()
    for name in os.listdir(tmp_path):
        assert filecmp.cmp(tmp_path / name, os.path.join(RAW, name), shallow=False), name
