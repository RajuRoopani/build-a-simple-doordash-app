# 🍔 DoorDash-like Food Delivery API

A RESTful food delivery backend API built with **FastAPI** and **Python 3.10+**. It supports restaurant management, menu browsing, customer cart & checkout, order lifecycle tracking, and rider dispatch — all backed by fast in-memory storage (no database required).

---

## 🛠 Tech Stack

| Component | Technology |
|---|---|
| Framework | [FastAPI](https://fastapi.tiangolo.com/) |
| Language | Python 3.10+ |
| Data Validation | [Pydantic v2](https://docs.pydantic.dev/) |
| Server | [Uvicorn](https://www.uvicorn.org/) (ASGI) |
| Storage | In-memory Python dicts (no DB) |
| Testing | [pytest](https://pytest.org/) + [httpx](https://www.python-httpx.org/) |

> ⚠️ **In-memory storage**: All data is held in RAM. Every time the server restarts, all restaurants, users, orders, and riders are wiped. This is intentional for simplicity — swap in a real database (e.g. PostgreSQL + SQLAlchemy) for production use.

---

## 📦 Installation

**Prerequisites**: Python 3.10 or higher.

```bash
# 1. Clone the repository
git clone https://github.com/<your-org>/build-a-simple-doordash-app.git
cd build-a-simple-doordash-app

# 2. (Optional but recommended) Create a virtual environment
python -m venv .venv
source .venv/bin/activate      # macOS / Linux
.venv\Scripts\activate         # Windows

# 3. Install dependencies
pip install -r requirements.txt
```

---

## 🚀 Running the Server

```bash
uvicorn doordash_app.main:app --reload
```

The API will be available at **http://127.0.0.1:8000**.

Interactive documentation is auto-generated at:
- **Swagger UI** → http://127.0.0.1:8000/docs
- **ReDoc** → http://127.0.0.1:8000/redoc

---

## 🧪 Running Tests

```bash
pytest doordash_app/tests/
```

To run with verbose output:

```bash
pytest doordash_app/tests/ -v
```

---

## 📡 API Endpoint Reference

### 🏪 Restaurants

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/restaurants` | 201 | Create a new restaurant |
| `GET` | `/restaurants` | 200 | List all restaurants |
| `GET` | `/restaurants/{restaurant_id}` | 200 / 404 | Get a restaurant with its full menu |
| `POST` | `/restaurants/{restaurant_id}/menu` | 201 / 404 | Add a menu item to a restaurant |
| `GET` | `/restaurants/{restaurant_id}/menu` | 200 / 404 | List all menu items for a restaurant |
| `GET` | `/menu/search?q={query}` | 200 | Search menu items by name across all restaurants |

---

### 👤 Users

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/users` | 201 | Register a new customer account |
| `GET` | `/users/{user_id}` | 200 / 404 | Get a customer by ID |

---

### 🛒 Cart

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/users/{user_id}/cart` | 201 / 400 / 404 | Add an item to the user's cart (single-restaurant constraint enforced) |
| `GET` | `/users/{user_id}/cart` | 200 / 404 | Get the user's current cart with total price |
| `DELETE` | `/users/{user_id}/cart/{item_id}` | 200 / 404 | Remove a specific item from the user's cart |

---

### 📦 Orders

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/users/{user_id}/orders` | 201 / 400 / 404 | Place an order from the user's cart (cart is cleared on success) |
| `GET` | `/users/{user_id}/orders` | 200 / 404 | List all orders for a user |
| `GET` | `/orders/{order_id}` | 200 / 404 | Get full details of a single order |
| `POST` | `/orders/{order_id}/assign` | 200 / 400 / 404 | Assign an available rider to an order (advances status to `preparing`) |
| `PATCH` | `/orders/{order_id}/status` | 200 / 400 / 404 | Advance order status (`picked_up` → `delivered`) |

**Order status lifecycle:**
```
confirmed → preparing → picked_up → delivered
           ↑
     (via /assign)
```

---

### 🛵 Riders

| Method | Endpoint | Status | Description |
|--------|----------|--------|-------------|
| `POST` | `/riders` | 201 | Register a new delivery rider (immediately marked available) |
| `GET` | `/riders/available` | 200 | List all currently available riders |
| `GET` | `/riders/{rider_id}/deliveries` | 200 / 404 | List all orders assigned to a rider |

---

## 📝 Business Rules

- **Cart**: A user's cart may only contain items from a **single restaurant**. Adding an item from a different restaurant returns `400`.
- **Order placement**: The cart must be non-empty. On success, the cart is automatically cleared.
- **Rider assignment**: Only riders with `available=true` can be assigned. On assignment the rider is marked `available=false`.
- **Order delivery**: When an order reaches `delivered` status, the assigned rider's `available` flag resets to `true`.
- **Status transitions**: Order status must advance in sequence — skipping steps returns `400`.

---

## 📁 Project Structure

```
doordash_app/
├── __init__.py
├── main.py              # FastAPI app + router registration
├── models.py            # Pydantic models (request + response shapes)
├── storage.py           # In-memory data stores + CRUD helpers
├── routers/
│   ├── __init__.py
│   ├── restaurants.py   # Restaurant + menu endpoints
│   ├── users.py         # User endpoints
│   ├── cart.py          # Cart endpoints
│   ├── orders.py        # Order lifecycle endpoints
│   └── riders.py        # Rider + delivery endpoints
└── tests/
    ├── __init__.py
    ├── test_restaurants.py
    ├── test_users.py
    ├── test_cart.py
    ├── test_orders.py
    └── test_riders.py
```
