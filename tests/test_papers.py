from datetime import date

import pytest
import responses
from sqlalchemy.exc import SQLAlchemyError

from app.models import Paper
from app.papers import services
from app.papers.services import (DuplicateDOIError, ValidationError, create_paper,
                                 delete_paper, update_paper)
from tests.factories import make_author, make_paper

DATA = {"title": "Deep Things", "doi": "", "publication_date": "2025-02-03", "venue": "Nature",
        "publication_type": "Journal Article", "abstract": ""}


def test_create_with_several_authors_keeps_order(app):
    with app.app_context():
        a, b, c = make_author(name="A"), make_author(name="B"), make_author(name="C")
        paper = create_paper(DATA, [c.author_id, a.author_id, c.author_id, b.author_id])
        assert [x.name for x in paper.authors] == ["C", "A", "B"]
        assert paper.publication_date == date(2025, 2, 3)


@pytest.mark.parametrize("field", ["title", "venue", "publication_type", "publication_date"])
def test_missing_required(app, field):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError) as exc:
            create_paper({**DATA, field: ""}, [a.author_id])
        assert field in exc.value.errors


def test_bad_type_and_no_authors(app):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError):
            create_paper({**DATA, "publication_type": "Blog"}, [a.author_id])
        with pytest.raises(ValidationError) as exc:
            create_paper(DATA, [])
        assert "author_ids" in exc.value.errors
        with pytest.raises(ValidationError):
            create_paper(DATA, [9999])


def test_doi_normalized_and_duplicate_rejected(app):
    with app.app_context():
        a = make_author()
        p = create_paper({**DATA, "doi": "https://doi.org/10.1000/ABC"}, [a.author_id])
        assert p.doi == "10.1000/abc"
        with pytest.raises(DuplicateDOIError):
            create_paper({**DATA, "doi": "10.1000/abc"}, [a.author_id])
        assert Paper.query.count() == 1               # nothing half-saved


def test_invalid_doi_rejected(app):
    with app.app_context():
        a = make_author()
        with pytest.raises(ValidationError) as exc:
            create_paper({**DATA, "doi": "hello"}, [a.author_id])
        assert "doi" in exc.value.errors


def test_update_and_delete(app):
    with app.app_context():
        a, b = make_author(), make_author()
        p = make_paper(authors=[a], doi="10.1000/x")
        update_paper(p, {**DATA, "title": "New", "doi": "10.1000/x"}, [b.author_id, a.author_id])
        assert p.title == "New" and [x.author_id for x in p.authors] == [b.author_id, a.author_id]
        delete_paper(p)
        assert Paper.query.count() == 0 and len(a.papers) == 0


def form(author_ids, **over):
    return {**DATA, "author_ids": author_ids, "action": "save", **over}


def test_new_paper_page_save_redirects_to_detail(client, app):
    with app.app_context():
        aid = make_author().author_id
    r = client.post("/papers/new", data=form([str(aid)]))
    assert r.status_code == 302 and "/papers/" in r.headers["Location"]


def test_new_paper_error_keeps_values(client, app):
    with app.app_context():
        aid = make_author().author_id
    r = client.post("/papers/new", data=form([str(aid)], title=""))
    assert r.status_code == 200 and b"Title is required" in r.data and b"Nature" in r.data


@responses.activate
def test_fetch_action_prefills_without_saving(client, app):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc",
                  json={"message": {"title": ["Fetched Title"], "container-title": ["Science"],
                                    "type": "journal-article", "issued": {"date-parts": [[2021, 7, 1]]}}})
    r = client.post("/papers/new", data={"doi": "10.1000/abc", "action": "fetch"})
    assert b"Fetched Title" in r.data and b"2021-07-01" in r.data
    with app.app_context():
        assert Paper.query.count() == 0


@responses.activate
def test_fetch_failure_shows_message(client):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc", status=404)
    r = client.post("/papers/new", data={"doi": "10.1000/abc", "action": "fetch"})
    assert b"enter them manually" in r.data


def test_new_author_round_trip_keeps_draft_and_selects_author(client, app):
    with app.app_context():
        existing = make_author().author_id
    r = client.post("/papers/new", data={**DATA, "title": "Half typed", "author_ids": [str(existing)],
                                         "action": "new_author"})
    assert r.headers["Location"] == "/authors/new?next=/papers/new"
    with app.app_context():
        new_id = make_author(name="Brand New").author_id
    page = client.get(f"/papers/new?author_id={new_id}")
    assert b"Half typed" in page.data
    assert page.data.count(b"selected") >= 3            # existing + new author + type option


def test_plain_visit_clears_stale_draft(client):
    client.post("/papers/new", data={**DATA, "title": "Stale", "action": "new_author"})
    assert b"Stale" not in client.get("/papers/new").data


def test_detail_edit_delete_pages(client, app):
    with app.app_context():
        a = make_author(name="Zed")
        pid = make_paper(authors=[a], title="Shown", doi="10.1000/zz").paper_id
    page = client.get(f"/papers/{pid}")
    assert b"Shown" in page.data and b"Zed" in page.data and b"/download" in page.data
    assert client.get(f"/papers/{pid}/edit").status_code == 200
    assert client.post(f"/papers/{pid}/delete").status_code == 302
    assert client.get(f"/papers/{pid}").status_code == 404



def test_author_order_failure_rolls_back_paper(app, monkeypatch):
    def fail(*args):
        raise SQLAlchemyError("failed to update author order")

    with app.app_context():
        author_id = make_author().author_id
        with monkeypatch.context() as patch:
            patch.setattr(services, "_store_author_order", fail)
            with pytest.raises(SQLAlchemyError):
                create_paper(DATA, [author_id])
        assert Paper.query.count() == 0
        assert create_paper(DATA, [author_id]).authors[0].author_id == author_id


def test_edit_form_preserves_author_order(client, app):
    with app.app_context():
        first = make_author(name="Alpha").author_id
        second = make_author(name="Zulu").author_id
        paper_id = create_paper(DATA, [second, first]).paper_id
    url = f"/papers/{paper_id}/edit"
    page = client.get(url).get_data(as_text=True)
    assert page.index(f'<option value="{second}" selected') < page.index(f'<option value="{first}" selected')
    assert client.post(url, data=form([str(first), str(second)])).status_code == 302
    with app.app_context():
        paper = Paper.query.filter_by(paper_id=paper_id).one()
        assert [a.author_id for a in paper.authors] == [first, second]


def test_cancel_author_creation_resumes_draft(client):
    client.post("/papers/new", data={**DATA, "title": "Keep draft", "action": "new_author"})
    assert b"Keep draft" in client.get("/papers/new?resume=1").data


@responses.activate
def test_metadata_endpoint(client):
    responses.add(responses.GET, "https://api.crossref.org/works/10.1000/abc",
                  json={"message": {"title": ["A Title"], "container-title": ["Nature"],
                                    "type": "journal-article", "issued": {"date-parts": [[2024, 5, 17]]}}})
    response = client.post("/papers/metadata", data={"doi": "10.1000/abc"})
    assert response.get_json() == {
        "ok": True,
        "title": "A Title",
        "venue": "Nature",
        "publication_type": "Journal Article",
        "publication_date": "2024-05-17",
    }
    assert client.post("/papers/metadata", data={"doi": "bad"}).status_code == 404
