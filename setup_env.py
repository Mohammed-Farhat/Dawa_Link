"""Makes your local `.env` from `.env.example`, with the one value that must be your own.

    python setup_env.py        (or: python3 setup_env.py)

It needs nothing but Python 3. It never overwrites a `.env` that already exists, and it
sends nothing anywhere: everything stays on this machine.

What it fills in:
- APP_SECRET_KEY: the app's own secret (the API refuses to start without one).

What it copies as it is: DEMO_ACCOUNTS_PASSWORD, the one password of the demo accounts.
It is the same on every clone and written in the README, so that a reviewer can log in
at once; the accounts are invented and live on your own machine.

What it leaves for you: which model the assistant uses, and your key for it. Open `.env`
and set the three lines it names at the end.
"""

import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / ".env.example"
TARGET = HERE / ".env"


def main() -> int:
    if TARGET.exists():
        print(".env already exists: nothing was changed.")
        print("Delete it first if you want a new one (your keys in it would be lost).")
        return 1
    if not EXAMPLE.exists():
        print("Run this from the repository's folder: .env.example was not found.")
        return 1

    values = {"APP_SECRET_KEY": secrets.token_urlsafe(32)}
    demo_password = ""
    lines = []
    for line in EXAMPLE.read_text(encoding="utf-8").splitlines():
        name = line.split("=", 1)[0]
        if name == "DEMO_ACCOUNTS_PASSWORD":
            demo_password = line.split("=", 1)[1].strip()
        lines.append(f"{name}={values[name]}" if line == f"{name}=" and name in values else line)
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")

    print(".env was created.")
    print()
    print("Demo accounts (already confirmed, no email needed):")
    print("  clients     client01@demo.dawalink.test to client40@demo.dawalink.test")
    print("  pharmacies  pharmacy01@demo.dawalink.test to pharmacy60@demo.dawalink.test")
    print("  who is where: docs/demo_accounts.md")
    print(f"  password    {demo_password or '(none: set DEMO_ACCOUNTS_PASSWORD in .env)'}")
    print("  (the same on every clone; it is in the README and in .env)")
    print()
    print("For the assistant, open .env and set these three lines, then save:")
    print("  with an OpenRouter key:")
    print("    LLM_PROVIDER=openrouter")
    print("    LLM_MODEL=anthropic/claude-haiku-5.5")
    print("    OPENROUTER_API_KEY=<your key>")
    print("  or with a key of Anthropic's own API:")
    print("    LLM_PROVIDER=anthropic")
    print("    LLM_MODEL=claude-haiku-5-5")
    print("    ANTHROPIC_API_KEY=<your key>")
    print("Without a key everything works except the assistant, which says it is unavailable.")
    print()
    print("Then start everything:")
    print("  docker compose up --build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
