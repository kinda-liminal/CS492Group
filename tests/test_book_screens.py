"""Tests for the inventory list, Add Book, Edit Book, Remove Book, and the book validation."""
from decimal import Decimal

import pytest

from bookstore.books import CONFLICT_ERROR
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
}
ISBN_ERROR = "Enter a valid ISBN-10 or ISBN-13, or leave it empty."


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


def add_book(app, **changes):
    """Save The Hobbit straight to the database, with the given changes, and return its ID."""
    values = {**HOBBIT, "price": Decimal("14.99"), "quantity": 3, **changes}
    with app.app_context():
        book = Book(**values)
        db.session.add(book)
        db.session.commit()
        return book.book_id


def edit_form(**changes):
    """The Edit Book form for The Hobbit at version 1, with the given changes."""
    form = {name: HOBBIT[name] for name in ("title", "author", "isbn", "genre", "condition", "price")}
    form["version"] = "1"
    form.update(changes)
    return form


@pytest.mark.parametrize("role_name", ["Owner", "Manager"])
def test_owner_and_manager_can_add_a_book(app, client, role_name):
    """An added book is saved, written to the audit log, and shown on the list."""
    log_in_as(app, client, role_name)
    response = client.post("/books/new", data=HOBBIT, follow_redirects=True)
    assert "The Hobbit" in response.get_data(as_text=True)
    with app.app_context():
        book = db.session.scalars(db.select(Book)).one()
        assert book.quantity == 3
        assert book.low_stock_threshold == 1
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
    """A second book with the same ISBN is rejected, even when it is typed with hyphens."""
    log_in_as(app, client, "Owner")
    client.post("/books/new", data=HOBBIT)
    response = client.post("/books/new", data={**HOBBIT, "title": "Another Book", "isbn": "978-0-547-92822-7"})
    assert response.status_code == 400
    assert "A book with that ISBN already exists." in response.get_data(as_text=True)
    assert count_books(app) == 1


@pytest.mark.parametrize("field", ["price", "quantity"])
def test_negative_numbers_are_rejected(app, client, field):
    """Price and quantity can't go below 0."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, field: "-1"})
    assert response.status_code == 400
    assert "be negative." in response.get_data(as_text=True)
    assert count_books(app) == 0


@pytest.mark.parametrize("field, message", [
    ("title", "Enter a title."),
    ("author", "Enter an author."),
    ("genre", "Enter a genre."),
    ("condition", "Enter the condition."),
    ("price", "Enter a price."),
])
def test_each_empty_field_gets_its_own_error(app, client, field, message):
    """A required field that is left empty shows its own message, and the book is not saved."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, field: ""})
    assert response.status_code == 400
    assert message in response.get_data(as_text=True)
    assert count_books(app) == 0


def test_several_bad_fields_all_show_their_errors(app, client):
    """Every bad field gets its message in the same response."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, "title": "", "price": "-1", "isbn": "12345"})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Enter a title." in page
    assert "be negative." in page
    assert ISBN_ERROR in page
    assert count_books(app) == 0


def test_books_without_an_isbn_are_saved(app, client):
    """The ISBN is optional, and two books can both have none."""
    log_in_as(app, client, "Owner")
    client.post("/books/new", data={**HOBBIT, "isbn": ""})
    client.post("/books/new", data={**HOBBIT, "isbn": "", "title": "Another Book"})
    with app.app_context():
        books = db.session.scalars(db.select(Book)).all()
        assert len(books) == 2
        assert all(book.isbn is None for book in books)


@pytest.mark.parametrize("isbn", ["9780547928228", "12345", "97805479282AB"])
def test_bad_isbns_are_rejected(app, client, isbn):
    """A wrong check digit, a wrong length, and letters are all rejected."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, "isbn": isbn})
    assert response.status_code == 400
    assert ISBN_ERROR in response.get_data(as_text=True)
    assert count_books(app) == 0


