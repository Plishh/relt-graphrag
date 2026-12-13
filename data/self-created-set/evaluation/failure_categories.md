# Failure Categories for Temporal Multi-Hop GraphRAG Evaluation

This document defines the diagnostic failure categories referenced in `evaluation/cases.jsonl` (`expected_failure_mode_for_static_graph`) and used when inspecting GraphRAG answers alongside retrieved `TextUnits`, entities, and extracted relationships.

## Category Definitions

- **`stale_first_hop`** — The system follows an obsolete relation from the query entity (for example, routing through a former employer, previous headquarters city, former club, or prior institutional affiliation) instead of the updated first-hop target valid at the query's `as_of` date.
- **`stale_second_hop`** — The system reaches the correct intermediate entity on the first hop, but follows an obsolete leader, director, chair, or head-of-government relation on the second hop instead of the role holder valid at the query's `as_of` date.
- **`two_stale_hops`** — Both required hops have newer replacements in the corpus, and the system traverses one or both obsolete links (either routing through the outdated intermediate entity, selecting an outdated leader at the new intermediate entity, or combining both stale hops).
- **`bridge_gap`** — A relevant temporal update is retrieved on one hop, but the required second-hop bridge fact is missing from the retrieved context or extracted graph neighbourhood, preventing completion of the two-hop reasoning chain.
- **`historical_query_failure`** (also noted as **`may_prefer_recent_but_temporally_wrong_path`** in locked example `T01-historical`) — The query asks about an earlier `as_of` time (e.g., `in 2020` or `in 2021`), and the system erroneously uses a newer fact that only became valid after the requested historical date.
- **`false_supersession`** — A genuinely multi-valued relation (such as concurrent equity investments, simultaneous board memberships, or parallel collaborations) is incorrectly treated as single-valued and superseded when a later value is added, causing an earlier still-valid branch to be retired.
- **`late_arrival_order_error`** — A fact's temporal validity or supersession priority is incorrectly determined by document ingestion order rather than the document or event timestamp embedded in the text (for example, when older historical documents are ingested after newer documents and overwrite current facts).
