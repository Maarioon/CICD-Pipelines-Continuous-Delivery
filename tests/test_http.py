import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from inventory_api.app import Handler


@pytest.fixture()
def base_url():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _post(url, data: bytes):
    req = urllib.request.Request(url, data=data, method="POST")
    return urllib.request.urlopen(req)


def test_health_over_http(base_url):
    with urllib.request.urlopen(base_url + "/healthz") as r:
        assert json.load(r)["status"] == "ok"


def test_post_and_get_over_http(base_url):
    with _post(base_url + "/stock/Z9", b'{"qty": 3}') as r:
        assert json.load(r)["qty"] == 3
    with urllib.request.urlopen(base_url + "/stock/Z9") as r:
        assert json.load(r)["qty"] == 3


def test_invalid_json_is_400(base_url):
    with pytest.raises(urllib.error.HTTPError) as exc:
        _post(base_url + "/stock/Z9", b"{nope")
    assert exc.value.code == 400
