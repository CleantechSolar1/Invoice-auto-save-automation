"""Test Vercel serverless WSGI HTTP handler."""

import json
from unittest.mock import MagicMock, patch

import pytest

from api.index import app


@pytest.mark.parametrize("path, query", [("/health", ""), ("/api", "_invoice_path=/api/health")])
def test_api_health_endpoint(path, query):
    """Verify /health endpoint returns HTTP 200 with JSON status."""
    environ = {
        "PATH_INFO": path,
        "REQUEST_METHOD": "GET",
        "QUERY_STRING": query,
    }
    status_captured = []
    headers_captured = []

    def start_response(status, headers):
        status_captured.append(status)
        headers_captured.append(headers)

    response = app(environ, start_response)
    body = b"".join(response).decode("utf-8")
    data = json.loads(body)

    assert status_captured[0] == "200 OK"
    assert data["status"] == "healthy"
    assert data["service"] == "Cleantech Invoice Automation"


@pytest.mark.parametrize("path, query", [
    ("/", ""),
    ("/status", ""),
    ("/api", "_invoice_path=/"),
    ("/api", "_invoice_path=/status&run=true"),
])
@patch("api.index.InvoiceAutomationService")
def test_browser_status_page_does_not_run_cycle(mock_service_class, path, query):
    start_response = MagicMock()
    response = app(
        {"PATH_INFO": path, "QUERY_STRING": query, "HTTP_ACCEPT": "text/html"},
        start_response,
    )

    status, headers = start_response.call_args.args
    assert status == "200 OK"
    assert dict(headers)["Content-Type"].startswith("text/html")
    assert b"Invoice service status" in b"".join(response)
    mock_service_class.assert_not_called()


@patch("api.index.InvoiceAutomationService")
@patch("api.index._service_status_snapshot", return_value={"worker_status": "SERVERLESS"})
def test_rewritten_status_api_returns_json(mock_snapshot, mock_service_class):
    start_response = MagicMock()
    response = app(
        {"PATH_INFO": "/api", "QUERY_STRING": "_invoice_path=/api/status", "HTTP_ACCEPT": "text/html"},
        start_response,
    )

    status, headers = start_response.call_args.args
    assert status == "200 OK"
    assert dict(headers)["Content-Type"].startswith("application/json")
    assert json.loads(b"".join(response)) == {"worker_status": "SERVERLESS"}
    mock_snapshot.assert_called_once_with()
    mock_service_class.assert_not_called()


@pytest.mark.parametrize("path, query", [
    ("/", "dry_run=true"),
    ("/api", "_invoice_path=/&dry_run=true&trigger=github_actions&format=json"),
    ("/api", "dry_run=true"),
])
@patch("api.index.InvoiceAutomationService")
def test_api_run_cycle_endpoint(mock_service_class, path, query):
    """Verify default endpoint triggers process_cycle and returns JSON."""
    mock_service_instance = MagicMock()
    mock_service_instance.process_cycle.return_value = {"SUCCESS": 1}
    mock_service_class.return_value = mock_service_instance

    environ = {
        "PATH_INFO": path,
        "REQUEST_METHOD": "GET",
        "QUERY_STRING": query,
    }
    status_captured = []
    headers_captured = []

    def start_response(status, headers):
        status_captured.append(status)
        headers_captured.append(headers)

    response = app(environ, start_response)
    body = b"".join(response).decode("utf-8")
    data = json.loads(body)

    assert status_captured[0] == "200 OK"
    assert data["status"] == "success"
    assert data["results"]["SUCCESS"] == 1
