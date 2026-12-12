import pytest

from src.data_cleaning import load_raw_datasets, validate_datasets


@pytest.fixture
def raw():
    return load_raw_datasets()


def test_committed_raw_data_is_valid(raw):
    validate_datasets(raw)


@pytest.mark.parametrize("corrupt, message", [
    (lambda d: d["customers"].loc.__setitem__((0, "area_id"), "A999"), "customers.area_id"),
    (lambda d: d["transactions"].loc.__setitem__((1, "transaction_id"), d["transactions"].loc[0, "transaction_id"]),
     "duplicate"),
    (lambda d: d["products"].loc.__setitem__((0, "unit_price"), None), "null"),
    (lambda d: d["transactions"].loc.__setitem__((0, "quantity"), 0), "non-positive"),
    (lambda d: d.__setitem__("dealers", d["dealers"].drop(columns="active_status")), "missing columns"),
])
def test_validation_rejects_bad_data(raw, corrupt, message):
    corrupt(raw)
    with pytest.raises(ValueError, match=message):
        validate_datasets(raw)
