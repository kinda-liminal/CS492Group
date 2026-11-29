"""Permission checks for each page and action. Each role gets only what its work needs."""
from functools import wraps

from flask import abort, g, redirect, request, url_for

from ..extensions import db
from ..models import AuditLogEntry

def login_required(view):
    """Send anyone who is not logged in to the login page."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.staff is None:
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped

def roles_required(*role_names):
    """Let only the listed roles in. Record every denied attempt in the audit log."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.staff is None:
                return redirect(url_for("auth.login"))
            if g.staff.role.name not in role_names:
                db.session.add(AuditLogEntry(
                    staff_id=g.staff.staff_id,
                    action="access denied",
                    entity_type=request.endpoint,
                ))
                db.session.commit()
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator