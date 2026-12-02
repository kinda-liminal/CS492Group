
"""Tests for book stock updates."""

from decimal import Decimal

import pytest

from bookstore.extensions import db
from bookstore.models import Book, StockMovement
from bookstore.services.stock import (
    BookNotFoundError,
    DuplicateSourceKeyError,
    InsufficientStockError,
    update_stock,
)


def make_book(**changes):
    """Create a book with valid default values."""
    values = {
        "title": "The Hobbit",
        "author": "J. R. R. Tolkien",
        "genre": "Fantasy",
        "condition": "New",
        "price": Decimal("14.99"),
        "quantity": 10,
    }
    values.update(changes)
    return Book(**values)


def test_increase_stock(app):
    """Increasing stock updates quantity and records the movement."""
    with app.app_context():
        book = make_book()
        db.session.add(book)
        db.session.commit()

        result = update_stock(book.book_id, 5, "purchase-001")

        assert result == 15

        updated_book = db.session.get(Book, book.book_id)
        assert updated_book.quantity == 15

        movement = db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "purchase-001"
            )
        )
        assert movement.quantity_change == 5
        assert movement.book_id == book.book_id


def test_decrease_stock(app):
    """Decreasing stock updates quantity and records the movement."""
    with app.app_context():
        book = make_book()
        db.session.add(book)
        db.session.commit()

        result = update_stock(book.book_id, -3, "sale-001")

        assert result == 7

        updated_book = db.session.get(Book, book.book_id)
        assert updated_book.quantity == 7

        movement = db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "sale-001"
            )
        )
        assert movement.quantity_change == -3


def test_insufficient_stock_is_rejected(app):
    """A decrease cannot make stock negative."""
    with app.app_context():
        book = make_book(quantity=2)
        db.session.add(book)
        db.session.commit()

        with pytest.raises(InsufficientStockError):
            update_stock(book.book_id, -5, "sale-002")

        updated_book = db.session.get(Book, book.book_id)
        assert updated_book.quantity == 2

        assert db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "sale-002"
            )
        ) is None


def test_duplicate_source_key_is_rejected(app):
    """A source key cannot process the same movement twice."""
    with app.app_context():
        book = make_book()
        db.session.add(book)
        db.session.commit()

        update_stock(book.book_id, 5, "purchase-002")

        with pytest.raises(DuplicateSourceKeyError):
            update_stock(book.book_id, 5, "purchase-002")

        updated_book = db.session.get(Book, book.book_id)
        assert updated_book.quantity == 15

        movements = db.session.scalars(
            db.select(StockMovement).where(
                StockMovement.source_key == "purchase-002"
            )
        ).all()
        assert len(movements) == 1


def test_missing_book_is_rejected(app):
    """An update cannot be made for a book that does not exist."""
    with app.app_context():
        with pytest.raises(BookNotFoundError):
            update_stock(999999, 5, "purchase-003")


@pytest.mark.parametrize(
    "quantity_change, source_key",
    [
        (0, "zero-001"),
        (1.5, "decimal-001"),
        (True, "boolean-001"),
        (5, ""),
        (5, "   "),
    ],
)
def test_invalid_stock_update_is_rejected(app, quantity_change, source_key):
    """Zero changes, non-integer changes, and blank keys are rejected."""
    with app.app_context():
        with pytest.raises(ValueError):
            update_stock(1, quantity_change, source_key)
