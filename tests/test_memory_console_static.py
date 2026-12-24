from pathlib import Path
import unittest


class MemoryConsoleStaticTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (Path(__file__).parents[1] / "static" / "index.html").read_text(
            encoding="utf-8"
        )

    def test_console_exposes_the_four_management_views(self):
        # 标签按「系统」分，不再按卡片状态分：归档降级成记忆卡里的筛选项。
        for label in ("记忆卡", "待确认", "摘要", "设置", "已归档"):
            self.assertIn(label, self.html)

    def test_console_connects_every_memory_card_action(self):
        for route in (
            "/memory-cards?limit='+memoryCardLimit+'&q='",
            "/memory-cards/generate",
            "/memory-cards/injection",
            "/memory-card-drafts/",
            "/memory-cards/",
        ):
            self.assertIn(route, self.html)

    def test_console_explains_and_controls_phase_three_injection(self):
        self.assertIn("按需记忆已开启", self.html)
        self.assertIn("隐藏、归档和过期内容会自动排除", self.html)
        self.assertIn("'memoryInjectionToggle'", self.html)
        self.assertIn("mc-switch-row", self.html)
        self.assertIn("wireMemorySwitch(", self.html)
        self.assertIn("最近一次带入", self.html)

    def test_summary_typography_is_compact(self):
        self.assertIn(
            "#longContextDraft, #longContextOverview { font-size: 14px;",
            self.html,
        )
        self.assertIn(
            ".mc-summary-history-text { font-size: 12.5px;",
            self.html,
        )

    def test_summary_and_cards_keep_compact_scrollable_hierarchy(self):
        self.assertIn("max-height: min(42dvh, 340px); overflow-y: auto;", self.html)
        self.assertIn('.mc-summary-history > summary { color: var(--dim); font-size: 12px;', self.html)
        self.assertIn(
            ".mc-summary-primary-actions { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));",
            self.html,
        )
        self.assertIn('class="mc-stack mc-used-scroll"', self.html)
        self.assertIn(
            "mc-actions${state.enabled ? ' mc-summary-primary-actions' : ''}",
            self.html,
        )

    def test_openrouter_decimal_claude_ids_are_normalized(self):
        self.assertIn("function modelSlug(id)", self.html)
        self.assertIn("s.split('/').pop()", self.html)
        self.assertIn("leaf.replace(/(\\d)\\.(\\d)/g, '$1-$2')", self.html)

    def test_drawer_uses_ten_pixel_frost(self):
        self.assertIn(
            "-webkit-backdrop-filter: blur(10px) saturate(1.45) brightness(1.05);",
            self.html,
        )
        self.assertNotIn(
            "-webkit-backdrop-filter: blur(30px) saturate(1.45) brightness(1.05);",
            self.html,
        )

    def test_manual_generation_only_checks_new_segments(self):
        self.assertIn("整理还没处理过的聊天", self.html)
        self.assertNotIn("生成未处理分段的记忆卡草稿", self.html)
        self.assertIn("尚未处理的新分段", self.html)

    def test_review_renders_recommended_bookmark_drafts(self):
        self.assertIn("item.action==='bookmark'?memoryBookmarkDraftView(item)", self.html)
        self.assertIn("'待确认'", self.html)
        self.assertIn("点一句把它圈进来或去掉", self.html)
        self.assertIn("收进记忆卡了", self.html)

    def test_manual_bookmark_drafts_wait_for_label(self):
        self.assertIn("你圈的 · 待确认", self.html)
        self.assertIn("item.origin === 'manual'", self.html)
        self.assertIn("item.label_state === 'pending' ? '正在概括…'", self.html)
        self.assertIn("watchBookmarkDraftLabels(chat,cards)", self.html)
        self.assertIn("为什么记：", self.html)

    def test_selection_flow_says_draft_is_pending(self):
        self.assertIn("放进待确认了，概括好就能收下", self.html)
        self.assertNotIn("收进记忆了，正在概括这段在讲什么", self.html)

    def test_bookmark_speaker_is_morry(self):
        # 原话不写名字了：靠哪边就是谁说的（她的气泡靠右）
        self.assertIn("const me = line.role === 'user';", self.html)
        self.assertNotIn('class="mc-bm-who"', self.html)
        self.assertNotIn("line.role === 'user' ? '我' : assistantName", self.html)


if __name__ == "__main__":
    unittest.main()

