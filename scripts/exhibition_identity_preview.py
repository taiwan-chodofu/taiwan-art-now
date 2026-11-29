"""Explicit test-only integration; never register on production app."""
from flask import Flask, abort, make_response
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
    return app
