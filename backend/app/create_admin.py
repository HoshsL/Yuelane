"""Provision a hosted administrator without exposing a plaintext password in the CLI."""

import argparse
from getpass import getpass

from pydantic import ValidationError

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.schemas.account import AccountCreate
from app.services.accounts import ExistingAccount, create_account


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a Yuelane hosted administrator")
    parser.add_argument("handle")
    args = parser.parse_args()
    if not get_settings().auth_required:
        parser.exit(1, "Enable YUELANE_AUTH_REQUIRED and select the hosted database first.\n")
    password = getpass("Password: ")
    if password != getpass("Repeat password: "):
        parser.exit(1, "Passwords do not match.\n")
    try:
        credentials = AccountCreate(handle=args.handle, password=password)
    except ValidationError:
        parser.exit(1, "Use a 3-48 character account name and a password of at least 12 characters.\n")
    with get_session_factory()() as session:
        try:
            create_account(session, handle=credentials.handle, password=credentials.password, admin=True)
        except ExistingAccount:
            parser.exit(1, "This account name already exists.\n")
    print("Administrator created.")


if __name__ == "__main__":
    main()
