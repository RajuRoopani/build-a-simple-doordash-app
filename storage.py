"""
In-memory storage layer for the DoorDash-like food delivery API.

All data is stored in module-level dicts — no database required.
Each entity has typed CRUD helpers so routers stay thin.

Schema shapes stored in each dict
──────────────────────────────────
restaurants : { id → dict matching RestaurantResponse }
menu_items  : { id → dict matching MenuItemResponse }
users       : { id → dict matching UserResponse }
carts       : { user_id → list[dict matching CartItemResponse] }
orders      : { id → dict matching OrderResponse }
riders      : { id → dict matching RiderResponse }
"""

from __future__ import annotations

import uuid
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Storage containers
# ---------------------------------------------------------------------------

restaurants: Dict[str, dict] = {}
menu_items: Dict[str, dict] = {}
users: Dict[str, dict] = {}
carts: Dict[str, List[dict]] = {}        # user_id → list of cart-item dicts (helper-layer access)
cart_items: Dict[str, dict] = {}         # cart_item_id → cart-item dict  (flat access for routers)
orders: Dict[str, dict] = {}
riders: Dict[str, dict] = {}


# ---------------------------------------------------------------------------
# ID generation
# ---------------------------------------------------------------------------


def new_id() -> str:
    """Return a fresh UUID4 string."""
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Restaurant helpers
# ---------------------------------------------------------------------------


def create_restaurant(name: str, address: str, cuisine_type: str) -> dict:
    """Insert a new restaurant and return its record dict."""
    record = {
        "id": new_id(),
        "name": name,
        "address": address,
        "cuisine_type": cuisine_type,
    }
    restaurants[record["id"]] = record
    return record


def get_restaurant(restaurant_id: str) -> Optional[dict]:
    """Return the restaurant dict or None if not found."""
    return restaurants.get(restaurant_id)


def list_restaurants() -> List[dict]:
    """Return all restaurant records."""
    return list(restaurants.values())


# ---------------------------------------------------------------------------
# MenuItem helpers
# ---------------------------------------------------------------------------


def create_menu_item(
    restaurant_id: str,
    name: str,
    description: str,
    price: float,
    image_url: str,
) -> dict:
    """Insert a new menu item linked to *restaurant_id* and return its record."""
    record = {
        "id": new_id(),
        "restaurant_id": restaurant_id,
        "name": name,
        "description": description,
        "price": price,
        "image_url": image_url,
    }
    menu_items[record["id"]] = record
    return record


def get_menu_item(menu_item_id: str) -> Optional[dict]:
    """Return the menu-item dict or None if not found."""
    return menu_items.get(menu_item_id)


def list_menu_items_for_restaurant(restaurant_id: str) -> List[dict]:
    """Return all menu items that belong to the given restaurant."""
    return [item for item in menu_items.values() if item["restaurant_id"] == restaurant_id]


def search_menu_items(query: str) -> List[dict]:
    """
    Return all menu items whose *name* contains *query* (case-insensitive).

    Each returned dict is the base menu-item record; callers should enrich
    with ``restaurant_name`` for the search-result response shape.
    """
    q = query.lower()
    return [item for item in menu_items.values() if q in item["name"].lower()]


# ---------------------------------------------------------------------------
# User helpers
# ---------------------------------------------------------------------------


def create_user(name: str, email: str, address: str) -> dict:
    """Insert a new user and return its record dict."""
    record = {
        "id": new_id(),
        "name": name,
        "email": email,
        "address": address,
    }
    users[record["id"]] = record
    return record


def get_user(user_id: str) -> Optional[dict]:
    """Return the user dict or None if not found."""
    return users.get(user_id)


def list_users() -> List[dict]:
    """Return all user records."""
    return list(users.values())


# ---------------------------------------------------------------------------
# Cart helpers
# ---------------------------------------------------------------------------


def get_cart(user_id: str) -> List[dict]:
    """Return the cart item list for *user_id* (creates empty list on first access)."""
    if user_id not in carts:
        carts[user_id] = []
    return carts[user_id]


