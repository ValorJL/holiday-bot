"""
单元测试
不依赖微信、不调用 DeepSeek，全部用 mock 替代外部依赖。
运行：python -m pytest test_bot.py -v

Windows 需要额外安装时区数据：pip install tzdata
"""
import json
import os
import tempfile
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

import pytest


# ══════════════════════════════════════════════════════
# 工具：构造测试用的临时文件环境
# ══════════════════════════════════════════════════════

@pytest.fixture
def tmp_dir(tmp_path):
    """每个测试用独立的临时目录，避免互相污染"""
    return tmp_path


@pytest.fixture
def sample_data():
    """最小化的节日数据，用于测试"""
    return {
        "solar_terms": {
            "2026-04-04": "清明",
            "2026-04-20": "谷雨",
        },
        "chinese_holidays": {
            "2026-01-01": "元旦",
            "2026-02-17": "春节",
            "2026-10-01": "国庆节",
        },
        "foreign_holidays": {
            "2026-12-25": "圣诞节",
        },
        "moon_phases": [],
        "mercury_retrograde_end": [],
        "seasonal_info": {
            "4": {"花": "樱花", "食物": "春笋"},
            "12": {"花": "梅花", "食物": "橙子"},
        },
        "exam_schedule": {},
    }


# ══════════════════════════════════════════════════════
# data_loader 测试
# ══════════════════════════════════════════════════════

class TestDataLoader:

    def test_load_default_data(self, tmp_dir, sample_data):
        """load_default_data 能正确读取 JSON 文件"""
        data_file = tmp_dir / "data_2026.json"
        data_file.write_text(json.dumps(sample_data, ensure_ascii=False), encoding="utf-8")

        with patch("data_loader.DATA_FILE", str(data_file)):
            from data_loader import load_default_data
            data = load_default_data()
        assert "solar_terms" in data
        assert data["solar_terms"]["2026-04-04"] == "清明"

    def test_build_calendar_includes_solar_terms(self, tmp_dir, sample_data):
        """build_calendar 包含节气"""
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(tmp_dir / "custom.json")):
            from data_loader import build_calendar
            cal = build_calendar(sample_data, 2026)
        assert "2026-04-04" in cal
        assert "清明" in cal["2026-04-04"]["节气"]

    def test_build_calendar_includes_chinese_holidays(self, tmp_dir, sample_data):
        """build_calendar 包含中国节日"""
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(tmp_dir / "custom.json")):
            from data_loader import build_calendar
            cal = build_calendar(sample_data, 2026)
        assert "元旦" in cal["2026-01-01"]["中国"]

    def test_build_calendar_with_custom_holiday(self, tmp_dir, sample_data):
        """build_calendar 合并自定义节日"""
        custom_file = tmp_dir / "custom.json"
        custom_file.write_text(json.dumps({
            "holidays": [
                {"date": "2026-06-18", "name": "父亲节",
                 "type": "其他", "repeat_yearly": True}
            ]
        }, ensure_ascii=False), encoding="utf-8")

        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            from data_loader import build_calendar
            cal = build_calendar(sample_data, 2026)
        assert "父亲节" in cal["2026-06-18"]["其他"]

    def test_get_festivals_order(self, tmp_dir, sample_data):
        """get_festivals 按固定顺序返回节日"""
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(tmp_dir / "custom.json")):
            from data_loader import build_calendar, get_festivals
            cal = build_calendar(sample_data, 2026)
        # 清明是节气，应能取到
        festivals = get_festivals(cal.get("2026-04-04", {}))
        assert "清明" in festivals

    def test_has_festival_true(self, tmp_dir, sample_data):
        """has_festival 在有节日时返回 True"""
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(tmp_dir / "custom.json")):
            from data_loader import build_calendar, has_festival
            cal = build_calendar(sample_data, 2026)
        assert has_festival(cal.get("2026-04-04", {})) is True

    def test_has_festival_false(self, tmp_dir, sample_data):
        """has_festival 在没有节日时返回 False"""
        from data_loader import has_festival
        assert has_festival({}) is False

    def test_add_custom_holiday(self, tmp_dir):
        """add_custom_holiday 正确写入文件"""
        custom_file = tmp_dir / "custom.json"
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            from data_loader import add_custom_holiday, load_custom_holidays
            ok, msg = add_custom_holiday("2026-06-18", "父亲节", "其他", True)
        assert ok is True
        assert "成功" in msg

        # 重新加载确认写入
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            holidays = load_custom_holidays()
        assert any(h["name"] == "父亲节" for h in holidays)

    def test_add_custom_holiday_duplicate(self, tmp_dir):
        """add_custom_holiday 不允许重复添加"""
        custom_file = tmp_dir / "custom.json"
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            from data_loader import add_custom_holiday
            add_custom_holiday("2026-06-18", "父亲节", "其他", True)
            ok, msg = add_custom_holiday("2026-06-18", "父亲节", "其他", True)
        assert ok is False

    def test_delete_custom_holiday(self, tmp_dir):
        """delete_custom_holiday 正确删除"""
        custom_file = tmp_dir / "custom.json"
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            from data_loader import add_custom_holiday, delete_custom_holiday, load_custom_holidays
            add_custom_holiday("2026-06-18", "父亲节", "其他", True)
            ok, msg = delete_custom_holiday("2026-06-18", "父亲节")
        assert ok is True

        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            holidays = load_custom_holidays()
        assert not any(h["name"] == "父亲节" for h in holidays)

    def test_delete_nonexistent_holiday(self, tmp_dir):
        """delete_custom_holiday 删除不存在的节日返回 False"""
        custom_file = tmp_dir / "custom.json"
        with patch("data_loader.CUSTOM_HOLIDAYS_FILE", str(custom_file)):
            from data_loader import delete_custom_holiday
            ok, msg = delete_custom_holiday("2026-06-18", "不存在的节日")
        assert ok is False


