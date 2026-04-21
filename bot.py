"""
主进程
- 启动定时任务线程
- iLink 长轮询收消息
- 解析命令，发回回复
"""
import logging
import sys
import time

import ilink
import session as sess
from commands import handle
from config import MY_WECHAT_ID
from scheduler import start_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def _ensure_login() -> dict:
    """返回 {bot_token, baseurl}，没有凭证则扫码登录"""
    creds = sess.get_credentials()
    if creds:
        logger.info("使用已保存的登录凭证")
        return creds
    logger.info("未找到凭证，开始扫码登录")
    result = ilink.login_interactive()
    sess.save_credentials(result["bot_token"], result["baseurl"])
    return result


def _send(baseurl: str, bot_token: str,
          to_user: str, context_token: str, text: str):
    """
    发送回复。
    如果文本含 <SPLIT> 分隔符（月历+节日两条），拆成两条消息分别发送。
    """
    SPLIT = "\n\n<SPLIT>\n\n"
    parts = text.split(SPLIT) if SPLIT in text else [text]

    for i, part in enumerate(parts):
        try:
            ilink.send_message(baseurl, bot_token, to_user, context_token, part)
            if i < len(parts) - 1:
                time.sleep(0.8)
        except Exception as e:
            logger.error(f"发送消息失败：{e}")


def _process(msg: dict, bot_token: str, baseurl: str):
    """处理单条入站消息"""
    logger.info(f"收到原始消息: {msg}")
    # 只处理用户发来的消息（message_type=1）
    if msg.get("message_type") != 1:
        return

    from_user = msg.get("from_user_id", "")
    context_token = msg.get("context_token", "")

    # 记录自己的 user_id（首次收到消息时写入 session，方便填 .env）
    if from_user:
        sess.save_user_id(from_user)

    # 只响应主人
    if MY_WECHAT_ID and from_user != MY_WECHAT_ID:
        return

    # 取文本内容
    text = ""
    for item in msg.get("item_list", []):
        if item.get("type") == 1:
            text = item.get("text_item", {}).get("text", "").strip()
            break

    if not text:
        return

    logger.info(f"收到命令：{text!r}")
    reply = handle(text)

    if not reply:
        logger.info("未识别命令，不回复")
        return

    _send(baseurl, bot_token, from_user, context_token, reply)


def main():
    logger.info("=== 值得庆祝的日子 Bot 启动 ===")

    creds = _ensure_login()
    bot_token = creds["bot_token"]
    baseurl = creds["baseurl"]

    start_scheduler()

    cursor = sess.get_cursor()
    logger.info("开始监听消息...")

    consecutive_errors = 0

    while True:
        try:
            data = ilink.get_updates(baseurl, bot_token, cursor)

            new_cursor = data.get("get_updates_buf")
            if new_cursor:
                cursor = new_cursor
                sess.save_cursor(cursor)

            for msg in data.get("msgs") or []:
                try:
                    _process(msg, bot_token, baseurl)
                except Exception as e:
                    logger.error(f"处理消息异常：{e}", exc_info=True)

            consecutive_errors = 0

        except Exception as e:
            consecutive_errors += 1
            logger.error(f"长轮询异常（第{consecutive_errors}次）：{e}")

            if consecutive_errors >= 3:
                logger.warning("连续失败，尝试重新登录...")
                try:
                    sess.clear_credentials()
                    creds = _ensure_login()
                    bot_token = creds["bot_token"]
                    baseurl = creds["baseurl"]
                    cursor = ""
                    consecutive_errors = 0
                except Exception as login_err:
                    logger.error(f"重新登录失败：{login_err}")
                    time.sleep(60)
            else:
                time.sleep(5)


if __name__ == "__main__":
    main()
