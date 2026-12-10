# config.py — 独立图片查看器 设置存取
"""快捷键等查看器设置复用主项目的 config/settings.json（避免另造无关配置系统）。

结构：settings.json 下加一个 "image_viewer" 子键，例如：
    "image_viewer": {
        "shortcuts": { "prev": "Left", "next": "Right", ... },
        "pan_button": "right"
    }
本模块既可被主程序（Streamlit）调用，也可被查看器 subprocess 直接读取，
因为它是纯文件读写，不依赖 st.session_state。
"""
import os
import json
import logging

logger = logging.getLogger(__name__)

# 快捷键默认值（规范推荐）
DEFAULT_SHORTCUTS = {
    "prev": "Left",       # 上一张
    "next": "Right",      # 下一张
    "zoom_in": "+",       # 放大
    "zoom_out": "-",      # 缩小
    "fit": "0",           # 适应窗口
    "hundred": "1",       # 100%
    "capture": "S",       # 截图
    "tool_select": "V",   # 选择工具
    "tool_arrow": "A",    # 箭头工具
    "tool_rect": "R",     # 矩形工具
    "tool_ellipse": "O",  # 椭圆工具
    "tool_pen": "P",      # 画笔工具
    "tool_text": "T",     # 文字工具
    "undo": "Ctrl+Z",     # 撤销
    "redo": "Ctrl+Y",     # 前进（重做）
    "close": "Esc",       # 关闭 Viewer
}

# 平移方式默认：鼠标右键拖动
DEFAULT_PAN_BUTTON = "right"

# 视图锁定默认：关闭（用户开启后持久化，切换图片/面板时保持缩放区域）
DEFAULT_LOCK_VIEW = False
# 左右缩放同步默认：关闭（各看各的，互不跳动）；开启后缩放/平移作用到两侧
DEFAULT_SYNC_ZOOM = False

# 查看器模式：内置 Image Viewer / 系统默认查看器
# 注意：此 viewer_mode 指“用哪个查看器打开”，与下面的 layout_mode（布局）不同。
MODE_BUILTIN = "builtin"     # 使用本次新增的独立 Image Viewer
MODE_SYSTEM = "system"       # 沿用系统默认图片打开方式
DEFAULT_VIEWER_MODE = MODE_BUILTIN

VIEWER_MODE_LABELS = {
    MODE_BUILTIN: "内置图片查看器",
    MODE_SYSTEM: "系统默认查看器",
}

# 查看器布局：单图 / 双图并排（v1.22.0）
LAYOUT_SINGLE = "single"
LAYOUT_DUAL = "dual"
DEFAULT_LAYOUT_MODE = LAYOUT_SINGLE

LAYOUT_MODE_LABELS = {
    LAYOUT_SINGLE: "单图",
    LAYOUT_DUAL: "双图并排",
}

# 小写后 -> 中文显示名（用于主程序配置面板）
SHORTCUT_LABELS = {
    "prev": "上一张",
    "next": "下一张",
    "zoom_in": "放大",
    "zoom_out": "缩小",
    "fit": "适应窗口",
    "hundred": "100%",
    "capture": "截图",
    "tool_select": "选择工具",
    "tool_arrow": "箭头工具",
    "tool_rect": "矩形工具",
    "tool_ellipse": "椭圆工具",
    "tool_pen": "画笔工具",
    "tool_text": "文字工具",
    "undo": "撤销",
    "redo": "前进（重做）",
    "close": "关闭",
}


def _settings_file():
    # 复用主程序设置文件；若能拿到 BASE_DIR 则用之，否则回退到相对 config/
    try:
        from utils import BASE_DIR
        return os.path.join(BASE_DIR, "config", "settings.json")
    except Exception:
        here = os.path.dirname(os.path.abspath(__file__))
        return os.path.join(os.path.dirname(here), "config", "settings.json")


