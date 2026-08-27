# Sales SSBI Episode 2 — Cell-by-Cell Transcript
### 10 Real Bugs, In Order | by Mayank Chugh

> Full narration script, matching the notebook cells and platform switches exactly.
> Same content as Sales_SSBI_Episode2_FieldNotes.ipynb, formatted for teleprompter/recording use.

---

# 10 Real Bugs — Field Notes
### Sales SSBI Semantic Model, Episode 2 | by Mayank Chugh

> 📄 **What this is:** Every real error, cause, and fix from building this
> project in production Microsoft Fabric — browser-only, no Power BI
> Desktop. Portal-based bugs are narrated with platform-switch markers;
> code-based fixes are runnable cells.

---

## 🖥️ PLATFORM SWITCH KEY

| Marker | Action |
|--------|--------|
| `[SWITCH TO AZURE PORTAL]` | portal.azure.com |
| `[SWITCH TO FABRIC PORTAL]` | app.fabric.microsoft.com |
| `[SWITCH TO POWER BI WEB]` | Semantic model / report web editor |
| `[SWITCH TO NOTEBOOK]` | Return here |
| `[SHOW SLIDE N]` | Switch to PPTX slide N |


---

## 🎬 BUG #1 — Azure SQL Free-Tier Region Restriction

`[SHOW SLIDE 1 — Title]`

"Hello guys! My name is Mayank Chugh and welcome back to my channel!

Episode 1 was the clean version. This one's the honest one — ten real bugs,
hit live, in a production Fabric tenant, browser-only. Let's start where
the actual build started: trying to stand up an Azure SQL database."

`[SWITCH TO AZURE PORTAL]`

**Attempt to provision with "Apply free offer" checked.**

*Result:*
```
{
  "code": "ProvisioningDisabled",
  "message": "Provisioning of free limit database is not supported
              for provided service level objective or region."
}
```

**What to say on camera:**
> "Azure's free SQL Database offer only works on one specific
> configuration — General Purpose, Serverless, Gen5 — and only in certain
> regions. None of that is surfaced before you hit deploy. Fix: skip the
> free offer entirely. Serverless Gen5 with auto-pause costs pennies for a
> short session — not worth chasing a free tier that isn't documented
> anywhere."

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #2 — Table Mode vs. Query Mode

`[SWITCH TO FABRIC PORTAL]`

**Copy_AzureSQL_Transactions activity, Source tab.**

**What to say on camera:**
> "Small one, but worth knowing. The Source tab defaults 'Use query' to
> Query mode — that expects hand-written SQL. For a raw Bronze copy, that's
> the wrong tool. Switch to Table mode, pick dbo.Transactions from the
> picker. Query mode is for when you actually need to filter or transform
> mid-flight — not for landing data untouched."

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #3 — The Excel "First Row As Header" Trap

`[SHOW SLIDE 5 — Bug #3]`

**Diagnostic: Bronze row count off by exactly 1.**
```
Excel source rows: 10,594  (expected 10,593)
Columns: Prop_0, Prop_1, Prop_2, ... Prop_10
Row 1 values: TransactionID, Date, StoreID, ...
```

**What to say on camera:**
> "This is the most interesting signature in the whole episode. One extra
> row, generic Prop_N column names, and the real header sitting in row 1
> as literal data. That means the connector's 'First row as header' toggle
> was off — and it's not on the main Source tab, it's buried under File
> format, then a Settings popup."

`[SWITCH TO FABRIC PORTAL]`

**Copy_Excel_Transactions → Source tab → File format → Settings → check
"First row as header". Re-run.**

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #4 — Copy Data Doesn't Loop, ForEach Does

**What to say on camera:**
> "A Copy Data activity is always one source, one destination — there's no
> version that fans out across multiple sheets on its own. For three
> homogeneous objects — DimStore, DimProduct, DimTarget, same file, same
> connector, different sheet each time — that's exactly what a ForEach
> loop is for."

`[SWITCH TO FABRIC PORTAL]`

**ForEach_Dimensions: Items = `@createArray('DimStore','DimProduct','DimTarget')`**
**Inside: one Copy Data activity, sheet name = `@item()`, sink file name = `@{item()}.csv`**

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #5 — Direct Lake Tables Can't Have Calculated Columns

`[SWITCH TO POWER BI WEB]`

