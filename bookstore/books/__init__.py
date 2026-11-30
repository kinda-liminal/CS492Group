"""The book screens: the inventory list, Add Book, Edit Book, and Remove Book."""
from decimal import Decimal, InvalidOperation

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from ..auth.permissions import login_required, roles_required
from ..extensions import db
from ..models import AuditLogEntry, Book

bp = Blueprint("books", __name__, url_prefix="/books")

REQUIRED_FIELDS = ("title", "author", "isbn", "genre", "condition", "price")
CONFLICT_ERROR = (
    "Someone else saved this book after you opened it. "
    "The page now shows the saved book, so make your change again."
)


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


def check_book(form, book=None):
    """Check the fields that Add Book and Edit Book share. Return the error, or None."""
    if any(not form.get(name) for name in REQUIRED_FIELDS):
        return "Fill in every field."
    try:
        price = Decimal(form["price"])
    except InvalidOperation:
        return "Price must be a number."
    if price < 0:
        return "Price can't be negative."
    other = db.session.scalars(db.select(Book).filter_by(isbn=form["isbn"])).first()
    if other is not None and other is not book:
        return "A book with that ISBN already exists."
    return None


def check_quantity(form):
    """Check the starting quantity on Add Book. Return the error, or None."""
    try:
        quantity = int(form.get("quantity") or 0)
    except ValueError:
        return "Quantity must be a whole number."
    if quantity < 0:
        return "Quantity can't be negative."
    return None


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
    error = check_book(form) or check_quantity(form)
    if error:
        flash(error, "error")
        return render_template("books/new.html", form=form), 400

    book = Book(
        title=form["title"],
        author=form["author"],
        isbn=form["isbn"],
        genre=form["genre"],
        condition=form["condition"],
        price=Decimal(form["price"]),
        quantity=int(form.get("quantity") or 0),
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
        return render_template("books/edit.html", book=book, form=book)

    form = {name: request.form.get(name, "").strip() for name in request.form}
    if form.get("version") != str(book.version):
        flash(CONFLICT_ERROR, "error")
        return render_template("books/edit.html", book=book, form=book), 409
    error = check_book(form, book)
    if error:
        flash(error, "error")
        return render_template("books/edit.html", book=book, form=form), 400

    book.title = form["title"]
    book.author = form["author"]
    book.isbn = form["isbn"]
    book.genre = form["genre"]
    book.condition = form["condition"]
    book.price = Decimal(form["price"])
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