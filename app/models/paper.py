from datetime import datetime, timezone

from app.extensions import db

PUBLICATION_TYPES = [
    "Journal Article",
    "Conference Paper",
    "Book Chapter",
    "Review Article",
    "Book",
    "Other",
]

# Many-to-many link. author_order = position of the author on the paper.
paper_authors = db.Table(
    "paper_authors",
    db.Column("paper_id", db.Integer, db.ForeignKey("papers.paper_id"), primary_key=True),
    db.Column("author_id", db.Integer, db.ForeignKey("authors.author_id"), primary_key=True),
    db.Column("author_order", db.Integer, nullable=False, default=0),
)


class Paper(db.Model):
    __tablename__ = "papers"

    paper_id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(500), nullable=False)
    doi = db.Column(db.String(255), unique=True, nullable=True)  # stored NORMALIZED (utils.normalize_doi)
    publication_date = db.Column(db.Date, nullable=False)
    venue = db.Column(db.String(255), nullable=False)
    publication_type = db.Column(db.String(50), nullable=False)
    abstract = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    authors = db.relationship(
        "Author", secondary=paper_authors, back_populates="papers",
        order_by=paper_authors.c.author_order,
    )

    def __repr__(self):
        return f"<Paper {self.paper_id} {self.title[:30]!r}>"
