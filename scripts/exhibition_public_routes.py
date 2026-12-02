"""Research-only public URL blueprint; not registered in production."""
from flask import Blueprint, abort, request, redirect, make_response
from scripts.exhibition_identity_seo import seo_context
from scripts.exhibition_public_url import public_path

def public_blueprint(registry_provider, render_detail, include_related=False):
    bp = Blueprint("exhibition_public", __name__)
    @bp.get("/exhibition/id/<identity>")
    @bp.get("/exhibition/id/<identity>/<slug>")
    def detail(identity, slug=None):
        try:
            registry = registry_provider()
            record = registry.lookup(identity)
        except (OSError, ValueError):
            abort(503)
        if record is None:
            abort(404)
        lang = request.args.get("lang", "zh")
        if lang not in ("zh","ja","en"):
            lang = "zh"
        try:
            context = seo_context(record, lang)
            path = public_path(record, lang)
        except (ValueError, TypeError, AttributeError):
            abort(503)
        if slug != record["slugs"][lang] or request.args.getlist("lang") != [lang]:
            response = redirect(path, code=302)
        else:
            if include_related:
                context['related_records'] = registry.for_museum(record['museum'])
            response = make_response(render_detail(record, lang, context))
        response.headers["X-Robots-Tag"] = "noindex"
        response.headers["Cache-Control"] = "no-store"
        return response
    return bp
