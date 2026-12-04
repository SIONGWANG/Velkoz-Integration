# identity.py — 验收员身份与名单（1.27.0）
"""本机验收员名单与姓名规范化。

设计原则：
- 名单保存在本机 config/verifiers.json，可导入导出，不写共享盘；
- 姓名匹配先做规范化（全角转半角、去空白），再精确比较，绝不模糊猜测；
- 记录 CSV 里有「验收员」时以 CSV 为准；缺失时才用名单去匹配目录名，
  名单里找不到就记「未署名」，避免把批次片段误当成姓名。
"""
import os
import re
import json
import logging
import unicodedata

from utils import BASE_DIR

CONFIG_DIR = os.path.join(BASE_DIR, "config")
VERIFIERS_CONFIG = os.path.join(CONFIG_DIR, "verifiers.json")
UNSIGNED = "未署名"

DEFAULT_ROSTER = {"version": 1, "verifiers": []}


def normalize_name(name):
    """全角转半角、去掉所有空白，用于精确比较。"""
    s = unicodedata.normalize("NFKC", str(name or ""))
    s = re.sub(r"\s+", "", s)
    return s.strip()


def _normalize_roster(data):
    rows = []
    for item in (data or {}).get("verifiers", []):
        if isinstance(item, str):
            item = {"name": item}
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        rows.append({
            "name": name,
            "team": str(item.get("team") or "").strip(),
            "active": bool(item.get("active", True)),
        })
    return {"version": 1, "verifiers": rows}


def load_roster():
    if os.path.exists(VERIFIERS_CONFIG):
        try:
            with open(VERIFIERS_CONFIG, "r", encoding="utf-8") as f:
                return _normalize_roster(json.load(f))
        except Exception:
            logging.warning("验收员名单读取失败，使用空名单: %s", VERIFIERS_CONFIG, exc_info=True)
    return _normalize_roster(DEFAULT_ROSTER)


def save_roster(data):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(VERIFIERS_CONFIG, "w", encoding="utf-8") as f:
            json.dump(_normalize_roster(data), f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        logging.warning("验收员名单保存失败: %s", VERIFIERS_CONFIG, exc_info=True)
        return False


def roster_names(active_only=True):
    roster = load_roster()
    return [v["name"] for v in roster.get("verifiers", [])
            if (v.get("active", True) or not active_only)]


def add_verifier(name, team=""):
    clean = str(name or "").strip()
    if not clean:
        return False
    roster = load_roster()
    names = {normalize_name(v["name"]) for v in roster["verifiers"]}
    if normalize_name(clean) in names:
        return True
    roster["verifiers"].append({"name": clean, "team": str(team or "").strip(), "active": True})
    return save_roster(roster)


def canonical_name(name, names=None):
    """把姓名对齐到名单里的写法；名单里没有就返回去掉首尾空白的原名。"""
    raw = str(name or "").strip()
    norm = normalize_name(raw)
    if not norm:
        return ""
    for candidate in (names if names is not None else roster_names(False)):
        if normalize_name(candidate) == norm:
            return candidate
    return raw


def exact_match(name, names=None):
    norm = normalize_name(name)
    if not norm:
        return ""
    for candidate in (names if names is not None else roster_names(False)):
        if normalize_name(candidate) == norm:
            return candidate
    return ""


def match_name_in_text(text, names=None):
    """在文本里找名单中的姓名；多个命中时取最长的，避免“张三”误配“张三丰”。"""
    hay = normalize_name(text)
    if not hay:
        return ""
    hits = []
    for candidate in (names if names is not None else roster_names(False)):
        norm = normalize_name(candidate)
        if norm and norm in hay:
            hits.append((len(norm), candidate))
    if not hits:
        return ""
    hits.sort(key=lambda x: x[0], reverse=True)
    return hits[0][1]
