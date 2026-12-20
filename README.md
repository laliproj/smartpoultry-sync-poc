# SmartPoultry – Offline-First Sync PoC

A minimal, self-contained proof of concept demonstrating offline-first data
synchronisation for a poultry management app.

**Stack:** React (Vite) + Dexie.js (IndexedDB) ↔ Django REST Framework + SQLite

---

## Project Structure

```
smartpoultry-sync-poc/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── smartpoultry/
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   └── urls.py
│   └── sync/
│       ├── __init__.py
│       ├── admin.py
│       ├── models.py
│       ├── serializers.py
│       ├── urls.py
│       └── views.py
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── db.js        ← Dexie setup + device-id helpers
│       ├── main.jsx
│       └── App.jsx      ← Single-page test harness
└── README.md
```

---

## Prerequisites

| Tool | Version |
|------|---------|
| Python | 3.10+ |
| pip | any recent |
| Node.js | 18+ |
| npm | 9+ |

---

## 1 · Run the Backend

```bash
# From the repo root
cd backend

# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create the database tables
python manage.py migrate

# Start the development server (port 8000)
python manage.py runserver
```

You should see:

```
Starting development server at http://127.0.0.1:8000/
```

Verify the API is alive:

```bash
curl http://127.0.0.1:8000/api/records/
# → []
```

---

## 2 · Run the Frontend

Open a **second terminal**:

```bash
cd frontend

npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## 3 · Architecture Overview

```
Browser (React + Dexie.js / IndexedDB)
    │
    │  When online → POST /api/sync/   (batch)
    │  GET /api/records/               (server truth)
    ▼
Django REST Framework (SQLite)
    • Assigns server_received_at on receipt (authoritative)
    • Rejects duplicate operation_ids idempotently
    • Never uses client_created_at for ordering
```

### Key design decisions

| Decision | Rationale |
|----------|-----------|
| `server_received_at` is `auto_now_add` on the server | Phone clocks can be wrong; server clock is the single source of truth for ordering |
| `operation_id` (UUID) for idempotency | Safe to retry POST any number of times without creating duplicates |
| `status` field in IndexedDB | Lets the client distinguish `pending` vs `synced` without a server round-trip |
| Per-user filtering before sync | Records are tagged with `user_id`; only the active user's pending queue is sent – shared-phone safety |

---

## 4 · The 5 Edge-Case Tests

Work through these in order on **http://localhost:5173**.

---

### ✅ Test 1 – Create Records Offline, Go Online, Verify Sync

**Goal:** Confirm records created while offline are queued in IndexedDB and
uploaded cleanly once a connection is available.

**Steps:**

1. Open the app. Confirm the **Network** badge shows **ONLINE**.
2. Open Chrome DevTools → **Network** tab → throttle to **Offline**.
   *(Alternatively, stop the Django server with `Ctrl+C`.)*
3. Fill in the form (e.g. `Eggs: 10`, `Notes: Morning batch`) and click
   **➕ Add to Outbox** two or three times.
4. Observe the **Local IndexedDB Outbox** (left panel): all records show
   `status: pending`.
5. Restore network (re-enable in DevTools / restart Django).
6. Click **🔄 Sync Pending Queue Now**.

**Expected result:**
- Activity log: `✅ Synced: <op_id>…` for each record.
- Left panel: all records flip to `status: synced`.
- Right panel (Server DB): the same records appear with a valid
  `server_received_at` timestamp.

---

### ✅ Test 2 – Retry After a Connection Drop Mid-Sync

**Goal:** Confirm that a failed sync attempt leaves records safely in
`pending` state so they can be retried.

**Steps:**

1. Add at least one record (status: `pending`).
2. Tick the **"Simulate Connection Drop (fail next sync)"** checkbox.
3. Click **🔄 Sync Pending Queue Now**.

**Expected result (failure):**
- Activity log: `❌ Sync failed: SIMULATED_DROP – records remain pending for retry.`
- Left panel: records still show `status: pending` – nothing was lost.
- The checkbox automatically unchecks itself (one-shot).

4. Click **Sync Pending Queue Now** again (drop is now off).

**Expected result (recovery):**
- Activity log: `✅ Synced: …` for each record.
- Records move to `synced`.

---

### ✅ Test 3 – Send the Same `operation_id` Twice (Zero Duplicates)

**Goal:** Confirm the backend rejects duplicate uploads idempotently.

**Steps:**

1. Sync at least one record so it has `status: synced`.
2. In the **left panel**, click the **♻️ Resend** button on that record.

**Expected result:**
- Activity log: `✅ Idempotency PASS: server returned duplicate_ignored, server_received_at=…`
- **Right panel row count stays the same** – no duplicate was inserted.

You can verify directly:

```bash
curl http://127.0.0.1:8000/api/records/ | python -m json.tool
# Count should not increase after the resend.
```

---

### ✅ Test 4 – Wrong Phone Clock (Server Ignores Client Clock)

**Goal:** Prove the server uses its own clock for `server_received_at`
regardless of whatever `client_created_at` the phone sends.

**Steps:**

1. Tick **"Wrong Clock → 1999 (past)"** (or the 2099 variant).
2. Add a record. Left panel shows `client_created_at: 1999-01-01…` highlighted
   in pink.
3. Click **Sync Pending Queue Now**.

**Expected result:**
- Right panel shows the new row with:
  - `client_created_at` = `1999-01-01T00:00:00` (bad clock, highlighted pink)
  - `server_received_at` = **today's real timestamp** (bold green)
- The record appears at the **top** of the server list (most recent by
  `server_received_at`), not buried at the bottom despite the 1999 date.

---

### ✅ Test 5 – Second User Signs In on the Same Shared Device

**Goal:** Confirm user A's pending records remain isolated and are NOT
accidentally synced or overwritten when user B signs in.

**Steps:**

1. Select **user_A** in the User switcher.
2. Add 2–3 records. Do **not** sync them (they stay `pending`).
3. Switch the User dropdown to **user_B**.

**Expected result (isolation):**
- The left panel still shows user_A's records but with a **🔒 locked** badge.
- The pending count for user_B is **0**.
- A warning banner reads: *"N pending record(s) from other user(s) on this
  device are safely isolated…"*

4. Click **Sync Pending Queue Now** (as user_B, with no pending records).

**Expected result:**
- Activity log: `✅ Nothing to sync for user_B`
- Server records table: **no user_A records were uploaded**.

5. Switch back to **user_A** and click Sync.

**Expected result:**
- user_A's records now sync correctly and appear in the server table.

---

## 5 · Manual API Testing (curl)

```bash
# POST a single record
curl -s -X POST http://127.0.0.1:8000/api/sync/ \
  -H "Content-Type: application/json" \
  -d '{
    "operation_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "farmer_1",
    "device_id": "dev-abc123",
    "payload": {"eggs_collected": 42, "notes": "Morning batch"},
    "client_created_at": "2026-11-26T09:00:00Z"
  }' | python -m json.tool

