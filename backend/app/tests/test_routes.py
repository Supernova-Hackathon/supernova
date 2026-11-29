from app.config import load_settings


def test_health(client):
    assert client.get("/api/health").json() == {"ok": True}


def test_status_with_no_key(client):
    body = client.get("/api/status").json()
    assert [body["stt"]["active"], body["llm"]["active"], body["tts"]["active"]] == ["browser", "rules", "browser"]
    assert body["openai_key"] == "key not set"


def test_status_with_key_never_returns_it(client, monkeypatch):
    from app.config import get_settings

    fake = "sk-test-FAKE0123456789abcdef"
    monkeypatch.setenv("OPENAI_API_KEY", fake)
    get_settings.cache_clear()
    res = client.get("/api/status")
    assert res.json()["llm"]["active"] == "openai"
    assert fake not in res.text


def test_settings_load_with_empty_environment(monkeypatch):
    for name in ("DYNAMODB_ENDPOINT", "TABLE_NAME", "AWS_REGION", "PORT", "SHOP_TIMEZONE"):
        monkeypatch.delenv(name, raising=False)
    s = load_settings()
    assert s.table_name == "khata" and s.port == 8080 and not s.openai_key_set


def test_customers_highest_balance_first(client):
    body = client.get("/api/customers").json()
    assert [c["id"] for c in body] == ["c_amit", "c_ramesh", "c_mohan", "c_suresh"]


def test_ramesh_entries_newest_first(client):
    body = client.get("/api/customers/c_ramesh/entries").json()
    assert len(body) == 5
    ts = [e["ts"] for e in body]
    assert ts == sorted(ts, reverse=True)


def test_unknown_customer_is_404(client):
    res = client.get("/api/customers/c_nobody/entries")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_products_with_low_flag(client):
    body = {p["id"]: p for p in client.get("/api/products").json()}
    assert len(body) == 6
    assert body["p_oil"]["low"] is False


def test_unknown_route_uses_error_shape(client):
    res = client.get("/api/nothing")
    assert res.status_code == 404
    assert set(res.json()) == {"error"}
