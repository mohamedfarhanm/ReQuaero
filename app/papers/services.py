"""Business logic for papers. No Flask request/response objects in here."""
from datetime import date

from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.extensions import db
from app.models import PUBLICATION_TYPES, Author, Paper, paper_authors
from app.utils import normalize_doi


class ValidationError(ValueError):
    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors.values()))


class DuplicateDOIError(ValidationError):
    pass


def find_paper_by_doi(doi):
    doi = normalize_doi(doi)
    return Paper.query.filter_by(doi=doi).first() if doi else None


def _prepare(data, author_ids, exclude_id=None):
    """Validate raw form strings. Returns (fields dict ready for Paper, ordered list[Author])."""
    errors, duplicate = {}, False
    title = (data.get("title") or "").strip()
    venue = (data.get("venue") or "").strip()
    ptype = (data.get("publication_type") or "").strip()
    abstract = (data.get("abstract") or "").strip() or None

    if not title:
        errors["title"] = "Title is required."
    elif len(title) > 500:
        errors["title"] = "Title must be at most 500 characters."
    if not venue:
        errors["venue"] = "Venue is required."
    elif len(venue) > 255:
        errors["venue"] = "Venue must be at most 255 characters."
    if ptype not in PUBLICATION_TYPES:
        errors["publication_type"] = "Choose a publication type."

    pub_date = None
    date_text = (data.get("publication_date") or "").strip()
    try:
        pub_date = date.fromisoformat(date_text)
        if pub_date.isoformat() != date_text:
            raise ValueError
    except ValueError:
        errors["publication_date"] = "Enter a valid publication date."

    doi = None
    raw_doi = (data.get("doi") or "").strip()
    if raw_doi:
        doi = normalize_doi(raw_doi)
        if not doi:
            errors["doi"] = "Enter a valid DOI such as 10.1038/s41586-020-2649-2."
        elif len(doi) > 255:
            errors["doi"] = "DOI must be at most 255 characters."
        else:
            existing = find_paper_by_doi(doi)
            if existing and existing.paper_id != exclude_id:
                errors["doi"] = "A paper with this DOI already exists."
                duplicate = True

    ids = {}
    for raw in author_ids or []:
        try:
            value = int(raw)
        except (TypeError, ValueError):
            errors["author_ids"] = "One of the selected authors does not exist."
            continue
        if 1 <= value <= 2**31 - 1:
            ids[value] = None
        else:
            errors["author_ids"] = "One of the selected authors does not exist."
    authors = []
    if "author_ids" not in errors:
        if not ids:
            errors["author_ids"] = "Select at least one author."
        else:
            found = {a.author_id: a for a in Author.query.filter(Author.author_id.in_(ids)).all()}
            if len(found) != len(ids):
                errors["author_ids"] = "One of the selected authors does not exist."
            else:
                authors = [found[author_id] for author_id in ids]

    if errors:
        raise (DuplicateDOIError if duplicate and len(errors) == 1 else ValidationError)(errors)
    fields = dict(title=title, doi=doi, publication_date=pub_date, venue=venue,
                  publication_type=ptype, abstract=abstract)
    return fields, authors


def _store_author_order(paper, authors):
    for position, author in enumerate(authors):
        db.session.execute(
            paper_authors.update()
            .where(and_(paper_authors.c.paper_id == paper.paper_id,
                        paper_authors.c.author_id == author.author_id))
            .values(author_order=position)
        )


def _commit_with_order(paper, authors):
    doi, paper_id = paper.doi, paper.paper_id
    try:
        db.session.flush()
        _store_author_order(paper, authors)
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        existing = find_paper_by_doi(doi)
        if existing and existing.paper_id != paper_id:
            raise DuplicateDOIError({"doi": "A paper with this DOI already exists."}) from exc
        raise
    except SQLAlchemyError:
        db.session.rollback()
        raise


def create_paper(data, author_ids):
    fields, authors = _prepare(data, author_ids)
    paper = Paper(**fields)
    paper.authors = authors
    db.session.add(paper)
    _commit_with_order(paper, authors)
    return paper


def update_paper(paper, data, author_ids):
    fields, authors = _prepare(data, author_ids, exclude_id=paper.paper_id)
    for key, value in fields.items():
        setattr(paper, key, value)
    paper.authors = authors
    _commit_with_order(paper, authors)
    return paper


def delete_paper(paper):
    try:
        db.session.delete(paper)
        db.session.commit()
    except SQLAlchemyError:
        db.session.rollback()
        raise
