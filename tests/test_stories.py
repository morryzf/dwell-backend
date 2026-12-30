"""睡前故事：投稿箱的先后、每张纸条自己选上下文、照预算塞、先构思再写、按段朗读。"""

import asyncio
import json
import shutil
import os
import unittest
import uuid
from datetime import datetime, timedelta
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, db, main, stories, study


class StoryTestBase(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"stories-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        study.init_db()
        stories.init_db()
        self.client = TestClient(main.app)
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        self.chat = db.chat_add("cloudy")["id"]
        db.setting_set(db.assistant_key(main.CURRENT_CHAT_KEY, "cloudy"), self.chat)
        # 写完自动排版头：这里只测故事，画室另有 test_story_art.py。
        self.paint_maybe = mock.patch.object(main, "_story_paint_maybe", mock.AsyncMock())
        self.paint_maybe.start()
        # 小物件另有 test_story_spots.py。
        self.spots_maybe = mock.patch.object(main, "_story_spots_maybe", mock.AsyncMock())
        self.spots_maybe.start()

    def tearDown(self):
        self.paint_maybe.stop()
        self.spots_maybe.stop()
        main.app.dependency_overrides.pop(auth.require_auth, None)
        db.DB_PATH = self.previous_path
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)


class SettingsTest(StoryTestBase):
    def test_defaults_and_validation(self):
        cfg = self.client.get("/api/stories/settings").json()
        self.assertEqual((cfg["language"], cfg["minutes"], cfg["budget"]), ("zh", 15, 24000))
        self.assertEqual(cfg["context"]["voice"], True)
        self.assertEqual(cfg["context"]["recent"], False)
        r = self.client.post("/api/stories/settings", json={"language": "en", "minutes": 20, "budget": 30000,
                                                             "context": {"recent": True, "summary": False}})
        self.assertEqual(r.status_code, 200)
        cfg = r.json()
        self.assertEqual((cfg["language"], cfg["minutes"], cfg["budget"]), ("en", 20, 30000))
        self.assertTrue(cfg["context"]["recent"])
        self.assertFalse(cfg["context"]["summary"])
        self.assertTrue(cfg["context"]["voice"])
        for bad in ({"minutes": 2}, {"budget": 5000}, {"language": "fr"}):
            self.assertEqual(self.client.post("/api/stories/settings", json=bad).status_code, 400)

    def test_length_follows_minutes_and_language(self):
        self.assertEqual(stories.target_length("zh", 15), 3000)
        self.assertEqual(stories.target_length("en", 15), 2000)
        self.assertEqual(stories.target_length("zh", 10), 2000)

    def test_book_chip_needs_a_book(self):
        self.assertEqual(stories.normalize_context({"book": False, "book_id": "x"})["book_id"], "")
        self.assertEqual(stories.normalize_context({"book": True, "book_id": "x"})["book_id"], "x")


