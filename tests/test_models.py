from datetime import date

from app.extensions import db
from app.models import Author, Paper


def test_many_to_many_authors_and_papers(app):
    with app.app_context():
        a1 = Author(name="A", department="CS", position="Prof", email="a@x.edu", research_areas="AI")
        a2 = Author(name="B", department="EE", position="Asst", email="b@x.edu", research_areas="VLSI")
        p = Paper(title="T", doi="10.1/abc", publication_date=date(2025, 1, 1),
                  venue="V", publication_type="Journal Article", authors=[a1, a2])
        db.session.add(p)
        db.session.commit()
        assert [a.name for a in p.authors] == ["A", "B"]
        assert a1.papers[0].title == "T"
