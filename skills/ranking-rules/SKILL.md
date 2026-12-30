---
name: ranking-rules
description: Rules for judging cases where our own search did return results but the user is unhappy with them. Use when own_log shows result_count above 0.
---

# Our search returned results

Rules:

- R2: If both our search and the competitor return results, a difference in
  result counts alone does not indicate a search quality issue.
- R3: Competitor results can help verify airport names and codes. A competitor
  returning results alone is not enough to confirm an issue with our search.

How to decide:

1. Compare the top results, not the counts.
2. Our top result is a different place from the one the user asked for:
   ranking_issue.
3. Our top result is the place the user asked for: no_fault.

Lessons from past cases:

- The log only records the name of our first result. Never state that another
  airport was in our results, or where it was ranked.
- An airport being in our catalog does not show that our search returned it.