@pytest.mark.parametrize("typed, saved", [
    ("978-0-547-92822-7", "9780547928227"),
    ("0-306-40615-2", "0306406152"),
    ("080442957x", "080442957X"),
])
def test_good_isbns_are_saved_without_hyphens(app, client, typed, saved):
    """An ISBN-13 or ISBN-10 is accepted with or without hyphens, and always saved the same way."""
    log_in_as(app, client, "Owner")
    client.post("/books/new", data={**HOBBIT, "isbn": typed})
    with app.app_context():
        assert db.session.scalars(db.select(Book)).one().isbn == saved


@pytest.mark.parametrize("price", ["abc", "NaN", "Infinity"])
def test_price_that_is_not_a_number_is_rejected(app, client, price):
    """The price has to be a real number."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, "price": price})
    assert response.status_code == 400
    assert "Price must be a number." in response.get_data(as_text=True)
    assert count_books(app) == 0


def test_quantity_that_is_not_a_whole_number_is_rejected(app, client):
    """The quantity has to be a whole number."""
    log_in_as(app, client, "Owner")
    response = client.post("/books/new", data={**HOBBIT, "quantity": "1.5"})
    assert response.status_code == 400
    assert "Quantity must be a whole number." in response.get_data(as_text=True)
    assert count_books(app) == 0


def test_edit_saves_the_change_and_raises_the_version(app, client):
    """A good edit is saved, written to the audit log, and adds 1 to the version."""
    book_id = add_book(app)
    log_in_as(app, client, "Manager")
    response = client.post(f"/books/{book_id}/edit", data=edit_form(price="19.99"))
    assert response.status_code == 302
    with app.app_context():
        book = db.session.get(Book, book_id)
        assert book.price == Decimal("19.99")
        assert book.version == 2
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="edit book")).one()


def test_edit_with_an_old_version_is_not_saved(app, client):
    """When someone else saved the book first, the late edit gets the conflict message."""
    book_id = add_book(app)
    log_in_as(app, client, "Owner")
    client.post(f"/books/{book_id}/edit", data=edit_form(price="19.99"))
    response = client.post(f"/books/{book_id}/edit", data=edit_form(title="The Hobbit, Second Edition"))
    assert response.status_code == 409
    assert CONFLICT_ERROR in response.get_data(as_text=True)
    with app.app_context():
        book = db.session.get(Book, book_id)
        assert book.title == "The Hobbit"
        assert book.price == Decimal("19.99")


def test_edit_rejects_the_isbn_of_another_book(app, client):
    """An edit can't give a book the ISBN that a different book already has."""
    add_book(app)
    dune_id = add_book(app, title="Dune", author="Frank Herbert", isbn="9780441172719")
    log_in_as(app, client, "Owner")
    response = client.post(f"/books/{dune_id}/edit", data=edit_form(title="Dune"))
    assert response.status_code == 400
    assert "A book with that ISBN already exists." in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Book, dune_id).isbn == "9780441172719"


def test_edit_rejects_a_bad_isbn(app, client):
    """Edit Book checks the ISBN the same way Add Book does."""
    book_id = add_book(app)
    log_in_as(app, client, "Owner")
    response = client.post(f"/books/{book_id}/edit", data=edit_form(isbn="12345"))
    assert response.status_code == 400
    assert ISBN_ERROR in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Book, book_id).isbn == HOBBIT["isbn"]


def test_edit_can_take_the_isbn_off_a_book(app, client):
    """Saving an edit with an empty ISBN leaves the book with no ISBN."""
    book_id = add_book(app)
    log_in_as(app, client, "Owner")
    client.post(f"/books/{book_id}/edit", data=edit_form(isbn=""))
    with app.app_context():
        assert db.session.get(Book, book_id).isbn is None


