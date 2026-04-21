"""
LangGraph 图定义
只负责节点连接和状态机编排，不包含业务逻辑
"""
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

from config import MAX_RETRIES
from agents import data_agent, writer_agent, review_agent, notify


# ── Graph State ───────────────────────────────────────

class PostState(TypedDict):
    # 输入
    year: int
    month: int
    day: int
    day_data: dict
    default_data: dict

    # 数据 Agent 输出
    festivals: list
    festival_prompt: str

    # 写作 Agent 输出
    post_body: str
    full_post: str

    # 审核 Agent 输出
    review_passed: bool
    review_reason: str
    review_feedback: str
    approved_lines: list
    retry_count: int

    # 状态回调
    status_callback: Optional[object]

    # LLM 实例（通过 state 传递避免重复初始化）
    _llm: Optional[object]
    _make_post: Optional[object]


# ── 节点包装函数 ──────────────────────────────────────

def _data_node(state: PostState) -> dict:
    return data_agent(state, state["_llm"])


def _writer_node(state: PostState) -> dict:
    return writer_agent(state, state["_llm"])


def _review_node(state: PostState) -> dict:
    return review_agent(state, state["_llm"], state["_make_post"])


def _should_retry(state: PostState) -> str:
    if state["review_passed"]:
        return "pass"
    if state["retry_count"] >= MAX_RETRIES:
        notify(state, "⚠️ 已达最大重试次数，保留当前结果")
        return "pass"
    return "retry"


def _increment_retry(state: PostState) -> dict:
    return {"retry_count": state["retry_count"] + 1}


# ── 构建图 ────────────────────────────────────────────

def build_graph():
    graph = StateGraph(PostState)

    graph.add_node("data",      _data_node)
    graph.add_node("writer",    _writer_node)
    graph.add_node("review",    _review_node)
    graph.add_node("increment", _increment_retry)

    graph.set_entry_point("data")
    graph.add_edge("data",      "writer")
    graph.add_edge("writer",    "review")
    graph.add_conditional_edges(
        "review",
        _should_retry,
        {"pass": END, "retry": "increment"},
    )
    graph.add_edge("increment", "writer")

    return graph.compile()


PIPELINE = build_graph()
