"""
Riders router — rider registration and delivery management.

Endpoints:
  POST /riders             — Register a new delivery rider
  GET  /riders/available   — List all available riders
  GET  /riders/{rider_id}/deliveries — List orders assigned to a rider
"""

import uuid
from typing import List

from fastapi import APIRouter, HTTPException, status

from doordash_app import models, storage

router = APIRouter(prefix="/riders", tags=["Riders"])


# ---------------------------------------------------------------------------
# POST /riders — Register a new rider
# ---------------------------------------------------------------------------


@router.post(
    "",
    response_model=models.RiderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new delivery rider",
)
def create_rider(rider_in: models.RiderCreate) -> dict:
    """Register a new delivery rider.

    Creates a rider record with the provided name, phone number, and vehicle
    type. The rider is immediately marked as **available** (``available=true``)
    so they can be assigned to deliveries right away.

    Args:
        rider_in: Request body containing rider details.

    Returns:
        The newly created rider record including the generated ``id`` and
        ``available=true``.
    """
    rider_id: str = str(uuid.uuid4())
    rider_data: dict = {
        "id": rider_id,
        "available": True,
        **rider_in.model_dump(),
    }
    storage.riders[rider_id] = rider_data
    return rider_data


# ---------------------------------------------------------------------------
# GET /riders/available — List all available riders
# ---------------------------------------------------------------------------


@router.get(
    "/available",
    response_model=List[models.RiderResponse],
    status_code=status.HTTP_200_OK,
    summary="List all available riders",
)
def get_available_riders() -> List[dict]:
    """Return a list of all riders currently marked as available.

    A rider is available when their ``available`` flag is ``true``. This
    endpoint is used by the dispatch system to find riders who can be assigned
    to new delivery orders.

    Returns:
        A (possibly empty) list of available rider records.
    """
    return [r for r in storage.riders.values() if r.get("available") is True]


# ---------------------------------------------------------------------------
# GET /riders/{rider_id}/deliveries — Deliveries assigned to a rider
# ---------------------------------------------------------------------------


@router.get(
    "/{rider_id}/deliveries",
    response_model=List[models.OrderResponse],
    status_code=status.HTTP_200_OK,
    summary="List all deliveries assigned to a rider",
)
def get_rider_deliveries(rider_id: str) -> List[dict]:
    """Return all orders that have been assigned to the given rider.

    Scans the orders store and returns every order whose ``rider_id`` matches
    the provided path parameter.

    Args:
        rider_id: The unique identifier of the rider.

    Returns:
        A (possibly empty) list of orders assigned to the rider.

    Raises:
        HTTPException (404): If no rider with ``rider_id`` exists.
    """
    if rider_id not in storage.riders:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Rider with id '{rider_id}' not found.",
        )
    return [
        order
        for order in storage.orders.values()
        if order.get("rider_id") == rider_id
    ]
