# Failure Categories for Temporal-and-Relational Multi-Hop GraphRAG Evaluation

This document defines the diagnostic failure categories referenced in `evaluation/cases.jsonl` (`expected_failure_mode_for_static_graph`) and the deterministic evaluation metrics used when inspecting GraphRAG answers alongside retrieved `TextUnits`, entities, and extracted relationships.

## 1. Failure Category Definitions

- **`stale_first_hop`** — The system follows an obsolete relation from the query entity instead of the updated first-hop target valid at the query's `as_of` date.
- **`stale_second_hop`** / **`stale_middle_hop_and_cluster_fragmentation`** — The system reaches the correct first-hop entity, but follows an obsolete subsidiary, headquarters, or leadership relation on an intermediate or final hop, or fails to bridge across document clusters.
- **`two_stale_hops_and_cluster_fragmentation`** / **`two_stale_middle_hops_and_cluster_fragmentation`** / **`three_stale_hops_and_4_cluster_fragmentation`** / **`five_hop_fragmentation_and_three_stale_hops`** — Multiple hops along the 3–5 hop target chain have been superseded, and the system traverses one or more obsolete links or drops the multi-cluster relational path.
- **`bridge_gap`** — A relevant fact is retrieved on one hop, but a required intermediate bridge hop is missing from the retrieved context or extracted graph neighbourhood, preventing completion of the multi-hop reasoning chain.
- **`historical_query_failure`** — The query asks about an earlier `as_of` date (`temporal_position: "before"`), and the system erroneously uses a newer fact that only became valid after the requested date.
- **`false_supersession`** / **`false_supersession_or_unretired_divestment`** — A genuinely multi-valued relation (`cardinality: "multi"`, such as concurrent sovereign funding or parallel research collaborations) is incorrectly treated as single-valued and retired when a later value is added, or an explicitly terminated/divested branch (`valid_to <= as_of`) is kept active.
- **`publication_vs_effective_date_error`** — A fact's temporal validity is determined by document publication or ingestion order rather than the explicit effective/event date stated in the text (tested in `C0006`, where an ownership transfer effective `2021-03-01` is published in an archival digest on `2022-09-15`).
- **`successive_replacement_window_error`** / **`double_replacement_stale_hop_and_distractor_confusion`** — A single-valued relation undergoes multiple successive replacements over time (tested in `C0009`), and the system selects the wrong intermediate replacement window or confuses the target chain with one of the four structurally isomorphic distractor chains.

## 2. Deterministic Scoring Columns

When scoring system outputs against `evaluation/cases.jsonl`, report these deterministic columns:

| Column | Deterministic definition |
|---|---|
| `answer_match` | Predicted normalized answer matches `gold_answer` (or `answer_aliases`). |
| `gold_path_retrieved` | All gold facts/documents in `gold_path` (`source_doc_id`) are present in retrieved context. |
| `hop_1_correct` … `hop_5_correct` | The evidence retrieved/cited supports the active gold fact at that hop; `null` when `hop_count < k`. |
| `temporal_correct` | No selected/cited target-path fact is inactive at `as_of`. |
| `stale_fact_used` | Any selected/cited fact is an obsolete target-path fact listed in `historical_facts_that_must_not_answer`. |
| `distractor_fact_used` | Any selected/cited fact is a `role: "distractor"` fact listed in `historical_facts_that_must_not_answer`. |
| `unsupported_answer` | Answer is not supported by retrieved/cited source evidence. |
| `order_invariant` | Answer matches across chronological, reverse, and shuffled document ingestion orders. |