class SlipTest(StoryTestBase):
    def test_a_slip_carries_its_own_settings(self):
        stories.set_config({"minutes": 20, "body_tone": "soft"})
        slip = self.client.post("/api/stories/slips", json={"text": "灯塔", "settings": {"minutes": 30}}).json()["item"]
        self.assertEqual((slip["settings"]["minutes"], slip["settings"]["body_tone"]), (30, "soft"))
        # 投进去以后改默认，纸条不跟着变。
        stories.set_config({"minutes": 10, "body_tone": "none", "spots_on": False})
        slip = stories.slip_get(slip["id"])
        self.assertEqual((slip["settings"]["minutes"], slip["settings"]["body_tone"], slip["settings"]["spots_on"]),
                         (30, "soft", True))
        r = self.client.put(f"/api/stories/slips/{slip['id']}", json={"settings": {"note_tone": "none", "effort": "low"}})
        self.assertEqual((r.json()["item"]["settings"]["note_tone"], r.json()["item"]["settings"]["minutes"]), ("none", 30))
        for bad in ({"minutes": 99}, {"body_tone": "loud"}, {"effort": "huge"}, {"chat_id": "nope"}):
            self.assertEqual(self.client.put(f"/api/stories/slips/{slip['id']}", json={"settings": bad}).status_code, 400)
        # 讲的时候照纸条那套。
        with mock.patch.object(main, "_story_start"), \
                mock.patch.object(main.db, "chat_model_get", lambda chat_id: {"provider_id": "p", "model_id": "m"}), \
                mock.patch.object(main.db, "provider_get", lambda pid: {"id": "p", "enabled": 1}):
            r = self.client.post("/api/stories/tell", json={"slip_id": slip["id"]})
            self.assertEqual(r.status_code, 200, r.text)
            story = r.json()["item"]
            self.assertEqual((story["minutes"], story["settings"]["effort"], story["settings"]["body_tone"]),
                             (30, "low", "soft"))
            # 箱子空了：用默认那套。
            stories.story_update(story["id"], status="done")
            story = self.client.post("/api/stories/tell", json={}).json()["item"]
        self.assertEqual((story["minutes"], story["settings"]["body_tone"], story["settings"]["spots_on"]),
                         (10, "none", False))

    def test_old_slips_take_the_current_defaults(self):
        path = os.path.abspath(f"stories-old-{uuid.uuid4().hex}.sqlite3")
        self.addCleanup(lambda: [os.remove(path + x) for x in ("", "-wal", "-shm") if os.path.exists(path + x)])
        db.DB_PATH = path
        db.init_db()
        with db.conn() as cx:
            cx.execute("CREATE TABLE story_slips (id TEXT PRIMARY KEY, text TEXT NOT NULL DEFAULT '', "
                       "language TEXT NOT NULL DEFAULT 'zh', context TEXT NOT NULL DEFAULT '{}', "
                       "pinned INTEGER NOT NULL DEFAULT 0, story_id TEXT NOT NULL DEFAULT '', "
                       "made INTEGER NOT NULL, updated INTEGER NOT NULL)")
            cx.execute("INSERT INTO story_slips (id,text,made,updated) VALUES ('s1','灯塔',1,1)")
        db.setting_set("story_minutes", "25")
        stories.init_db()
        db.setting_set("story_minutes", "12")
        self.assertEqual(stories.slip_get("s1")["settings"]["minutes"], 25)

    def test_box_order_pinned_first_then_oldest(self):
        a = self.client.post("/api/stories/slips", json={"text": "一只想看海的灯塔"}).json()["item"]
        b = self.client.post("/api/stories/slips", json={"text": "a fox who collects buttons", "language": "en",
                                                          "context": {"recent": True}}).json()["item"]
        self.assertEqual(a["language"], "zh")
        self.assertEqual(b["language"], "en")
        self.assertTrue(b["context"]["recent"])
        self.assertTrue(b["context"]["voice"])          # 没写的板块照默认
        self.assertEqual(stories.next_slip()["id"], a["id"])
        self.client.put(f"/api/stories/slips/{b['id']}", json={"pinned": True})
        self.assertEqual(stories.next_slip()["id"], b["id"])
        self.assertEqual(self.client.post("/api/stories/slips", json={"text": "  "}).status_code, 400)
        self.assertEqual(self.client.delete(f"/api/stories/slips/{a['id']}").status_code, 200)
        self.assertEqual([s["id"] for s in self.client.get("/api/stories/slips").json()["items"]], [b["id"]])

    def test_new_slips_take_the_defaults_from_settings(self):
        self.client.post("/api/stories/settings", json={"language": "en", "context": {"memory": True}})
        slip = self.client.post("/api/stories/slips", json={"text": "rain"}).json()["item"]
        self.assertEqual(slip["language"], "en")
        self.assertTrue(slip["context"]["memory"])


class BudgetTest(unittest.TestCase):
    def test_fixed_parts_over_budget_are_refused_not_squeezed(self):
        plan = stories.plan_budget(12000, {"rules": 500, "summary": 9000}, None, memory=True)
        self.assertFalse(plan["ok"])
        self.assertIn("超过预算", plan["detail"])

    def test_recent_fills_newest_first_and_counts_what_was_dropped(self):
        rows = [{"content": f"line {i} " + "字" * 1000, "made": i} for i in range(30)]
        plan = stories.plan_budget(12000, {"rules": 1000}, rows, memory=False)
        self.assertTrue(plan["ok"])
        self.assertGreater(plan["recent_dropped"], 0)
        self.assertEqual(plan["recent_kept"] + plan["recent_dropped"], 30)
        self.assertEqual(plan["recent_rows"][-1]["content"], rows[-1]["content"])
        self.assertLessEqual(plan["total"], 12000)


