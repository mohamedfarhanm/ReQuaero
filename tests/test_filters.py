from datetime import date

from app.filters.services import filters_from_args, get_departments, get_stats, parse_date, query_papers
from tests.factories import make_author, make_paper


def seed():
    cs1 = make_author(name="Ada", department="Computer Science")
    cs2 = make_author(name="Alan", department="Computer Science")
    ee = make_author(name="Nikola", department="Electrical")
    make_paper(authors=[cs1, cs2], title="Neural Nets", doi="10.1000/nn", publication_date=date(2024, 6, 1),
               publication_type="Journal Article")
    make_paper(authors=[ee], title="Power Grids", publication_date=date(2023, 1, 15),
               publication_type="Conference Paper")
    make_paper(authors=[cs1, ee], title="Hybrid Systems", publication_date=date(2025, 3, 9),
               publication_type="Journal Article")


def titles(**kw):
    return [paper.title for paper in query_papers(**kw)]


def test_no_filters_newest_first(app):
    with app.app_context():
        seed()
        assert titles() == ["Hybrid Systems", "Neural Nets", "Power Grids"]


def test_department_filter_no_duplicates(app):
    with app.app_context():
        seed()
        assert titles(department="Computer Science") == ["Hybrid Systems", "Neural Nets"]
        assert titles(department="Electrical") == ["Hybrid Systems", "Power Grids"]


def test_date_range_inclusive(app):
    with app.app_context():
        seed()
        assert titles(date_from=date(2024, 6, 1)) == ["Hybrid Systems", "Neural Nets"]
        assert titles(date_to=date(2023, 1, 15)) == ["Power Grids"]
        assert titles(date_from=date(2024, 1, 1), date_to=date(2024, 12, 31)) == ["Neural Nets"]


def test_type_filter_and_combination(app):
    with app.app_context():
        seed()
        assert titles(publication_type="Conference Paper") == ["Power Grids"]
        assert titles(department="Computer Science", publication_type="Journal Article",
                      date_from=date(2025, 1, 1)) == ["Hybrid Systems"]
        assert titles(department="Electrical", publication_type="Book") == []


def test_search_title_doi_author(app):
    with app.app_context():
        seed()
        assert titles(search="neural") == ["Neural Nets"]
        assert titles(search="10.1000/NN") == ["Neural Nets"]
        assert titles(search="nikola") == ["Hybrid Systems", "Power Grids"]


def test_helpers(app):
    with app.app_context():
        seed()
        assert get_departments() == ["Computer Science", "Electrical"]
        assert get_stats() == {"papers": 3, "authors": 3, "departments": 2}
    assert parse_date("nonsense") is None and parse_date("") is None and parse_date(None) is None
    assert parse_date("2025-02-03") == date(2025, 2, 3)
    args = {"q": " x ", "department": "", "date_from": "bad", "type": "Book"}
    assert filters_from_args(args) == {"search": "x", "department": None, "date_from": None,
                                       "date_to": None, "publication_type": "Book"}


def test_page_filters_and_keeps_values(client, app):
    with app.app_context():
        seed()
    page = client.get("/filter?department=Electrical&type=Conference+Paper")
    assert page.status_code == 200 and b"Power Grids" in page.data and b"Neural Nets" not in page.data
    assert b'<option value="Electrical" selected>' in page.data


def test_page_empty_state_and_bad_date(client, app):
    with app.app_context():
        seed()
    assert b"No publications match your filters." in client.get("/filter?q=zzzz").data
    assert client.get("/filter?date_from=not-a-date").status_code == 200
