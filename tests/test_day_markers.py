import os
import tempfile
import unittest
from datetime import datetime, timezone as dt_timezone

from app import agent_sdk_client, db, main


def ts(y, m, d, h, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=db.CN_TZ).timestamp())


class DayMarkerTest(unittest.TestCase):
    def setUp(self):
        self.previous_path = db.DB_PATH
        db.DB_PATH = os.path.join(tempfile.mkdtemp(), "t.sqlite3")
        db.init_db()
        db.setting_set(main.DAY_MARKER_SINCE_KEY, str(ts(2026, 12, 1, 0)))

    def tearDown(self):
        db.DB_PATH = self.previous_path

    def rows(self, *items):
        return [{"role": r, "content": c, "made": m, "chat_id": ""} for r, c, m in items]

    def test_first_line_of_each_day_gets_a_date(self):
        out = main._chat_history_messages_from_rows(self.rows(
            ("user", "晚安", ts(2026, 12, 21, 23, 50)),
            ("assistant", "晚安", ts(2026, 12, 21, 23, 51)),
            ("user", "早", ts(2026, 12, 22, 8)),
            ("assistant", "早", ts(2026, 12, 22, 8, 1)),
        ))
        self.assertEqual(out[0]["content"], "—— 12月21日 周一 ——\n晚安")
        self.assertEqual(out[1]["content"], "晚安")
        self.assertEqual(out[2]["content"], "—— 12月22日 周二 ——\n早")
        self.assertEqual(out[3]["content"], "早")

    def test_messages_before_the_feature_stay_as_they_were(self):
        db.setting_set(main.DAY_MARKER_SINCE_KEY, str(ts(2026, 12, 22, 0)))
        out = main._chat_history_messages_from_rows(self.rows(
            ("user", "昨天", ts(2026, 12, 21, 22)),
            ("user", "今天", ts(2026, 12, 22, 9)),
        ))
        self.assertEqual(out[0]["content"], "昨天")
        self.assertTrue(out[1]["content"].startswith("—— 12月22日"))

    def test_claude_code_recognises_its_own_reply_under_a_date_line(self):
        self.assertEqual(agent_sdk_client._drop_quote_line("—— 12月22日 周二 ——\n早"), "早")


if __name__ == "__main__":
    unittest.main()


class TimeLineTest(unittest.TestCase):
    def rows(self, *items):
        return [{"role": r, "content": "x", "made": m} for r, m in items]

    def device(self, y, m, d, h, mi):
        moment = datetime(y, m, d, h, mi, tzinfo=db.CN_TZ)
        return {"local": "", "iso": moment.astimezone(dt_timezone.utc).isoformat().replace("+00:00", "Z"),
                "time_zone": "Asia/Shanghai"}

    def test_now_and_his_previous_line(self):
        line = main._time_line(self.device(2026, 12, 23, 12, 9), self.rows(
            ("user", ts(2026, 12, 23, 12, 0)),
            ("assistant", ts(2026, 12, 23, 12, 1)),
            ("user", ts(2026, 12, 23, 12, 8)),
            ("user", ts(2026, 12, 23, 12, 9)),
        ), "Cloudy")
        self.assertEqual(line, "[时间] 现在 12月23日 周三 12:09｜上一条（Cloudy）12:01")

    def test_previous_day_gets_its_date(self):
        line = main._time_line(self.device(2026, 12, 23, 9, 0), self.rows(
            ("assistant", ts(2026, 12, 22, 23, 30)),
            ("user", ts(2026, 12, 23, 9, 0)),
        ), "Cloudy")
        self.assertEqual(line, "[时间] 现在 12月23日 周三 09:00｜上一条（Cloudy）12月22日 23:30")

    def test_no_device_time_no_line(self):
        self.assertEqual(main._time_line(None, self.rows(("user", ts(2026, 12, 23, 9))), "Cloudy"), "")
