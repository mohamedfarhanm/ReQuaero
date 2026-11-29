"""OWNER: Member 1 (Authors). Routes: /authors/new, /authors/<id>, /authors/<id>/edit"""
from flask import abort, render_template

from . import bp


@bp.route("/new", methods=["GET", "POST"])
def new_author():
    # TODO(Member 1): see docs/05_MEMBER1_AUTHORS.md
    return render_template("new_author.html")


@bp.get("/<int:author_id>")
def view_author(author_id):
    abort(501)  # TODO(Member 1)


@bp.route("/<int:author_id>/edit", methods=["GET", "POST"])
def edit_author(author_id):
    abort(501)  # TODO(Member 1)
