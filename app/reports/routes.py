"""OWNER: Member 3. Routes: /reports/export (filtered CSV), /papers/<id>/download (OA PDF)"""
from flask import abort

from . import bp


@bp.get("/reports/export")
def export_csv():
    abort(501)  # TODO(Member 3): see docs/07_MEMBER3_DISCOVERY.md


@bp.get("/papers/<int:paper_id>/download")
def download_pdf(paper_id):
    abort(501)  # TODO(Member 3)
