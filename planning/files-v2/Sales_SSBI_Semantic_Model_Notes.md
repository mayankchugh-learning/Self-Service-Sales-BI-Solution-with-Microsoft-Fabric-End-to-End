# Sales SSBI Semantic Model — Excel + Azure SQL → Microsoft Fabric → Power BI
### by Mayank Chugh | Episode 1 | Project-based build

> 🆕 **A note before this one:** this is a departure from my usual AI-engineering
> content, and that's deliberate. Microsoft Fabric is one of the fastest-growing
> platforms in the data space right now, and the line between "AI engineer" and
> "data engineer" is blurring — understanding the semantic layer underneath an
> AI system is becoming a real differentiator. This is a new track, not a
> replacement — regular AI content continues alongside it.

## ⚠️ Execution Notes

| Item | What Happened |
|---|---|
| Bronze reconciliation | 10,593 rows from the Excel source matched 10,593 rows from the Azure-SQL-equivalent source exactly — safe to treat either as an interchangeable input |
| Silver join quality | Zero null values in Region or Brand after joining the fact table to both dimensions — grain preserved at one row per transaction line |
| Context-mismatch demo | Gap between naive-average and correctly-recomputed GM% came out small (0.13pp) on this dataset — reported honestly rather than replaced with a more dramatic invented number |

## Table of Contents

