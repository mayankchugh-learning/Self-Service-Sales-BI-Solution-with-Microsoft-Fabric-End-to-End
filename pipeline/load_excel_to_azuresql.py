"""
Loads data/sources/Sales_Excel_Source.xlsx into the four Azure SQL tables created in the
Execution Runbook (Phase 4).

Run this LOCALLY — it needs a real network path to your Azure SQL server and
ODBC Driver 18 for SQL Server installed. Also allow your client IP under the
server Networking settings (Allow Azure services alone is not enough for this script).

pip install pyodbc sqlalchemy pandas openpyxl --break-system-packages

Do not commit real passwords. Prefer env vars or a local untracked override.
"""
import os
import urllib
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine

ROOT = Path(__file__).resolve().parent.parent
EXCEL_PATH = ROOT / "data" / "sources" / "Sales_Excel_Source.xlsx"

# ---- EDIT THESE FOUR VALUES (or set env vars) ----
SERVER = os.environ.get("SSBI_AZURE_SQL_SERVER", "sales-ssbi-azure-sql-server.database.windows.net")
DATABASE = os.environ.get("SSBI_AZURE_SQL_DATABASE", "SalesSSBI_AzureSQL")
USERNAME = os.environ.get("SSBI_AZURE_SQL_USERNAME", "dbaadmin")
PASSWORD = os.environ.get("SSBI_AZURE_SQL_PASSWORD", "4321@ssaP")
# ---------------------------------

if PASSWORD in ("", "your_actual_password"):
    raise SystemExit(
        "Set SSBI_AZURE_SQL_PASSWORD (or edit PASSWORD in this file) before running. "
        "Do not commit real credentials."
    )

# Standard SQL-auth connection (most common path — leave Entra block commented
# unless Connection strings show Entra-only / no fabricadmin SQL login)
params = urllib.parse.quote_plus(
    f"Driver={{ODBC Driver 18 for SQL Server}};"
    f"Server=tcp:{SERVER},1433;"
    f"Database={DATABASE};"
    f"Uid={USERNAME};Pwd={PASSWORD};"
    f"Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
)
engine = create_engine(f"mssql+pyodbc:///?odbc_connect={params}")

# If your server is Microsoft Entra-only (no SQL login), use this instead:
# params = urllib.parse.quote_plus(
#     f"Driver={{ODBC Driver 18 for SQL Server}};"
#     f"Server=tcp:{SERVER},1433;Database={DATABASE};"
#     f"Authentication=ActiveDirectoryInteractive;UID={{your_email}};"
#     f"Encrypt=yes;TrustServerCertificate=no;"
# )
# engine = create_engine(f"mssql+pyodbc:///?odbc_connect={params}")

xl = pd.read_excel(EXCEL_PATH, sheet_name=None)

# to_sql appends into the tables you already created in Phase 4 (dtype already defined there,
# so we don't let pandas invent its own column types - if_exists="append", not "replace")
xl["Transactions"].to_sql("Transactions", engine, if_exists="append", index=False, chunksize=1000)
print(f"Transactions loaded: {len(xl['Transactions']):,} rows")

xl["DimStore"].to_sql("DimStore", engine, if_exists="append", index=False)
print(f"DimStore loaded: {len(xl['DimStore'])} rows")

xl["DimProduct"].to_sql("DimProduct", engine, if_exists="append", index=False)
print(f"DimProduct loaded: {len(xl['DimProduct'])} rows")

xl["DimTarget"].to_sql("DimTarget", engine, if_exists="append", index=False)
print(f"DimTarget loaded: {len(xl['DimTarget'])} rows")

print("\nDone. Verify in the Query editor with: SELECT COUNT(*) FROM Transactions;")
print("Expect 10593.")
print("\nDone. Verify in the Query editor with: SELECT COUNT(*) FROM DimStore;")
print("\nDone. Verify in the Query editor with: SELECT COUNT(*) FROM DimProduct;")
print("\nDone. Verify in the Query editor with: SELECT COUNT(*) FROM DimTarget;")

