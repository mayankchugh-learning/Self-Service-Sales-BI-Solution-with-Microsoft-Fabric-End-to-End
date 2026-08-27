import json
import sqlite3
from pathlib import Path

import pandas as pd

pd.set_option("display.float_format", lambda x: f"{x:,.2f}")

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "sources"
OUTPUT = ROOT / "data" / "output"
OUTPUT.mkdir(parents=True, exist_ok=True)

# =========================================================
# BRONZE — raw ingestion from two sources (Excel + Azure SQL DB sim)
# =========================================================
xl = pd.read_excel(SOURCES / "Sales_Excel_Source.xlsx", sheet_name=None)
bronze_txn_excel = xl["Transactions"]
bronze_store = xl["DimStore"]
bronze_product = xl["DimProduct"]
bronze_target = xl["DimTarget"]

conn = sqlite3.connect(SOURCES / "Sales_AzureSQL_Sim.db")
bronze_txn_sql = pd.read_sql("SELECT * FROM Transactions", conn)
conn.close()

print("BRONZE — raw row counts")
print(f"  Transactions (Excel source):    {len(bronze_txn_excel):,}")
print(f"  Transactions (Azure SQL source):{len(bronze_txn_sql):,}")
print(f"  DimStore:  {len(bronze_store)} rows")
print(f"  DimProduct: {len(bronze_product)} rows")
print(f"  DimTarget:  {len(bronze_target)} rows")

# Fabric equivalent (Execution Runbook Phase 5): Bronze_Ingest_Pipeline lands
# CSVs under Files/bronze/excel/, Files/bronze/azuresql/, and Files/bronze/dims/
# via Copy_Excel_Transactions, Copy_AzureSQL_Transactions, and ForEach_Dimensions.
# Identical Transactions schema means Silver can reconcile + de-dupe on TransactionID.
assert bronze_txn_excel.equals(bronze_txn_sql), "Bronze sources disagree - would fail Silver de-dupe in real pipeline"
print("  Bronze reconciliation: Excel and Azure SQL sources match on TransactionID - OK to union.\n")

# =========================================================
# SILVER — cleaned, de-duplicated, conformed fact + dims
# =========================================================
silver_txn = bronze_txn_excel.drop_duplicates(subset="TransactionID").copy()
silver_txn["Date"] = pd.to_datetime(silver_txn["Date"])
silver_txn["Month"] = silver_txn["Date"].dt.to_period("M").astype(str)
silver_txn["Year"] = silver_txn["Date"].dt.year
silver_txn["Quarter"] = silver_txn["Date"].dt.to_period("Q").astype(str)

silver_store = bronze_store.drop_duplicates(subset="StoreID")
silver_product = bronze_product.drop_duplicates(subset="ProductID")
silver_target = bronze_target.copy()
# Mirror Fabric Gold notebook: Target must be numeric before any SUM / accuracy math
silver_target["Target"] = pd.to_numeric(silver_target["Target"], errors="coerce")

# conform: join fact to dims once (this becomes the Silver "unified view")
silver_fact = (
    silver_txn
    .merge(silver_store, on="StoreID", how="left")
    .merge(silver_product, on="ProductID", how="left")
)
# RegionMonthKey mirrors Fabric Phase 9: Direct Lake web modeling cannot add
# calculated columns, so the composite key is written into Delta / parquet here.
silver_fact["RegionMonthKey"] = silver_fact["Region"].astype(str) + "-" + silver_fact["Month"].astype(str)
silver_target["RegionMonthKey"] = silver_target["Region"].astype(str) + "-" + silver_target["Month"].astype(str)

print("SILVER — conformed fact grain check")
print(f"  Fact rows after de-dup + join: {len(silver_fact):,} (grain = 1 row per transaction line)")
print(f"  Nulls after join - Region: {silver_fact['Region'].isna().sum()}, Brand: {silver_fact['Brand'].isna().sum()}")

silver_path = OUTPUT / "silver_fact_sales.parquet"
silver_fact.to_parquet(silver_path, index=False)
print(f"  Written: {silver_path.relative_to(ROOT)}\n")

# =========================================================
# GOLD — business KPI tables (this is what the SSBI semantic model reads)
# =========================================================

# ---- Core additive measures (safe to sum at any grain) ----
def gold_summary(df, group_cols):
    g = df.groupby(group_cols).agg(
        Revenue=("NetRevenue", "sum"),
        GrossRevenue=("GrossRevenue", "sum"),
        COGS=("COGS", "sum"),
        Units=("Units", "sum"),
        Transactions=("TransactionID", "nunique"),
    ).reset_index()
    g["AOV"] = (g["Revenue"] / g["Transactions"]).round(2)
    g["GM_Pct"] = ((g["Revenue"] - g["COGS"]) / g["Revenue"] * 100).round(2)
    g["Revenue"] = g["Revenue"].round(2)
    g["GrossRevenue"] = g["GrossRevenue"].round(2)
    g["COGS"] = g["COGS"].round(2)
    return g

gold_by_region = gold_summary(silver_fact, ["Region"])
gold_by_category = gold_summary(silver_fact, ["ProductCategory"])
gold_by_channel = gold_summary(silver_fact, ["Channel"])
gold_by_month = gold_summary(silver_fact, ["Month"])
gold_by_region_month = gold_summary(silver_fact, ["Region", "Month"])

gold_by_region.to_csv(OUTPUT / "gold_by_region.csv", index=False)
gold_by_category.to_csv(OUTPUT / "gold_by_category.csv", index=False)
gold_by_channel.to_csv(OUTPUT / "gold_by_channel.csv", index=False)
gold_by_month.to_csv(OUTPUT / "gold_by_month.csv", index=False)

