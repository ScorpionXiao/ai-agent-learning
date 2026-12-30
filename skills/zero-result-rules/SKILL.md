---
name: zero-result-rules
description: Rules for judging cases where our own search returned 0 results. Use when own_log shows result_count=0.
---

# Our search returned 0 results

Rules:

- R1: If a query clearly refers to a real airport and our search returns 0
  results, it is a potential recall issue. Check whether the airport is in our
  catalog.
- R3: Competitor results can help verify airport names and codes. A competitor
  returning results alone is not enough to confirm an issue with our search.
- R4: If the query is meaningless random characters and both searches return 0
  results, it is an invalid query and needs no action.

How to decide:

1. Both searches returned 0 and the text is random characters: invalid_query.
2. The airport is not in our catalog: missing_data.
3. The airport is in our catalog: query_not_understood.

Lessons from past cases:

- Compare the asked= value in own_log with the user's search term. Only when
  own_log has found=False for the search term and found=True for another name,
  say that the conclusion relies on that other name.
- The catalog is always asked by airport code. That is normal and not worth
  mentioning.
- One catalog line shows one name. It does not show that the catalog has no
  other names for that airport.
