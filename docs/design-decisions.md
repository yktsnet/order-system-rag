# Design Decisions

The full text of the design decisions of order-system-rag. Each decision records not only "what was chosen" but also "what was discarded and why". For just the main points, see [Design Decisions in the README](../README.md#design-decisions).

## Why RAG and Text-to-SQL are compared in the same domain

Ordering work produces both clean structured data, entered through forms and validated, and the unstructured text of the document PDFs that arrive from business partners. Applying both methods to the same domain and the same questions shows, on the basis of measurement, "which method is strong at what, and what it cannot reach". The main aim is to avoid mismatched choices, such as forcing structured aggregation like sales totals and rankings through RAG, or forcing free text like payment due dates and special notes into SQL.

## Why Azure is limited to the AI layer

There is already a track record with VM and container platforms (IaaS/PaaS) in other projects, so to avoid overlap only Azure's AI layer services, Document Intelligence and AI Search, are used through their APIs. The free tiers (AI Search Free, Document Intelligence F0) are enough for the scale of a demo.

## Why the search platform and embedding are separated

Azure AI Search is infrastructure for indexing + vector search, designed not to care who generates the embeddings. Search is Azure AI Search and embedding is Gemini (free tier, zero cost), kept separate. RAG also works with pgvector, but since the subject is "practical use on Azure", AI Search is adopted.

## Why generation defaults to Gemini and is replaceable

Azure OpenAI has no permanent free tier and is the only point that is billed and requires an access application. To keep the demo always public, generation defaults to Gemini (free tier), with the provider separated so that it can be replaced with Azure OpenAI. As long as ingestion and search are gathered on Azure, the subject holds, and the choice of generation provider does not shake it.

## Why it has its own SQL schema instead of reusing the existing order DB

The original idea was to link with the order DB of the sister repo [order-system-migration](https://github.com/yktsnet/order-system-migration) and compare with the same partners and items. Investigation showed that its `Orders` table is independently generated synthetic data (400 rows) unrelated to the PDFs of this repo, and a flat order record for aggregation by category, a different data model from the 3-stage document lifecycle of "quotation → delivery → invoice" that this repo handles (for the background, see [findings.md](findings.md)).

Reusing the existing DB would not give "a fair comparison on the same data source", so the link was dropped and `documents` / `items` tables matching the extracted data of this repo (`src/ingest/extracted/*.json`) were prepared here. No independent service was created; it is kept to the scale of adding one load into SQLite to the existing "extract → load" process.

## Why routing is folded into two values

Routing originally assumed three values, "SQL / RAG / both", but for questions the SQL schema can cover, structured data is always more accurate, so the execution path can be decided uniquely. There was no point in keeping "both" as a class, so it was abolished and reduced to `Literal["sql", "rag"]`.

## Why the LLM infers the reason for no answer (safety boundary)

It is guaranteed that "anything not in the search results / SQL execution results is not answered", and RAG presents the file names of the documents it is based on as sources. The SQL path takes "only SELECT is allowed" (prohibited keyword check, read-only connection) as the boundary of damage.

When there is no answer, instead of a fixed text, the LLM infers and returns what was searched for and not found. However, the document contents and data contents themselves are not passed to the reason generation prompt; only the search conditions, scores, SQL execution errors and routing reasons are the material (keeping the principle "do not assert without grounds" and leaving only putting the reason into words to the LLM). If the Gemini call fails, it falls back to a fixed text.

Also, for ambiguous questions where the top candidates are so close that they cannot be narrowed to one, the generation prompt instructs it to avoid an assertive answer and answer that "there are several candidates that cannot be told apart". "An ambiguous question" and "a question not in the data" differ only in the layer where the symptom appears; in essence both are about the same policy of "how confidently to answer". So no new classification layer or ask-back UI was made, and each path (RAG, SQL) holds it as a self-contained guard.

## What was passed over

- **Human-in-the-loop** (interrupting the flow with `interrupt` → human judgment → resuming). The value of a chatbot is an immediate response, and stopping midway to ask for approval is an unnatural experience. HITL is a pattern for background agents (long-running tasks, writing to external systems) and does not suit a search chatbot
- **A self-correction loop for SQL generation** (a cyclic edge that feeds back to `generate_sql` to regenerate when `execute_sql` gives 0 rows or an error). This is an area where LangGraph's cyclic graphs work straightforwardly, but it was judged that it needs control of the retry limit and raises the complexity of the demo, while its effect is hard to measure at the current data scale (30 documents)
- **A prior grounding node before SQL generation** (an independent node that first gets statistics such as `MIN/MAX(invoice_date)` and includes them in the prompt). It might reduce wrong SQL generation for questions with out-of-range dates, but "accurately explaining why it cannot answer" was given priority over "making it able to answer", and it is on hold, not started
- **Resolving comparisons across transactions** (holding the relationships between documents with GraphRAG, or a multi-hop, agent-like composition that queries SQL with the invoice_id of the RAG search results). Adding the transaction ID itself to the schema is the more straightforward solution, but even without doing so the above approaches are possible in principle. However, at the current data scale and number of question patterns, it is hard to measure an effect worth the overhead of building a graph or multi-step reasoning, so it was passed over