**Attempt: New column on silver_fact_sales in the web modeling view.**
**Result: button greyed out. Same on dim_target.**

**What to say on camera:**
> "Confirmed platform behavior, not a UI quirk — Direct Lake tables don't
> support calculated columns in the modeling view, full stop. I needed a
> composite Region+Month key for a relationship. The fix has to happen
> upstream, in the data layer itself."

`[SWITCH TO NOTEBOOK]`

`[TYPE/PASTE]`


---

# Silver_Conform notebook — add the composite key before the write
silver_fact = (
    silver_txn
    .join(df_store, "StoreID", "left")
    .join(df_product, "ProductID", "left")
    .withColumn("RegionMonthKey", F.concat_ws("-", F.col("Region"), F.col("Month")))
)

silver_fact.write.format("delta").mode("overwrite") \
    .option("overwriteSchema", "true") \
    .saveAsTable("silver_fact_sales")

print("silver_fact_sales rewritten with RegionMonthKey")

---

`[TYPE/PASTE]`

---

# Gold_Aggregate notebook — same key on dim_target
df_target = df_target.withColumn(
    "RegionMonthKey", F.concat_ws("-", F.col("Region"), F.col("Month"))
)
df_target.write.format("delta").mode("overwrite") \
    .option("overwriteSchema", "true") \
    .saveAsTable("dim_target")

print("dim_target rewritten with RegionMonthKey")

---

## 🎬 BUG #6 — Delta Schema-Mismatch on Overwrite

**What happened running the cells above the first time, without the option:**
```
AnalysisException: [_LEGACY_ERROR_TEMP_DELTA_0007] A schema mismatch
detected when writing to the Delta table...
To enable schema migration... set '.option("mergeSchema", "true")'.
```

**What to say on camera:**
> "mode overwrite replaces data, but it doesn't automatically authorize a
> schema change — like adding this new column. That's a separate
> permission you have to ask for explicitly: overwriteSchema, true. You
> already saw it in the cells above — this is the error you'd get without
> it."


---

## 🎬 BUG #7 — Measure Names Colliding With Column Names

`[SWITCH TO POWER BI WEB]`

**New measure: Units = SUM(silver_fact_sales[Units])**
```
Rename measure
The name 'Units' is already used for a column on table
'silver_fact_sales'. Choose a different name.
```

**What to say on camera:**
> "Power BI won't let a measure and a column share a name on the same
> table. Three of my planned names — Units, COGS, Target — each collided
> with a raw column already there. Renamed to Total Units, Total COGS,
> Total Target, and updated the two formulas that referenced them."

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #8 — A Silent String-vs-Numeric Bug

`[SWITCH TO POWER BI WEB]`

**Target Accuracy % card:**
```
Error fetching data for this visual
Failed to move the data reader to the next result.
```
**(Only this card. Revenue, GM %, and Units all worked fine.)**

**What to say on camera:**
> "Generic error, but only on one card — that's the tell. dim_target's
> Target column was read from CSV with no schema, so it came in as text.
> SUM on a text column fails at query time in Direct Lake, and the error
> doesn't say 'wrong type,' it just fails to read."

`[SWITCH TO NOTEBOOK]`

`[TYPE/PASTE]`


---

# Gold_Aggregate notebook — cast Target to numeric before the write
df_target = spark.read.option("header", True).csv("Files/bronze/dims/DimTarget.csv")
df_target = df_target.withColumn("Target", F.col("Target").cast("double"))  # THE FIX
df_target = df_target.withColumn("RegionMonthKey", F.concat_ws("-", F.col("Region"), F.col("Month")))
df_target.write.format("delta").mode("overwrite") \
    .option("overwriteSchema", "true") \
    .saveAsTable("dim_target")

print("dim_target Target column is now numeric - Target Accuracy % should resolve")

---

## 🎬 BUG #9 — "Mark As Date Table" Doesn't Create a Relationship

`[SHOW SLIDE 11 — Bug #9]`

`[SWITCH TO POWER BI WEB]`

**YoY % card, no filters: reads 0.000000.**
**Confirmed via "Show as a table", 6 decimal places — not blank, a real zero.**

