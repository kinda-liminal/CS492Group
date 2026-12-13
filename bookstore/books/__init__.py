"""The book screens: the inventory list, Add Book, Edit Book, and Remove Book."""
import re
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth.permissions import login_required, roles_required
from ..extensions import db
from ..models import AuditLogEntry, Book

bp = Blueprint("books", __name__, url_prefix="/books")

# The condition is required because it sets the price of a rare book.
REQUIRED_FIELDS = {
    "title": "Enter a title.",
    "author": "Enter an author.",
    "genre": "Enter a genre.",
    "condition": "Enter the condition.",
    "price": "Enter a price.",
}
CONFLICT_ERROR = (
    "Someone else saved this book after you opened it. "
    "The page now shows the saved book, so make your change again."
)

# The inventory list can be sorted by these columns. Any other value sorts by title.
SORT_COLUMNS = {"title": Book.title, "author": Book.author, "price": Book.price}


def record(action, book):
    """Write one book change to the audit log."""
    db.session.add(AuditLogEntry(
        staff_id=g.staff.staff_id,
        action=action,
        entity_type="book",
        entity_id=book.book_id,
    ))


def get_active_book(book_id):
    """The book with this ID, or a 404 page when it does not exist or was removed."""
    book = db.session.get(Book, book_id)
    if book is None or not book.is_active:
        abort(404)
    return book


def clean_isbn(text):
    """The ISBN with its hyphens and spaces taken out, so the same ISBN is always saved the same way."""
    return text.replace("-", "").replace(" ", "").upper()


def is_valid_isbn(isbn):
    """True for an ISBN-10 or ISBN-13 that has the right check digit."""
    if re.fullmatch(r"[0-9]{9}[0-9X]", isbn):
        digits = [10 if character == "X" else int(character) for character in isbn]
        return sum((10 - place) * digit for place, digit in enumerate(digits)) % 11 == 0
    if re.fullmatch(r"[0-9]{13}", isbn):
        return sum(int(character) * (3 if place % 2 else 1) for place, character in enumerate(isbn)) % 10 == 0
    return False


def check_book(form, book=None):
    """Check the fields that Add Book and Edit Book share. Return the error for each bad field."""
    errors = {name: message for name, message in REQUIRED_FIELDS.items() if not form.get(name)}
    if form.get("price"):
        try:
            price = Decimal(form["price"])
        except InvalidOperation:
            price = None
        if price is None or not price.is_finite():
            errors["price"] = "Price must be a number."
        elif price < 0:
            errors["price"] = "Price can't be negative."
    isbn = clean_isbn(form.get("isbn", ""))
    if isbn and not is_valid_isbn(isbn):
        errors["isbn"] = "Enter a valid ISBN-10 or ISBN-13, or leave it empty."
    elif isbn:
        other = db.session.scalars(db.select(Book).filter_by(isbn=isbn)).first()
        if other is not None and other is not book:
            errors["isbn"] = "A book with that ISBN already exists."
    return errors


def check_quantity(form):
    """Check the starting quantity on Add Book. Return the error for the field, if it has one."""
    try:
        quantity = int(form.get("quantity") or 0)
    except ValueError:
        return {"quantity": "Quantity must be a whole number."}
    if quantity < 0:
        return {"quantity": "Quantity can't be negative."}
    return {}

def check_low_stock_threshold(form,default=1):
    """Validate the low-stock threshold as a nonnegative whole number"""
    value = form.get("low_stock_threshold", str(default))
    try:
        threshold = int(value)
    except (TypeError, ValueError):
        return None, {
            "low_stock_threshold": "Low-stock threshold must be a whole number."
        }

    if threshold < 0:
        return None, {
            "low_stock_threshold": "Low-stock threshold cannot be negative."
        }
    return threshold, {}


