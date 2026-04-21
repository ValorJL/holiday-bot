"""
iLink Bot API 封装
直接调用腾讯 iLink HTTP API，无需任何第三方 SDK
"""
import base64
import logging
import random
import time
import secrets

import httpx

logger = logging.getLogger(__name__)

ILINK_BASE = "https://ilinkai.weixin.qq.com"


def _make_headers(bot_token: str = "") -> dict:
    """生成请求头，X-WECHAT-UIN 每次随机"""
    uin = base64.b64encode(str(random.randint(0, 2 ** 32 - 1)).encode()).decode()
    headers = {
        "Content-Type": "application/json",
        "AuthorizationType": "ilink_bot_token",
        "X-WECHAT-UIN": uin,
    }
    if bot_token:
        headers["Authorization"] = f"Bearer {bot_token}"
    return headers


def get_qrcode() -> dict:
    """获取登录二维码，返回 {qrcode, qrcode_img_content}"""
    resp = httpx.get(
        f"{ILINK_BASE}/ilink/bot/get_bot_qrcode",
        params={"bot_type": "3"},
        headers=_make_headers(),
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def poll_qrcode_status(qrcode_key: str) -> dict:
    """轮询扫码状态"""
    resp = httpx.get(
        f"{ILINK_BASE}/ilink/bot/get_qrcode_status",
        params={"qrcode": qrcode_key},
        headers=_make_headers(),
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json()


def login_interactive() -> dict:
    """
    交互式扫码登录，在终端显示二维码。
    返回 {bot_token, baseurl}
    """
    try:
        import qrcode as qr_lib
    except ImportError:
        qr_lib = None

    data = get_qrcode()
    qrcode_key = data["qrcode"]
    qrcode_url = data.get("qrcode_img_content", data.get("qrcode"))

    print("\n请用微信扫描以下二维码登录 ClawBot：\n")
    if qr_lib:
        qr = qr_lib.QRCode()
        qr.add_data(qrcode_url)
        qr.make(fit=True)
        qr.print_ascii(invert=True)
    else:
        print(f"二维码链接：{qrcode_url}\n")

    # 最多等 4 分钟
    for _ in range(120):
        time.sleep(2)
        status = poll_qrcode_status(qrcode_key)
        if status.get("bot_token"):
            logger.info("扫码登录成功")
            return {
                "bot_token": status["bot_token"],
                "baseurl": status.get("baseurl", ILINK_BASE),
            }

    raise TimeoutError("扫码超时，请重新运行")


def get_updates(baseurl: str, bot_token: str, cursor: str = "") -> dict:
    """
    长轮询拉取消息，服务器最多 hold 35 秒。
    返回 {msgs: [...], get_updates_buf: str}
    """
    resp = httpx.post(
        f"{baseurl}/ilink/bot/getupdates",
        headers=_make_headers(bot_token),
        json={
            "get_updates_buf": cursor,
            "base_info": {"channel_version": "1.0.2"},
        },
        timeout=45,
    )
    resp.raise_for_status()
    return resp.json()

def get_typing_ticket(baseurl: str, bot_token: str,
                      to_user_id: str, context_token: str) -> str:
    """获取 typing_ticket，发消息前必须调用"""
    resp = httpx.post(
        f"{baseurl}/ilink/bot/getconfig",
        headers=_make_headers(bot_token),
        json={
            "ilink_user_id": to_user_id,
            "context_token": context_token,
            "base_info": {"channel_version": "1.0.2"},
        },
        timeout=15,
    )
    resp.raise_for_status()
    return resp.json().get("typing_ticket", "")


def send_typing(baseurl: str, bot_token: str,
                to_user_id: str, typing_ticket: str, status: int):
    """发送输入状态，status=1 开始，status=2 结束"""
    if not typing_ticket:
        return
    httpx.post(
        f"{baseurl}/ilink/bot/sendtyping",
        headers=_make_headers(bot_token),
        json={
            "ilink_user_id": to_user_id,
            "typing_ticket": typing_ticket,
            "status": status,
        },
        timeout=10,
    )


def send_message(baseurl: str, bot_token: str,
                 to_user_id: str, context_token: str, text: str) -> dict:
    """发送文本消息"""
    # 1. 获取 typing_ticket
    typing_ticket = get_typing_ticket(baseurl, bot_token, to_user_id, context_token)

    # 2. 显示"正在输入"
    send_typing(baseurl, bot_token, to_user_id, typing_ticket, 1)

    # 3. 发送消息
    client_id = f"openclaw-weixin-{secrets.token_hex(16)}"
    resp = httpx.post(
        f"{baseurl}/ilink/bot/sendmessage",
        headers=_make_headers(bot_token),
        json={
            "msg": {
                "from_user_id": "",
                "to_user_id": to_user_id,
                "client_id": client_id,
                "message_type": 2,
                "message_state": 2,
                "context_token": context_token,
                "item_list": [
                    {"type": 1, "text_item": {"text": text}}
                ],
            },
            "base_info": {"channel_version": "1.0.2"},
        },
        timeout=15,
    )
    resp.raise_for_status()
    result = resp.json()
    logger.info(f"sendmessage 返回: {result}")

    # 4. 取消"正在输入"
    send_typing(baseurl, bot_token, to_user_id, typing_ticket, 2)

    return result