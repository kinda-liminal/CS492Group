"""Tests for the checkout screen: adding books by ISBN or search, and the subtotal, tax, and total."""
from decimal import Decimal

import pytest

from test_book_screens import add_book, log_in_as


def checkout_page(client, search=""):
    """Return the checkout HTML, with search results when a search is given."""
    response = client.get("/checkout", query_string={"search": search} if search else None)
    assert response.status_code == 200
    return response.get_data(as_text=True)


def add_by_isbn(client, isbn):
    """Add a book to the sale by typing its ISBN."""
    return client.post("/checkout/add", data={"isbn": isbn})


def test_checkout_needs_a_login(client):
    """Someone who is not logged in goes to the login page."""
    response = client.get("/checkout")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize("role_name", ["Owner", "Manager", "Employee"])
def test_every_role_can_open_checkout(app, client, role_name):
    """All staff roles can use checkout."""
    log_in_as(app, client, role_name)
    assert "No books in this sale yet." in checkout_page(client)


@pytest.mark.parametrize("isbn", ["9780547928227", "978-0-547-92822-7"])
def test_add_by_isbn_shows_the_totals(app, client, isbn):
    """A book added by ISBN, with or without hyphens, shows with its subtotal, 6.5% tax, and total."""
    log_in_as(app, client, "Employee")
    add_book(app)
    assert add_by_isbn(client, isbn).status_code == 302
    page = checkout_page(client)
    assert "The Hobbit" in page
    assert "Subtotal: $14.99" in page
    assert "Sales tax (6.5%): $0.97" in page
    assert "Total: $15.96" in page


def test_add_from_search_results(app, client):
    """A book found by search can be added with its Add button."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app)
    assert "The Hobbit" in checkout_page(client, search="hobbit")
    client.post("/checkout/add", data={"book_id": book_id})
    assert "Subtotal: $14.99" in checkout_page(client)


def test_search_with_no_match_shows_no_results(app, client):
    """A search that matches nothing says No Results."""
    log_in_as(app, client, "Employee")
    add_book(app)
    assert "No Results." in checkout_page(client, search="nothing like this")


def test_adding_a_book_again_raises_its_quantity(app, client):
    """The same book added twice is one line with a quantity of 2."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    page = checkout_page(client)
    assert page.count("<td>The Hobbit</td>") == 1
    assert "Subtotal: $29.98" in page
    assert "Sales tax (6.5%): $1.95" in page
    assert "Total: $31.93" in page


def test_checkout_rejects_more_copies_than_available(app, client):
    """checkout rejects more copies than available."""
    log_in_as(app, client, "Employee")
    add_book(app, quantity=3)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    response = add_by_isbn(client, isbn="9780547928227")
    assert response.status_code == 400
    assert "Not enough stock." in response.get_data(as_text=True)
    assert "Quantity" in checkout_page(client)
    assert "Subtotal: $44.97" in checkout_page(client)


def test_search_result_add_rejects_insufficient_stock(app, client):
    """Adding from search results shows an error when stock is insufficient."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app, quantity=1)

    assert "The Hobbit" in checkout_page(client, search="hobbit")

    assert client.post("/checkout/add", data={"book_id": book_id}).status_code == 302

    response = client.post("/checkout/add", data={"book_id": book_id})

    assert response.status_code == 400
    assert "Not enough stock" in response.get_data(as_text=True)
    assert "errors" not in response.get_data(as_text=True)
    assert "Quantity" in response.get_data(as_text=True)


def test_totals_for_two_books(app, client):
    """The subtotal adds every line, and the tax is rounded to the cent."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="Dune", author="Frank Herbert", isbn="9780441172719", price=Decimal("9.50"))
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780441172719")
    page = checkout_page(client)
    assert "Subtotal: $24.49" in page
    assert "Sales tax (6.5%): $1.59" in page
    assert "Total: $26.08" in page


def test_price_comes_from_the_saved_book(app, client):
    """A price sent by the browser is ignored. The server uses the saved price."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app)
    client.post("/checkout/add", data={"book_id": book_id, "price": "0.01"})
    assert "Subtotal: $14.99" in checkout_page(client)


@pytest.mark.parametrize("isbn, message", [
    ("", "Enter an ISBN."),
    ("9780441172719", "No book in the inventory has that ISBN."),
])
def test_bad_isbn_shows_an_error(app, client, isbn, message):
    """An empty or unknown ISBN returns a 400 with its error, and nothing is added."""
    log_in_as(app, client, "Employee")
    add_book(app)
    response = add_by_isbn(client, isbn)
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert "No books in this sale yet." in checkout_page(client)


def test_removed_book_cannot_be_added(app, client):
    """A removed book is not found by ISBN and gives a 404 by ID."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app, is_active=False)
    assert add_by_isbn(client, "9780547928227").status_code == 400
    assert client.post("/checkout/add", data={"book_id": book_id}).status_code == 404


def test_remove_takes_a_book_out(app, client):
    """Remove takes the book out of the sale."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app)
    add_by_isbn(client, "9780547928227")
    client.post("/checkout/remove", data={"book_id": book_id})
    assert "No books in this sale yet." in checkout_page(client)


def test_new_sale_empties_the_sale(app, client):
    """Start a new sale takes every book out."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    client.post("/checkout/new")
    assert "No books in this sale yet." in checkout_page(client)