"""
Orders router — order lifecycle management.

Endpoints:
    POST  /users/{user_id}/orders          — place order from cart (201)
    GET   /users/{user_id}/orders          — list user's orders (200)
    GET   /orders/{order_id}               — full order detail (200)
    POST  /orders/{order_id}/assign        — assign rider to order (200)
    PATCH /orders/{order_id}/status        — advance order status (200)

Business rules enforced here:
    • Order creation: cart must be non-empty; clears cart after creating order.
    • Status transitions must follow: confirmed → preparing → picked_up → delivered.
    • Rider must be available when assigned; set available=False on assignment.
    • When status reaches "delivered", rider.available is reset to True.
"""

import uuid
from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from doordash_app import models, storage

router = APIRouter(tags=["orders"])


# ---------------------------------------------------------------------------
# Request body schemas (local to this router)
# ---------------------------------------------------------------------------


class AssignRiderRequest(BaseModel):
    """Request body for POST /orders/{order_id}/assign."""

    rider_id: str


class UpdateOrderStatusRequest(BaseModel):
    """Request body for PATCH /orders/{order_id}/status."""

    status: str  # "picked_up" | "delivered"


# ---------------------------------------------------------------------------
# Valid status transitions
# ---------------------------------------------------------------------------

_VALID_TRANSITIONS: dict[str, str] = {
    models.OrderStatus.confirmed: models.OrderStatus.preparing,
    models.OrderStatus.preparing: models.OrderStatus.picked_up,
    models.OrderStatus.picked_up: models.OrderStatus.delivered,
}

_PATCH_ALLOWED_STATUSES = {
    models.OrderStatus.picked_up,
    models.OrderStatus.delivered,
}


# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _get_user_or_404(user_id: str) -> dict:
    """Return user dict or raise 404 HTTPException."""
    user = storage.users.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User '{user_id}' not found")
    return user


def _get_order_or_404(order_id: str) -> dict:
    """Return order dict or raise 404 HTTPException."""
    order = storage.orders.get(order_id)
    if order is None:
        raise HTTPException(status_code=404, detail=f"Order '{order_id}' not found")
    return order


def _build_order_response(order: dict) -> models.OrderResponse:
    """Convert raw order dict from storage into an OrderResponse model."""
    return models.OrderResponse(
        id=order["id"],
        user_id=order["user_id"],
        restaurant_id=order["restaurant_id"],
        items=[models.OrderItemDetail(**item) for item in order["items"]],
        total_price=order["total_price"],
        status=order["status"],
        rider_id=order.get("rider_id"),
        payment_method=order["payment_method"],
    )


# ---------------------------------------------------------------------------
# POST /users/{user_id}/orders — place an order from cart
# ---------------------------------------------------------------------------


@router.post(
    "/users/{user_id}/orders",
    response_model=models.OrderResponse,
    status_code=201,
)
def create_order(user_id: str, body: models.OrderCreate) -> models.OrderResponse:
    """
    Convert the user's current cart into a confirmed order.

    Steps:
        1. Validate user exists.
        2. Validate cart is non-empty.
        3. Snapshot cart items into order line-items.
        4. Compute total_price.
        5. Persist order with status="confirmed".
        6. Clear the user's cart.

    Args:
        user_id: Path parameter — ID of the customer placing the order.
        body:    OrderCreate with payment_method.

    Returns:
        The newly created OrderResponse (201 Created).

    Raises:
        404: User not found.
        400: Cart is empty.
    """
    _get_user_or_404(user_id)

    # Gather cart items for this user
    cart_items: List[dict] = [
        ci for ci in storage.cart_items.values() if ci["user_id"] == user_id
    ]
    if not cart_items:
        raise HTTPException(status_code=400, detail="Cannot create order: cart is empty")

    # Snapshot menu items and build order line-items
    order_items: List[dict] = []
    total_price: float = 0.0
    restaurant_id: str = ""

    for ci in cart_items:
        menu_item = storage.menu_items.get(ci["menu_item_id"])
        if menu_item is None:
            raise HTTPException(
                status_code=400,
                detail=f"Menu item '{ci['menu_item_id']}' no longer exists; please refresh your cart",
            )
        subtotal = round(menu_item["price"] * ci["quantity"], 2)
        total_price += subtotal
        restaurant_id = menu_item["restaurant_id"]
        order_items.append(
            {
                "menu_item_id": menu_item["id"],
                "name": menu_item["name"],
                "price": menu_item["price"],
                "quantity": ci["quantity"],
                "subtotal": subtotal,
            }
        )

    total_price = round(total_price, 2)
    order_id = str(uuid.uuid4())

    order: dict = {
        "id": order_id,
        "user_id": user_id,
        "restaurant_id": restaurant_id,
        "items": order_items,
        "total_price": total_price,
        "status": models.OrderStatus.confirmed,
        "rider_id": None,
        "payment_method": body.payment_method,
    }
    storage.orders[order_id] = order

    # Clear the user's cart from the flat storage.cart_items dict.
    # Note: the cart router writes exclusively to storage.cart_items (not storage.carts),
    # so we iterate by user_id here rather than calling storage.clear_cart() which
    # relies on the list-based storage.carts structure.
    for ci in cart_items:
        storage.cart_items.pop(ci["id"], None)

    return _build_order_response(order)


