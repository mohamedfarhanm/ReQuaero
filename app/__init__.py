from pathlib import Path

from flask import Flask, redirect, render_template, url_for

from config import BASE_DIR, Config
from .extensions import db


def create_app(config_object=Config):
    app = Flask(__name__)
    app.config.from_object(config_object)
    Path(BASE_DIR / "instance").mkdir(exist_ok=True)

    db.init_app(app)

    from . import models  # noqa: F401  (registers tables)
    from .authors import bp as authors_bp
    from .filters import bp as filters_bp
    from .papers import bp as papers_bp
    from .reports import bp as reports_bp

    app.register_blueprint(filters_bp)
    app.register_blueprint(authors_bp, url_prefix="/authors")
    app.register_blueprint(papers_bp, url_prefix="/papers")
    app.register_blueprint(reports_bp)

    @app.get("/")
    def index():
        return redirect(url_for("filters.filter_page"))

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(500)
    def server_error(_e):
        return render_template("error.html", code=500, message="Something went wrong."), 500

    with app.app_context():
        db.create_all()

    return app
