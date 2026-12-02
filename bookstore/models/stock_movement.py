""""Saves changes within Book Inventory table"""

from datetime import datetime, timezone

from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..extensions import db

def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class StockMovement(db.Model):

    __tablename__ = "stock_movements"

    movement_id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.book_id"), nullable=False)
    quantity_change: Mapped[int] = mapped_column(Integer, nullable=False)
    source_key: Mapped[str] = mapped_column(
        String, unique=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(default=utc_now, nullable=False)