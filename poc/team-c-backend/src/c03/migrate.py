"""Apply the C03 schema and synthetic seed. Usage:
    python -m c03.migrate            # migrate + seed (idempotent)
    python -m c03.migrate --reset    # drop public schema first (C03-only DB)
"""

from __future__ import annotations

import argparse

from . import db


def main() -> None:
    parser = argparse.ArgumentParser(description="C03 migrate (C03-only database)")
    parser.add_argument("--reset", action="store_true", help="drop and recreate public schema first")
    args = parser.parse_args()
    applied = db.migrate(reset=args.reset)
    print("applied:", ",".join(applied))


if __name__ == "__main__":
    main()
