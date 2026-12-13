"""The checkout screen. Staff add books to a sale by ISBN or by search, and the screen shows the totals."""
from decimal import ROUND_HALF_UP, Decimal

from flask import Blueprint, abort, redirect, render_template, request, session, url_for

from ..auth.permissions import login_required
from ..books import clean_isbn
from ..extensions import db
from ..models import Book

bp = Blueprint("checkout", __name__, url_prefix="/checkout")

# Washington State sales tax rate.
SALES_TAX_RATE = Decimal("0.065")
CENT = Decimal("0.01")
SEARCH_LIMIT = 25
ISBN_ERROR = "No book in the inventory has that ISBN."


def get_cart():
    """The current sale from the session: each book ID with its quantity."""
    return session.get("cart", {})


def save_cart(cart):
    """Keep the changed sale in the session."""
    session["cart"] = cart


def add_to_cart(book):
    """Add one copy of the book to the current sale."""
    cart = get_cart()
    key = str(book.book_id)
    cart[key] = cart.get(key, 0) + 1
    save_cart(cart)


def cart_lines(cart):
    """Each book in the sale with its saved price, its quantity, and its line total, sorted by title."""
    lines = []
    for book_id, quantity in cart.items():
        book = db.session.get(Book, int(book_id))
        if book is not None and book.is_active:
            lines.append({"book": book, "quantity": quantity, "line_total": book.price * quantity})
    return sorted(lines, key=lambda line: line["book"].title)


def sale_totals(lines):
    """The subtotal, the sales tax, and the total. The server calculates every money value."""
    subtotal = sum((line["line_total"] for line in lines), Decimal("0.00"))
    tax = (subtotal * SALES_TAX_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return subtotal, tax, subtotal + tax


def search_books(text):
    """Up to 25 active books whose title or author contains the text, or whose ISBN matches it exactly."""
    query = (
        db.select(Book)
        .where(
            Book.is_active,
            Book.title.icontains(text, autoescape=True)
            | Book.author.icontains(text, autoescape=True)
            | (Book.isbn == clean_isbn(text)),
        )
        .order_by(Book.title)
        .limit(SEARCH_LIMIT)
    )
    return db.session.scalars(query).all()


def show_checkout(errors=None, isbn="", status=200):
    """Show the checkout screen with the current sale, the totals, and any search results."""
    search = request.args.get("search", "").strip()
    lines = cart_lines(get_cart())
    subtotal, tax, total = sale_totals(lines)
    return render_template(
        "checkout/index.html",
        search=search,
        results=search_books(search) if search else [],
        lines=lines,
        subtotal=subtotal,
        tax=tax,
        total=total,
        tax_percent=SALES_TAX_RATE * 100,
        errors=errors or {},
        isbn=isbn,
    ), status


@bp.route("")
@login_required
def index():
    """The checkout screen."""
    return show_checkout()


@bp.route("/add", methods=["POST"])
@login_required
def add():
    """Add a book by its ISBN, or by the book ID from a search result."""
    isbn = ""
    if "book_id" in request.form:
        book = db.session.get(Book, request.form.get("book_id", type=int) or 0)
        if book is None or not book.is_active:
            abort(404)
    else:
        isbn = request.form.get("isbn", "").strip()
        if not isbn:
            return show_checkout(errors={"isbn": "Enter an ISBN."}, status=400)
        book = db.session.scalar(db.select(Book).where(Book.is_active, Book.isbn == clean_isbn(isbn)))
        if book is None:
            return show_checkout(errors={"isbn": ISBN_ERROR}, isbn=isbn, status=400)
    cart = get_cart()
    requested_quantity = cart.get(str(book.book_id), 0) +1

    if requested_quantity > book.quantity:
        return show_checkout(errors={"isbn":f"Not enough stock. Only {book.quantity} copies of {book.title} are available"}, isbn=isbn, status=400)
    add_to_cart(book)
    return redirect(url_for("checkout.index"))


@bp.route("/remove", methods=["POST"])
@login_required
def remove():
    """Take a book out of the current sale."""
    cart = get_cart()
    cart.pop(request.form.get("book_id", ""), None)
    save_cart(cart)
    return redirect(url_for("checkout.index"))


@bp.route("/new", methods=["POST"])
@login_required
def new_sale():
    """Start a new sale with no books in it."""
    session.pop("cart", None)
    return redirect(url_for("checkout.index"))