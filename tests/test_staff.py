"""Tests for the Owner screen."""
from datetime import datetime, timedelta

from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Role, StaffAccount


def add_account(app, username, role_name):
    """Save a staff account with the given role and return its ID."""
    with app.app_context():
        role = db.session.scalars(db.select(Role).filter_by(name=role_name)).one()
        staff = StaffAccount(username=username, role=role)
        staff.set_password("right-password")
        db.session.add(staff)
        db.session.commit()
        return staff.staff_id


def log_in(client, username):
    """Log in with the test password."""
    client.post("/login", data={"username": username, "password": "right-password"})


def test_only_the_owner_can_open_the_staff_screen(app, client):
    add_account(app, "boss", "Owner")
    add_account(app, "sam", "Employee")
    log_in(client, "sam")
    assert client.get("/staff").status_code == 403
    client.post("/logout")
    log_in(client, "boss")
    assert client.get("/staff").status_code == 200


def test_owner_makes_an_account(app, client):
    add_account(app, "boss", "Owner")
    log_in(client, "boss")
    with app.app_context():
        manager_role = db.session.scalars(db.select(Role).filter_by(name="Manager")).one()
        manager_role_id = manager_role.role_id
    client.post("/staff", data={"username": "max", "password": "new-password", "role_id": manager_role_id})
    with app.app_context():
        max_account = db.session.scalars(db.select(StaffAccount).filter_by(username="max")).one()
        assert max_account.role.name == "Manager"
        assert max_account.check_password("new-password")
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="create account")).one()


def test_owner_rejects_a_duplicate_username(app, client):
    add_account(app, "boss", "Owner")
    add_account(app, "sam", "Employee")
    log_in(client, "boss")
    response = client.post("/staff", data={"username": "sam", "password": "x", "role_id": 1}, follow_redirects=True)
    assert "That username is already in use." in response.get_data(as_text=True)
    with app.app_context():
        assert len(db.session.scalars(db.select(StaffAccount).filter_by(username="sam")).all()) == 1


def test_owner_changes_a_role(app, client):
    add_account(app, "boss", "Owner")
    sam_id = add_account(app, "sam", "Employee")
    log_in(client, "boss")
    with app.app_context():
        manager_role_id = db.session.scalars(db.select(Role).filter_by(name="Manager")).one().role_id
    client.post(f"/staff/{sam_id}/role", data={"role_id": manager_role_id})
    with app.app_context():
        assert db.session.get(StaffAccount, sam_id).role.name == "Manager"
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="change role")).one()


def test_owner_unlocks_an_account(app, client):
    add_account(app, "boss", "Owner")
    sam_id = add_account(app, "sam", "Employee")
    with app.app_context():
        sam = db.session.get(StaffAccount, sam_id)
        sam.failed_logins = 5
        sam.locked_until = datetime.now() + timedelta(minutes=15)
        db.session.commit()
    log_in(client, "boss")
    client.post(f"/staff/{sam_id}/unlock")
    with app.app_context():
        sam = db.session.get(StaffAccount, sam_id)
        assert sam.locked_until is None
        assert sam.failed_logins == 0


def test_owner_deactivates_an_account(app, client):
    boss_id = add_account(app, "boss", "Owner")
    sam_id = add_account(app, "sam", "Employee")
    log_in(client, "boss")
    client.post(f"/staff/{sam_id}/deactivate")
    client.post(f"/staff/{boss_id}/deactivate")
    with app.app_context():
        assert db.session.get(StaffAccount, sam_id).is_active is False
        assert db.session.get(StaffAccount, boss_id).is_active is True
        assert db.session.scalars(db.select(AuditLogEntry).filter_by(action="deactivate account")).one()


