"""Tests for inventory search and pagination."""
import pytest

from test_book_screens import add_book, log_in_as


def search_page(client, search, page=1):
    """Return the inventory HTML for a search and page number."""
    response = client.get("/books", query_string={"search": search, "page": page})
    assert response.status_code == 200
    return response.get_data(as_text=True)


@pytest.mark.parametrize("search", ["hobbit", "HOBBIT", "tolkien", "TOLKIEN"])
def test_case_insensitive_search(app, client, search):
    """Title and author searches ignore case."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="Dune", author="Frank Herbert", isbn="9780441172719")
    page = search_page(client, search)
    assert "The Hobbit" in page
    assert "Dune" not in page


@pytest.mark.parametrize("search", ["9780547928227", "978-0-547-92822-7"])
def test_exact_isbn_search(app, client, search):
    """A complete ISBN matches with or without hyphens."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="Dune", author="Frank Herbert", isbn="9780441172719")
    page = search_page(client, search)
    assert "The Hobbit" in page
    assert "Dune" not in page


def test_partial_isbn_search(app, client):
    """A partial ISBN does not match a book."""
    log_in_as(app, client, "Employee")
    add_book(app)
    page = search_page(client, "978")
    assert "The Hobbit" not in page
    assert "No Results" in page


def test_removed_book_search(app, client):
    """Inactive books are excluded from search results."""
    log_in_as(app, client, "Employee")
    add_book(app, is_active=False)
    add_book(app, title="Hobbit Companion", isbn=None)
    page = search_page(client, "hobbit")
    assert "The Hobbit" not in page
    assert "Hobbit Companion" in page


def test_no_results(app, client):
    """An unmatched search displays No Results."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="Unnumbered Book", isbn=None)
    page = search_page(client, "nonexistent")
    assert "No Results" in page
    assert "The Hobbit" not in page
    assert "Unnumbered Book" not in page


def test_search_pagination(app, client):
    """The first page contains 25 matches and the second contains the rest."""
    log_in_as(app, client, "Employee")
    for number in range(1, 27):
        add_book(app, title=f"Volume {number:02d}", isbn=None)
    add_book(app, title="Unrelated Book", author="Another Author", isbn=None)
    first_page = search_page(client, "Volume")
    second_page = search_page(client, "Volume", page=2)
    for number in range(1, 26):
        assert f"Volume {number:02d}" in first_page
        assert f"Volume {number:02d}" not in second_page
    assert "Volume 26" not in first_page
    assert "Volume 26" in second_page
    assert "Unrelated Book" not in first_page
    assert "Unrelated Book" not in second_page


@pytest.mark.parametrize("search, expected, excluded", [
    ("%", "100% Complete", "Under_score"),
    ("_", "Under_score", "100% Complete"),
])
def test_literal_wildcards(app, client, search, expected, excluded):
    """Percent signs and underscores are literal search characters."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="100% Complete", isbn=None)
    add_book(app, title="Under_score", isbn=None)
    page = search_page(client, search)
    assert expected in page
    assert excluded not in page
    assert "The Hobbit" not in page