# ---------------------------------------------------------------------------
# GET /users/{user_id}/orders — list orders for a user
# ---------------------------------------------------------------------------


@router.get(
    "/users/{user_id}/orders",
    response_model=List[models.OrderResponse],
    status_code=200,
)
def list_user_orders(user_id: str) -> List[models.OrderResponse]:
    """
    Return all orders placed by a specific user.

    Args:
        user_id: Path parameter — ID of the customer.

    Returns:
        List of OrderResponse objects (200 OK).  May be empty.

    Raises:
        404: User not found.
    """
    _get_user_or_404(user_id)

    user_orders = [o for o in storage.orders.values() if o["user_id"] == user_id]
    return [_build_order_response(o) for o in user_orders]


# ---------------------------------------------------------------------------
# GET /orders/{order_id} — full order detail
# ---------------------------------------------------------------------------


@router.get(
    "/orders/{order_id}",
    response_model=models.OrderResponse,
    status_code=200,
)
def get_order(order_id: str) -> models.OrderResponse:
    """
    Return the full details of a single order.

    Includes status, items snapshot, restaurant info, rider assignment,
    and delivery info.

    Args:
        order_id: Path parameter — unique order ID.

    Returns:
        OrderResponse (200 OK).

    Raises:
        404: Order not found.
    """
    order = _get_order_or_404(order_id)
    return _build_order_response(order)


# ---------------------------------------------------------------------------
# POST /orders/{order_id}/assign — assign a rider
# ---------------------------------------------------------------------------


@router.post(
    "/orders/{order_id}/assign",
    response_model=models.OrderResponse,
    status_code=200,
)
def assign_rider(order_id: str, body: AssignRiderRequest) -> models.OrderResponse:
    """
    Assign an available rider to a confirmed order.

    Sets order status from "confirmed" to "preparing" and marks the
    rider as unavailable (available=False).

    Args:
        order_id: Path parameter — unique order ID.
        body:     AssignRiderRequest with rider_id.

    Returns:
        Updated OrderResponse with status="preparing" (200 OK).

    Raises:
        404: Order or rider not found.
        400: Order already has a rider assigned, or rider is not available.
    """
    order = _get_order_or_404(order_id)

    # Guard: order must not already have a rider
    if order.get("rider_id") is not None:
        raise HTTPException(
            status_code=400,
            detail=f"Order '{order_id}' already has a rider assigned",
        )

    rider = storage.riders.get(body.rider_id)
    if rider is None:
        raise HTTPException(status_code=404, detail=f"Rider '{body.rider_id}' not found")

    if not rider.get("available", True):
        raise HTTPException(
            status_code=400,
            detail=f"Rider '{body.rider_id}' is not available for new orders",
        )

    # Assign rider and advance status
    order["rider_id"] = body.rider_id
    order["status"] = models.OrderStatus.preparing
    rider["available"] = False

    return _build_order_response(order)


# ---------------------------------------------------------------------------
# PATCH /orders/{order_id}/status — advance order status
# ---------------------------------------------------------------------------


@router.patch(
    "/orders/{order_id}/status",
    response_model=models.OrderResponse,
    status_code=200,
)
def update_order_status(order_id: str, body: UpdateOrderStatusRequest) -> models.OrderResponse:
    """
    Advance the status of an order along the delivery lifecycle.

    The only statuses allowed via this endpoint are "picked_up" and
    "delivered" (the early transitions confirmed→preparing are handled
    by the /assign endpoint).

    Enforced transition sequence:
        confirmed → preparing → picked_up → delivered

    Side effect: when status reaches "delivered", the assigned rider's
    available flag is reset to True.

    Args:
        order_id: Path parameter — unique order ID.
        body:     UpdateOrderStatusRequest with the target status.

    Returns:
        Updated OrderResponse (200 OK).

    Raises:
        404: Order not found.
        400: Requested status is invalid or out-of-sequence.
    """
    order = _get_order_or_404(order_id)

    requested = body.status

    # Validate the requested status is a known value
    try:
        target_status = models.OrderStatus(requested)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                f"'{requested}' is not a valid order status. "
                f"Valid values: {[s.value for s in models.OrderStatus]}"
            ),
        )

    # This endpoint only handles picked_up and delivered
    if target_status not in _PATCH_ALLOWED_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Cannot set status to '{requested}' via this endpoint. "
                "Use POST /orders/{order_id}/assign to advance to 'preparing'."
            ),
        )

    current_status = models.OrderStatus(order["status"])
    expected_next = _VALID_TRANSITIONS.get(current_status)

    if expected_next is None or target_status != expected_next:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid status transition: '{current_status.value}' → '{requested}'. "
                f"Expected next status: '{expected_next.value if expected_next else 'none (terminal state)'}'. "
                "Sequence must be: confirmed → preparing → picked_up → delivered."
            ),
        )

    order["status"] = target_status

    # When delivered: free up the rider
    if target_status == models.OrderStatus.delivered:
        rider_id = order.get("rider_id")
        if rider_id:
            rider = storage.riders.get(rider_id)
            if rider:
                rider["available"] = True

    return _build_order_response(order)
