import csv
import io
from datetime import date

import requests
import responses

from app.reports.services import download_pdf_bytes, find_open_access_pdf, is_allowed_url, PdfDownloadError
from tests.factories import make_author, make_paper

UNPAYWALL = "https://api.unpaywall.org/v2/10.1000/oa"
PDF_URL = "https://repo.example.org/paper.pdf"


def rows(resp):
    return list(csv.reader(io.StringIO(resp.get_data(as_text=True))))


def assert_flash(client, text):
    with client.session_transaction() as session:
        assert any(text in message for _category, message in session.get("_flashes", []))


def test_csv_headers_rows_and_filters(client, app):
    with app.app_context():
        cs = make_author(name="Ada", department="Computer Science")
        ee = make_author(name="Nikola", department="Electrical")
        make_paper(authors=[cs, ee], title="Both", publication_date=date(2025, 1, 2), doi="10.1000/b")
        make_paper(authors=[ee], title="Only EE", publication_date=date(2020, 1, 1),
                   publication_type="Conference Paper")
    resp = client.get("/reports/export")
    assert resp.mimetype == "text/csv" and "attachment" in resp.headers["Content-Disposition"]
    data = rows(resp)
    assert data[0] == ["Paper ID", "Title", "DOI", "Publication Date", "Venue", "Publication Type",
                       "Authors", "Departments"]
    assert len(data) == 3
    both = next(row for row in data if row[1] == "Both")
    assert both[6] == "Ada; Nikola" and both[7] == "Computer Science; Electrical"
    filtered = rows(client.get("/reports/export?type=Conference+Paper"))
    assert [row[1] for row in filtered[1:]] == ["Only EE"]


def test_csv_blocks_formula_injection(client, app):
    with app.app_context():
        make_paper(authors=[make_author()], title='=HYPERLINK("http://evil")')
    assert rows(client.get("/reports/export"))[1][1].startswith("'=")


@responses.activate
def test_find_pdf_best_location(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True,
                  "best_oa_location": {"url_for_pdf": PDF_URL}})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") == PDF_URL
    assert "email=" in responses.calls[0].request.url


@responses.activate
def test_find_pdf_falls_back_to_other_locations(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": None},
                  "oa_locations": [{"url_for_pdf": None}, {"url_for_pdf": PDF_URL}]})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") == PDF_URL


@responses.activate
def test_find_pdf_none_cases(app):
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": False})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
    responses.replace(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": None}})
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
    responses.replace(responses.GET, UNPAYWALL, body=requests.Timeout())
    with app.app_context():
        assert find_open_access_pdf("10.1000/oa") is None
        assert find_open_access_pdf("junk") is None


def test_url_guard():
    assert is_allowed_url("https://example.org/a.pdf")
    for bad in ["http://example.org/a.pdf", "https://localhost/a", "https://127.0.0.1/a",
                "https://10.0.0.5/a", "https://192.168.1.1/a", "ftp://x.org/a", "", None]:
        assert not is_allowed_url(bad)


def seed_paper(app, doi="10.1000/oa"):
    with app.app_context():
        paper = make_paper(authors=[make_author()], doi=doi)
        return paper.paper_id


@responses.activate
def test_download_returns_pdf(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
    responses.add(responses.GET, PDF_URL, body=b"%PDF-1.4 fake", content_type="application/pdf")
    resp = client.get(f"/papers/{pid}/download")
    assert resp.status_code == 200 and resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF") and "10.1000_oa.pdf" in resp.headers["Content-Disposition"]


@responses.activate
def test_download_not_oa_redirects_with_message(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": False})
    resp = client.get(f"/papers/{pid}/download")
    assert resp.status_code == 302
    assert_flash(client, "No freely accessible PDF found")


@responses.activate
def test_download_rejects_non_pdf_and_http_errors_and_timeouts(client, app):
    pid = seed_paper(app)
    responses.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
    responses.add(responses.GET, PDF_URL, body=b"<html>login wall</html>")
    assert client.get(f"/papers/{pid}/download").status_code == 302
    assert_flash(client, "No freely accessible PDF")
    responses.replace(responses.GET, PDF_URL, status=403)
    assert client.get(f"/papers/{pid}/download").status_code == 302
    assert_flash(client, "No freely accessible PDF")
    responses.replace(responses.GET, PDF_URL, body=requests.Timeout())
    assert client.get(f"/papers/{pid}/download").status_code == 302
    assert_flash(client, "No freely accessible PDF")


def test_download_too_large(client, app):
    pid = seed_paper(app)
    app.config["MAX_PDF_BYTES"] = 10
    with responses.RequestsMock() as mock:
        mock.add(responses.GET, UNPAYWALL, json={"is_oa": True, "best_oa_location": {"url_for_pdf": PDF_URL}})
        mock.add(responses.GET, PDF_URL, body=b"%PDF" + b"x" * 100)
        assert client.get(f"/papers/{pid}/download").status_code == 302
        assert_flash(client, "No freely accessible PDF")


def test_download_rejects_disallowed_redirect_before_request(app):
    with app.app_context(), responses.RequestsMock() as mock:
        mock.add(responses.GET, PDF_URL, status=302, headers={"Location": "https://127.0.0.1/private.pdf"})
        try:
            download_pdf_bytes(PDF_URL)
            assert False, "Expected a rejected redirect"
        except PdfDownloadError:
            assert len(mock.calls) == 1


def test_download_without_doi_and_missing_paper(client, app):
    pid = seed_paper(app, doi=None)
    assert client.get(f"/papers/{pid}/download").status_code == 302
    assert_flash(client, "no DOI")
    assert client.get("/papers/9999/download").status_code == 404
