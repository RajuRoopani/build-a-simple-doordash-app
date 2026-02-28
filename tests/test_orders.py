"""
Comprehensive test suite for order endpoints.

Covers:
  - POST  /users/{user_id}/orders (place order from cart)
  - GET   /users/{user_id}/orders (list user orders)
  - GET   /orders/{order_id} (order detail)
  - POST  /orders/{order_id}/assign (assign rider)
  - PATCH /orders/{order_id}/status (advance status)
"""

import pytest


def _setup_full_cart(client):
    """Create user, restaurant, menu item and add to cart. Return (user, rest, item)."""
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

    return user, rest, item


def _create_rider(client):
    """Create and return a rider."""
    return client.post("/riders", json={
        "name": "Dave", "phone": "555-1234", "vehicle_type": "bicycle"
    }).json()


# ---------------------------------------------------------------------------
# POST /users/{user_id}/orders — place order
# ---------------------------------------------------------------------------

def test_create_order_happy_path(client):
    user, rest, item = _setup_full_cart(client)

    resp = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    })
    assert resp.status_code == 201
    data = resp.json()

    assert data["user_id"] == user["id"]
    assert data["restaurant_id"] == rest["id"]
    assert data["status"] == "confirmed"
    assert data["rider_id"] is None
    assert data["payment_method"] == "credit_card"
    assert len(data["items"]) == 1
    assert data["items"][0]["name"] == "Margherita"
    assert data["items"][0]["quantity"] == 2
    assert data["total_price"] == pytest.approx(25.98)


def test_create_order_clears_cart(client):
    user, rest, item = _setup_full_cart(client)

    client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "cash"
    })

    cart = client.get(f"/users/{user['id']}/cart").json()
    assert len(cart["items"]) == 0
    assert cart["total_price"] == 0.0


def test_create_order_empty_cart_returns_400(client):
    user = client.post("/users", json={
        "name": "Bob", "email": "b@b.com", "address": "456 Ave"
    }).json()

    resp = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    })
    assert resp.status_code == 400


def test_create_order_nonexistent_user_returns_404(client):
    resp = client.post("/users/nonexistent/orders", json={
        "payment_method": "credit_card"
    })
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /users/{user_id}/orders — list orders
# ---------------------------------------------------------------------------

def test_list_user_orders_empty(client):
    user = client.post("/users", json={
        "name": "Alice", "email": "a@b.com", "address": "123 St"
    }).json()

    resp = client.get(f"/users/{user['id']}/orders")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_user_orders_returns_all(client):
    user, rest, item = _setup_full_cart(client)
    client.post(f"/users/{user['id']}/orders", json={"payment_method": "cash"})

    # Add to cart again for second order
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item["id"], "quantity": 1
    })
    client.post(f"/users/{user['id']}/orders", json={"payment_method": "credit_card"})

    resp = client.get(f"/users/{user['id']}/orders")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


def test_list_user_orders_nonexistent_user_returns_404(client):
    resp = client.get("/users/nonexistent/orders")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /orders/{order_id} — order detail
# ---------------------------------------------------------------------------

def test_get_order_happy_path(client):
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()

    resp = client.get(f"/orders/{order['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == order["id"]
    assert data["status"] == "confirmed"


def test_get_order_not_found(client):
    resp = client.get("/orders/nonexistent")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# POST /orders/{order_id}/assign — assign rider
# ---------------------------------------------------------------------------

def test_assign_rider_happy_path(client):
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)

    resp = client.post(f"/orders/{order['id']}/assign", json={
        "rider_id": rider["id"]
    })
    assert resp.status_code == 200
    data = resp.json()
    assert data["rider_id"] == rider["id"]
    assert data["status"] == "preparing"


def test_assign_rider_marks_rider_unavailable(client):
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)

    client.post(f"/orders/{order['id']}/assign", json={"rider_id": rider["id"]})

    available = client.get("/riders/available").json()
    rider_ids = [r["id"] for r in available]
    assert rider["id"] not in rider_ids


def test_assign_rider_already_assigned_returns_400(client):
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)

    client.post(f"/orders/{order['id']}/assign", json={"rider_id": rider["id"]})

    rider2 = client.post("/riders", json={
        "name": "Eve", "phone": "555-5678", "vehicle_type": "car"
    }).json()

    resp = client.post(f"/orders/{order['id']}/assign", json={"rider_id": rider2["id"]})
    assert resp.status_code == 400


