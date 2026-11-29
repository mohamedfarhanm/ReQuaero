from flask import Blueprint

bp = Blueprint("authors", __name__)

from . import routes  # noqa: E402,F401
