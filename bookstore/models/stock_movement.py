"""The stock movements table."""

from datetime import datetime

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db
from .audit_log import utc_now


class StockMovement(db.Model):
    """Represent a recorded change in a book's stock."""
    __tablename__ = "stock_movements"

    movement_id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.book_id"), nullable=False)
    quantity_change: Mapped[int] = mapped_column(Integer, nullable=False)
    source_key: Mapped[str] = mapped_column(
        String, unique=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)