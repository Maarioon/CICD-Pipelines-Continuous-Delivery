import pytest

from inventory_api.store import Ledger, StockError


def test_add_and_remove():
    led = Ledger()
    assert led.add("A1", 5) == 5
    assert led.remove("A1", 2) == 3
    assert led.level("A1") == 3


@pytest.mark.parametrize("sku,qty", [("", 1), ("  ", 1), ("A", 0), ("A", -3), ("A", True), ("A", "2")])
def test_rejects_bad_input(sku, qty):
    with pytest.raises(StockError):
        Ledger().add(sku, qty)


def test_cannot_oversell():
    led = Ledger()
    led.add("A1", 1)
    with pytest.raises(StockError, match="insufficient"):
        led.remove("A1", 2)
