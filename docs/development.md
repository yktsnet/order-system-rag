# Development

Steps for local development. Dependencies are managed in a disposable nix-shell environment, and pip install is not used. For a production-like startup, see [Quick Start](../README.md#quick-start) (Docker) in the README.

## Environment Variables

```bash
cp .env.example .env
# Set AZURE_DOCUMENT_INTELLIGENCE_*, AZURE_SEARCH_*, GEMINI_API_KEY
```

## Generate Sample PDFs

```bash
nix-shell -p python3Packages.reportlab --run "python3 src/generate_samples.py"
```

## Extract PDFs (billed by Azure)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ azure-ai-documentintelligence python-dotenv ])' \
  --run "python3 src/ingest/extract.py"
```

## Build the Search Index (billed by Azure)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ google-genai azure-search-documents python-dotenv ])' \
  --run "python3 src/search/index.py"
```

## Load SQLite Tables

```bash
nix-shell -p python3 --run "python3 src/search/sqlite_load.py"
```

## Run the API (Dev Mode)

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [
  google-genai azure-search-documents python-dotenv fastapi uvicorn langgraph
])' --run "uvicorn src.api.main:app --reload --port 8002"
```

## Run Tests

```bash
nix-shell -p 'python3.withPackages (ps: with ps; [ pytest pytest-mock fastapi ])' --run "pytest tests/"
```

## Lint / Type Check

```bash
# Backend
nix-shell -p python3 --run "python3 -m py_compile src/api/main.py src/generate/rag.py src/ingest/extract.py src/search/index.py src/search/sqlite_load.py"
# Frontend
cd src/web && npm ci && npm run build
```

> Document Intelligence and AI Search have no local emulator. Rebuilding the index (`src/ingest/extract.py`, `src/search/index.py`) uses the Azure free tiers (F0, Free) directly.
