"""
DoorDash-like Food Delivery API — application entry point.

Start the server with:
    uvicorn doordash_app.main:app --reload

Interactive docs available at:
    http://127.0.0.1:8000/docs   (Swagger UI)
    http://127.0.0.1:8000/redoc  (ReDoc)
"""

from fastapi import FastAPI

from doordash_app.routers import restaurants, users, cart, orders, riders

app = FastAPI(
    title="DoorDash-like Food Delivery API",
    description=(
        "A food delivery platform API supporting restaurant management, "
        "menu browsing, customer cart & checkout, order tracking, and rider dispatch."
    ),
    version="0.1.0",
)

# ---------------------------------------------------------------------------
# Active routers
# ---------------------------------------------------------------------------

app.include_router(restaurants.router)
app.include_router(users.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(riders.router)


@app.get("/", tags=["Health"])
def health_check() -> dict:
    """
    Health-check endpoint.

    Returns a simple status payload confirming the API is running.
    """
    return {"status": "ok", "message": "DoorDash API is running."}
