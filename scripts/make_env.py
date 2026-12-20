"""Create the .env file for first-time setup.

Usage: python scripts/make_env.py admin@earthscape.org yourpassword
Existing .env is never overwritten.
"""
import base64
import os
import secrets
import sys

BASE = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ENV_PATH = os.path.join(BASE, ".env")
EXAMPLE_PATH = os.path.join(BASE, ".env.example")


def main():
    if os.path.exists(ENV_PATH):
        print(".env already exists, keeping it as it is.")
        return
    email = sys.argv[1] if len(sys.argv) > 1 else "admin@earthscape.org"
    password = sys.argv[2] if len(sys.argv) > 2 else "admin12345"

    values = {
        "SECRET_KEY": secrets.token_hex(32),
        # Fernet keys are 32 random bytes, urlsafe base64 encoded.
        "ENCRYPTION_KEY": base64.urlsafe_b64encode(os.urandom(32)).decode(),
        "ADMIN_EMAIL": email,
        "ADMIN_PASSWORD": password,
    }

    lines = []
    if os.path.exists(EXAMPLE_PATH):
        with open(EXAMPLE_PATH, encoding="utf-8") as f:
            for line in f:
                key = line.split("=", 1)[0].strip() if "=" in line else ""
                if key in values:
                    lines.append("%s=%s\n" % (key, values.pop(key)))
                else:
                    lines.append(line)
    for key, value in values.items():
        lines.append("%s=%s\n" % (key, value))

    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.writelines(lines)
    print(".env created for admin:", email)


if __name__ == "__main__":
    main()
