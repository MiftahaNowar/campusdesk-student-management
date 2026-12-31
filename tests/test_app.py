import os
import tempfile
import unittest

os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["LOAD_DEMO_DATA"] = "false"
os.environ["ADMIN_PASSWORD"] = "test-password"

from app import app, get_db  # noqa: E402


class CampusDeskTests(unittest.TestCase):
    def setUp(self):
        with get_db() as db:
            db.execute("DELETE FROM students")
        self.client = app.test_client()
        with self.client.session_transaction() as session:
            session["csrf_token"] = "test-token"
            session["logged_in"] = True

    def add(self, **extra):
        data = {"name": "Test Student", "student_id": "T-1", "department": "CSE",
                "csrf_token": "test-token", **extra}
        return self.client.post("/students/add", data=data, follow_redirects=True)

    def count(self):
        with get_db() as db:
            return db.execute("SELECT COUNT(*) FROM students").fetchone()[0]

    def test_login_required(self):
        response = app.test_client().get("/export")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_login(self):
        client = app.test_client()
        client.get("/login")
        with client.session_transaction() as session:
            token = session["csrf_token"]
        form = {"username": "admin", "password": "wrong", "csrf_token": token}
        self.assertIn(b"Wrong username", client.post("/login", data=form).data)
        form["password"] = "test-password"
        self.assertEqual(client.post("/login", data=form).status_code, 302)
        self.assertEqual(client.get("/").status_code, 200)

    def test_add_student(self):
        self.assertIn(b"added successfully", self.add().data)
        self.assertEqual(self.count(), 1)

    def test_duplicate_id_rejected(self):
        self.add()
        self.assertIn(b"already exists", self.add().data)
        self.assertEqual(self.count(), 1)

    def test_post_without_token_rejected(self):
        self.assertEqual(self.add(csrf_token="wrong").status_code, 400)
        self.assertEqual(self.count(), 0)

    def test_csv_formula_escaped(self):
        self.add(name="=1+1")
        self.assertIn(b"'=1+1", self.client.get("/export").data)

    def test_pagination(self):
        for number in range(12):
            self.add(student_id=f"T-{number}")
        self.assertIn(b"Page 2 of 2", self.client.get("/?page=2").data)


if __name__ == "__main__":
    unittest.main()
