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
/* 1.27 批次看板变量 */
.stApp {
    --vk-card-bg: #111a2e; --vk-card-border: #1e2b3f;
    --vk-card-shadow: 0 1px 2px rgba(0, 0, 0, .35);
    --vk-text: #e6edf7; --vk-muted: #8b9bb4; --vk-track: #1e2b3f; --vk-accent: #2dd4bf;
}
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
/* 表单提交按钮（st.form_submit_button） */
div[data-testid="stFormSubmitButton"] button {
    background: #134e4a !important;
    color: #ccfbf1 !important;
    border: 1px solid #2dd4bf !important;
}
div[data-testid="stFormSubmitButton"] button:hover { background: #115e59 !important; }

/* 下载 / 上传等不在 stButton 容器里的通用按钮 */
button[data-testid="stBaseButton-secondary"]:not([data-status]),
div[data-testid="stDownloadButton"] button {
    background: #16223a !important; color: #cbd5e1 !important;
    border: 1px solid #24334a !important;
}
button[data-testid="stBaseButton-secondary"]:not([data-status]):hover,
div[data-testid="stDownloadButton"] button:hover {
    background: #1c2b47 !important; border-color: #2dd4bf !important; color: #e6edf7 !important;
}

/* 文件上传区 */
section[data-testid="stFileUploaderDropzone"] {
    background: #0e1727 !important;
    border: 1px dashed #24334a !important;
    border-radius: 8px !important;
}
div[data-testid="stFileUploaderDropzoneInstructions"] div,
div[data-testid="stFileUploaderDropzoneInstructions"] span,
div[data-testid="stFileUploaderDropzoneInstructions"] small {
    color: #8b9bb4 !important;
}

/* 验收员下拉按钮（st.popover） */
div[data-testid="stPopover"] button {
    background: #16223a !important;
    color: #e6edf7 !important;
    border: 1px solid #24334a !important;
}
div[data-testid="stPopover"] button:hover {
    background: #1c2b47 !important;
    border-color: #2dd4bf !important;
}
div[data-testid="stPopover"] button p { color: #e6edf7 !important; }

/* ── 输入框 / 下拉 / 文本域 ── */
div[data-baseweb="input"], div[data-baseweb="select"] > div,
div[data-baseweb="textarea"], textarea, input {
    background: #0e1727 !important; color: #e6edf7 !important; border-color: #24334a !important;
}
div[data-baseweb="select"] svg { color: #8b9bb4 !important; }
input::placeholder, textarea::placeholder { color: #6f8099 !important; opacity: 1 !important; }
div[data-baseweb="popover"] { background: #111a2e !important; }
div[data-baseweb="menu"] { background: #111a2e !important; }
div[data-baseweb="menu"] li { color: #e6edf7 !important; }

/* ── Pills / 分段控件 ── */
button[kind="pills"] {
    background: #16223a !important; color: #cbd5e1 !important;
    border: 1px solid #24334a !important;
}
button[kind="pills"]:hover {
    background: #1c2b47 !important; border-color: #2dd4bf !important; color: #e6edf7 !important;
}
button[kind="pills"] p { color: #cbd5e1 !important; }
button[kind="pillsActive"] {
    background: rgba(45, 212, 191, .14) !important; color: #5eead4 !important;
    border: 1px solid #2dd4bf !important;
}
button[kind="pillsActive"] p { color: #5eead4 !important; }
div[data-testid="stButtonGroup"] > button, div[data-testid="stButtonGroup"] > label,
div[data-testid="stSegmentedControl"] > * {
    background: #16223a !important; color: #cbd5e1 !important; border-color: transparent !important;
}
div[data-testid="stButtonGroup"] > button:hover, div[data-testid="stButtonGroup"] > label:hover,
div[data-testid="stSegmentedControl"] > *:hover {
    background: #1c2b47 !important; border-color: #2dd4bf !important;
}
div[data-testid="stButtonGroup"] > [aria-checked="true"],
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

/* ── 表格 ──
   Glide Data Grid 是 canvas，CSS 改不了内部配色；用反色滤镜把浅色表格
   变成深色，hue-rotate 保持红/绿/蓝等色相基本不变。 */
div[data-testid="stDataFrame"] {
    border: 1px solid #1e2b3f !important;
    border-radius: 8px !important;
    filter: invert(0.92) hue-rotate(180deg);
}

/* ── 1.27 管理台外壳（深色） ── */
.stApp {
    --vk-bg: #0b1220; --vk-panel: #0e1727; --vk-panel2: #111a2e;
    --vk-card-bg: #111a2e; --vk-card-border: #1e2b3f; --vk-line2: #16233a;
    --vk-card-shadow: 0 6px 20px rgba(0, 0, 0, .28);
    --vk-text: #e6edf7; --vk-muted: #8b9bb4; --vk-muted2: #6f8099;
    --vk-track: #1e2b3f; --vk-accent: #2dd4bf;
}
section[data-testid="stSidebar"] {
    background: #0e1727 !important; border-right-color: #1e2b3f !important;
}
.vk-side-label, .vk-brand small { color: #6f8099 !important; }
.vk-brand b { color: #e6edf7 !important; }
.vk-side-sep { background: #1e2b3f !important; }
div[class*="st-key-batch_team"] label:hover { background: #16223a !important; }
div[class*="st-key-batch_team"] label p { color: #8b9bb4 !important; }
div[class*="st-key-batch_team"] label:has(input:checked) {
    background: #12233d !important; border-color: #1e3a5f !important;
}
div[class*="st-key-batch_team"] label:has(input:checked) p { color: #5eead4 !important; }
div[class*="st-key-side_nav_"] button,
div[class*="st-key-side_theme"] button,
div[class*="st-key-side_switch"] button { color: #8b9bb4 !important; }
div[class*="st-key-side_nav_"] button:hover,
div[class*="st-key-side_theme"] button:hover,
div[class*="st-key-side_switch"] button:hover {
    background: #16223a !important; color: #e6edf7 !important;
}
div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] {
    background: #12233d !important; border-color: #1e3a5f !important;
}
div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] p {
    color: #5eead4 !important;
}
.vk-user-card { background: #111a2e !important; border-color: #1e2b3f !important; }
.vk-u-name { color: #e6edf7 !important; }
.vk-u-team { color: #6f8099 !important; }
section[data-testid="stSidebar"] div[data-testid="stPopover"] button { color: #8b9bb4 !important; }
section[data-testid="stSidebar"] div[data-testid="stPopover"] button:hover {
    background: #16223a !important; color: #e6edf7 !important;
}
div[class*="st-key-work_nav"] { background: #0e1727 !important; border-color: #1e2b3f !important; }

div[class*="st-key-top_bar"], div[class*="st-key-filter_bar"] {
    background: #0e1727 !important; border-color: #1e2b3f !important;
}
div[class*="st-key-top_bar"] div[data-baseweb="input"],
div[class*="st-key-top_bar"] div[data-baseweb="select"] > div,
div[class*="st-key-filter_bar"] div[data-baseweb="input"],
div[class*="st-key-filter_bar"] div[data-baseweb="select"] > div {
    background: #111a2e !important; border-color: #24334a !important;
}
.vk-ro {
    background: rgba(22, 163, 74, .12) !important;
    border-color: rgba(34, 197, 94, .30) !important; color: #4ade80 !important;
}
.vk-ro .led { background: #4ade80 !important; }
.vk-verifier { background: #111a2e !important; border-color: #1e2b3f !important; }
.vk-v-label { color: #6f8099 !important; }
.vk-v-name { color: #e6edf7 !important; }

div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button {
    background: #111a2e !important; border-color: #24334a !important; color: #8b9bb4 !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"],
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] {
    background: #12233d !important; border-color: #1e3a5f !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] p,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] p {
    color: #5eead4 !important;
}
.vk-stat { background: #111a2e !important; border-color: #1e2b3f !important; }
.vk-stat .v { color: #e6edf7 !important; }
.vk-stat .k, .vk-stat .sub { color: #8b9bb4 !important; }
div[class*="st-key-board_col_"] {
    background: #0e1727 !important; border-color: #16233a !important;
}
.vk-board-head .vk-bar { background: #1e2b3f !important; }
.vk-board-head .vk-count {
    background: #111a2e !important; border-color: #1e2b3f !important; color: #8b9bb4 !important;
}
div[class*="st-key-batch_card_"], div[class*="st-key-pending_"] {
    background: #111a2e !important; border-color: #1e2b3f !important;
}
div[class*="st-key-batch_card_"]:hover, div[class*="st-key-pending_"]:hover {
    border-color: #2a3d57 !important;
}
.vk-batch-title, .vk-page-title { color: #e6edf7 !important; }
.vk-batch-meta, .vk-batch-nums, .vk-page-sub, .vk-path { color: #8b9bb4 !important; }
.vk-batch-meta b { color: #a8b8ce !important; }
.vk-pill.todo { background: #16223a !important; color: #94a3b8 !important; border-color: #24334a !important; }
.vk-pill.doing { background: rgba(37, 99, 235, .18) !important; color: #93c5fd !important; border-color: #1e3a5f !important; }
.vk-pill.done { background: rgba(34, 197, 94, .14) !important; color: #86efac !important; border-color: #14532d !important; }
.vk-pill.wait { background: rgba(245, 158, 11, .16) !important; color: #fcd34d !important; border-color: #78350f !important; }
.vk-empty { background: #111a2e !important; border-color: #1e2b3f !important; }
.vk-empty b { color: #e6edf7 !important; }
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-secondary"],
div[class*="st-key-pending_"] button[data-testid="stBaseButton-secondary"] {
    background: #16223a !important; border-color: #24334a !important;
}
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-secondary"] p,
div[class*="st-key-pending_"] button[data-testid="stBaseButton-secondary"] p {
    color: #8b9bb4 !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button {
    background: transparent !important; color: #8b9bb4 !important;
    border-color: transparent !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button:hover,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button:hover {
    background: #16223a !important; color: #e6edf7 !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] {
    background: #12233d !important; border-color: #1e3a5f !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] p {
    color: #5eead4 !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:hover {
    background: #16223a !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label p {
    color: #8b9bb4 !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:has(input:checked) {
    background: #12233d !important; border-color: #1e3a5f !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:has(input:checked) p {
    color: #5eead4 !important;
}
</style>
"""


def theme_css(theme):
    return DARK_CSS if normalize_theme(theme) == "dark" else ""
