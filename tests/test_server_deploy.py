"""设置里「服务器」那页：现在的版本、没部署的提交、点一下让 systemd 跑部署单元。"""

import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, main


class FakeServer:
    def __init__(self, unit=None, start_rc=0):
        self.unit = unit if unit is not None else {"LoadState": "loaded", "ActiveState": "inactive", "Result": "success",
                                                    "ExecMainStatus": "0", "ExecMainStartTimestamp": "@100",
                                                    "ExecMainExitTimestamp": "@160"}
        self.start_rc = start_rc
        self.calls = []

    async def __call__(self, *args, timeout=20):
        self.calls.append(args)
        if args[:2] == ("systemctl", "show"):
            return 0, "\n".join(f"{k}={v}" for k, v in self.unit.items())
        if args[:2] == ("sudo", "-n"):
            if self.start_rc == 0:
                self.unit["ActiveState"] = "activating"
            return self.start_rc, "" if self.start_rc == 0 else "sudo: a password is required"
        if args[:2] == ("git", "fetch"):
            return 0, ""
        if args[:3] == ("git", "log", "-1"):
            return 0, "abc1234\x00现在这版\x001700000000"
        if args[:2] == ("git", "rev-parse") and args[-1] == "HEAD":
            return 0, "main"
        if args[:2] == ("git", "rev-parse"):
            return 0, "origin/main"
        if args[:2] == ("git", "log"):
            return 0, "def5678\x00新的二\x001700000200\nbcd2345\x00新的一\x001700000100"
        if args[:2] == ("git", "rev-list"):
            return 0, "2"
        return 1, "?"


class ServerDeployTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def tearDown(self):
        main.app.dependency_overrides.pop(auth.require_person, None)

    def test_api_token_alone_cannot_deploy(self):
        with mock.patch.object(auth, "API_TOKEN", "tok"):
            headers = {"X-Dwell-Token": "tok"}
            self.assertEqual(self.client.get("/api/server", headers=headers).status_code, 401)
            self.assertEqual(self.client.post("/api/server/deploy", headers=headers).status_code, 401)

    def test_status_lists_pending_commits_and_last_run(self):
        main.app.dependency_overrides[auth.require_person] = lambda: None
        fake = FakeServer()
        with mock.patch.object(main, "_server_run", fake):
            data = self.client.get("/api/server?fetch=1").json()
        self.assertEqual(data["commit"], {"sha": "abc1234", "subject": "现在这版", "time": 1700000000})
        self.assertEqual(data["branch"], "main")
        self.assertEqual(data["pending_count"], 2)
        self.assertEqual([c["subject"] for c in data["pending"]], ["新的二", "新的一"])
        self.assertEqual(data["deploy"], {"installed": True, "running": False, "result": "success", "exit": 0,
                                          "started": 100, "finished": 160})
        self.assertIn(("git", "fetch", "-q"), fake.calls)

    def test_deploy_starts_the_unit_once(self):
        main.app.dependency_overrides[auth.require_person] = lambda: None
        fake = FakeServer()
        with mock.patch.object(main, "_server_run", fake):
            response = self.client.post("/api/server/deploy")
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["deploy"]["running"])
            self.assertIn(("sudo", "-n", "systemctl", "start", "--no-block", "dwell-deploy"), fake.calls)
            self.assertEqual(self.client.post("/api/server/deploy").status_code, 409)

    def test_deploy_needs_the_unit_and_the_sudo_rule(self):
        main.app.dependency_overrides[auth.require_person] = lambda: None
        with mock.patch.object(main, "_server_run", FakeServer(unit={"LoadState": "not-found"})):
            response = self.client.post("/api/server/deploy")
        self.assertEqual(response.status_code, 409)
        self.assertIn("install-deploy-button", response.json()["detail"])
        with mock.patch.object(main, "_server_run", FakeServer(start_rc=1)):
            response = self.client.post("/api/server/deploy")
        self.assertEqual(response.status_code, 500)
        self.assertIn("password", response.json()["detail"])


if __name__ == "__main__":
    unittest.main()
