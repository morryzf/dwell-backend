"""钉住的聊天记录：滑出原文窗口以后，原话还带给模型，直到 Morry 取消。"""

import os
import unittest
import uuid

from fastapi.testclient import TestClient

from app import auth
from app import db
from app import main


class PinsTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"pins-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        self.chat = db.chat_add("pins test")
        self.cid = self.chat["id"]

    def tearDown(self):
        db.DB_PATH = self.previous_path
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)

    def _say(self, role, text):
        return db.message_add(self.cid, role, text)

    def test_pinning_a_reply_bubble_pins_the_whole_reply(self):
        mine = self._say("user", "婚礼在周六")
        b1 = self._say("assistant", "好")
        b2 = self._say("assistant", "我记着")
        self._say("user", "别的事")
        ids = db.message_pin_targets(self.cid, [b2["id"]])
        self.assertEqual(ids, [b1["id"], b2["id"]])
        self.assertEqual(db.message_pin_targets(self.cid, [mine["id"]]), [mine["id"]])

    def test_her_own_run_is_not_pulled_in(self):
        a = self._say("user", "一")
        self._say("user", "二")
        self.assertEqual(db.message_pin_targets(self.cid, [a["id"]]), [a["id"]])

    def test_only_messages_outside_the_window_go_into_the_block(self):
        old = self._say("user", "伴娘叫小周，穿绿裙子")
        kept = self._say("user", "还在窗口里的话")
        db.message_pins_set(self.cid, [old["id"], kept["id"]], True)
        start = int(db.message_get(kept["id"])["rowid"])
        block = main._pinned_message(self.cid, start)
        self.assertEqual(len(block), 1)
        self.assertIn("伴娘叫小周，穿绿裙子", block[0]["content"])
        self.assertNotIn("还在窗口里的话", block[0]["content"])
        self.assertIn("Morry：", block[0]["content"])

    def test_nothing_pinned_out_of_window_means_no_block(self):
        row = self._say("user", "一句")
        db.message_pins_set(self.cid, [row["id"]], True)
        self.assertEqual(main._pinned_message(self.cid, int(db.message_get(row["id"])["rowid"])), [])
        self.assertEqual(main._pinned_message(self.cid, 0), [])

    def test_block_sits_in_the_stable_prefix(self):
        old = self._say("user", "要记住的事")
        later = self._say("assistant", "嗯")
        db.message_pins_set(self.cid, [old["id"]], True)
        _, _, _, memory = main._chat_stable_message_parts(self.cid, int(db.message_get(later["id"])["rowid"]))
        self.assertTrue(any("要记住的事" in m["content"] for m in memory))

    def test_api_pin_unpin_and_limit(self):
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        client = TestClient(main.app)
        try:
            a = self._say("user", "甲")
            b = self._say("user", "乙")
            r = client.post("/api/pins", json={"chat_id": self.cid, "ids": [a["id"], b["id"]], "pinned": True})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(len(r.json()["pins"]), 2)
            ui = db.message_ui_list(self.cid, 10, None)["msgs"]
            self.assertTrue(all(m["pinned"] for m in ui if m["id"] in {a["id"], b["id"]}))
            r = client.post("/api/pins", json={"chat_id": self.cid, "ids": [a["id"]], "pinned": False})
            self.assertEqual([p["id"] for p in r.json()["pins"]], [b["id"]])
            big = self._say("user", "长" * (main.PIN_MAX_CHARS + 1))
            r = client.post("/api/pins", json={"chat_id": self.cid, "ids": [big["id"]], "pinned": True})
            self.assertEqual(r.status_code, 400)
            r = client.post("/api/pins", json={"chat_id": self.cid, "all": True, "pinned": False})
            self.assertEqual(r.json()["pins"], [])
        finally:
            main.app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()
