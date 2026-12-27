"""Shared pytest settings.

src/generate/rag.py and src/ingest/extract.py require environment variables
(AZURE_SEARCH_SERVICE_ENDPOINT etc.) at module load, so dummy values are set before the tests run.
The project root is also added to sys.path so that src/ can be imported from tests/.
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
