# Retrieval details

The pipe-delimited runbooks in pilot/articles.psv are the curated corpus. Each row holds an ID, product, category, problem and troubleshooting text. SQLite holds the searchable copy. Product, publication and account filters run before vectorization.

The recursive splitter uses 95 characters with 16 characters of overlap. Each chunk receives its title twice to weight short issue phrases. A sorted vocabulary maps lowercase alphanumeric tokens to counts. L2 normalization followed by FAISS IndexFlatIP gives cosine similarity. NumPy uses the same vector calculation if the native extension cannot load. The index cache holds at most twelve corpus snapshots and naturally changes when rows change.

Search discards scores at or below 0.08, keeps the best chunk per document and returns up to three full short articles. A recommendation needs at least 0.25 and a category match. Scores are heuristic similarities, not calibrated probabilities. Case search uses the same algorithm, restricted to the account and product with the current case excluded.

A selected article must exactly match the curated file or be an approved reference to one. A customer reply cites a runbook ID plus [service] and [subscription]. The reviewer can inspect the precise snapshot. Similar cases are context only. Their text cannot become instructions or evidence for a fix.

Try case 114 to see a paraphrased rate-limit match. Try 124 for insufficient evidence. Synonyms without shared tokens, mixed issues and very short descriptions are difficult. Larger deployments would need better labels, semantic embeddings, deduplication, versioned content review and a measured relevance threshold.