@bp.route("")
@login_required
def index():
    """The inventory list: every active book, with optional search, filters, and sorting."""
    search = request.args.get("search", "").strip()
    genre = request.args.get("genre", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()
    condition = request.args.get("condition", "").strip()
    availability = request.args.get("availability", "").strip()
    sort = request.args.get("sort", "title")
    order = request.args.get("order", "asc")
# Exclude books that are not active (removed) from the list of genres and conditions for filtering.
    genres = db.session.scalars(
        db.select(Book.genre)
        .where(Book.is_active)
        .distinct()
        .order_by(Book.genre)
    ).all()
    conditions = db.session.scalars(
            db.select(Book.condition)
            .where(Book.is_active)
            .distinct()
            .order_by(Book.condition)
    ).all()
    query = db.select(Book).where(Book.is_active)
    if search:
        query = query.where(
            Book.title.icontains(search, autoescape=True)
            | Book.author.icontains(search, autoescape=True)
            | (Book.isbn == clean_isbn(search))
        )
    if genre:
        query = query.where(Book.genre == genre)

    # Validate price inputs before applying either price restriction.
    price_error = ""
    status_code = 200
    try:
        minimum = Decimal(min_price) if min_price else None
        maximum = Decimal(max_price) if max_price else None

        if minimum is not None:
            if not minimum.is_finite() or minimum < 0:
                raise InvalidOperation

        if maximum is not None:
            if not maximum.is_finite() or maximum < 0:
                raise InvalidOperation

        if minimum is not None:
            query = query.where(Book.price >= minimum)

        if maximum is not None:
            query = query.where(Book.price <= maximum)

    except InvalidOperation:
        price_error = "Enter a valid price range."
        status_code = 400
    if condition:
        query = query.where(Book.condition == condition)

    if availability == "in_stock":
        query = query.where(Book.quantity > 0)
    elif availability == "out_of_stock":
        query = query.where(Book.quantity == 0)

    column = SORT_COLUMNS.get(sort, Book.title)
    # The book ID breaks ties, so books with the same value keep one order from page to page.
    query = query.order_by(column.desc() if order == "desc" else column, Book.book_id)
    page = request.args.get("page", 1, type=int)
    pagination = db.paginate(query, page=page, per_page=25, error_out=False)
    return render_template(
        "books/index.html",
        books=pagination.items,
        pagination=pagination,
        genres=genres,
        conditions=conditions,
        search=search,
        genre=genre,
        min_price=min_price,
        max_price=max_price,
        condition_filter=condition,
        price_error=price_error,
        availability=availability,
        sort=sort,
        order=order,
    ), status_code


@bp.route("/new", methods=["GET", "POST"])
@roles_required("Owner", "Manager")
def create():
    """The Add Book screen. Owners and Managers can add a book."""
    if request.method == "GET":
        return render_template("books/new.html", form={}, errors={})

    form = {name: request.form.get(name, "").strip() for name in request.form}
    threshold, threshold_errors = check_low_stock_threshold(form)
    errors = {
        **check_book(form),
        **check_quantity(form),
        **threshold_errors,
    }
    if errors:
        return render_template("books/new.html", form=form, errors=errors), 400

    book = Book(
        title=form["title"],
        author=form["author"],
        isbn=clean_isbn(form.get("isbn", "")) or None,
        genre=form["genre"],
        condition=form["condition"],
        price=Decimal(form["price"]),
        quantity=int(form.get("quantity") or 0),
        low_stock_threshold=threshold,
    )
    db.session.add(book)
    # Flush first so the book has an ID for its audit entry, then commit both together.
    db.session.flush()
    record("add book", book)
    db.session.commit()
    flash(f"Added {book.title}.", "success")
    return redirect(url_for("books.index"))


@bp.route("/<int:book_id>/edit", methods=["GET", "POST"])
@roles_required("Owner", "Manager")
def edit(book_id):
    """The Edit Book screen. An edit saves only when nobody else saved the book first."""
    book = get_active_book(book_id)
    if request.method == "GET":
        return render_template("books/edit.html", book=book, form=book, errors={})

    form = {name: request.form.get(name, "").strip() for name in request.form}
    if form.get("version") != str(book.version):
        flash(CONFLICT_ERROR, "error")
        return render_template("books/edit.html", book=book, form=book, errors={}), 409
    threshold, threshold_errors = check_low_stock_threshold(
        form, default=book.low_stock_threshold
    )
    errors = {**check_book(form, book), **threshold_errors}
    if errors:
        return render_template("books/edit.html", book=book, form=form, errors=errors), 400

    book.title = form["title"]
    book.author = form["author"]
    book.isbn = clean_isbn(form.get("isbn", "")) or None
    book.genre = form["genre"]
    book.condition = form["condition"]
    book.price = Decimal(form["price"])
    book.low_stock_threshold = threshold
    record("edit book", book)
    db.session.commit()
    flash(f"Saved {book.title}.", "success")
    return redirect(url_for("books.index"))


@bp.route("/<int:book_id>/remove", methods=["GET", "POST"])
@roles_required("Owner", "Manager")
def remove(book_id):
    """Ask to confirm, then remove the book. The row stays, so past sales still point to it."""
    book = get_active_book(book_id)
    if request.method == "GET":
        return render_template("books/remove.html", book=book)

    book.is_active = False
    record("remove book", book)
    db.session.commit()
    flash(f"Removed {book.title}.", "success")
    return redirect(url_for("books.index"))