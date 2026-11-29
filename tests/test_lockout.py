"""Tests for the account lockout and the session timeout."""
from datetime import timedelta

from bookstore.auth import LOCKED_ERROR, LOGIN_ERROR
from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Role, StaffAccount

def add_sam(app):
    """Save an Employee account called sam and return its ID."""
    with app.app_context():
        role = db.session.scalars(db.select(Role).filter_by(name="Employee")).one()
        sam = StaffAccount(username="sam", role=role)
        sam.set_password("right-password")
        db.session.add(sam)
        db.session.commit()
        return sam.staff_id


def try_login(client, password):
    """Try to log in as sam and return the page text."""
    response = client.post("/login", data={"username": "sam", "password": password})
    return response.get_data(as_text=True)


def test_five_wrong_passwords_lock_the_account(app, client):
    sam_id = add_sam(app)
    for _ in range(5):
        assert LOGIN_ERROR in try_login(client, "wrong-password")
    with app.app_context():
        assert db.session.get(StaffAccount, sam_id).locked_until is not None
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="lock account")).one()


def test_locked_account_cannot_log_in_with_the_right_password(app, client):
    add_sam(app)
    for _ in range(5):
        try_login(client, "wrong-password")
    page = try_login(client, "right-password")
    assert LOCKED_ERROR in page
    with client.session_transaction() as session:
        assert "staff_id" not in session


def test_good_login_resets_the_failed_count(app, client):
    sam_id = add_sam(app)
    for _ in range(4):
        try_login(client, "wrong-password")
    try_login(client, "right-password")
    with app.app_context():
        assert db.session.get(StaffAccount, sam_id).failed_logins == 0


def test_session_ends_after_ten_minutes_with_no_input(app, client):
    add_sam(app)
    try_login(client, "right-password")
    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(minutes=10)
    with client.session_transaction() as session:
        assert session.permanent is True