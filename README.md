# Sales SSBI — Microsoft Fabric pipeline

Excel + Azure SQL through a Bronze / Silver / Gold medallion into a Power BI Direct Lake semantic model.

This repository holds the **local pandas reference pipeline** and the **Fabric Spark notebooks**. Source workbooks, runbooks, and published content are not included.

## Layout

| Path | Role |
|---|---|
| `pipeline/medallion_pipeline.py` | Local Bronze → Silver → Gold reference (pandas). Same grain and validation numbers as Fabric. |
| `pipeline/Silver_Conform.ipynb` | Fabric notebook: reconcile Bronze CSVs, de-dupe, join dims, write `silver_fact_sales` (includes `RegionMonthKey`). |
| `pipeline/Gold_Aggregate.ipynb` | Fabric notebook: Gold KPI tables + `dim_target` from `silver_fact_sales`. |
| `pipeline/SSBI-01-NB.ipynb` | Exploratory Bronze smoke check. Prefer Silver_Conform + Gold_Aggregate for the real build. |
| `pipeline/load_excel_to_azuresql.py` | Load Excel sheets into Azure SQL (`Transactions`, `DimStore`, `DimProduct`, `DimTarget`). |
| `pipeline/test_azuresql_connection.py` | Connectivity check only (no data load). |
| `requirements.txt` / `pyproject.toml` | Python 3.13 deps: pandas, openpyxl, pyarrow, pyodbc, sqlalchemy. |

## Source data (not in git)

Place these under `data/sources/` before running the local pipeline:

| File | Used by |
|---|---|
| `Sales_Excel_Source.xlsx` | Sheets: `Transactions`, `DimStore`, `DimProduct`, `DimTarget` |
| `Sales_AzureSQL_Sim.db` | SQLite stand-in for Azure SQL (`Transactions` table) |

`pipeline/medallion_pipeline.py` writes to `data/output/` (`silver_fact_sales.parquet`, Gold CSVs, `actual_facts.json`).

Expect **10,593** transaction rows in both sources; they must match on `TransactionID`.

## Local quick start

```bash
pip install -r requirements.txt
python pipeline/medallion_pipeline.py
```

## Azure SQL (optional)

Needs [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/sql/connect/odbc/download-odbc-driver-for-sql-server), network access, and your client IP allowed on the server firewall.

Set env vars (do not commit passwords):

- `SSBI_AZURE_SQL_SERVER`
- `SSBI_AZURE_SQL_DATABASE`
- `SSBI_AZURE_SQL_USERNAME`
- `SSBI_AZURE_SQL_PASSWORD`

```bash
python pipeline/test_azuresql_connection.py
python pipeline/load_excel_to_azuresql.py
```

`load_excel_to_azuresql.py` appends into tables that already exist. Verify with `SELECT COUNT(*) FROM Transactions;` — expect 10593.

## Fabric notebooks

Upload and run in workspace **Sales-SSBI-Project**, lakehouse **SalesSSBI_Lakehouse**.

1. Land Bronze CSVs: `Files/bronze/excel/Transactions.csv`, `Files/bronze/azuresql/Transactions.csv`, `Files/bronze/dims/DimStore.csv`, `DimProduct.csv`.
2. Run `Silver_Conform.ipynb` → Delta table `silver_fact_sales` (composite `RegionMonthKey` is written here because Direct Lake web modeling cannot add calculated columns).
3. Run `Gold_Aggregate.ipynb` → `gold_by_region` / `gold_by_category` / `gold_by_channel`, `gold_yoy_by_region`, `dim_target`.
4. Default semantic model (Direct Lake): relate fact to `dim_target` on `RegionMonthKey` and to Date.

## Validation checkpoints

| Check | Expected |
|---|---|
| Excel / Azure SQL row counts | 10,593 = 10,593 |
| Fact rows after de-dupe + join | 10,593 |
| Null Region / Brand after join | 0 / 0 |
| Total Revenue | $31,856,730.94 |
| Total Units | 13,851 |
| Company GM% | 53.60% |
| Company YoY% | -2.04% |
| Target Accuracy% | 95.86% |
| YoY by Region | APAC +0.49% · EMEA −2.48% · Americas −4.92% |
