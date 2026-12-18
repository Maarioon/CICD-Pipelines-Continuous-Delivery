from inventory_api.app import route
from inventory_api.store import Ledger


def test_health():
    status, body = route("GET", "/healthz", None, Ledger())
    assert status == 200 and body["status"] == "ok"


def test_stock_roundtrip():
    led = Ledger()
    assert route("POST", "/stock/A1", {"qty": 4}, led) == (200, {"sku": "A1", "qty": 4})
    assert route("POST", "/stock/A1", {"action": "remove", "qty": 1}, led)[1]["qty"] == 3
    assert route("GET", "/stock/A1", None, led) == (200, {"sku": "A1", "qty": 3})


def test_oversell_is_conflict():
    led = Ledger()
    status, body = route("POST", "/stock/A1", {"action": "remove", "qty": 1}, led)
    assert status == 409 and "insufficient" in body["error"]


def test_bad_action_and_qty():
    led = Ledger()
    assert route("POST", "/stock/A1", {"action": "steal", "qty": 1}, led)[0] == 400
    assert route("POST", "/stock/A1", {"qty": 0}, led)[0] == 400


def test_unknown_route():
    assert route("GET", "/nope", None, Ledger())[0] == 404
