"""故事里的小物件：挑哪几样（去重、第一次出现、开头不放、隔开、按长短定几件）、他翻 specimen、
一件一件画（跑错了改、画不成的空着）、存图、设置和接口。

真的沙盒画一件（要装好 bubblewrap、Node、studio/impasto/pen 里的 sharp）：
    DWELL_TEST_STUDIO=1 python -m unittest tests.test_story_spots
"""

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

from app import auth, db, main, stories, studio, study

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
PIECE = 'import { Scene } from "/specimen/lib/index.mjs";\nexport default function piece() { return new Scene({ w: 200, h: 200 }); }'
ROWS = [None] * 8 + [[0.3, 0.7]] * 40


def piece_reply(piece: str = PIECE) -> list[dict]:
    return [{"type": "text", "text": f"Here.\n```js\n{piece}\n```"}]


def picked(*objects) -> list[dict]:
    return [{"type": "text", "text": json.dumps({"objects": list(objects)}, ensure_ascii=False)}]


def follow_defaults(story_id):
    """故事讲的时候就记下了自己那套；这里改完默认，让这篇也照新的默认。"""
    with db.conn() as cx:
        cx.execute("UPDATE stories SET settings=? WHERE id=?",
                   (json.dumps(stories.settings_of(stories.config())), story_id))


class PickSpotsTest(unittest.TestCase):
    def body_en(self):
        # 每段约 700 字符；铃第一次出现在开头（不能放），第二次在第三段。
        filler = "The snow kept falling over the quiet town while the lamps burned low and warm. " * 18
        return "\n\n".join([
            "Above the door hung a brass bell. " + filler,
            filler + "A teacup waited on the sill.",
            filler + "Then the brass bell rang again.",
            filler + "Under the stair she found a key.",
            filler + "The teacup was still warm and the key was cold.",
        ])

    def test_target_follows_length(self):
        self.assertEqual(stories.spot_target("短" * 300, "zh"), 1)
        self.assertEqual(stories.spot_target("字" * 2400, "zh"), 3)
        self.assertEqual(stories.spot_target("字" * 9000, "zh"), 4)
        self.assertEqual(stories.spot_target("word " * 800, "en"), 2)

    def test_dedupes_skips_the_opening_and_keeps_apart(self):
        body = self.body_en()
        spots = stories.pick_spots(body, "en", [
            {"name": "The Brass Bell", "quote": "a brass bell", "look": "small, dented brass"},
            {"name": "the brass bell", "quote": "brass bell rang", "look": "dup"},
            {"name": "The Teacup", "quote": "A teacup waited", "look": "blue glaze"},
            {"name": "The Key", "quote": "found a key", "look": "iron"},
            {"name": "The Moon", "quote": "the moon rose", "look": "not in the story"},
            "junk",
        ])
        names = [spot["name"] for spot in spots]
        self.assertEqual(names, ["The Teacup", "The Brass Bell", "The Key"][:stories.spot_target(body, "en")])
        paras = stories.paragraphs(body)
        for spot in spots:
            self.assertTrue(paras[spot["para"]][spot["at"]:].lower().startswith(spot["quote"].lower()))
        bell = next(spot for spot in spots if spot["name"] == "The Brass Bell")
        self.assertEqual(bell["para"], 2)      # 开头那次不放，放下一次出现的地方

    def test_too_close_together_is_dropped(self):
        body = "\n".join(["很久很久以前" * 60, "桌上有一只铜铃，旁边是一盏油灯。" + "夜很静。" * 200])
        spots = stories.pick_spots(body, "zh", [
            {"name": "铜铃", "quote": "一只铜铃", "look": "brass"},
            {"name": "油灯", "quote": "一盏油灯", "look": "oil lamp"},
        ])
        self.assertEqual([spot["name"] for spot in spots], ["铜铃"])


class ReadSpecimenTest(unittest.TestCase):
    def test_reads_inside_specimen_only(self):
        top = studio.read_engine("", specimen=True)
        for name in ("lib/", "examples/", "SKILL.md"):
            self.assertIn(name, top)
        self.assertIn("lines 1–5", studio.read_engine("/specimen/examples/pebble.mjs", 1, 5, specimen=True))
        for bad in ("../spot.mjs", "../../app/main.py", "../impasto/SKILL.md"):
            with self.assertRaises(ValueError):
                studio.read_engine(bad, specimen=True)

    def test_parse_piece_takes_the_last_js_block(self):
        text = "```js\nold()\n```\nthen\n```javascript\nnew()\n```\nok"
        self.assertEqual(studio.parse_piece(text), ("new()", "ok"))
        self.assertEqual(studio.parse_piece("```python\nx\n```"), ("", ""))

    def test_sandbox_mounts_specimen_read_only(self):
        job = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, job, True)
        with mock.patch.object(studio, "bwrap_path", lambda: "/usr/bin/bwrap"), \
                mock.patch.object(studio, "chrome_path", lambda: ""):
            cmd = studio.sandbox_command(job, ["node", "/tools/spot.mjs"])
        at = cmd.index(str(studio.SPECIMEN))
        self.assertEqual((cmd[at - 1], cmd[at + 1]), ("--ro-bind-try", "/specimen"))
        self.assertEqual([cmd[i + 1:i + 3] for i, a in enumerate(cmd) if a == "--bind"], [[str(job), "/job"]])


