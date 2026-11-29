import calendar
import csv
import io
import math
import os
from datetime import date, datetime
from functools import wraps

from dotenv import load_dotenv
from flask import (
    Flask,
    Response,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf.csrf import CSRFError, CSRFProtect
from sqlalchemy import extract, func, or_
from werkzeug.security import check_password_hash, generate_password_hash

from models import Budget, Category, Expense, User, db

# Load environment variables from .env in the project folder (ignored by git)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# Create the Flask application instance with a fixed instance_path inside expense-tracker/
app = Flask(__name__, instance_path=os.path.join(BASE_DIR, "instance"))

# Read secret key from environment variable so no secret is stored in source code
secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    raise RuntimeError("SECRET_KEY is not set. Add it to your .env file.")
app.config["SECRET_KEY"] = secret_key

# Configure SQLite database (saved inside the instance/ folder automatically)
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///expense_tracker.db"

# Connect SQLAlchemy and CSRF protection to this Flask app
db.init_app(app)
csrf = CSRFProtect(app)

# Default categories created on first run
DEFAULT_CATEGORIES = ["Food", "Travel", "Rent", "Shopping", "Bills", "Health", "Other"]


def init_db():
    """Create all tables and seed default categories if they do not exist."""
    with app.app_context():
        db.create_all()
        for name in DEFAULT_CATEGORIES:
            exists = Category.query.filter_by(name=name, user_id=None).first()
            if not exists:
                db.session.add(Category(name=name, user_id=None))
        db.session.commit()


# Initialize the database on startup
init_db()


def login_required(view):
    """Decorator that restricts a route to logged-in users."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


# Define the home route
@app.route("/")
def home():
    """Render the welcome page."""
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new user account."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Server-side validation
        if not name or not email or not password:
            flash("All fields are required.", "danger")
            return render_template("register.html", form_data={"name": name, "email": email})

        if len(name) > 100:
            flash("Name must be 100 characters or fewer.", "danger")
            return render_template("register.html", form_data={"name": name, "email": email})

        if "@" not in email or "." not in email.split("@")[-1] or len(email) > 120:
            flash("Please enter a valid email address.", "danger")
            return render_template("register.html", form_data={"name": name, "email": email})

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data={"name": name, "email": email})

        # Check if the email is already registered
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash("An account with that email already exists.", "danger")
            return render_template("register.html", form_data={"name": name, "email": email})

        # Hash the password before saving to the database
        new_user = User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
        )
        db.session.add(new_user)
        db.session.commit()

        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form_data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log an existing user in."""
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html", form_data={"email": email})

        user = User.query.filter_by(email=email).first()

        # Verify both that the user exists and that the password matches the stored hash
        if user is None or not check_password_hash(user.password_hash, password):
            flash("Invalid email or password.", "danger")
            return render_template("login.html", form_data={"email": email})

        # Store user id in the signed session cookie
        session.clear()
        session["user_id"] = user.id

        flash("Logged in successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("login.html", form_data={})


@app.route("/logout")
def logout():
    """Log the current user out by clearing the session."""
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


def get_month_year_choices(today):
    """Return dropdown lists for months (1-12) and recent years."""
    months = [(i, calendar.month_name[i]) for i in range(1, 13)]
    years = list(range(today.year + 1, today.year - 6, -1))
    return months, years


def get_category_spending(user_id, month, year):
    """Return (category_name, total_spent) rows grouped by category for a month."""
    return (
        db.session.query(
            Category.name,
            func.sum(Expense.amount).label("total"),
        )
        .join(Expense, Expense.category_id == Category.id)
        .filter(
            Expense.user_id == user_id,
            extract("month", Expense.date) == month,
            extract("year", Expense.date) == year,
        )
        .group_by(Category.id, Category.name)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )


def parse_selected_month_year(today):
    """Read and validate optional month/year query params, defaulting to today."""
    try:
        month = int(request.args.get("month", today.month))
        if not (1 <= month <= 12):
            month = today.month
    except ValueError:
        month = today.month

    try:
        year = int(request.args.get("year", today.year))
        if not (2000 <= year <= 2100):
            year = today.year
    except ValueError:
        year = today.year

    return month, year


@app.route("/dashboard")
@login_required
def dashboard():
    """Protected dashboard page with summary cards, budget bar, and charts."""
    user = db.session.get(User, session["user_id"])
    if user is None:
        session.clear()
        return redirect(url_for("login"))

    today = date.today()
    selected_month, selected_year = parse_selected_month_year(today)
    months, years = get_month_year_choices(today)

    budget_summary = get_budget_summary(user.id, selected_month, selected_year)

    expense_count = (
        db.session.query(func.count(Expense.id))
        .filter(
            Expense.user_id == user.id,
            extract("month", Expense.date) == selected_month,
            extract("year", Expense.date) == selected_year,
        )
        .scalar()
    )

    category_rows = get_category_spending(user.id, selected_month, selected_year)
    top_category = category_rows[0] if category_rows else None

    return render_template(
        "dashboard.html",
        name=user.name,
        budget_summary=budget_summary,
        expense_count=expense_count,
        top_category_name=top_category[0] if top_category else None,
        top_category_amount=round(float(top_category[1]), 2) if top_category else 0.0,
        months=months,
        years=years,
        selected_month=selected_month,
        selected_year=selected_year,
    )


@app.route("/api/charts/category-spending")
@login_required
def api_category_spending():
    """Return JSON totals grouped by category for the selected month/year."""
    today = date.today()
    month, year = parse_selected_month_year(today)
    rows = get_category_spending(session["user_id"], month, year)

    return jsonify(
        {
            "labels": [row[0] for row in rows],
            "values": [round(float(row[1]), 2) for row in rows],
        }
    )


@app.route("/api/charts/monthly-spending")
@login_required
def api_monthly_spending():
    """Return JSON totals for the last 6 months grouped by year and month."""
    user_id = session["user_id"]
    today = date.today()
    anchor_month, anchor_year = parse_selected_month_year(today)

    # Build the 6-month window ending at (anchor_year, anchor_month)
    last_6_months = []
    y, m = anchor_year, anchor_month
    for _ in range(6):
        last_6_months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    last_6_months.reverse()

    start_date = date(last_6_months[0][0], last_6_months[0][1], 1)
    end_year, end_month = last_6_months[-1]
    end_date = date(end_year, end_month, calendar.monthrange(end_year, end_month)[1])

    rows = (
        db.session.query(
            extract("year", Expense.date).label("yr"),
            extract("month", Expense.date).label("mo"),
            func.sum(Expense.amount).label("total"),
        )
        .filter(
            Expense.user_id == user_id,
            Expense.date >= start_date,
            Expense.date <= end_date,
        )
        .group_by(
            extract("year", Expense.date),
            extract("month", Expense.date),
        )
        .all()
    )

    totals_by_month = {
        (int(row.yr), int(row.mo)): round(float(row.total), 2) for row in rows
    }

    return jsonify(
        {
            "labels": [f"{calendar.month_abbr[mo]} {yr}" for yr, mo in last_6_months],
            "values": [totals_by_month.get((yr, mo), 0.0) for yr, mo in last_6_months],
        }
    )


def get_budget_summary(user_id, month, year):
    """Calculate total spent vs budget for a given user, month, and year."""
    total_spent = (
        db.session.query(func.coalesce(func.sum(Expense.amount), 0.0))
        .filter(
            Expense.user_id == user_id,
            extract("month", Expense.date) == month,
            extract("year", Expense.date) == year,
        )
        .scalar()
    )
    total_spent = round(float(total_spent), 2)

    budget = Budget.query.filter_by(user_id=user_id, month=month, year=year).first()
    month_name = calendar.month_name[month]

    # Handle the case where the user has not set a budget for this month yet
    if budget is None:
        return {
            "month": month,
            "year": year,
            "month_name": month_name,
            "total_spent": total_spent,
            "budget_amount": None,
            "remaining": None,
            "percent": 0,
            "progress_width": 0,
            "status": None,
            "bar_class": "bg-secondary",
        }

    budget_amount = round(float(budget.amount), 2)
    remaining = round(budget_amount - total_spent, 2)
    percent = round((total_spent / budget_amount) * 100, 1) if budget_amount > 0 else 0
    progress_width = min(percent, 100)

    if percent >= 100:
        status = "danger"
        bar_class = "bg-danger"
    elif percent >= 80:
        status = "warning"
        bar_class = "bg-warning text-dark"
    else:
        status = "ok"
        bar_class = "bg-success"

    return {
        "month": month,
        "year": year,
        "month_name": month_name,
        "total_spent": total_spent,
        "budget_amount": budget_amount,
        "remaining": remaining,
        "percent": percent,
        "progress_width": progress_width,
        "status": status,
        "bar_class": bar_class,
    }


def get_user_categories(user_id):
    """Return default categories (user_id is None) plus any created by this user."""
    return (
        Category.query.filter(or_(Category.user_id.is_(None), Category.user_id == user_id))
        .order_by(Category.name.asc())
        .all()
    )


def validate_expense_form(form_data, user_id):
    """Validate expense form inputs and return (cleaned_data, error_message)."""
    amount_raw = form_data.get("amount", "").strip()
    date_raw = form_data.get("date", "").strip()
    category_raw = form_data.get("category_id", "").strip()
    note = form_data.get("note", "").strip()

    # Validate amount is a positive finite number
    try:
        amount = float(amount_raw)
        if not math.isfinite(amount) or amount <= 0:
            return None, "Amount must be greater than 0."
    except ValueError:
        return None, "Please enter a valid number for amount."

    # Validate date is provided and formatted as YYYY-MM-DD
    if not date_raw:
        return None, "Date is required."
    try:
        expense_date = datetime.strptime(date_raw, "%Y-%m-%d").date()
    except ValueError:
        return None, "Please enter a valid date."

    # Validate category exists and is accessible to this user
    try:
        category_id = int(category_raw)
    except ValueError:
        return None, "Please select a valid category."

    category = Category.query.filter(
        Category.id == category_id,
        or_(Category.user_id.is_(None), Category.user_id == user_id),
    ).first()
    if category is None:
        return None, "Selected category is not valid."

    if len(note) > 200:
        return None, "Note must be 200 characters or fewer."

    return {
        "amount": round(amount, 2),
        "date": expense_date,
        "category_id": category.id,
        "note": note,
    }, None


# Mapping of allowed sort keys to SQLAlchemy ORDER BY expressions
SORT_OPTIONS = {
    "date_desc": (Expense.date.desc(), Expense.id.desc()),
    "date_asc": (Expense.date.asc(), Expense.id.asc()),
    "amount_desc": (Expense.amount.desc(), Expense.id.desc()),
    "amount_asc": (Expense.amount.asc(), Expense.id.asc()),
}


def build_filtered_expenses_query(user_id, args, today):
    """Build filtered and sorted Expense query from URL args (shared by list & CSV export)."""
    month_param = args.get("month", str(today.month))
    year_param = args.get("year", str(today.year))
    category_param = args.get("category_id", "all")
    search = args.get("search", "").strip()
    sort = args.get("sort", "date_desc")
    if sort not in SORT_OPTIONS:
        sort = "date_desc"

    query = Expense.query.filter(Expense.user_id == user_id)

    if month_param != "all":
        try:
            month_val = int(month_param)
            if 1 <= month_val <= 12:
                query = query.filter(extract("month", Expense.date) == month_val)
            else:
                month_param = "all"
        except ValueError:
            month_param = "all"

    if year_param != "all":
        try:
            year_val = int(year_param)
            if 2000 <= year_val <= 2100:
                query = query.filter(extract("year", Expense.date) == year_val)
            else:
                year_param = "all"
        except ValueError:
            year_param = "all"

    if category_param != "all":
        try:
            category_val = int(category_param)
            query = query.filter(Expense.category_id == category_val)
        except ValueError:
            category_param = "all"

    if search:
        query = query.filter(Expense.note.ilike(f"%{search}%"))

    query = query.order_by(*SORT_OPTIONS[sort])

    filters = {
        "month": month_param,
        "year": year_param,
        "category_id": category_param,
        "search": search,
        "sort": sort,
    }
    return query, filters


@app.route("/expenses")
@login_required
def expenses():
    """List, filter, search, sort, and paginate expenses in the database."""
    user_id = session["user_id"]
    today = date.today()
    page = max(1, request.args.get("page", 1, type=int))

    query, filters = build_filtered_expenses_query(user_id, request.args, today)

    # Paginate to 10 expenses per page using SQL LIMIT / OFFSET
    pagination = query.paginate(page=page, per_page=10, error_out=False)

    categories = get_user_categories(user_id)
    months, years = get_month_year_choices(today)

    # Show budget summary for the selected month/year (or current month if "all" is selected)
    summary_month = int(filters["month"]) if filters["month"] != "all" else today.month
    summary_year = int(filters["year"]) if filters["year"] != "all" else today.year
    budget_summary = get_budget_summary(user_id, summary_month, summary_year)

    return render_template(
        "expenses.html",
        expenses=pagination.items,
        pagination=pagination,
        categories=categories,
        months=months,
        years=years,
        selected_month=filters["month"],
        selected_year=filters["year"],
        selected_category=filters["category_id"],
        search=filters["search"],
        sort=filters["sort"],
        budget_summary=budget_summary,
    )


@app.route("/expenses/export")
@login_required
def export_expenses():
    """Download the currently filtered expenses as a CSV file."""
    today = date.today()
    query, _ = build_filtered_expenses_query(session["user_id"], request.args, today)
    rows = query.all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["date", "category", "amount", "note"])
    for exp in rows:
        writer.writerow([
            exp.date.isoformat(),
            exp.category.name,
            f"{exp.amount:.2f}",
            exp.note or "",
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=mext_expenses.csv"},
    )


@app.route("/budget", methods=["GET", "POST"])
@login_required
def budget():
    """Set or update a monthly budget (strictly one budget per user per month/year)."""
    user_id = session["user_id"]
    today = date.today()
    months, years = get_month_year_choices(today)

    if request.method == "POST":
        try:
            month_val = int(request.form.get("month", ""))
            year_val = int(request.form.get("year", ""))
            amount_val = float(request.form.get("amount", ""))
        except ValueError:
            flash("Please enter valid numbers for month, year, and amount.", "danger")
            return redirect(url_for("budget"))

        if not (1 <= month_val <= 12) or not (2000 <= year_val <= 2100):
            flash("Please select a valid month and year.", "danger")
            return redirect(url_for("budget"))

        if not math.isfinite(amount_val) or amount_val <= 0:
            flash("Budget amount must be greater than 0.", "danger")
            return redirect(url_for("budget"))

        amount_val = round(amount_val, 2)

        # Enforce one budget per user per month/year by updating if it already exists
        existing = Budget.query.filter_by(
            user_id=user_id, month=month_val, year=year_val
        ).first()

        if existing:
            existing.amount = amount_val
            flash(
                f"Budget updated for {calendar.month_name[month_val]} {year_val}!",
                "success",
            )
        else:
            db.session.add(
                Budget(user_id=user_id, month=month_val, year=year_val, amount=amount_val)
            )
            flash(
                f"Budget set for {calendar.month_name[month_val]} {year_val}!",
                "success",
            )

        db.session.commit()
        return redirect(url_for("budget"))

    user_budgets = (
        Budget.query.filter_by(user_id=user_id)
        .order_by(Budget.year.desc(), Budget.month.desc())
        .all()
    )
    month_names = {i: calendar.month_name[i] for i in range(1, 13)}

    return render_template(
        "budget.html",
        months=months,
        years=years,
        current_month=today.month,
        current_year=today.year,
        budgets=user_budgets,
        month_names=month_names,
    )


@app.route("/categories", methods=["GET", "POST"])
@login_required
def categories():
    """View default/custom categories and allow the user to add custom ones."""
    user_id = session["user_id"]

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            flash("Category name is required.", "danger")
            return redirect(url_for("categories"))
        if len(name) > 50:
            flash("Category name must be 50 characters or fewer.", "danger")
            return redirect(url_for("categories"))

        # Check for duplicate among default categories or this user's custom categories
        duplicate = Category.query.filter(
            db.func.lower(Category.name) == name.lower(),
            or_(Category.user_id.is_(None), Category.user_id == user_id),
        ).first()
        if duplicate:
            flash("That category already exists.", "danger")
            return redirect(url_for("categories"))

        db.session.add(Category(name=name, user_id=user_id))
        db.session.commit()
        flash(f"Category '{name}' added!", "success")
        return redirect(url_for("categories"))

    default_categories = (
        Category.query.filter(Category.user_id.is_(None))
        .order_by(Category.name.asc())
        .all()
    )
    custom_categories = (
        Category.query.filter(Category.user_id == user_id)
        .order_by(Category.name.asc())
        .all()
    )
    return render_template(
        "categories.html",
        default_categories=default_categories,
        custom_categories=custom_categories,
    )


@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    """Create a new expense for the logged-in user."""
    user_id = session["user_id"]
    categories = get_user_categories(user_id)

    if request.method == "POST":
        data, error = validate_expense_form(request.form, user_id)
        if error:
            flash(error, "danger")
            return render_template(
                "expense_form.html",
                categories=categories,
                form_data=request.form,
                expense=None,
            )

        new_expense = Expense(user_id=user_id, **data)
        db.session.add(new_expense)
        db.session.commit()

        flash("Expense added successfully!", "success")

        # Alert immediately if this new expense pushed spending past 80% or 100%
        summary = get_budget_summary(user_id, data["date"].month, data["date"].year)
        if summary["budget_amount"]:
            prev_spent = summary["total_spent"] - new_expense.amount
            prev_percent = (prev_spent / summary["budget_amount"]) * 100
            if prev_percent < 100 <= summary["percent"]:
                flash(
                    f"Budget Alert: You have reached {summary['percent']}% of your "
                    f"{summary['month_name']} {summary['year']} budget!",
                    "danger",
                )
            elif prev_percent < 80 <= summary["percent"]:
                flash(
                    f"Budget Warning: You have used {summary['percent']}% of your "
                    f"{summary['month_name']} {summary['year']} budget.",
                    "warning",
                )

        return redirect(url_for("expenses"))

    return render_template(
        "expense_form.html",
        categories=categories,
        form_data={"date": date.today().isoformat()},
        expense=None,
    )


@app.route("/expenses/<int:expense_id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(expense_id):
    """Edit an existing expense only if it belongs to the logged-in user."""
    user_id = session["user_id"]
    # Filter by both id and user_id so users can never view or edit someone else's expense
    expense = Expense.query.filter_by(id=expense_id, user_id=user_id).first_or_404()
    categories = get_user_categories(user_id)

    if request.method == "POST":
        data, error = validate_expense_form(request.form, user_id)
        if error:
            flash(error, "danger")
            return render_template(
                "expense_form.html",
                categories=categories,
                form_data=request.form,
                expense=expense,
            )

        expense.amount = data["amount"]
        expense.date = data["date"]
        expense.category_id = data["category_id"]
        expense.note = data["note"]
        db.session.commit()

        flash("Expense updated successfully!", "success")
        return redirect(url_for("expenses"))

    form_data = {
        "amount": f"{expense.amount:.2f}",
        "date": expense.date.isoformat(),
        "category_id": str(expense.category_id),
        "note": expense.note or "",
    }
    return render_template(
        "expense_form.html",
        categories=categories,
        form_data=form_data,
        expense=expense,
    )


@app.route("/expenses/<int:expense_id>/delete", methods=["POST"])
@login_required
def delete_expense(expense_id):
    """Delete an expense only if it belongs to the logged-in user."""
    # Filter by both id and user_id to block unauthorized deletions
    expense = Expense.query.filter_by(
        id=expense_id, user_id=session["user_id"]
    ).first_or_404()
    db.session.delete(expense)
    db.session.commit()

    flash("Expense deleted.", "info")
    return redirect(url_for("expenses"))


@app.errorhandler(404)
def not_found_error(error):
    """Render custom 404 page when a URL or record is not found."""
    return render_template("404.html"), 404


@app.errorhandler(500)
def internal_error(error):
    """Rollback failed DB transactions and render custom 500 page."""
    db.session.rollback()
    return render_template("500.html"), 500


@app.errorhandler(CSRFError)
def handle_csrf_error(error):
    """Show a friendly flash message when a CSRF token is missing or expired."""
    flash("Your form session expired or was invalid. Please try again.", "danger")
    return redirect(request.referrer or url_for("home"))


if __name__ == "__main__":
    # Start the Flask development server with debug mode on
    app.run(debug=True)
