"""
Comprehensive test suite for cart endpoints.

Tests cover:
  - Adding items to cart (happy path, duplicates, different restaurants)
  - Retrieving cart with correct totals
  - Deleting items from cart
  - Error cases (missing user, missing item, single-restaurant constraint)
"""

import pytest


def _setup_user_and_menu(client):
    """Helper: Create a user, restaurant, and menu item for cart tests."""
    user = client.post("/users", json={
        "name": "Alice",
        "email": "a@b.com",
        "address": "123 St"
    }).json()
    
    rest = client.post("/restaurants", json={
        "name": "Pizza Place",
        "address": "456 Ave",
        "cuisine_type": "Italian"
    }).json()
    
    item = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Margherita",
        "description": "Classic",
        "price": 12.99,
        "image_url": ""
    }).json()
    
    return user, rest, item


def _setup_second_restaurant(client):
    """Helper: Create a second restaurant with a menu item."""
    rest = client.post("/restaurants", json={
        "name": "Sushi House",
        "address": "789 Blvd",
        "cuisine_type": "Japanese"
    }).json()
    
    item = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "California Roll",
        "description": "Popular roll",
        "price": 9.99,
        "image_url": ""
    }).json()
    
    return rest, item


# ---------------------------------------------------------------------------
# POST /users/{user_id}/cart tests (add item)
# ---------------------------------------------------------------------------


def test_add_item_to_cart_happy_path(client):
    """Test adding a single item to an empty cart returns 201 with correct response."""
    user, rest, item = _setup_user_and_menu(client)
    
    response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 2
    })
    
    assert response.status_code == 201
    data = response.json()
    
    assert data['user_id'] == user['id']
    assert len(data['items']) == 1
    assert data['items'][0]['menu_item_id'] == item['id']
    assert data['items'][0]['quantity'] == 2
    assert data['items'][0]['item_name'] == "Margherita"
    assert data['items'][0]['item_price'] == 12.99
    assert data['items'][0]['subtotal'] == pytest.approx(25.98)
    assert data['total_price'] == pytest.approx(25.98)


def test_add_duplicate_item_increments_quantity(client):
    """Test adding the same item twice increments quantity rather than creating new entry."""
    user, rest, item = _setup_user_and_menu(client)
    
    # Add 1 unit
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 1
    })
    
    # Add 2 more units
    response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 2
    })
    
    assert response.status_code == 201
    data = response.json()
    
    # Should have 1 cart item with quantity 3, not 2 items
    assert len(data['items']) == 1
    assert data['items'][0]['quantity'] == 3
    assert data['items'][0]['subtotal'] == pytest.approx(38.97)  # 3 * 12.99
    assert data['total_price'] == pytest.approx(38.97)


def test_add_item_different_restaurant_returns_400(client):
    """Test that adding item from different restaurant returns 400 error."""
    user, rest1, item1 = _setup_user_and_menu(client)
    rest2, item2 = _setup_second_restaurant(client)
    
    # Add first item from first restaurant
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item1['id'],
        "quantity": 1
    })
    
    # Try to add item from second restaurant
    response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item2['id'],
        "quantity": 1
    })
    
    assert response.status_code == 400
    data = response.json()
    assert "different restaurant" in data['detail'].lower()


def test_add_item_nonexistent_user_returns_404(client):
    """Test that adding to cart for non-existent user returns 404."""
    user, rest, item = _setup_user_and_menu(client)
    
    response = client.post(f"/users/nonexistent-user-id/cart", json={
        "menu_item_id": item['id'],
        "quantity": 1
    })
    
    assert response.status_code == 404


def test_add_nonexistent_item_returns_404(client):
    """Test that adding non-existent menu item returns 404."""
    user, rest, item = _setup_user_and_menu(client)
    
    response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": "nonexistent-item-id",
        "quantity": 1
    })
    
    assert response.status_code == 404


def test_add_multiple_different_items_from_same_restaurant(client):
    """Test adding multiple different items from the same restaurant."""
    user, rest, item1 = _setup_user_and_menu(client)
    
    # Add second item to same restaurant
    item2 = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Pepperoni",
        "description": "Pepperoni pizza",
        "price": 14.99,
        "image_url": ""
    }).json()
    
    # Add first item
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item1['id'],
        "quantity": 1
    })
    
    # Add second item
    response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item2['id'],
        "quantity": 1
    })
    
    assert response.status_code == 201
    data = response.json()
    
    assert len(data['items']) == 2
    assert data['total_price'] == pytest.approx(27.98)  # 12.99 + 14.99


# ---------------------------------------------------------------------------
# GET /users/{user_id}/cart tests (view cart)
# ---------------------------------------------------------------------------


def test_get_cart_empty(client):
    """Test retrieving an empty cart."""
    user, rest, item = _setup_user_and_menu(client)
    
    response = client.get(f"/users/{user['id']}/cart")
    
    assert response.status_code == 200
    data = response.json()
    
    assert data['user_id'] == user['id']
    assert data['items'] == []
    assert data['total_price'] == 0.0


