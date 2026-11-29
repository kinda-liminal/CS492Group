"""Log in, log out, and make the first Owner account."""
import click
from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from ..extensions import db
from ..models import Role, StaffAccount

bp = Blueprint("auth", __name__)

LOGIN_ERROR = "The Username or Password is incorrect"


@bp.before_app_request
def load_logged_in_staff():
    """Put the logged-in staff member in g.staff"""
    staff_id = session.get("staff_id")
    g.staff = db.session.get(StaffAccount, staff_id) if staff_id else None


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Show the login form and log the staff member in."""
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        staff = db.session.scalars(db.select(StaffAccount).filter_by(username=username)).first()
        if staff is None or not staff.is_active or not staff.check_password(password):
            flash(LOGIN_ERROR, "error")
        else:
            session.clear()
            session["staff_id"] = staff.staff_id
            return redirect(url_for("main.index"))
    return render_template("auth/login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    """End the session and go back to the login page"""
    session.clear()
    return redirect(url_for("auth.login"))


@bp.cli.command("create-owner")
@click.option("--username", prompt=True)
@click.password_option()
def create_owner(username, password):
    """Make the first Owner account. Later accounts come from the Owner screen."""
    owner_role = db.session.scalars(db.select(Role).filter_by(name="Owner")).one()
    if db.session.scalars(db.select(StaffAccount).filter_by(role_id=owner_role.role_id)).first():
        raise click.ClickException("An Owner account already exists.")
    owner = StaffAccount(username=username, role=owner_role)
    owner.set_password(password)
    db.session.add(owner)
    db.session.commit()
    click.echo(f"Made the Owner account {username}.")