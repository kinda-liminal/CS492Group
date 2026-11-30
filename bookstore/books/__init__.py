"""The book screens: the inventory list and Add Book."""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..auth.permissions import login_required, roles_required
from ..extensions import db
from ..models import AuditLogEntry, Book

bp = Blueprint("books", __name__, url_prefix="/books")

REQUIRED_FIELDS = ("title", "author", "isbn", "genre", "condition", "price")


def record(action, book):
    """Write one book change to the audit log."""
    db.session.add(AuditLogEntry(
        staff_id=g.staff.staff_id,
        action=action,
        entity_type="book",
        entity_id=book.book_id,
    ))


@bp.route("")
@login_required
def index():
    """The inventory list: every active book, sorted by title."""
    books = db.session.execute(
        db.select(Book).where(Book.is_active).order_by(Book.title)
    ).scalars().all()
    return render_template("books/index.html", books=books)


@bp.route("/new", methods=["GET", "POST"])
@roles_required("Owner", "Manager")
def create():
    """The Add Book screen. Owners and Managers can add a book."""
    if request.method == "GET":
        return render_template("books/new.html", form={})

    form = {name: request.form.get(name, "").strip() for name in request.form}
    error = None
    if any(not form.get(name) for name in REQUIRED_FIELDS):
        error = "Fill in every field."
    else:
        try:
            price = Decimal(form["price"])
            quantity = int(form.get("quantity") or 0)
            threshold = int(form.get("low_stock_threshold") or 1)
        except (InvalidOperation, ValueError):
            error = "Price, quantity, and low-stock threshold must be numbers."
        else:
            if price < 0 or quantity < 0 or threshold < 0:
                error = "Price, quantity, and low-stock threshold can't be negative."
            elif db.session.execute(db.select(Book).where(Book.isbn == form["isbn"])).first():
                error = "A book with that ISBN already exists."

    if error:
        flash(error, "error")
        return render_template("books/new.html", form=form), 400

    book = Book(
        title=form["title"],
        author=form["author"],
        isbn=form["isbn"],
        genre=form["genre"],
        condition=form["condition"],
        price=price,
        quantity=quantity,
        low_stock_threshold=threshold,
    )
    db.session.add(book)
    # Flush first so the book has an ID for its audit entry, then commit both together.
    db.session.flush()
    record("add book", book)
    db.session.commit()
    flash(f"Added {book.title}.")
    return redirect(url_for("books.index"))