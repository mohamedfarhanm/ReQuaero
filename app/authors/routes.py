"""Routes for creating, viewing, and editing authors."""
from urllib.parse import urlencode

from flask import flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import Author
from app.utils import is_safe_next

from . import bp
from .services import FIELDS, ValidationError, create_author, update_author


def _with_params(path, **params):
    """Append query parameters to a path that may already have a query string."""
    return f"{path}{'&' if '?' in path else '?'}{urlencode(params)}"


@bp.route("/new", methods=["GET", "POST"])
def new_author():
    next_url = request.values.get("next", "")
    next_url = next_url if is_safe_next(next_url) else ""
    form, errors = {}, {}

    if request.method == "POST":
        form = {field: request.form.get(field, "") for field in FIELDS}
        try:
            author = create_author(request.form)
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash(f"Author '{author.name}' saved.", "success")
            if next_url:
                return redirect(_with_params(next_url, author_id=author.author_id))
            return redirect(url_for("filters.filter_page"))

    cancel_url = _with_params(next_url, resume=1) if next_url else url_for("filters.filter_page")
    return render_template(
        "new_author.html", form=form, errors=errors,
        next_url=next_url, cancel_url=cancel_url,
    )


@bp.get("/<int:author_id>")
def view_author(author_id):
    author = db.get_or_404(Author, author_id)
    return render_template("author_view.html", author=author)


@bp.route("/<int:author_id>/edit", methods=["GET", "POST"])
def edit_author(author_id):
    author = db.get_or_404(Author, author_id)
    form = {field: getattr(author, field) or "" for field in FIELDS}
    errors = {}

    if request.method == "POST":
        form = {field: request.form.get(field, "") for field in FIELDS}
        try:
            update_author(author, request.form)
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Author updated.", "success")
            return redirect(url_for("authors.view_author", author_id=author.author_id))

    return render_template(
        "author_edit.html", author=author, form=form, errors=errors,
        next_url="", cancel_url=url_for("authors.view_author", author_id=author.author_id),
    )
