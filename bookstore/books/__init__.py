"""Book inventory routes for viewing and adding books."""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import roles_required
from ..extensions import db
from ..models import Book

bp = Blueprint("book", __name__, url_prefix='/book')

@bp.route("")
@roles_required("Owner", "Manager")
def index():
    """Display the book inventory."""
    books = db.session.scalars(
        db.select(Book).order_by(Book.title)
    ).all()

    return render_template("books/index.html", books=books)

@bp.route("/add", methods=["GET", "POST"])
@roles_required("Owner", "Manager")
def add():
    """Add a new book to the inventory."""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        genre = request.form.get("genre", "").strip()
        book_condition = request.form.get("condition", "").strip()
        if not all([title, author, isbn, genre, book_condition]):
            flash("Please complete all required book information.", "error")
            return render_template("books/add.html")

        try:
            price = Decimal(request.form.get("price", "").strip())
            quantity = int(request.form.get("quantity", "").strip())
            low_stock_threshold = int(
                request.form.get("low_stock_threshold", "1").strip()
            )

            if not price.is_finite():
                raise InvalidOperation

        except (ValueError, InvalidOperation):
            flash("Please enter a valid price, quantity, and low-stock threshold.", "error")
            return render_template("books/add.html")
        if price < 0 or quantity < 0 or low_stock_threshold < 0:
            flash("Price and inventory values cannot be negative.", "error")
            return render_template("books/add.html")


        book = Book(
            title=title,
            author=author,
            isbn=isbn,
            genre=genre,
            price=price,
            quantity=quantity,
            low_stock_threshold=low_stock_threshold,
            condition=book_condition,
            is_active=request.form.get("active") == "on",
        )
        db.session.add(book)

        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("This ISBN already exists. Please enter a unique ISBN.", "error")
            return render_template("books/add.html")
        flash(f"Book '{title}' added successfully", "success")
        return redirect(url_for("book.index"))
    return render_template("books/add.html")

