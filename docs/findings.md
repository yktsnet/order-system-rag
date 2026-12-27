# Findings

A record of the baseline measurement. While assessing how far this project could claim to have used RAG in a technical sense, we tested the baseline retrieval by hand before adding features such as hybrid search or evaluation metrics. The weakness we expected (vector search confusing similar documents) hardly occurred. Instead, we found a kind of problem we hadn't expected. This record is why we prioritized "measuring revealed defects in the foundation, and fixing them improved results" over "adding advanced techniques to raise accuracy".

All of these problems have been addressed. The [capability comparison](../README.md#capability-comparison) in the README was run after the fixes.

## 1. doc_type doesn't reflect the actual document type (fixed, Issue 11)

**What we saw**: `doc_type` in the search results was always `"invoice"`, even for a delivery note such as `delivery_09.pdf`.

**Cause**: `doc.doc_type` in `src/ingest/extract.py` is a fixed label returned by the `prebuilt-invoice` model of Azure Document Intelligence. It does not classify documents as quotations, delivery notes, or invoices.

**What we learned**: our first guess, "the metadata filter is weak because it isn't connected", was incomplete. Connected as things stood, it wouldn't have worked (filtering by `doc_type` matches everything), so this was a problem in the foundation to fix first. We fixed it by reclassifying documents from the file name prefix.

## 2. The metadata filter isn't connected (fixed, Issue 12)

**What we saw**: `_search()` in `src/generate/rag.py` did only vector search and used none of the filterable fields already defined in the index (date, business partner name).

**Measurement**: we asked 「2026年6月8日に納品した内容を教えて」 ("Tell me what was delivered on June 8, 2026"), using a date that exists. The correct document came in at rank 1, but its score was almost the same as rank 2's (0.7927 vs. 0.792). The date, a decisive clue, had almost no effect on vector search.

**What we learned**: unlike `doc_type`, fields such as `invoice_date` hold correct values, so connecting a filter is a sure, measurable improvement. It is more cost-effective than hybrid search. Connecting the filter to `_search()` solved the problem.

## 3. Answers to ambiguous questions mix several documents (handled, Issue 16)

**What we saw**: for a question that names no entity (company or date), such as 「届いた荷物の中身は?」 ("What's in the package that arrived?"), the answer mixed all of the top 5 results, whose scores were close.

**What we learned**: the cause is not that the scores are close but that the question gives no clue. It doesn't call for a new classification layer or a follow-up-question UI. It is a matter of generation policy, how confidently to answer, just like the existing no-answer policy (refusal based on `RELEVANCE_THRESHOLD`). We handled it by adding an instruction to the generation prompt: if several candidates can't be told apart, say so.

## 4. Routing classifies but doesn't branch (fixed, Issue 14)

**What we saw**: the `route_query` node classified questions as `sql`/`rag`/`both`, but the rest of the graph always took the RAG path, `embed_query → search_docs`, whatever the classification.

**What we learned**: asked whether a design that combines the two approaches is a good model, the verdict was that the idea is right but the implementation didn't embody it. We kept the classification logic itself (LLM structured output) and wired up the missing branches with `add_conditional_edges`. We also narrowed the classification to two values (see [design-decisions.md](design-decisions.md)).

## 5. The existing order DB comes from a different data source (policy change, Issues 13–15)

**What we saw**: the `Orders` table of `order-system-migration`, which SearchTab was calling, holds synthetic data (400 rows) generated independently by `generate_seed.py`. The company names (such as 東京商事) resemble ours, but the transactions had nothing to do with the PDFs in this repo.

**What we learned**: the old plan to make results comparable by using the same business partners and items as the existing order DB had not been achieved. Also, `Orders` holds flat order records meant for aggregation by category, a different data model from the three-stage document lifecycle this repo handles, "quotation → delivery → invoice". We decided not to reuse that SQL side and to build our own SQL schema matching this repo's extracted data (see [design-decisions.md](design-decisions.md) for the full decision).
