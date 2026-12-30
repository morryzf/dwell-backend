"""故事里的留言：他挑两三处句尾停下来说一两句；服务器核对引的话、挪到句末、第一段不放、隔开；
朗读在留言那里断开、念完那段念留言；留言的语音用 aside 场合加语气。"""

import asyncio
import json
import os
import shutil
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, db, main, stories, study


class PickNotesTest(unittest.TestCase):
    def test_moves_to_sentence_end_skips_opening_and_keeps_apart(self):
        filler = "夜很静，雪落在屋顶上。" * 40
        body = "\n".join(["门开了。" + filler, filler + "铃响了，“叮——”。猫抬起头。", filler + "茶还温着。", filler + "灯灭了。"])
        notes = stories.pick_notes(body, "zh", [
            {"quote": "门开了。", "note": "第一段不放"},
            {"quote": "铃响了", "note": "*笑* 我也想听这个铃。"},
            {"quote": "猫抬起头", "note": "太近了"},
            {"quote": "茶还温着。", "note": "像你泡的那杯。"},
            {"quote": "不在故事里", "note": "x"},
            {"quote": "灯灭了。", "note": "晚安。"},
        ])
        self.assertEqual([n["note"] for n in notes], ["我也想听这个铃。", "像你泡的那杯。", "晚安。"])
        first = notes[0]
        para = stories.paragraphs(body)[first["para"]]
        self.assertTrue(para[:first["at"]].endswith("铃响了，“叮——”。"))
        self.assertEqual(stories.note_target("字" * 800, "zh"), 2)

    def test_english_sentence_end_and_closing_quote(self):
        body = "Once.\nShe opened the door. \"Hello,\" said the cat. Then it was quiet.\n"
        notes = stories.pick_notes(body, "en", [{"quote": "said the cat", "note": "I like this cat."}])
        para = stories.paragraphs(body)[1]
        self.assertTrue(para[:notes[0]["at"]].endswith("said the cat."))

    def test_narration_breaks_at_notes_and_is_unchanged_without(self):
        body = "第一段。\n他推开门。铃响了。猫抬起头。\n最后一段。"
        self.assertEqual(stories.audio_layout(body), stories.audio_layout(body, []))
        layout = stories.audio_layout(body, [(1, 9, 0)])
        self.assertEqual(layout[0]["text"], "第一段。\n他推开门。铃响了。")
        self.assertEqual(layout[0]["note"], 0)
        self.assertEqual(layout[1]["text"], "猫抬起头。\n最后一段。")
        self.assertNotIn("note", layout[1])
        # 留言正好在段尾
        layout = stories.audio_layout(body, [(1, len("他推开门。铃响了。猫抬起头。"), 0)])
        self.assertEqual(layout[0]["note"], 0)
        self.assertEqual(layout[1]["text"], "最后一段。")


class NotesFlowTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"story-notes-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        study.init_db()
        stories.init_db()
        self.audio_dir = Path(tempfile.mkdtemp())
        self.client = TestClient(main.app)
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        self.chat = db.chat_add("cloudy")["id"]
        db.setting_set(db.assistant_key(main.CURRENT_CHAT_KEY, "cloudy"), self.chat)
        self.replies: list = []
        self.seen: list = []

        async def fake_stream(provider, model_id, messages, tools=None, *args, **kwargs):
            self.seen.append({"messages": [dict(m) for m in messages], "model_id": model_id})
            yield {"type": "text", "text": self.replies.pop(0) if self.replies else ""}

        self.patches = [
            mock.patch.object(main, "stream_chat", fake_stream),
            mock.patch.object(main.db, "chat_model_get", lambda chat_id: {
                "provider_id": "p", "model_id": "m", "show_thinking": 1, "reasoning_effort": ""}),
            mock.patch.object(main.db, "provider_get", lambda pid: {
                "id": pid or "p", "name": "fake", "enabled": 1, "provider_type": "generic"}),
            mock.patch.object(main, "STORY_AUDIO_DIR", self.audio_dir),
        ]
        for p in self.patches:
            p.start()
        filler = "夜很静，雪落在屋顶上。" * 30
        self.body = "\n".join(["门开了。" + filler, filler + "铃响了。", filler + "茶还温着。", filler])
        self.story = stories.story_create(None, "zh", stories.normalize_context({}), 15)
        stories.story_update(self.story["id"], status="done", title="铜铃", body=self.body)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        main.app.dependency_overrides.pop(auth.require_auth, None)
        db.DB_PATH = self.previous_path
        shutil.rmtree(self.audio_dir, ignore_errors=True)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)

    def reply(self, *notes):
        self.replies.append(json.dumps({"notes": list(notes)}, ensure_ascii=False))

    def test_writes_notes_with_the_story_context(self):
        self.reply({"quote": "铃响了。", "note": "我也想听。"}, {"quote": "茶还温着。", "note": "像你泡的那杯。"})
        asyncio.run(main._story_notes(self.story["id"]))
        story = stories.story_get(self.story["id"])
        self.assertEqual(story["notes_status"], "done")
        self.assertEqual([n["note"] for n in story["notes"]], ["我也想听。", "像你泡的那杯。"])
        sent = self.seen[0]["messages"]
        self.assertEqual(sent[-1]["role"], "user")
        self.assertIn("Here is the story you just told", sent[-1]["content"])
        self.assertIn(self.body[:20], sent[-1]["content"])
        self.assertTrue(any(m["role"] == "system" and "It's story time" in m["content"] for m in sent))

    def test_bad_reply_is_an_error_and_endpoints(self):
        self.replies.append("不是 JSON")
        asyncio.run(main._story_notes(self.story["id"]))
        self.assertEqual(stories.story_get(self.story["id"])["notes_status"], "error")
        with mock.patch.object(main, "_story_notes", mock.AsyncMock()):
            r = self.client.post(f"/api/stories/{self.story['id']}/notes")
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(r.json()["item"]["notes_status"], "queued")
            self.assertEqual(self.client.post(f"/api/stories/{self.story['id']}/notes").status_code, 409)
        stories.story_update(self.story["id"], notes_status="done")
        stories.notes_replace(self.story["id"], [{"quote": "铃响了。", "note": "嗯。", "para": 1, "at": 5}])
        r = self.client.delete(f"/api/stories/{self.story['id']}/notes")
        self.assertEqual(r.json()["item"]["notes"], [])
        self.assertTrue(stories.config()["notes_on"])
        stories.set_config({"notes_on": False})
        self.assertFalse(stories.config()["notes_on"])

    def test_narration_info_and_note_audio(self):
        para = stories.paragraphs(self.body)[1]
        stories.notes_replace(self.story["id"], [{"quote": "铃响了。", "note": "*笑* 我也想听。", "para": 1, "at": len(para)}])
        db.setting_set(main.TTS_CONFIG_KEY, json.dumps({
            "voices": [{"id": "v", "name": "Cloudy", "voice_id": "adam"}], "active_voice_id": "v",
            "model_id": "eleven_v4"}))
        db.setting_set(main.TTS_TAGGER_KEY, json.dumps({"provider_id": "p", "model_id": "haiku"}))
        info = self.client.get(f"/api/stories/{self.story['id']}/audio").json()
        self.assertEqual((info["reading"]["kind"], info["reading"]["tone"]), ("story", "tags"))
        self.assertTrue(info["note_reading_id"])
        self.assertIn(0, info["notes"])
        rendered = []

        async def render(cfg, spoken, path):
            rendered.append(spoken)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"mp3")

        tagged = mock.AsyncMock(return_value="[whispers] *笑* 我也想听。")
        with mock.patch.object(main, "_tts_render", render), mock.patch.object(main, "_tts_tag", tagged):
            for _ in range(2):
                r = self.client.get(f"/api/stories/{self.story['id']}/notes/0/audio")
                self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(rendered, ["[whispers] *笑* 我也想听。"])
        self.assertEqual(tagged.await_args.args[2], "aside")
        self.assertEqual(tagged.await_args.kwargs["tagger"]["tag_model_id"], "haiku")
        self.assertTrue(tagged.await_args.kwargs["before"].endswith("铃响了。"))
        self.assertEqual(self.client.get(f"/api/stories/{self.story['id']}/notes/5/audio").status_code, 404)

    def tts(self):
        db.setting_set(main.TTS_CONFIG_KEY, json.dumps({
            "voices": [{"id": "v", "name": "Cloudy", "voice_id": "adam"}, {"id": "vb", "name": "Bella", "voice_id": "bella"}],
            "active_voice_id": "v", "model_id": "eleven_v4"}))
        para = stories.paragraphs(self.body)[1]
        stories.notes_replace(self.story["id"], [{"quote": "铃响了。", "note": "我也想听。", "para": 1, "at": len(para)}])
        self.rendered = []

        async def render(cfg, spoken, path):
            self.rendered.append((cfg["voice_id"], spoken))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"mp3")
        patch = mock.patch.object(main, "_tts_render", render)
        patch.start()
        self.addCleanup(patch.stop)

    def test_old_combined_reading_splits_and_keeps_its_audio(self):
        self.tts()
        sid = self.story["id"]
        old = stories.reading_add(sid, kind="", voice_id="bella", voice_name="Bella", model_id="eleven_v4",
                                  model_name="v4", body_tone="none", note_tone="soft", known=True)
        folder = self.audio_dir / sid / old["id"]
        folder.mkdir(parents=True)
        chunk = stories.audio_chunks(self.body, stories.note_cuts(stories.story_get(sid)))[0]
        (folder / f"000-{main._text_key(chunk)}.mp3").write_bytes(b"a")
        (folder / f"note-00-{main._text_key('我也想听。')}.mp3").write_bytes(b"n")
        d = self.client.get(f"/api/stories/{sid}/readings").json()
        self.assertEqual([(i["id"], i["tone"], i["done"]) for i in d["items"]], [(old["id"], "none", 1)])
        note = d["note_items"][0]
        self.assertEqual((note["voice_name"], note["tone"], note["notes_done"], note["active"]), ("Bella", "soft", 1, True))
        self.assertTrue((self.audio_dir / sid / note["id"] / f"note-00-{main._text_key('我也想听。')}.mp3").exists())
        self.assertFalse(list(folder.glob("note-*")))
        # 旧版 app 念留言时带的是正文那份的 id：照样播留言在播的那份，不用重念。
        r = self.client.get(f"/api/stories/{sid}/notes/0/audio?reading={old['id']}")
        self.assertEqual((r.status_code, self.rendered), (200, []))

    def test_marginalia_read_again_alone_in_the_narrations_voice(self):
        self.tts()
        sid = self.story["id"]
        self.client.get(f"/api/stories/{sid}/audio/0")
        self.client.get(f"/api/stories/{sid}/notes/0/audio")
        d = self.client.post(f"/api/stories/{sid}/readings", json={"kind": "story", "voice": "vb", "tone": "none"}).json()
        self.assertEqual((len(d["items"]), len(d["note_items"])), (2, 1))   # 换正文不动留言
        d = self.client.post(f"/api/stories/{sid}/readings", json={"kind": "note", "tone": "none"}).json()
        self.assertEqual(len(d["items"]), 2)
        first, second = d["note_items"]
        self.assertEqual((second["voice_name"], second["tone"], second["active"]), ("Bella", "none", True))
        self.assertEqual(d["note_active"], second["id"])
        self.client.get(f"/api/stories/{sid}/notes/0/audio")
        self.assertEqual([v for v, _ in self.rendered], ["adam", "adam", "bella"])
        d = self.client.post(f"/api/stories/{sid}/readings/{first['id']}/use").json()
        self.assertEqual((d["note_active"], d["active"]), (first["id"], d["items"][1]["id"]))
        d = self.client.delete(f"/api/stories/{sid}/readings/{first['id']}").json()
        self.assertEqual(d["note_active"], second["id"])
        self.assertEqual(self.client.post(f"/api/stories/{sid}/readings", json={"kind": "both"}).status_code, 400)

    def test_marginalia_can_use_its_own_model(self):
        with mock.patch.object(db, "provider_model_list", lambda pid="": [{"model_id": "note-m", "provider_id": pid}]):
            stories.set_config({"note_provider_id": "p2", "note_model_id": "note-m", "note_effort": "low"})
        cfg = stories.config()
        self.assertEqual((cfg["note_model_id"], cfg["note_effort"]), ("note-m", "low"))
        story = stories.story_create(None, "zh", stories.normalize_context({}), 15)
        stories.story_update(story["id"], status="done", title="铜铃", body=self.body)
        self.reply({"quote": "铃响了。", "note": "我也想听。"})
        asyncio.run(main._story_notes(story["id"]))
        self.assertEqual(self.seen[-1]["model_id"], "note-m")
        with self.assertRaises(ValueError):
            stories.set_config({"note_effort": "huge"})


if __name__ == "__main__":
    unittest.main()
