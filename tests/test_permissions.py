"""Tests for the login and role permission checks."""
from bookstore.auth.permissions import roles_required
from bookstore.extensions import db
from bookstore.models import AuditLogEntry, Role, StaffAccount

def log_in_as(app, client, role_name):
    """Make a staff account with the given role and log it in."""
    with app.app_context():
        role = db.session.scalars(db.select(Role).filter_by(name=role_name)).one()
        staff = StaffAccount(username=role_name.lower(), role=role)
        staff.set_password("right-password")
        db.session.add(staff)
        db.session.commit()
    client.post("/login", data={"username": role_name.lower(), "password": "right-password"})


def add_owner_only_page(app):
    """Add a page that only the Owner can open, for the tests."""
    @roles_required("Owner")
    def owner_only():
        return "owner page"

    app.add_url_rule("/owner-only", "owner_only", owner_only)


def test_home_page_opens_when_logged_in(app, client):
    log_in_as(app, client, "Employee")
    response = client.get("/")
    assert response.status_code == 200
    assert "Pacific Coast Book Store" in response.get_data(as_text=True)



def test_owner_can_open_an_owner_page(app, client):
    add_owner_only_page(app)
    log_in_as(app, client, "Owner")
    response = client.get("/owner-only")
    assert response.status_code == 200


def test_wrong_role_is_denied_and_logged(app, client):
    add_owner_only_page(app)
    log_in_as(app, client, "Employee")
    response = client.get("/owner-only")
    assert response.status_code == 403
    with app.app_context():
        entry = db.session.scalars(db.select(AuditLogEntry)).one()
        assert entry.action == "access denied"
        assert entry.entity_type == "owner_only"


def test_role_page_sends_visitors_to_login(app, client):
    add_owner_only_page(app)
    response = client.get("/owner-only")
    assert response.status_code == 302
    assert "/login" in response.headers["Location"]