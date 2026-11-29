"""Book Inventory and book creation"""

from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import roles_required
from ..extensions import db
from ..models import Book

bp = Blueprint('book', __name__, url_prefix='/book')

@bp.route("")
@roles_required('ad')