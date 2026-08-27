New territory for this page — if you're here for the AI content, this is an addition, not a pivot. Fabric is hot right now, and I think it's worth the muscle.

A measure reading exactly 0.000000 is not the same as a measure that's broken. That took me longer to internalize than I'd like to admit.

I just finished building a Sales SSBI semantic model for real — browser-only, in production Microsoft Fabric, no Power BI Desktop. Episode 1 of this series was the clean tutorial version. This is the honest one: 10 real bugs, hit live, each with a real fix.

The one that taught me the most: my YoY% measure read exactly 0 on every visual. Not blank, not an error — a clean, confident zero, which looks exactly like a chart-rendering problem. Turned out "Mark as date table" only tells Power BI which column is a table's own date key — it does NOT create a relationship to your fact table. Without that relationship, SAMEPERIODLASTYEAR has nothing to filter by, so my prior-year measure silently equaled my current-year measure. Zero minus itself, divided by itself. Exactly zero. Correct DAX behavior — just not what I thought I'd told it to do.

A few more from the list:

🔹 Azure's free-tier SQL offer only works on Serverless Gen5, in specific regions — undocumented, and the error message doesn't say which condition failed.

🔹 Direct Lake tables can't have calculated columns. At all. Needed a composite key for a relationship and had to build it upstream in PySpark instead of the modeling view — a genuinely different mental model from Import mode.

🔹 The best bug in the whole build wasn't planned: a table's auto-generated Total row summed three independent YoY percentages into a meaningless -6.91%. That's the EXACT "never sum a rate measure" rule from my own Episode 1 training deck, showing up unscripted in my own dashboard. Better proof of the lesson than the demo I'd already recorded.

None of these were hard to fix once I found them. All of them were invisible until they happened — which is the entire argument for building things for real instead of just watching a tutorial.

Full error messages + fixes in the video, link in comments 👇

#PowerBI #MicrosoftFabric #DirectLake #DataEngineering #DAX
