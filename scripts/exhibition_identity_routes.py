"""Opt-in route factory. Not registered in production app."""
from flask import Blueprint, abort, request

def identity_blueprint(registry_provider, render_detail):
    bp = Blueprint("exhibition_identity", __name__)
    @bp.get("/exhibition/id/<identity>")
    def detail(identity):
        try:
            registry = registry_provider()
        except (OSError, ValueError):
            abort(503)
        record = registry.lookup(identity)
        if record is None:
            abort(404)
        lang = request.args.get("lang", "zh")
        if lang not in ("zh", "ja", "en"):
            lang = "zh"
        return render_detail(record, lang)
    return bp
