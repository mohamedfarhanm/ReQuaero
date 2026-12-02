"""Paper search and filtering shared by the filter page and CSV export."""
from datetime import date

from app.extensions import db
from app.models import Author, Paper


def parse_date(value):
    """Parse an ISO date; invalid or empty input is ignored."""
    try:
        return date.fromisoformat((value or "").strip())
    except (TypeError, ValueError):
        return None


def filters_from_args(args):
    """Convert query-string values to query_papers keyword arguments."""
    return {
        "search": (args.get("q") or "").strip() or None,
        "department": (args.get("department") or "").strip() or None,
        "date_from": parse_date(args.get("date_from")),
        "date_to": parse_date(args.get("date_to")),
        "publication_type": (args.get("type") or "").strip() or None,
    }


def query_papers(search=None, department=None, date_from=None, date_to=None, publication_type=None):
    """Apply all supplied filters with AND and return newest papers first."""
    query = Paper.query
    if department:
        query = query.filter(Paper.authors.any(Author.department == department))
    if date_from:
        query = query.filter(Paper.publication_date >= date_from)
    if date_to:
        query = query.filter(Paper.publication_date <= date_to)
    if publication_type:
        query = query.filter(Paper.publication_type == publication_type)
    if search:
        like = f"%{search}%"
        query = query.filter(db.or_(
            Paper.title.ilike(like), Paper.doi.ilike(like), Paper.authors.any(Author.name.ilike(like))
        ))
    return query.order_by(Paper.publication_date.desc(), Paper.paper_id.desc()).all()


def get_departments():
    rows = db.session.query(Author.department).distinct().order_by(Author.department).all()
    return [row[0] for row in rows]


def get_stats():
    return {
        "papers": Paper.query.count(),
        "authors": Author.query.count(),
        "departments": len(get_departments()),
    }