# ══════════════════════════════════════════════════════
# session 测试
# ══════════════════════════════════════════════════════

class TestSession:

    def _make_session(self, tmp_dir):
        """返回一个指向临时文件的 session 模块替身"""
        import session
        session_file = str(tmp_dir / "session.json")
        # 直接替换模块变量，比 patch 更可靠
        original = session.SESSION_FILE
        session.SESSION_FILE = session_file
        return session, original

    def _restore(self, session, original):
        session.SESSION_FILE = original

    def test_save_and_get_credentials(self, tmp_dir):
        import session
        sess, orig = self._make_session(tmp_dir)
        try:
            sess.save_credentials("test_token", "https://example.com")
            creds = sess.get_credentials()
        finally:
            self._restore(session, orig)
        assert creds["bot_token"] == "test_token"
        assert creds["baseurl"] == "https://example.com"
        assert "login_time" in creds

    def test_clear_credentials(self, tmp_dir):
        import session
        sess, orig = self._make_session(tmp_dir)
        try:
            sess.save_credentials("test_token", "https://example.com")
            sess.clear_credentials()
            result = sess.get_credentials()
        finally:
            self._restore(session, orig)
        assert result is None

    def test_cursor_default_empty(self, tmp_dir):
        import session
        sess, orig = self._make_session(tmp_dir)
        try:
            result = sess.get_cursor()
        finally:
            self._restore(session, orig)
        assert result == ""

    def test_save_and_get_cursor(self, tmp_dir):
        import session
        sess, orig = self._make_session(tmp_dir)
        try:
            sess.save_cursor("cursor_abc123")
            result = sess.get_cursor()
        finally:
            self._restore(session, orig)
        assert result == "cursor_abc123"

    def test_save_user_id_only_once(self, tmp_dir):
        import session
        sess, orig = self._make_session(tmp_dir)
        try:
            sess.save_user_id("first@im.wechat")
            sess.save_user_id("second@im.wechat")
            data = sess._load()
        finally:
            self._restore(session, orig)
        assert data["user_id"] == "first@im.wechat"
# ══════════════════════════════════════════════════════
# commands 命令解析测试（mock AI 调用）
# ══════════════════════════════════════════════════════