class SpotTestBase(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"story-spots-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = self.path
        db.init_db()
        study.init_db()
        stories.init_db()
        self.art_dir = Path(tempfile.mkdtemp())
        self.client = TestClient(main.app)
        main.app.dependency_overrides[auth.require_auth] = lambda: None
        self.chat = db.chat_add("cloudy")["id"]
        db.setting_set(db.assistant_key(main.CURRENT_CHAT_KEY, "cloudy"), self.chat)
        self.rounds: list = []
        self.seen: list = []
        self.runs: list = []
        self.results: list = []

        async def fake_stream(provider, model_id, messages, tools=None, *args, **kwargs):
            self.seen.append({"messages": [dict(m) for m in messages], "tools": tools, "model_id": model_id, **kwargs})
            for event in (self.rounds.pop(0) if self.rounds else []):
                yield event

        async def fake_draw(job, piece):
            self.runs.append(piece)
            return self.results.pop(0) if self.results else self._ok()

        self.patches = [
            mock.patch.object(main, "stream_chat", fake_stream),
            mock.patch.object(main.db, "chat_model_get", lambda chat_id: {
                "provider_id": "p", "model_id": "m", "show_thinking": 1, "reasoning_effort": ""}),
            mock.patch.object(main.db, "provider_get", lambda pid: {
                "id": pid or "p", "name": "fake", "enabled": 1, "provider_type": "generic"}),
            mock.patch.object(studio, "draw_spot", fake_draw),
            mock.patch.object(studio, "ART_DIR", self.art_dir),
            mock.patch.object(studio, "WORK", self.art_dir / "work"),
        ]
        for p in self.patches:
            p.start()
        filler = "夜很静，雪落在屋顶上。" * 30
        self.body = "\n".join([filler, "门上挂着一只铜铃。" + filler, filler + "桌上放着一只旧茶杯。", filler])
        self.story = stories.story_create(None, "zh", stories.normalize_context({}), 15)
        stories.story_update(self.story["id"], status="done", title="铜铃", body=self.body)

    def tearDown(self):
        for p in self.patches:
            p.stop()
        main.app.dependency_overrides.pop(auth.require_auth, None)
        db.DB_PATH = self.previous_path
        shutil.rmtree(self.art_dir, ignore_errors=True)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)

    def _ok(self):
        return {"ok": True, "seconds": 1, "log": "", "day": PNG, "night": PNG, "look": JPEG,
                "meta": {"width": 200, "height": 260, "rows": ROWS}}

    def _pick(self):
        return picked({"name": "铜铃", "quote": "一只铜铃", "look": "small brass bell"},
                      {"name": "旧茶杯", "quote": "一只旧茶杯", "look": "chipped white cup"},
                      {"name": "老奶奶", "quote": "不在故事里", "look": "x"})


