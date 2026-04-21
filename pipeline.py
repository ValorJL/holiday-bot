"""
AI 配文生成
"""
from datetime import date

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from config import (
    DEEPSEEK_API_KEY, DEEPSEEK_API_URL, DEEPSEEK_MODEL,
    HEADER, YEAR,
)
from data_loader import build_title, get_exam_reminders, get_festivals
from graph import PIPELINE, PostState
from prompts import FOOTER_SYSTEM, MONTHLY_SYSTEM


def _get_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=DEEPSEEK_MODEL,
        api_key=DEEPSEEK_API_KEY,
        base_url=DEEPSEEK_API_URL,
        temperature=0.7,
        max_tokens=1000,
    )


def _generate_footer(llm: ChatOpenAI, theme: str) -> str:
    """
    单独调用一次 LLM 生成结尾短句。
    theme 示例：
      节日帖 → "清明节"
      月历帖 → "三月，樱花、春笋"
    """
    resp = llm.invoke([
        SystemMessage(content=FOOTER_SYSTEM),
        HumanMessage(content=theme),
    ])
    return resp.content.strip()


def _make_post_with_header(body: str) -> str:
    """只加 HEADER，footer 在外层单独追加"""
    return f"{HEADER}\n\n{body}"


def _make_post(body_with_header: str, footer: str) -> str:
    return f"{body_with_header}\n\n{footer}"


# ── 节日帖 ────────────────────────────────────────────

def run_pipeline(
    month: int,
    day: int,
    day_data: dict,
    default_data: dict,
    status_callback=None,
) -> dict:
    """
    生成单天节日配文。
    返回 {"date": str, "title": str, "full_post": str, "review_reason": str}
    """
    llm = _get_llm()

    # 结尾短句主题：当天所有节日名
    festivals = get_festivals(day_data)
    footer_theme = "、".join(festivals)

    initial_state: PostState = {
        "year": YEAR,
        "month": month,
        "day": day,
        "day_data": day_data,
        "default_data": default_data,
        "festivals": [],
        "festival_prompt": "",
        "post_body": "",
        "full_post": "",
        "review_passed": False,
        "review_reason": "",
        "review_feedback": "",
        "approved_lines": [],
        "retry_count": 0,
        "status_callback": status_callback,
        "_llm": llm,
        # review_agent 调用此函数拼装 full_post，这里只加 HEADER
        # footer 在正文确定后在下面单独生成并追加
        "_make_post": _make_post_with_header,
    }

    result = PIPELINE.invoke(initial_state)

    # full_post 此时是 HEADER + 正文，极端情况下可能为空
    body_with_header = result.get("full_post") or f"{HEADER}\n\n（生成失败，请重新发送命令）"

    # 生成结尾短句并追加
    footer = _generate_footer(llm, footer_theme)
    full_post = _make_post(body_with_header, footer)

    title = build_title(month, day, day_data)
    date_str = date(YEAR, month, day).strftime("%Y-%m-%d")

    return {
        "date": date_str,
        "title": title,
        "full_post": full_post,
        "review_reason": result.get("review_reason", ""),
    }


# ── 月历帖 ────────────────────────────────────────────

def run_monthly_post(
    month: int,
    calendar: dict,
    default_data: dict,
    status_callback=None,
) -> dict:
    """
    生成月历配文。
    返回 {"date": str, "title": str, "full_post": str}
    """
    if status_callback:
        status_callback(f"生成 {month} 月月历帖...")

    llm = _get_llm()

    # 本月节日列表
    events = []
    for d in range(1, 32):
        try:
            ds = date(YEAR, month, d).strftime("%Y-%m-%d")
        except ValueError:
            break
        dd = calendar.get(ds, {})
        parts = get_festivals(dd)
        if parts:
            events.append(f"• {month}.{d}  {'  '.join(parts)}")
    events_text = "\n".join(events) if events else "本月暂无特别节日"

    # 考试提醒
    exam_items = get_exam_reminders(default_data, month)
    exam_line = "\n".join(f"📝 {item}" for item in exam_items) if exam_items else ""

    # 时令
    seasonal = default_data.get("seasonal_info", {}).get(str(month), {})
    flowers = seasonal.get("花", "暂无")
    foods = seasonal.get("食物", "暂无")

    seasonal_prompt = (
        f"现在是{month}月。\n"
        f"本月花卉：{flowers}\n"
        f"本月时令食物：{foods}\n\n"
        f"请写2-4条温柔的时令种草文字。"
    )
    seasonal_resp = llm.invoke([
        SystemMessage(content=MONTHLY_SYSTEM),
        HumanMessage(content=seasonal_prompt),
    ])
    seasonal_body = seasonal_resp.content.strip()

    # 结尾短句主题：月份 + 时令
    footer_theme = f"{month}月"
    if flowers != "暂无":
        footer_theme += f"，{flowers}"
    if foods != "暂无":
        footer_theme += f"、{foods}"
    footer = _generate_footer(llm, footer_theme)

    # 拼装正文
    body_parts = [f"🗓 {month}月值得庆祝的日子：\n{events_text}"]
    if exam_line:
        body_parts.append(exam_line)
    body_parts.append(seasonal_body)
    body = "\n\n".join(body_parts)

    full_post = _make_post(_make_post_with_header(body), footer)
    date_str = date(YEAR, month, 1).strftime("%Y-%m-%d")

    return {
        "date": date_str,
        "title": f"{month}月 月历来啦 🗓",
        "full_post": full_post,
    }
