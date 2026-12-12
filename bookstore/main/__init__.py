"""The home page."""
from flask import Blueprint, render_template

from ..auth.permissions import login_required
from ..extensions import db
from ..models import Book

bp = Blueprint("main", __name__)


@bp.route("/")
@login_required
def index():
    """show the dashboard and any active books below their thresholds"""
    low_stock_books = db.session.scalars(
        db.select(Book).where(
            Book.is_active,
            Book.quantity < Book.low_stock_threshold,
        )
        .order_by(Book.title)
    ).all()

    return render_template(
        "main/index.html",
        low_stock_books=low_stock_books,
    )