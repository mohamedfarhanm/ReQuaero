"""OWNER: Member 3 (Discovery). Route: /filter (homepage)"""
from flask import render_template

from app.models import PUBLICATION_TYPES, Paper

from . import bp


@bp.get("/filter")
def filter_page():
    # TODO(Member 3): apply faculty/date/type/search filters in a SQLAlchemy query (see services.py)
    papers = Paper.query.order_by(Paper.publication_date.desc()).all()
    return render_template("filter.html", papers=papers, publication_types=PUBLICATION_TYPES)
