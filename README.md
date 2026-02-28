# DoorDash-like Food Delivery API

A RESTful food delivery platform API built with **FastAPI** and in-memory storage. Supports restaurant management, menu browsing, customer cart & checkout, order tracking, and rider dispatch.

## Quick Start

```bash
# Install dependencies
pip install fastapi uvicorn httpx pytest

# Run the server
uvicorn doordash_app.main:app --reload

# Interactive docs
open http://127.0.0.1:8000/docs
```

## API Endpoints

### Health
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Health check |

### Restaurants & Menu (6 endpoints)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/restaurants` | Create a restaurant |
| GET | `/restaurants` | List all restaurants |
| GET | `/restaurants/{id}` | Get restaurant + menu |
| POST | `/restaurants/{id}/menu` | Add menu item |
| GET | `/restaurants/{id}/menu` | List menu items |
| GET | `/menu/search?q={query}` | Search items by name |

### Users (2 endpoints)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/users` | Register a customer |
| GET | `/users/{id}` | Get customer by ID |

### Cart (3 endpoints)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/users/{id}/cart` | Add item to cart |
| GET | `/users/{id}/cart` | View cart with totals |
| DELETE | `/users/{id}/cart/{item_id}` | Remove item from cart |

### Orders (5 endpoints)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/users/{id}/orders` | Place order from cart |
| GET | `/users/{id}/orders` | List user's orders |
| GET | `/orders/{id}` | Get order detail |
| POST | `/orders/{id}/assign` | Assign rider to order |
| PATCH | `/orders/{id}/status` | Advance order status |

### Riders (3 endpoints)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/riders` | Register a rider |
| GET | `/riders/available` | List available riders |
| GET | `/riders/{id}/deliveries` | List rider's deliveries |

**Total: 20 endpoints** (including health check)

## Business Rules

- **Single-restaurant cart**: A cart can only contain items from one restaurant at a time
- **Order lifecycle**: `confirmed → preparing → picked_up → delivered`
- **Rider assignment**: Sets order to `preparing` and marks rider unavailable
- **Delivery complete**: Automatically frees rider when order reaches `delivered`
- **Cart clears on order**: Placing an order empties the cart

## Running Tests

```bash
pytest doordash_app/tests/ -v
```

## Project Structure

```
doordash_app/
├── __init__.py
├── main.py              # FastAPI app entry point
├── models.py            # Pydantic request/response models
├── storage.py           # In-memory data store with CRUD helpers
├── routers/
│   ├── __init__.py
│   ├── restaurants.py   # Restaurant & menu endpoints
│   ├── users.py         # User registration & lookup
│   ├── cart.py          # Shopping cart management
│   ├── orders.py        # Order lifecycle
│   └── riders.py        # Rider registration & dispatch
├── tests/
│   ├── __init__.py
│   ├── conftest.py      # Shared fixtures (client, storage reset)
│   ├── test_health.py
│   ├── test_restaurants.py
│   ├── test_users.py
│   ├── test_cart.py
│   ├── test_orders.py
│   └── test_riders.py
└── README.md
```

## Tech Stack

- **FastAPI** — Modern async Python web framework
- **Pydantic v2** — Request/response validation
- **In-memory storage** — Dict-based, no database required
- **pytest** — Test framework with TestClient
