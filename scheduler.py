"""
定时任务
每晚 20:00 检查明天是否有节日/月历，有则通过 Server酱推送提醒。
12月30日额外推送年底更新提醒。
"""
import logging
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from config import PUSH_HOUR, PUSH_MINUTE, SERVERCHAN_KEY
from commands import check_tomorrow

logger = logging.getLogger(__name__)

# 推送时间始终以北京时间为准，不依赖服务器系统时区
_TZ = ZoneInfo("Asia/Shanghai")


def _push(title: str, content: str):
    """Server酱推送"""
    if not SERVERCHAN_KEY:
        logger.warning("SERVERCHAN_KEY 未配置，跳过推送")
        return
    try:
        resp = httpx.post(
            f"https://sctapi.ftqq.com/{SERVERCHAN_KEY}.send",
            data={"title": title, "desp": content},
            timeout=15,
        )
        result = resp.json()
        if result.get("code") == 0:
            logger.info("Server酱推送成功")
        else:
            logger.warning(f"Server酱推送异常：{result}")
    except Exception as e:
        logger.error(f"Server酱推送失败：{e}")


def _build_reminder(info: dict) -> str:
    """生成固定格式的管家提醒文案"""
    is_first = info["is_first"]
    is_festival = info["is_festival"]
    festivals = info["festivals"]

    # 节日名显示：过滤过长的条目，取前两个
    display = [f for f in festivals if len(f) <= 10][:2]
    if not display:
        display = festivals[:2]
    festival_str = "·".join(display)

    if is_first and is_festival:
        return f"主人，明日月历与节日配文均已备好，请取用。\n\n明日节日：{festival_str}"
    if is_first:
        return "主人，明日月历配文已备好，请取用。"
    return f"主人，明日是「{festival_str}」，配文已备好，请取用。"


def _daily_check():
    now_bj = datetime.now(_TZ)
    today = now_bj.date()

    # 12月30日年底提醒
    if today.month == 12 and today.day == 30:
        logger.info("12月30日，发送年底提醒")
        _push(
            title="节日数据更新提醒",
            content="主人，新年将至，请记得更新明年的节日数据。",
        )

    # 检查明天
    try:
        info = check_tomorrow()
    except Exception as e:
        logger.error(f"check_tomorrow 失败：{e}")
        return

    if not info["need_push"]:
        logger.info("明天无需推送")
        return

    content = _build_reminder(info)
    logger.info(f"推送提醒：{content[:40]}...")
    _push(title="值得庆祝的日子", content=content)


def _loop():
    logger.info(f"定时任务启动，每日 {PUSH_HOUR:02d}:{PUSH_MINUTE:02d} 执行")
    last_run_date = None
    while True:
        now = datetime.now(_TZ)
        if (now.hour == PUSH_HOUR
                and now.minute == PUSH_MINUTE
                and last_run_date != now.date()):
            last_run_date = now.date()
            logger.info(f"开始每日检查（{last_run_date}）")
            try:
                _daily_check()
            except Exception as e:
                logger.error(f"每日检查异常：{e}")
        time.sleep(30)


def start_scheduler():
    """启动定时任务后台线程"""
    t = threading.Thread(target=_loop, daemon=True, name="scheduler")
    t.start()
    return t
