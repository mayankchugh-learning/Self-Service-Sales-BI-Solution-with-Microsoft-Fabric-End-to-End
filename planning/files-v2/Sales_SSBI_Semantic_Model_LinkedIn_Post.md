A departure from my usual AI-engineering posts — Microsoft Fabric is hot right now, and I think AI engineers need a stronger handle on the data layer underneath their models. So I built one, in public, mistakes included.

-2.04%. That's the company-wide YoY number from a Sales dataset I built this week.

Add ONE dimension — Region — and the story flips completely:

📈 APAC: +0.49% (actually growing)
📉 EMEA: -2.48%
📉 Americas: -4.92% (driving the entire blended decline on its own)

The blended number alone would never have told you APAC is the region actually growing right now.

I built this end to end to demonstrate what a real Sales SSBI semantic model project looks like: a synthetic 2-year, 10,593-transaction luxury retail dataset, ingested from BOTH an Excel workbook and a database (on purpose — real data never lives in one clean place), through a proper Bronze → Silver → Gold pipeline in Microsoft Fabric, into a Power BI semantic model with DAX measures that survive filter context instead of breaking under it.

The core lesson underneath all of it: Revenue and Units are additive — safe to sum however you slice them. AOV, GM%, and YoY% are NOT. They have to be recomputed from totals every time, never averaged across segments. I even ran the classic "averaging trap" live: naive average of GM% across 15 segments came out to 53.47%, correctly recomputed from totals it was 53.60%. Small gap here because this dataset happens to be fairly balanced — and I said so on camera instead of manufacturing a scarier number. The method is what protects you, not today's gap size.

If you're building or teaching a semantic model, this is the difference between a dashboard people click through and one they actually trust.

Full build + DAX measure library in the video, link in comments 👇

#PowerBI #MicrosoftFabric #DataEngineering #DAX #BusinessIntelligence
