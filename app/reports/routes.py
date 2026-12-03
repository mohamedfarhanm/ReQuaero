"""Filtered CSV and open-access PDF routes owned by Member 3."""
import csv
import io
import re

from flask import Response, flash, redirect, request, url_for

from app.extensions import db
from app.filters.services import filters_from_args, query_papers
from app.models import Paper

from . import bp
from .services import PdfDownloadError, download_pdf_bytes, find_open_access_pdf

CSV_HEADERS = [
    "Paper ID", "Title", "DOI", "Publication Date", "Venue", "Publication Type", "Authors", "Departments",
]


def _safe_cell(value):
    """Prefix spreadsheet formula cells so CSV values are treated as text."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


@bp.get("/reports/export")
def export_csv():
    papers = query_papers(**filters_from_args(request.args))
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(CSV_HEADERS)
    for paper in papers:
        writer.writerow(_safe_cell(value) for value in (
            paper.paper_id, paper.title, paper.doi or "", paper.publication_date.isoformat(), paper.venue,
            paper.publication_type, "; ".join(author.name for author in paper.authors),
            "; ".join(sorted({author.department for author in paper.authors})),
        ))
    return Response(
        buffer.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=requaero_papers.csv"},
    )


@bp.get("/papers/<int:paper_id>/download")
def download_pdf(paper_id):
    paper = db.get_or_404(Paper, paper_id)
    back = redirect(url_for("papers.view_paper", paper_id=paper.paper_id))
    if not paper.doi:
        flash("This paper has no DOI, so no PDF can be looked up.", "error")
        return back
    url = find_open_access_pdf(paper.doi)
    if not url:
        flash("No freely accessible PDF found. Use the DOI link to view the publication.", "error")
        return back
    try:
        data = download_pdf_bytes(url)
    except PdfDownloadError:
        flash("No freely accessible PDF found. Use the DOI link to view the publication.", "error")
        return back
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", paper.doi) + ".pdf"
    return Response(
        data, mimetype="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
