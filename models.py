"""
Pydantic models for the DoorDash-like food delivery API.

Covers all entities: Restaurants, MenuItems, Users, Cart, Orders, Riders.
Each entity has a Create model (request body) and a Response model (API output).
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class OrderStatus(str, Enum):
    """Lifecycle states of a delivery order."""

    confirmed = "confirmed"
    preparing = "preparing"
    picked_up = "picked_up"
    delivered = "delivered"


class VehicleType(str, Enum):
    """Supported vehicle types for riders."""

    bicycle = "bicycle"
    motorcycle = "motorcycle"
    car = "car"
    scooter = "scooter"


# ---------------------------------------------------------------------------
# Restaurant
# ---------------------------------------------------------------------------


class RestaurantCreate(BaseModel):
    """Request body for creating a new restaurant."""

    name: str = Field(..., min_length=1, description="Restaurant display name")
    address: str = Field(..., min_length=1, description="Physical address")
    cuisine_type: str = Field(..., min_length=1, description="Cuisine category, e.g. 'Italian'")


class RestaurantResponse(BaseModel):
    """Full restaurant record returned by the API."""

    id: str
    name: str
    address: str
    cuisine_type: str


class RestaurantWithMenuResponse(RestaurantResponse):
    """Restaurant record with its full menu embedded."""

    menu_items: List[MenuItemResponse] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# MenuItem
# ---------------------------------------------------------------------------


class MenuItemCreate(BaseModel):
    """Request body for adding a menu item to a restaurant."""

    name: str = Field(..., min_length=1, description="Item display name")
    description: str = Field(default="", description="Detailed description of the item")
    price: float = Field(..., gt=0, description="Price in USD, must be positive")
    image_url: str = Field(default="", description="URL of the item's photo")


class MenuItemResponse(BaseModel):
    """Full menu-item record returned by the API."""

    id: str
    restaurant_id: str
    name: str
    description: str
    price: float
    image_url: str


class MenuItemSearchResult(MenuItemResponse):
    """Menu-item record enriched with the owning restaurant's name (for search)."""

    restaurant_name: str


# ---------------------------------------------------------------------------
# User
# ---------------------------------------------------------------------------


class UserCreate(BaseModel):
    """Request body for registering a new customer."""

    name: str = Field(..., min_length=1, description="Full name of the customer")
    email: str = Field(..., description="Unique email address")
    address: str = Field(..., min_length=1, description="Delivery address")


class UserResponse(BaseModel):
    """Full user record returned by the API."""

    id: str
    name: str
    email: str
    address: str


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------


class CartItemCreate(BaseModel):
    """Request body for adding an item to a user's cart."""

    menu_item_id: str = Field(..., description="ID of the menu item to add")
    quantity: int = Field(..., gt=0, description="Number of units to add")


class CartItemResponse(BaseModel):
    """Single line-item in a cart, with full menu-item details."""

    id: str
    user_id: str
    menu_item_id: str
    quantity: int
    # Denormalised fields for display convenience
    item_name: str
    item_price: float
    item_image_url: str
    restaurant_id: str
    subtotal: float


class CartResponse(BaseModel):
    """Full cart for a user, including line items and computed total."""

    user_id: str
    items: List[CartItemResponse] = Field(default_factory=list)
    total_price: float = 0.0


# ---------------------------------------------------------------------------
# Order
# ---------------------------------------------------------------------------


class OrderItemDetail(BaseModel):
    """Snapshot of a single item within a placed order."""

    menu_item_id: str
    name: str
    price: float
    quantity: int
    subtotal: float


class OrderCreate(BaseModel):
    """Request body for placing an order from a user's cart."""

    payment_method: str = Field(..., description="Payment method, e.g. 'credit_card', 'cash'")


class OrderResponse(BaseModel):
    """Full order record returned by the API."""

    id: str
    user_id: str
    restaurant_id: str
    items: List[OrderItemDetail]
    total_price: float
    status: OrderStatus
    rider_id: Optional[str] = None
    payment_method: str


# ---------------------------------------------------------------------------
# Rider
# ---------------------------------------------------------------------------


class RiderCreate(BaseModel):
    """Request body for registering a new delivery rider."""

    name: str = Field(..., min_length=1, description="Rider's full name")
    phone: str = Field(..., min_length=7, description="Contact phone number")
    vehicle_type: VehicleType = Field(..., description="Type of delivery vehicle")


class RiderResponse(BaseModel):
    """Full rider record returned by the API."""

    id: str
    name: str
    phone: str
    vehicle_type: VehicleType
    available: bool = True


# ---------------------------------------------------------------------------
# Rebuild forward references (RestaurantWithMenuResponse uses MenuItemResponse)
# ---------------------------------------------------------------------------

RestaurantWithMenuResponse.model_rebuild()
