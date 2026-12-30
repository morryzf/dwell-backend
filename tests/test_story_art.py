"""版头画室：沙盒命令、他翻引擎、三稿的来回、画不成时的退路、存图和接口。

真的沙盒跑一张（要装好 bubblewrap、studio/.venv、Node+sharp、无头 Chrome）：
    DWELL_TEST_STUDIO=1 python -m unittest tests.test_story_art
"""

import asyncio
import json
import os
import shutil
import sqlite3
import tempfile
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app import auth, db, main, stories, studio, study

JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
WEBP = b"RIFF\x10\x00\x00\x00WEBPVP8 " + b"0" * 64
SCRIPT = "from minutiae import *\n\ndef build(M):\n    return Forma((0, 0, 10, 10))\n"


def reply(script: str, note: str = "") -> list[dict]:
    return [{"type": "text", "text": f"Here it is.\n```python\n{script}\n```\n{note}"}]


def follow_defaults(story_id):
    """故事讲的时候就记下了自己那套；这里改完默认，让这篇也照新的默认。"""
    with db.conn() as cx:
        cx.execute("UPDATE stories SET settings=? WHERE id=?",
                   (json.dumps(stories.settings_of(stories.config())), story_id))


class ReadEngineTest(unittest.TestCase):
    def test_lists_and_reads_inside_the_engine_only(self):
        top = studio.read_engine("")
        for name in ("oleum/", "examples/", "SKILL.md"):
            self.assertIn(name, top)
        self.assertNotIn("node_modules", studio.read_engine("pen"))
        leaf = studio.read_engine("examples/first_leaf.py", 1, 5)
        self.assertIn("    1  ", leaf)
        self.assertIn("pass offset=6", leaf)
        self.assertIn("lines 1–5", studio.read_engine("/studio/examples/first_leaf.py", 1, 5))
        for bad in ("../../app/main.py", "../finish.py", "pen/node_modules/sharp/package.json", "oleum/kuw.so"):
            with self.assertRaises(ValueError):
                studio.read_engine(bad)
        self.assertIn("not worth reading", studio.read_engine("oleum/claves.json"))

    def test_long_lines_are_cut(self):
        text = studio.read_engine("oleum/scaena.py", 1, 300)
        self.assertLessEqual(max(len(line) for line in text.splitlines()), studio.READ_LINE_CHARS + 80)


class ParseReplyTest(unittest.TestCase):
    def test_takes_the_last_block_and_the_lines_after_it(self):
        text = "first\n```python\nold()\n```\nthen\n```python\nnew()\n```\n一只狐狸把纽扣还给月亮。\n藏在影子里。"
        self.assertEqual(studio.parse_reply(text), ("new()", "一只狐狸把纽扣还给月亮。\n藏在影子里。"))

    def test_bare_code_or_nothing(self):
        self.assertEqual(studio.parse_reply("def build(M):\n    pass")[0], "def build(M):\n    pass")
        self.assertEqual(studio.parse_reply("I'd paint a fox."), ("", ""))


class SandboxCommandTest(unittest.TestCase):
    def test_only_the_job_folder_is_writable_and_the_network_is_gone(self):
        job = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, job, True)
        with mock.patch.object(studio, "bwrap_path", lambda: "/usr/bin/bwrap"), \
                mock.patch.object(studio, "chrome_path", lambda: "/opt/chrome/chrome"), \
                mock.patch.object(studio, "_chrome_binds", lambda chrome: ["--ro-bind", "/opt/chrome", "/opt/chrome"]):
            cmd = studio.sandbox_command(job, ["python", "x.py"])
        self.assertIn("--unshare-all", cmd)
        self.assertIn("--clearenv", cmd)
        writable = [cmd[i + 1:i + 3] for i, a in enumerate(cmd) if a == "--bind"]
        self.assertEqual(writable, [[str(job), "/job"]])
        engine = cmd.index(str(studio.ENGINE))
        self.assertEqual((cmd[engine - 1], cmd[engine + 1]), ("--ro-bind", "/studio"))
        self.assertNotIn(str(studio.ROOT), cmd)
        self.assertGreater(cmd.index("CHROME_BIN"), cmd.index("--clearenv"))
        self.assertEqual(cmd[-3:], ["--", "python", "x.py"])

    def test_no_bubblewrap_means_not_ready(self):
        studio._check_cache.clear()
        with mock.patch.object(studio, "bwrap_path", lambda: ""):
            result = asyncio.run(studio.check(force=True))
        studio._check_cache.clear()
        self.assertFalse(result["ready"])
        self.assertTrue(any("bubblewrap" in item for item in result["missing"]))