class TestCommandParsing:
    """只测命令解析和路由，不测 AI 生成内容"""

    @pytest.fixture(autouse=True)
    def setup(self, tmp_dir, sample_data):
        """每个测试前重置 commands 模块的全局状态"""
        import commands
        commands._default_data = None
        commands._calendar = None

        # mock pipeline，避免真实调用 DeepSeek
        self.mock_pipeline = patch("commands.run_pipeline", return_value={
            "full_post": "【mock节日配文】",
            "date": "2026-04-04",
            "title": "4.4 清明",
        })
        self.mock_monthly = patch("commands.run_monthly_post", return_value={
            "full_post": "【mock月历配文】",
            "date": "2026-04-01",
            "title": "4月 月历来啦",
        })
        # mock 数据加载
        self.mock_data = patch("commands.load_default_data", return_value=sample_data)
        self.mock_calendar = patch(
            "commands.build_calendar",
            return_value={
                "2026-04-04": {"节气": ["清明"], "中国": [], "外国": [],
                               "新满月": [], "水逆": [], "其他": []},
                "2026-04-20": {"节气": ["谷雨"], "中国": [], "外国": [],
                               "新满月": [], "水逆": [], "其他": []},
                "2026-01-01": {"中国": ["元旦"], "节气": [], "外国": [],
                               "新满月": [], "水逆": [], "其他": []},
            }
        )
        self.mock_pipeline.start()
        self.mock_monthly.start()
        self.mock_data.start()
        self.mock_calendar.start()
        yield
        self.mock_pipeline.stop()
        self.mock_monthly.stop()
        self.mock_data.stop()
        self.mock_calendar.stop()

    def test_help(self):
        from commands import handle
        reply = handle("help")
        assert "list" in reply
        assert "月历" in reply
        assert "节日" in reply
        assert "重新生成" in reply

    def test_help_case_insensitive(self):
        from commands import handle
        assert handle("HELP") == handle("help")

    def test_list_all(self):
        from commands import handle
        reply = handle("list")
        assert "月" in reply

    def test_list_month_valid(self):
        from commands import handle
        reply = handle("list 4")
        assert "4月" in reply

    def test_list_month_invalid(self):
        from commands import handle
        reply = handle("list 13")
        assert "1-12" in reply

    def test_list_month_zero(self):
        from commands import handle
        reply = handle("list 0")
        assert "1-12" in reply

    def test_monthly_valid(self):
        from commands import handle
        reply = handle("月历 4")
        assert "mock月历配文" in reply

    def test_monthly_invalid(self):
        from commands import handle
        reply = handle("月历 13")
        assert "1-12" in reply

    def test_festival_valid(self):
        from commands import handle
        reply = handle("节日 4.4")
        assert "mock节日配文" in reply

    def test_festival_no_holiday(self):
        """该日期没有节日时返回提示"""
        from commands import handle
        reply = handle("节日 4.5")   # 4.5 不在 mock 日历里
        assert "没有节日" in reply

    def test_festival_invalid_date(self):
        from commands import handle
        reply = handle("节日 2.30")   # 不存在的日期
        assert "有效日期" in reply

    def test_unknown_command_returns_empty(self):
        """未识别命令返回空字符串"""
        from commands import handle
        assert handle("随便说什么") == ""
        assert handle("你好") == ""
        assert handle("   ") == ""

    def test_add_holiday(self, tmp_dir):
        from commands import handle
        with patch("commands.add_custom_holiday", return_value=(True, "添加成功")) as mock_add:
            reply = handle("add 4.20 谷雨")
        assert "已添加" in reply
        assert "4.20" in reply
        assert "谷雨" in reply

    def test_add_holiday_duplicate(self, tmp_dir):
        from commands import handle
        with patch("commands.add_custom_holiday", return_value=(False, "该节日已存在")):
            reply = handle("add 4.20 谷雨")
        assert "已存在" in reply

    def test_delete_holiday(self, tmp_dir):
        from commands import handle
        with patch("commands.delete_custom_holiday", return_value=(True, "删除成功")):
            reply = handle("delete 4.20 谷雨")
        assert "已删除" in reply
        assert "4.20" in reply
        assert "谷雨" in reply

    def test_delete_holiday_not_found(self, tmp_dir):
        from commands import handle
        with patch("commands.delete_custom_holiday", return_value=(False, "未找到")):
            reply = handle("delete 4.20 谷雨")
        assert "未找到" in reply


# ══════════════════════════════════════════════════════
# cmd_tomorrow 测试（需要 mock 日期）
# ══════════════════════════════════════════════════════

