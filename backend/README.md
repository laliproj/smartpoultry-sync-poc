# SmartPoultry — Backend Preparation Scaffold

Foundational Django backend preparation scaffold for **SmartPoultry**, providing:

- Environment-based **PostgreSQL** configuration (with a `USE_POSTGRES=False` **SQLite** fallback for instant local testing)
- Modular app layout (`apps/users`, `apps/poultry`, `apps/sync`)
- Custom `User` model (UUID primary key, optional unique `phone_number`, `FARMER` / `WORKER` / `ADMIN` roles)
- Core farm preparation models (`Farm`, `Flock`, `DailyLog`)
- Offline-first audit/idempotency log model (`SyncOperation`)
- JWT authentication endpoints via `djangorestframework-simplejwt`
- Full Django Admin registration at `/admin/`

> **Scope note:** This is a preparation-only scaffold. No marketplace, buyer listings, orders, payments, or customer-facing endpoints are included.

---

## Project Structure

```text
backend/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── config/
│   ├── __init__.py
│   ├── asgi.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── apps/
    ├── __init__.py
    ├── users/
    │   ├── admin.py
    │   ├── apps.py
    │   ├── models.py
    │   ├── serializers.py
    │   ├── urls.py
    │   └── views.py
    ├── poultry/
    │   ├── admin.py
    │   ├── apps.py
    │   └── models.py
    └── sync/
        ├── admin.py
        ├── apps.py
        └── models.py
```

---

## 1 · Setup

### Prerequisites

- Python 3.10+
- PostgreSQL 14+ (or set `USE_POSTGRES=False` in `.env` for local SQLite)

### Create & Activate Virtual Environment

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Configure Environment

```bash
cp .env.example .env
```

Edit `.env` and set a strong `SECRET_KEY` and your PostgreSQL credentials:

```env
SECRET_KEY=your-random-secret-key
DEBUG=True
USE_POSTGRES=True
DB_NAME=smartpoultry_db
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
```

*(For quick local testing without PostgreSQL, set `USE_POSTGRES=False` in `.env`.)*

### PostgreSQL Database Setup

```bash
createdb smartpoultry_db
```

Or via `psql`:

```sql
CREATE DATABASE smartpoultry_db;
```

### Run Migrations & Create Superuser

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

### Start Development Server

```bash
python manage.py runserver
```

The API will be available at `http://127.0.0.1:8000/` and Django Admin at `http://127.0.0.1:8000/admin/`.

---

## 2 · Authentication Endpoints (`/api/auth/`)

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| `POST` | `/api/auth/register/` | Public | Register a user (`username`, `password`, `phone_number`, `role`) and return profile + `access` & `refresh` JWTs |
| `POST` | `/api/auth/login/` | Public | Obtain `access` and `refresh` JWT tokens |
| `POST` | `/api/auth/refresh/` | Public | Refresh an `access` token using a `refresh` token |
| `GET` | `/api/auth/me/` | Bearer JWT | Return authenticated user profile (`id`, `username`, `phone_number`, `role`, `created_at`) |

---

## 3 · `curl` Verification Examples

### Register a New User

```bash
curl -sS -X POST http://127.0.0.1:8000/api/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "abebe",
    "password": "StrongPassword123!",
    "phone_number": "+251911223344",
    "role": "FARMER"
  }'
```

### Login (Obtain JWT Tokens)

```bash
curl -sS -X POST http://127.0.0.1:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{
    "username": "abebe",
    "password": "StrongPassword123!"
  }'
```

### Fetch Current User Profile (`/api/auth/me/`)

```bash
ACCESS_TOKEN="<paste-access-token>"

curl -sS http://127.0.0.1:8000/api/auth/me/ \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```

### Refresh Access Token

```bash
REFRESH_TOKEN="<paste-refresh-token>"

curl -sS -X POST http://127.0.0.1:8000/api/auth/refresh/ \
  -H "Content-Type: application/json" \
  -d "{\"refresh\": \"$REFRESH_TOKEN\"}"
```
