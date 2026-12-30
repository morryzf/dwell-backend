from pathlib import Path
import unittest


class StoriesStaticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (Path(__file__).parents[1] / "static" / "index.html").read_text(encoding="utf-8")

    def test_drawer_opens_the_story_sheet(self):
        self.assertIn('id="navStory"', self.html)
        self.assertIn('id="storySheet"', self.html)
        self.assertIn("story: document.getElementById('storySheet')", self.html)

    def test_page_uses_every_story_route(self):
        for route in ("'api/stories'", "'/slips'", "'/tell'", "'/preview'", "'/settings'", "'/retry'",
                      "'/audio'", "'/audio/'"):
            self.assertIn(route, self.html)

    def test_slips_pick_language_and_context(self):
        for text in ("'投一张'", "['voice', '指令']", "['summary', '摘要']", "['recent', '聊天记录']",
                     "['memory', '记忆卡']", "mystery: '悬疑'", "'接着讲'", "English"):
            self.assertIn(text, self.html)

    def test_settings_hold_the_defaults(self):
        for text in ("'默认设置'", "听多久", "上下文预算", "'hsect', '语言'", "'hsect', '上下文'"):
            self.assertIn(text, self.html)

    def test_voice_lets_her_pick_instructions(self):
        for text in ("st-instr-row", "instruction_ids", "chat_instruction_ids", "state.context.voice = next.length > 0"):
            self.assertIn(text, self.html)

    def test_story_actions_live_in_its_own_settings(self):
        for text in ("async function stStoryMenu", "'继续修改'", "revise: true", "art_revisable",
                     "stView === 'story' ? stStoryMenu(stStoryId) : stSettings()", "'删掉这篇'"):
            self.assertIn(text, self.html)
        self.assertNotIn("stFoot(", self.html)          # 故事最下面不再放东西
        menu = self.html[self.html.index("async function stStoryMenu"):]
        self.assertIn("stFacts(s)", menu[:menu.index("'删掉这篇'")])

    def test_reading_paragraph_is_marked_and_long_press_reads_from_there(self):
        for text in ("p.reading", "stHoldToRead", "ST_HOLD_MS", "stPlayerFrom", "info.parts", "loadedmetadata"):
            self.assertIn(text, self.html)

    def test_headpiece_sits_above_the_title_and_can_be_repainted(self):
        for text in ("'/paint'", "'/art'", "?draft=1", "他在画版头", "重画版头", "画一张版头", "画室装好了",
                     "'/studio?force=1'", "stSetBtn.style.visibility = view === 'shelf'"):
            self.assertIn(text, self.html)
        render = self.html.split("async function stRenderStory(", 1)[1].split("\nfunction ", 1)[0]
        self.assertLess(render.index("stArt(s)"), render.index("nkHead("))


if __name__ == "__main__":
    unittest.main()