def test_get_cart_populated(client):
    """Test retrieving a cart with items and verifying totals."""
    user, rest, item = _setup_user_and_menu(client)
    
    # Add items
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 3
    })
    
    response = client.get(f"/users/{user['id']}/cart")
    
    assert response.status_code == 200
    data = response.json()
    
    assert len(data['items']) == 1
    assert data['items'][0]['quantity'] == 3
    assert data['total_price'] == pytest.approx(38.97)  # 3 * 12.99


def test_get_cart_nonexistent_user_returns_404(client):
    """Test that getting cart for non-existent user returns 404."""
    response = client.get(f"/users/nonexistent-user-id/cart")
    
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# DELETE /users/{user_id}/cart/{cart_item_id} tests (remove item)
# ---------------------------------------------------------------------------


def test_remove_item_from_cart_happy_path(client):
    """Test removing an item from cart returns 200 and updated cart."""
    user, rest, item = _setup_user_and_menu(client)
    
    # Add item
    add_response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 2
    })
    cart_item_id = add_response.json()['items'][0]['id']
    
    # Remove item
    response = client.delete(f"/users/{user['id']}/cart/{cart_item_id}")
    
    assert response.status_code == 200
    data = response.json()
    
    assert len(data['items']) == 0
    assert data['total_price'] == 0.0


def test_remove_item_one_of_many_leaves_others(client):
    """Test removing one item leaves the others intact."""
    user, rest, item1 = _setup_user_and_menu(client)
    
    # Add second item
    item2 = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Pepperoni",
        "description": "Pepperoni pizza",
        "price": 14.99,
        "image_url": ""
    }).json()
    
    # Add both items
    client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item1['id'],
        "quantity": 1
    })
    
    add_response = client.post(f"/users/{user['id']}/cart", json={
        "menu_item_id": item2['id'],
        "quantity": 1
    })
    
    cart_items = add_response.json()['items']
    item1_id = next(ci['id'] for ci in cart_items if ci['menu_item_id'] == item1['id'])
    
    # Remove first item
    response = client.delete(f"/users/{user['id']}/cart/{item1_id}")
    
    assert response.status_code == 200
    data = response.json()
    
    assert len(data['items']) == 1
    assert data['items'][0]['menu_item_id'] == item2['id']
    assert data['total_price'] == pytest.approx(14.99)


def test_remove_nonexistent_cart_item_returns_404(client):
    """Test removing a non-existent cart item returns 404."""
    user, rest, item = _setup_user_and_menu(client)
    
    response = client.delete(f"/users/{user['id']}/cart/nonexistent-cart-item-id")
    
    assert response.status_code == 404


def test_remove_cart_item_wrong_user_returns_404(client):
    """Test that removing a cart item that belongs to a different user returns 404."""
    # Create two users
    user1 = client.post("/users", json={
        "name": "Alice",
        "email": "alice@b.com",
        "address": "123 St"
    }).json()
    
    user2 = client.post("/users", json={
        "name": "Bob",
        "email": "bob@b.com",
        "address": "456 Ave"
    }).json()
    
    rest = client.post("/restaurants", json={
        "name": "Pizza Place",
        "address": "789 Blvd",
        "cuisine_type": "Italian"
    }).json()
    
    item = client.post(f"/restaurants/{rest['id']}/menu", json={
        "name": "Margherita",
        "description": "Classic",
        "price": 12.99,
        "image_url": ""
    }).json()
    
    # Add item to user1's cart
    add_response = client.post(f"/users/{user1['id']}/cart", json={
        "menu_item_id": item['id'],
        "quantity": 1
    })
    cart_item_id = add_response.json()['items'][0]['id']
    
    # Try to remove from user2's cart
    response = client.delete(f"/users/{user2['id']}/cart/{cart_item_id}")
    
    assert response.status_code == 404


def test_add_and_remove_cycle(client):
    """Test a full cycle of adding and removing items."""
    user, rest, item = _setup_user_and_menu(client)
    
    # Add multiple items
    for i in range(3):
        client.post(f"/users/{user['id']}/cart", json={
            "menu_item_id": item['id'],
            "quantity": 1
        })
    
    # Get cart
    cart_response = client.get(f"/users/{user['id']}/cart").json()
    assert len(cart_response['items']) == 1
    assert cart_response['items'][0]['quantity'] == 3
    
    # Remove the item
    cart_item_id = cart_response['items'][0]['id']
    delete_response = client.delete(f"/users/{user['id']}/cart/{cart_item_id}")
    
    assert delete_response.status_code == 200
    assert len(delete_response.json()['items']) == 0
    
    # Verify cart is now empty
    final_cart = client.get(f"/users/{user['id']}/cart").json()
    assert len(final_cart['items']) == 0
    assert final_cart['total_price'] == 0.0
