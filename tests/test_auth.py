"""Tests for the staff tables, the first owner account, and login and logout"""
from bookstore.auth import LOGIN_ERROR
from bookstore.extensions import db
from bookstore.models import Role, StaffAccount

def add_staff(app, username="sam", password="right-password", is_active=True):
    """Save an Employee account for a test."""
    with app.app_context():
        role = db.session.scalars(db.select(Role).filter_by(name="Employee")).one()
        staff = StaffAccount(username=username, role=role, is_active=is_active)
        staff.set_password(password)
        db.session.add(staff)
        db.session.commit()


def test_migrations_add_the_three_roles(app):
    with app.app_context():
        names = set(db.session.scalars(db.select(Role.name)))
        assert names == {"Owner", "Manager", "Employee"}


def test_password_is_kept_only_as_a_hash(app):
    add_staff(app)
    with app.app_context():
        staff = db.session.scalars(db.select(StaffAccount)).one()
        assert staff.password_hash != "right-password"
        assert staff.password_hash.startswith("$argon2")
        assert staff.check_password("right-password")
        assert not staff.check_password("wrong-password")


def test_create_owner_makes_only_one_owner(app):
    runner = app.test_cli_runner()
    first = runner.invoke(args=["auth", "create-owner", "--username", "boss", "--password", "pw-12345"])
    second = runner.invoke(args=["auth", "create-owner", "--username", "boss2", "--password", "pw-12345"])
    assert first.exit_code == 0
    assert second.exit_code != 0
    with app.app_context():
        owner = db.session.scalars(db.select(StaffAccount)).one()
        assert owner.role.name == "Owner"


def test_login_and_logout(app, client):
    add_staff(app)
    response = client.post("/login", data={"username": "sam", "password": "right-password"})
    assert response.status_code == 302
    with client.session_transaction() as session:
        assert "staff_id" in session
    client.post("/logout")
    with client.session_transaction() as session:
        assert "staff_id" not in session


def test_all_login_errors_show_the_same_message(app, client):
    add_staff(app)
    add_staff(app, username="gone", is_active=False)
    tries = [
        {"username": "nobody", "password": "right-password"},
        {"username": "sam", "password": "wrong-password"},
        {"username": "gone", "password": "right-password"},
    ]
    for data in tries:
        page = client.post("/login", data=data).get_data(as_text=True)
        assert LOGIN_ERROR in page