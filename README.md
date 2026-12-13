# EventPass — Event Ticket Booking System

A full-stack **Event Ticket Booking System** built with **Django, Django REST Framework, PostgreSQL, JWT authentication, React, TypeScript, Tailwind CSS, and Vite**, developed using **Test-Driven Development (Red-Green-Refactor)**.

---

## Table of Contents

1. [Project Overview & Features](#project-overview--features)
2. [Architecture](#architecture)
3. [API Endpoints & Swagger Docs](#api-endpoints--swagger-docs)
4. [Business Rules & Concurrency Safety](#business-rules--concurrency-safety)
5. [Local Setup Instructions](#local-setup-instructions)
6. [Running Tests & Linters](#running-tests--linters)
7. [Screenshots](#screenshots)
8. [My AI Usage](#my-ai-usage)
9. [Prompts & Submission Checklist](#prompts--submission-checklist)

---

## Project Overview & Features

EventPass allows regular users to discover upcoming events, search and filter by multiple criteria, book whole-number ticket quantities with real-time seat protection, and cancel eligible bookings before an event begins. Administrators manage the event catalog and seat inventory through a role-protected Admin Dashboard.

### Core Capabilities
- **Authentication & RBAC:** Email-based registration (`POST /api/auth/register`) and JWT login (`POST /api/auth/login`) using `djangorestframework-simplejwt`. Public registration always creates a regular `user` account; admin endpoints enforce `IsAdminRole`.
- **Event Catalog & Search:** View upcoming events chronologically (`GET /api/events`), search by keyword (`q`), `name`, `venue`, `category`, date range (`start_date` / `end_date`), and price range (`min_price` / `max_price`).
- **Admin Event Management:** Create, update, delete events, and add seats (`POST /api/events/:id/add-seats`) with unique `event_code` enforcement.
- **Transactional Ticket Booking:** Book 1 or more whole tickets (`POST /api/events/:id/book`), snapshot the ticket price at booking time, compute total price, and prevent overselling via PostgreSQL row locks (`select_for_update()`).
- **My Bookings & Cancellations:** View personal booking history (`GET /api/bookings/me`) and cancel confirmed bookings before the event starts (`POST /api/bookings/:id/cancel`), returning seats atomically.
- **Modern Responsive SPA:** Built with React 18, TypeScript, Tailwind CSS, and Vite, including loading indicators, validation alerts, disabled states for sold-out/started events, booking confirmation, and an Admin Dashboard.

---

## Architecture

The backend follows a clean, layered separation of concerns:

```text
React + TypeScript SPA (Vite + Tailwind CSS)
        │  JSON + Authorization: Bearer <JWT>
        ▼
Django REST Framework Views (HTTP & Permissions)
        │
        ├── Serializers (Schema & Input Validation)
        ├── Services (transaction.atomic + select_for_update business rules)
        ├── Filters (Search & range validation)
        └── Models (ORM + Indexes + CheckConstraints)
        │
        ▼
PostgreSQL 16 Database
```

### Folder Structure

```text
event-ticket-booking-system/
├── .env.example                 # Environment variables template
├── docker-compose.yml           # PostgreSQL 16 local container setup
├── README.md
├── TEST_REPORT.md               # Actual test execution & coverage report
├── prompts/                     # Unedited AI chat history logs (.jsonl)
├── screenshots/                 # Screenshots of the running application
├── backend/
│   ├── manage.py
│   ├── pytest.ini
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── config/                  # Settings, URLs, custom exceptions, strict fields
│   └── apps/
│       ├── accounts/            # Custom User model, JWT auth, IsAdminRole, seed command
│       ├── events/              # Event model, CRUD, search filters, add-seats
│       └── bookings/            # Booking model, atomic booking & cancellation
└── frontend/
    ├── package.json
    ├── vite.config.ts
    ├── vitest.config.ts
    └── src/
        ├── api/                 # Typed fetch client + auth/events/bookings modules
        ├── components/          # Navbar, EventCard, SearchFilterBar, Modals
        ├── context/             # AuthContext (JWT persistence & session restore)
        ├── pages/               # Home, EventDetail, MyBookings, Login, Register, AdminDashboard
        ├── types/               # TypeScript interfaces
        └── test/                # Vitest + React Testing Library specs
```

---

## API Endpoints & Swagger Docs

Interactive OpenAPI documentation is available when the backend is running:
- **Swagger UI:** `http://127.0.0.1:8000/api/docs/`
- **ReDoc:** `http://127.0.0.1:8000/api/redoc/`
- **OpenAPI JSON/YAML Schema:** `http://127.0.0.1:8000/api/schema/`

| Method | Endpoint | Access | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Public | Register a regular user account |
| `POST` | `/api/auth/login` | Public | Authenticate and receive JWT `access` / `refresh` tokens |
| `GET` | `/api/auth/me` | Authenticated | Fetch logged-in user profile |
| `POST` | `/api/events` | Admin only | Create a new event (unique `event_code`) |
| `GET` | `/api/events` | Authenticated | List upcoming events (`?include_past=true` for admins) |
| `GET` | `/api/events/search` | Authenticated | Search by `q`, `name`, `venue`, `category`, `start_date`, `end_date`, `min_price`, `max_price` |
| `GET` | `/api/events/:id` | Authenticated | Retrieve single event details |
| `PUT` | `/api/events/:id` | Admin only | Update event details (validates `event_code` uniqueness) |
| `DELETE` | `/api/events/:id` | Admin only | Delete an event |
| `POST` | `/api/events/:id/add-seats` | Admin only | Add seats (`{ "seats": 50 }`) atomically |
| `POST` | `/api/events/:id/book` | Authenticated | Book whole-number tickets (`{ "tickets": 2 }`) |
| `GET` | `/api/bookings/me` | Authenticated | List bookings belonging to the current user |
| `POST` | `/api/bookings/:id/cancel` | Booking Owner | Cancel a booking before event start and restore seats |

---

## Business Rules & Concurrency Safety

- **Unique Event Code:** Enforced at both the DRF serializer layer (`event_code__iexact`) and the PostgreSQL `UNIQUE` index.
- **Whole-Number Ticket Validation:** A custom `StrictIntegerField` rejects `0`, negative numbers, floats (e.g. `1.5`), booleans (`true`), and strings without mutating `available_seats`.
- **No Past Event Bookings:** Rejects bookings when `event_datetime <= timezone.now()`.
- **Price Snapshot:** Each `Booking` stores `ticket_price_at_booking` and `total_price` at purchase time, preserving historical accuracy even if the event's ticket price is updated later.
- **Owner-Only Pre-Start Cancellation:** Only `booking.user_id == request.user.id` may cancel, only while `status == "confirmed"` and before `event_datetime`. Duplicate cancellations are rejected (`400`) so seats are never restored twice.
- **PostgreSQL Row-Level Locking:** Both `book_tickets` and `cancel_booking` run inside `transaction.atomic()` and lock the `Event` (and `Booking`) row via `.select_for_update()` to eliminate race conditions and overselling.

---

## Local Setup Instructions

### Prerequisites
- **Python 3.12+** (tested on Python 3.14.4)
- **Node.js 20+ & npm** (tested on Node.js v26.15.0 / npm 11.21.3)
- **PostgreSQL 16** (either local PostgreSQL service or Docker Desktop using `docker-compose.yml`)

### 1. Configure Environment Variables
Copy `.env.example` to `.env` at the repository root and set your PostgreSQL password and Django secret key:

```bash
cp .env.example .env
```

*(Never commit `.env` with real credentials to version control.)*

### 2. Start PostgreSQL
Using Docker Compose:
```bash
docker compose up -d --wait
```
*(Or create the `event_booking_db` database on your local PostgreSQL instance matching `.env`.)*

### 3. Backend Setup (Django + PostgreSQL)

```bash
cd backend
python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS/Linux:
# source venv/bin/activate

pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo_data
python manage.py runserver 127.0.0.1:8000
```

**Seeded Demo Accounts** (created by `seed_demo_data`):
- **Admin:** `admin@eventpass.dev` / `AdminPass123!`
- **Regular User:** `alex@eventpass.dev` / `UserPass123!`

### 4. Frontend Setup (React + Vite)

Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open **`http://127.0.0.1:5173`** in your browser. Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.

---

## Running Tests & Linters

### Backend (`pytest` + `pytest-django` + `ruff`)
*Make sure PostgreSQL is running first — the test suite creates and tests against a real PostgreSQL test database.*

```bash
cd backend
.\venv\Scripts\pytest.exe --cov=apps --cov=config --cov-report=term-missing
.\venv\Scripts\ruff.exe check .
.\venv\Scripts\python.exe manage.py spectacular --file NUL --validate --fail-on-warn
```

### Frontend (`Vitest` + `React Testing Library` + `TypeScript`)

```bash
cd frontend
npm test
npm run lint
npm run build
```

See [TEST_REPORT.md](./TEST_REPORT.md) for the full test execution summary and coverage breakdown.

---

## Screenshots

### 1. Upcoming Events Dashboard (Search, Filters & Sold-Out Disabled State)
![Upcoming Events Dashboard](./screenshots/01-upcoming-events-dashboard.png)

### 2. My Bookings & Cancellation View
![My Bookings Page](./screenshots/02-my-bookings.png)

### 3. Admin Dashboard (Event CRUD & Seat Management)
![Admin Dashboard](./screenshots/03-admin-dashboard.png)

### 4. Swagger / OpenAPI Interactive Documentation
![Swagger API Documentation](./screenshots/04-swagger-api-docs.png)

---

## My AI Usage

### Which AI Tools I Used
- **Google Antigravity (Gemini):** Used as a pair-programming senior engineer, architect, and TDD mentor throughout the entire build.

### How I Used AI
1. **Requirements Analysis & Architecture (Phase 1):** Read and broke down all four pages of the Incubyte assessment PDF into a concrete checklist, relational PostgreSQL schema (`User`, `Event`, `Booking`), and clean layered backend architecture (`views` → `serializers` → `services` → `models`).
2. **Project Scaffolding & Configuration (Phase 2):** Configured Django REST Framework, `SimpleJWT`, `drf-spectacular`, `APPEND_SLASH = False`, PostgreSQL Docker Compose, and the React + TypeScript + Tailwind CSS + Vite + Vitest frontend setup.
3. **Strict Test-Driven Development (Phase 3 & 4):** Followed Red-Green-Refactor commits for every module — writing failing tests first for Authentication, Events CRUD/Search/Add-Seats, Ticket Booking/Cancellation, multi-threaded PostgreSQL concurrency locking, and React Testing Library SPA flows before implementing production code.
4. **Debugging, QA & Documentation (Phase 5–7):** Used AI assistance to diagnose edge cases (such as DRF coercing booleans like `true` to integer `1`, Node v26 `localStorage` test behavior, OpenAPI schema warnings in `drf-spectacular`, and a duplicate `+` icon/label on the Admin button caught during live browser screenshot inspection).

### Reflection & What I Learned
- **Why `select_for_update()` + `transaction.atomic()` matter:** Without locking the `Event` row inside a PostgreSQL transaction, simultaneous requests for the last remaining seats can read stale seat counts and oversell. Writing an actual multi-threaded test against PostgreSQL made this concrete.
- **Why URL trailing slashes matter in Django:** Keeping `APPEND_SLASH = False` and explicit route definitions prevents `POST`/`PUT`/`DELETE` failures on endpoints without trailing slashes.
- **Why price snapshots belong on Bookings:** Storing `ticket_price_at_booking` ensures past bookings remain accurate if an admin changes an event's ticket price later.
- **How TDD accelerates confidence:** Writing edge-case tests first (duplicate event codes, fractional/boolean ticket counts, non-owner cancellation attempts, expired events) caught subtle validation bugs early and kept refactoring safe.

---

## Prompts & Submission Checklist

- **AI Chat History:** The complete, unedited session transcript is preserved in the [`prompts/`](./prompts/) directory (`.jsonl` format).
- **Repository Hygiene:** `.env` and secrets are excluded via `.gitignore`; only `.env.example` is tracked.
- **Submission Bundle (optional):**
  ```bash
  git bundle create <your-full-name>.bundle --all
  git bundle verify <your-full-name>.bundle
  ```
