# Design decisions

The full text of the design decisions behind order-system-rag. Each decision records both what was chosen and what was rejected and why. For the main points only, see [Design decisions in the README](../README.md#design-decisions).

## Why RAG and Text-to-SQL are compared in the same domain

Ordering work produces both clean structured data, entered through forms and validated, and unstructured text in the document PDFs that arrive from business partners. Putting the same questions from the same domain to both methods shows, with measurements, what each method is good at and what it can't reach. The main aim is to avoid choosing the wrong one, such as forcing structured aggregation like sales totals and rankings through RAG, or forcing free text like payment due dates and special notes into SQL.

## Why Azure is limited to the AI layer

Other projects already demonstrate experience with VM and container platforms (IaaS/PaaS). To avoid overlap, this one uses only Azure's AI layer services, Document Intelligence and AI Search, through their APIs. The free tiers (AI Search Free and Document Intelligence F0) are enough for a demo of this size.

## Why the search platform and embedding are separated

Azure AI Search is infrastructure for indexing and vector search, and by design it doesn't care who generates the embeddings. Search runs on Azure AI Search and embedding on Gemini (free tier, zero cost). RAG would also work with pgvector, but the subject is practical use on Azure, so the project uses AI Search.

## Why generation defaults to Gemini and is replaceable

Azure OpenAI has no permanent free tier. It is the only component that would be billed and that requires applying for access. To keep the demo publicly available at all times, generation defaults to Gemini (free tier), with the provider separated so it can be swapped for Azure OpenAI. The subject holds as long as ingestion and search are on Azure, and the choice of generation provider doesn't undermine it.

## Why it has its own SQL schema instead of reusing the existing order DB

The original plan was to link with the order DB of the sister repo [order-system-migration](https://github.com/yktsnet/order-system-migration) and compare using the same business partners and items. Investigation showed that its `Orders` table is independently generated synthetic data (400 rows), unrelated to the PDFs in this repo. It also holds flat order records meant for aggregation by category, a different data model from the three-stage document lifecycle this repo handles, "quotation → delivery → invoice" (see [findings.md](findings.md) for the background).

Reusing the existing DB would not give a fair comparison on the same data source, so we dropped the link and built our own `documents` / `items` tables to match this repo's extracted data (`src/ingest/extracted/*.json`). There is no separate service: the only addition is one load into SQLite in the existing "extract → load" process.

## Why routing is folded into two values

Routing was originally meant to have three values, "SQL / RAG / both". For questions the SQL schema covers, however, structured data is always more accurate, so there is only one right execution path. Keeping "both" as a class served no purpose, so we removed it and narrowed the type to `Literal["sql", "rag"]`.

## Why the LLM infers the reason for no answer (safety boundary)

The system guarantees that it doesn't answer anything that isn't in the search results or SQL execution results, and RAG cites the file names of the documents it relied on. On the SQL path, the limit on possible damage is "only SELECT is allowed" (a prohibited keyword check and a read-only connection).

When there is no answer, the LLM infers what was searched for and not found, and returns that instead of a fixed text. The reason generation prompt never receives the contents of documents or data. Its only inputs are the search conditions, scores, SQL execution errors, and the routing reason. This keeps the rule "don't assert without evidence" and delegates only the wording of the reason to the LLM. If the Gemini call fails, the system falls back to a fixed text.

For ambiguous questions, where the top candidates are too close to narrow down to one, the generation prompt tells the model not to give a definitive answer but to say that there are several candidates it can't tell apart. An ambiguous question and a question whose answer isn't in the data differ only in the layer where the symptom shows up. Both come down to the same policy: how confidently to answer. So we added no new classification layer or follow-up-question UI, and each path (RAG and SQL) has its own self-contained guard.

## What we left out

- **Human-in-the-loop** (pausing the flow with `interrupt`, getting a human decision, then resuming). A chatbot is valuable because it responds immediately, and stopping midway to ask for approval feels unnatural. HITL suits background agents (long-running tasks, writes to external systems), not a search chatbot
- **A self-correction loop for SQL generation** (a cyclic edge that sends feedback to `generate_sql` to regenerate when `execute_sql` returns 0 rows or an error). LangGraph's cyclic graphs handle this well, but it needs a retry limit and makes the demo more complex, and we judged its effect hard to measure at the current data size (30 documents)
- **A grounding node before SQL generation** (a separate node that first fetches statistics such as `MIN/MAX(invoice_date)` and puts them in the prompt). It might reduce wrong SQL for questions about out-of-range dates, but explaining accurately why a question can't be answered comes before making it answerable. On hold, not started
- **Supporting comparisons across transactions** (holding relationships between documents with GraphRAG, or a multi-hop, agent-like setup that queries SQL with the invoice_id from the RAG search results). Adding a transaction ID to the schema is the more straightforward fix, but these approaches would work in principle even without it. At the current data size and number of question patterns, though, it is hard to measure a benefit worth the overhead of building a graph or multi-step reasoning, so we passed
