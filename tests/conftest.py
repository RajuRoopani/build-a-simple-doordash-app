import pytest
from fastapi.testclient import TestClient

from doordash_app.main import app
from doordash_app import storage


@pytest.fixture(autouse=True)
def reset_storage():
    """Clear all in-memory stores before each test."""
    storage.restaurants.clear()
    storage.menu_items.clear()
    storage.users.clear()
    storage.carts.clear()
    storage.cart_items.clear()
    storage.orders.clear()
    storage.riders.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)
