"""OWNER: Member 2 (Papers). Routes: /papers/new, /papers/metadata, /papers/<id>, edit, delete"""
from flask import abort, jsonify, render_template, request

from app.models import PUBLICATION_TYPES

from . import bp
from .doi_service import fetch_doi_metadata


@bp.route("/new", methods=["GET", "POST"])
def new_paper():
    # TODO(Member 2): see docs/06_MEMBER2_PAPERS_DOI.md
    return render_template("new_paper.html", publication_types=PUBLICATION_TYPES)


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
    abort(501)  # TODO(Member 2)


@bp.route("/<int:paper_id>/edit", methods=["GET", "POST"])
def edit_paper(paper_id):
    abort(501)  # TODO(Member 2)


@bp.post("/<int:paper_id>/delete")
def delete_paper(paper_id):
    abort(501)  # TODO(Member 2)
