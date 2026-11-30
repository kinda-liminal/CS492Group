"""Book inventory model."""

from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db


class Book(db.Model):
    """A book in the bookstore inventory table."""

    __tablename__ = "books"

    __table_args__ = (
        CheckConstraint("price >= 0", name="ck_books_price_nonnegative"),
        CheckConstraint("quantity >= 0", name="ck_books_quantity_nonnegative"),
        CheckConstraint(
            "low_stock_threshold >= 0",
            name="ck_books_low_stock_nonnegative",
        ),
    )

    book_id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str] = mapped_column(String(150), nullable=False)
    # Many books from before 1970 have no ISBN, so a book can be saved without one.
    isbn: Mapped[str | None] = mapped_column(String(20), unique=True, nullable=True)
    genre: Mapped[str] = mapped_column(String(50), nullable=False)
    condition: Mapped[str] = mapped_column(String(30), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_stock_threshold: Mapped[int] = mapped_column(
        Integer, default=1, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __mapper_args__ = {
        "version_id_col": version,
    }