print("GOLD — Revenue / Units / AOV / GM% by Region")
print(gold_by_region.to_string(index=False))
print()
print("GOLD — Revenue / Units / AOV / GM% by Product Category")
print(gold_by_category.to_string(index=False))
print()
print("GOLD — Revenue / Units / AOV / GM% by Channel")
print(gold_by_channel.to_string(index=False))
print()

# =========================================================
# NON-ADDITIVE / CONTEXT-SENSITIVE MEASURES — the whole point of Module 2/3
# =========================================================

# ---- YoY% : must be computed at Year grain, THEN compared - never summed across years ----
yearly = silver_fact.groupby("Year")["NetRevenue"].sum()
rev_2024 = yearly.get(2024, 0)
rev_2025 = yearly.get(2025, 0)
yoy_pct = round((rev_2025 - rev_2024) / rev_2024 * 100, 2)
print(f"YoY% (2025 vs 2024, company-wide): {yoy_pct}%  (2024 Revenue={rev_2024:,.2f}, 2025 Revenue={rev_2025:,.2f})")

yoy_by_region = (
    silver_fact.groupby(["Region", "Year"])["NetRevenue"].sum().unstack("Year")
)
yoy_by_region["YoY_Pct"] = ((yoy_by_region[2025] - yoy_by_region[2024]) / yoy_by_region[2024] * 100).round(2)
yoy_by_region = yoy_by_region.round(2)
print("\nYoY% by Region (correct context: same Region, Year-over-Year):")
print(yoy_by_region.to_string())

# ---- THE CONTEXT-MISMATCH DEMO (Module 3's "why numbers differ") ----
# WRONG: average the 15 Region×Category GM% values (ignores revenue weighting)
# RIGHT: recompute GM% from summed Revenue and COGS (correct denominator context)
gold_by_region_category = gold_summary(silver_fact, ["Region", "ProductCategory"])
wrong_avg_gm = gold_by_region_category["GM_Pct"].mean()
right_gm = (
    (silver_fact["NetRevenue"].sum() - silver_fact["COGS"].sum())
    / silver_fact["NetRevenue"].sum()
    * 100
)
print(f"\nCONTEXT MISMATCH DEMO (15 Region × Category segments):")
print(f"  WRONG - simple average of 15 segment GM%s:       {wrong_avg_gm:.2f}%")
print(f"  RIGHT - GM% recomputed from summed Revenue/COGS:  {right_gm:.2f}%")
print(f"  Delta: {abs(wrong_avg_gm - right_gm):.2f} percentage points - this is the 'why do numbers differ' bug Module 2/3 exists to prevent.\n")

# =========================================================
# Forecast / Target Accuracy measure
# =========================================================
region_month_actual = silver_fact.groupby(["Region", "Month"])["NetRevenue"].sum().reset_index()
region_month_actual = region_month_actual.rename(columns={"NetRevenue": "Actual"})
target_accuracy = region_month_actual.merge(silver_target, on=["Region", "Month"], how="left")
target_accuracy["Target_Accuracy_Pct"] = (target_accuracy["Actual"] / target_accuracy["Target"] * 100).round(2)

overall_actual = target_accuracy["Actual"].sum()
overall_target = target_accuracy["Target"].sum()
overall_accuracy = round(overall_actual / overall_target * 100, 2)
print(f"Forecast/Target Accuracy (company-wide, full period): {overall_accuracy}%")
print(f"  Total Actual Revenue: {overall_actual:,.2f}")
print(f"  Total Target Revenue: {overall_target:,.2f}")

target_accuracy.to_csv(OUTPUT / "gold_target_accuracy.csv", index=False)

# =========================================================
# Save a compact JSON of ACTUAL numbers for the content pipeline to cite
# (never invent placeholder numbers - these get pulled verbatim into slides/scripts)
# =========================================================
facts = {
    "total_transactions": int(len(silver_fact)),
    "date_range": [str(silver_fact["Date"].min().date()), str(silver_fact["Date"].max().date())],
    "total_revenue": round(float(silver_fact["NetRevenue"].sum()), 2),
    "total_units": int(silver_fact["Units"].sum()),
    "company_gm_pct": round(right_gm, 2),
    "company_yoy_pct": yoy_pct,
    "revenue_2024": round(float(rev_2024), 2),
    "revenue_2025": round(float(rev_2025), 2),
    "wrong_avg_gm_pct": round(wrong_avg_gm, 2),
    "right_gm_pct": round(right_gm, 2),
    "gm_context_mismatch_delta": round(abs(wrong_avg_gm - right_gm), 2),
    "overall_target_accuracy_pct": overall_accuracy,
    "top_region_by_revenue": gold_by_region.sort_values("Revenue", ascending=False).iloc[0]["Region"],
    "top_category_by_revenue": gold_by_category.sort_values("Revenue", ascending=False).iloc[0]["ProductCategory"],
    "top_channel_by_revenue": gold_by_channel.sort_values("Revenue", ascending=False).iloc[0]["Channel"],
    "by_region": gold_by_region.to_dict(orient="records"),
    "by_category": gold_by_category.to_dict(orient="records"),
    "by_channel": gold_by_channel.to_dict(orient="records"),
    "yoy_by_region": yoy_by_region.reset_index().to_dict(orient="records"),
}
facts_path = OUTPUT / "actual_facts.json"
with open(facts_path, "w") as f:
    json.dump(facts, f, indent=2, default=str)

print(f"\nWritten: {facts_path.relative_to(ROOT)} (source of truth for all downstream content files)")
