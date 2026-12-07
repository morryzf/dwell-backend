"""「+」里的舍弃缓存：清掉这间聊天的 Claude Code 会话，下一句从头重读。"""

import json
import os
import unittest
import uuid

from fastapi.testclient import TestClient

from app import agent_sdk_client, auth, db, main


class AgentSessionResetTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"reset-test-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        self.chat = db.chat_add("reset test")
        self.other = db.chat_add("other")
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

    def test_clears_only_this_chat(self):
        for chat in (self.chat, self.other):
            db.setting_set(agent_sdk_client.SESSION_SETTING_PREFIX + f"dwell-chat:{chat['id']}",
                           json.dumps({"sid": "abc"}))
        r = self.client.post(f"/api/chats/{self.chat['id']}/agent-session/reset")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(agent_sdk_client.load_state(f"dwell-chat:{self.chat['id']}"))
        self.assertEqual(agent_sdk_client.load_state(f"dwell-chat:{self.other['id']}").get("sid"), "abc")

    def test_unknown_chat(self):
        self.assertEqual(self.client.post("/api/chats/nope/agent-session/reset").status_code, 404)


if __name__ == "__main__":
    unittest.main()