class DrawSpotsTest(SpotTestBase):
    def test_picks_then_draws_each_and_serves_them(self):
        stories.set_config({"spot_rounds": 1})
        follow_defaults(self.story["id"])
        # 挑一次；每件两稿（画一次 + 看图改一轮）
        self.rounds = [self._pick(), piece_reply(), piece_reply(PIECE + "//2"), piece_reply(), piece_reply()]
        asyncio.run(main._story_spots(self.story["id"]))
        story = stories.story_get(self.story["id"])
        self.assertEqual(story["spots_status"], "done", story["spots_error"])
        self.assertEqual([s["name"] for s in story["spots"]], ["铜铃", "旧茶杯"])
        for spot in story["spots"]:
            self.assertEqual(spot["status"], "done")
            self.assertGreater(spot["version"], 0)
            self.assertEqual((spot["width"], spot["height"]), (200, 260))
            self.assertEqual(spot["rows"], ROWS)
        self.assertEqual(len(self.runs), 4)
        # 挑物件只给故事，不给工具
        self.assertIsNone(self.seen[0]["tools"])
        self.assertIn(self.body[:20], self.seen[0]["messages"][1]["content"])
        # 第二稿看得到第一稿的图，翻的是 specimen
        second = self.seen[2]
        self.assertEqual(second["tools"][0]["function"]["name"], "DwellSpecimenRead")
        self.assertEqual(second["messages"][1]["content"][0]["type"], "image_url")
        self.assertIn("SKILL", second["messages"][0]["content"] + "SKILL")
        r = self.client.get(f"/api/stories/{self.story['id']}/spots/0?side=night&v=1")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content, PNG)
        self.assertIn("immutable", r.headers["cache-control"])
        self.assertEqual(self.client.get(f"/api/stories/{self.story['id']}/spots/5").status_code, 404)
        self.assertEqual(self.client.get(f"/api/stories/{self.story['id']}/spots/0?side=x").status_code, 400)
        # 删故事，图一起删
        self.assertEqual(self.client.delete(f"/api/stories/{self.story['id']}").status_code, 200)
        self.assertFalse(any(self.art_dir.glob("*-spot*")))

    def test_a_failed_run_is_fixed_and_one_that_never_works_stays_empty(self):
        stories.set_config({"spot_rounds": 0})
        follow_defaults(self.story["id"])
        bad = {"ok": False, "seconds": 0, "log": "SyntaxError: Unexpected token"}
        self.results = [bad, self._ok()] + [bad] * (main.SPOT_MAX_FAILURES + 1)
        self.rounds = [self._pick()] + [piece_reply()] * (2 + main.SPOT_MAX_FAILURES + 1)
        asyncio.run(main._story_spots(self.story["id"]))
        story = stories.story_get(self.story["id"])
        first, second = story["spots"]
        self.assertEqual(first["status"], "done")
        self.assertEqual(second["status"], "error")
        self.assertEqual(second["version"], 0)
        self.assertEqual(story["spots_status"], "done")
        self.assertIn("1 件没画成", story["spots_error"])
        fix = self.seen[2]["messages"][1]["content"]
        self.assertIn("SyntaxError", fix)

    def test_nothing_worth_drawing(self):
        self.rounds = [picked({"name": "月亮", "quote": "不在", "look": ""})]
        asyncio.run(main._story_spots(self.story["id"]))
        story = stories.story_get(self.story["id"])
        self.assertEqual((story["spots_status"], story["spots"]), ("done", []))

    def test_redraw_endpoint_and_settings(self):
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": True, "missing": [], "spots": True})), \
                mock.patch.object(main, "_story_spots", mock.AsyncMock()):
            r = self.client.post(f"/api/stories/{self.story['id']}/spots")
            self.assertEqual(r.status_code, 200, r.text)
            self.assertEqual(stories.story_get(self.story["id"])["spots_status"], "queued")
            self.assertEqual(self.client.post(f"/api/stories/{self.story['id']}/spots").status_code, 409)
        cfg = stories.config()
        self.assertEqual((cfg["spots_on"], cfg["spot_rounds"], cfg["spot_model_id"]), (True, 1, ""))
        stories.set_config({"spots_on": False, "spot_rounds": 3})
        self.assertEqual((stories.config()["spots_on"], stories.config()["spot_rounds"]), (False, 3))
        for bad in ({"spot_rounds": 4}, {"spot_effort": "huge"}):
            with self.assertRaises(ValueError):
                stories.set_config(bad)
        with mock.patch.object(db, "provider_model_list", lambda pid="": [{"model_id": "draw-m", "provider_id": pid}]):
            stories.set_config({"spot_provider_id": "p2", "spot_model_id": "draw-m", "spot_effort": "low"})
        self.assertEqual(stories.config()["spot_model_id"], "draw-m")
        selection, provider, _ = main._spot_model()
        self.assertEqual((selection["model_id"], selection["reasoning_effort"], provider["id"]), ("draw-m", "low", "p2"))
        self.assertEqual(stories.config()["paint_model_id"], "")

    def test_off_in_settings_means_not_queued(self):
        stories.set_config({"spots_on": False})
        follow_defaults(self.story["id"])
        with mock.patch.object(main, "_story_spots_start") as start:
            asyncio.run(main._story_spots_maybe(self.story["id"]))
        start.assert_not_called()


@unittest.skipUnless(os.environ.get("DWELL_TEST_STUDIO"), "set DWELL_TEST_STUDIO=1 to draw in the real sandbox")
class RealSandboxTest(unittest.TestCase):
    def test_draws_the_handbell(self):
        piece = (studio.SPECIMEN / "examples" / "handbell.mjs").read_text(encoding="utf-8")
        piece = piece.replace('"../lib/index.mjs"', '"/specimen/lib/index.mjs"')
        work = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, work, True)
        with mock.patch.object(studio, "WORK", work):
            job = studio.new_job("real")
            result = asyncio.run(studio.draw_spot(job, piece))
            self.assertTrue(result["ok"], result["log"])
            self.assertTrue(result["day"].startswith(b"\x89PNG"))
            self.assertEqual(len(result["meta"]["rows"]), studio.SPOT_ROWS)
            broken = asyncio.run(studio.draw_spot(job, "export default function () { throw new Error('nope') }"))
            self.assertFalse(broken["ok"])
            self.assertIn("nope", broken["log"])
            reach = asyncio.run(studio.draw_spot(job, 'import { readFileSync } from "node:fs";\n'
                                                       'export default function () { readFileSync("/home/user/dwell-backend/app/main.py"); }'))
            self.assertFalse(reach["ok"])
            self.assertIn("ENOENT", reach["log"])


if __name__ == "__main__":
    unittest.main()
