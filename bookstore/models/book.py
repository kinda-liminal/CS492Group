"""book inventory page."""

from sqlalchemy import Boolean, CheckConstraint, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db

class Book(db.Model):
    """Book availbilty page."""
    __tablename__ = "book"

    __table_args__ = (
        CheckConstraint("price >= 0", name ="ck_books_price_nonnegative"),
        CheckConstraint( "quantity >= 0", name ="ck_books_quantity_nonnegative"),
        CheckConstraint(
            "low_stock_threshold >=0", name ="ck_books_low_stock_nonnegative"
        ),
    )
    book_id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    author: Mapped[str] = mapped_column(String(150), nullable=False)
    isbn: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    genre: Mapped[str] = mapped_column(String(50), nullable=False)
    condition: Mapped[str] = mapped_column(String(30), nullable=False)
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_stock_threshold: Mapped[int] = mapped_column(
        Integer, default=5, nullable=False
    )
    active: Mapped[bool] = mapped_column(Boolean, default=True , nullable=False)
    version : Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    __mapper_args__ = {"version_id_col": version}