"""Create the dashboard password hash for .env:

docker compose run --rm --no-deps dashboard python -m dashboard.passwd
# or locally: uv run python -m dashboard.passwd
"""

import getpass
import sys

from dashboard.security import hash_password

MIN_LEN = 12


def main() -> None:
    pw = getpass.getpass("New dashboard password: ")
    if len(pw) < MIN_LEN:
        sys.exit(f"Password must be at least {MIN_LEN} characters.")
    if getpass.getpass("Repeat password: ") != pw:
        sys.exit("Passwords do not match.")
    print("\nPut this line in .env:\n")
    print(f"DASHBOARD_PASSWORD_HASH={hash_password(pw)}")


if __name__ == "__main__":
    main()
