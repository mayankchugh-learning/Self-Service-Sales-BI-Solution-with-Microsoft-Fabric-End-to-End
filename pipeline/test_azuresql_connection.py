"""
Verify that this machine can reach Azure SQL. Does not load Excel.

Run this LOCALLY — it needs a real network path to your Azure SQL server and
ODBC Driver 18 for SQL Server installed. Also allow your client IP under the
server Networking settings (Allow Azure services alone is not enough for this script).

  python pipeline/test_azuresql_connection.py

pip install pyodbc sqlalchemy --break-system-packages

Do not commit real passwords. Prefer env vars or a local untracked override.
"""
import os
import re
import sys
import urllib

from sqlalchemy import create_engine, text

# ---- EDIT THESE FOUR VALUES (or set env vars) ----
SERVER = os.environ.get("SSBI_AZURE_SQL_SERVER", "sales-ssbi-azure-sql-server.database.windows.net")
DATABASE = os.environ.get("SSBI_AZURE_SQL_DATABASE", "SalesSSBI_AzureSQL")
USERNAME = os.environ.get("SSBI_AZURE_SQL_USERNAME", "dbaadmin")
PASSWORD = os.environ.get("SSBI_AZURE_SQL_PASSWORD", "4321@ssaP")
# ---------------------------------


def build_engine():
    params = urllib.parse.quote_plus(
        f"Driver={{ODBC Driver 18 for SQL Server}};"
        f"Server=tcp:{SERVER},1433;"
        f"Database={DATABASE};"
        f"Uid={USERNAME};Pwd={PASSWORD};"
        f"Encrypt=yes;TrustServerCertificate=no;LoginTimeout=30;"
    )
    return create_engine(f"mssql+pyodbc:///?odbc_connect={params}")


def hint_for_error(exc: BaseException) -> str:
    msg = str(exc)
    lower = msg.lower()
    ip_match = re.search(r"IP address '([\d.]+)'", msg)
    client_ip = ip_match.group(1) if ip_match else None

    # Check specific Azure/SQL codes first. Do not match on "ODBC Driver 18" —
    # that string appears in every error from this driver, including firewall blocks.
    if "40615" in msg or "40532" in msg or "not allowed to access" in lower:
        ip_bit = f" ({client_ip})" if client_ip else ""
        return (
            f"Azure SQL firewall is blocking this client IP{ip_bit}. "
            "Portal: SQL server → Networking → Firewalls and virtual networks → "
            "add a client IP rule (or Add your client IPv4 address). "
            "Wait up to 5 minutes, then re-run this script."
        )
    if "18456" in lower or "login failed" in lower:
        return "SQL login failed. Check USERNAME / PASSWORD (and that SQL auth is enabled on the server)."
    if "im002" in lower or "data source name not found" in lower:
        return "ODBC Driver 18 for SQL Server is not installed (or not visible to this Python)."
    if "timeout" in lower or "hyt00" in lower or "08001" in msg:
        return "Could not reach the server. Check SERVER name, internet, firewall, and that port 1433 is not blocked."
    return "See the error above. Typical causes: wrong server/database name, firewall, driver, or credentials."


def test_connection(engine) -> None:
    print("Testing Azure SQL connection...")
    print(f"  Server:   {SERVER}")
    print(f"  Database: {DATABASE}")
    print(f"  Username: {USERNAME}")
    print()

    # create_engine() does not open a socket. This SELECT forces a real handshake.
    with engine.connect() as conn:
        row = conn.execute(
            text(
                "SELECT "
                "DB_NAME() AS db_name, "
                "SUSER_SNAME() AS login_name, "
                "@@SERVERNAME AS server_name, "
                "GETUTCDATE() AS utc_now"
            )
        ).mappings().one()

    print("Connection OK.")
    print(f"  Connected as: {row['login_name']}")
    print(f"  Database:     {row['db_name']}")
    print(f"  SQL server:   {row['server_name']}")
    print(f"  UTC time:     {row['utc_now']}")


def main() -> int:
    if PASSWORD in ("", "your_actual_password"):
        print(
            "Set SSBI_AZURE_SQL_PASSWORD (or edit PASSWORD in this file) before running. "
            "Do not commit real credentials.",
            file=sys.stderr,
        )
        return 1

    engine = build_engine()
    try:
        test_connection(engine)
    except Exception as exc:
        print("Connection FAILED.")
        print(f"  {type(exc).__name__}: {exc}")
        print(f"  Hint: {hint_for_error(exc)}")
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
