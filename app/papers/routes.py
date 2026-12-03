"""OWNER: Member 2 (Papers). Routes: /papers/new, /papers/metadata, /papers/<id>, edit, delete"""
from flask import flash, jsonify, redirect, render_template, request, session, url_for

from app.extensions import db
from app.models import PUBLICATION_TYPES, Author, Paper

from . import bp
from .doi_service import fetch_doi_metadata
from . import services
from .services import ValidationError, create_paper, update_paper

DRAFT_KEY = "paper_draft"
FIELDS = ["title", "doi", "publication_date", "venue", "publication_type", "abstract"]


def _empty_values():
    return {**{f: "" for f in FIELDS}, "author_ids": []}


def _values_from_form(form):
    values = {f: form.get(f, "") for f in FIELDS}
    values["author_ids"] = form.getlist("author_ids")
    return values


def _values_from_paper(paper):
    return {
        "title": paper.title, "doi": paper.doi or "",
        "publication_date": paper.publication_date.isoformat(), "venue": paper.venue,
        "publication_type": paper.publication_type, "abstract": paper.abstract or "",
        "author_ids": [str(a.author_id) for a in paper.authors],
    }


def _render_form(template, values, errors, **extra):
    authors = Author.query.order_by(Author.name, Author.author_id).all()
    positions = {author_id: index for index, author_id in enumerate(values["author_ids"])}
    authors.sort(key=lambda author: positions.get(str(author.author_id), len(positions)))
    return render_template(template, values=values, errors=errors, authors=authors,
                           publication_types=PUBLICATION_TYPES, **extra)


@bp.route("/new", methods=["GET", "POST"])
def new_paper():
    errors = {}
    if request.method == "POST":
        values = _values_from_form(request.form)
        action = request.form.get("action", "save")

        if action == "new_author":      # keep what was typed, go create the author, come back
            session[DRAFT_KEY] = values
            return redirect(url_for("authors.new_author", next=url_for("papers.new_paper")))

        if action == "fetch":           # prefill from Crossref, do NOT save
            meta = fetch_doi_metadata(values["doi"])
            if meta:
                values["title"] = meta["title"] or values["title"]
                values["venue"] = meta["venue"] or values["venue"]
                values["publication_type"] = meta["publication_type"]
                if meta["publication_date"]:
                    values["publication_date"] = meta["publication_date"].isoformat()
                flash("Details fetched. Please review them before saving.", "success")
            else:
                flash("Could not fetch details for that DOI. Please enter them manually.", "error")
            return _render_form("new_paper.html", values, errors)

        try:
            paper = create_paper(values, values["author_ids"])
        except ValidationError as exc:
            errors = exc.errors
        else:
            session.pop(DRAFT_KEY, None)
            flash("Paper saved.", "success")
            return redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
        return _render_form("new_paper.html", values, errors)

    # GET: only reuse the draft when coming back from the author page
    if "author_id" in request.args or "resume" in request.args:
        values = {**_empty_values(), **(session.get(DRAFT_KEY) or {})}
        new_id = request.args.get("author_id", "")
        if new_id.isascii() and new_id.isdecimal() and new_id not in values["author_ids"]:
            values["author_ids"] = [*values["author_ids"], new_id]
    else:
        session.pop(DRAFT_KEY, None)
        values = _empty_values()
    return _render_form("new_paper.html", values, errors)


@bp.post("/metadata")
def fetch_metadata():
    meta = fetch_doi_metadata(request.form.get("doi", ""))
    if not meta:
        return jsonify(ok=False, message="Could not fetch details for that DOI."), 404
    pub_date = meta["publication_date"]
    return jsonify(ok=True, title=meta["title"], venue=meta["venue"],
                   publication_type=meta["publication_type"],
                   publication_date=pub_date.isoformat() if pub_date else "")


@bp.get("/<int:paper_id>")
def view_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    return render_template("paper_view.html", paper=paper)


@bp.route("/<int:paper_id>/edit", methods=["GET", "POST"])
def edit_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    errors, values = {}, _values_from_paper(paper)
    if request.method == "POST":
        values = _values_from_form(request.form)
        try:
            update_paper(paper, values, values["author_ids"])
        except ValidationError as exc:
            errors = exc.errors
        else:
            flash("Paper updated.", "success")
            return redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
    return _render_form("paper_edit.html", values, errors, paper=paper)


@bp.post("/<int:paper_id>/delete")
def delete_paper(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    services.delete_paper(paper)
    flash("Paper deleted.", "success")
    return redirect(url_for("filters.filter_page"))
