"""Explicit test-only integration; never register on production app."""
from flask import Flask
from scripts.exhibition_public_routes import public_blueprint

def preview_app(registry_provider, master_provider, renderer):
    app = Flask(__name__, template_folder="../templates", static_folder=None)
    def render(record, lang, context):
        return renderer(record, record["museum"], None, context.pop("related_records"), master_provider(), lang, identity_seo=context)
    app.register_blueprint(public_blueprint(registry_provider, render, include_related=True))
    return app