1. [What Is a Semantic Model, Really?](#1-what-is-a-semantic-model-really)
2. [The Problem This Training Solves](#2-the-problem-this-training-solves)
3. [Architecture Overview](#3-architecture-overview)
4. [The Dataset](#4-the-dataset)
5. [Additive vs. Rate Measures](#5-additive-vs-rate-measures)
6. [Live Demo Results](#6-live-demo-results)
7. [The Averaging Trap, In Real Numbers](#7-the-averaging-trap-in-real-numbers)
8. [Real-World Use Case](#8-real-world-use-case)
9. [Key Takeaways](#9-key-takeaways)
10. [What's Coming Next](#10-whats-coming-next)

---

## 1. What Is a Semantic Model, Really?

A semantic model is not the dashboard. It's the layer underneath the dashboard
that decides what a KPI *means*, consistently, no matter who's looking at it.
Three components:

- **Dimensions** — the lenses you view the business through: Region, Store,
  Brand, Product Category, Channel, Time.
- **Measures** — the math. Some are additive (safe to sum any way you slice
  them). Some are rates (never safe to average — must be recomputed from
  totals at whatever grain you're viewing).
- **Relationships** — how fact and dimension tables connect, and critically,
  at what *grain*. A relationship grained coarser than the fact table will
  silently return blank if you filter below that grain.

## 2. The Problem This Training Solves

The most common support ticket a self-service BI team gets is "why do the
numbers differ?" It usually traces to one of three causes: mismatched time
grain between two viewers, a relationship grain mismatch producing a blank
card, or — the sneaky one — a rate measure averaged across segments instead
of recomputed from totals.

## 3. Architecture Overview

```
 SOURCES              BRONZE                 SILVER                 GOLD                POWER BI
┌───────────┐    ┌──────────────┐    ┌──────────────────┐    ┌───────────────┐    ┌────────────────┐
│ Excel     │───▶│ Raw ingest,  │───▶│ De-dupe + join    │───▶│ Rev/Units/GM% │───▶│ Semantic model  │
│ workbook  │    │ reconciled   │    │ fact ↔ dimensions │    │ by Region,    │    │ DAX measures +  │
│           │    │ 10,593 =     │    │ zero nulls after  │    │ Category,     │    │ report          │
│ Azure SQL │───▶│ 10,593       │    │ join              │    │ Channel       │    │                 │
│ DB        │    │              │    │                   │    │               │    │                 │
└───────────┘    └──────────────┘    └───────────────────┘    └───────────────┘    └─────────────────┘
```

Fabric-native equivalent for each layer:

- **Bronze:** two Copy Data activities in a Fabric Data Pipeline — one source
  is an Excel file via a OneLake shortcut, the other an Azure SQL Database
  linked service — both landing Parquet in the same `Files/bronze/` folder.
- **Silver:** a PySpark notebook writing conformed Delta tables.
- **Gold:** an aggregation notebook writing business-ready Delta tables.
- **Power BI:** reads Gold directly via Direct Lake mode in production (this
  episode uses Import mode locally for the walkthrough).

## 4. The Dataset

A synthetic, two-year (2024–2025) luxury retail sales dataset — no client
data used anywhere in this build.

- **Dimensions:** Region (APAC / EMEA / Americas) → Country → Store/Outlet;
  Brand (4 fictional houses) → Product Category (Handbags, Watches, Footwear,
  Ready-to-Wear, Accessories); Channel (Boutique, E-commerce, Department
  Store, Wholesale); Time (Date → Month → Quarter → Year).
- **Fact table grain:** one row per transaction line, 10,593 rows total.
- **Measures modeled:** Revenue, Gross Revenue, COGS, Units, Transactions
  (additive); AOV, GM%, YoY%, Target/Forecast Accuracy (context-sensitive).

## 5. Additive vs. Rate Measures

| Measure | Additive? | Safe to average across segments? |
|---|---|---|
| Revenue, Units, COGS | Yes | N/A — always sum |
| AOV | No | Never — recompute from Revenue ÷ Transactions |
| GM% | No | Never — recompute from (Revenue − COGS) ÷ Revenue |
| YoY% | No | Never — recompute from period totals |
| Target Accuracy% | No | Never — recompute from Actual ÷ Target sums |

The DAX pattern that keeps rate measures correct is `DIVIDE()`, which
recomputes from the summed numerator and denominator inside whatever filter
context the report visual is currently in. The anti-pattern is `AVERAGEX()`
over a pre-computed ratio column — that treats every segment as an equally
weighted vote regardless of how much revenue it actually represents.

## 6. Live Demo Results

Executed against the real 10,593-row Gold layer:

- **Total Revenue:** $31,856,730.94 · **Total Units:** 13,851
- **Company-wide GM%:** 53.60%
- **Company-wide YoY% (2025 vs. 2024):** −2.04%
- **Target Accuracy% (company-wide):** 95.86% ($31,856,730.94 actual vs.
  $33,233,006.99 target)
- **Top region by revenue:** EMEA · **Top category:** Watches · **Top
  channel:** Boutique

## 7. The Averaging Trap, In Real Numbers

Split into 15 Region × Category segments, GM% computed two ways:

| Method | Result |
|---|---|
| Naive — simple average of the 15 segment GM% values | 53.47% |
| Correct — GM% recomputed from summed Revenue and COGS across all 15 | 53.60% |
| Gap | 0.13 percentage points |

The gap is modest *because this particular dataset's 15 segments happen to
be fairly balanced in size*. The method — not the size of today's gap — is
what protects you: `DIVIDE()` recomputing from summed totals is correct by
construction, and the same averaging mistake can swing several points the
moment one segment starts dominating volume.

## 8. Real-World Use Case

| View | YoY% | Story |
|---|---|---|
| Company-wide | −2.04% | Looks like a quiet, slightly-down year |
| APAC | +0.49% | Actually growing |
| EMEA | −2.48% | Modest decline |
| Americas | −4.92% | Driving the entire blended decline |

Adding one dimension — Region — completely changes what the number is
telling you. This is the "navigate → validate → diagnose → decide" workflow
in a single screen: the blended KPI card alone would never have surfaced
that APAC is the region actually growing.

## 9. Key Takeaways

1. A semantic model is the measure design — get that right and the report is
   almost incidental.
2. Additive measures (Revenue, Units) sum anywhere. Rate measures (AOV, GM%,
   YoY%, Target Accuracy%) are never safe to average — always recompute from
   totals.
3. A blended company-wide number can hide the opposite story in its parts —
   always drill one dimension before trusting a single KPI card.
4. Ingesting from Excel and from a database into the same Bronze/Silver/Gold
   shape means either source produces an identical semantic model.
5. Training a semantic model's users means teaching filter-context literacy,
   not just where the buttons are.

## 10. What's Coming Next

Episode Two: turning this project into an actual Tutor/User training pack —
paired decks, guided Excel + Power BI exercises, and the documentation
template (training approach, user needs analysis, feedback summary).

---
*Made with ❤️ by Mayank Chugh*
