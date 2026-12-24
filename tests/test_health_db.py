import unittest

import app as app_module


class _Cur:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def execute(self, sql): self.sql = sql
    def fetchone(self): return (1,)


class _Conn:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def cursor(self): return _Cur()


class HealthDbTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()
        self.old = app_module.app.config.get("TAN_PRIVATE_DB_CONNECT")

    def tearDown(self):
        app_module.app.config["TAN_PRIVATE_DB_CONNECT"] = self.old

    def test_ok_when_query_succeeds(self):
        app_module.app.config["TAN_PRIVATE_DB_CONNECT"] = lambda: _Conn()
        r = self.client.get("/health/db")
        self.assertEqual((r.status_code, r.get_data(as_text=True)), (200, "ok"))
        self.assertIn("no-store", r.headers["Cache-Control"])

    def test_unavailable_when_connect_fails(self):
        def boom():
            raise RuntimeError("down")
        app_module.app.config["TAN_PRIVATE_DB_CONNECT"] = boom
        r = self.client.get("/health/db")
        self.assertEqual((r.status_code, r.get_data(as_text=True)), (503, "unavailable"))


if __name__ == "__main__":
    unittest.main()
