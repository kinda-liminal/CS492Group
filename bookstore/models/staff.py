"""Staff accounts and their roles."""
from datetime import datetime

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ..extensions import db

password_hasher = PasswordHasher()

class Role(db.Model):
    """One role: Owner, Manager, or Employee"""
    __tablename__= "roles"

    role_id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]  = mapped_column(String(20), unique=True)

class StaffAccount(db.Model):
    """One staff login. The password is kept only as a hash"""

    __tablename__ = "staff_accounts"

    staff_id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.role_id"))
    failed_logins: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None]
    is_active: Mapped[bool] = mapped_column(default=True)

    role: Mapped[Role] = relationship()

    def set_password(self, password):
        """save the hash. Argon adds a random salt to each hash. No one likes an unsalted hash"""
        self.password_hash = password_hasher.hash(password)

    def check_password(self, password):
        """true when the password matches the saved hash"""
        try:
            return password_hasher.verify(self.password_hash, password)
        except (VerificationError, InvalidHashError):
            return False

    