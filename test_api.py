import os
from pathlib import Path
import tempfile
import unittest

from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory()
os.environ["HOSPITAL_DEMO_DB"] = str(Path(temp.name) / "test.sqlite3")
from main import app


class ApiTests(unittest.TestCase):
    def test_end_to_end(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/patients").status_code, 401)
            self.assertEqual(client.post("/auth/token", json={"username": "demo", "password": "wrong"}).status_code, 401)
            auth = client.post("/auth/token", json={"username": "demo", "password": "portfolio-demo"})
            self.assertEqual(auth.status_code, 200)
            headers = {"Authorization": "Bearer " + auth.json()["access_token"]}
            self.assertEqual(len(client.get("/patients", headers=headers).json()), 2)
            self.assertEqual(len(client.get("/clinicians", headers=headers).json()), 2)
            payload = {"patient_id": 1, "clinician_id": 1, "visit_date": "2027-02-05", "visit_time": "09:00"}
            created = client.post("/appointments", headers=headers, json=payload)
            self.assertEqual(created.status_code, 201, created.text)
            appointment_id = created.json()["id"]
            self.assertEqual(client.post("/appointments", headers=headers, json=payload).status_code, 409)
            updated = client.patch(f"/appointments/{appointment_id}", headers=headers, json={"status": "completed", "notes": "Demo visit"})
            self.assertEqual(updated.status_code, 200)
            self.assertEqual(updated.json()["status"], "completed")
            history = client.get("/patients/1/history", headers=headers)
            self.assertEqual(history.status_code, 200)
            self.assertEqual(history.json()["appointments"][0]["id"], appointment_id)
            self.assertEqual(client.get("/patients/999/history", headers=headers).status_code, 404)


if __name__ == "__main__":
    unittest.main()
