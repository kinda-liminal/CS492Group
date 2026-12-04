
"""Tests for book inventory routes."""

from decimal import Decimal

from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Book, Role, StaffAccount


def add_account(app, username, role_name):
    """Create a staff account for testing."""
    with app.app_context():
        role = db.session.scalars(
            db.select(Role).filter_by(name=role_name)
        ).one()
        staff = StaffAccount(username=username, role=role)
        staff.set_password("right-password")
        db.session.add(staff)
        db.session.commit()


def log_in(client, username):
    """Log in with the test password."""
    client.post(
        "/login",
        data={"username": username, "password": "right-password"},
    )


def book_data(**overrides):
    """Return valid book form data."""
    data = {
        "title": "Test Book",
        "author": "Test Author",
        "isbn": "9780547928227",
        "genre": "Fiction",
        "condition": "Good",
        "price": "12.50",
        "quantity": "5",
    }
    data.update(overrides)
    return data


def test_owner_can_add_book_and_audit_log(app, client):
    """An Owner can add a book and create its audit entry."""
    add_account(app, "boss", "Owner")
    log_in(client, "boss")

    response = client.post(
        "/books/new",
        data=book_data(),
        follow_redirects=True,
    )

    assert response.status_code == 200

    with app.app_context():
        book = db.session.scalars(
            db.select(Book).filter_by(isbn="9780547928227")
        ).one()
        assert book.title == "Test Book"
        assert book.price == Decimal("12.50")
        assert book.is_active is True
        assert book.low_stock_threshold == 1

        audit = db.session.scalars(
            db.select(AuditLogEntry).filter_by(action="add book")
        ).one()
        assert audit.entity_type == "book"
        assert audit.entity_id == book.book_id


def test_manager_can_add_book(app, client):
    """A Manager can add a book."""
    add_account(app, "manager", "Manager")
    log_in(client, "manager")

    response = client.post(
        "/books/new",
        data=book_data(),
        follow_redirects=True,
    )

    assert response.status_code == 200

    with app.app_context():
        assert db.session.scalars(
            db.select(Book).filter_by(isbn="9780547928227")
        ).one()


def test_employee_cannot_add_book(app, client):
    """An Employee cannot access the Add Book route."""
    add_account(app, "employee", "Employee")
    log_in(client, "employee")

    response = client.post("/books/new", data=book_data())

    assert response.status_code == 403


def test_duplicate_isbn_is_rejected(app, client):
    """A duplicate ISBN is rejected without creating another book."""
    add_account(app, "boss", "Owner")
    log_in(client, "boss")

    client.post("/books/new", data=book_data())

    response = client.post(
        "/books/new",
        data=book_data(title="Another Book"),
    )

    assert response.status_code == 400
    assert "A book with that ISBN already exists." in response.get_data(
        as_text=True
    )

    with app.app_context():
        books = db.session.scalars(
            db.select(Book).filter_by(isbn="9780547928227")
        ).all()
        assert len(books) == 1


def test_negative_values_are_rejected(app, client):
    """Negative prices and quantities are rejected."""
    add_account(app, "boss", "Owner")
    log_in(client, "boss")

    for field in ("price", "quantity"):
        response = client.post(
            "/books/new",
            data=book_data(**{field: "-1"}),
        )

        assert response.status_code == 400
        assert "negative" in response.get_data(as_text=True)

    with app.app_context():
        assert db.session.scalars(db.select(Book)).all() == []
        assert db.session.scalars(db.select(AuditLogEntry)).all() == []
