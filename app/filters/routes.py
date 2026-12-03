"""Discovery page route owned by Member 3."""
from flask import render_template, request

from app.models import PUBLICATION_TYPES

from . import bp
from .services import filters_from_args, get_departments, get_stats, query_papers


@bp.get("/filter")
def filter_page():
    return render_template(
        "filter.html",
        papers=query_papers(**filters_from_args(request.args)),
        stats=get_stats(),
        departments=get_departments(),
        publication_types=PUBLICATION_TYPES,
        selected=request.args,
    )
