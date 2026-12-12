import unittest
from fastapi.testclient import TestClient
from genesis.api.server import app


class DashboardTests(unittest.TestCase):
    def test_local_api(self):
        with TestClient(app, base_url="http://127.0.0.1") as client:
            for path in ("/", "/state", "/reports"):
                self.assertEqual(client.get(path).status_code, 200)
            self.assertEqual(client.get("/state", headers={"Host":"example.org"}).status_code, 400)
            self.assertEqual(client.post("/command", json={"op":"train"}).status_code, 403)
            headers = {"X-Genesis": "local"}
            response = client.post("/command", headers=headers, json={
                "op":"settings", "settings":{"rollout":0}})
            self.assertEqual(response.status_code, 422)
            response = client.post("/command", headers=headers, json={
                "op":"load", "name":"../bad.pt"})
            self.assertEqual(response.status_code, 409)
