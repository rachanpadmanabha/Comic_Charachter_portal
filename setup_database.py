"""Sets up the portal's database: imports the characters and creates an admin account.

    python setup_database.py

Safe to run again. It never replaces characters that are already there.
"""
import getpass
import sys

from portal.config import ROOT, database
from portal.data import PortalError, connect, hash_password

DUMP = ROOT / "Extras" / "portal.sql"


def statements(text):
    """The export's statements, one by one. Each ends at a line that ends in a semicolon."""
    lines = []
    for line in text.splitlines():
        if not lines and (not line.strip() or line.startswith("--")):
            continue
        lines.append(line)
        if line.rstrip().endswith(";"):
            yield "\n".join(lines).rstrip().rstrip(";")
            lines = []


def main():
    name = database()["database"]
    if not name.replace("_", "").isalnum():
        sys.exit(f"\"{name}\" can't be used as a database name. Use letters, digits and underscores.")
    try:
        db = connect(create=True)
    except PortalError as error:
        sys.exit(f"{error.title}. {error.detail}")
    cur = db.cursor(buffered=True)

    cur.execute("SHOW TABLES")
    tables = {row[0].lower() for row in cur.fetchall()}
    if "protagonist" in tables:
        print(f"\"{name}\" already has its characters, so they were left alone.")
    elif tables - {"admin"}:
        sys.exit(f"\"{name}\" holds tables from something else. Set PORTAL_DB_NAME to use another database.")
    else:
        for statement in statements(DUMP.read_text(encoding="utf-8")):
            cur.execute(statement)
        db.commit()
        print(f"Characters, teams and stats imported into \"{name}\".")

    cur.execute("CREATE TABLE IF NOT EXISTS admin (admin_id VARCHAR(50) PRIMARY KEY, password VARCHAR(255) NOT NULL)")
    cur.execute("SELECT COUNT(*) FROM admin")
    if cur.fetchone()[0]:
        print("There is already an admin account.")
    else:
        admin_id = input("Choose an admin ID (leave empty to skip): ").strip()
        if admin_id:
            password = getpass.getpass("Choose a password: ")
            if not password:
                sys.exit("No password given, so no account was created. Run this again to add one.")
            cur.execute("INSERT INTO admin VALUES (%s, %s)", (admin_id, hash_password(password)))
            db.commit()
            print(f"Admin account \"{admin_id}\" created.")
    db.close()
    print("Ready. Start the portal with: python homepage.py")


if __name__ == "__main__":
    main()
