"""Tests for completing a sale at checkout: the saved sale, the stock change, and the audit log."""
from decimal import Decimal

from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Book, Sale, StaffAccount, StockMovement
from test_book_screens import add_book, log_in_as
from test_checkout import add_by_isbn, checkout_page

DUNE = {"title": "Dune", "author": "Frank Herbert", "isbn": "9780441172719", "price": Decimal("9.50")}


def complete_sale(client):
    """Select the Complete sale button."""
    return client.post("/checkout/complete")


def test_complete_sale_needs_a_login(client):
    """Someone who is not logged in goes to the login page."""
    response = complete_sale(client)
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_complete_sale_saves_the_sale_and_its_books(app, client):
    """A completed sale is saved with its staff member, its totals, and each book at its price."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    assert "Complete sale" in checkout_page(client)
    assert complete_sale(client).status_code == 302
    with app.app_context():
        sale = db.session.scalars(db.select(Sale)).one()
        assert sale.staff_id == db.session.scalars(db.select(StaffAccount)).one().staff_id
        assert sale.channel == "IN_STORE"
        assert sale.sale_datetime is not None
        assert (sale.subtotal, sale.tax, sale.total) == (Decimal("29.98"), Decimal("1.95"), Decimal("31.93"))
        item = sale.items[0]
        assert (item.book_id, item.quantity, item.unit_price) == (book_id, 2, Decimal("14.99"))


def test_complete_sale_lowers_the_stock_with_the_sale_id_in_each_source_key(app, client):
    """Each book gets one stock movement, and its source key has the sale ID."""
    log_in_as(app, client, "Employee")
    hobbit_id = add_book(app)
    dune_id = add_book(app, **DUNE)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780441172719")
    complete_sale(client)
    with app.app_context():
        sale_id = db.session.scalars(db.select(Sale)).one().sale_id
        assert db.session.get(Book, hobbit_id).quantity == 1
        assert db.session.get(Book, dune_id).quantity == 2
        movements = db.session.scalars(db.select(StockMovement)).all()
        assert {(movement.source_key, movement.delta) for movement in movements} == {
            (f"sale-{sale_id}-book-{hobbit_id}", -2),
            (f"sale-{sale_id}-book-{dune_id}", -1),
        }


def test_complete_sale_writes_the_audit_log(app, client):
    """A completed sale is written to the audit log with the staff member who made it."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    complete_sale(client)
    with app.app_context():
        sale = db.session.scalars(db.select(Sale)).one()
        entry = db.session.scalars(db.select(AuditLogEntry).filter_by(action="complete sale")).one()
        assert (entry.entity_type, entry.entity_id, entry.staff_id) == ("sale", sale.sale_id, sale.staff_id)


def test_complete_sale_shows_a_message_and_empties_the_sale(app, client):
    """After a sale is completed, the screen says so and is ready for the next sale."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    page = client.post("/checkout/complete", follow_redirects=True).get_data(as_text=True)
    assert "Completed sale 1." in page
    assert "No books in this sale yet." in page


def test_complete_sale_saves_nothing_when_the_stock_is_short(app, client):
    """When one book runs out before the sale is completed, nothing is saved and no stock changes."""
    log_in_as(app, client, "Employee")
    hobbit_id = add_book(app)
    dune_id = add_book(app, **DUNE)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780441172719")
    with app.app_context():
        db.session.get(Book, hobbit_id).quantity = 0
        db.session.commit()
    response = complete_sale(client)
    assert response.status_code == 400
    assert "Not enough stock for The Hobbit. The sale was not saved." in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalars(db.select(Sale)).all() == []
        assert db.session.scalars(db.select(StockMovement)).all() == []
        assert db.session.get(Book, dune_id).quantity == 3
    assert "Subtotal: $24.49" in checkout_page(client)


def test_complete_sale_with_no_books_is_rejected(app, client):
    """A sale with no books returns a 400, and nothing is saved."""
    log_in_as(app, client, "Employee")
    response = complete_sale(client)
    assert response.status_code == 400
    assert "No books in this sale yet." in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalars(db.select(Sale)).all() == []