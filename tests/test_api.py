"""Integration tests of the FastAPI endpoints in src/api/main.py.

src.generate.rag.ask makes real external API calls to Azure/Gemini, so
src.api.main.ask (the reference bound to the module by `from src.generate.rag import ask`) is
mocked, and the response format, validation and branches of the endpoints are verified
through TestClient. The actual routing, search and generation logic of LangGraph is out of scope (see Issue 22).
"""

import os

os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.generate.rag import RagResponse, SearchResult

client = TestClient(app)


def _make_response(route: str = "rag") -> RagResponse:
    return RagResponse(
        answer="dummy answer",
        search_results=[
            SearchResult(
                source_file="invoice_001.pdf",
                doc_type="invoice",
                vendor_name="Acme Corp",
                invoice_id="INV-001",
                invoice_total=1000.0,
                full_text="dummy text",
                score=0.9,
            )
        ],
        query_embedding_dim=3072,
        generation_model="gemini-test",
        refused=False,
        route=route,
        route_reason="test reason",
        sql_query=None,
        sql_rows=[],
    )


# ─── POST /rag ────────────────────────────────────────────────────────────────

# Guarantee: POST /rag returns, based on the return value of ask(), JSON that contains answer/refused/generation_model/query_embedding_dim/route/route_reason/sql_query/sql_rows/search_results.
# Guarantee: Each element of search_results in the POST /rag response has only source_file/doc_type/vendor_name/invoice_id/invoice_total/score and does not contain full_text.
def test_rag_query_returns_expected_schema(mocker):
    mocker.patch("src.api.main.ask", return_value=_make_response())

    response = client.post("/rag", json={"question": "請求書の件数は？"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "dummy answer"
    assert body["refused"] is False
    assert body["generation_model"] == "gemini-test"
    assert body["query_embedding_dim"] == 3072
    assert body["route"] == "rag"
    assert body["route_reason"] == "test reason"
    assert body["sql_query"] is None
    assert body["sql_rows"] == []
    assert body["search_results"] == [
        {
            "source_file": "invoice_001.pdf",
            "doc_type": "invoice",
            "vendor_name": "Acme Corp",
            "invoice_id": "INV-001",
            "invoice_total": 1000.0,
            "score": 0.9,
        }
    ]


# Guarantee: POST /rag passes force_route in the request body ("sql" / "rag" / null when omitted) as is to the force_route argument of ask().
@pytest.mark.parametrize("force_route", ["sql", "rag", None])
def test_rag_query_forwards_force_route(mocker, force_route):
    mock_ask = mocker.patch("src.api.main.ask", return_value=_make_response(route=force_route or "rag"))

    payload = {"question": "質問"}
    if force_route is not None:
        payload["force_route"] = force_route

    response = client.post("/rag", json=payload)

    assert response.status_code == 200
    mock_ask.assert_called_once_with("質問", force_route=force_route)


# Guarantee: POST /rag returns 422 without calling ask() if the request body has no question.
def test_rag_query_missing_question_returns_422(mocker):
    mock_ask = mocker.patch("src.api.main.ask")

    response = client.post("/rag", json={})

    assert response.status_code == 422
    mock_ask.assert_not_called()


# Guarantee: POST /rag returns 422 without calling ask() if force_route in the request body is a value other than "sql", "rag", or null.
def test_rag_query_invalid_force_route_returns_422(mocker):
    mock_ask = mocker.patch("src.api.main.ask")

    response = client.post("/rag", json={"question": "質問", "force_route": "invalid"})

    assert response.status_code == 422
    mock_ask.assert_not_called()


# ─── GET /files ───────────────────────────────────────────────────────────────

# Guarantee: GET /files returns 200 with an array holding one metadata entry for each extracted JSON file under src/ingest/extracted/ (currently 30).
# Guarantee: Each element of the GET /files response contains at least source_file/doc_type/vendor_name/invoice_id/invoice_total/invoice_date.
def test_list_files_returns_all_extracted_documents():
    response = client.get("/files")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == 30
    expected_keys = {"source_file", "doc_type", "vendor_name", "invoice_id", "invoice_total", "invoice_date"}
    assert all(expected_keys <= item.keys() for item in body)


# Guarantee: The GET /files response array is returned in ascending order of the extracted JSON file names.
def test_list_files_returns_documents_in_filename_order():
    response = client.get("/files")

    assert response.status_code == 200
    source_files = [item["source_file"] for item in response.json()]
    # Returned in the sort order of the file names of the extracted JSON (same stem as source_file)
    assert source_files == sorted(source_files)


# ─── GET /files/{filename} ────────────────────────────────────────────────────

# Guarantee: GET /files/{filename} returns the corresponding extracted JSON as is when passed the name of an existing file.
def test_get_file_existing_returns_json():
    response = client.get("/files/delivery_01.json")

    assert response.status_code == 200
    assert response.json()["source_file"] == "delivery_01.pdf"


# Guarantee: GET /files/{filename} returns 404 when passed the name of a file that does not exist.
def test_get_file_not_found_returns_404():
    response = client.get("/files/does_not_exist.json")

    assert response.status_code == 404


# Guarantee: GET /files/{filename} returns 400 when passed a file name that points outside EXTRACTED_DIR (for example %2e%2e).
def test_get_file_path_traversal_returns_400():
    response = client.get("/files/%2e%2e")

    assert response.status_code == 400


# ─── GET /pdf/{filename} ──────────────────────────────────────────────────────

# Guarantee: GET /pdf/{filename} returns 200 with content-type application/pdf when passed the name of an existing PDF file.
def test_get_pdf_existing_returns_pdf():
    response = client.get("/pdf/delivery_01.pdf")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"


# Guarantee: GET /pdf/{filename} returns 404 when passed the name of a PDF file that does not exist.
def test_get_pdf_not_found_returns_404():
    response = client.get("/pdf/does_not_exist.pdf")

    assert response.status_code == 404


# Guarantee: GET /pdf/{filename} returns 400 when passed an extension other than .pdf.
def test_get_pdf_non_pdf_extension_returns_400():
    response = client.get("/pdf/delivery_01.json")

    assert response.status_code == 400


# ─── GET /health ──────────────────────────────────────────────────────────────

# Guarantee: GET /health returns 200 with {"status": "ok"}.
def test_health_returns_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ─── CORS ─────────────────────────────────────────────────────────────────────

# Guarantee: A request from an origin listed in the CORS_ORIGINS environment variable gets that origin reflected in the access-control-allow-origin header.
def test_cors_allows_configured_origin():
    # CORS_ORIGINS (set to http://localhost:5173 at the top of this file) is reflected in the response header
    origin = "http://localhost:5173"
    response = client.get("/health", headers={"Origin": origin})

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
