"""
Restaurant router — handles all restaurant and menu-item endpoints.

Endpoints
─────────
POST   /restaurants                          → 201  Create a restaurant
GET    /restaurants                          → 200  List all restaurants
GET    /restaurants/{restaurant_id}          → 200/404  Get restaurant + menu
POST   /restaurants/{restaurant_id}/menu    → 201/404  Add menu item
GET    /restaurants/{restaurant_id}/menu    → 200/404  List menu items
GET    /menu/search?q={query}               → 200  Search items by name
"""

from typing import List

from fastapi import APIRouter, HTTPException, Query, status

from doordash_app import storage
from doordash_app.models import (
    MenuItemCreate,
    MenuItemResponse,
    MenuItemSearchResult,
    RestaurantCreate,
    RestaurantResponse,
    RestaurantWithMenuResponse,
)

router = APIRouter(tags=["Restaurants"])


# ---------------------------------------------------------------------------
# Restaurant CRUD
# ---------------------------------------------------------------------------


@router.post(
    "/restaurants",
    response_model=RestaurantResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new restaurant",
)
def create_restaurant(body: RestaurantCreate) -> RestaurantResponse:
    """
    Register a new restaurant on the platform.

    - **name**: Human-readable restaurant name.
    - **address**: Physical street address.
    - **cuisine_type**: Category such as "Italian" or "Mexican".

    Returns the newly created restaurant record with its generated ``id``.
    """
    record = storage.create_restaurant(
        name=body.name,
        address=body.address,
        cuisine_type=body.cuisine_type,
    )
    return RestaurantResponse(**record)


@router.get(
    "/restaurants",
    response_model=List[RestaurantResponse],
    status_code=status.HTTP_200_OK,
    summary="List all restaurants",
)
def list_restaurants() -> List[RestaurantResponse]:
    """
    Return a flat list of every restaurant currently registered.

    No filtering or pagination — returns all records.
    """
    return [RestaurantResponse(**r) for r in storage.list_restaurants()]


@router.get(
    "/restaurants/{restaurant_id}",
    response_model=RestaurantWithMenuResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a restaurant and its full menu",
)
def get_restaurant(restaurant_id: str) -> RestaurantWithMenuResponse:
    """
    Fetch a single restaurant by ``restaurant_id``, including all its menu items.

    Raises **404** if no restaurant with the given ID exists.
    """
    record = storage.get_restaurant(restaurant_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    items = storage.list_menu_items_for_restaurant(restaurant_id)
    return RestaurantWithMenuResponse(
        **record,
        menu_items=[MenuItemResponse(**i) for i in items],
    )


# ---------------------------------------------------------------------------
# Menu-item endpoints (scoped to a restaurant)
# ---------------------------------------------------------------------------


@router.post(
    "/restaurants/{restaurant_id}/menu",
    response_model=MenuItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a menu item to a restaurant",
)
def add_menu_item(restaurant_id: str, body: MenuItemCreate) -> MenuItemResponse:
    """
    Append a new item to the menu of the restaurant identified by ``restaurant_id``.

    - **name**: Display name of the dish.
    - **description**: Optional longer description.
    - **price**: Price in USD; must be greater than 0.
    - **image_url**: Optional URL pointing to an image of the dish.

    Raises **404** if the restaurant does not exist.
    """
    if storage.get_restaurant(restaurant_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    record = storage.create_menu_item(
        restaurant_id=restaurant_id,
        name=body.name,
        description=body.description,
        price=body.price,
        image_url=body.image_url,
    )
    return MenuItemResponse(**record)


@router.get(
    "/restaurants/{restaurant_id}/menu",
    response_model=List[MenuItemResponse],
    status_code=status.HTTP_200_OK,
    summary="List all menu items for a restaurant",
)
def list_menu_items(restaurant_id: str) -> List[MenuItemResponse]:
    """
    Return every menu item that belongs to the restaurant with ``restaurant_id``.

    Raises **404** if the restaurant does not exist.
    """
    if storage.get_restaurant(restaurant_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found.",
        )
    items = storage.list_menu_items_for_restaurant(restaurant_id)
    return [MenuItemResponse(**i) for i in items]


# ---------------------------------------------------------------------------
# Global menu search (not scoped to a single restaurant)
# ---------------------------------------------------------------------------


@router.get(
    "/menu/search",
    response_model=List[MenuItemSearchResult],
    status_code=status.HTTP_200_OK,
    summary="Search menu items by name across all restaurants",
)
def search_menu_items(
    q: str = Query(..., min_length=1, description="Search term to match against item names"),
) -> List[MenuItemSearchResult]:
    """
    Perform a case-insensitive substring search on menu-item names across all restaurants.

    Each result includes the owning restaurant's ``restaurant_id`` and
    ``restaurant_name`` so clients can display the source restaurant without
    a second request.

    Returns an empty list when no items match.
    """
    matched_items = storage.search_menu_items(q)
    results: List[MenuItemSearchResult] = []
    for item in matched_items:
        restaurant = storage.get_restaurant(item["restaurant_id"])
        restaurant_name = restaurant["name"] if restaurant else "Unknown"
        results.append(
            MenuItemSearchResult(
                **item,
                restaurant_name=restaurant_name,
            )
        )
    return results