def test_employee_cannot_edit_or_remove_a_book(app, client):
    """An Employee gets a 403 on Edit and Remove, and the book stays as it was."""
    book_id = add_book(app)
    log_in_as(app, client, "Employee")
    assert client.get(f"/books/{book_id}/edit").status_code == 403
    assert client.post(f"/books/{book_id}/edit", data=edit_form(title="Changed")).status_code == 403
    assert client.post(f"/books/{book_id}/remove").status_code == 403
    with app.app_context():
        book = db.session.get(Book, book_id)
        assert book.title == "The Hobbit"
        assert book.is_active is True


def test_remove_asks_first_then_hides_the_book(app, client):
    """Opening Remove only asks. Confirming marks the book inactive and takes it off the list."""
    book_id = add_book(app)
    log_in_as(app, client, "Manager")
    page = client.get(f"/books/{book_id}/remove").get_data(as_text=True)
    assert "Yes, remove it" in page
    with app.app_context():
        assert db.session.get(Book, book_id).is_active is True
    response = client.post(f"/books/{book_id}/remove", follow_redirects=True)
    assert "No books yet." in response.get_data(as_text=True)
    with app.app_context():
        assert db.session.get(Book, book_id).is_active is False
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="remove book")).one()


def test_removed_book_cannot_be_edited(app, client):
    """A removed book gives a 404 on Edit."""
    book_id = add_book(app, is_active=False)
    log_in_as(app, client, "Owner")
    assert client.get(f"/books/{book_id}/edit").status_code == 404

@pytest.mark.parametrize("role_name", ["Owner", "Manager"])
def test_owner_and_manager_can_update_low_stock_thresholds(app, client, role_name):
    """Owner and Manager can update low stock thresholds."""
    book_id = add_book(app)
    log_in_as(app, client, role_name)

    response = client.post(
        f"/books/{book_id}/edit",
        data=edit_form(low_stock_threshold="5"),
    )

    assert response.status_code == 302
    with app.app_context():
        book = db.session.get(Book, book_id)
        assert book.low_stock_threshold == 5
        assert book.version == 2

def test_employee_cannot_update_low_stock_thresholds(app, client):
    """Employee can update low stock thresholds."""
    book_id = add_book(app)
    log_in_as(app, client, "Employee")

    response = client.post(
        f"/books/{book_id}/edit",
        data=edit_form(low_stock_threshold="5"),
    )

    assert response.status_code == 403
    with app.app_context():
        assert db.session.get(Book, book_id).low_stock_threshold == 1

@pytest.mark.parametrize("threshold", ["-1", "1.5", "abc"])
def test_invalid_low_stock_threshold_is_rejected(app, client, threshold):
        """Invalid low stock threshold is rejected."""
        book_id = add_book(app)
        log_in_as(app, client, "Owner")

        response = client.post(
            f"/books/{book_id}/edit",
            data=edit_form(low_stock_threshold=threshold),
        )
        assert response.status_code == 400
        with app.app_context():
            assert db.session.get(Book, book_id).low_stock_threshold == 1

def test_dashboard_warns_when_stock_is_below_threshold(app, client):
    """Dashboard warns when stock is below threshold."""
    add_book(app, quantity=2, low_stock_threshold=5)
    log_in_as(app, client, "Employee")

    response = client.get("/")

    assert response.status_code == 200
    assert b"The Hobbit" in response.data
    assert b"Only 2 in stock" in response.data
    assert b"Low-stock threshold" in response.data

def test_dashboard_does_not_warn_when_stock_meets_threshold(app, client):
    """Dashboard warns when stock is above threshold."""
    add_book(app, quantity=5, low_stock_threshold=5)
    log_in_as(app, client, "Employee")

    response = client.get("/")

    assert response.status_code == 200
    assert b"No low-stock warnings" in response.data
    assert b"Only 5 in stock" not in response.data

def test_dashboard_excludes_inactive_books_from_warnings(app, client):
    """Dashboard warns when stock is above threshold."""
    add_book(app, quantity=0, low_stock_threshold=5, is_active=False)
    log_in_as(app, client, "Employee")

    response = client.get("/")

    assert response.status_code == 200
    assert b"No low-stock warnings" in response.data
    assert b"The Hobbit" not in response.data