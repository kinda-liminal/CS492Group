"""Tests for inventory filters and filtered pagination."""
from decimal import Decimal
from html import unescape
import re
from urllib.parse import parse_qs, urlsplit

import pytest

from test_book_screens import add_book, log_in_as


@pytest.fixture
def inventory(app, client):
    """Create three active books with distinct filter values."""
    log_in_as(app, client, "Employee")
    add_book(app, title="The Hobbit", price=Decimal("10.00"))
    add_book(app, title="Dune", isbn=None, genre="Science Fiction",
             condition="Good", price=Decimal("20.00"), quantity=0)
    add_book(app, title="Dracula", isbn=None, genre="Horror",
             condition="Fair", price=Decimal("30.00"), quantity=2)


def filter_page(client, expected_status=200,**filters):
    """Return inventory HTML for the supplied filter parameters."""
    response = client.get("/books", query_string=filters)
    assert response.status_code == expected_status
    return response.get_data(as_text=True)


@pytest.mark.parametrize("filters, expected", [
    ({"genre": "Fantasy"}, ["The Hobbit"]),
    ({"genre": "Science Fiction"}, ["Dune"]),
    ({"min_price": "20"}, ["Dune", "Dracula"]),
    ({"max_price": "20"}, ["The Hobbit", "Dune"]),
    ({"min_price": "10", "max_price": "20"}, ["The Hobbit", "Dune"]),
    ({"min_price": "20", "max_price": "20"}, ["Dune"]),
    ({"condition": "Good"}, ["Dune"]),
    ({"condition": "New"}, ["The Hobbit"]),
    ({"availability": "in_stock"}, ["The Hobbit", "Dracula"]),
    ({"availability": "out_of_stock"}, ["Dune"]),
    ({}, ["The Hobbit", "Dune", "Dracula"]),
])
def test_individual_filters(client, inventory, filters, expected):
    """Each filter includes matching books and excludes nonmatching books."""
    page = filter_page(client, **filters)
    for title in ("The Hobbit", "Dune", "Dracula"):
        assert (title in page) == (title in expected)


@pytest.mark.parametrize("filters", [
    {"genre": "Unknown"},
    {"condition": "Unknown"},
    {"min_price": "100"},
    {"min_price": "30", "max_price": "10"},
])
def test_filter_no_results(client, inventory, filters):
    """Unmatched filters display No Results rather than No books yet."""
    page = filter_page(client, **filters)
    assert "No Results" in page
    assert "No books yet" not in page
    for title in ("The Hobbit", "Dune", "Dracula"):
        assert title not in page


@pytest.mark.parametrize("field", ["min_price", "max_price"])
@pytest.mark.parametrize("value", ["invalid", "-1", "NaN", "Infinity"])
def test_invalid_price(client, inventory, field, value):
    """Invalid prices show an error without applying either price restriction."""
    filters = {"min_price": "20", "max_price": "20"}
    filters[field] = value
    page = filter_page(client, expected_status=400, **filters)
    assert "Enter a valid price range." in page
    for title in ("The Hobbit", "Dune", "Dracula"):
        assert title in page


def test_removed_books_and_filter_options(app, client, inventory):
    """Removed books cannot appear in results or supply dropdown options."""
    add_book(app, title="Removed Volume", isbn=None, genre="Removed Genre",
             condition="Removed Condition", is_active=False)
    page = filter_page(client)
    assert "Removed Volume" not in page
    assert "Removed Genre" not in page
    assert "Removed Condition" not in page
    page = filter_page(client, genre="Removed Genre")
    assert "Removed Volume" not in page
    assert "No Results" in page


def test_unique_filter_options(app, client, inventory):
    """Repeated genres and conditions appear only once in their dropdowns."""
    add_book(app, title="Another Fantasy Book", isbn=None)
    page = filter_page(client)
    assert page.count("<option value=\"Fantasy\"") == 1
    assert page.count("<option value=\"New\"") == 1


def test_filtered_pagination(app, client):
    """Pagination links retain the selected filter and show only matching books."""
    log_in_as(app, client, "Employee")
    for number in range(1, 27):
        add_book(app, title=f"Volume {number:02d}", isbn=None)
    add_book(app, title="Unrelated Book", isbn=None, genre="History")
    first_page = filter_page(client, genre="Fantasy")
    links = [unescape(link) for link in re.findall(r"href=\"([^\"]+)\"", first_page)]
    next_links = [link for link in links if parse_qs(urlsplit(link).query).get("page") == ["2"]]
    assert next_links
    for link in next_links:
        assert parse_qs(urlsplit(link).query).get("genre") == ["Fantasy"]
    response = client.get(next_links[0])
    assert response.status_code == 200
    second_page = response.get_data(as_text=True)
    for number in range(1, 26):
        assert f"Volume {number:02d}" in first_page
        assert f"Volume {number:02d}" not in second_page
    assert "Volume 26" not in first_page
    assert "Volume 26" in second_page
    assert "Unrelated Book" not in first_page
    assert "Unrelated Book" not in second_page
