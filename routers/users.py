"""
Users router — handles customer registration and retrieval.

Endpoints
─────────
POST  /users              → 201  Register a new customer
GET   /users/{user_id}   → 200/404  Fetch a customer by ID
"""

from fastapi import APIRouter, HTTPException, status

from doordash_app import storage
from doordash_app.models import UserCreate, UserResponse

router = APIRouter(tags=["Users"])


@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new customer",
)
def create_user(body: UserCreate) -> UserResponse:
    """
    Create a new customer account.

    - **name**: Full name of the customer.
    - **email**: Unique email address used for identification.
    - **address**: Default delivery address for this account.

    Returns the newly created user record with its generated ``id``.
    """
    record = storage.create_user(
        name=body.name,
        email=body.email,
        address=body.address,
    )
    return UserResponse(**record)


@router.get(
    "/users/{user_id}",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a customer by ID",
)
def get_user(user_id: str) -> UserResponse:
    """
    Retrieve a single customer record by ``user_id``.

    Raises **404** if no user with the given ID exists.
    """
    record = storage.get_user(user_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{user_id}' not found.",
        )
    return UserResponse(**record)
