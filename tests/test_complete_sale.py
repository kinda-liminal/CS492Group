"""Tests for completing a sale: the saved sale, the stock change, the payment method, and the receipt."""
from decimal import Decimal

import pytest

from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Book, Sale, StaffAccount, StockMovement
from test_book_screens import add_book, log_in_as
from test_checkout import add_by_isbn, checkout_page

DUNE = {"title": "Dune", "author": "Frank Herbert", "isbn": "9780441172719", "price": Decimal("9.50")}


def complete_sale(client, payment_method="CASH"):
    """Select Pay with cash or Pay with card."""
    return client.post("/checkout/complete", data={"payment_method": payment_method})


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
    assert "Pay with cash" in checkout_page(client)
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
    """After a sale is completed, the receipt opens with a message, and checkout is ready for the next sale."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    response = complete_sale(client)
    assert "/checkout/receipt/1" in response.headers["Location"]
    assert "Completed sale 1." in client.get(response.headers["Location"]).get_data(as_text=True)
    assert "No books in this sale yet." in checkout_page(client)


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


@pytest.mark.parametrize("payment_method", ["CASH", "CARD"])
def test_complete_sale_saves_only_the_payment_method(app, client, payment_method):
    """The sale saves cash or card. The sales table has no place for a card number."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    client.post("/checkout/complete", data={"payment_method": payment_method, "card_number": "4111111111111111"})
    with app.app_context():
        assert db.session.scalars(db.select(Sale)).one().payment_method == payment_method
        assert "card_number" not in Sale.__table__.columns


@pytest.mark.parametrize("payment_method", [None, "", "CHECK", "ONLINE"])
def test_complete_sale_without_cash_or_card_is_rejected(app, client, payment_method):
    """A sale with no payment method, or one that is not cash or card, returns a 400 and is not saved."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_by_isbn(client, "9780547928227")
    response = complete_sale(client, payment_method)
    assert response.status_code == 400
    assert "Select cash or card." in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.scalars(db.select(Sale)).all() == []


def test_receipt_shows_the_sale(app, client):
    """The receipt has the store name, sale ID, date and time, each book, the totals, and the payment method."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, **DUNE)
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780547928227")
    add_by_isbn(client, "9780441172719")
    complete_sale(client, "CARD")
    with app.app_context():
        sale_time = db.session.scalars(db.select(Sale)).one().sale_datetime.strftime("%Y-%m-%d %H:%M")
    page = client.get("/checkout/receipt/1").get_data(as_text=True)
    for text in (
        "Pacific Coast Book Store", "Sale ID: 1", f"Date and time: {sale_time} UTC",
        "<td>The Hobbit</td>", "<td>2</td>", "<td>$14.99</td>", "<td>$29.98</td>",
        "<td>Dune</td>", "<td>1</td>", "<td>$9.50</td>",
        "Subtotal: $39.48", "Sales tax (6.5%): $2.57", "Total: $42.05",
        "Payment method: Card", "Print receipt",
    ):
        assert text in page


def test_receipt_keeps_the_price_from_the_time_of_the_sale(app, client):
    """A later price change on the book does not change the receipt."""
    log_in_as(app, client, "Employee")
    book_id = add_book(app)
    add_by_isbn(client, "9780547928227")
    complete_sale(client)
    with app.app_context():
        db.session.get(Book, book_id).price = Decimal("20.00")
        db.session.commit()
    page = client.get("/checkout/receipt/1").get_data(as_text=True)
    assert "<td>$14.99</td>" in page
    assert "$20.00" not in page


def test_receipt_for_an_unknown_sale_is_not_found(app, client):
    """A sale ID that does not exist gives a 404."""
    log_in_as(app, client, "Employee")
    assert client.get("/checkout/receipt/999").status_code == 404


def test_receipt_needs_a_login(client):
    """Someone who is not logged in goes to the login page."""
    response = client.get("/checkout/receipt/1")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]