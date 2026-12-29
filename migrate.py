"""Updates the database tables. Runs every file in migrations/ in order.

    python migrate.py            (dry run: tries everything, then undoes it)
    python migrate.py --apply    (really updates the database)

It uses DATABASE_URL from .env. Check the address it prints before you use --apply.
"""
import argparse
import sys
from pathlib import Path

import db

MIGRATIONS = Path(__file__).parent / "migrations"


def table_names(connection):
    rows = connection.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
    return {row["table_name"] for row in rows}


def main():
    parser = argparse.ArgumentParser(description="Update the database tables. Changes nothing without --apply.")
    parser.add_argument("--apply", action="store_true", help="really update the database")
    args = parser.parse_args()

    with db.connect() as connection:
        print(f"Database: {connection.info.host}")
        before = table_names(connection)
        if "runners" not in before:
            sys.exit("Stopped: there is no runners table. Run schema.sql on this database first.")
        # One transaction: either every file works or nothing changes
        with connection.transaction(force_rollback=not args.apply):
            for file in sorted(MIGRATIONS.glob("*.sql")):
                connection.execute(file.read_text(encoding="utf-8"))
                print(f"  {file.name}: ok")
            added = sorted(table_names(connection) - before)
        print("New tables:", ", ".join(added) or "none, they already exist")

    print("Done." if args.apply else "\nDry run only, nothing was changed. Add --apply to update the database.")


if __name__ == "__main__":
    main()
