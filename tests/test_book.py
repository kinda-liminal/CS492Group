"""Tests for the books table."""
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from bookstore.extensions import db
from bookstore.models import Book


def make_book(**changes):
    """A book with good values, changed by whatever the test passes in."""
    values = {
        "title": "The Hobbit",
        "author": "J. R. R. Tolkien",
        "isbn": "9780547928227",
        "genre": "Fantasy",
        "condition": "New",
        "price": Decimal("14.99"),
    }
    values.update(changes)
    return Book(**values)


def test_book_saves_with_defaults(app):
    """A new book starts with 0 copies, a threshold of 1, active, and version 1."""
    with app.app_context():
        db.session.add(make_book())
        db.session.commit()
        book = db.session.execute(db.select(Book)).scalar_one()
        assert book.price == Decimal("14.99")
        assert book.quantity == 0
        assert book.low_stock_threshold == 1
        assert book.is_active is True
        assert book.version == 1


def test_duplicate_isbn_is_rejected(app):
    """Two books can't share an ISBN."""
    with app.app_context():
        db.session.add(make_book())
        db.session.commit()
        db.session.add(make_book(title="Another Book"))
        with pytest.raises(IntegrityError):
            db.session.commit()


@pytest.mark.parametrize("field, value", [
    ("price", Decimal("-1.00")),
    ("quantity", -1),
    ("low_stock_threshold", -1),
])
def test_negative_numbers_are_rejected(app, field, value):
    """Price, quantity, and threshold can't go below 0."""
    with app.app_context():
        db.session.add(make_book(**{field: value}))
        with pytest.raises(IntegrityError):
            db.session.commit()


def test_editing_a_book_raises_its_version(app):
    """Each saved edit adds 1 to the version, so the edit screen can catch stale changes."""
    with app.app_context():
        db.session.add(make_book())
        db.session.commit()
        book = db.session.execute(db.select(Book)).scalar_one()
        book.price = Decimal("12.99")
        db.session.commit()
        assert book.version == 2