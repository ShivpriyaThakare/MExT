# MExT

> **Track every rupee.**

MExT is a full-stack personal expense and budget tracking web application built with Python, Flask, SQLite, Bootstrap 5, and Chart.js.

## The Problem It Solves
Students and young professionals often lose track of daily small purchases across food, travel, bills, and subscriptions until the end of the month. MExT provides a simple, private workspace to log daily expenses, search past spending, set monthly budgets with automatic threshold alerts, and visualize spending patterns over time.

## Features
- **User Authentication:** Secure registration, login, and logout using salted password hashes (`werkzeug.security`) and signed Flask sessions.
- **Expense Management (CRUD):** Add, view, edit, and delete expenses with server-side validation and strict per-user data isolation.
- **Custom Categories:** Built-in default categories (`Food`, `Travel`, `Rent`, `Shopping`, `Bills`, `Health`, `Other`) plus private user-created categories.
- **Database Filtering, Search & Pagination:** Filter by month, year, and category, search notes, sort by date or amount, and paginate (10 per page) via SQLAlchemy queries.
- **Monthly Budgets & Alerts:** Set one budget per month/year with a live progress bar, yellow warning at `80%`, red alert at `100%+`, and instant alerts when adding an expense that crosses a limit.
- **Analytics Dashboard:** Summary cards, category doughnut chart, and 6-month spending bar chart powered by Chart.js and Flask JSON endpoints (`GROUP BY`).
- **CSV Export & Security:** Download filtered expenses as CSV, CSRF protection on all `POST` forms (`Flask-WTF`), `.env` secret key management, and custom `404`/`500` pages.

## Tech Stack
- **Backend:** Python, Flask, Flask-SQLAlchemy, Flask-WTF, python-dotenv
- **Database:** SQLite
- **Frontend:** HTML5, Jinja2, Bootstrap 5 (CDN), Chart.js (CDN), Vanilla JavaScript

## Folder Structure
```text
MExT/
├── README.md
└── expense-tracker/
    ├── app.py                  # Flask routes, validation, CSV export, chart APIs
    ├── models.py               # SQLAlchemy models (User, Category, Expense, Budget)
    ├── seed_demo.py            # Script to populate a demo account and sample expenses
    ├── requirements.txt        # Python dependencies
    ├── .env.example            # Example environment config (copy to .env)
    ├── .gitignore              # Excludes venv/, .env, instance/, and *.db
    ├── static/
    │   ├── css/
    │   └── js/
    │       └── dashboard.js    # Fetches JSON chart APIs and renders Chart.js charts
    └── templates/
        ├── base.html           # Shared responsive layout, navbar, flash messages
        ├── index.html          # Welcome home page
        ├── register.html       # Registration form
        ├── login.html          # Login form
        ├── dashboard.html      # Summary cards, budget card, and charts
        ├── expenses.html       # Filter/search/sort bar, table, pagination, CSV export
        ├── expense_form.html   # Shared add/edit expense form
        ├── categories.html     # Custom & default categories management
        ├── budget.html         # Set/update monthly budget
        ├── _budget_card.html   # Reusable monthly budget progress card
        ├── 404.html            # Custom 404 Not Found page
        └── 500.html            # Custom 500 Internal Server Error page
```

## Setup and Run Steps (Windows)
1. **Open PowerShell in the `expense-tracker` folder:**
   ```powershell
   cd expense-tracker
   ```
2. **Create and activate a virtual environment:**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```
3. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
4. **Configure your secret key:**
   ```powershell
   copy .env.example .env
   ```
   Open `.env` and replace `SECRET_KEY` with a random string (for example, generated via `python -c "import secrets; print(secrets.token_hex(32))"`).
5. **(Optional) Seed demo data:**
   ```powershell
   python seed_demo.py
   ```
   Demo login: `demo@mext.app` / `demo1234`
6. **Run the application:**
   ```powershell
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

## Database Schema Summary
- **`users`**: `id` (PK), `name`, `email` (unique), `password_hash`
- **`categories`**: `id` (PK), `name`, `user_id` (FK -> `users.id`, nullable for shared default categories)
- **`expenses`**: `id` (PK), `amount`, `date`, `note`, `user_id` (FK -> `users.id`), `category_id` (FK -> `categories.id`)
- **`budgets`**: `id` (PK), `user_id` (FK -> `users.id`), `month`, `year`, `amount` (unique constraint on `user_id`, `month`, `year`)

## Screenshots
> Replace these placeholders with actual screenshots of your running app before adding to your CV.

1. **Dashboard Overview (Summary Cards & Charts)**
   `![MExT Dashboard](screenshots/dashboard.png)`
2. **Expenses List (Filters, Search & CSV Export)**
   `![MExT Expenses List](screenshots/expenses.png)`
3. **Monthly Budget & Threshold Alerts**
   `![MExT Budget Alerts](screenshots/budget.png)`
4. **Mobile Responsive View**
   `![MExT Mobile View](screenshots/mobile.png)`
