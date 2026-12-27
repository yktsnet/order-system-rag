"""Shared pytest settings.

src/generate/rag.py and src/ingest/extract.py require environment variables (such as
AZURE_SEARCH_SERVICE_ENDPOINT) at module load, so this sets dummy values before the tests run.
It also adds the project root to sys.path so that tests/ can import src/.
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("AZURE_SEARCH_SERVICE_ENDPOINT", "https://dummy.search.windows.net")
os.environ.setdefault("AZURE_SEARCH_ADMIN_KEY", "dummy-search-admin-key")
os.environ.setdefault("GEMINI_API_KEY", "dummy-gemini-api-key")
os.environ.setdefault("AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT", "https://dummy.cognitiveservices.azure.com/")
os.environ.setdefault("AZURE_DOCUMENT_INTELLIGENCE_KEY", "dummy-document-intelligence-key")
