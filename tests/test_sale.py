"""Tests for the sales and sale items tables."""
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from bookstore.extensions import db
from bookstore.models import Book, Sale, SaleItem


def make_sale(**changes):
    """A cash sale in the store with good values, changed by whatever the test passes in."""
    values = {
        "channel": "IN_STORE",
        "payment_method": "CASH",
        "subtotal": Decimal("14.99"),
        "tax": Decimal("1.24"),
        "total": Decimal("16.23"),
    }
    values.update(changes)
    return Sale(**values)


def save_book():
    """Save The Hobbit with 3 copies and return it."""
    book = Book(
        title="The Hobbit", author="J. R. R. Tolkien", genre="Fantasy",
        condition="New", price=Decimal("14.99"), quantity=3,
    )
    db.session.add(book)
    db.session.commit()
    return book


def save_sale_with_item(book):
    """Save a sale of one copy of the book and return the sale."""
    sale = make_sale()
    sale.items.append(SaleItem(book_id=book.book_id, quantity=1, unit_price=book.price))
    db.session.add(sale)
    db.session.commit()
    return sale


def test_sale_saves_with_its_items(app):
    """A sale saves with a time, its totals, and its books."""
    with app.app_context():
        save_sale_with_item(save_book())
        sale = db.session.execute(db.select(Sale)).scalar_one()
        assert sale.sale_datetime is not None
        assert sale.total == Decimal("16.23")
        assert sale.items[0].book.title == "The Hobbit"
        assert sale.items[0].line_total() == Decimal("14.99")


def test_item_keeps_its_price_after_the_book_price_changes(app):
    """A later price change on the book does not change a saved sale."""
    with app.app_context():
        book = save_book()
        sale = save_sale_with_item(book)
        book.price = Decimal("20.00")
        db.session.commit()
        assert sale.items[0].unit_price == Decimal("14.99")


@pytest.mark.parametrize("field, value", [
    ("channel", "PHONE"),
    ("payment_method", "CHECK"),
    ("subtotal", Decimal("-1.00")),
    ("tax", Decimal("-1.00")),
    ("total", Decimal("-1.00")),
])
def test_bad_sale_values_are_rejected(app, field, value):
    """A sale needs a known channel and payment method, and no negative money."""
    with app.app_context():
        db.session.add(make_sale(**{field: value}))
        with pytest.raises(IntegrityError):
            db.session.commit()


@pytest.mark.parametrize("field, value", [
    ("quantity", 0),
    ("unit_price", Decimal("-1.00")),
])
def test_bad_item_values_are_rejected(app, field, value):
    """An item needs at least 1 copy and no negative price."""
    with app.app_context():
        book = save_book()
        item = {"book_id": book.book_id, "quantity": 1, "unit_price": Decimal("14.99"), field: value}
        sale = make_sale()
        sale.items.append(SaleItem(**item))
        db.session.add(sale)
        with pytest.raises(IntegrityError):
            db.session.commit()


def test_same_book_twice_in_one_sale_is_rejected(app):
    """A book shows once in a sale. More copies go in its quantity."""
    with app.app_context():
        book = save_book()
        sale = save_sale_with_item(book)
        sale_id, book_id = sale.sale_id, book.book_id
        db.session.expunge_all()
        db.session.add(SaleItem(sale_id=sale_id, book_id=book_id, quantity=1, unit_price=Decimal("14.99")))
        with pytest.raises(IntegrityError):
            db.session.commit()