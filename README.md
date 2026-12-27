[🇬🇧 English](README.md) | [🇯🇵 日本語](README.ja.md)

# order-system-rag

[![CI](https://github.com/yktsnet/order-system-rag/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yktsnet/order-system-rag/actions/workflows/ci.yml)

A demo that uses business partners' document PDFs from the ordering domain (quotations, invoices, delivery notes) to compare side by side how RAG and Text-to-SQL answer the same question. It demonstrates the design decision to choose the tool based on the nature of the question.


## Screenshots

`docker compose up` reproduces the same screens locally.

| Document management | Data search |
|---|---|
| ![Document management screen](docs/screenshots/order-rag03.png) | ![Data search screen](docs/screenshots/order-rag02.png) |
| Filter the 30 quotations, invoices, and delivery notes by type. The drag-and-drop upload area shows a workflow where documents keep arriving | Ask a question about the documents and compare the answers from RAG (document search) and Text-to-SQL (aggregation) side by side |

![Usage guide screen](docs/screenshots/order-rag01.png)

The usage guide shows, for the same question, which method handles it well and which structurally can't answer it. For "What is the total order amount for Tokyo Shoji?", vector search retrieves only the top few documents, so it isn't suited to totaling all records, while Text-to-SQL covers every record with `SUM`. The guide makes this selection criterion visible.

## Quick start

### Prerequisites

- Docker Desktop
- API keys for Azure AI Document Intelligence, Azure AI Search, and the Gemini API

### Setup

```bash
cp .env.example .env
# Set each API key in .env (see .env.example)
docker compose up -d --build
```

App: http://localhost:8094

## Overview

The demo UI uses 30 document PDFs as source data and shows the RAG and Text-to-SQL answers to one question side by side.

| Tab | Content |
|---|---|
| Document Management | A list of 30 quotation, invoice, and delivery-note PDFs received from business partners, with a JSON preview. A drag-and-drop upload area illustrates a business flow where documents keep arriving. |
| Data Search | Question → two-column comparison of Text-to-SQL and RAG. The routing node judges the nature of the question and shows a recommendation badge with the reason. Each answer comes with step logs. |
| Usage Guide | Diagrams of the structural differences between Text-to-SQL and RAG, and their strengths and weaknesses by question pattern. |

Because Document Management is the main view, the context that "these 30 PDFs are the source data" carries over naturally to the Data Search tab.

## Architecture

**Ingestion (build time)**: The same JSON extracted from the document PDFs is loaded into both Azure AI Search for vector search and SQLite for structured search. RAG and Text-to-SQL read the same source, so the comparison is fair.

```mermaid
flowchart LR
    PDF["Document PDFs"] -->|"Document Intelligence"| JSON["Structured JSON"]
    JSON -->|"Gemini embedding"| AIS["Azure AI Search"]
    JSON --> SQLITE["SQLite"]
```

**Query (runtime)**: A LangGraph StateGraph routes each question and executes either the SQL path or the RAG path.

```mermaid
flowchart TD
    Q["Question"] --> route["route_query\nClassified by Gemini structured output\nsql / rag"]
    route -- sql --> gensql["generate_sql\nGemini generates SELECT statement"]
    gensql --> exec["execute_sql\nRead-only SQLite execution"]
    exec --> fmtsql["format_sql_answer\nGenerates if results exist / LLM infers reason otherwise"]
    fmtsql --> END(["Answer + route + sql_query/sql_rows"])

    route -- rag --> filt["extract_filters\nExtract date and vendor name"]
    filt --> embed["embed_query\nGemini Embedding"]
    embed --> search["search_docs\nAzure AI Search"]
    search --> rel{"check_relevance\nScore ≥ 0.70?"}
    rel -- Yes --> gen["generate_answer\nGemini"]
    rel -- No --> refuse["refuse\nLLM infers reason + refused: true"]
    gen --> END
    refuse --> END
```

One graph has two kinds of branching through `conditional_edges`:
- **LLM branching (routing)**: Classifies the question as `sql` or `rag` and switches the execution path itself. For questions the SQL schema covers, structured data is always more accurate, so there is no "both" class.
- **Deterministic branching (relevance check)**: Compares the search score with a threshold (0.70). When the evidence is insufficient, it branches deterministically to `refused: true` without calling the generation LLM (to limit cost and prevent hallucination).

Separately from this automatic routing, the two-column comparison in the Data Search tab uses the `force_route` parameter to run both the RAG and SQL paths.

## Capability comparison

We connected both methods to the same data source and asked them real questions.

| Example question | Text-to-SQL | RAG |
|---|---|---|
| What is Tokyo Shoji's total order amount? | ✅ Aggregated with `SELECT SUM(...)` | ⚠️ Shows amounts from individual documents but can't total all records |
| What is the payment due date on Tokyo Shoji's invoice? | ⚠️ The schema has no payment due date column, so no SQL can be generated | ✅ Extracted from the document PDF text |
| Which invoice has the highest amount? | ✅ `ORDER BY invoice_total DESC LIMIT 1` | ⚠️ Can suggest top candidates but can't guarantee that all records were compared |
| Are there any transactions where the quotation and invoice amounts differ? | ❌ The schema has no transaction ID linking quotations and invoices, so SQL generation fails | ❌ Search works on single documents, so it can't compare across transactions |
| What is next year's revenue forecast? | ❌ | ❌ → Both methods decline to answer |

Neither method can, in principle, answer a cross-transaction comparison such as the difference between a quotation and an invoice. The limit is in the data model, not a flaw in the implementation: the `documents` table has no transaction ID linking quotations, deliveries, and invoices. When there is no answer, the LLM infers the reason and explains it specifically (see [Design decisions](#design-decisions)).

[docs/findings.md](docs/findings.md) records the baseline measurement that preceded this comparison: the defects it found in the foundation and how they were fixed.

## Tech stack

| Layer | Technology | Rationale |
|---|---|---|
| Document understanding | Azure AI Document Intelligence (prebuilt-invoice) | Accurate structured extraction and confidence scores are the core requirements. A dedicated service is more reliable here than a general-purpose multimodal LLM. |
| Vector search | Azure AI Search (HNSW, 3072 dims) | Keeps the whole RAG backbone on Azure to reproduce enterprise Azure RAG. By design, AI Search accepts embeddings from any source. |
| Structured search | SQLite (`documents` / `items` tables) | Stores the extracted document data directly as tables. At this scale, adding one load target to the existing extract→load step is enough, so we chose this lightweight option over a separate service. |
| Embedding | Gemini `gemini-embedding-001` | The free tier (1,500 req/min) keeps the public demo at zero cost. |
| LLM (routing, SQL generation, generation) | Gemini (swappable to Azure OpenAI) | A permanent free tier keeps the cost of running it publicly at zero. Azure OpenAI can be swapped in for enterprise requirements. |
| Orchestration | LangGraph StateGraph | `conditional_edges` implements both LLM branching and deterministic branching in one graph and separates the SQL and RAG paths. |
| API | FastAPI + Uvicorn | One container serves both the API and the React static files, which simplifies port management. |
| Demo UI | React + TypeScript + Vite + shadcn/ui (Catppuccin Latte + Teal accent) | — |
| Dependency management | Nix (disposable nix-shell environments) | Switches language environments without `pip install`. Production runs on Docker and development in nix-shell, so the environments stay separate. |

## Design decisions

Only the main points are listed here. [docs/design-decisions.md](docs/design-decisions.md) has each decision in full, including what was rejected and why.

- **Compare RAG and Text-to-SQL in the same domain**: Measurements help avoid choosing the wrong one, such as forcing structured aggregation through RAG or forcing free text into SQL.
- **Azure for the AI layer only, Gemini as the generation default**: Document Intelligence and AI Search are used through their APIs, while embedding and generation run on Gemini's free tier to keep the demo at zero cost (swappable to Azure OpenAI by design).
- **Its own SQL schema**: The existing order DB holds synthetic data from a different source, so it wasn't reused. New `documents` / `items` tables match this repo's extracted JSON.
- **Two-value routing**: For questions SQL covers, structured data is always more accurate, so the "both" class was removed.
- **The LLM infers the reason for no answer**: The rule "don't answer without evidence" is guaranteed deterministically, and only the wording of the reason is delegated to the LLM.

## Scope

### Focus

- Grounded RAG search over document PDFs (unstructured data), compared with Text-to-SQL on the same data source
- Practical use of Azure AI Document Intelligence and AI Search
- Branching patterns with LangGraph `conditional_edges` (LLM routing branch + deterministic relevance branch)
- No-answer policy (no evidence → the LLM infers the reason and returns `refused: true`) and source citations

### Out of scope

- Full authentication and authorization implementation
- Large-scale operation (such as index tuning and sharding)
- General-purpose use as an OSS library (this is a demo and portfolio project)
- Comparisons across transactions (such as differences between quotation and invoice): `documents` has no transaction ID, a data-model limit that neither RAG nor SQL can overcome in principle

## Deploy

Self-hosted (NixOS), published via Cloudflare Tunnel.

```bash
docker compose up -d --build
```

Port `8094` (host) → port `8002` inside the container (FastAPI + React static files).

## Development

See [docs/development.md](docs/development.md) for environment variables, sample PDF generation, index building, running the API, tests, and lint. Dependencies are managed in disposable nix-shell environments, without `pip install`.

## How this was built

Development follows an issue-driven workflow that separates design (interactive AI), implementation (autonomous AI), and verification (a human merges). An AI agent implements each change starting from an issue file, and dangerous operations are blocked by configuration rather than by convention. The workflow lives in [sdlc-kit](https://github.com/yktsnet/sdlc-kit), and the hooks and settings that stop dangerous operations in [dotfiles-public](https://github.com/yktsnet/dotfiles-public); the process itself is visible in this repository's issues and PRs.
