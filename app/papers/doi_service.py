"""OWNER: Member 2. Crossref metadata lookup.

Contract (Member 3 may import nothing from here; Unpaywall lives in reports/):
    fetch_doi_metadata(doi: str) -> dict | None
        keys: title, publication_date (date|None), venue, publication_type
"""