class TestCmdTomorrow:

    @pytest.fixture(autouse=True)
    def setup(self, sample_data):
        import commands
        commands._default_data = None
        commands._calendar = None

        self.mock_pipeline = patch("commands.run_pipeline", return_value={
            "full_post": "【mock节日配文】",
        })
        self.mock_monthly = patch("commands.run_monthly_post", return_value={
            "full_post": "【mock月历配文】",
        })
        self.mock_data = patch("commands.load_default_data", return_value=sample_data)
        self.mock_pipeline.start()
        self.mock_monthly.start()
        self.mock_data.start()
        yield
        self.mock_pipeline.stop()
        self.mock_monthly.stop()
        self.mock_data.stop()

    def _calendar_for_tomorrow(self, tomorrow_data: dict) -> dict:
        """以真实的明天日期为 key 构造日历"""
        tomorrow = date.today() + timedelta(days=1)
        return {tomorrow.strftime("%Y-%m-%d"): tomorrow_data}

    def _calendar_for_date(self, target: date, tomorrow_data: dict) -> dict:
        return {target.strftime("%Y-%m-%d"): tomorrow_data}

    def test_tomorrow_festival(self):
        """明天有节日，返回节日配文"""
        tomorrow_dd = {"节气": ["清明"], "中国": [], "外国": [],
                       "新满月": [], "水逆": [], "其他": []}
        with patch("commands.build_calendar",
                   return_value=self._calendar_for_tomorrow(tomorrow_dd)):
            from commands import handle
            reply = handle("1")
        assert "mock节日配文" in reply

    def test_tomorrow_no_content(self):
        """明天没有节日也不是1号，返回贵安"""
        empty_dd = {"节气": [], "中国": [], "外国": [],
                    "新满月": [], "水逆": [], "其他": []}
        tomorrow = date.today() + timedelta(days=1)
        if tomorrow.day == 1:
            pytest.skip("明天是1号，跳过此测试")
        with patch("commands.build_calendar",
                   return_value=self._calendar_for_tomorrow(empty_dd)):
            from commands import handle
            reply = handle("1")
        assert reply == "大小姐贵安"

    def test_tomorrow_first_of_month(self):
        """明天是1号且无节日，返回月历配文"""
        fake_today = date(2026, 4, 30)
        fake_tomorrow = date(2026, 5, 1)
        empty_dd = {"节气": [], "中国": [], "外国": [],
                    "新满月": [], "水逆": [], "其他": []}

        import commands
        commands._default_data = None
        commands._calendar = None

        with patch("commands.build_calendar",
                   return_value=self._calendar_for_date(fake_tomorrow, empty_dd)), \
             patch("commands.date") as mock_date_cls:
            mock_date_cls.today.return_value = fake_today
            mock_date_cls.side_effect = lambda *a, **kw: date(*a, **kw)
            from commands import _cmd_tomorrow
            reply = _cmd_tomorrow()
        assert "mock月历配文" in reply

    def test_tomorrow_both(self):
        """明天既是节日又是1号，返回两条用 <SPLIT> 分隔"""
        fake_today = date(2026, 3, 31)
        fake_tomorrow = date(2026, 4, 1)
        tomorrow_dd = {"节气": ["清明"], "中国": [], "外国": [],
                       "新满月": [], "水逆": [], "其他": []}

        import commands
        commands._default_data = None
        commands._calendar = None

        with patch("commands.build_calendar",
                   return_value=self._calendar_for_date(fake_tomorrow, tomorrow_dd)), \
             patch("commands.date") as mock_date_cls:
            mock_date_cls.today.return_value = fake_today
            mock_date_cls.side_effect = lambda *a, **kw: date(*a, **kw)
            from commands import _cmd_tomorrow
            reply = _cmd_tomorrow()
        assert "<SPLIT>" in reply
        assert "mock月历配文" in reply
        assert "mock节日配文" in reply

# ══════════════════════════════════════════════════════
# scheduler 推送文案测试
# ══════════════════════════════════════════════════════

