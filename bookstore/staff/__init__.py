"""The Owner screen: make staff accounts, change roles, unlock, and deactivate."""
from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from ..auth.permissions import roles_required
from ..extensions import db
from ..models import AuditLogEntry, Role, StaffAccount

bp = Blueprint("staff", __name__, url_prefix="/staff")


def record(action, staff):
    """Write one account change to the audit log."""
    db.session.add(AuditLogEntry(
        staff_id=g.staff.staff_id,
        action=action,
        entity_type="staff_account",
        entity_id=staff.staff_id,
    ))


@bp.route("")
@roles_required("Owner")
def index():
    """List every staff account, with the form to make a new one."""
    accounts = db.session.scalars(db.select(StaffAccount).order_by(StaffAccount.username)).all()
    roles = db.session.scalars(db.select(Role).order_by(Role.role_id)).all()
    return render_template("staff/index.html", accounts=accounts, roles=roles)


@bp.route("", methods=["POST"])
@roles_required("Owner")
def create():
    """Make a new staff account with a role."""
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    role = db.session.get(Role, request.form.get("role_id", type=int))
    if not username or not password or role is None:
        flash("Error: Enter a username, a password, and a role.", "error")
    elif db.session.scalars(db.select(StaffAccount).filter_by(username=username)).first():
        flash("Error: That username is already in use.", "error")
    else:
        staff = StaffAccount(username=username, role=role)
        staff.set_password(password)
        db.session.add(staff)
        db.session.flush()
        record("create account", staff)
        db.session.commit()
        flash(f"Made the account {username}.", "success")
    return redirect(url_for("staff.index"))


@bp.route("/<int:staff_id>/role", methods=["POST"])
@roles_required("Owner")
def change_role(staff_id):
    """Give an account a different role."""
    staff = db.get_or_404(StaffAccount, staff_id)
    role = db.session.get(Role, request.form.get("role_id", type=int))
    if role is None:
        flash("Error: Select a role.", "error")
    else:
        staff.role = role
        record("change role", staff)
        db.session.commit()
        flash(f"{staff.username} is now {role.name}.", "success")
    return redirect(url_for("staff.index"))


@bp.route("/<int:staff_id>/unlock", methods=["POST"])
@roles_required("Owner")
def unlock(staff_id):
    """Remove the lock from an account and reset its failed logins."""
    staff = db.get_or_404(StaffAccount, staff_id)
    staff.locked_until = None
    staff.failed_logins = 0
    record("unlock account", staff)
    db.session.commit()
    flash(f"Unlocked {staff.username}.", "success")
    return redirect(url_for("staff.index"))


@bp.route("/<int:staff_id>/deactivate", methods=["POST"])
@roles_required("Owner")
def deactivate(staff_id):
    """Turn off an account. The account stays, so past sales still show who made them."""
    staff = db.get_or_404(StaffAccount, staff_id)
    if staff.staff_id == g.staff.staff_id:
        flash("Error: You cannot deactivate your own account.", "error")
    else:
        staff.is_active = False
        record("deactivate account", staff)
        db.session.commit()
        flash(f"Deactivated {staff.username}.", "success")
    return redirect(url_for("staff.index"))


