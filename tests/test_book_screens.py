"""Tests for the inventory list and the Add Book screen."""
import pytest

from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Book, Role, StaffAccount

HOBBIT = {
    "title": "The Hobbit",
    "author": "J. R. R. Tolkien",
    "isbn": "9780547928227",
    "genre": "Fantasy",
    "condition": "New",
    "price": "14.99",
    "quantity": "3",
    "low_stock_threshold": "1",
}


def log_in_as(app, client, role_name):
    """Make a staff account with the given role and log it in."""
    with app.app_context():
        role = db.session.scalars(db.select(Role).filter_by(name=role_name)).one()
        staff = StaffAccount(username=role_name.lower(), role=role)
        staff.set_password("right-password")
        db.session.add(staff)
        db.session.commit()
    client.post("/login", data={"username": role_name.lower(), "password": "right-password"})


def count_books(app):
    """How many books are saved."""
    with app.app_context():
        return len(db.session.scalars(db.select(Book)).all())


@pytest.mark.parametrize("role_name", ["Owner", "Manager"])
def test_owner_and_manager_can_add_a_book(app, client, role_name):
    """An added book is saved, written to the audit log, and shown on the list."""
    log_in_as(app, client, role_name)
    response = client.post("/books/new", data=HOBBIT, follow_redirects=True)
    assert "The Hobbit" in response.get_data(as_text=True)
    with app.app_context():
        book = db.session.scalars(db.select(Book)).one()
        assert book.quantity == 3
        entry = db.session.scalars(db.select(AuditLogEntry).filter_by(action="add book")).one()
        assert entry.entity_type == "book"
        assert entry.entity_id == book.book_id


def test_employee_cannot_add_a_book(app, client):
    """An Employee gets a 403 on the form and on the save, and no book is saved."""
    log_in_as(app, client, "Employee")
    assert client.get("/books/new").status_code == 403
    assert client.post("/books/new", data=HOBBIT).status_code == 403
    assert count_books(app) == 0


def test_employee_sees_the_list_without_the_add_link(app, client):
    """Every role can open the list, but only Owners and Managers get the Add link."""
    log_in_as(app, client, "Employee")
    response = client.get("/books")
    assert response.status_code == 200
    assert "Add a book" not in response.get_data(as_text=True)


def test_inventory_list_sends_visitors_to_login(client):
    """Someone who is not logged in can't see the inventory."""
    response = client.get("/books")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


def test_duplicate_isbn_shows_an_error(app, client):
    """A second book with the same ISBN is rejected with a message."""
    log_in_as(app, client, "Owner")
    client.post("/books/new", data=HOBBIT)
    response = client.post("/books/new", data={**HOBBIT, "title": "Another Book"})
    assert response.status_code == 400
    assert "A book with that ISBN already exists." in response.get_data(as_text=True)
    assert count_books(app) == 1


@pytest.mark.parametrize("field", ["price", "quantity", "low_stock_threshold"])
def test_negative_numbers_are_rejected(app, client, field):
    """Price, quantity, and threshold can't go below 0."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, field: "-1"})
    assert response.status_code == 400
    assert "be negative." in response.get_data(as_text=True)
    assert count_books(app) == 0


def test_missing_field_is_rejected(app, client):
    """A book with an empty title is not saved."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, "title": ""})
    assert response.status_code == 400
    assert "Fill in every field." in response.get_data(as_text=True)
    assert count_books(app) == 0