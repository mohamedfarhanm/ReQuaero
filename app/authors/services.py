"""Business logic for author validation and persistence."""
import re

from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Author

FIELDS = ["name", "department", "position", "email", "research_areas", "biography"]
REQUIRED = ["name", "department", "position", "email", "research_areas"]
MAX_LEN = {"name": 150, "department": 150, "position": 100, "email": 255}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ValidationError(ValueError):
    """Validation failure with messages keyed by form field name."""

    def __init__(self, errors):
        self.errors = errors
        super().__init__("; ".join(errors.values()))


class DuplicateEmailError(ValidationError):
    """An email address is already associated with another author."""


def clean_author_data(raw):
    """Trim all submitted fields and normalize email casing."""
    data = {field: (raw.get(field) or "").strip() for field in FIELDS}
    data["email"] = data["email"].lower()
    return data


def validate_author(data, exclude_id=None):
    """Raise a field validation error when cleaned author data is invalid."""
    errors = {}
    for field in REQUIRED:
        if not data.get(field):
            errors[field] = f"{field.replace('_', ' ').capitalize()} is required."

    for field, limit in MAX_LEN.items():
        if field not in errors and len(data.get(field, "")) > limit:
            errors[field] = f"{field.capitalize()} must be at most {limit} characters."

    if "email" not in errors and not EMAIL_RE.fullmatch(data["email"]):
        errors["email"] = "Enter a valid email address."

    duplicate = False
    if "email" not in errors:
        query = Author.query.filter_by(email=data["email"])
        if exclude_id is not None:
            query = query.filter(Author.author_id != exclude_id)
        if query.first():
            errors["email"] = "An author with this email already exists."
            duplicate = True

    if errors:
        error_type = DuplicateEmailError if duplicate and len(errors) == 1 else ValidationError
        raise error_type(errors)


def _save_or_raise_duplicate(author):
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        raise DuplicateEmailError({"email": "An author with this email already exists."}) from exc
    return author


def create_author(raw):
    data = clean_author_data(raw)
    validate_author(data)
    data["biography"] = data["biography"] or None
    author = Author(**data)
    db.session.add(author)
    return _save_or_raise_duplicate(author)


def update_author(author, raw):
    data = clean_author_data(raw)
    validate_author(data, exclude_id=author.author_id)
    data["biography"] = data["biography"] or None
    for field, value in data.items():
        setattr(author, field, value)
    return _save_or_raise_duplicate(author)