def add_to_cart(
    user_id: str,
    menu_item_id: str,
    quantity: int,
    item_name: str,
    item_price: float,
    item_image_url: str,
    restaurant_id: str,
) -> dict:
    """
    Add *quantity* units of *menu_item_id* to *user_id*'s cart.

    Updates both ``carts`` (list-based, helper-layer) and ``cart_items``
    (flat dict, router-layer) so either access pattern works.

    If the item is already in the cart, the quantity is incremented.
    Returns the updated (or new) cart-item record.
    """
    cart = get_cart(user_id)
    # Check for existing entry
    for entry in cart:
        if entry["menu_item_id"] == menu_item_id:
            entry["quantity"] += quantity
            entry["subtotal"] = round(entry["quantity"] * item_price, 2)
            # Keep flat dict in sync
            cart_items[entry["id"]] = entry
            return entry
    # New entry
    record = {
        "id": new_id(),
        "user_id": user_id,
        "menu_item_id": menu_item_id,
        "quantity": quantity,
        "item_name": item_name,
        "item_price": item_price,
        "item_image_url": item_image_url,
        "restaurant_id": restaurant_id,
        "subtotal": round(quantity * item_price, 2),
    }
    cart.append(record)
    cart_items[record["id"]] = record
    return record


def remove_from_cart(user_id: str, cart_item_id: str) -> bool:
    """
    Remove the cart item with *cart_item_id* from *user_id*'s cart.

    Removes from both ``carts`` and ``cart_items`` to keep both access
    patterns consistent.

    Returns True if the item was found and removed, False otherwise.
    """
    cart = get_cart(user_id)
    for i, entry in enumerate(cart):
        if entry["id"] == cart_item_id:
            cart.pop(i)
            cart_items.pop(cart_item_id, None)
            return True
    return False


def clear_cart(user_id: str) -> None:
    """Empty the cart for *user_id* (called after a successful order placement)."""
    user_cart = get_cart(user_id)
    for entry in user_cart:
        cart_items.pop(entry["id"], None)
    carts[user_id] = []


def compute_cart_total(cart: List[dict]) -> float:
    """Return the sum of all subtotals, rounded to 2 decimal places."""
    return round(sum(entry["subtotal"] for entry in cart), 2)


# ---------------------------------------------------------------------------
# Order helpers
# ---------------------------------------------------------------------------


def create_order(
    user_id: str,
    restaurant_id: str,
    items: list,
    total_price: float,
    payment_method: str,
) -> dict:
    """
    Persist a new order record and return it.

    *items* should be a list of OrderItemDetail-shaped dicts.
    Status starts at ``confirmed``; rider_id is null until assignment.
    """
    record = {
        "id": new_id(),
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "items": items,
        "total_price": total_price,
        "status": "confirmed",
        "rider_id": None,
        "payment_method": payment_method,
    }
    orders[record["id"]] = record
    return record


def get_order(order_id: str) -> Optional[dict]:
    """Return the order dict or None if not found."""
    return orders.get(order_id)


def list_orders_for_user(user_id: str) -> List[dict]:
    """Return all orders placed by *user_id*."""
    return [o for o in orders.values() if o["user_id"] == user_id]


def update_order_status(order_id: str, status: str) -> Optional[dict]:
    """
    Update the ``status`` field of an order in place.

    Returns the updated record, or None if the order does not exist.
    """
    order = orders.get(order_id)
    if order is None:
        return None
    order["status"] = status
    return order


def assign_rider_to_order(order_id: str, rider_id: str) -> Optional[dict]:
    """
    Set the ``rider_id`` on an order.

    Returns the updated record, or None if the order does not exist.
    """
    order = orders.get(order_id)
    if order is None:
        return None
    order["rider_id"] = rider_id
    return order


# ---------------------------------------------------------------------------
# Rider helpers
# ---------------------------------------------------------------------------


def create_rider(name: str, phone: str, vehicle_type: str) -> dict:
    """Insert a new rider (available=True by default) and return the record."""
    record = {
        "id": new_id(),
        "name": name,
        "phone": phone,
        "vehicle_type": vehicle_type,
        "available": True,
    }
    riders[record["id"]] = record
    return record


def get_rider(rider_id: str) -> Optional[dict]:
    """Return the rider dict or None if not found."""
    return riders.get(rider_id)


def list_riders() -> List[dict]:
    """Return all rider records."""
    return list(riders.values())


def list_available_riders() -> List[dict]:
    """Return only riders whose ``available`` flag is True."""
    return [r for r in riders.values() if r["available"]]


def set_rider_availability(rider_id: str, available: bool) -> Optional[dict]:
    """
    Toggle the ``available`` flag for a rider.

    Returns the updated record, or None if the rider does not exist.
    """
    rider = riders.get(rider_id)
    if rider is None:
        return None
    rider["available"] = available
    return rider
