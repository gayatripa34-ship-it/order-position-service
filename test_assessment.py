import pytest
from fastapi.testclient import TestClient
from position_service import app
from order_service import validate_row

client = TestClient(app)

@pytest.fixture(autouse=True)
def run_around_tests():
    client.post("/reset-state")
    yield
    client.post("/reset-state")

def test_validation_valid_row():
    row = {"event_id": "evt-001", "symbol": "RELIANCE", "transaction_type": "BUY", "quantity": "100"}
    res = validate_row(row, 2)
    assert res == {"event_id": "evt-001", "symbol": "RELIANCE", "transaction_type": "BUY", "quantity": 100}

def test_validation_invalid_transaction_types():
    row = {"event_id": "evt-002", "symbol": "TCS", "transaction_type": "HOLD", "quantity": "10"}
    assert validate_row(row, 2) is None

    row_lower = {"event_id": "evt-002", "symbol": "TCS", "transaction_type": "buy", "quantity": "10"}
    assert validate_row(row_lower, 2) is None

def test_validation_quantities():
    assert validate_row({"event_id": "e1", "symbol": "S", "transaction_type": "BUY", "quantity": "0"}, 2) is None
    assert validate_row({"event_id": "e2", "symbol": "S", "transaction_type": "BUY", "quantity": "-15"}, 2) is None
    assert validate_row({"event_id": "e3", "symbol": "S", "transaction_type": "BUY", "quantity": "12.5"}, 2) is None
    assert validate_row({"event_id": "e4", "symbol": "S", "transaction_type": "BUY", "quantity": ""}, 2) is None

def test_validation_blank_event_id_and_symbols():
    assert validate_row({"event_id": "  ", "symbol": "INFY", "transaction_type": "BUY", "quantity": "10"}, 2) is None
    assert validate_row({"event_id": "e5", "symbol": "", "transaction_type": "BUY", "quantity": "10"}, 2) is None

def test_buy_and_sell_position_calculations():
    client.post("/events", json={"event_id": "e1", "symbol": "RELIANCE", "transaction_type": "BUY", "quantity": 100})
    client.post("/events", json={"event_id": "e2", "symbol": "RELIANCE", "transaction_type": "SELL", "quantity": 40})
    
    res = client.get("/position")
    assert res.status_code == 200
    assert res.json() == {"RELIANCE": 60}

def test_multiple_symbols_including_negative_and_zero():
    client.post("/events", json={"event_id": "e1", "symbol": "RELIANCE", "transaction_type": "BUY", "quantity": 90})
    client.post("/events", json={"event_id": "e2", "symbol": "TCS", "transaction_type": "SELL", "quantity": 75})
    client.post("/events", json={"event_id": "e3", "symbol": "INFY", "transaction_type": "BUY", "quantity": 50})
    client.post("/events", json={"event_id": "e4", "symbol": "INFY", "transaction_type": "SELL", "quantity": 50})

    res = client.get("/position")
    assert res.status_code == 200
    expected = {
        "RELIANCE": 90,
        "TCS": -75,
        "INFY": 0
    }
    assert res.json() == expected

def test_duplicate_event_id_handling():
    res1 = client.post("/events", json={"event_id": "evt-dup", "symbol": "TATA", "transaction_type": "BUY", "quantity": 100})
    assert res1.json()["status"] == "accepted"

    res2 = client.post("/events", json={"event_id": "evt-dup", "symbol": "TATA", "transaction_type": "SELL", "quantity": 50})
    assert res2.json()["status"] == "ignored"

    pos = client.get("/position").json()
    assert pos["TATA"] == 100

def test_get_position_response_structure():
    res = client.get("/position")
    assert res.status_code == 200
    assert isinstance(res.json(), dict)