
"""Services for updating book inventory."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Book, StockMovement


class StockUpdateError(Exception):
    """Base exception for stock update errors."""


class BookNotFoundError(StockUpdateError):
    """Raised when the requested book does not exist."""


class DuplicateSourceKeyError(StockUpdateError):
    """Raised when a source key has already been used."""


class InsufficientStockError(StockUpdateError):
    """Raised when a stock decrease would make quantity negative."""


def update_stock(book_id, quantity_change, source_key):
    """Update book quantity and record the movement atomically."""

    if not isinstance(quantity_change, int) or isinstance(quantity_change, bool):
        raise ValueError("Quantity change must be an integer.")

    if quantity_change == 0:
        raise ValueError("Quantity change cannot be zero.")

    if not isinstance(source_key, str) or not source_key.strip():
        raise ValueError("A source key is required.")

    source_key = source_key.strip()

    try:
        session = db.session()

        transaction = (
            session.begin_nested()
            if session.in_transaction()
            else session.begin()
        )

        with transaction:
            existing_movement = db.session.scalar(
                select(StockMovement).where(
                    StockMovement.source_key == source_key
                )
            )

            if existing_movement is not None:
                raise DuplicateSourceKeyError(
                    f"Source key '{source_key}' has already been used."
                )

            book = db.session.get(Book, book_id)

            if book is None:
                raise BookNotFoundError(
                    f"Book with ID {book_id} was not found."
                )

            new_quantity = book.quantity + quantity_change

            if new_quantity < 0:
                raise InsufficientStockError(
                    "Stock quantity cannot be negative."
                )

            book.quantity = new_quantity

            movement = StockMovement(
                book_id=book.book_id,
                quantity_change=quantity_change,
                source_key=source_key,
            )
            db.session.add(movement)

    except IntegrityError:
        db.session.rollback()

        existing_movement = db.session.scalar(
            select(StockMovement).where(
                StockMovement.source_key == source_key
            )
        )

        if existing_movement is not None:
            raise DuplicateSourceKeyError(
                f"Source key '{source_key}' has already been used."
            )

        raise

    return new_quantity
