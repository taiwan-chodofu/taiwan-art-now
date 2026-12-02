"""Explicit test-only integration; never register on production app."""
from flask import Flask, abort, make_response, request, render_template
from scripts.exhibition_public_routes import public_blueprint

def preview_app(registry_provider, master_provider, renderer, image_renderer=None):
    app = Flask(__name__, template_folder="../templates", static_folder=None)
    def render(record, lang, context):
        if image_renderer is not None:
            context["og_image_url"] = "https://taiwan-art-now.onrender.com/og-image/exhibition/id/" + record["exhibition_id"]
        return renderer(record, record["museum"], None, context.pop("related_records"), master_provider(), lang, identity_seo=context)
    app.register_blueprint(public_blueprint(registry_provider, render, include_related=True))
    if image_renderer is not None:
        @app.get("/og-image/exhibition/id/<identity>")
        def image(identity):
            try:
                record = registry_provider().lookup(identity)
            except (OSError, ValueError):
                abort(503)
            if record is None:
                abort(404)
            response = make_response(image_renderer(record, record["museum"], master_provider()))
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Robots-Tag"] = "noindex"
            return response
    @app.get("/venue/<museum_id>")
    def venue(museum_id):
        from scripts.exhibition_public_url import public_path
        lang = request.args.get("lang", "zh")
        if lang not in ("zh", "ja", "en"):
            lang = "zh"
        venue = next((m for m in master_provider()["museums"] if m["id"] == museum_id), None)
        if venue is None:
            abort(404)
        try:
            records = registry_provider().for_museum(museum_id)
        except (OSError, ValueError):
            abort(503)
        def localized(values):
            return values.get(lang) or values.get("zh") or values.get("en") or ""
        from app import _normalize_dates
        from scripts.exhibition_identity_eligibility import viewing_state
        exhibitions = []
        for record in records:
            try:
                url = public_path(record, lang)
            except (ValueError, TypeError, AttributeError):
                url = None
            exhibitions.append(dict(state=viewing_state(record, _normalize_dates), title=record.get("title_"+lang) or record.get("title_zh") or record.get("title_en") or "", dates=record.get("dates",""), detail_url=url))
        response = make_response(render_template("venue_index.html", current_lang=lang, venue_name=localized(venue["name"]), address=localized(venue.get("address",{})), official_url=venue.get("url") or "", exhibitions=exhibitions, grouped=True, museum_id=museum_id, has_coordinates=False))
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Robots-Tag"] = "noindex"
        return response
    @app.get("/artist-credit")
    def artist_credit():
        from scripts.exhibition_artist_occurrences import artist_occurrences
        from scripts.exhibition_public_url import public_path
        from scripts.exhibition_identity_eligibility import viewing_state
        from app import _normalize_dates
        lang = request.args.get("lang", "zh")
        if lang not in ("zh","ja","en"):
            lang = "zh"
        name = request.args.get("name","").strip()
        try:
            registry = registry_provider()
            ids = artist_occurrences(registry.all_records()).get(name,[])
        except (OSError,ValueError):
            abort(503)
        if not ids:
            abort(404)
        exhibitions = []
        for identity in ids:
            record = registry.lookup(identity)
            try:
                url = public_path(record,lang)
            except (ValueError,TypeError,AttributeError):
                url = None
            exhibitions.append(dict(title=record.get("title_"+lang) or record.get("title_zh") or record.get("title_en") or "", dates=record.get("dates",""), detail_url=url, state=viewing_state(record,_normalize_dates)))
        response = make_response(render_template("artist_credit_preview.html",current_lang=lang,name=name,exhibitions=exhibitions))
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Robots-Tag"] = "noindex"
        return response
    return app
