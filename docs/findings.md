# Findings

A record of the baseline measurement. In the course of self-assessing "how far can RAG be said to have been used technically", the baseline Retrieval was measured by hand before adding extra features such as hybrid search or evaluation metrics. The expected weakness (vector search confusing similar documents) hardly occurred, and an unexpected kind of problem was found instead. This record became the basis for proceeding with the priority "measuring showed defects in the foundation, and fixing them improved it" over "raising accuracy by adding advanced techniques".

All of the problems have been fixed. The [Capability Comparison](../README.md#capability-comparison) in the README was carried out after these fixes.

## 1. doc_type does not represent reality (fixed, Issue 11)

**What was seen**: `doc_type` in the search results was always `"invoice"`, even for a delivery note such as `delivery_09.pdf`.

**Cause**: `doc.doc_type` in `src/ingest/extract.py` is a fixed label returned by the `prebuilt-invoice` model of Azure Document Intelligence, not a value that actually classifies quotations / delivery notes / invoices.

**What was learned**: the initial expectation that "the metadata filter is weak because it is not connected" was insufficient. It turned out that even if connected it would not work as things were (filtering by `doc_type` hits everything), a problem in the foundation to be fixed first. It was fixed by reclassifying from the file name prefix.

## 2. The metadata filter is not connected (fixed, Issue 12)

**What was seen**: `_search()` in `src/generate/rag.py` did only vector search, and used none of the `filter`-capable fields already defined in the index (date, partner name).

**Measurement**: asking 「2026年6月8日に納品した内容を教えて」 (tell me what was delivered on June 8, 2026) with a date that exists put the correct answer at rank1, but the score difference from rank2 was almost zero (0.7927 vs 0.792). The date, a decisive clue, had almost no effect in vector search.

**What was learned**: unlike `doc_type`, `invoice_date` and the like hold correct values, so connecting the filter improves things reliably and measurably. It is more cost-effective than hybrid search. Solved by connecting the filter to `_search()`.

## 3. Several documents are mixed in the answer to an ambiguous question (handled, Issue 16)

**What was seen**: for a question without an entity (company name, date), such as 「届いた荷物の中身は?」 (what is in the package that arrived?), it returns an answer mixing all of the top 5, whose scores are close.

**What was learned**: the cause is not the closeness of the scores but that the question has no clue. However, no new classification layer or ask-back UI is needed; it is about the generation-side policy of "how confidently to answer", the same as the existing no-answer policy (refuse by `RELEVANCE_THRESHOLD`). Handled by adding to the generation prompt the instruction "if several candidates cannot be told apart, answer to that effect".

## 4. Routing only classifies and does not branch (fixed, Issue 14)

**What was seen**: the `route_query` node classified questions into `sql`/`rag`/`both`, but the graph after it always went through only the RAG path, `embed_query → search_docs`, regardless of the classification.

**What was learned**: to the question "isn't the design of combining the two kinds a good model?", the assessment was that the design idea is right but the implementation does not embody it. The classification logic itself (LLM structured output) was kept, and the missing branch wiring was added with `add_conditional_edges`. The classification was also reduced to two values (see [design-decisions.md](design-decisions.md)).

## 5. The cross-origin problem with the existing order DB (change of policy, Issues 13–15)

**What was seen**: the `Orders` table of `order-system-migration` that SearchTab was calling is synthetic data (400 rows) generated independently by `generate_seed.py`. The company names (東京商事 etc.) are made similar, but the transactions were unrelated to the PDFs of this repo.

**What was learned**: what the old plan assumed, "make it comparable by using the same partners and items as the existing order DB", had not been achieved. In addition, `Orders` is a flat order record for aggregation by category, a different data model from the 3-stage document lifecycle of "quotation → delivery → invoice" that this repo handles. The policy was changed to not reuse the SQL side and to prepare a SQL schema here that matches the extracted data of this repo (for the full text of the decision, see [design-decisions.md](design-decisions.md)).
