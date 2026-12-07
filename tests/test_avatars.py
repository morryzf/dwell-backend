"""气泡上方的头像：她一个，每位助手一个，存在服务器上。"""

import os
import unittest
import uuid

from fastapi.testclient import TestClient

from app import auth, db, main

JPEG = "data:image/jpeg;base64,/9j/4AAQSkZJRg=="


class AvatarTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"avatar-test-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        self.client = TestClient(main.app)

    def tearDown(self):
        main.app.dependency_overrides.clear()
        db.DB_PATH = self.previous_path
        for suffix in ("", "-wal", "-shm"):
            try:
                os.remove(self.path + suffix)
            except FileNotFoundError:
                pass

    def test_empty_by_default(self):
        avatars = self.client.get("/api/avatars").json()["avatars"]
        self.assertEqual(avatars, {"me": "", "cloudy": "", "chatgpt": ""})

    def test_set_each_separately_and_clear(self):
        self.assertEqual(self.client.put("/api/avatars/me", json={"image": JPEG}).status_code, 200)
        avatars = self.client.put("/api/avatars/cloudy", json={"image": JPEG}).json()["avatars"]
        self.assertEqual(avatars["me"], JPEG)
        self.assertEqual(avatars["cloudy"], JPEG)
        self.assertEqual(avatars["chatgpt"], "")
        avatars = self.client.put("/api/avatars/me", json={"image": ""}).json()["avatars"]
        self.assertEqual(avatars["me"], "")
        self.assertEqual(avatars["cloudy"], JPEG)

    def test_rejects_bad_input(self):
        self.assertEqual(self.client.put("/api/avatars/nobody", json={"image": JPEG}).status_code, 404)
        self.assertEqual(self.client.put("/api/avatars/me", json={"image": "https://x/y.png"}).status_code, 400)
        self.assertEqual(self.client.put("/api/avatars/me", json={"image": "data:text/html;base64,AA"}).status_code, 400)
        big = "data:image/png;base64," + "A" * main.AVATAR_MAX_CHARS
        self.assertEqual(self.client.put("/api/avatars/me", json={"image": big}).status_code, 413)


if __name__ == "__main__":
    unittest.main()
