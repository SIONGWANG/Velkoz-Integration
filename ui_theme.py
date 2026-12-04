# ui_theme.py — 深色 / 浅色主题（1.27.0）
"""运行时可切换的主题样式。

浅色是应用原有外观，不需要额外覆盖；深色通过 Streamlit 暴露的 CSS 变量
加上对主要控件的覆盖实现，切换后立即生效，无需重启。
"""

THEMES = ("light", "dark")
THEME_LABELS = {"light": "浅色", "dark": "深色"}


def normalize_theme(value):
    return "dark" if str(value or "").strip().lower() in ("dark", "深色", "night") else "light"


DARK_CSS = """
<style>
/* ── 深色主题：基础变量 ── */
.stApp, [data-testid="stAppViewContainer"] {
    --background-color: #0b1220;
    --secondary-background-color: #111a2e;
    --text-color: #e6edf7;
    --primary-color: #2dd4bf;
    background: #0b1220 !important;
    color: #e6edf7 !important;
}
[data-testid="stMain"], [data-testid="stAppViewBlockContainer"] { background: #0b1220 !important; }
[data-testid="stMarkdownContainer"], [data-testid="stMarkdownContainer"] p,
[data-testid="stMarkdownContainer"] li, [data-testid="stMarkdownContainer"] span,
label, [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] label,
h1, h2, h3, h4, h5, h6 { color: #e6edf7 !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p { color: #8b9bb4 !important; }
a { color: #38bdf8 !important; }
hr { border-color: #1e2b3f !important; }

/* ── 指标卡 ── */
div[data-testid="stMetric"] {
    background: #111a2e !important;
    border: 1px solid #1e2b3f !important;
    border-radius: 10px !important;
}
div[data-testid="stMetric"] * { color: #e6edf7 !important; }
div[data-testid="stMetric"] div[data-testid="stMetricLabel"] * { color: #8b9bb4 !important; }

/* ── 按钮（保留状态按钮颜色） ── */
div[data-testid="stButton"] button[kind="secondary"]:not([data-status]) {
    background: #16223a !important; color: #cbd5e1 !important; border-color: #24334a !important;
}
div[data-testid="stButton"] button[kind="secondary"]:not([data-status]):hover {
    background: #1c2b47 !important; border-color: #2dd4bf !important; color: #e6edf7 !important;
}
div[data-testid="stButton"] button[kind="primary"]:not([data-status]) {
    background: #134e4a !important; color: #ccfbf1 !important; border-color: #2dd4bf !important;
}
div[data-testid="stButton"] button[kind="primary"]:not([data-status]):hover {
    background: #115e59 !important;
}

/* ── 输入框 / 下拉 / 文本域 ── */
div[data-baseweb="input"], div[data-baseweb="select"] > div,
div[data-baseweb="textarea"], textarea, input {
    background: #0e1727 !important; color: #e6edf7 !important; border-color: #24334a !important;
}
div[data-baseweb="select"] svg { color: #8b9bb4 !important; }
div[data-baseweb="popover"] { background: #111a2e !important; }
div[data-baseweb="menu"] { background: #111a2e !important; }
div[data-baseweb="menu"] li { color: #e6edf7 !important; }

/* ── Pills / 分段控件 ── */
div[data-testid="stPills"] > button, div[data-testid="stPills"] > label,
div[data-testid="stSegmentedControl"] > * {
    background: #16223a !important; color: #cbd5e1 !important; border-color: transparent !important;
}
div[data-testid="stPills"] > button:hover, div[data-testid="stPills"] > label:hover,
div[data-testid="stSegmentedControl"] > *:hover {
    background: #1c2b47 !important; border-color: #2dd4bf !important;
}
div[data-testid="stPills"] > [aria-checked="true"],
div[data-testid="stSegmentedControl"] > [data-selected="true"] {
    background: #134e4a !important; color: #ccfbf1 !important;
    border-color: #2dd4bf !important; font-weight: 600 !important;
}

/* ── 展开器 / 容器 / 提示 ── */
details[data-testid="stExpander"] {
    background: #0e1727 !important; border: 1px solid #1e2b3f !important; border-radius: 10px !important;
}
details[data-testid="stExpander"] summary { color: #e6edf7 !important; }
div[data-testid="stVerticalBlockBorderWrapper"] {
    border-color: #1e2b3f !important;
}
div[data-testid="stAlert"], div[data-testid="stNotification"] {
    background: #111a2e !important; color: #e6edf7 !important; border: 1px solid #1e2b3f !important;
}

/* ── 标签页 ── */
button[data-baseweb="tab"] { color: #8b9bb4 !important; }
button[data-baseweb="tab"][aria-selected="true"] { color: #2dd4bf !important; }
div[data-baseweb="tab-highlight"] { background: #2dd4bf !important; }
div[data-baseweb="tab-border"] { background: #1e2b3f !important; }

/* ── 进度条 / 代码 ── */
div[data-testid="stProgress"] > div > div { background: #1e2b3f !important; }
div[data-testid="stProgress"] > div > div > div { background: #2dd4bf !important; }
code, pre { background: #0e1727 !important; color: #e6edf7 !important; }

/* ── 表格 ── */
div[data-testid="stDataFrame"] { border: 1px solid #1e2b3f !important; border-radius: 8px !important; }
</style>
"""


def theme_css(theme):
    return DARK_CSS if normalize_theme(theme) == "dark" else ""
