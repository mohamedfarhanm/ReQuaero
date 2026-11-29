"""Fails if anyone renames or removes an agreed endpoint (see docs/04_SHARED_CONTRACTS.md)."""
import pytest

CONTRACT = [
    ("index", "/", "GET"), ("health", "/health", "GET"),
    ("filters.filter_page", "/filter", "GET"),
    ("authors.new_author", "/authors/new", "POST"),
    ("authors.view_author", "/authors/1", "GET"),
    ("authors.edit_author", "/authors/1/edit", "POST"),
    ("papers.new_paper", "/papers/new", "POST"),
    ("papers.fetch_metadata", "/papers/metadata", "POST"),
    ("papers.view_paper", "/papers/1", "GET"),
    ("papers.edit_paper", "/papers/1/edit", "POST"),
    ("papers.delete_paper", "/papers/1/delete", "POST"),
    ("reports.export_csv", "/reports/export", "GET"),
    ("reports.download_pdf", "/papers/1/download", "GET"),
]


@pytest.mark.parametrize("endpoint,path,method", CONTRACT)
def test_endpoint_exists(app, endpoint, path, method):
    adapter = app.url_map.bind("localhost")
    name, _ = adapter.match(path, method=method)
    assert name == endpoint
