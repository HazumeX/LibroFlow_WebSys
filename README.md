# LIBRO FLOW WebSys (`LibroFlow_WebSys`)

An enhanced, full-featured Django Library Management System built on the **LIBRO FLOW** Forest Emerald & Soft Mint visual design.

> *"Find. Lend. Organize. Watch. — Everything your library needs, all in one FLOW."*

## Key Improvements Over Original LibroFlow

- **Unified Design System & Template Inheritance**: Single DRY `base.html` shell + responsive collapsible sidebar + toast notifications + interactive modals (zero copy-pasted sidebars or mismatched CSS files).
- **Fixed & Elevated Login Page**: Restored the signature Forest Emerald split-card login design with password visibility toggle, Remember Me, Forgot Password modal, live catalog counters, and 1-click demo login autofill.
- **Public OPAC Book Catalog (`/catalog/`)**: Students and guests can search book availability and shelf locations without logging in.
- **Live Analytics Dashboard**: Real-time KPI cards, 7-day Borrows vs. Returns chart, Collection-by-Category breakdown, Overdue & Due Soon Watchlist with inline Return/Renew actions, and an Audit Activity Feed.
- **Complete Books Management**: ISBN, publisher, publication year, shelf location, optional cover image upload, custom spine colors, category & availability filtering, sorting, pagination, Book Detail view with loan history, and CSV export.
- **Complete Members Management**: Full CRUD (Add, Profile, Edit, Suspend/Activate, Delete), member roles (`Student`, `Faculty`, `Staff`, `Guest`), department tracking, unpaid fines & active loan monitoring, and CSV export.
- **Full Circulation Desk (`/borrow/` & `/returns/`)**:
  - Atomic copy tracking (`available_copies` auto-decrements on borrow and restores on return).
  - Automatic business-rule enforcement (max books per member, suspended member check, overdue borrowing policy, duplicate loan check).
  - Automatic overdue fine calculation (`days_overdue × daily_fine_rate`), return condition inspection (`Good`, `Fair`, `Damaged`, `Lost`), one-click loan renewals, fine settlement, and **Printable Circulation Slips** (`/loans/<id>/receipt/`).
- **Categories & Shelves Manager (`/categories/`)** and **System Settings (`/settings/`)**: Configurable loan periods, renewal days, daily fine rate, currency symbol, librarian profile update, and in-app password change.

## Quick Start in VS Code

1. Open `LibroFlow_WebSys` folder in VS Code.
2. Run migrations and seed demo data (already initialized if running locally):
   ```powershell
   python manage.py makemigrations
   python manage.py migrate
   python manage.py seed_libroflow
   ```
3. Press **F5** in VS Code (uses `.vscode/launch.json`) or run:
   ```powershell
   python manage.py runserver
   ```
4. Visit `http://127.0.0.1:8000/`

## Demo Credentials

| Role | School ID / Username | Password |
| :--- | :--- | :--- |
| Librarian | `LIB-2026-001` | `libroflow123` |
| Administrator | `admin` | `admin123` |
