from datetime import date
from werkzeug.security import generate_password_hash

from app import app, init_db
from models import Budget, Category, Expense, User, db


def shift_month(year, month, delta):
    """Move a (year, month) pair backward or forward by delta months."""
    total_months = (year * 12 + (month - 1)) + delta
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    return new_year, new_month


def seed_demo_data():
    """Create a demo user with sample categories, budget, and 6 months of expenses."""
    init_db()

    with app.app_context():
        demo_email = "demo@mext.app"
        existing = User.query.filter_by(email=demo_email).first()
        if existing:
            print(f"Demo account already exists: {demo_email} / demo1234")
            return

        # Create the demo user
        demo_user = User(
            name="Demo User",
            email=demo_email,
            password_hash=generate_password_hash("demo1234"),
        )
        db.session.add(demo_user)
        db.session.flush()  # Assign demo_user.id before creating child rows

        # Add one custom category for the demo user
        custom_cat = Category(name="Subscriptions", user_id=demo_user.id)
        db.session.add(custom_cat)
        db.session.flush()

        # Fetch default categories by name for easy lookup
        categories = {
            c.name: c.id
            for c in Category.query.filter(Category.user_id.is_(None)).all()
        }
        categories["Subscriptions"] = custom_cat.id

        today = date.today()
        cur_y, cur_m = today.year, today.month

        # Set a monthly budget for the current month
        db.session.add(
            Budget(user_id=demo_user.id, month=cur_m, year=cur_y, amount=15000.00)
        )

        # Sample expenses for the current month (crosses 80% warning for demo)
        current_month_items = [
            (1, 6500.00, "Rent", "Monthly hostel/apartment rent"),
            (min(today.day, 4), 1250.00, "Bills", "Electricity and Wi-Fi"),
            (min(today.day, 7), 850.00, "Food", "Groceries and snacks"),
            (min(today.day, 10), 620.00, "Travel", "Metro card and cab"),
            (min(today.day, 12), 1499.00, "Shopping", "Backpack"),
            (min(today.day, 15), 499.00, "Subscriptions", "Music and cloud storage"),
            (min(today.day, 18), 980.00, "Health", "Pharmacy and checkup"),
            (min(today.day, 20), 420.00, "Food", "Dinner with friends"),
            (min(today.day, 22), 250.00, "Other", "Stationery"),
        ]

        for day_num, amt, cat_name, note in current_month_items:
            db.session.add(
                Expense(
                    amount=amt,
                    date=date(cur_y, cur_m, day_num),
                    note=note,
                    user_id=demo_user.id,
                    category_id=categories[cat_name],
                )
            )

        # Sample expenses for the previous 5 months so the 6-month bar chart is populated
        past_months_items = [
            (-1, 5, 6500.00, "Rent", "Monthly rent"),
            (-1, 14, 2100.00, "Food", "Monthly groceries"),
            (-1, 21, 950.00, "Travel", "Train ticket"),
            (-2, 5, 6500.00, "Rent", "Monthly rent"),
            (-2, 11, 3200.00, "Shopping", "Running shoes"),
            (-2, 19, 1400.00, "Bills", "Mobile and broadband"),
            (-3, 5, 6500.00, "Rent", "Monthly rent"),
            (-3, 16, 1800.00, "Food", "Meals and groceries"),
            (-4, 5, 6500.00, "Rent", "Monthly rent"),
            (-4, 18, 2400.00, "Travel", "Weekend trip"),
            (-5, 5, 6500.00, "Rent", "Monthly rent"),
            (-5, 12, 1650.00, "Food", "Groceries"),
        ]

        for offset, day_num, amt, cat_name, note in past_months_items:
            y, m = shift_month(cur_y, cur_m, offset)
            db.session.add(
                Expense(
                    amount=amt,
                    date=date(y, m, day_num),
                    note=note,
                    user_id=demo_user.id,
                    category_id=categories[cat_name],
                )
            )

        db.session.commit()
        print("Demo data created successfully!")
        print("Login with -> Email: demo@mext.app | Password: demo1234")


if __name__ == "__main__":
    seed_demo_data()
