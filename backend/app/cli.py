from __future__ import annotations

import argparse
import getpass
import secrets
import sys

from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.auth import _hash_password
from app.db.migrations.runner import upgrade_database
from app.db.models.organization import Organization
from app.db.models.user import User
from app.db.session import SessionLocal


def create_user(
    email: str,
    full_name: str,
    organization_name: str,
    organization_id: int | None,
) -> int:
    email = str(TypeAdapter(EmailStr).validate_python(email)).strip().lower()
    full_name = full_name.strip()
    organization_name = organization_name.strip()
    if not full_name or len(full_name) > 255:
        raise ValueError("name must contain 1 to 255 characters")
    if not organization_name or len(organization_name) > 255:
        raise ValueError("organization must contain 1 to 255 characters")
    password = getpass.getpass("Password (minimum 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if len(password) < 12:
        raise ValueError("password must be at least 12 characters")
    if password != confirmation:
        raise ValueError("passwords do not match")

    upgrade_database()
    with SessionLocal.begin() as db:
        if db.scalar(select(User.id).where(User.email == email)) is not None:
            raise ValueError("email is already registered")
        if organization_id is None:
            organization = Organization(
                name=organization_name,
                slug=f"org-{secrets.token_hex(12)}",
            )
            db.add(organization)
            db.flush()
        else:
            organization = db.get(Organization, organization_id)
            if organization is None:
                raise ValueError("organization ID does not exist")
        user = User(
            email=email,
            full_name=full_name,
            password_hash=_hash_password(password),
            organization=organization,
        )
        db.add(user)
        db.flush()
        user_id = user.id
        selected_organization_id = organization.id
    print(f"Created user ID {user_id} in organization ID {selected_organization_id}.")
    return selected_organization_id


def main() -> int:
    parser = argparse.ArgumentParser(description="ContextIQ administration commands")
    subparsers = parser.add_subparsers(dest="command", required=True)
    create_user_parser = subparsers.add_parser(
        "create-user", help="create a user or add one to an existing organization"
    )
    create_user_parser.add_argument("--email", required=True)
    create_user_parser.add_argument("--name", required=True)
    create_user_parser.add_argument("--organization", required=True)
    create_user_parser.add_argument("--organization-id", type=int)
    arguments = parser.parse_args()
    try:
        create_user(
            arguments.email,
            arguments.name,
            arguments.organization,
            arguments.organization_id,
        )
    except (ValueError, ValidationError, IntegrityError) as error:
        print(f"Could not create user: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
