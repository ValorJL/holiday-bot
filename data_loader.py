"""
数据加载模块
负责读取 data_2026.json 和 custom_holidays.json，合并成统一的日历结构
"""
import json
import os
from datetime import date, datetime
from config import DATA_FILE, CUSTOM_HOLIDAYS_FILE, YEAR


# ── 加载原始数据 ───────────────────────────────────────

def load_default_data() -> dict:
    """加载 data_2026.json"""
    with open(DATA_FILE, encoding="utf-8") as f:
        return json.load(f)


def load_custom_holidays() -> list:
    """加载 custom_holidays.json，文件不存在时返回空列表"""
    if not os.path.exists(CUSTOM_HOLIDAYS_FILE):
        return []
    with open(CUSTOM_HOLIDAYS_FILE, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("holidays", [])


def save_custom_holidays(holidays: list):
    """保存自定义节日列表到文件"""
    with open(CUSTOM_HOLIDAYS_FILE, "w", encoding="utf-8") as f:
        json.dump({"holidays": holidays}, f, ensure_ascii=False, indent=2)


# ── 自定义节日增删 ────────────────────────────────────

def add_custom_holiday(date_str: str, name: str, holiday_type: str, repeat_yearly: bool):
    """
    添加一条自定义节日
    date_str: "YYYY-MM-DD"
    holiday_type: "中国" / "外国" / "节气" / "其他"
    """
    holidays = load_custom_holidays()

    # 防止重复添加
    for h in holidays:
        if h["date"] == date_str and h["name"] == name:
            return False, "该节日已存在"

    holidays.append({
        "date": date_str,
        "name": name,
        "type": holiday_type,
        "repeat_yearly": repeat_yearly
    })
    save_custom_holidays(holidays)
    return True, "添加成功"


def delete_custom_holiday(date_str: str, name: str):
    """删除一条自定义节日"""
    holidays = load_custom_holidays()
    original_len = len(holidays)
    holidays = [h for h in holidays if not (h["date"] == date_str and h["name"] == name)]
    if len(holidays) == original_len:
        return False, "未找到该节日"
    save_custom_holidays(holidays)
    return True, "删除成功"


# ── 构建日历结构 ──────────────────────────────────────

def _empty_day() -> dict:
    return {"水逆": [], "中国": [], "节气": [], "外国": [], "新满月": [], "其他": []}


def _add(cal: dict, date_str: str, category: str, value: str):
    if date_str not in cal:
        cal[date_str] = _empty_day()
    if value not in cal[date_str][category]:
        cal[date_str][category].append(value)


def build_calendar(data: dict, year: int = YEAR) -> dict:
    """
    合并默认数据 + 自定义节日，返回完整日历
    格式：{"YYYY-MM-DD": {"水逆": [], "中国": [], ...}}
    """
    cal = {}

    # 默认数据
    for ds, name in data.get("solar_terms", {}).items():
        _add(cal, ds, "节气", name)
    for ds, name in data.get("chinese_holidays", {}).items():
        _add(cal, ds, "中国", name)
    for ds, name in data.get("foreign_holidays", {}).items():
        _add(cal, ds, "外国", name)
    for phase in data.get("moon_phases", []):
        label = f"{phase['sign']}{phase['type']}（{phase['time']}）"
        _add(cal, phase["date"], "新满月", label)
    for ds in data.get("mercury_retrograde_end", []):
        _add(cal, ds, "水逆", "水逆结束🎉")

    # 自定义节日（支持 repeat_yearly）
    custom = load_custom_holidays()
    for h in custom:
        ds = h["date"]
        # 每年重复：替换年份为当前 YEAR
        if h.get("repeat_yearly"):
            try:
                original = datetime.strptime(ds, "%Y-%m-%d")
                ds = original.replace(year=year).strftime("%Y-%m-%d")
            except ValueError:
                continue  # 日期无效则跳过（如2月29日）
        category = h.get("type", "其他")
        if category not in _empty_day():
            category = "其他"
        _add(cal, ds, category, h["name"])

    return cal


# ── 节日查询工具函数 ──────────────────────────────────

def get_festivals(day_data: dict) -> list:
    """按优先级返回当天所有节日，顺序：水逆 > 中国 > 节气 > 外国 > 新满月 > 其他"""
    parts = []
    for category in ["水逆", "中国", "节气", "外国", "新满月", "其他"]:
        parts += day_data.get(category, [])
    return parts


def has_festival(day_data: dict) -> bool:
    """判断当天是否有节日（触发条件）"""
    return bool(get_festivals(day_data))


def build_title(month: int, day: int, day_data: dict) -> str:
    """生成帖子标题，如 '4.5  清明  谷雨'"""
    parts = get_festivals(day_data)
    d = date(YEAR, month, day)
    if d.weekday() == 4 and parts:   # 星期五且有节日时追加
        parts.append("星期五")
    return f"{month}.{day}  {'  '.join(parts)}" if parts else ""


def get_exam_reminders(data: dict, month: int) -> list:
    """返回当月考试/报名提醒列表"""
    reminders = []
    for exam, schedule in data.get("exam_schedule", {}).items():
        for item in schedule.get("报名", []):
            if item["month"] == month:
                note = item["note"].replace("约", "").strip()
                reminders.append(f"{exam} 报名 {note}")
        for item in schedule.get("考试", []):
            if item["month"] == month:
                note = item["note"].replace("约", "").strip()
                reminders.append(f"{exam} 考试 {note}")
    return reminders