def _read_all():
    """读取整个 settings.json，失败返回空 dict。"""
    p = _settings_file()
    if not os.path.isfile(p):
        return {}
    try:
        with open(p, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception as e:
        # 配置缺失/损坏时安全回退默认值，但保留可诊断日志
        logger.warning("查看器配置读取失败，使用默认值: %s (%s)", p, e)
        return {}


def _write_all(all_data):
    """写回整个 settings.json（原子写），保留其他键。"""
    p = _settings_file()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(all_data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)


def _is_valid_sequence(value):
    """校验单个快捷键值：必须是非空字符串，且每个 '+' 分段都非空。
    允许形如 "Left" / "Ctrl+Z" / "+" / "-" / "0" 等单键或组合键。"""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text:
        return False
    if text == "+":            # 单键 Plus 本身合法
        return True
    tokens = [t.strip() for t in text.split("+")]
    return all(tokens)


def _normalize_with_issues(shortcuts):
    """内部实现：返回 (clean, issues)。"""
    src = shortcuts if isinstance(shortcuts, dict) else {}
    clean = {}
    issues = []
    for k, dv in DEFAULT_SHORTCUTS.items():
        raw = src.get(k, dv)
        if _is_valid_sequence(raw):
            clean[k] = raw.strip()
        else:
            clean[k] = dv
            if k in src:
                issues.append(f"{k}=非法值→{dv}")
    # 冲突消解：同一按键序列只能绑定一个动作
    used = {}
    for k in DEFAULT_SHORTCUTS:
        canon = clean[k].lower()
        if canon in used:
            issues.append(f"{k}与{used[canon]}冲突→{DEFAULT_SHORTCUTS[k]}")
            clean[k] = DEFAULT_SHORTCUTS[k]
        else:
            used[canon] = k
    return clean, issues


def normalize_shortcuts(shortcuts, log_issues=False):
    """把任意来源的快捷键映射归一化为完整、合法的结构。
    - 缺失字段：回退默认值
    - 空值/非法值：回退默认值
    - 冲突（多个动作映射到同一键）：后者回退默认值
    返回干净的深拷贝 dict，不修改入参。"""
    clean, issues = _normalize_with_issues(shortcuts)
    if issues and log_issues:
        logger.warning("查看器快捷键配置存在问题，已回退默认: %s", "; ".join(issues))
    return clean


def get_viewer_settings():
    """返回 image_viewer 配置（与默认值合并、校验后的完整结构）。"""
    all_data = _read_all()
    v = all_data.get("image_viewer", {}) if isinstance(all_data, dict) else {}
    if not isinstance(v, dict):
        v = {}
    shortcuts = v.get("shortcuts", {}) or {}
    layout_mode = v.get("layout_mode", DEFAULT_LAYOUT_MODE)
    if layout_mode not in (LAYOUT_SINGLE, LAYOUT_DUAL):
        logger.warning("查看器 layout_mode 非法(%r)，回退 single", layout_mode)
        layout_mode = DEFAULT_LAYOUT_MODE
    return {
        "shortcuts": normalize_shortcuts(shortcuts, log_issues=True),
        "pan_button": v.get("pan_button", DEFAULT_PAN_BUTTON),
        "viewer_mode": v.get("viewer_mode", DEFAULT_VIEWER_MODE),
        "layout_mode": layout_mode,
        "lock_view": bool(v.get("lock_view", DEFAULT_LOCK_VIEW)),
        "sync_zoom": bool(v.get("sync_zoom", DEFAULT_SYNC_ZOOM)),
    }


def save_viewer_mode(mode):
    """保存查看器模式（builtin/system），持久化到 settings.json。"""
    if mode not in (MODE_BUILTIN, MODE_SYSTEM):
        mode = DEFAULT_VIEWER_MODE
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["viewer_mode"] = mode
    all_data["image_viewer"] = v
    _write_all(all_data)


def get_viewer_mode():
    return get_viewer_settings().get("viewer_mode", DEFAULT_VIEWER_MODE)


def save_layout_mode(mode):
    """保存查看器布局（single/dual），持久化到 settings.json。"""
    if mode not in (LAYOUT_SINGLE, LAYOUT_DUAL):
        mode = DEFAULT_LAYOUT_MODE
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["layout_mode"] = mode
    all_data["image_viewer"] = v
    _write_all(all_data)


def get_layout_mode():
    return get_viewer_settings().get("layout_mode", DEFAULT_LAYOUT_MODE)


def save_lock_view(enabled):
    """保存视图锁定开关（切换图片/面板保持缩放区域），持久化到 settings.json。"""
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["lock_view"] = bool(enabled)
    all_data["image_viewer"] = v
    _write_all(all_data)


def get_lock_view():
    return bool(get_viewer_settings().get("lock_view", DEFAULT_LOCK_VIEW))


def save_sync_zoom(enabled):
    """保存左右缩放同步开关，持久化到 settings.json。"""
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["sync_zoom"] = bool(enabled)
    all_data["image_viewer"] = v
    _write_all(all_data)


def get_sync_zoom():
    return bool(get_viewer_settings().get("sync_zoom", DEFAULT_SYNC_ZOOM))


def save_shortcuts(shortcuts):
    """保存快捷键映射（校验合法值 + 冲突消解）。
    返回问题列表（已回退默认的字段），供 UI 提示。"""
    clean, issues = _normalize_with_issues(shortcuts)
    if issues:
        logger.warning("查看器快捷键保存时发现问题，已回退默认: %s", "; ".join(issues))
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["shortcuts"] = clean
    all_data["image_viewer"] = v
    _write_all(all_data)
    return issues


def save_pan_button(button):
    all_data = _read_all()
    if not isinstance(all_data, dict):
        all_data = {}
    v = all_data.get("image_viewer", {}) or {}
    if not isinstance(v, dict):
        v = {}
    v["pan_button"] = button if button in ("left", "right", "middle") else DEFAULT_PAN_BUTTON
    all_data["image_viewer"] = v
    _write_all(all_data)


def qkeys_for(shortcuts):
    """把快捷键名转成 Qt 可用的按键序列（部分别名归一化）。
    值可能是单个键名，或形如 "Ctrl+Z" 的组合；仅做去空格与别名归并。"""
    out = {}
    alias = {
        "esc": "Esc",
        "left": "Left",
        "right": "Right",
        "up": "Up",
        "down": "Down",
        "space": "Space",
        "enter": "Enter",
        "return": "Return",
    }
    for k, v in (shortcuts or {}).items():
        if not isinstance(v, str):
            continue
        text = v.strip()
        if not text:
            continue
        # 单键 "+" 本身就是 Plus 键名，不能按组合键分隔符拆分
        if text == "+":
            out[k] = "+"
            continue
        tokens = [t.strip() for t in text.split("+") if t.strip()]
        if not tokens:
            continue
        norm = [alias.get(t.lower(), t) for t in tokens]
        out[k] = "+".join(norm)
    return out
