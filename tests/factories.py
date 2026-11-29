"""Shared helpers for building test data. Import in any test: from tests.factories import make_author, make_paper"""
from datetime import date
from itertools import count

from app.extensions import db
from app.models import Author, Paper

_n = count(1)


def make_author(**kw):
    i = next(_n)
    data = dict(name=f"Author {i}", department="Computer Science", position="Professor",
                email=f"author{i}@example.edu", research_areas="AI, ML", biography=None)
    data.update(kw)
    a = Author(**data)
    db.session.add(a)
    db.session.commit()
    return a


def make_paper(authors=None, **kw):
    i = next(_n)
    data = dict(title=f"Paper {i}", doi=None, publication_date=date(2025, 1, 1),
                venue="Test Journal", publication_type="Journal Article")
    data.update(kw)
    p = Paper(**data)
    p.authors = authors or []
    db.session.add(p)
    db.session.commit()
    return p
