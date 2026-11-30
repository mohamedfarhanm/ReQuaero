"""Fill the LOCAL database with sample authors and papers (handy for development and the demo).

Usage:   python scripts/seed_demo.py          (adds data only if the database is empty)
         python scripts/seed_demo.py --reset  (deletes everything first)
Works with only the foundation merged: it uses the models directly.
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv()

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Author, Paper  # noqa: E402

AUTHORS = [
    ("Dr. Asha Rao", "Computer Science", "Professor", "asha.rao@example.edu", "Machine learning, NLP"),
    ("Dr. Ravi Menon", "Computer Science", "Associate Professor", "ravi.menon@example.edu", "Databases, cloud"),
    ("Dr. Meera Iyer", "Electrical Engineering", "Assistant Professor", "meera.iyer@example.edu", "VLSI, IoT"),
    ("Dr. John Mathew", "Mechanical Engineering", "Professor", "john.mathew@example.edu", "Robotics"),
]
PAPERS = [
    ("Array programming with NumPy", "10.1038/s41586-020-2649-2", date(2020, 9, 16), "Nature",
     "Journal Article", [0, 1]),
    ("Low-power sensor networks", None, date(2023, 3, 10), "IEEE IoT Conference", "Conference Paper", [2]),
    ("A survey of legged robots", None, date(2024, 11, 2), "Robotics Reviews", "Review Article", [3, 2]),
    ("Retrieval for scientific text", None, date(2025, 6, 21), "ACL", "Conference Paper", [0]),
]

app = create_app()
with app.app_context():
    if "--reset" in sys.argv:
        db.drop_all()
        db.create_all()
    if Author.query.count():
        print("Database already has data. Use --reset to start over.")
        sys.exit(0)
    authors = [Author(name=n, department=d, position=p, email=e, research_areas=r) for n, d, p, e, r in AUTHORS]
    db.session.add_all(authors)
    db.session.flush()
    for title, doi, when, venue, ptype, idx in PAPERS:
        paper = Paper(title=title, doi=doi, publication_date=when, venue=venue, publication_type=ptype)
        paper.authors = [authors[i] for i in idx]
        db.session.add(paper)
    db.session.commit()
    print(f"Added {len(AUTHORS)} authors and {len(PAPERS)} papers.")
