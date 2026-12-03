"""Flask request-level tests for the *actual* /api/subscribers/* routes
extracted from app.py. Same AST-isolation technique as
test_push_routes_http.py, but this time the extracted decorator list keeps
protected_subscriber_route (dropping only @app.route) instead of stripping
all decorators -- the whole point of this file is to prove the real route
functions in app.py are actually wrapped by the guard, not just that the
guard works in isolation (that's already covered by
test_private_subscriber_route_guard_http.py against a synthetic app).

Before this fix, these five routes trusted a client-supplied sender_id/ref
with no ownership check at all. subscriber-bridge.js still falls back to
them on any non-OK response from /api/private-subscribers/*, so they were
left in place (not deleted) and now require the same session cookie used by
the private API.
"""
import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from flask import Flask, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from private_subscriber_route_guard import protected_subscriber_route  # noqa: E402
import subscriber_ownership  # noqa: E402

TARGET_FUNCTIONS = {
    "api_sync_favs": ("/api/subscribers/sync", ["POST"]),
    "api_link_ref": ("/api/subscribers/link-ref", ["POST"]),
    "api_subscriber_status": ("/api/subscribers/status", ["GET"]),
    "api_unsubscribe": ("/api/subscribers/unsubscribe", ["POST"]),
    "api_subscriber_settings": ("/api/subscribers/settings", ["POST"]),
}

source = (ROOT / "app.py").read_text(encoding="utf-8")
tree = ast.parse(source)
routes = {}
for n in tree.body:
    if isinstance(n, ast.FunctionDef) and n.name in TARGET_FUNCTIONS:
        kept = []
        for d in n.decorator_list:
            # Keep protected_subscriber_route(...), drop @app.route(...).
            call_name = d.func.attr if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) else (
                d.func.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Name) else None)
            if call_name == "protected_subscriber_route":
                kept.append(d)
        n.decorator_list = kept
        routes[n.name] = n

missing = set(TARGET_FUNCTIONS) - set(routes)
assert not missing, f"app.py no longer defines expected route functions: {missing}"
for name in TARGET_FUNCTIONS:
    assert routes[name].decorator_list, (
        f"{name} lost its @protected_subscriber_route(...) decorator in app.py -- "
        "the real route is no longer guarded, re-add it before merging"
    )

app = Flask("legacy-subscriber-routes-tests")
ORIGIN = "https://taiwan-art-now.onrender.com"
app.config["TAN_CANONICAL_ORIGIN"] = ORIGIN


class FakeConn:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


app.config["TAN_PRIVATE_DB_CONNECT"] = lambda: FakeConn()

# The extracted function bodies call _load_subscribers()/_save_subscribers(...)
# as bare globals resolved against THIS module's exec scope, not app.py's own
# namespace -- patching "app._load_subscribers" would silently miss them.
# Route through a swappable holder instead so each test can install its own
# fake store in setUp.
_active_store = {"instance": None}


def _load_subscribers():
    return _active_store["instance"].load()


def _save_subscribers(data):
    _active_store["instance"].save(data)


scope = {
    "request": request, "app": app,
    "protected_subscriber_route": protected_subscriber_route,
    "_load_subscribers": _load_subscribers,
    "_save_subscribers": _save_subscribers,
}
code = compile(ast.Module(body=list(routes.values()), type_ignores=[]), "app.py", "exec")
exec(code, scope)
for name, (path, methods) in TARGET_FUNCTIONS.items():
    app.add_url_rule(path, name, scope[name], methods=methods)


class FakeSubscriberStore:
    """In-memory stand-in for private_subscriber_store.load_messenger/save_messenger."""

    def __init__(self, users=None, refs=None):
        self.data = {"users": dict(users or {}), "refs": dict(refs or {})}
        self.saves = 0

    def load(self):
        import copy
        return copy.deepcopy(self.data)

    def save(self, data):
        self.data = data
        self.saves += 1


class LegacySubscriberRoutesHttpTests(unittest.TestCase):
    def setUp(self):
        self.store = FakeSubscriberStore(
            users={"owner-sender": {"favs": {}, "visited": {}, "weekly_digest": True, "fav_alerts": True}})
        self.client = app.test_client()
        self.client.set_cookie("__Host-tan_session", "synthetic-token")
        _active_store["instance"] = self.store
        self.addCleanup(lambda: _active_store.update(instance=None))

    def as_sender(self, sender_id):
        return patch("private_subscriber_route_guard.authenticated_messenger_sender",
                     return_value=sender_id)

    def post(self, path, data, origin=ORIGIN):
        # require_same_origin rejects every unsafe (POST) request with no
        # exact matching Origin header; a real browser always sends one for
        # same-origin fetches, so the test must too or every POST test would
        # pass for the wrong reason (blocked by origin, not by the
        # ref/sender_id check each test actually means to exercise).
        headers = {"Origin": origin} if origin else {}
        return self.client.post(path, json=data, headers=headers)

    # --- the exploit this fix closes: a ref alone must never be enough ---

    def test_sync_with_only_ref_is_rejected_not_executed(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/sync",
                          {"ref": "victim-ref", "favs": {"attacker": True}, "visited": {}})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.saves, 0)

    def test_unsubscribe_with_ref_is_rejected_not_executed(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/unsubscribe", {"ref": "victim-ref"})
        self.assertEqual(r.status_code, 403)
        self.assertIn("owner-sender", self.store.data["users"])

    def test_link_ref_always_rejected(self):
        """link-ref's only real argument shape includes ref, so it is now
        unreachable for every caller -- it has no legitimate caller anywhere
        in the codebase (confirmed by repo-wide search), so this is the
        intended outcome, not a regression."""
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/link-ref",
                          {"ref": "some-ref", "sender_id": "owner-sender"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.saves, 0)

    def test_status_with_only_ref_is_rejected(self):
        with self.as_sender("owner-sender"):
            r = self.client.get("/api/subscribers/status?ref=victim-ref")
        self.assertEqual(r.status_code, 403)

    def test_settings_for_another_sender_id_is_rejected_not_executed(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/settings",
                          {"sender_id": "victim-sender", "weekly_digest": False})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.data["users"]["owner-sender"]["weekly_digest"], True)

    def test_cross_origin_sync_rejected(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/sync",
                          {"sender_id": "owner-sender", "favs": {}, "visited": {}},
                          origin="https://evil.example")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.saves, 0)

    # --- the legitimate path still works for an authenticated owner ---

    def test_sync_by_authenticated_owner_still_works(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/sync",
                          {"sender_id": "owner-sender", "favs": {"a": True}, "visited": {}})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.store.data["users"]["owner-sender"]["favs"], {"a": True})

    def test_settings_by_authenticated_owner_still_works(self):
        with self.as_sender("owner-sender"):
            r = self.post("/api/subscribers/settings",
                          {"sender_id": "owner-sender", "weekly_digest": False})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.store.data["users"]["owner-sender"]["weekly_digest"], False)

    def test_status_by_authenticated_owner_still_works(self):
        with self.as_sender("owner-sender"):
            r = self.client.get("/api/subscribers/status?sender_id=owner-sender")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["subscribed"], True)

    # --- no session at all must fail closed, not fall through ---

    def test_no_cookie_rejected(self):
        self.client.delete_cookie("__Host-tan_session")
        with patch("private_subscriber_route_guard.authenticated_messenger_sender",
                   side_effect=subscriber_ownership.AuthorizationDenied()):
            r = self.post("/api/subscribers/sync",
                          {"sender_id": "owner-sender", "favs": {}, "visited": {}})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.saves, 0)


if __name__ == "__main__":
    unittest.main()