class AudioChunkTest(unittest.TestCase):
    def test_first_chunk_is_short_and_none_is_too_long(self):
        body = "\n\n".join(["很久很久以前，" + "月亮慢慢升起来。" * 30 for _ in range(8)])
        chunks = stories.audio_chunks(body)
        self.assertLessEqual(len(chunks[0]), stories.AUDIO_CHUNK_CHARS)
        self.assertTrue(all(len(c) <= stories.AUDIO_CHUNK_CHARS for c in chunks))
        self.assertEqual("".join(c.replace("\n", "") for c in chunks), body.replace("\n", ""))

    def test_short_paragraphs_are_grouped(self):
        body = "\n\n".join(["Once upon a time."] * 40)
        chunks = stories.audio_chunks(body)
        self.assertLess(len(chunks), 40)
        self.assertLessEqual(len(chunks[0]), stories.AUDIO_FIRST_CHUNK_CHARS)


class TellTest(StoryTestBase):
    def setUp(self):
        super().setUp()
        self.rounds = []
        self.seen = []

        async def fake_stream(provider, model_id, messages, tools=None, *args, **kwargs):
            self.seen.append({"messages": messages, "tools": tools, **kwargs})
            for event in (self.rounds.pop(0) if self.rounds else []):
                yield event

        self.patches = [
            mock.patch.object(main, "stream_chat", fake_stream),
            mock.patch.object(main.db, "chat_model_get", lambda chat_id: {
                "provider_id": "p", "model_id": "m", "show_thinking": 1, "reasoning_effort": ""}),
            mock.patch.object(main.db, "provider_get", lambda pid: {
                "id": "p", "name": "fake", "enabled": 1, "provider_type": "generic"}),
            mock.patch.object(main, "_story_start", lambda story_id: self.started.append(story_id)),
        ]
        self.started = []
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        super().tearDown()

    def _outline(self, title="灯塔看海", headpiece="a lighthouse lends its lamp to a moth"):
        return [{"type": "text", "text": json.dumps({"title": title, "synopsis": "灯塔终于看见了海",
                                                      "outline": "灯塔、海鸥\n1. ...", "headpiece": headpiece},
                                                     ensure_ascii=False)}]

    def _tell(self, **payload):
        r = self.client.post("/api/stories/tell", json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        story_id = r.json()["item"]["id"]
        asyncio.run(main._story_run(story_id))
        return stories.story_get(story_id)

    def test_tells_the_next_slip_outline_then_story(self):
        db.diary_add("2026-12-24", "SECRET DIARY LINE", locked=True)
        slip = stories.slip_add({"text": "一只想看海的灯塔"})
        self.rounds = [self._outline(), [{"type": "text", "text": "很久很久以前，"}, {"type": "text", "text": "有一座灯塔。"}]]
        story = self._tell()
        self.assertEqual(story["status"], "done", story["error"])
        self.assertEqual(story["title"], "灯塔看海")
        self.assertEqual(story["body"], "很久很久以前，有一座灯塔。")
        self.assertEqual(story["headpiece"], "a lighthouse lends its lamp to a moth")
        self.assertEqual(stories.slip_get(slip["id"])["story_id"], story["id"])
        self.assertIsNone(stories.next_slip())
        prompt = self.seen[0]["messages"][-1]["content"]
        self.assertIn("一只想看海的灯塔", prompt)
        self.assertIn("about 3000 Chinese characters", self.seen[0]["messages"][-2]["content"])
        self.assertIn("Here is your plan", self.seen[1]["messages"][-1]["content"])
        # 他的日记不进故事。
        self.assertNotIn("SECRET DIARY LINE", json.dumps([s["messages"] for s in self.seen], ensure_ascii=False))
        self.assertIsNone(self.seen[0]["tools"])
        self.assertEqual(story["report"]["chips"], ["voice", "summary"])

    def test_empty_box_uses_the_defaults_and_he_picks(self):
        self.client.post("/api/stories/settings", json={"language": "en"})
        self.rounds = [self._outline(title="The Button Fox"), [{"type": "text", "text": "Once upon a time."}]]
        story = self._tell()
        self.assertEqual(story["language"], "en")
        self.assertEqual(story["slip_id"], "")
        prompt = self.seen[0]["messages"][-1]["content"]
        self.assertIn("The story box is empty", prompt)
        self.assertIn("about 2000 words", self.seen[0]["messages"][-2]["content"])

    def test_recent_chat_and_memory_search_when_the_slip_asks(self):
        msg = db.message_add(self.chat, "user", "今天看见一只橘猫在晒太阳")
        slip = stories.slip_add({"text": "讲讲那只猫", "context": {"recent": True, "memory": True}})
        self.rounds = [
            [{"type": "tool_calls", "calls": [{"id": "c1", "name": "DwellMemorySearch",
                                               "arguments": json.dumps({"query": "猫"})}]}],
            self._outline(),
            [{"type": "text", "text": "橘猫睡着了。"}],
        ]
        with mock.patch.object(main, "_memory_search_tool", mock.AsyncMock(return_value='{"items": []}')) as search:
            story = self._tell(slip_id=slip["id"])
        self.assertEqual(story["status"], "done", story["error"])
        search.assert_awaited_once()
        self.assertEqual(self.seen[0]["tools"], [main.MEMORY_SEARCH_TOOL])
        user = [m for m in self.seen[0]["messages"] if m["role"] == "user"][0]
        self.assertIn("今天看见一只橘猫在晒太阳", user["content"])
        self.assertEqual(story["report"]["recent_kept"], 1)
        self.assertIn("memory", story["report"]["parts"])
        self.assertTrue(msg)

    def test_one_at_a_time_and_retry_after_an_error(self):
        stories.slip_add({"text": "x"})
        stories.slip_add({"text": "y"})
        first = self.client.post("/api/stories/tell", json={}).json()["item"]
        self.assertEqual(self.client.post("/api/stories/tell", json={}).status_code, 409)
        self.rounds = [[{"type": "text", "text": "not json"}]]
        asyncio.run(main._story_run(first["id"]))
        self.assertEqual(stories.story_get(first["id"])["status"], "error")
        self.assertEqual(self.client.post(f"/api/stories/{first['id']}/retry").status_code, 200)
        self.rounds = [self._outline(), [{"type": "text", "text": "好了。"}]]
        asyncio.run(main._story_run(first["id"]))
        self.assertEqual(stories.story_get(first["id"])["status"], "done")
        # 删掉这篇，用过的纸条一起走，另一张还在箱子里。
        self.assertEqual(self.client.delete(f"/api/stories/{first['id']}").status_code, 200)
        self.assertEqual([s["text"] for s in stories.slip_list(include_used=True)], ["y"])

    def _plan_outline(self, title, **extra):
        return [{"type": "text", "text": json.dumps({"title": title, "synopsis": "s", "outline": "o",
                                                      "headpiece": "h", **extra}, ensure_ascii=False)}]

    def test_picked_tags_go_to_him_with_their_notes(self):
        self.client.post("/api/stories/settings", json={"notes_on": False})
        r = self.client.post("/api/stories/slips", json={"text": "a lighthouse",
                                                         "plan": {"tags": ["eerie", "mystery", "nope"]}})
        self.assertEqual(r.json()["item"]["plan"]["tags"], ["mystery", "eerie"])
        self.rounds = [self._plan_outline("The Lamp"), [{"type": "text", "text": "Once."}]]
        story = self._tell()
        self.assertEqual((story["tags"], story["tags_auto"]), (["mystery", "eerie"], False))
        prompt = self.seen[0]["messages"][-1]["content"]
        self.assertIn("[What Morry would like tonight] Mystery, Eerie. Blend them into one story.", prompt)
        self.assertIn("Eerie: strange and a little frightening is fine; no gore.", prompt)
        self.assertNotIn('"kinds"', prompt)
        self.assertNotIn("settles", json.dumps([m["messages"] for m in self.seen]))

    def test_without_tags_he_picks_and_says_which(self):
        self.client.post("/api/stories/settings", json={"notes_on": False})
        stories.slip_add({"text": "anything"})
        self.rounds = [self._plan_outline("The Fox", kinds=["fairy tale", "Comedy", "Opera"]),
                       [{"type": "text", "text": "Once."}]]
        story = self._tell()
        self.assertIn("Choose one yourself", self.seen[0]["messages"][-1]["content"])
        self.assertIn('"kinds"', self.seen[0]["messages"][-1]["content"])
        self.assertEqual((story["tags"], story["tags_auto"]), (["fairy_tale", "comedy"], True))
        self.assertIn("· Fairy tale, Comedy] The Fox", stories.catalog_text(stories.catalog()))
        # 重讲时他报的那几种不当成 Morry 选的。
        self.client.post(f"/api/stories/{story['id']}/retry")
        self.assertEqual(stories.story_get(story["id"])["tags"], [])

    def test_a_serial_keeps_notes_and_picks_up_where_it_stopped(self):
        self.client.post("/api/stories/settings", json={"notes_on": False})
        self.assertEqual(self.client.post("/api/stories/slips", json={
            "text": "x", "plan": {"serial": True, "nights": 9}}).status_code, 400)
        stories.slip_add({"text": "a long one", "plan": {"serial": True, "nights": 3, "tags": ["adventure"]}})
        self.rounds = [self._plan_outline("Night One", notes="PLAN NOTES"), [{"type": "text", "text": "BODY ONE"}],
                       [{"type": "text", "text": "NOTES AFTER ONE"}]]
        first = self._tell()
        self.assertEqual((first["series_id"], first["part"], first["nights"]), (first["id"], 1, 3))
        ask = self.seen[0]["messages"][-1]["content"]
        self.assertIn("This is the first night of a serial, about 3 nights.", ask)
        self.assertIn("roughly how it spreads over 3 nights", ask)
        self.assertIn("BODY ONE", self.seen[2]["messages"][-1]["content"])
        self.assertEqual(stories.series_notes(first["id"]), "NOTES AFTER ONE")
        self.assertNotIn("series_notes", self.client.get(f"/api/stories/{first['id']}").json()["item"])

        stories.slip_add({"text": "more", "plan": {"continue_id": first["id"], "tags": ["adventure"]}})
        self.seen.clear()
        self.rounds = [self._plan_outline("Night Two"), [{"type": "text", "text": "BODY TWO"}],
                       [{"type": "text", "text": "NOTES AFTER TWO"}]]
        second = self._tell()
        self.assertEqual((second["series_id"], second["part"], second["final"]), (first["id"], 2, False))
        self.assertEqual(second["series_title"], "Night One")
        ask = self.seen[0]["messages"][-1]["content"]
        self.assertIn("[Your private notes for this serial]\nNOTES AFTER ONE", ask)
        self.assertIn("[Last night's part (part 1), in full]\nNight One\n\nBODY ONE", ask)
        self.assertIn("Tonight is part 2 of 3. Pick up where the last part stopped.", ask)
        self.assertIn("(serial, part 1)", ask)

        # 从第一夜再接也接在最后一夜后面，不分叉；到第三夜就是最后一夜。
        stories.slip_add({"text": "end", "plan": {"continue_id": first["id"]}})
        self.seen.clear()
        self.rounds = [self._plan_outline("Night Three"), [{"type": "text", "text": "BODY THREE"}],
                       [{"type": "text", "text": "NOTES AFTER THREE"}]]
        third = self._tell()
        self.assertEqual((third["part"], third["final"]), (3, True))
        ask = self.seen[0]["messages"][-1]["content"]
        self.assertIn("Night Two\n\nBODY TWO", ask)
        self.assertNotIn("BODY ONE", ask)
        self.assertIn("This is the last part: bring the whole story to its end.", ask)

    def test_any_story_can_be_continued_and_the_final_part_asked_for(self):
        self.client.post("/api/stories/settings", json={"notes_on": False})
        stories.slip_add({"text": "short"})
        self.rounds = [self._plan_outline("Alone", kinds=["Fable"]), [{"type": "text", "text": "BODY"}]]
        first = self._tell()
        self.assertEqual(len(self.seen), 2)           # 不是长篇：不写笔记
        self.assertEqual(self.client.post("/api/stories/slips", json={
            "text": "x", "plan": {"continue_id": "nope"}}).status_code, 400)
        stories.slip_add({"text": "again", "plan": {"continue_id": first["id"], "final": True, "serial": True}})
        self.seen.clear()
        self.rounds = [self._plan_outline("Again", notes="FIRST NOTES"), [{"type": "text", "text": "BODY 2"}],
                       [{"type": "text", "text": "NOTES 2"}]]
        second = self._tell()
        self.assertEqual((second["part"], second["final"], second["nights"]), (2, True, 0))
        self.assertEqual(stories.story_get(first["id"])["part"], 1)
        ask = self.seen[0]["messages"][-1]["content"]
        self.assertIn("you have no notes for this serial yet", ask)
        self.assertIn("Tonight is part 2. This is the last part", ask)
        self.assertEqual(stories.series_notes(second["id"]), "NOTES 2")

    def test_too_much_context_is_refused_up_front(self):
        self.client.post("/api/stories/settings", json={"budget": 12000})
        stories.slip_add({"text": "x", "context": {"summary": True, "memory": True}})
        with mock.patch.object(main, "_chat_overview", lambda chat_id: "很长的摘要。" * 3000):
            r = self.client.post("/api/stories/tell", json={})
        self.assertEqual(r.status_code, 400)
        self.assertIn("超过预算", r.json()["detail"])

    def test_voice_takes_only_the_instructions_she_picked(self):
        a = db.instruction_upsert("", "温柔", "SPEAK SOFTLY")
        b = db.instruction_upsert("", "毒舌", "BE SNARKY")
        c = db.instruction_upsert("", "讲故事", "TELL IT SLOWLY")
        with db.conn() as cx:
            for n, item in enumerate((a, b, c)):
                cx.execute("UPDATE instruction_presets SET made=? WHERE id=?", (1000 + n, item["id"]))
        db.chat_instructions_set(self.chat, [a["id"], b["id"]])
        d = self.client.get("/api/stories/settings").json()
        self.assertEqual([i["name"] for i in d["instructions"]], ["温柔", "毒舌", "讲故事"])
        self.assertEqual(d["instructions"][0]["preview"], "SPEAK SOFTLY")
        self.assertEqual(sorted(d["chat_instruction_ids"]), sorted([a["id"], b["id"]]))
        self.assertIsNone(d["context"]["instruction_ids"])

        # 没挑过：跟着聊天里挂着的。
        self.rounds = [self._outline(), [{"type": "text", "text": "一。"}]]
        self._tell()
        system = json.dumps(self.seen[0]["messages"][:-1], ensure_ascii=False)
        self.assertIn("SPEAK SOFTLY", system)
        self.assertIn("BE SNARKY", system)
        self.assertNotIn("TELL IT SLOWLY", system)

        # 纸条上挑了两条（一条不在聊天里），按指令库的先后带。
        self.seen.clear()
        stories.slip_add({"text": "x", "context": {"instruction_ids": [c["id"], a["id"], "gone"]}})
        self.rounds = [self._outline(), [{"type": "text", "text": "二。"}]]
        self._tell()
        system = json.dumps(self.seen[0]["messages"][:-1], ensure_ascii=False)
        self.assertLess(system.index("SPEAK SOFTLY"), system.index("TELL IT SLOWLY"))
        self.assertNotIn("BE SNARKY", system)

        # 设置里的默认也能挑，新纸条跟着默认。
        self.client.post("/api/stories/settings", json={"context": {"instruction_ids": [b["id"]]}})
        self.assertEqual(stories.slip_add({"text": "y"})["context"]["instruction_ids"], [b["id"]])
        # 挑了零条：口吻这块就是空的。
        empty = self.client.post("/api/stories/preview", json={"context": {"instruction_ids": []}}).json()
        self.assertEqual(empty["parts"].get("voice", 0), 0)

    def test_settings_pick_a_chat_and_effort(self):
        other = db.chat_add("睡前那间", "cloudy")["id"]
        db.message_add(other, "user", "OTHER ROOM LINE")
        db.message_add(self.chat, "user", "CURRENT ROOM LINE")
        d = self.client.get("/api/stories/settings").json()
        self.assertEqual((d["chat_id"], d["effort"], d["story_chat_id"]), ("", "", self.chat))
        self.assertIn(other, [c["id"] for c in d["chats"]])
        self.assertEqual(self.client.post("/api/stories/settings", json={"chat_id": "nope"}).status_code, 400)
        d = self.client.post("/api/stories/settings", json={"chat_id": other, "effort": "low"}).json()
        self.assertEqual((d["story_chat_id"], d["effort"]), (other, "low"))
        slip = stories.slip_add({"text": "x", "context": {"recent": True}})
        self.rounds = [self._outline(), [{"type": "text", "text": "一。"}]]
        self._tell()
        prompt = self.seen[0]["messages"][-1]["content"]
        self.assertIn("OTHER ROOM LINE", prompt)
        self.assertNotIn("CURRENT ROOM LINE", prompt)
        self.assertEqual(self.seen[0]["reasoning_effort"], "low")
        # 选的那间删了，就回到当前那间。
        db.chat_del(other)
        self.assertEqual(self.client.get("/api/stories/settings").json()["story_chat_id"], self.chat)

    def test_preview_counts_each_part(self):
        db.message_add(self.chat, "user", "晚安")
        d = self.client.post("/api/stories/preview", json={"context": {"recent": True, "summary": False}}).json()
        self.assertTrue(d["ok"])
        self.assertIn("recent", d["parts"])
        self.assertNotIn("summary", d["parts"])
        self.assertEqual(d["recent_total"], 1)
        self.assertEqual(d["budget"], 24000)


class AudioEndpointTest(StoryTestBase):
    def setUp(self):
        super().setUp()
        db.setting_set(main.TTS_CONFIG_KEY, json.dumps({
            "voices": [{"id": "va", "name": "Adam", "voice_id": "adam"}, {"id": "vb", "name": "Bella", "voice_id": "bella"}],
            "active_voice_id": "va", "model_id": "eleven_v4", "model_name": "Eleven v4"}))
        self.rendered = []

        async def fake_render(cfg, spoken, path):
            self.rendered.append((cfg["voice_id"], cfg["model_id"], spoken))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"ID3")

        self.tts, self.keep = main.Path(self.path + "-tts"), main.Path(self.path + "-story-audio")
        self.addCleanup(shutil.rmtree, self.tts, True)
        self.addCleanup(shutil.rmtree, self.keep, True)
        for patch in (mock.patch.object(main, "_tts_render", fake_render),
                      mock.patch.object(main, "TTS_CACHE_DIR", self.tts),
                      mock.patch.object(main, "STORY_AUDIO_DIR", self.keep),
                      mock.patch.object(main, "TTS_CACHE_MAX_BYTES", 0)):
            patch.start()
            self.addCleanup(patch.stop)

    def story(self):
        story = stories.story_create(None, "zh", stories.normalize_context({}), 15)
        stories.story_update(story["id"], status="done", body="\n\n".join(["月亮升起来了。" * 40] * 5))
        return stories.story_get(story["id"])

    def test_reads_a_finished_story_in_parts(self):
        story = self.story()
        # 以前存在聊天语音缓存里的，第一次用到时搬过去，算作这篇的第一份（对不上设置：设置不详）。
        legacy = self.tts / ("story-" + story["id"])
        legacy.mkdir(parents=True)
        (legacy / "old.mp3").write_bytes(b"ID3")
        info = self.client.get(f"/api/stories/{story['id']}/audio").json()
        self.assertGreater(info["chunks"], 1)
        self.assertEqual(len(info["parts"]), info["chunks"])
        self.assertEqual([p[0] for chunk in info["parts"] for p in chunk][:2], [0, 1])
        self.assertFalse(info["reading"]["known"])
        folder = self.keep / story["id"] / info["reading_id"]
        self.assertTrue((folder / "old.mp3").exists())
        self.assertFalse(legacy.exists())
        r = self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(r.status_code, 200)
        self.client.get(f"/api/stories/{story['id']}/audio/0?reading={info['reading_id']}")
        self.assertEqual(len(self.rendered), 1)          # 第二次走存好的
        # 聊天语音的缓存满了要清，也清不到故事的朗读。
        main._tts_prune_cache()
        self.assertEqual(len(list(folder.glob("000-*.mp3"))), 1)
        self.assertEqual(self.client.get(f"/api/stories/{story['id']}/audio/99").status_code, 404)
        self.assertEqual(self.client.get(f"/api/stories/{story['id']}/audio/0?reading=nope").status_code, 404)
        self.client.delete(f"/api/stories/{story['id']}")
        self.assertFalse((self.keep / story["id"]).exists())

    def test_old_audio_that_matches_is_adopted_with_its_settings(self):
        story = self.story()
        chunks = stories.audio_chunks(story["body"])
        folder = self.keep / story["id"]
        folder.mkdir(parents=True)
        key = __import__("hashlib").sha256("\0".join(["bella", "eleven_v4", chunks[1]]).encode()).hexdigest()[:16]
        (folder / f"001-{key}.mp3").write_bytes(b"ID3")
        d = self.client.get(f"/api/stories/{story['id']}/readings").json()
        self.assertEqual(len(d["items"]), 1)
        first = d["items"][0]
        self.assertEqual((first["known"], first["voice_name"], first["body_tone"], first["done"]),
                         (True, "Bella", "none", 1))
        self.client.get(f"/api/stories/{story['id']}/audio/1")
        self.assertEqual(self.rendered, [])               # 收下的那段直接用
        self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(self.rendered[0][:2], ("bella", "eleven_v4"))   # 缺的照它记下的音色补

    def test_a_new_reading_keeps_the_old_one(self):
        story = self.story()
        self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(self.rendered[0][0], "adam")
        self.assertTrue(self.rendered[0][2].startswith("[softly] "))   # 没选小模型：只保持轻声
        first = self.client.get(f"/api/stories/{story['id']}/readings").json()["items"][0]
        self.assertEqual((first["voice_name"], first["body_tone"], first["done"]), ("Adam", "soft", 1))
        d = self.client.post(f"/api/stories/{story['id']}/readings",
                             json={"voice": "vb", "body_tone": "none", "note_tone": "soft"}).json()
        self.assertEqual(len(d["items"]), 2)
        second = d["items"][1]
        self.assertTrue(second["active"])
        self.assertEqual((second["voice_name"], second["kind"], second["tone"], second["done"]),
                         ("Bella", "story", "none", 0))
        self.assertEqual(d["note_items"], [])          # 这篇没有留言：旧版 app 那样一起重念也不记留言那份
        self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(self.rendered[1][0], "bella")
        self.assertFalse(self.rendered[1][2].startswith("["))       # 不加：原文照念
        # 换回第一份播：不用再念。
        d = self.client.post(f"/api/stories/{story['id']}/readings/{first['id']}/use").json()
        self.assertEqual(d["active"], first["id"])
        self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(len(self.rendered), 2)
        # 删掉在播的那份，改播剩下的。
        d = self.client.delete(f"/api/stories/{story['id']}/readings/{first['id']}").json()
        self.assertEqual([item["id"] for item in d["items"]], [second["id"]])
        self.assertEqual(d["active"], second["id"])
        self.assertFalse((self.keep / story["id"] / first["id"]).exists())
        self.assertEqual(self.client.post(f"/api/stories/{story['id']}/readings",
                                          json={"body_tone": "loud"}).status_code, 400)

    def test_story_tone_comes_from_its_own_settings(self):
        stories.set_config({"body_tone": "none", "voice": "vb"})
        story = self.story()
        stories.set_config({"body_tone": "tags", "voice": ""})   # 讲完再改默认，这篇不跟着变
        self.client.get(f"/api/stories/{story['id']}/audio/0")
        voice, _model, spoken = self.rendered[0]
        self.assertEqual(voice, "bella")
        self.assertFalse(spoken.startswith("["))

    def test_tags_keep_a_calm_tag_at_the_start(self):
        db.setting_set(main.TTS_TAGGER_KEY, json.dumps({"provider_id": "p", "model_id": "haiku"}))
        story = self.story()
        with mock.patch.object(main, "_tts_tag", mock.AsyncMock(return_value="月亮[laughs]升起来了。")):
            self.client.get(f"/api/stories/{story['id']}/audio/0")
        self.assertEqual(self.rendered[0][2], "[softly] 月亮[laughs]升起来了。")
        self.assertIn("calm tag again", main.TTS_TAG_SCENES["story"])

    def test_audio_layout_points_back_to_paragraphs(self):
        body = "短的一段。\n\n" + "很长的一段。" * 300 + "\n\n最后一段。"
        layout = stories.audio_layout(body)
        self.assertEqual([c["text"] for c in layout], stories.audio_chunks(body))
        paras = stories.paragraphs(body)
        for chunk in layout:
            for para, start, length in chunk["parts"]:
                self.assertIn(chunk["text"][start:start + length], paras[para])
        self.assertEqual(layout[-1]["parts"][-1][0], 2)

if __name__ == "__main__":
    unittest.main()
