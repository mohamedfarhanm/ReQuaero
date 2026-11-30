from datetime import datetime, timezone

from app.extensions import db
from .paper import paper_authors


class Author(db.Model):
    __tablename__ = "authors"

    author_id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    department = db.Column(db.String(150), nullable=False)
    position = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False)  # store lowercase
    research_areas = db.Column(db.Text, nullable=False)  # comma-separated
    biography = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    papers = db.relationship("Paper", secondary=paper_authors, back_populates="authors")

    def __repr__(self):
        return f"<Author {self.author_id} {self.name!r}>"
