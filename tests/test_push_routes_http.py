"""Flask request-level tests for the *actual* /api/push/* routes extracted
from app.py. Same AST-isolation technique as test_flask_webhook_http.py and
test_private_auth_initiate_http.py: no network, database, or scraper
imports. Exercises the real IDOR fix: an endpoint string alone must not be
enough to unsubscribe or resync someone else's push subscription.
"""
import ast
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

from flask import Flask, request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
source = (ROOT / "app.py").read_text(encoding="utf-8")
tree = ast.parse(source)
routes = {}
for n in tree.body:
    if isinstance(n, ast.FunctionDef) and n.name in (
        "api_push_subscribe", "api_push_unsubscribe", "api_push_sync_favs",
    ):
        n.decorator_list = []
        routes[n.name] = n

app = Flask("push-routes-tests")
scope = {"request": request, "app": app}
code = compile(ast.Module(body=list(routes.values()), type_ignores=[]), "app.py", "exec")
exec(code, scope)
app.add_url_rule("/api/push/subscribe", "api_push_subscribe",
                  scope["api_push_subscribe"], methods=["POST"])
app.add_url_rule("/api/push/unsubscribe", "api_push_unsubscribe",
                  scope["api_push_unsubscribe"], methods=["POST"])
app.add_url_rule("/api/push/sync-favs", "api_push_sync_favs",
                  scope["api_push_sync_favs"], methods=["POST"])


class FakePushStore:
    """In-memory stand-in for private_subscriber_store.mutate_push."""
    def __init__(self, subscriptions=None):
        self.data = {"subscriptions": deepcopy(subscriptions or {})}
        self.writes = 0

    def mutate_push(self, fn):
        state = deepcopy(self.data)
        result = fn(state)
        self.data = state
        self.writes += 1
        return result


OWNER_KEYS = {"p256dh": "owner-p256dh", "auth": "owner-auth"}


class PushRoutesHttpTests(unittest.TestCase):
    def setUp(self):
        self.store = FakePushStore()
        self.client = app.test_client()
        self.patcher = patch("private_subscriber_store.mutate_push",
                             side_effect=self.store.mutate_push)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def subscribe(self, endpoint="https://push.example/owner", keys=None, owner_token=""):
        body = {"endpoint": endpoint, "keys": keys or OWNER_KEYS}
        if owner_token:
            body["owner_token"] = owner_token
        return self.client.post("/api/push/subscribe", json=body)

    def test_fresh_subscribe_mints_a_token(self):
        r = self.subscribe()
        self.assertEqual(r.status_code, 200)
        token = r.get_json()["owner_token"]
        self.assertIsInstance(token, str)
        self.assertGreater(len(token), 20)

    def test_resubscribe_without_token_is_forbidden(self):
        r1 = self.subscribe()
        token = r1.get_json()["owner_token"]
        r2 = self.subscribe(keys={"p256dh": "rotated", "auth": "rotated"})
        self.assertEqual(r2.status_code, 403)
        # The real owner's favs/keys must be untouched by the rejected attempt.
        self.assertEqual(self.store.data["subscriptions"]
                         ["https://push.example/owner"]["keys"], OWNER_KEYS)

    def test_resubscribe_with_correct_token_updates_keys(self):
        r1 = self.subscribe()
        token = r1.get_json()["owner_token"]
        r2 = self.subscribe(keys={"p256dh": "rotated", "auth": "rotated"},
                            owner_token=token)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(self.store.data["subscriptions"]
                         ["https://push.example/owner"]["keys"]["p256dh"], "rotated")

    def test_resubscribe_with_wrong_token_is_forbidden(self):
        self.subscribe()
        r = self.subscribe(owner_token="attacker-guess")
        self.assertEqual(r.status_code, 403)

    def test_legacy_record_with_no_hash_can_be_claimed(self):
        self.store.data["subscriptions"]["https://push.example/legacy"] = {
            "endpoint": "https://push.example/legacy", "keys": OWNER_KEYS,
            "favs": {"old": True}, "visited": {},
        }
        r = self.subscribe(endpoint="https://push.example/legacy")
        self.assertEqual(r.status_code, 200)
        self.assertIn("owner_token", r.get_json())
        self.assertEqual(self.store.data["subscriptions"]
                         ["https://push.example/legacy"]["favs"], {"old": True})

    def test_invalid_subscription_rejected(self):
        r = self.client.post("/api/push/subscribe",
                             json={"endpoint": "https://push.example/x", "keys": {}})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.store.writes, 0)

    def test_unsubscribe_requires_owner_token(self):
        r1 = self.subscribe()
        token = r1.get_json()["owner_token"]
        r2 = self.client.post("/api/push/unsubscribe",
                              json={"endpoint": "https://push.example/owner"})
        self.assertEqual(r2.status_code, 403)
        self.assertIn("https://push.example/owner", self.store.data["subscriptions"])
        r3 = self.client.post("/api/push/unsubscribe",
                              json={"endpoint": "https://push.example/owner",
                                   "owner_token": token})
        self.assertEqual(r3.status_code, 200)
        self.assertNotIn("https://push.example/owner", self.store.data["subscriptions"])

    def test_unsubscribe_unknown_endpoint_is_a_no_op_success(self):
        r = self.client.post("/api/push/unsubscribe",
                             json={"endpoint": "https://push.example/never-existed"})
        self.assertEqual(r.status_code, 200)

    def test_sync_favs_requires_owner_token(self):
        self.subscribe()
        r = self.client.post("/api/push/sync-favs",
                             json={"endpoint": "https://push.example/owner",
                                  "favs": {"new": True}, "visited": {}})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.store.data["subscriptions"]
                         ["https://push.example/owner"]["favs"], {})

    def test_sync_favs_with_correct_token_updates(self):
        token = self.subscribe().get_json()["owner_token"]
        r = self.client.post("/api/push/sync-favs",
                             json={"endpoint": "https://push.example/owner",
                                  "favs": {"new": True}, "visited": {},
                                  "owner_token": token})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.store.data["subscriptions"]
                         ["https://push.example/owner"]["favs"], {"new": True})

    def test_sync_favs_unknown_endpoint_is_not_found(self):
        r = self.client.post("/api/push/sync-favs",
                             json={"endpoint": "https://push.example/never-existed",
                                  "favs": {}, "visited": {}})
        self.assertEqual(r.status_code, 404)

    def test_sync_favs_missing_endpoint_rejected(self):
        r = self.client.post("/api/push/sync-favs", json={"favs": {}, "visited": {}})
        self.assertEqual(r.status_code, 400)

    def test_store_outage_fails_closed(self):
        def fail(fn):
            raise RuntimeError("synthetic outage")
        self.patcher.stop()
        outage = patch("private_subscriber_store.mutate_push", side_effect=fail)
        outage.start()
        self.addCleanup(outage.stop)
        r = self.subscribe()
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
