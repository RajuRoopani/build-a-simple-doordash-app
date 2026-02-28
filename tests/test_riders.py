"""
Comprehensive test suite for rider endpoints.

Covers:
  - POST /riders (register)
  - GET  /riders/available (list available riders)
  - GET  /riders/{rider_id}/deliveries (list deliveries for rider)
"""

import pytest


def _create_rider(client, name="Dave", phone="555-1234", vehicle_type="bicycle"):
    return client.post("/riders", json={
        "name": name, "phone": phone, "vehicle_type": vehicle_type
    }).json()


def _setup_order_with_rider(client):
    """Create a full order assigned to a rider. Return (order, rider, user)."""
    user = client.post("/users", json={
        "name": "Alice", "email": "a@b.com", "address": "123 St"
    }).json()
    rest = client.post("/restaurants", json={
        "name": "Pizza Place", "address": "456 Ave", "cuisine_type": "Italian"
    }).json()
    item = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Margherita", "description": "Classic", "price": 12.99, "image_url": ""
    }).json()
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item["id"], "quantity": 2
    })
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)
    client.post(f"/orders/{order['id']}/assign", json={"rider_id": rider["id"]})
    return order, rider, user


# ---------------------------------------------------------------------------
# POST /riders
# ---------------------------------------------------------------------------

def test_create_rider_happy_path(client):
    resp = client.post("/riders", json={
        "name": "Dave",
        "phone": "555-1234",
        "vehicle_type": "bicycle"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Dave"
    assert data["phone"] == "555-1234"
    assert data["vehicle_type"] == "bicycle"
    assert data["available"] is True
    assert "id" in data


def test_create_rider_all_vehicle_types(client):
    for vt in ["bicycle", "motorcycle", "car", "scooter"]:
        resp = client.post("/riders", json={
            "name": f"Rider-{vt}", "phone": "555-0000", "vehicle_type": vt
        })
        assert resp.status_code == 201
        assert resp.json()["vehicle_type"] == vt


def test_create_rider_invalid_vehicle_type(client):
    resp = client.post("/riders", json={
        "name": "Bad", "phone": "555-0000", "vehicle_type": "helicopter"
    })
    assert resp.status_code == 422


def test_create_rider_missing_name(client):
    resp = client.post("/riders", json={
        "phone": "555-0000", "vehicle_type": "car"
    })
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /riders/available
# ---------------------------------------------------------------------------

def test_available_riders_empty(client):
    resp = client.get("/riders/available")
    assert resp.status_code == 200
    assert resp.json() == []


def test_available_riders_returns_all_new_riders(client):
    for i in range(3):
        _create_rider(client, name=f"Rider{i}", phone=f"555-000{i}")

    resp = client.get("/riders/available")
    assert resp.status_code == 200
    assert len(resp.json()) == 3


def test_available_riders_excludes_assigned(client):
    order, rider, user = _setup_order_with_rider(client)

    # Create another available rider
    rider2 = _create_rider(client, name="Eve", phone="555-5678")

    resp = client.get("/riders/available")
    data = resp.json()
    ids = [r["id"] for r in data]
    assert rider["id"] not in ids
    assert rider2["id"] in ids


# ---------------------------------------------------------------------------
# GET /riders/{rider_id}/deliveries
# ---------------------------------------------------------------------------

def test_rider_deliveries_empty(client):
    rider = _create_rider(client)
    resp = client.get(f"/riders/{rider['id']}/deliveries")
    assert resp.status_code == 200
    assert resp.json() == []


def test_rider_deliveries_returns_assigned_orders(client):
    order, rider, user = _setup_order_with_rider(client)

    resp = client.get(f"/riders/{rider['id']}/deliveries")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["id"] == order["id"]


def test_rider_deliveries_nonexistent_rider(client):
    resp = client.get("/riders/nonexistent/deliveries")
    assert resp.status_code == 404


def test_rider_deliveries_multiple_orders(client):
    """Assign two orders to the same rider (after first is delivered)."""
    # First order
    user = client.post("/users", json={
        "name": "Alice", "email": "a@b.com", "address": "123 St"
    }).json()
    rest = client.post("/restaurants", json={
        "name": "Pizza Place", "address": "456 Ave", "cuisine_type": "Italian"
    }).json()
    item = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Margherita", "description": "Classic", "price": 12.99, "image_url": ""
    }).json()

    rider = _create_rider(client)

    # Order 1
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item["id"], "quantity": 1
    })
    order1 = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "cash"
    }).json()
    client.post(f"/orders/{order1['id']}/assign", json={"rider_id": rider["id"]})

    # Deliver first order to free rider
    client.patch(f"/orders/{order1['id']}/status", json={"status": "picked_up"})
    client.patch(f"/orders/{order1['id']}/status", json={"status": "delivered"})

    # Order 2
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item["id"], "quantity": 1
    })
    order2 = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    client.post(f"/orders/{order2['id']}/assign", json={"rider_id": rider["id"]})

    resp = client.get(f"/riders/{rider['id']}/deliveries")
    assert resp.status_code == 200
    assert len(resp.json()) == 2
