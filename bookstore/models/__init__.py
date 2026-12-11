"""The database tables. Import each model here, so migrations can see its table."""
"""Use # noqa: F401 to tell linters to skip warnings on unused imports"""
from .audit_log import AuditLogEntry  # noqa: F401
from .staff import Role, StaffAccount # noqa: F401
from .book import Book # noqa: F401

from .stock_movement import StockMovement  # noqa: F401
from .sale import Sale, SaleItem  # noqa: F401

