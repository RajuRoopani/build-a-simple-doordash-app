"""
Comprehensive test suite for user endpoints.

Covers:
  - POST /users (register)
  - GET  /users/{user_id} (get by ID)
"""

import pytest


# ---------------------------------------------------------------------------
# POST /users
# ---------------------------------------------------------------------------

def test_create_user_happy_path(client):
    resp = client.post("/users", json={
        "name": "Alice",
        "email": "alice@example.com",
        "address": "123 Main St"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Alice"
    assert data["email"] == "alice@example.com"
    assert data["address"] == "123 Main St"
    assert "id" in data


def test_create_user_missing_email_returns_422(client):
    resp = client.post("/users", json={
        "name": "Alice",
        "address": "123 Main St"
    })
    assert resp.status_code == 422


def test_create_user_missing_name_returns_422(client):
    resp = client.post("/users", json={
        "email": "a@b.com",
        "address": "123 Main St"
    })
    assert resp.status_code == 422


def test_create_multiple_users(client):
    for i in range(3):
        resp = client.post("/users", json={
            "name": f"User{i}",
            "email": f"user{i}@example.com",
            "address": f"{i} Street"
        })
        assert resp.status_code == 201


# ---------------------------------------------------------------------------
# GET /users/{user_id}
# ---------------------------------------------------------------------------

def test_get_user_happy_path(client):
    created = client.post("/users", json={
        "name": "Bob",
        "email": "bob@example.com",
        "address": "456 Ave"
    }).json()

    resp = client.get(f"/users/{created['id']}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == created["id"]
    assert data["name"] == "Bob"
    assert data["email"] == "bob@example.com"


def test_get_user_not_found(client):
    resp = client.get("/users/nonexistent-id")
    assert resp.status_code == 404


def test_get_user_returns_correct_user(client):
    """Create two users and verify each is retrievable independently."""
    u1 = client.post("/users", json={
        "name": "Alice", "email": "a@b.com", "address": "A St"
    }).json()
    u2 = client.post("/users", json={
        "name": "Bob", "email": "b@b.com", "address": "B St"
    }).json()

    resp1 = client.get(f"/users/{u1['id']}")
    resp2 = client.get(f"/users/{u2['id']}")

    assert resp1.json()["name"] == "Alice"
    assert resp2.json()["name"] == "Bob"
