"""Tests for sorting the inventory list."""
from decimal import Decimal

import pytest

from test_book_screens import add_book, log_in_as

TITLES = ("Dune", "Emma", "The Hobbit")


@pytest.fixture
def inventory(app, client):
    """Three books with different titles, authors, and prices."""
    log_in_as(app, client, "Employee")
    add_book(app)
    add_book(app, title="Dune", author="Frank Herbert", isbn=None, price=Decimal("9.50"))
    add_book(app, title="Emma", author="Jane Austen", isbn=None, price=Decimal("45.00"))


def titles_in_page_order(client, **options):
    """The three titles in the order the inventory list shows them."""
    response = client.get("/books", query_string=options)
    assert response.status_code == 200
    page = response.get_data(as_text=True)
    return sorted(TITLES, key=lambda title: page.index(f"<td>{title}</td>"))


def test_list_is_sorted_by_title_when_no_sort_is_given(client, inventory):
    """The list starts sorted by title, from A to Z."""
    assert titles_in_page_order(client) == ["Dune", "Emma", "The Hobbit"]


@pytest.mark.parametrize("sort, order, expected", [
    ("title", "desc", ["The Hobbit", "Emma", "Dune"]),
    ("author", "asc", ["Dune", "The Hobbit", "Emma"]),
    ("author", "desc", ["Emma", "The Hobbit", "Dune"]),
    ("price", "asc", ["Dune", "The Hobbit", "Emma"]),
    ("price", "desc", ["Emma", "The Hobbit", "Dune"]),
])
def test_list_sorts_by_the_selected_column_and_order(client, inventory, sort, order, expected):
    """The list can be sorted by title, author, or price, in either order."""
    assert titles_in_page_order(client, sort=sort, order=order) == expected


def test_unknown_sort_falls_back_to_title(client, inventory):
    """A sort value that is not in the list sorts by title."""
    assert titles_in_page_order(client, sort="quantity; DROP TABLE books") == ["Dune", "Emma", "The Hobbit"]


def test_sort_works_with_a_filter(client, inventory):
    """Sorting applies to the filtered results."""
    response = client.get("/books", query_string={"min_price": "10", "sort": "price", "order": "desc"})
    page = response.get_data(as_text=True)
    assert "<td>Dune</td>" not in page
    assert page.index("<td>Emma</td>") < page.index("<td>The Hobbit</td>")


def test_page_links_keep_the_sort(app, client):
    """The links to other pages keep the selected sort and order."""
    log_in_as(app, client, "Employee")
    for number in range(1, 27):
        add_book(app, title=f"Volume {number:02d}", isbn=None)
    page = client.get("/books", query_string={"sort": "price", "order": "desc"}).get_data(as_text=True)
    assert "sort=price" in page
    assert "order=desc" in page