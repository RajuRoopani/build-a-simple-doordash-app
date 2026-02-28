"""
Comprehensive test suite for restaurant and menu-item endpoints.

Covers:
  - POST /restaurants (create)
  - GET  /restaurants (list)
  - GET  /restaurants/{id} (detail + menu)
  - POST /restaurants/{id}/menu (add menu item)
  - GET  /restaurants/{id}/menu (list menu items)
  - GET  /menu/search?q= (global search)
"""

import pytest


# ---------------------------------------------------------------------------
# POST /restaurants
# ---------------------------------------------------------------------------

def test_create_restaurant_happy_path(client):
    resp = client.post("/restaurants", json={
        "name": "Pizza Place",
        "address": "123 Main St",
        "cuisine_type": "Italian"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Pizza Place"
    assert data["address"] == "123 Main St"
    assert data["cuisine_type"] == "Italian"
    assert "id" in data


def test_create_restaurant_missing_name_returns_422(client):
    resp = client.post("/restaurants", json={
        "address": "123 Main St",
        "cuisine_type": "Italian"
    })
    assert resp.status_code == 422


def test_create_multiple_restaurants(client):
    for name in ["A", "B", "C"]:
        resp = client.post("/restaurants", json={
            "name": name, "address": "addr", "cuisine_type": "type"
        })
        assert resp.status_code == 201


# ---------------------------------------------------------------------------
# GET /restaurants
# ---------------------------------------------------------------------------

def test_list_restaurants_empty(client):
    resp = client.get("/restaurants")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_restaurants_returns_all(client):
    for name in ["A", "B"]:
        client.post("/restaurants", json={
            "name": name, "address": "addr", "cuisine_type": "type"
        })
    resp = client.get("/restaurants")
    assert resp.status_code == 200
    assert len(resp.json()) == 2


# ---------------------------------------------------------------------------
# GET /restaurants/{id}
# ---------------------------------------------------------------------------

def test_get_restaurant_happy_path(client):
    created = client.post("/restaurants", json={
        "name": "Sushi Bar", "address": "456 Ave", "cuisine_type": "Japanese"
    }).json()
    resp = client.get(f"/restaurants/{created['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["name"] == "Sushi Bar"
    assert "menu_items" in data
    assert data["menu_items"] == []


def test_get_restaurant_not_found(client):
    resp = client.get("/restaurants/nonexistent-id")
    assert resp.status_code == 404


def test_get_restaurant_includes_menu(client):
    rest = client.post("/restaurants", json={
        "name": "Taco Truck", "address": "789 Blvd", "cuisine_type": "Mexican"
    }).json()
    client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Taco", "description": "Beef taco", "price": 3.50, "image_url": ""
    })
    resp = client.get(f"/restaurants/{rest['id']}")
    assert resp.status_code == 200
    assert len(resp.json()["menu_items"]) == 1


# ---------------------------------------------------------------------------
# POST /restaurants/{id}/menu
# ---------------------------------------------------------------------------

def test_add_menu_item_happy_path(client):
    rest = client.post("/restaurants", json={
        "name": "R", "address": "A", "cuisine_type": "T"
    }).json()
    resp = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Burger",
        "description": "Juicy beef burger",
        "price": 9.99,
        "image_url": "http://example.com/burger.jpg"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Burger"
    assert data["price"] == 9.99
    assert data["restaurant_id"] == rest["id"]
    assert "id" in data


def test_add_menu_item_nonexistent_restaurant(client):
    resp = client.post("/restaurants/nonexistent/menu", json={
        "name": "Item", "description": "", "price": 5.0, "image_url": ""
    })
    assert resp.status_code == 404


def test_add_menu_item_invalid_price(client):
    rest = client.post("/restaurants", json={
        "name": "R", "address": "A", "cuisine_type": "T"
    }).json()
    resp = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Item", "description": "", "price": -1.0, "image_url": ""
    })
    assert resp.status_code == 422


# ---------------------------------------------------------------------------
# GET /restaurants/{id}/menu
# ---------------------------------------------------------------------------

def test_list_menu_items_empty(client):
    rest = client.post("/restaurants", json={
        "name": "R", "address": "A", "cuisine_type": "T"
    }).json()
    resp = client.get(f"/restaurants/{rest['id']}/menu")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_menu_items_returns_all(client):
    rest = client.post("/restaurants", json={
        "name": "R", "address": "A", "cuisine_type": "T"
    }).json()
    for name in ["Item1", "Item2", "Item3"]:
        client.post(f"/restaurants/{rest['id']}/menu", json={
            "name": name, "description": "", "price": 5.0, "image_url": ""
        })
    resp = client.get(f"/restaurants/{rest['id']}/menu")
    assert resp.status_code == 200
    assert len(resp.json()) == 3


def test_list_menu_items_nonexistent_restaurant(client):
    resp = client.get("/restaurants/nonexistent/menu")
    assert resp.status_code == 404


# ---------------------------------------------------------------------------
# GET /menu/search?q=
# ---------------------------------------------------------------------------

def test_search_menu_items_no_match(client):
    resp = client.get("/menu/search", params={"q": "xyz"})
    assert resp.status_code == 200
    assert resp.json() == []


def test_search_menu_items_matches(client):
    rest = client.post("/restaurants", json={
        "name": "Pizza Place", "address": "A", "cuisine_type": "Italian"
    }).json()
    client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Margherita Pizza", "description": "", "price": 12.0, "image_url": ""
    })
    client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Pepperoni Pizza", "description": "", "price": 14.0, "image_url": ""
    })
    client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Caesar Salad", "description": "", "price": 8.0, "image_url": ""
    })
    resp = client.get("/menu/search", params={"q": "Pizza"})
    assert resp.status_code == 200
    results = resp.json()
    assert len(results) == 2
    for r in results:
        assert "pizza" in r["name"].lower()
        assert r["restaurant_name"] == "Pizza Place"


def test_search_menu_items_case_insensitive(client):
    rest = client.post("/restaurants", json={
        "name": "R", "address": "A", "cuisine_type": "T"
    }).json()
    client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "BURGER", "description": "", "price": 10.0, "image_url": ""
    })
    resp = client.get("/menu/search", params={"q": "burger"})
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_search_across_multiple_restaurants(client):
    r1 = client.post("/restaurants", json={
        "name": "R1", "address": "A", "cuisine_type": "T"
    }).json()
    r2 = client.post("/restaurants", json={
        "name": "R2", "address": "A", "cuisine_type": "T"
    }).json()
    client.post(f"/restaurants/{r1['id']}/menu", json={
        "name": "Chicken Wings", "description": "", "price": 10.0, "image_url": ""
    })
    client.post(f"/restaurants/{r2['id']}/menu", json={
        "name": "Chicken Wrap", "description": "", "price": 8.0, "image_url": ""
    })
    resp = client.get("/menu/search", params={"q": "Chicken"})
    assert resp.status_code == 200
    assert len(resp.json()) == 2
