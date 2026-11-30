
"""Tests for the book inventory model."""

from decimal import Decimal

from sqlalchemy import inspect

from bookstore.extensions import db
from bookstore.models import Book


def test_migrations_make_the_book_table(app):
    """Verify that the books table exists."""
    with app.app_context():
        assert "books" in inspect(db.engine).get_table_names()


def test_book_saves(app):
    """Verify that a book can be saved to the database."""
    with app.app_context():
        book = Book(
            title="Test Book",
            author="Test Author",
            isbn="9780000000001",
            genre="Fiction",
            condition="Good",
            price=Decimal("12.50"),
            quantity=3,
        )

        db.session.add(book)
        db.session.commit()

        saved_book = db.session.scalars(db.select(Book)).one()

        assert saved_book.title == "Test Book"
        assert saved_book.price == Decimal("12.50")
        assert saved_book.low_stock_threshold == 1
        assert saved_book.is_active is True
