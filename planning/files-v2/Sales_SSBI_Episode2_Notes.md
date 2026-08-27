# 10 Real Bugs I Hit Building a Sales SSBI Semantic Model in Production Fabric
### by Mayank Chugh | Episode 2

> 🆕 **New territory for this channel:** if you're here for the AI content,
> this series is an addition, not a pivot. Fabric is hot right now, and AI
> engineers increasingly need to understand the data layer underneath their
> models — this is me building that muscle in public, bugs and all.

## Table of Contents
1. [Why This Episode](#1-why-this-episode)
2. [The 10 Bugs, In Order](#2-the-10-bugs-in-order)
3. [Key Numbers (Unchanged From Episode 1)](#3-key-numbers)
4. [Key Takeaways](#4-key-takeaways)
5. [What's Next](#5-whats-next)

---

## 1. Why This Episode

Episode 1 was the clean version — local pandas, synthetic data, a controlled
walkthrough. This episode is what actually happened building the same
project for real: browser-only, in a live Microsoft Fabric tenant, no Power
BI Desktop. Ten distinct bugs, each with a real fix. Every error message in
this episode is copy-pasted from the actual build session.

## 2. The 10 Bugs, In Order

### #1 — Azure SQL free-tier ProvisioningDisabled
**Error:** `ProvisioningDisabled: Provisioning of free limit database is
not supported for provided service level objective or region.`
**Cause:** Azure's free SQL Database offer only works on General Purpose,
Serverless, Gen5, and only in specific regions — undocumented anywhere
obvious.
**Fix:** Skip the free-offer checkbox. Provision General Purpose Serverless
Gen5, 1 vCore, auto-pause 60 min. Cost for a short session: pennies.

### #2 — Table mode vs. Query mode
**Issue:** Azure SQL Copy Data activity defaulted to Query mode (expects
hand-written SQL) for what should've been a simple raw table copy.
**Fix:** Use Table mode → pick `dbo.Transactions` from the picker.

### #3 — The Excel "First row as header" trap
**Symptom:** Bronze CSV had one extra row (10,594 vs. 10,593), generic
`Prop_0/Prop_1/...` columns, and the real header sitting in row 1 as data.
**Cause:** The toggle lives under Source tab → File format → **Settings**
(a popup), not on the main Source tab.
**Fix:** Enable it there. Re-run the activity — explicit sink file names
mean re-runs overwrite automatically.

### #4 — A Copy Data activity is always one source, one destination
**Mistake:** Tried to make one activity fan out to 3 Excel sheets.
**Fix:** ForEach activity, `Items = @createArray('DimStore','DimProduct','DimTarget')`,
with one parameterized Copy Data activity inside using `@item()` for both
the sheet name and output file name.

### #5 — Direct Lake tables can't have calculated columns
**Discovery:** Needed a composite Region+Month key for a relationship.
"New column" was greyed out on both Direct Lake tables in the web modeling
view — confirmed behavior, not a workaround-able quirk.
**Fix:** Build the key upstream, in PySpark:
`F.concat_ws("-", F.col("Region"), F.col("Month"))`. Then refresh the
semantic model's schema.

### #6 — Delta schema-mismatch on overwrite
**Error:** `AnalysisException: A schema mismatch detected when writing to
the Delta table...`
**Cause:** `mode("overwrite")` replaces data but doesn't authorize a schema
change (a new column) on its own.
**Fix:** Add `.option("overwriteSchema", "true")` to the write call.

### #7 — Measure names colliding with raw column names
**Error:** "The name 'Units' is already used for a column on table
'silver_fact_sales'. Choose a different name."
**Cause:** A measure and a column can't share a name within the same table.
Three planned names (Units, COGS, Target) each collided.
**Fix:** Renamed to `Total Units`, `Total COGS`, `Total Target` — and
updated the two formulas (`GM %`, `Target Accuracy %`) that referenced them.

### #8 — A silent string-vs-numeric type bug
**Error:** "Error fetching data for this visual — Failed to move the data
reader to the next result" — only on the `Target Accuracy %` card.
**Cause:** `dim_target[Target]` was read from CSV with no schema, landing
as text. `SUM()` on a text-typed Delta column fails at query time with a
generic error, not a clear DAX message.
**Fix:** `.withColumn("Target", F.col("Target").cast("double"))` before
the write.

### #9 — "Mark as date table" doesn't create a relationship
**Symptom:** `YoY %` read exactly `0.000000` on every visual — not blank,
not an error. Confirmed via "Show as a table" at 6 decimal places (a
chart's clipped axis and a genuinely-zero value look identical until you
check the raw number).
**Cause:** Marking DimDate as the date table only sets metadata for its own
key column — it doesn't connect DimDate to `silver_fact_sales`. Without
that relationship, `SAMEPERIODLASTYEAR` has nothing to filter by, so
`Revenue PY` silently equals `Revenue`, and `DIVIDE(Revenue - Revenue,
Revenue) = 0`.
**Fix:** New relationship: `silver_fact_sales[Date]` → `DimDate[Date]`,
Many to one, Single cross-filter direction.

### #10 — The grand-total trap, and the averaging bug, live
**Discovery A:** Even after fixing #9, a zero-filter `YoY %` card read
`"0.98"`, not `-2.04%`. Correct DAX behavior: `SAMEPERIODLASTYEAR` needs a
single defined "current period." An unfiltered grand total spanning 2 full
years isn't one — the shifted-back range lands mostly outside DimDate,
collapsing `Revenue PY` to just 2024, giving Revenue[2025]/Revenue[2024]
≈ 0.98.
**Fix A:** Add an explicit `Year = 2025` filter (or a page-level Year
slicer) to give the measure a real current period to compare against.
**Discovery B:** The Region × YoY% table's auto Total row read `-6.91%` —
the literal sum of three independent percentages
(0.49 + -2.48 + -4.92), because Power BI defaults table totals to Sum.
**Fix B:** Format visual → Total → off.

## 3. Key Numbers

*(Unchanged from Episode 1 — same executed pipeline)*

- Total Revenue: $31,856,730.94 · Total Units: 13,851
- Company GM%: 53.60% · Company YoY% (Year=2025 filtered): −2.04%
- YoY% by Region: APAC +0.49%, EMEA −2.48%, Americas −4.92%
- Target Accuracy%: 95.86%
- Naive sum-of-regional-YoY% (the anti-pattern): −6.91% (meaningless)

## 4. Key Takeaways

1. A calm tutorial hides a dozen decisions that could've gone wrong —
   building for real is how you actually find them.
2. Direct Lake has real constraints that change *where* you're allowed to
   fix a problem — sometimes upstream in the data layer, not the model.
3. Generic error messages are almost always specific problems in disguise
   — trace back to the exact measure or column before guessing.
4. A measure reading exactly 0 isn't automatically broken — it can be the
   correct output of a real logic gap, and it looks nothing like a blank
   or an error.
5. The best teaching moment in this episode wasn't scripted — Episode 1's
   averaging-trap lesson showed up on its own, in this episode's own
   dashboard.

## 5. What's Next

Episode Three: the actual Tutor/User training pack — paired decks, guided
Excel + Power BI exercises, and the documentation template from the JD's
Section 7 — now informed by every real gap this build surfaced.

---
*Made with ❤️ by Mayank Chugh*
