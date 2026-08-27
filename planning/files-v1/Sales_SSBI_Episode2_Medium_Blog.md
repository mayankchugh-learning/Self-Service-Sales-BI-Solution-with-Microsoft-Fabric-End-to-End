# 10 Bugs Later, I Understand Direct Lake Better Than Any Tutorial Taught Me

*Building a Sales SSBI semantic model for real, in production Microsoft Fabric — browser-only, no Power BI Desktop — and everything that broke along the way.*

Episode 1 of this series was the clean version. Local pandas, synthetic data, a controlled narrative arc from raw transactions to a validated semantic model. It was accurate, but it wasn't honest about what building this actually feels like. This is the honest version: ten real bugs, hit in a live Fabric tenant, each with a real fix, none of them smoothed over for the sake of pacing.

## The provisioning wall nobody warns you about

The first bug wasn't even in Fabric — it was standing up the Azure SQL database. Azure's free-tier SQL Database offer looks like a simple checkbox, but it only works on a specific configuration (General Purpose, Serverless, Gen5) and only in certain regions, and none of that is surfaced before you try to deploy. The error — `ProvisioningDisabled` — doesn't tell you which of those two conditions failed. The fix was to stop chasing free-tier eligibility entirely: a Serverless Gen5 database with auto-pause costs pennies for a short session, and there's no reason to lose an hour to a region restriction that isn't documented anywhere in the portal.

## Bronze layer: the header row that wasn't

The most diagnostically interesting bug was an off-by-exactly-one row count. Bronze landed 10,594 rows instead of 10,593, with generic column names — `Prop_0`, `Prop_1`, and so on — instead of real ones. The real header row had been copied through as a literal data row. The toggle that fixes this, "First row as header," isn't on the Copy Data activity's main Source tab; it's buried under a Settings popup next to the file format picker. Once you've seen this signature once — one extra row, generic columns, the real header sitting in row 1 as data — it's instantly recognizable. The first time, it just looks like corrupted data.

## Direct Lake's real constraint: no calculated columns, anywhere

This was the bug that taught me the most. I needed a composite Region+Month key to relate two tables, and the obvious move — build it as a calculated column directly in the Power BI web modeling view — simply wasn't available. The "New column" button is greyed out for any Direct Lake table, and this isn't a workaround-able UI limitation; it's confirmed platform behavior. The fix had to happen upstream, in the PySpark notebook that builds the table in the first place. That's a genuinely different mental model from Import mode, where you can patch a missing column into existence at the modeling layer whenever you notice you need one. With Direct Lake, the data layer has to already be right.

## The zero that wasn't blank

The bug I'm most proud of catching cleanly: a YoY% measure reading exactly `0.000000` on every single visual. Not blank, not an error — a clean, confident zero, which is exactly the kind of result that looks like a chart-rendering problem rather than a data problem. It took switching the visual to "Show as a table" with six decimal places to confirm the underlying value really was zero, not a small negative number a badly-scaled axis was clipping.

The cause was a conceptual gap, not a typo: marking a table as the "date table" only tells Power BI which column is that table's own date key. It does not create a relationship to the fact table. Without that relationship, `SAMEPERIODLASTYEAR` has nothing to filter by, so the prior-year measure silently evaluates to the exact same thing as the current-year measure — and subtracting a number from itself, divided by itself, is precisely zero. Not a bug in the traditional sense. The DAX did exactly what it was told; it just wasn't told what I thought it was told.

## The best lesson in this episode wasn't scripted

Even after fixing the relationship, a zero-filter YoY% card read "0.98" instead of the expected -2.04%. This turned out to be correct behavior too: `SAMEPERIODLASTYEAR` needs a single, well-defined "current period" to shift back from, and a genuinely unfiltered grand total — spanning two full years — isn't one. The fix was an explicit Year filter, giving the measure something real to compare against.

But the bug sitting right next to it was the interesting one. A table visual showing YoY% by region had an auto-generated Total row reading -6.91% — the literal arithmetic sum of three independent percentages. Power BI defaults a table's Total row to Sum for any numeric column, percentages included, and nobody had told it not to. This is the exact rule from Episode 1's measure-design guide: never average or sum a rate measure across segments. I wasn't planning to demonstrate that bug live. It just happened, in my own dashboard, which is a better argument for why the rule matters than any amount of scripted explanation.

## What ten bugs actually taught me

A tutorial that goes smoothly hides every decision that could have gone wrong. Building the same project for real surfaced all of them: a provisioning restriction with no documentation, a UI toggle in a non-obvious location, a genuine platform constraint that changes where a fix has to live, two Delta Lake permissions that look like one, a naming collision rule I'd never hit before, a silent type-coercion failure, and a conceptual gap between "this is my calendar" and "this is connected to my facts" that I suspect trips up more people than admit to it.

None of these were hard to fix once identified. All of them were invisible until they happened.

---

*Full error messages, fixes, and the updated execution runbook — link below. Episode Three turns this into an actual Tutor/User training pack, informed by every real gap this build surfaced.*

#PowerBI #MicrosoftFabric #DirectLake #DataEngineering #DAX