class ArtTestBase(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        self.path = os.path.abspath(f"story-art-{uuid.uuid4().hex}.sqlite3")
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

        async def fake_paint(job, script, stage):
            self.runs.append((stage, script))
            return self.results.pop(0) if self.results else self._ok(stage)

        self.patches = [
            mock.patch.object(main, "stream_chat", fake_stream),
            mock.patch.object(main.db, "chat_model_get", lambda chat_id: {
                "provider_id": "p", "model_id": "m", "show_thinking": 1, "reasoning_effort": ""}),
            mock.patch.object(main.db, "provider_get", lambda pid: {
                "id": "p", "name": "fake", "enabled": 1, "provider_type": "generic"}),
            mock.patch.object(studio, "paint", fake_paint),
            mock.patch.object(studio, "ART_DIR", self.art_dir),
            mock.patch.object(studio, "WORK", self.art_dir / "work"),
        ]
        for p in self.patches:
            p.start()
        self.story = stories.story_create(None, "en", stories.normalize_context({}), 15)
        stories.story_update(self.story["id"], status="done", title="The Button Fox",
                             synopsis="A fox returns a moon-shaped button.",
                             headpiece="a fox holds a moon-shaped button up to the moon",
                             body="Once upon a time, a small red fox collected lost buttons.")

    def tearDown(self):
        for p in self.patches:
            p.stop()
        main.app.dependency_overrides.pop(auth.require_auth, None)
        db.DB_PATH = self.previous_path
        shutil.rmtree(self.art_dir, ignore_errors=True)
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(self.path + suffix):
                os.remove(self.path + suffix)

    @staticmethod
    def _ok(stage):
        out = {"ok": True, "seconds": 1.0, "log": "", "look": JPEG, "draft": JPEG}
        if stage != "shape":
            out["art"] = WEBP
        return out

    def paint(self):
        asyncio.run(main._story_paint(self.story["id"]))
        return stories.story_get(self.story["id"])


class PaintLoopTest(ArtTestBase):
    def test_three_rounds_with_a_read_and_a_fix(self):
        self.rounds = [
            [{"type": "tool_calls", "calls": [{"id": "r1", "name": "DwellStudioRead",
                                               "arguments": json.dumps({"path": "examples/first_leaf.py", "limit": 3})}]}],
            reply(SCRIPT + "# shape"),
            reply(SCRIPT + "# proof try"),
            reply(SCRIPT + "# proof fixed"),
            reply(SCRIPT + "# final", "A fox holds a button up to the moon.\nA second moon hides in the button."),
        ]
        self.results = [self._ok("shape"), {"ok": False, "seconds": 2, "log": "NameError: name 'lunula' is not defined"}]
        story = self.paint()

        self.assertEqual([stage for stage, _ in self.runs], ["shape", "proof", "proof", "final"])
        self.assertEqual(story["art_status"], "done")
        self.assertEqual(story["art_error"], "")
        self.assertIn("second moon", story["art_note"])
        self.assertEqual(story["art_version"], 3)
        self.assertEqual(studio.art_path(story["id"]).read_bytes(), WEBP)
        self.assertFalse(studio.art_path(story["id"], draft=True).exists())
        self.assertIn("# final", studio.art_path(story["id"]).with_suffix(".py").read_text())

        system = self.seen[0]["messages"][0]["content"]
        self.assertIn("locked sandbox", system)
        self.assertIn("怎么画一张版头", system)          # 引擎自己的说明跟着进去
        self.assertEqual(self.seen[0]["tools"][0]["function"]["name"], "DwellStudioRead")
        first = self.seen[0]["messages"][1]["content"]
        self.assertIn("a fox holds a moon-shaped button", first)
        self.assertIn("Round 1 of 3", first)
        self.assertIn("first_leaf", self.seen[1]["messages"][-1]["content"])   # 翻到的内容递回去了
        proof_ask = self.seen[2]["messages"][1]["content"]
        self.assertEqual(proof_ask[0]["type"], "image_url")
        self.assertTrue(proof_ask[0]["image_url"]["url"].startswith("data:image/jpeg;base64,"))
        self.assertIn("Round 2 of 3", proof_ask[1]["text"])
        fix_ask = self.seen[3]["messages"][1]["content"]
        self.assertIsInstance(fix_ask, str)
        self.assertIn("lunula", fix_ask)
        self.assertIn("# proof try", fix_ask)
        self.assertIn("Round 3 of 3", self.seen[4]["messages"][1]["content"][1]["text"])

    def test_revise_is_one_change_from_the_current_picture(self):
        self.rounds = [reply(SCRIPT + f"# r{i}") for i in range(3)]
        first = self.paint()
        self.assertEqual(studio.load_look(first["id"]), JPEG)      # 成稿的预览留着
        self.assertEqual(self.client.get(f"/api/stories/{first['id']}").json()["item"]["art_revisable"], True)
        self.runs.clear(); self.seen.clear()
        self.rounds = [reply(SCRIPT + "# ears", "A cat with round ears sleeps by the bell.")]
        asyncio.run(main._story_paint(first["id"], revise=True, wish="  the ears   look too pointy "))
        story = stories.story_get(first["id"])

        # 只问他一次、只跑一次成稿；不用先重跑现在这张。
        self.assertEqual([stage for stage, _ in self.runs], ["final"])
        self.assertEqual(len(self.seen), 1)
        self.assertEqual(story["art_status"], "done")
        self.assertEqual(story["art_rounds"], 1)
        self.assertIn("round ears", story["art_note"])
        self.assertIn("# ears", studio.load_script(first["id"]))
        system = self.seen[0]["messages"][0]["content"]
        self.assertIn("You get one round", system)
        self.assertNotIn("round 1 is the shape", system)
        ask = self.seen[0]["messages"][1]["content"]
        self.assertEqual(ask[0]["type"], "image_url")
        self.assertIn("the ears look too pointy", ask[1]["text"])
        self.assertIn("keep the rest as it is", ask[1]["text"])
        self.assertIn("not how you painted it or what you changed", ask[1]["text"])
        self.assertIn("# r2", ask[1]["text"])

    def test_revise_without_a_saved_picture_reruns_the_current_one_first(self):
        self.rounds = [reply(SCRIPT + "# r0"), reply(SCRIPT + "# r1"), reply(SCRIPT + "# r2", "A second moon hides in the button.")]
        first = self.paint()
        studio.look_path(first["id"]).unlink()
        self.runs.clear(); self.seen.clear()
        self.rounds = [reply(SCRIPT + "# better")]
        asyncio.run(main._story_paint(first["id"], revise=True))
        self.assertEqual([stage for stage, _ in self.runs], ["proof", "final"])
        self.assertIn("# r2", self.runs[0][1])
        self.assertEqual(len(self.seen), 1)
        self.assertIn("second moon", stories.story_get(first["id"])["art_note"])   # 没写新的那段，留着原来的
        self.assertIn("Morry didn't say what to change", self.seen[0]["messages"][1]["content"][1]["text"])

    def test_revise_that_fails_keeps_the_old_headpiece(self):
        self.rounds = [reply(SCRIPT + f"# r{i}") for i in range(3)]
        first = self.paint()
        version = first["art_version"]
        self.runs.clear()
        self.results = [{"ok": False, "seconds": 1, "log": "boom"}] * 9
        self.rounds = [reply(SCRIPT + "# bad")] * 9
        asyncio.run(main._story_paint(first["id"], revise=True))
        story = stories.story_get(first["id"])
        self.assertEqual(story["art_status"], "done")
        self.assertIn("还是原来那张", story["art_error"])
        self.assertIn("# r2", studio.load_script(first["id"]))
        self.assertEqual(story["art_version"], version)

    def test_revise_needs_a_painted_headpiece(self):
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": True, "missing": []})):
            r = self.client.post(f"/api/stories/{self.story['id']}/paint", json={"revise": True})
        self.assertEqual(r.status_code, 409)
        self.assertFalse(self.client.get(f"/api/stories/{self.story['id']}").json()["item"]["art_revisable"])

    def test_five_rounds_means_three_proofs(self):
        self.client.post("/api/stories/settings", json={"paint_rounds": 5})
        follow_defaults(self.story["id"])
        self.rounds = [reply(SCRIPT + f"# r{i}") for i in range(5)]
        story = self.paint()
        self.assertEqual([stage for stage, _ in self.runs], ["shape", "proof", "proof", "proof", "final"])
        self.assertEqual(story["art_status"], "done")
        self.assertEqual(story["art_rounds"], 5)
        self.assertIn("5 rounds", self.seen[0]["messages"][0]["content"])
        self.assertIn("rounds 2 to 4 are proofs", self.seen[0]["messages"][0]["content"])
        self.assertIn("Round 1 of 5", self.seen[0]["messages"][1]["content"])
        self.assertIn("Round 2 of 5, proof.", self.seen[1]["messages"][1]["content"][1]["text"])
        self.assertIn("Round 3 of 5, another proof", self.seen[2]["messages"][1]["content"][1]["text"])
        self.assertIn("Round 5 of 5, final", self.seen[4]["messages"][1]["content"][1]["text"])
        self.assertEqual(self.client.post("/api/stories/settings", json={"paint_rounds": 9}).status_code, 400)

    def test_story_effort_overrides_the_chat(self):
        self.client.post("/api/stories/settings", json={"effort": "max"})
        follow_defaults(self.story["id"])
        self.rounds = [reply(SCRIPT)] * 3
        self.paint()
        self.assertEqual(self.seen[0]["reasoning_effort"], "max")
        self.assertEqual(self.client.post("/api/stories/settings", json={"effort": "huge"}).status_code, 400)

    def test_painting_can_use_its_own_model_and_effort(self):
        with db.conn() as cx:
            cx.execute("INSERT INTO provider_profiles (id,name,base_url,made,updated) VALUES ('p','fake','http://x',0,0)")
        db.provider_model_upsert("p", "vision-model")
        d = self.client.post("/api/stories/settings", json={
            "paint_provider_id": "p", "paint_model_id": "vision-model", "paint_effort": "xhigh"}).json()
        self.assertEqual((d["paint_model_id"], d["paint_effort"]), ("vision-model", "xhigh"))
        self.assertIn("vision-model", [m["model_id"] for m in d["models"]])
        follow_defaults(self.story["id"])
        self.rounds = [reply(SCRIPT)] * 3
        self.paint()
        self.assertEqual({s["model_id"] for s in self.seen}, {"vision-model"})
        self.assertEqual(self.seen[0]["reasoning_effort"], "xhigh")
        self.assertEqual(self.client.post("/api/stories/settings", json={
            "paint_provider_id": "p", "paint_model_id": "not-saved"}).status_code, 400)
        # 改回「跟写故事一样」。
        self.client.post("/api/stories/settings", json={"paint_model_id": "", "paint_effort": ""})
        follow_defaults(self.story["id"])
        self.seen.clear(); self.runs.clear()
        self.rounds = [reply(SCRIPT)] * 3
        self.paint()
        self.assertEqual({s["model_id"] for s in self.seen}, {"m"})

    def test_final_failing_keeps_the_proof(self):
        self.rounds = [reply(SCRIPT)] * 10
        self.results = [self._ok("shape"), self._ok("proof")] + [
            {"ok": False, "seconds": 400, "log": "成稿超过 420 秒还没画完"}] * 8
        story = self.paint()
        self.assertEqual(story["art_status"], "done")
        self.assertIn("试看稿", story["art_error"])
        self.assertTrue(studio.art_path(story["id"]).exists())

    def test_no_script_at_all_ends_in_an_error(self):
        self.rounds = [[{"type": "text", "text": "I would paint a fox."}]] * 10
        story = self.paint()
        self.assertEqual(story["art_status"], "error")
        self.assertEqual(self.runs, [])
        self.assertIn("python block", self.seen[1]["messages"][1]["content"])
        self.assertFalse(studio.art_path(story["id"]).exists())

    def test_earlier_headpieces_are_listed(self):
        other = stories.story_create(None, "zh", stories.normalize_context({}), 15)
        stories.story_update(other["id"], status="done", title="平安夜", headpiece="a ribbon ties a bell to holly",
                             art_status="done")
        self.rounds = [reply(SCRIPT)] * 3
        self.paint()
        self.assertIn("a ribbon ties a bell to holly", self.seen[0]["messages"][1]["content"])

    def test_story_done_starts_painting_when_the_studio_is_ready(self):
        started = []
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": True, "missing": []})), \
                mock.patch.object(main, "_story_paint_start", started.append):
            asyncio.run(main._story_paint_maybe(self.story["id"]))
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": False, "missing": ["x"]})), \
                mock.patch.object(main, "_story_paint_start", started.append):
            asyncio.run(main._story_paint_maybe(self.story["id"]))
        self.assertEqual(started, [self.story["id"]])


class ArtEndpointTest(ArtTestBase):
    def test_paint_needs_a_ready_studio_and_a_finished_story(self):
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": False, "missing": ["没装 bubblewrap（隔离用的沙盒）"]})):
            res = self.client.post(f"/api/stories/{self.story['id']}/paint")
        self.assertEqual(res.status_code, 409)
        self.assertIn("bubblewrap", res.json()["detail"])
        started = []
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": True, "missing": []})), \
                mock.patch.object(main, "_story_paint_start", lambda sid, *a: started.append(sid)):
            self.assertEqual(self.client.post(f"/api/stories/{self.story['id']}/paint").status_code, 200)
            stories.story_update(self.story["id"], art_status="painting")
            self.assertEqual(self.client.post(f"/api/stories/{self.story['id']}/paint").status_code, 409)
            stories.story_update(self.story["id"], status="writing", art_status="")
            self.assertEqual(self.client.post(f"/api/stories/{self.story['id']}/paint").status_code, 409)
        self.assertEqual(started, [self.story["id"]])

    def test_studio_status_route_is_not_taken_for_a_story(self):
        with mock.patch.object(studio, "check", mock.AsyncMock(return_value={"ready": False, "missing": ["a"], "fast": False})):
            data = self.client.get("/api/stories/studio").json()
        self.assertEqual((data["ready"], data["missing"], data["painting"]), (False, ["a"], None))

    def test_art_is_served_and_deleted_with_the_story(self):
        sid = self.story["id"]
        self.assertEqual(self.client.get(f"/api/stories/{sid}/art").status_code, 404)
        studio.save_art(sid, WEBP)
        studio.save_art(sid, JPEG, draft=True)
        res = self.client.get(f"/api/stories/{sid}/art?v=1")
        self.assertEqual((res.status_code, res.headers["content-type"], res.content), (200, "image/webp", WEBP))
        self.assertEqual(self.client.get(f"/api/stories/{sid}/art?draft=1").headers["content-type"], "image/jpeg")
        stories.story_update(sid, art_status="painting")
        self.assertEqual(self.client.delete(f"/api/stories/{sid}").status_code, 400)
        stories.story_update(sid, art_status="done")
        self.assertEqual(self.client.delete(f"/api/stories/{sid}").status_code, 200)
        self.assertFalse(studio.art_path(sid).exists())
        self.assertFalse(studio.art_path(sid, draft=True).exists())


class MigrationTest(unittest.TestCase):
    def test_old_table_gets_the_art_columns_and_a_stuck_painting_is_reset(self):
        previous = db.DB_PATH
        path = os.path.abspath(f"story-mig-{uuid.uuid4().hex}.sqlite3")
        db.DB_PATH = path
        try:
            with sqlite3.connect(path) as cx:
                cx.execute("CREATE TABLE stories (id TEXT PRIMARY KEY, slip_id TEXT NOT NULL DEFAULT '', "
                           "slip_text TEXT NOT NULL DEFAULT '', language TEXT NOT NULL DEFAULT 'zh', "
                           "context TEXT NOT NULL DEFAULT '{}', minutes INTEGER NOT NULL DEFAULT 15, "
                           "title TEXT NOT NULL DEFAULT '', synopsis TEXT NOT NULL DEFAULT '', "
                           "outline TEXT NOT NULL DEFAULT '', headpiece TEXT NOT NULL DEFAULT '', "
                           "body TEXT NOT NULL DEFAULT '', status TEXT NOT NULL DEFAULT 'queued', "
                           "error TEXT NOT NULL DEFAULT '', report TEXT NOT NULL DEFAULT '{}', "
                           "made INTEGER NOT NULL, updated INTEGER NOT NULL)")
                cx.execute("INSERT INTO stories (id, status, made, updated) VALUES ('s1', 'done', 1, 1)")
            stories.init_db()
            self.assertEqual(stories.story_get("s1")["art_status"], "")
            stories.story_update("s1", art_status="painting")
            stories.init_db()
            story = stories.story_get("s1")
            self.assertEqual(story["art_status"], "error")
            self.assertIn("重画", story["art_error"])
        finally:
            db.DB_PATH = previous
            for suffix in ("", "-wal", "-shm"):
                if os.path.exists(path + suffix):
                    os.remove(path + suffix)


@unittest.skipUnless(os.environ.get("DWELL_TEST_STUDIO") == "1", "真沙盒：DWELL_TEST_STUDIO=1 才跑")
class RealSandboxTest(unittest.TestCase):
    def setUp(self):
        self.work = Path(tempfile.mkdtemp())
        self.patch = mock.patch.object(studio, "WORK", self.work)
        self.patch.start()
        studio._check_cache.clear()

    def tearDown(self):
        self.patch.stop()
        studio._check_cache.clear()
        shutil.rmtree(self.work, ignore_errors=True)

    def test_paints_the_starter_leaf(self):
        self.assertEqual(asyncio.run(studio.check(force=True))["missing"], [])
        body = (studio.ENGINE / "examples" / "first_leaf.py").read_text(encoding="utf-8")
        body = body.split("from minutiae import *", 1)[1]
        job = studio.new_job("leaf")
        started = time.monotonic()
        result = asyncio.run(studio.paint(job, "from minutiae import *" + body, "proof"))
        self.assertTrue(result["ok"], result["log"])
        self.assertTrue(result["art"].startswith(b"RIFF"))
        self.assertLess(time.monotonic() - started, 120)

    def test_a_hostile_script_sees_nothing(self):
        probe = ("import os, socket\nout = []\n"
                 "for p in ('/etc/passwd', %r):\n"
                 "    out.append(os.path.exists(p))\n"
                 "try:\n    socket.create_connection(('1.1.1.1', 80), 2); out.append(True)\n"
                 "except OSError:\n    out.append(False)\n"
                 "print('PROBE', out, sorted(os.environ))\nraise SystemExit(1)\n") % os.path.abspath(db.DB_PATH)
        result = asyncio.run(studio.paint(studio.new_job("probe"), probe, "shape"))
        line = next(l for l in result["log"].splitlines() if l.startswith("PROBE"))
        self.assertIn("[False, False, False]", line)
        self.assertNotIn("DWELL", line)


if __name__ == "__main__":
    unittest.main()


class CaptionTest(unittest.TestCase):
    def test_caption_is_the_first_paragraph_cut_at_a_sentence(self):
        self.assertEqual(main._art_caption("A dragon sleeps on a thimble.\nIts tail curls.\n\nThis time I lightened it."),
                         "A dragon sleeps on a thimble. Its tail curls.")
        long = main._art_caption("A plum dragon breathes sparks. " * 30)
        self.assertLessEqual(len(long), main.ART_CAPTION_CHARS)
        self.assertTrue(long.endswith("sparks."))
