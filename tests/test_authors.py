import pytest

from app.authors.services import DuplicateEmailError, ValidationError, create_author, update_author
from app.extensions import db
from app.models import Author
from tests.factories import make_author, make_paper

VALID = {
    "name": "Dr. Ada Lovelace",
    "department": "Computer Science",
    "position": "Professor",
    "email": "Ada@Example.edu",
    "research_areas": "Algorithms, AI",
    "biography": "",
}


def test_create_author_normalizes_email_and_empty_biography(app):
    with app.app_context():
        author = create_author(VALID)
        assert author.author_id is not None
        assert author.email == "ada@example.edu"
        assert author.biography is None


@pytest.mark.parametrize("missing", ["name", "department", "position", "email", "research_areas"])
def test_missing_required_field(app, missing):
    with app.app_context():
        with pytest.raises(ValidationError) as exc:
            create_author({**VALID, missing: "   "})
        assert missing in exc.value.errors


@pytest.mark.parametrize("bad", ["plain", "a@b", "a b@c.com", "@x.com"])
def test_invalid_email(app, bad):
    with app.app_context():
        with pytest.raises(ValidationError) as exc:
            create_author({**VALID, "email": bad})
        assert "email" in exc.value.errors


@pytest.mark.parametrize(("field", "limit"), [("name", 150), ("department", 150), ("position", 100), ("email", 255)])
def test_maximum_lengths(app, field, limit):
    with app.app_context():
        with pytest.raises(ValidationError) as exc:
            create_author({**VALID, field: "x" * (limit + 1)})
        assert field in exc.value.errors


def test_duplicate_email_case_insensitive(app):
    with app.app_context():
        create_author(VALID)
        with pytest.raises(DuplicateEmailError):
            create_author({**VALID, "email": "ADA@example.EDU"})


def test_edit_keeps_own_email_but_rejects_others(app):
    with app.app_context():
        author = make_author(email="a@x.edu")
        make_author(email="b@x.edu")
        update_author(author, {**VALID, "email": "a@x.edu", "name": "New Name"})
        assert db.session.get(Author, author.author_id).name == "New Name"
        with pytest.raises(DuplicateEmailError):
            update_author(author, {**VALID, "email": "b@x.edu"})


def test_new_author_page_post_redirects_to_filter(client, app):
    response = client.post("/authors/new", data=VALID)
    assert response.status_code == 302 and response.headers["Location"].endswith("/filter")
    with app.app_context():
        assert Author.query.count() == 1


def test_post_error_rerenders_with_values(client):
    response = client.post("/authors/new", data={**VALID, "email": "bad"})
    assert response.status_code == 200
    assert b"valid email" in response.data and b"Ada Lovelace" in response.data


def test_next_redirect_adds_author_id(client, app):
    response = client.post("/authors/new", data={**VALID, "next": "/papers/new"})
    with app.app_context():
        new_id = Author.query.one().author_id
    assert response.headers["Location"] == f"/papers/new?author_id={new_id}"


def test_unsafe_next_is_ignored(client):
    response = client.post("/authors/new", data={**VALID, "next": "https://evil.com"})
    assert response.headers["Location"].endswith("/filter")


def test_cancel_link_resumes_paper_draft(client):
    response = client.get("/authors/new?next=/papers/new")
    assert b'href="/papers/new?resume=1"' in response.data
    assert b'name="next" value="/papers/new"' in response.data


def test_profile_lists_papers_and_unknown_id_404(client, app):
    with app.app_context():
        author = make_author(name="Grace Hopper")
        make_paper(authors=[author], title="Compilers")
        author_id = author.author_id
    page = client.get(f"/authors/{author_id}")
    assert page.status_code == 200
    assert b"Grace Hopper" in page.data and b"Compilers" in page.data
    assert client.get("/authors/9999").status_code == 404


def test_edit_page_prefills_and_saves(client, app):
    with app.app_context():
        author_id = make_author(email="e@x.edu", name="Original Name").author_id
    page = client.get(f"/authors/{author_id}/edit")
    assert b'value="Original Name"' in page.data
    response = client.post(f"/authors/{author_id}/edit", data={**VALID, "email": "e@x.edu", "name": "Renamed"})
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(Author, author_id).name == "Renamed"