def test_assign_unavailable_rider_returns_400(client):
    user, rest, item = _setup_full_cart(client)
    order1 = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)
    client.post(f"/orders/{order1['id']}/assign", json={"rider_id": rider["id"]})

    # Create second order
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item["id"], "quantity": 1
    })
    order2 = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "cash"
    }).json()

    resp = client.post(f"/orders/{order2['id']}/assign", json={"rider_id": rider["id"]})
    assert resp.status_code == 400


def test_assign_nonexistent_rider_returns_404(client):
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()

    resp = client.post(f"/orders/{order['id']}/assign", json={"rider_id": "nonexistent"})
    assert resp.status_code == 404


def test_assign_nonexistent_order_returns_404(client):
    rider = _create_rider(client)
    resp = client.post("/orders/nonexistent/assign", json={"rider_id": rider["id"]})
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# PATCH /orders/{order_id}/status — advance status
# ---------------------------------------------------------------------------

def _create_assigned_order(client):
    """Helper: create an order and assign a rider (status=preparing)."""
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    rider = _create_rider(client)
    client.post(f"/orders/{order['id']}/assign", json={"rider_id": rider["id"]})
    return order, rider, user, item


def test_advance_to_picked_up(client):
    order, rider, user, item = _create_assigned_order(client)

    resp = client.patch(f"/orders/{order['id']}/status", json={"status": "picked_up"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "picked_up"


def test_advance_to_delivered(client):
    order, rider, user, item = _create_assigned_order(client)
    client.patch(f"/orders/{order['id']}/status", json={"status": "picked_up"})

    resp = client.patch(f"/orders/{order['id']}/status", json={"status": "delivered"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "delivered"


def test_delivered_frees_rider(client):
    order, rider, user, item = _create_assigned_order(client)
    client.patch(f"/orders/{order['id']}/status", json={"status": "picked_up"})
    client.patch(f"/orders/{order['id']}/status", json={"status": "delivered"})

    available = client.get("/riders/available").json()
    rider_ids = [r["id"] for r in available]
    assert rider["id"] in rider_ids


def test_invalid_status_transition_returns_400(client):
    order, rider, user, item = _create_assigned_order(client)

    # Try to jump from preparing to delivered (skipping picked_up)
    resp = client.patch(f"/orders/{order['id']}/status", json={"status": "delivered"})
    assert resp.status_code == 400


def test_set_preparing_via_patch_returns_400(client):
    """The preparing status is set via /assign, not via PATCH."""
    user, rest, item = _setup_full_cart(client)
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()

    resp = client.patch(f"/orders/{order['id']}/status", json={"status": "preparing"})
    assert resp.status_code == 400


def test_invalid_status_value_returns_400(client):
    order, rider, user, item = _create_assigned_order(client)
    resp = client.patch(f"/orders/{order['id']}/status", json={"status": "flying"})
    assert resp.status_code == 400


def test_status_nonexistent_order_returns_404(client):
    resp = client.patch("/orders/nonexistent/status", json={"status": "picked_up"})
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Full order lifecycle
# ---------------------------------------------------------------------------

def test_full_order_lifecycle(client):
    """End-to-end: create cart → place order → assign rider → picked_up → delivered."""
    user, rest, item = _setup_full_cart(client)

    # Place order
    order = client.post(f"/users/{user['id']}/orders", json={
        "payment_method": "credit_card"
    }).json()
    assert order["status"] == "confirmed"

    # Assign rider
    rider = _create_rider(client)
    order = client.post(f"/orders/{order['id']}/assign", json={
        "rider_id": rider["id"]
    }).json()
    assert order["status"] == "preparing"

    # Advance to picked_up
    order = client.patch(f"/orders/{order['id']}/status", json={
        "status": "picked_up"
    }).json()
    assert order["status"] == "picked_up"

    # Advance to delivered
    order = client.patch(f"/orders/{order['id']}/status", json={
        "status": "delivered"
    }).json()
    assert order["status"] == "delivered"

    # Rider should be available again
    available = client.get("/riders/available").json()
    assert any(r["id"] == rider["id"] for r in available)

    # Cart should be empty
    cart = client.get(f"/users/{user['id']}/cart").json()
    assert len(cart["items"]) == 0

    # Order shows in user's history
    orders = client.get(f"/users/{user['id']}/orders").json()
    assert len(orders) == 1
    assert orders[0]["status"] == "delivered"