class TestSchedulerReminder:

    @pytest.fixture(autouse=True)
    def mock_zoneinfo(self):
        """Windows 上 zoneinfo 没有内置时区数据，需先 pip install tzdata"""
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo("Asia/Shanghai")
        except Exception:
            with patch("zoneinfo.ZoneInfo", return_value=None):
                yield
            return
        yield

    def test_reminder_festival_only(self):
        from scheduler import _build_reminder
        info = {
            "is_first": False,
            "is_festival": True,
            "festivals": ["清明"],
        }
        msg = _build_reminder(info)
        assert "主人" in msg
        assert "清明" in msg
        assert "请取用" in msg

    def test_reminder_monthly_only(self):
        from scheduler import _build_reminder
        info = {
            "is_first": True,
            "is_festival": False,
            "festivals": [],
        }
        msg = _build_reminder(info)
        assert "主人" in msg
        assert "月历" in msg
        assert "请取用" in msg

    def test_reminder_both(self):
        from scheduler import _build_reminder
        info = {
            "is_first": True,
            "is_festival": True,
            "festivals": ["清明"],
        }
        msg = _build_reminder(info)
        assert "主人" in msg
        assert "月历" in msg
        assert "节日" in msg

    def test_reminder_multi_festival(self):
        from scheduler import _build_reminder
        info = {
            "is_first": False,
            "is_festival": True,
            "festivals": ["清明", "谷雨", "另一个节日"],
        }
        msg = _build_reminder(info)
        assert "清明" in msg or "谷雨" in msg

    def test_reminder_no_push_needed(self):
        """check_tomorrow 在无内容时 need_push 为 False"""
        import commands
        commands._default_data = None
        commands._calendar = None

        fake_today = date(2026, 4, 5)
        fake_tomorrow = date(2026, 4, 6)
        empty_dd = {"节气": [], "中国": [], "外国": [],
                    "新满月": [], "水逆": [], "其他": []}

        with patch("commands.build_calendar",
                   return_value={fake_tomorrow.strftime("%Y-%m-%d"): empty_dd}), \
             patch("commands.load_default_data", return_value={}), \
             patch("commands.date") as mock_date_cls:
            mock_date_cls.today.return_value = fake_today
            mock_date_cls.side_effect = lambda *a, **kw: date(*a, **kw)
            from commands import check_tomorrow
            info = check_tomorrow()
        assert info["need_push"] is False

# ══════════════════════════════════════════════════════
# bot.py 消息处理测试
# ══════════════════════════════════════════════════════

class TestMessageProcessing:
    @pytest.fixture(autouse=True)
    def mock_scheduler(self):
        """阻止导入时 scheduler 触发 zoneinfo"""
        with patch("bot.start_scheduler"):
            yield

    def _make_msg(self, text: str, from_user: str = "test@im.wechat",
                  message_type: int = 1) -> dict:
        return {
            "message_type": message_type,
            "from_user_id": from_user,
            "context_token": "token_abc",
            "item_list": [{"type": 1, "text_item": {"text": text}}],
        }

    def test_ignores_non_text_message(self, tmp_dir):
        """非文本消息（图片等）不处理"""
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", ""), \
             patch("bot.handle", return_value="回复") as mock_handle, \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("你好")
            msg["message_type"] = 2   # 非用户消息
            _process(msg, "token", "https://example.com")
        mock_handle.assert_not_called()
        mock_send.assert_not_called()

    def test_ignores_non_owner(self, tmp_dir):
        """非主人的消息不处理"""
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", "owner@im.wechat"), \
             patch("bot.handle") as mock_handle, \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("你好", from_user="stranger@im.wechat")
            _process(msg, "token", "https://example.com")
        mock_handle.assert_not_called()
        mock_send.assert_not_called()

    def test_responds_to_owner(self, tmp_dir):
        """主人的消息正常回复"""
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", "owner@im.wechat"), \
             patch("bot.handle", return_value="回复内容"), \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("help", from_user="owner@im.wechat")
            _process(msg, "token", "https://example.com")
        mock_send.assert_called_once()

    def test_no_reply_on_unknown_command(self, tmp_dir):
        """未识别命令不发消息"""
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", ""), \
             patch("bot.handle", return_value=""), \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("随便说点什么")
            _process(msg, "token", "https://example.com")
        mock_send.assert_not_called()

    def test_split_message_sends_twice(self, tmp_dir):
        """含 <SPLIT> 的回复发送两条消息"""
        split_reply = "【月历配文】\n\n<SPLIT>\n\n【节日配文】"
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", ""), \
             patch("bot.handle", return_value=split_reply), \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("1")
            _process(msg, "token", "https://example.com")
        assert mock_send.call_count == 2
        calls = [c.args[4] for c in mock_send.call_args_list]
        assert "月历配文" in calls[0]
        assert "节日配文" in calls[1]

    def test_empty_text_no_reply(self, tmp_dir):
        """空消息不处理"""
        with patch("session.SESSION_FILE", str(tmp_dir / "session.json")), \
             patch("bot.MY_WECHAT_ID", ""), \
             patch("bot.handle") as mock_handle, \
             patch("bot.ilink.send_message") as mock_send:
            from bot import _process
            msg = self._make_msg("")
            _process(msg, "token", "https://example.com")
        mock_handle.assert_not_called()
