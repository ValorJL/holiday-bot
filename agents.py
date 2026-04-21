"""
Agent 实现
每个 Agent 函数的具体业务逻辑
"""
import random
from langchain_core.messages import SystemMessage, HumanMessage

from prompts import FESTIVAL_SYSTEM, REVIEW_SYSTEM
from data_loader import get_festivals


# ── 工具函数 ──────────────────────────────────────────

def notify(state: dict, msg: str):
    """向 Streamlit 回调发送进度消息"""
    cb = state.get("status_callback")
    if cb:
        cb(msg)


def _extract_suggestion_lines(body: str) -> list:
    """提取正文中的建议行（去掉颜色推荐和标签行）"""
    lines = []
    for line in body.split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("#") or line.startswith("穿搭颜色"):
            continue
        lines.append(line)
    return lines


def _build_cleanup_line(festivals: list) -> str:
    """根据节日类型生成清理建议"""
    festivals_str = "、".join(festivals)

    renewal = ["除夕", "冬至", "水逆结束", "满月"]
    if any(f in festivals_str for f in renewal):
        area = random.choice(["书桌", "厨房台面", "零食柜", "冰箱", "床头",
                               "衣柜某一格", "浴室洗漱台", "包里", "抽屉", "玄关"])
        return f"趁今天，把{area}整理一下。"

    traffic = ["清明", "五一", "十一", "春节"]
    if any(f in festivals_str for f in traffic):
        area = random.choice(["手机相册", "下载文件夹", "收藏夹", "购物车"])
        return f"清一下{area}，删掉用不上的。"

    area = random.choice(["书桌", "厨房台面", "零食柜", "冰箱", "床头",
                           "衣柜某一格", "浴室洗漱台", "包里", "抽屉", "玄关"])
    return f"顺手整理一下{area}。"


# ── 数据 Agent ────────────────────────────────────────

def data_agent(state: dict, llm) -> dict:
    notify(state, "📅 数据 Agent：读取节日信息...")
    festivals = get_festivals(state["day_data"])
    lines = "\n".join(f"- {f}" for f in festivals)
    prompt = f"今天是{state['month']}月{state['day']}日，当天节日（按此顺序写）：\n{lines}"
    return {"festivals": festivals, "festival_prompt": prompt}


# ── 写作 Agent ────────────────────────────────────────

def writer_agent(state: dict, llm) -> dict:
    notify(state, f"✍️ 写作 Agent：生成配文（第{state['retry_count'] + 1}次）...")

    user_prompt = state["festival_prompt"]
    feedback = state.get("review_feedback", "")
    approved = state.get("approved_lines", [])

    if feedback and approved:
        user_prompt += "\n\n以下建议已通过审核，请保留不动，只补充新的建议：\n"
        user_prompt += "\n".join(approved)
        user_prompt += "\n\n补充要求：" + feedback
    elif feedback:
        user_prompt += "\n\n上一版问题：\n" + feedback
    elif approved and not feedback:
        user_prompt += "\n\n以下建议已通过，请保留，再补1-2条普通的、随手就能做的小行为：\n"
        user_prompt += "\n".join(approved)
        user_prompt += "\n\n补充方向：躺着刷一会儿视频、去超市挑最想吃的水果、穿裙子臭美一会儿、听一首喜欢的歌……这类不需要任何准备的小事"

    response = llm.invoke([
        SystemMessage(content=FESTIVAL_SYSTEM),
        HumanMessage(content=user_prompt),
    ])
    body = response.content.strip()
    return {"post_body": body}


# ── 审核 Agent ────────────────────────────────────────

def review_agent(state: dict, llm, make_post_fn) -> dict:
    notify(state, "🔎 审核 Agent：逐行检查建议...")
    body = state["post_body"]

    # 标签检查
    import re
    tag_count = len(re.findall(r'#\S+', body))
    if tag_count < 2:
        msg = f"标签不足（{tag_count} < 2）"
        notify(state, "❌ " + msg)
        return {
            "review_passed": False,
            "review_reason": msg,
            "review_feedback": msg,
            "approved_lines": [],
        }

    # 提取建议行
    suggestion_lines = _extract_suggestion_lines(body)
    if not suggestion_lines:
        msg = "未找到有效建议行"
        notify(state, "❌ " + msg)
        return {
            "review_passed": False,
            "review_reason": msg,
            "review_feedback": msg,
            "approved_lines": [],
        }

    # LLM 逐行审核
    festivals_info = "、".join(state.get("festivals", []))
    lines_text = "\n".join(suggestion_lines)
    review_prompt = "节日：" + festivals_info + "\n\n请逐行审核以下建议：\n" + lines_text

    response = llm.invoke([
        SystemMessage(content=REVIEW_SYSTEM),
        HumanMessage(content=review_prompt),
    ])
    result = response.content.strip()

    # 解析 KEEP/DROP
    approved = []
    dropped = []
    for line in result.split("\n"):
        line = line.strip()
        if line.startswith("KEEP:"):
            approved.append(line[5:].strip())
        elif line.startswith("DROP:"):
            dropped.append(line[5:].strip())

    if not approved and not dropped:
        approved = suggestion_lines

    if dropped:
        notify(state, "❌ 删除不合格建议：" + "；".join(dropped))

    # 提取颜色和标签行
    color_line = ""
    tag_line = ""
    for line in body.split("\n"):
        stripped = line.strip()
        if stripped.startswith("穿搭颜色"):
            color_line = stripped
        elif stripped.startswith("#"):
            tag_line = stripped

    # 根据通过数量补充清理建议
    festivals = state.get("festivals", [])
    if len(approved) <= 2:
        cleanup = _build_cleanup_line(festivals)
        approved.append(cleanup)
        notify(state, "➕ 补充清理建议：" + cleanup)

    # 重组正文
    new_body_parts = approved[:]
    if color_line:
        new_body_parts.append(color_line)
    if tag_line:
        new_body_parts.append(tag_line)
    new_body = "\n".join(new_body_parts)

    # 字数检查
    word_count = len([c for c in new_body if c not in ' \n\r\t'])
    if word_count < 70:
        notify(state, f"⚠️ 补充后仍过短（{word_count}字），写作 Agent 继续补充")
        return {
            "review_passed": False,
            "review_reason": f"内容过短（{word_count}字）",
            "review_feedback": "",
            "approved_lines": approved,
        }

    notify(state, "✅ 审核通过")
    return {
        "review_passed": True,
        "review_reason": "通过",
        "review_feedback": "",
        "approved_lines": approved,
        "post_body": new_body,
        "full_post": make_post_fn(new_body),
    }
