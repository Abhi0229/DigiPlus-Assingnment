import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from api import app


class ContractTests(unittest.TestCase):
    def test_errors_and_success(self):
        with patch("api.snapshot", return_value={"incidents": []}), TestClient(
                app, raise_server_exceptions=False) as client:
            for method, path, code in [
                ("GET", "/api/health", 200), ("GET", "/api/unknown", 404),
                ("GET", "/missing", 404), ("POST", "/api/summary", 405),
                ("GET", "/api/incidents?status=invalid", 422),
                ("GET", "/api/summary", 500)]:
                with self.subTest(path=path, code=code):
                    result = client.request(method, path)
                    self.assertEqual(result.status_code, code)
                    self.assertEqual(result.json()["handover_ref"], "NOC-3208")

    def test_dashboard(self):
        with patch("api.snapshot", return_value={}), TestClient(app) as client:
            self.assertIn("Network Overview", client.get("/").text)
            for asset in ("app.js", "style.css"):
                self.assertEqual(client.get("/assets/" + asset).status_code, 200)
            self.assertEqual(client.get("/assets/missing").json()["handover_ref"], "NOC-3208")
