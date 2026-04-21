"""
全局配置
"""
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(BASE_DIR, ".env"))

# ── 年份 ──────────────────────────────────────────────
YEAR = 2026

# ── 数据文件路径 ──────────────────────────────────────
DATA_FILE            = os.path.join(BASE_DIR, "data_2026.json")
CUSTOM_HOLIDAYS_FILE = os.path.join(BASE_DIR, "custom_holidays.json")
SESSION_FILE         = os.path.join(BASE_DIR, "session.json")

# ── DeepSeek ──────────────────────────────────────────
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")
DEEPSEEK_API_URL = "https://api.deepseek.com/v1"
DEEPSEEK_MODEL   = "deepseek-chat"

# ── Server酱 ──────────────────────────────────────────
SERVERCHAN_KEY = os.getenv("SERVERCHAN_KEY", "")

# ── 微信 ──────────────────────────────────────────────
# 首次运行后从 session.json 的 user_id 字段复制过来
MY_WECHAT_ID = os.getenv("MY_WECHAT_ID", "")

# ── 定时推送时间（服务器本地时间）────────────────────
PUSH_HOUR   = 20
PUSH_MINUTE = 0

# ── Pipeline 参数 ──────────────────────────────────────
MAX_RETRIES = 2

# ── 固定开头 ──────────────────────────────────────────
HEADER = "无趣的生活需要仪式感和盼头，\n恰好今天也值得庆祝˶•ᴗ•˶\n\n今天可以这样："
