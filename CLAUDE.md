## Commands

Generate the sample PDFs (reportlab):
```
nix-shell -p python3Packages.reportlab --run "python3 src/generate_samples.py"
```

Extract the PDFs (Azure Document Intelligence — billed):
```
nix-shell -p 'python3.withPackages (ps: with ps; [ azure-ai-documentintelligence python-dotenv ])' \
  --run "python3 src/ingest/extract.py"
```

Build the index (Gemini embedding + Azure AI Search — billed):
```
nix-shell -p 'python3.withPackages (ps: with ps; [ google-genai azure-search-documents python-dotenv ])' \
  --run "python3 src/search/index.py"
```

Load the SQLite tables:
```
nix-shell -p python3 --run "python3 src/search/sqlite_load.py"
```

Start the RAG API:
```
nix-shell -p 'python3.withPackages (ps: with ps; [
  google-genai azure-search-documents python-dotenv fastapi uvicorn langgraph
])' --run "uvicorn src.api.main:app --reload --port 8002"
```

## Architecture essentials

Pipeline:
1. **Extraction**: `src/ingest/extract.py` — PDF → JSON with Azure Document Intelligence (`src/ingest/extracted/`)
2. **Index**: `src/search/index.py` — Gemini embedding → Azure AI Search (3072 dimensions) / `src/search/sqlite_load.py` — loads the same JSON into SQLite (`documents`/`items`)
3. **Routing, search, generation**: `src/generate/rag.py` — decides `sql`/`rag` with a LangGraph StateGraph, and runs the SQL path (`generate_sql → execute_sql → format_sql_answer`) or the RAG path (vector search, score threshold 0.70)

Dependencies are managed in a disposable nix-shell environment. No pip install needed. Environment variables are in `.env` (see `.env.example`).

## Data flow

```
src/samples/*.pdf
    ↓ ingest/extract.py  (Azure Document Intelligence prebuilt-invoice)
src/ingest/extracted/*.json
    ↓ search/index.py  (Gemini gemini-embedding-001 → Azure AI Search HNSW)
    ↓ search/sqlite_load.py  (documents/items tables)
Azure AI Search: order-system-rag-index (vector dimensions 3072) / src/search/order_system_rag.db
    ↓ generate/rag.py  LangGraph StateGraph:
        route_query
          ├─ (route=sql)  generate_sql → execute_sql → format_sql_answer
          └─ (route=rag)  extract_filters → embed_query → search_docs → check_relevance → generate_answer / refuse
FastAPI POST /rag → RagResponseModel
```

`route_query` decides `sql`/`rag` with LLM structured output. The classification always stays in state, but if the request has `force_route`, that takes precedence for the path executed (the 2-column comparison in SearchTab.tsx calls it twice, forcing the RAG and SQL paths).

## No-answer policy

- RAG path: `RELEVANCE_THRESHOLD = 0.70`. The deterministic branch that sets `refused: true` when all scores are below the threshold (`check_relevance` → `conditional_edges`) stays, but the `refuse` node has the LLM infer the reason and returns it (based only on the search filter conditions, the best score and the routing reason; document contents are not passed). It falls back to a fixed text only when the Gemini call fails.
- SQL path: if the generated SQL is not a `SELECT` statement, contains a prohibited keyword or refers to a column outside the schema, it is not executed, and this, along with a result of 0 rows, is treated as no answer through `sql_error` (`_is_safe_select`). `format_sql_answer` likewise passes `sql_error`, the routing reason and (when SQL generation itself failed) `sql_generation_reason` to the LLM to infer the reason.
- The design keeps the principle "do not assert without grounds" and leaves only putting the reason into words to the LLM (see "Why the LLM infers the reason for no answer (safety boundary)" in docs/design-decisions.md).

## Conventions

- Write the run command in the docstring at the top of each script

### Type hints

Use Python 3.10+ notation: `list[float]`, `float | None` (do not use `Optional[float]`)

### Data structures

- Use `@dataclass` for pure data without business logic (`SearchResult`, `RagResponse`)
- Use `pydantic.BaseModel` for API input and output

### Environment variables

- Load `PROJECT_ROOT / ".env"` with `python-dotenv` (call `load_dotenv` at the top of each script)
- Required keys: `os.environ["KEY"]` (fails immediately with KeyError if there is no value)
- Optional keys: `os.environ.get("KEY", default)`

### Error handling

- Batch script (`extract.py`): try/except per file, count the errors and continue
- FastAPI endpoints: leave exception handling to the framework's default (do not write additional handlers)

### External clients

- Authenticate with `AzureKeyCredential`
- Initialize clients on every request (no singletons)
- Manage embedding / generation model names as UPPER_SNAKE_CASE constants

## 検証手段

Backend (syntax check):
```
nix-shell -p python3 --run "python3 -m py_compile src/api/main.py src/generate/rag.py src/ingest/extract.py src/search/index.py src/search/sqlite_load.py src/generate_samples.py"
```

Frontend (type check / build):
```
cd src/web && npm ci && npm run build
```

## Guarantees

The HTTP-level input/output contract of the FastAPI endpoints exposed by `src/api/main.py` (`POST /rag`, `GET /files`, `GET /files/{filename}`, `GET /pdf/{filename}`, `GET /health`) is written as `# Guarantee: <one English sentence>` right before the test that holds it. The list is `docs/guarantees.md`, which ranks equal to `docs/design-decisions.md`. **Behavior not in the list is not a promise and may change without notice.**

Not included:

- `src/generate/rag.py` (the functions starting with an underscore such as `_is_safe_select`, and the routing, search and generation logic in general, including `check_relevance` / `RELEVANCE_THRESHOLD`) and `src/ingest/extract.py` (`extract_field` / `extract_currency` / `extract_item` etc.). They are internal implementation not called directly from outside, and `tests/test_rag_logic.py` and `tests/test_extract.py` are their unit tests
  - Exception: the property held by `_is_safe_select`, "SQL other than SELECT is not executed", is included as a safety guarantee of the API. The implementation may be replaced freely, but the property may not be given up
- Serving of static files, enabled only when `DIST_DIR` exists (`/` and the SPA assets)

Handling guarantees:

- Before adding, changing or removing one, put the English sentence and its Japanese translation in the issue's 保証 section and get the user's approval
- After editing the comments, regenerate `docs/guarantees.md` with `python3 .claude/scripts/guarantees.py list --write`. Do not edit it by hand
- Before committing, run `python3 .claude/scripts/guarantees.py changed` and ask the user about any existing guarantee it reports that was not approved
