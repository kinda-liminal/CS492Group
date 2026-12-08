"""Sales and the books in each sale. A saved sale is never changed or deleted."""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db
from .audit_log import utc_now


class Sale(db.Model):
    """One completed sale, in the store or online."""

    __tablename__ = "sales"
    __table_args__ = (
        CheckConstraint("channel IN ('IN_STORE', 'ONLINE')", name="ck_sales_channel"),
        CheckConstraint("payment_method IN ('CASH', 'CARD', 'ONLINE')", name="ck_sales_payment_method"),
        CheckConstraint("subtotal >= 0 AND tax >= 0 AND total >= 0", name="ck_sales_money_nonnegative"),
    )

    sale_id: Mapped[int] = mapped_column(primary_key=True)
    sale_datetime: Mapped[datetime] = mapped_column(default=utc_now)
    # Online sales have no staff member, so a sale can be saved without one.
    staff_id: Mapped[int | None] = mapped_column(ForeignKey("staff_accounts.staff_id"))
    channel: Mapped[str] = mapped_column(String(10))
    payment_method: Mapped[str] = mapped_column(String(10))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    tax: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    items: Mapped[list["SaleItem"]] = relationship(back_populates="sale")


class SaleItem(db.Model):
    """One book in a sale, with its price at the time of the sale."""

    __tablename__ = "sale_items"
    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_sale_items_quantity_positive"),
        CheckConstraint("unit_price >= 0", name="ck_sale_items_unit_price_nonnegative"),
    )

    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.sale_id"), primary_key=True)
    book_id: Mapped[int] = mapped_column(ForeignKey("books.book_id"), primary_key=True)
    quantity: Mapped[int]
    # The price is copied from the book, so a later price change does not change a saved sale.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))

    sale: Mapped[Sale] = relationship(back_populates="items")
    book: Mapped["Book"] = relationship()

    def line_total(self):
        """The quantity times the unit price."""
        return self.quantity * self.unit_price