"""网页记忆页：书签改叫记忆卡、定位针、只写一个时间、聊天式左右排、待确认默认只列圈中的句子。"""
import re
import unittest
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "static" / "index.html").read_text(encoding="utf-8")


def _without_comments(text):
    # 去掉 JS 的 // 行注释、/* */ 块注释和 HTML 注释，只看用户看得到的字和代码
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return "\n".join(re.sub(r"^\s*//.*$", "", line) for line in text.splitlines())


class MemoryCardsWebStaticTest(unittest.TestCase):
    def setUp(self):
        self.code = _without_comments(HTML)

    def test_no_user_visible_bookmark_wording(self):
        for word in ("推荐书签", "你圈的书签", "编辑书签", "收进书签", "还没有书签", "'书签'"):
            self.assertNotIn(word, self.code, word)
        self.assertIn("['cards','概括'],['bookmarks','原话']", self.code)
        self.assertIn("收进记忆卡了", self.code)
        self.assertIn("编辑记忆卡", self.code)

    def test_locate_button(self):
        self.assertIn('aria-label="在聊天里找到这段"', self.code)
        self.assertIn("没找到这一句，可能已经删掉了", self.code)
        # 旧的整理卡用 memory-source 找依据的第一句
        self.assertIn("/memory-source?kind=card&id=", self.code)
        self.assertIn("msgs.find(m => m.cited) || msgs[0]", self.code)
        # 复用搜索结果那条跳转路
        self.assertIn("openSearchChatHit({chat_id: target, message_id: messageId}, {flash: true", self.code)
        self.assertIn(".mc-locate { flex: none;", self.code)
        self.assertIn("width: 44px; height: 44px;", self.code)

    def test_bookmark_card_layout(self):
        self.assertNotIn("mc-bm-badge", self.code)
        self.assertNotIn("mc-bm-expand", self.code)
        self.assertIn('class="mc-bm-when"', self.code)
        self.assertIn("memoryChatLines(lines.slice(0, 3))", self.code)
        self.assertIn(".mc-bm-line.me { justify-content: flex-end; padding-left: 40px;", self.code)
        self.assertIn("-webkit-line-clamp: 3;", self.code)
        self.assertIn("const cont = prev && prev.role === line.role;", self.code)
        # 她的句子是实色气泡，吃聊天页她那边的气泡变量，圆角最多 16px
        self.assertIn("color: var(--msg-me-text, var(--text));", self.code)
        self.assertIn("border-radius: min(16px, var(--msg-me-radius, 16px));", self.code)
        # 不写名字、不写每句的时间
        self.assertNotIn("mc-bm-who", self.code)
        # *动作* 复用聊天气泡的 appendInline 变成斜体，截断截在气泡里面那层
        self.assertIn("appendInline(box, String(text == null ? '' : text));", self.code)
        self.assertIn('<span class="mc-bm-text"><span class="mc-bm-clamp">', self.code)
        self.assertIn(".mc-bm-text em { font-style: italic;", self.code)

    def test_pending_bookmark_drafts(self):
        self.assertIn("'你圈的 · 待确认' : '待确认'", self.code)
        self.assertIn("调整句子", self.code)
        self.assertIn("adjust.textContent = adjusting ? '完成' : '调整句子'", self.code)
        self.assertIn("filter(line => picked.has(Number(line.rowid))).slice(0, 5)", self.code)
        self.assertIn('<div class="mc-bmd-hint" hidden>', self.code)
        # 调整句子在左；忽略、收下靠右，收下在最右
        self.assertIn('data-bmd-adjust aria-pressed="false">调整句子</button><button class="mc-btn quiet" type="button" data-bmd-discard>忽略</button><button class="mc-btn primary" type="button" data-bmd-accept>收下</button>', self.code)
        self.assertIn(".mc-bmd-actions [data-bmd-discard] { margin-left: auto; }", self.code)


if __name__ == "__main__":
    unittest.main()
