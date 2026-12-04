"""Tests for book stock updates."""

from decimal import Decimal

import pytest
from flask import app

from bookstore.extensions import db
from bookstore.models import Book, StockMovement, stock_movement
from bookstore.services.stock import (
    BookNotFoundError,
    DuplicateSourceKeyError,
    InsufficientStockError,
    adjust_stock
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

        book_id = book.book_id
        result = adjust_stock(book_id, 5, "purchase-001")

        assert result == 15
        db.session.commit()

    with app.app_context():
        updated_book = db.session.get(Book, book_id)
        assert updated_book.quantity == 15

        movement = db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "purchase-001"
            )
        )
        assert movement.quantity_change == 5
        assert movement.book_id == book_id


def test_decrease_stock(app):
    """Decreasing stock updates quantity and records the movement."""
    with app.app_context():
        book = make_book()
        db.session.add(book)
        db.session.commit()

        book_id = book.book_id
        result = adjust_stock(book_id, -3, "sale-001")

        assert result == 7
        db.session.commit()

    with app.app_context():
        updated_book = db.session.get(Book, book_id)
        assert updated_book.quantity == 7

        movement = db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "sale-001"
            )
        )
        assert movement.quantity_change == -3
        assert movement.book_id == book_id


def test_insufficient_stock_is_rejected(app):
    """A decrease cannot make stock negative."""
    with app.app_context():
        book = make_book(quantity=2)
        db.session.add(book)
        db.session.commit()

        book_id = book.book_id

        with pytest.raises(InsufficientStockError):
            adjust_stock(book_id, -5, "sale-002")

        db.session.rollback()

    with (app.app_context()):
        updated_book = db.session.get(Book, book_id)
        assert updated_book.quantity == 2

        movement = db.session.scalar(
            db.select(StockMovement).where(
                StockMovement.source_key == "sale-002"
            )
        )
        assert movement is None


def test_duplicate_source_key_is_rejected(app):
    """A source key cannot process the same movement twice."""
    with app.app_context():
        book = make_book()
        db.session.add(book)
        db.session.commit()

        book_id = book.book_id
        adjust_stock(book.book_id, 5, "purchase-002")
        db.session.commit()

        with pytest.raises(DuplicateSourceKeyError):
            adjust_stock(book_id, 5, "purchase-002")

        db.session.rollback()

    with app.app_context():
        updated_book = db.session.get(Book, book_id)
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
            adjust_stock(999999, 5, "purchase-003")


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
            adjust_stock(1, quantity_change, source_key)

def test_rollback(app):
    with app.app_context():
        book_one = make_book(title="Book one", quantity=10)
        book_two = make_book(title="Book two", quantity=2)

        db.session.add_all([book_one, book_two])
        db.session.commit()

        book_one_id = book_one.book_id
        book_two_id = book_two.book_id

        adjust_stock(book_one_id, 5, "rollback-001")

        with pytest.raises(InsufficientStockError):
            adjust_stock(book_two_id, -5, "rollback-002")

        db.session.rollback()

    with app.app_context():
        saved_book_one = db.session.get(Book, book_one_id)
        saved_book_two = db.session.get(Book, book_two_id)

        assert saved_book_one.quantity == 10
        assert saved_book_two.quantity == 2

        movements = db.session.scalars(
            db.select(StockMovement).where(
                StockMovement.source_key.in_(
                    ["rollback-001", "rollback-002"]
                )
            )
        ).all()

        assert len(movements) == 0