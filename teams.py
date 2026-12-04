# teams.py — 团队定义与路径匹配（1.27.0）
"""本机团队配置：用户自定义团队名 + 匹配规则，扫描时给批次打团队标签。

设计原则：
- 只读取批次路径/名称等已索引字段，不访问、不修改共享盘；
- 规则支持普通关键词（子串，忽略大小写）和正则（以 re: 开头）；
- 按配置顺序匹配，第一个命中的团队生效；都不命中归入「未分组」。
"""
import os
import re
import json
import logging

from utils import BASE_DIR

CONFIG_DIR = os.path.join(BASE_DIR, "config")
TEAMS_CONFIG = os.path.join(CONFIG_DIR, "teams.json")
UNGROUPED = "未分组"

DEFAULT_TEAMS = {"version": 1, "teams": []}


def _split_patterns(value):
    if isinstance(value, str):
        return [p.strip() for p in re.split(r"[,，;；\n]+", value) if p.strip()]
    if isinstance(value, (list, tuple)):
        return [str(p).strip() for p in value if str(p).strip()]
    return []


def _normalize(data):
    teams = []
    for item in (data or {}).get("teams", []):
        if isinstance(item, str):
            item = {"name": item, "patterns": [item]}
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        teams.append({
            "name": name,
            "patterns": _split_patterns(item.get("patterns")),
            "color": str(item.get("color") or "").strip(),
        })
    return {"version": 1, "teams": teams}


def load_teams_config():
    if os.path.exists(TEAMS_CONFIG):
        try:
            with open(TEAMS_CONFIG, "r", encoding="utf-8") as f:
                data = json.load(f)
            return _normalize(data)
        except Exception:
            logging.warning("团队配置读取失败，使用空配置: %s", TEAMS_CONFIG, exc_info=True)
    return _normalize(DEFAULT_TEAMS)


def save_teams_config(config):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(TEAMS_CONFIG, "w", encoding="utf-8") as f:
            json.dump(_normalize(config), f, ensure_ascii=False, indent=2)
        return True
    except Exception:
        logging.warning("团队配置保存失败: %s", TEAMS_CONFIG, exc_info=True)
        return False


def team_names(config=None):
    config = config or load_teams_config()
    return [t["name"] for t in config.get("teams", [])]


def _match_pattern(pattern, text):
    p = (pattern or "").strip()
    if not p:
        return False
    if p.lower().startswith("re:"):
        try:
            return re.search(p[3:], text, re.IGNORECASE) is not None
        except re.error:
            return False
    return p.lower() in text.lower()


def match_team(batch, config=None):
    """根据批次字段匹配团队；batch 可含 name/rel_path/path/submitter/project。"""
    config = config or load_teams_config()
    hay = " | ".join(str(batch.get(k) or "")
                     for k in ("name", "rel_path", "path", "submitter", "project"))
    for team in config.get("teams", []):
        for pattern in team.get("patterns", []):
            if _match_pattern(pattern, hay):
                return team["name"]
    return UNGROUPED


def apply_teams(batches, config=None):
    """就地给批次列表补 team 字段并返回。"""
    config = config or load_teams_config()
    for batch in batches:
        batch["team"] = match_team(batch, config)
    return batches
