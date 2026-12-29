"""系统日志：一次回复的分段用时、工具调用写什么。"""

import unittest

from app import main


class ReplyPhasesTest(unittest.TestCase):
    def test_bridge_turn_is_split_into_every_phase(self):
        marks = {"sent": 1.0, "status": 1.5, "agent": 9.5, "thinking": 12.0, "text": 20.0}
        self.assertEqual(
            main._reply_phases(marks, 0.2, 30.0),
            "准备 0.8s · 排队 0.5s · 启动 8.0s · 首字 2.5s · 思考 8.0s · 出字 10.0s",
        )

    def test_without_thinking_the_first_token_is_text(self):
        marks = {"sent": 1.0, "status": 1.2, "agent": 4.0, "text": 6.0}
        self.assertEqual(
            main._reply_phases(marks, 0.0, 10.0),
            "准备 1.0s · 排队 0.2s · 启动 2.8s · 首字 2.0s · 出字 4.0s",
        )

    def test_http_providers_only_get_what_they_report(self):
        # 不经过桥接：没有会话 id，「排队」「启动」不写，首字从发出请求算。
        marks = {"sent": 0.5, "status": 0.9, "text": 3.0}
        self.assertEqual(main._reply_phases(marks, 0.0, 5.0), "准备 0.5s · 首字 2.5s · 出字 2.0s")

    def test_nothing_reached_writes_nothing(self):
        self.assertEqual(main._reply_phases({}, 0.0, 1.0), "")



class ToolLogDetailTest(unittest.TestCase):
    def test_a_failed_search_writes_what_went_wrong(self):
        result = main._tool_error_text(RuntimeError("搜索服务 403"))
        self.assertEqual(main._tool_log_detail("builtin:search", result, True), "搜索服务 403")

    def test_a_search_writes_how_many_results_not_the_query(self):
        result = '{"query": "私密的词", "results": [{"title": "a"}, {"title": "b"}]}'
        detail = main._tool_log_detail("builtin:search", result, False)
        self.assertEqual(detail, "2 条结果")

    def test_other_tools_write_nothing_when_they_work(self):
        self.assertEqual(main._tool_log_detail("builtin:fetch", '{"content": "正文"}', False), "")


class BuiltinSearchCountTest(unittest.TestCase):
    def test_counts_the_links_claude_code_found(self):
        text = ('Web search results for query: "天气"\n\nLinks: [{"title":"a","url":"https://a.example/"},'
                '{"title":"b","url":"https://b.example/"}]')
        self.assertEqual(main._builtin_search_count(text), 2)

    def test_empty_links_are_zero(self):
        self.assertEqual(main._builtin_search_count('Links: []'), 0)

    def test_unknown_shape_writes_no_count(self):
        self.assertIsNone(main._builtin_search_count("something else"))


if __name__ == "__main__":
    unittest.main()