# POST the same operation_id again → should return "duplicate_ignored"
curl -s -X POST http://127.0.0.1:8000/api/sync/ \
  -H "Content-Type: application/json" \
  -d '{
    "operation_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "farmer_1",
    "device_id": "dev-abc123",
    "payload": {"eggs_collected": 42, "notes": "Morning batch"},
    "client_created_at": "2026-11-26T09:00:00Z"
  }' | python -m json.tool

# POST a batch
curl -s -X POST http://127.0.0.1:8000/api/sync/ \
  -H "Content-Type: application/json" \
  -d '[
    {"operation_id":"22222222-2222-4222-8222-222222222222","user_id":"farmer_2","device_id":"dev-xyz","payload":{"eggs_collected":5},"client_created_at":"1999-01-01T00:00:00Z"},
    {"operation_id":"33333333-3333-4333-8333-333333333333","user_id":"farmer_2","device_id":"dev-xyz","payload":{"eggs_collected":8},"client_created_at":"2099-12-31T23:59:59Z"}
  ]' | python -m json.tool

# GET all records
curl -s http://127.0.0.1:8000/api/records/ | python -m json.tool
```

---

## 6 · Resetting State

```bash
# Wipe the server database
cd backend && rm db.sqlite3 && python manage.py migrate

# Wipe the browser's IndexedDB
# DevTools → Application → Storage → IndexedDB → SmartPoultryPoC → Delete database
# Or:  DevTools → Console → indexedDB.deleteDatabase("SmartPoultryPoC")
```


---

## Task 1: Connect React Frontend to Django Synchronization Endpoint

### Files Changed
- `backend/apps/sync/serializers.py` *(created)*
- `backend/apps/sync/views.py` *(created)*
- `backend/apps/sync/urls.py` *(created)*
- `backend/config/urls.py` *(updated)*

### Brief Explanation of the Implementation
- **Backend Sync Endpoints:** Implemented `SyncView` (`POST /api/sync/`) and `RecordListView` (`GET /api/records/`) in `backend/apps/sync/views.py`, with request/response validation in `backend/apps/sync/serializers.py`. `SyncView` processes incoming operations idempotently using `SyncOperation.objects.get_or_create(operation_id=...)` and returns `"created"`, `"duplicate_ignored"`, or `"error"` per record.
- **URL Routing:** Wired `apps.sync.urls` under `/api/` in `backend/config/urls.py`.
- **Frontend-Backend Communication:** The React frontend (`frontend/src/App.jsx`) sends `POST /api/sync/` and `GET /api/records/` requests directly to the Django backend, displays success/failure logs in the UI, and preserves existing IndexedDB (Dexie.js) outbox behavior.

### Steps to Run and Test
1. **Start PostgreSQL** and ensure `smartpoultry_db` is available.
2. **Run the Django backend:**
   ```bash
   cd backend
   .venv/bin/python manage.py migrate
   .venv/bin/python manage.py runserver
   ```
3. **Run the React frontend** (in a second terminal):
   ```bash
   cd frontend
   npm run dev
   ```
4. **Test in the browser:** Open `http://localhost:5173`, add a record to the outbox, and click **Sync Pending Queue Now**. Verify that the record appears in the **Server DB** table and updates to `synced` in the **Local IndexedDB Outbox**.

### Remaining Issues / Blockers
- **Authentication:** `SyncView` and `RecordListView` currently use `AllowAny` permission with a `user_id` string from the PoC frontend; JWT authentication (`apps.users`) is not yet enforced on `/api/sync/` or `/api/records/`.