**What to say on camera:**
> "This one is a clean, confident zero, which is exactly what makes it
> look like a rendering problem instead of a data problem. Marking DimDate
> as the date table only sets metadata for its own key column — it does
> NOT connect it to silver_fact_sales. Without that relationship,
> SAMEPERIODLASTYEAR has nothing to filter by, so Revenue PY silently
> equals Revenue. Subtract a number from itself, divide by itself — you
> get exactly zero, every time."

**Fix: New relationship, silver_fact_sales[Date] → DimDate[Date], Many to
one, Single cross-filter direction.**

`[SWITCH TO NOTEBOOK]`


---

## 🎬 BUG #10 — The Grand-Total Trap, and the Averaging Bug, Live

`[SHOW SLIDE 12 — Bug #10]`

`[SWITCH TO POWER BI WEB]`

**Even after fixing Bug #9: YoY % card, no filters, reads "0.98", not -2.04%.**

**What to say on camera:**
> "This one is actually correct DAX behavior. SAMEPERIODLASTYEAR needs one
> defined current period. An unfiltered grand total spanning two full
> years isn't a valid single period — the shifted-back range mostly falls
> outside DimDate, so Revenue PY collapses to just 2024. What's left is
> basically 2025 revenue over 2024 revenue — about 0.98. Add a Year 2025
> filter and it reads -2.04% correctly."

**Second, unplanned discovery — the Region × YoY% table's auto Total row:**
```
APAC       0.49
EMEA      -2.48
Americas  -4.92
Total     -6.91   <- sum of three independent percentages
```

**What to say on camera:**
> "I didn't plan to demonstrate this live, but here it is anyway — this is
> the exact averaging trap from Episode 1's DAX guide. Power BI defaults a
> table's Total row to Sum, even on a percentage column, so it just added
> three regional rates together into a number that means nothing. Format
> visual, Total, off. There's no valid total for a rate column."

`[SHOW SLIDE 13 — Closing]`


---

## 🎬 CLOSING

"Five things this episode actually taught me.

One — a calm tutorial hides every decision that could've gone wrong.
Building for real is the only way you find them.

Two — Direct Lake has real constraints that change where you're allowed to
fix a problem. Sometimes it has to happen upstream in the data layer, not
in the model.

Three — generic error messages are almost always specific problems in
disguise. Trace back to the exact measure or column before you guess.

Four — a measure reading exactly zero is not automatically broken. It can
be the correct output of a real logic gap, and it looks nothing like a
blank or an error.

Five — the best teaching moment in this whole episode wasn't scripted.
Episode 1's averaging-trap lesson showed up on its own, in my own
dashboard, which is better proof it mattered than the demo I'd already
recorded.

Full error messages, fixes, and the updated execution runbook — link in
the description. Episode Three: the actual Tutor and User training pack,
now informed by every real gap this build surfaced.

I'm Mayank Chugh — thank you so much for watching! Please Like, Share, and
Subscribe. Take care!"


---

## 📋 QUICK REFERENCE — Pin This While Recording

```
EPISODE 2: 10 Real Bugs - Sales SSBI Semantic Model, Production Fabric

#1  ProvisioningDisabled       -> Skip free offer, use Serverless Gen5
#2  Query mode default          -> Switch to Table mode, pick dbo.Transactions
#3  Prop_N columns, 10594 rows  -> File format -> Settings -> First row as header
#4  Copy Data can't fan out     -> ForEach + @item() for sheet/file name
#5  No calc columns Direct Lake -> Build RegionMonthKey in PySpark, not modeling view
#6  Delta schema mismatch       -> .option("overwriteSchema", "true")
#7  "name already used" error   -> Rename to Total Units/COGS/Target
#8  Generic "failed to move"    -> .cast("double") on dim_target[Target]
#9  YoY% = exactly 0.000000     -> Relate silver_fact_sales[Date] to DimDate[Date]
#10 YoY% = 0.98 not -2.04%      -> Add Year=2025 filter
    Total row = -6.91%          -> Format visual -> Total -> off

KEY NUMBERS (unchanged from Episode 1):
  Total Revenue:      $31,856,730.94
  Total Units:         13,851
  Company GM%:          53.60%
  Company YoY% (2025):  -2.04%
  Target Accuracy%:    95.86%
  YoY by Region:  APAC +0.49% / EMEA -2.48% / Americas -4.92%
  Anti-pattern (naive sum): -6.91% (meaningless - do not present as real)
```
