"""
Session 管理
只保存两件事：iLink 登录凭证、长轮询游标
"""
import json
import os
import time

from config import SESSION_FILE


def _load() -> dict:
    if not os.path.exists(SESSION_FILE):
        return {}
    with open(SESSION_FILE, encoding="utf-8") as f:
        return json.load(f)


def _save(data: dict):
    with open(SESSION_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── 登录凭证 ──────────────────────────────────────────

def get_credentials() -> dict | None:
    """返回 {bot_token, baseurl} 或 None"""
    return _load().get("credentials")


def save_credentials(bot_token: str, baseurl: str):
    d = _load()
    d["credentials"] = {
        "bot_token": bot_token,
        "baseurl": baseurl,
        "login_time": time.time(),
    }
    _save(d)


def clear_credentials():
    d = _load()
    d.pop("credentials", None)
    _save(d)


# ── 长轮询游标 ────────────────────────────────────────

def get_cursor() -> str:
    return _load().get("cursor", "")


def save_cursor(cursor: str):
    d = _load()
    d["cursor"] = cursor
    _save(d)


# ── 首次收到消息时记录自己的 user_id（方便填 .env）──

def save_user_id(user_id: str):
    d = _load()
    if "user_id" not in d:
        d["user_id"] = user_id
        _save(d)
