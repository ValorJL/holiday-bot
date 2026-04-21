"""
命令解析和处理
所有命令逻辑集中在此，bot.py 只负责收发消息
"""
import logging
import re
from datetime import date, timedelta

from config import YEAR
from data_loader import (
    add_custom_holiday, build_calendar,
    delete_custom_holiday, get_festivals, has_festival,
    load_default_data,
)
from pipeline import run_monthly_post, run_pipeline

logger = logging.getLogger(__name__)

# ── 数据（懒加载，首次使用时初始化）─────────────────

_default_data = None
_calendar = None


def _get_data():
    global _default_data, _calendar
    if _default_data is None:
        _default_data = load_default_data()
    if _calendar is None:
        _calendar = build_calendar(_default_data, YEAR)
    return _default_data, _calendar


def _reload_calendar():
    """add/delete 节日后调用，强制重建日历"""
    global _calendar
    _calendar = None


# ── 命令入口 ──────────────────────────────────────────

def handle(text: str) -> str:
    """
    解析并处理命令，返回回复文本。
    返回空字符串表示未识别，bot.py 不回复。
    """
    t = text.strip()

    if t.lower() == "help":
        return _cmd_help()

    if t == "list":
        return _cmd_list_all()

    m = re.fullmatch(r"list\s+(\d{1,2})", t)
    if m:
        return _cmd_list_month(int(m.group(1)))

    m = re.fullmatch(r"月历\s+(\d{1,2})", t)
    if m:
        return _cmd_monthly(int(m.group(1)))

    m = re.fullmatch(r"节日\s+(\d{1,2})\.(\d{1,2})", t)
    if m:
        return _cmd_festival(int(m.group(1)), int(m.group(2)))

    if t == "1":
        return _cmd_tomorrow()

    m = re.fullmatch(r"add\s+(\d{1,2})\.(\d{1,2})\s+(.+)", t)
    if m:
        return _cmd_add(int(m.group(1)), int(m.group(2)), m.group(3).strip())

    m = re.fullmatch(r"delete\s+(\d{1,2})\.(\d{1,2})\s+(.+)", t)
    if m:
        return _cmd_delete(int(m.group(1)), int(m.group(2)), m.group(3).strip())

    return ""  # 未识别，不回复


# ── 各命令实现 ────────────────────────────────────────

def _cmd_help() -> str:
    return (
        "命令列表\n"
        "──────────────────────\n"
        "list          全年节日列表\n"
        "list N        第N月节日列表\n"
        "月历 N        生成第N月月历配文\n"
        "节日 M.D      生成某天节日配文\n"
        "1             取明天的配文\n"
        "add M.D 名称  添加自定义节日\n"
        "delete M.D 名称  删除自定义节日\n"
        "──────────────────────\n"
        "重新生成：重新发送原命令即可"
    )


def _cmd_list_all() -> str:
    _, calendar = _get_data()
    lines = []
    for month in range(1, 13):
        month_lines = []
        for d in range(1, 32):
            try:
                ds = date(YEAR, month, d).strftime("%Y-%m-%d")
            except ValueError:
                break
            festivals = get_festivals(calendar.get(ds, {}))
            if festivals:
                month_lines.append(f"  {month}.{d}  {'  '.join(festivals)}")
        if month_lines:
            lines.append(f"── {month}月 ──")
            lines.extend(month_lines)
    return "\n".join(lines) if lines else "暂无节日数据"


def _cmd_list_month(month: int) -> str:
    if not 1 <= month <= 12:
        return "月份请输入 1-12"
    _, calendar = _get_data()
    lines = [f"{month}月节日列表"]
    found = False
    for d in range(1, 32):
        try:
            ds = date(YEAR, month, d).strftime("%Y-%m-%d")
        except ValueError:
            break
        festivals = get_festivals(calendar.get(ds, {}))
        if festivals:
            lines.append(f"  {month}.{d}  {'  '.join(festivals)}")
            found = True
    if not found:
        lines.append("  本月暂无节日")
    return "\n".join(lines)


def _cmd_monthly(month: int) -> str:
    if not 1 <= month <= 12:
        return "月份请输入 1-12"
    default_data, calendar = _get_data()
    try:
        result = run_monthly_post(month, calendar, default_data)
        return result["full_post"]
    except Exception as e:
        logger.exception("月历生成失败")
        return f"生成失败：{e}"


def _cmd_festival(month: int, day: int) -> str:
    try:
        target = date(YEAR, month, day)
    except ValueError:
        return f"{month}.{day} 不是有效日期"
    default_data, calendar = _get_data()
    ds = target.strftime("%Y-%m-%d")
    dd = calendar.get(ds, {})
    if not has_festival(dd):
        return f"{month}.{day} 没有节日"
    try:
        result = run_pipeline(month, day, dd, default_data)
        return result["full_post"]
    except Exception as e:
        logger.exception("节日配文生成失败")
        return f"生成失败：{e}"


def _cmd_tomorrow() -> str:
    """取明天的配文"""
    tomorrow = date.today() + timedelta(days=1)
    month, day = tomorrow.month, tomorrow.day
    default_data, calendar = _get_data()
    ds = tomorrow.strftime("%Y-%m-%d")
    dd = calendar.get(ds, {})

    is_first = (day == 1)
    is_festival = has_festival(dd)

    if not is_first and not is_festival:
        return "大小姐贵安"

    parts = []

    if is_first:
        try:
            result = run_monthly_post(month, calendar, default_data)
            parts.append(result["full_post"])
        except Exception as e:
            logger.exception("月历生成失败")
            parts.append(f"月历生成失败：{e}")

    if is_festival:
        try:
            result = run_pipeline(month, day, dd, default_data)
            parts.append(result["full_post"])
        except Exception as e:
            logger.exception("节日配文生成失败")
            parts.append(f"节日配文生成失败：{e}")

    # 两条分开发送，用特殊分隔符，bot.py 会据此拆成两条消息
    return "\n\n<SPLIT>\n\n".join(parts)


def _cmd_add(month: int, day: int, name: str) -> str:
    date_str = f"{YEAR}-{month:02d}-{day:02d}"
    ok, msg = add_custom_holiday(date_str, name, "其他", repeat_yearly=True)
    if ok:
        _reload_calendar()
        return f"已添加：{month}.{day} {name}"
    return msg


def _cmd_delete(month: int, day: int, name: str) -> str:
    date_str = f"{YEAR}-{month:02d}-{day:02d}"
    ok, msg = delete_custom_holiday(date_str, name)
    if ok:
        _reload_calendar()
        return f"已删除：{month}.{day} {name}"
    return f"未找到：{month}.{day} {name}"


# ── 供 scheduler 调用 ─────────────────────────────────

def check_tomorrow() -> dict:
    """
    检查明天是否需要推送。
    返回 {need_push, is_first, is_festival, festivals, month, day}
    """
    tomorrow = date.today() + timedelta(days=1)
    _, calendar = _get_data()
    ds = tomorrow.strftime("%Y-%m-%d")
    dd = calendar.get(ds, {})
    is_first = (tomorrow.day == 1)
    festivals = get_festivals(dd)
    return {
        "need_push": is_first or bool(festivals),
        "is_first": is_first,
        "is_festival": bool(festivals),
        "festivals": festivals,
        "month": tomorrow.month,
        "day": tomorrow.day,
    }
