"""
Cart router — manage the per-user shopping cart.

Endpoints:
    POST   /users/{user_id}/cart                   — add item to cart (201)
    GET    /users/{user_id}/cart                   — view cart with totals (200)
    DELETE /users/{user_id}/cart/{cart_item_id}    — remove line-item (200)

Business rules enforced here:
    • User must exist (404).
    • MenuItem must exist (404).
    • Cart is restaurant-scoped: adding an item from a different restaurant
      than what's already in the cart raises 400.
"""

import uuid
from typing import List

from fastapi import APIRouter, HTTPException

from doordash_app import models, storage

router = APIRouter(tags=["cart"])


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _get_user_or_404(user_id: str) -> dict:
    """Return user dict or raise 404 HTTPException."""
    user = storage.users.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found")
    return user


def _get_menu_item_or_404(menu_item_id: str) -> dict:
    """Return menu-item dict or raise 404 HTTPException."""
    item = storage.menu_items.get(menu_item_id)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Menu item '{menu_item_id}' not found")
    return item


def _build_cart_response(user_id: str, cart_items: List[dict]) -> models.CartResponse:
    """
    Assemble a CartResponse from raw cart-item dicts stored in storage.

    Denormalises menu-item fields (name, price, image_url, restaurant_id)
    and computes per-item subtotals plus the cart-level total_price.
    """
    response_items: List[models.CartItemResponse] = []
    total: float = 0.0

    for ci in cart_items:
        menu_item = storage.menu_items.get(ci["menu_item_id"])
        if menu_item is None:
            # Defensive: skip orphaned cart items whose menu item was removed
            continue
        subtotal = round(menu_item["price"] * ci["quantity"], 2)
        total += subtotal
        response_items.append(
            models.CartItemResponse(
                id=ci["id"],
                user_id=ci["user_id"],
                menu_item_id=ci["menu_item_id"],
                quantity=ci["quantity"],
                item_name=menu_item["name"],
                item_price=menu_item["price"],
                item_image_url=menu_item["image_url"],
                restaurant_id=menu_item["restaurant_id"],
                subtotal=subtotal,
            )
        )

    return models.CartResponse(
        user_id=user_id,
        items=response_items,
        total_price=round(total, 2),
    )


# ---------------------------------------------------------------------------
# POST /users/{user_id}/cart — add item
# ---------------------------------------------------------------------------


@router.post(
    "/users/{user_id}/cart",
    response_model=models.CartResponse,
    status_code=201,
)
def add_to_cart(user_id: str, body: models.CartItemCreate) -> models.CartResponse:
    """
    Add a menu item to the user's cart.

    Enforces the single-restaurant constraint: if the cart already contains
    items from a restaurant, only items from the *same* restaurant may be
    added.  An attempt to mix restaurants returns HTTP 400.

    Args:
        user_id: Path parameter — ID of the customer.
        body:    CartItemCreate with menu_item_id and quantity (> 0).

    Returns:
        The updated CartResponse (201 Created).

    Raises:
        404: User or menu item not found.
        400: Adding item from a different restaurant than items already in cart.
    """
    _get_user_or_404(user_id)
    menu_item = _get_menu_item_or_404(body.menu_item_id)

    incoming_restaurant_id: str = menu_item["restaurant_id"]

    # Fetch existing cart items for this user
    existing: List[dict] = [
        ci for ci in storage.cart_items.values() if ci["user_id"] == user_id
    ]

    # Enforce single-restaurant constraint
    if existing:
        # Determine the restaurant of the current cart by inspecting the first item
        current_menu_item = storage.menu_items.get(existing[0]["menu_item_id"])
        if current_menu_item and current_menu_item["restaurant_id"] != incoming_restaurant_id:
            current_restaurant = storage.restaurants.get(current_menu_item["restaurant_id"])
            incoming_restaurant = storage.restaurants.get(incoming_restaurant_id)
            current_name = current_restaurant["name"] if current_restaurant else current_menu_item["restaurant_id"]
            incoming_name = incoming_restaurant["name"] if incoming_restaurant else incoming_restaurant_id
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Cart already contains items from '{current_name}'. "
                    f"Cannot add item from '{incoming_name}'. "
                    "Clear your cart before ordering from a different restaurant."
                ),
            )

    # Check if this exact menu item is already in the cart → increment quantity
    for ci in existing:
        if ci["menu_item_id"] == body.menu_item_id:
            ci["quantity"] += body.quantity
            updated = [c for c in storage.cart_items.values() if c["user_id"] == user_id]
            return _build_cart_response(user_id, updated)

    # New line-item
    cart_item_id = str(uuid.uuid4())
    cart_item: dict = {
        "id": cart_item_id,
        "user_id": user_id,
        "menu_item_id": body.menu_item_id,
        "quantity": body.quantity,
    }
    storage.cart_items[cart_item_id] = cart_item

    all_user_items = [ci for ci in storage.cart_items.values() if ci["user_id"] == user_id]
    return _build_cart_response(user_id, all_user_items)


# ---------------------------------------------------------------------------
# GET /users/{user_id}/cart — view cart
# ---------------------------------------------------------------------------


@router.get(
    "/users/{user_id}/cart",
    response_model=models.CartResponse,
    status_code=200,
)
def get_cart(user_id: str) -> models.CartResponse:
    """
    Return the current cart for a user, including item details and total price.

    Args:
        user_id: Path parameter — ID of the customer.

    Returns:
        CartResponse with items list and computed total_price (200 OK).

    Raises:
        404: User not found.
    """
    _get_user_or_404(user_id)

    user_items: List[dict] = [
        ci for ci in storage.cart_items.values() if ci["user_id"] == user_id
    ]
    return _build_cart_response(user_id, user_items)


# ---------------------------------------------------------------------------
# DELETE /users/{user_id}/cart/{cart_item_id} — remove line-item
# ---------------------------------------------------------------------------


@router.delete(
    "/users/{user_id}/cart/{cart_item_id}",
    response_model=models.CartResponse,
    status_code=200,
)
def remove_from_cart(user_id: str, cart_item_id: str) -> models.CartResponse:
    """
    Remove a single line-item from the user's cart.

    Args:
        user_id:      Path parameter — ID of the customer.
        cart_item_id: Path parameter — ID of the cart line-item to remove.

    Returns:
        The updated CartResponse after removal (200 OK).

    Raises:
        404: User not found, or cart item not found / does not belong to user.
    """
    _get_user_or_404(user_id)

    cart_item = storage.cart_items.get(cart_item_id)
    if cart_item is None or cart_item["user_id"] != user_id:
        raise HTTPException(
            status_code=404,
            detail=f"Cart item '{cart_item_id}' not found for user '{user_id}'",
        )

    del storage.cart_items[cart_item_id]

    remaining = [ci for ci in storage.cart_items.values() if ci["user_id"] == user_id]
    return _build_cart_response(user_id, remaining)
