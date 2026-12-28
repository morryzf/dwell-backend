"""语气标记：小模型给要念的字加 [softly] 这种标记，服务器核对没改字再交给 ElevenLabs。"""

import asyncio
import json
import os
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, db, main


class TagCheckTest(unittest.TestCase):
    def test_keeps_tagged_text_that_only_adds_tags(self):
        spoken = "我在呢。今天累不累？"
        self.assertEqual(main._tts_tag_check(spoken, "[softly] 我在呢。[gently] 今天累不累？"),
                         "[softly] 我在呢。[gently] 今天累不累？")
        self.assertEqual(main._tts_tag_check(spoken, "```\n<speak>[warmly] 我在呢。今天累不累？</speak>\n```"),
                         "[warmly] 我在呢。今天累不累？")

    def test_refuses_changed_words_chinese_tags_and_too_many(self):
        spoken = "我在呢。今天累不累？"
        self.assertIsNone(main._tts_tag_check(spoken, "[softly] 我一直在呢。今天累不累？"))
        self.assertIsNone(main._tts_tag_check(spoken, "[轻声] 我在呢。今天累不累？"))
        self.assertIsNone(main._tts_tag_check(spoken, "[a] 我[b]在[c]呢[d]。[e]今天累不累？"))
        self.assertIsNone(main._tts_tag_check(spoken, ""))


class TagFlowTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"tts-tags-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        db.setting_set(main.TTS_CONFIG_KEY, json.dumps({
            "voices": [{"id": "v", "name": "Cloudy", "voice_id": "adam"}], "active_voice_id": "v",
            "model_id": "eleven_v4", "read_mode": "plain",
        }))
        db.provider_upsert("p1", "Small", "https://example.com", None)
        self.models = mock.patch.object(db, "provider_model_list",
                                        lambda pid="": [{"model_id": "haiku", "provider_id": "p1"}])
        self.models.start()
        self.client = TestClient(main.app)
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        self.cache = Path(self.path + "-cache")
        self.cache_dir = mock.patch.object(main, "TTS_CACHE_DIR", self.cache)
        self.cache_dir.start()

    def tearDown(self):
        self.models.stop()
        self.cache_dir.stop()
        main.app.dependency_overrides.pop(auth.require_auth, None)
        db.DB_PATH = self.previous_path
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)
        for path in sorted(self.cache.rglob("*"), reverse=True) if self.cache.exists() else []:
            path.unlink() if path.is_file() else path.rmdir()
        if self.cache.exists():
            self.cache.rmdir()

    def test_settings_round_trip_and_validation(self):
        r = self.client.post("/api/tts/config", json={"tag_provider_id": "p1", "tag_model_id": "haiku",
                                                      "tag_note": "温柔，偶尔坏笑"})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual((body["tag_model_id"], body["tag_note"], body["tags_supported"]), ("haiku", "温柔，偶尔坏笑", True))
        self.assertTrue(any(item["model_id"] == "haiku" for item in body["tag_models"]))
        self.assertEqual(self.client.post("/api/tts/config", json={"tag_provider_id": "nope",
                                                                   "tag_model_id": "haiku"}).status_code, 400)
        self.client.post("/api/tts/config", json={"tag_model_id": ""})
        self.assertEqual(main._tts_tagger()["tag_provider_id"], "")

    def test_old_models_and_no_tagger_read_the_text_as_is(self):
        called = mock.AsyncMock(return_value="[softly] 晚安。")
        with mock.patch.object(main, "_memory_completion", called):
            self.assertEqual(asyncio.run(main._tts_tag(main._tts_config(), "晚安。", "chat")), "晚安。")
            main._tts_tagger_set({"tag_provider_id": "p1", "tag_model_id": "haiku"})
            cfg = main._tts_config() | {"model_id": "eleven_multilingual_v2"}
            self.assertEqual(asyncio.run(main._tts_tag(cfg, "晚安。", "chat")), "晚安。")
        called.assert_not_called()

    def test_tagger_sees_scene_heard_and_written_and_bad_answers_fall_back(self):
        main._tts_tagger_set({"tag_provider_id": "p1", "tag_model_id": "haiku", "tag_note": "很温柔"})
        seen = {}

        async def answer(provider, model_id, system, user):
            seen.update(model=model_id, system=system, user=user)
            return "[sighs] 好吧。[softly] 晚安。"

        with mock.patch.object(main, "_memory_completion", answer):
            out = asyncio.run(main._tts_tag(main._tts_config(), "好吧。晚安。", "chat",
                                            written="*叹气* 好吧。晚安。", heard="我要睡啦"))
        self.assertEqual(out, "[sighs] 好吧。[softly] 晚安。")
        self.assertEqual(seen["model"], "haiku")
        for part in ("<heard>我要睡啦</heard>", "<voice>很温柔</voice>", "<written>*叹气* 好吧。晚安。</written>",
                     "<speak>好吧。晚安。</speak>"):
            self.assertIn(part, seen["user"])
        self.assertIn("Never put actions", seen["system"])
        self.assertEqual(main._tts_tag_public(main._tts_config())["tag_last"], "[sighs] 好吧。[softly] 晚安。")

        with mock.patch.object(main, "_memory_completion", mock.AsyncMock(return_value="[softly] 好吧好吧。晚安。")):
            self.assertEqual(asyncio.run(main._tts_tag(main._tts_config(), "好吧。晚安。", "chat")), "好吧。晚安。")
        self.assertEqual(main._tts_tag_public(main._tts_config())["tag_last_note"], "改了字，没用上")
        with mock.patch.object(main, "_memory_completion", mock.AsyncMock(side_effect=RuntimeError("boom"))):
            self.assertEqual(asyncio.run(main._tts_tag(main._tts_config(), "好吧。晚安。", "chat")), "好吧。晚安。")

    def test_chat_voice_is_tagged_once_and_cached(self):
        main._tts_tagger_set({"tag_provider_id": "p1", "tag_model_id": "haiku"})
        chat = db.chat_add("c")
        db.chat_switch(chat["id"])
        db.message_add(chat["id"], "user", "今天好累")
        reply = db.message_add(chat["id"], "assistant", "*摸摸头* 辛苦啦。早点睡。")
        rendered = []

        async def render(cfg, spoken, path):
            rendered.append(spoken)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"mp3")

        tagger = mock.AsyncMock(return_value="[tenderly] 辛苦啦。早点睡。")
        with mock.patch.object(main, "_tts_render", render), mock.patch.object(main, "_memory_completion", tagger), \
                mock.patch.object(main.db, "chat_assistant", lambda chat_id: db.DEFAULT_ASSISTANT):
            for _ in range(2):
                r = self.client.get(f"/api/tts/messages/{reply['id']}")
                self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(rendered, ["[tenderly] 辛苦啦。早点睡。"])
        self.assertEqual(tagger.await_count, 1)
        self.assertIn("<heard>今天好累</heard>", tagger.await_args.args[3])
        self.assertIn("<written>*摸摸头* 辛苦啦。早点睡。</written>", tagger.await_args.args[3])


if __name__ == "__main__":
    unittest.main()
