import re
import unittest
from pathlib import Path


INDEX = (Path(__file__).parents[1] / "static" / "index.html").read_text(encoding="utf-8")


def _action_row_source():
    start = INDEX.index("function attachMessageActions(el, message) {")
    end = INDEX.index("const more = document.createElement('button')", start)
    return INDEX[start:end]


class CopyButtonAndCacheResetStaticTest(unittest.TestCase):
    def test_copy_is_the_first_button_in_the_action_row(self):
        src = _action_row_source()
        actions = re.findall(r"addAction\('(\w+)'", src)
        self.assertTrue(actions, "action row has no buttons")
        self.assertEqual(actions[0], "copy")
        self.assertIn("copyText(messageCopyText(message))", src)
        # 点完变对勾，大约一秒后换回来
        self.assertIn("icEl('check', 18)", src)
        self.assertIn("1000)", src)

    def test_turn_copy_joins_segments_with_a_blank_line(self):
        start = INDEX.index("function messageCopyText(message) {")
        body = INDEX[start:start + 400]
        self.assertIn("message.segments", body)
        self.assertIn(".join('\\n\\n')", body)
        self.assertIn("message.text", body)

    def test_action_row_has_no_delete_button(self):
        src = _action_row_source()
        self.assertNotIn("addAction('trash'", src)
        self.assertNotIn("method:'DELETE'", src)
        # 删除还在「…」菜单里
        self.assertIn("addMore('删除消息'", INDEX)

    def test_cache_reset_posts_only_after_confirm(self):
        self.assertIn('id="cacheResetBtn"', INDEX)
        self.assertIn("舍弃缓存</button>", INDEX)
        start = INDEX.index("document.getElementById('cacheResetBtn').onclick")
        body = INDEX[start:start + 1200]
        confirm_at = body.index("confirm('舍弃缓存？")
        post_at = body.index("/agent-session/reset', {method: 'POST'}")
        self.assertLess(confirm_at, post_at)
        self.assertIn("下一句会从头重读整段对话，编辑过的内容也会读进去。这一句没有缓存，会比平时贵。", body)
        self.assertIn("缓存已舍弃，下一句会重读整段对话", body)
        self.assertIn("'没舍掉：' + e.message", body)


if __name__ == "__main__":
    unittest.main()
