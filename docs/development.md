# Development

How to develop locally. Dependencies are managed in disposable nix-shell environments, without pip install. To run it as in production, see [Quick start](../README.md#quick-start) (Docker) in the README.

## Environment variables

```bash
cp .env.example .env
# Set AZURE_DOCUMENT_INTELLIGENCE_*, AZURE_SEARCH_*, GEMINI_API_KEY
```

## Generate sample PDFs

```bash
nix-shell -p python3Packages.reportlab --run "python3 src/generate_samples.py"
```

## Extract PDFs (billed by Azure)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ azure-ai-documentintelligence python-dotenv ])' \
  --run "python3 src/ingest/extract.py"
```

## Build the search index (billed by Azure)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ google-genai azure-search-documents python-dotenv ])' \
  --run "python3 src/search/index.py"
```

## Load SQLite tables

```bash
nix-shell -p python3 --run "python3 src/search/sqlite_load.py"
```

## Run the API (dev mode)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [
  google-genai azure-search-documents python-dotenv fastapi uvicorn langgraph
])' --run "uvicorn src.api.main:app --reload --port 8002"
```

## Run tests

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ pytest pytest-mock fastapi ])' --run "pytest tests/"
```

## Lint / type check

```bash
# Backend
nix-shell -p python3 --run "python3 -m py_compile src/api/main.py src/generate/rag.py src/ingest/extract.py src/search/index.py src/search/sqlite_load.py"
# Frontend
cd src/web && npm ci && npm run build
```

> Document Intelligence and AI Search have no local emulator. Rebuilding the index (`src/ingest/extract.py`, `src/search/index.py`) calls the Azure free tiers (F0, Free) directly.
