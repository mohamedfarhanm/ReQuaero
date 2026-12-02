from datetime import date

import pytest
import requests
import responses

from app.papers.doi_service import fetch_doi_metadata

URL = "https://api.crossref.org/works/10.1000/abc"


def body(**message):
    base = {"title": ["A Title"], "container-title": ["Nature"], "type": "journal-article",
            "issued": {"date-parts": [[2024, 5, 17]]}}
    base.update(message)
    return {"message": base}


@responses.activate
def test_success_mapping(app):
    responses.add(responses.GET, URL, json=body())
    with app.app_context():
        meta = fetch_doi_metadata("https://doi.org/10.1000/ABC")     # normalized before the call
    assert meta["title"] == "A Title" and meta["venue"] == "Nature"
    assert meta["publication_type"] == "Journal Article"
    assert meta["publication_date"].isoformat() == "2024-05-17"


@responses.activate
def test_missing_month_and_day_default_to_first(app):
    responses.add(responses.GET, URL, json=body(issued={"date-parts": [[2023]]}))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_date"].isoformat() == "2023-01-01"


@responses.activate
def test_prefers_print_date(app):
    responses.add(responses.GET, URL, json=body(**{"published-print": {"date-parts": [[2022, 3]]}}))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_date"].isoformat() == "2022-03-01"


@responses.activate
@pytest.mark.parametrize("crossref,ours", [("proceedings-article", "Conference Paper"),
                                           ("book-chapter", "Book Chapter"), ("book", "Book"),
                                           ("posted-content", "Other")])
def test_type_mapping(app, crossref, ours):
    responses.add(responses.GET, URL, json=body(type=crossref))
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc")["publication_type"] == ours


@responses.activate
def test_not_found_returns_none(app):
    responses.add(responses.GET, URL, status=404)
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_timeout_returns_none(app):
    responses.add(responses.GET, URL, body=requests.Timeout())
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_bad_json_returns_none(app):
    responses.add(responses.GET, URL, body="<html>not json</html>")
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_invalid_doi_makes_no_http_call(app):
    with app.app_context():
        assert fetch_doi_metadata("not a doi") is None
    assert len(responses.calls) == 0



@pytest.mark.parametrize("payload", [[], {"message": None}, {"message": []}])
@responses.activate
def test_unexpected_payload_returns_none(app, payload):
    responses.add(responses.GET, URL, json=payload)
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") is None


@responses.activate
def test_malformed_fields_allow_date_fallback(app):
    payload = body(title=42, type=[], **{"published-print": {"date-parts": [2025]}})
    responses.add(responses.GET, URL, json=payload)
    with app.app_context():
        assert fetch_doi_metadata("10.1000/abc") == {
            "title": "",
            "venue": "Nature",
            "publication_type": "Other",
            "publication_date": date(2024, 5, 17),
        }


@responses.activate
def test_metadata_endpoint(client):
    responses.add(responses.GET, URL, json=body())
    response = client.post("/papers/metadata", data={"doi": "10.1000/abc"})
    assert response.get_json() == {
        "ok": True,
        "title": "A Title",
        "venue": "Nature",
        "publication_type": "Journal Article",
        "publication_date": "2024-05-17",
    }
    assert client.post("/papers/metadata", data={"doi": "bad"}).status_code == 404
