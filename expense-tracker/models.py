from flask_sqlalchemy import SQLAlchemy

# Initialize the SQLAlchemy extension (linked to the Flask app in app.py)
db = SQLAlchemy()


class User(db.Model):
    """Registered user account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)

    # One user can have many categories, expenses, and monthly budgets
    categories = db.relationship("Category", back_populates="user", lazy=True)
    expenses = db.relationship("Expense", back_populates="user", lazy=True)
    budgets = db.relationship("Budget", back_populates="user", lazy=True)

    def __repr__(self):
        return f"<User {self.email}>"


class Category(db.Model):
    """Expense category (built-in when user_id is None, or user-created)."""

    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    # Nullable so built-in default categories work for all users (user_id = None)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)

    # Relationships to the owning user (if custom) and linked expenses
    user = db.relationship("User", back_populates="categories")
    expenses = db.relationship("Expense", back_populates="category", lazy=True)

    def __repr__(self):
        return f"<Category {self.name}>"


class Expense(db.Model):
    """Single expense entry belonging to a user and category."""

    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    amount = db.Column(db.Float, nullable=False)
    date = db.Column(db.Date, nullable=False)
    note = db.Column(db.String(200), default="")
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)

    # Relationships to the user who recorded it and its category
    user = db.relationship("User", back_populates="expenses")
    category = db.relationship("Category", back_populates="expenses")

    def __repr__(self):
        return f"<Expense {self.amount} on {self.date}>"


class Budget(db.Model):
    """Monthly spending budget for a user (one per user, month, and year)."""

    __tablename__ = "budgets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    month = db.Column(db.Integer, nullable=False)
    year = db.Column(db.Integer, nullable=False)
    amount = db.Column(db.Float, nullable=False)

    # Relationship back to the user who owns this monthly budget
    user = db.relationship("User", back_populates="budgets")

    # Prevent duplicate budget rows for the same user, month, and year
    __table_args__ = (
        db.UniqueConstraint("user_id", "month", "year", name="uq_user_month_year"),
    )

    def __repr__(self):
        return f"<Budget {self.month}/{self.year}: {self.amount}>"
