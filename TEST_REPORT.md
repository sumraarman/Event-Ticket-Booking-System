# Test Execution Report — Event Ticket Booking System


**Database Engine:** PostgreSQL 16 (`postgres:16-alpine`, real database — no SQLite or in-memory DB)  
**Backend Stack:** Python 3.14.4 · Django 6.0.11 · Django REST Framework 3.18.3 · `pytest` 9.2.0 · `pytest-django` 4.14.0 · `pytest-cov` 7.1.0  
**Frontend Stack:** React 18.3.1 · TypeScript 5.7.2 · Vite 6.4.6 · Vitest 2.1.9 · React Testing Library 16.1.0  
---

## Summary

| Check | Command | Outcome | Details |
| :--- | :--- | :--- | :--- |
| Backend Unit & Integration Suite | `pytest --cov=apps --cov=config --cov-report=term-missing` | **PASS** | **35 passed** in 227.78s, **95% coverage** (`1073` statements) |
| Backend Linter | `ruff check .` | **PASS** | `All checks passed!` (`0` errors) |
| Django System Check | `python manage.py check` | **PASS** | `System check identified no issues (0 silenced).` |
| OpenAPI / Swagger Schema Validation | `python manage.py spectacular --file NUL --validate --fail-on-warn` | **PASS** | `0` warnings, `0` errors |
| Frontend Test Suite | `npm test` (`vitest run`) | **PASS** | **7 passed** (`App.test.tsx`, 11.25s test execution) |
| Frontend TypeScript Check | `npm run lint` (`tsc --noEmit`) | **PASS** | `0` type errors |
| Frontend Production Build | `npm run build` (`tsc -b && vite build`) | **PASS** | `1601` modules transformed, built cleanly (`dist/`) |
| Live Browser E2E Verification | Live Django + Vite + PostgreSQL | **PASS** | Verified login, booking, My Bookings, cancellation, Admin Dashboard, Swagger UI |

---

## 1. Backend Test Cases (`pytest` + `pytest-django` on PostgreSQL)

### Authentication & Permissions (`apps/accounts/tests/test_auth_api.py` — 10 tests)
- `test_register_valid_user_returns_201_and_hashes_password` — **PASSED**
- `test_register_without_username_auto_generates_unique_username` — **PASSED**
- `test_register_ignores_role_escalation_attempts` — **PASSED**
- `test_register_duplicate_email_fails_with_400` — **PASSED**
- `test_register_weak_password_or_invalid_email_fails_with_400` — **PASSED**
- `test_login_valid_user_returns_jwt_tokens_and_profile` — **PASSED**
- `test_login_admin_returns_is_admin_true` — **PASSED**
- `test_login_invalid_password_returns_401` — **PASSED**
- `test_login_missing_credentials_returns_400` — **PASSED**
- `test_me_requires_authentication_and_returns_profile_with_jwt` — **PASSED**

### Events, Search & Seat Management (`apps/events/tests/test_events_api.py` — 12 tests)
- `test_unauthenticated_requests_are_rejected_with_401` — **PASSED**
- `test_regular_user_cannot_create_update_delete_or_add_seats` — **PASSED**
- `test_admin_can_create_event_with_required_fields` — **PASSED**
- `test_duplicate_event_code_on_create_is_rejected` — **PASSED**
- `test_invalid_price_or_seats_on_create_is_rejected` — **PASSED**
- `test_list_events_returns_only_upcoming_events_sorted_soonest_first` — **PASSED**
- `test_admin_can_update_event_and_duplicate_code_on_update_is_rejected` — **PASSED**
- `test_admin_can_delete_event` — **PASSED**
- `test_admin_can_add_seats_and_invalid_seat_counts_are_rejected` — **PASSED**
- `test_search_by_name_venue_category` — **PASSED**
- `test_search_by_date_range_and_price_range` — **PASSED**
- `test_search_rejects_invalid_ranges` — **PASSED**

### OpenAPI & Demo Seeding (`apps/events/tests/test_schema_and_seed.py` — 2 tests)
- `test_openapi_schema_and_swagger_ui_are_accessible` — **PASSED**
- `test_seed_demo_data_command_is_idempotent` — **PASSED**

### Ticket Bookings, Cancellations & Concurrency (`apps/bookings/tests/test_bookings_api.py` — 11 tests)
- `test_booking_and_my_bookings_require_authentication` — **PASSED**
- `test_book_valid_tickets_reduces_seats_and_snapshots_price` — **PASSED**
- `test_invalid_ticket_counts_are_rejected_without_changing_seats` — **PASSED**
- `test_booking_more_than_available_seats_is_rejected_without_changing_seats` — **PASSED**
- `test_booking_past_event_is_rejected` — **PASSED**
- `test_my_bookings_returns_only_logged_in_users_bookings` — **PASSED**
- `test_owner_can_cancel_before_event_starts_and_restores_seats` — **PASSED**
- `test_non_owner_including_admin_cannot_cancel_another_users_booking` — **PASSED**
- `test_duplicate_cancellation_is_rejected_and_does_not_restore_seats_twice` — **PASSED**
- `test_cancellation_after_event_starts_is_rejected` — **PASSED**
- `test_concurrent_bookings_cannot_oversell_available_seats` (5 parallel threads against PostgreSQL `select_for_update()` for 5 remaining seats requesting 2 each -> 2 succeed, 3 rejected, `available_seats == 1`) — **PASSED**

### Backend Coverage Highlights
- **Total Statements:** `1073` (`59` missed) -> **95% total coverage**
- `apps/accounts/permissions.py`: `100%`
- `apps/accounts/views.py`: `100%`
- `apps/bookings/serializers.py`: `100%`
- `apps/bookings/views.py`: `100%`
- `apps/bookings/services.py`: `90%`
- `apps/events/filters.py`: `90%`
- `apps/events/views.py`: `93%`
- `config/fields.py`: `100%`
- `config/settings.py`: `100%`

---

## 2. Frontend Test Cases (`Vitest` + `React Testing Library`)

`src/test/App.test.tsx` — **7 / 7 passed**:
1. `allows user login, displays upcoming event cards, and disables Book for sold-out or started events` — **PASSED**
2. `validates registration form and registers a new user` — **PASSED**
3. `supports event search filters, ticket quantity booking, and booking confirmation` — **PASSED**
4. `displays My Bookings and lets owner cancel only eligible bookings` — **PASSED**
5. `blocks regular users from Admin Dashboard and handles invalid login errors` — **PASSED**
6. `supports Event Details page and Admin update flow` — **PASSED**
7. `provides Admin Dashboard to create events, add seats, and delete events` — **PASSED**

---

## 3. TDD Verification Notes (Red-Green-Refactor)

Every backend feature module (`accounts`, `events`, `bookings`) and the frontend SPA followed **Red → Green → Refactor**:
1. **Red:** Failing test suites committed first (`9d59ac9`, `3c088f7`, `fea0ab0`, `5bddfe0`) after verifying expected failures against PostgreSQL / Vitest.
2. **Green:** Minimal, clean implementations committed (`ee75773`, `052a4cb`, `f9e1747`, `0e0fe0a`) with passing suites.
3. **Refactor:** Deduplicated shared UTC date/time serialization mixin (`812baf3`) and resolved OpenAPI schema hints (`c06738a`), then re-ran full test suites.
