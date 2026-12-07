# css_styles.py — CSS/JS 常量提取自 app.py
# 从 app.py run() 方法中提取的全局样式和状态按钮脚本

MAIN_CSS = """
<style>
header[data-testid="stHeader"], footer {display: none;}
.appview-container .main .block-container {
    padding-top: 0.4rem !important; padding-bottom: 1rem !important; padding-left: 0.6rem; padding-right: 0.6rem;
}
div[data-testid="column"] { padding: 0 4px !important; }
div[data-testid="column"]:nth-of-type(2) > div[data-testid="stVerticalBlock"] {
    display: flex; flex-direction: column; justify-content: flex-start; min-height: auto; gap: 0.3rem !important;
}
div[data-testid="stImage"] img {
    border-top-left-radius: 6px; border-top-right-radius: 6px;
    max-height: calc(100vh * var(--b-height-percent, 85) / 100 - 200px) !important; object-fit: contain !important;
    width: auto !important; margin: 0 auto !important;
}
div[data-testid="stImage"] { margin-bottom: -8px !important; text-align: center; }
.compact-btn button {
    width: 100%; border-radius: 0px; border-bottom-left-radius: 6px; border-bottom-right-radius: 6px;
    border: 1px solid #ddd; border-top: none; background-color: #f8f9fa;
    color: #444; font-size: 0.8rem; padding: 0.1rem 0; min-height: 0px; line-height: 1.2;
    margin-bottom: 1px;
}
.compact-btn button:hover { background-color: #e2e6ea; }
.switch-btn button {
    width: 100%; border-radius: 4px; border: 1px solid #ddd; background-color: #fff;
    padding: 0.1rem 0.2rem; font-weight: bold; margin-bottom: 2px; font-size: 0.85rem; min-height: 0px;
}
.switch-btn button:hover { border-color: #007bff; color: #007bff; background-color: #f0f8ff;}
/* stButtonGroup — metric卡片按钮风格 (L1/L2/标签/不一致) */
div[data-testid="stButtonGroup"] { gap: 6px; flex-wrap: wrap; margin-bottom: 0.3rem; }
div[data-testid="stButtonGroup"] > button, div[data-testid="stButtonGroup"] > label {
    background-color: #f0f2f6 !important; border-radius: 4px !important; padding: 5px 8px !important;
    font-size: 0.8rem !important; text-align: center !important; border: 2px solid transparent !important; color: #333 !important;
}
div[data-testid="stButtonGroup"] > button:hover, div[data-testid="stButtonGroup"] > label:hover {
    border-color: #6366f1 !important; background-color: #eef2ff !important;
}
div[data-testid="stButtonGroup"] > [aria-checked="true"] {
    border-color: #6366f1 !important; background-color: #e0e7ff !important; color: #3730a3 !important; font-weight: 600 !important;
}
/* stSegmentedControl — metric卡片按钮风格 (最终结果备选) */
div[data-testid="stSegmentedControl"] > * {
    background-color: #f0f2f6 !important; border-radius: 4px !important; padding: 6px 8px !important;
    font-size: 0.85rem !important; text-align: center !important; border: 2px solid transparent !important; color: #333 !important;
}
div[data-testid="stSegmentedControl"] > *:hover {
    border-color: #6366f1 !important; background-color: #eef2ff !important;
}
div[data-testid="stSegmentedControl"] > [data-selected="true"] {
    border-color: #6366f1 !important; background-color: #e0e7ff !important; color: #3730a3 !important; font-weight: 600 !important;
}
/* stButton — 默认按钮风格 */
div[data-testid="stButton"] button[kind="secondary"] {
    background-color: #f0f2f6 !important; border: 2px solid transparent !important;
    border-radius: 4px !important; padding: 5px 10px !important;
    font-size: 0.8rem !important; text-align: center !important; color: #333 !important;
}
div[data-testid="stButton"] button[kind="secondary"]:hover {
    border-color: #6366f1 !important; background-color: #eef2ff !important;
}
div[data-testid="stButton"] button[kind="primary"] {
    background-color: #e0e7ff !important; border: 2px solid #6366f1 !important;
    border-radius: 4px !important; padding: 5px 10px !important;
    font-size: 0.8rem !important; text-align: center !important;
    color: #3730a3 !important; font-weight: 600 !important;
}
div[data-testid="stButton"] button[kind="primary"]:hover {
    background-color: #c7d2fe !important;
}
div[data-testid="stButton"] { margin-bottom: 0px; }
div[data-testid="stButton"] button:disabled {
    background-color: #e0e0e0 !important;
    color: #888 !important;
    border-color: #d0d0d0 !important;
    cursor: not-allowed;
    opacity: 0.8;
}
div[data-testid="stButton"] button:disabled:hover {
    background-color: #e0e0e0 !important;
    color: #888 !important;
    border-color: #d0d0d0 !important;
}
/* 状态按钮颜色 — 通过 JS 注入 data-status 属性后生效 */
button[data-status="pass"]    { background-color: #dcfce7 !important; color: #166534 !important; border-color: #86efac !important; }
button[data-status="pass"]:hover { background-color: #bbf7d0 !important; }
button[data-status="fail"]    { background-color: #fee2e2 !important; color: #991b1b !important; border-color: #fca5a5 !important; }
button[data-status="fail"]:hover { background-color: #fecaca !important; }
button[data-status="modified"] { background-color: #dbeafe !important; color: #1e40af !important; border-color: #93c5fd !important; }
button[data-status="modified"]:hover { background-color: #bfdbfe !important; }
button[data-status="pending"]  { background-color: #fef9c3 !important; color: #854d0e !important; border-color: #fde047 !important; }
button[data-status="pending"]:hover { background-color: #fef08a !important; }
button[data-status="pass"][kind="primary"]    { background-color: #16a34a !important; color: #fff !important; border-color: #16a34a !important; }
button[data-status="fail"][kind="primary"]    { background-color: #dc2626 !important; color: #fff !important; border-color: #dc2626 !important; }
button[data-status="modified"][kind="primary"] { background-color: #2563eb !important; color: #fff !important; border-color: #2563eb !important; }
button[data-status="pending"][kind="primary"]  { background-color: #ca8a04 !important; color: #fff !important; border-color: #ca8a04 !important; }
div[data-testid="stMetric"] { background-color: #f0f2f6; padding: 8px 12px !important; border-radius: 6px; text-align: center; margin-bottom: 6px !important; }
div[data-testid="stMetric"] p { margin: 0 !important; font-size: 0.8rem !important; }
div[data-testid="stMetric"] div[data-testid="stMetricValue"] { font-size: 1rem !important; }
details[data-testid="stExpander"] { margin-bottom: 0.3rem !important; }
details[data-testid="stExpander"] summary { padding: 0.3rem 0.5rem !important; font-size: 0.85rem !important; }
div[data-testid="stHorizontalBlock"] { gap: 0.3rem !important; }
/* 细滚动条 — 不遮挡，但让用户知道能滚 */
div[data-testid="element-container"]::-webkit-scrollbar { width: 4px; }
div[data-testid="element-container"]::-webkit-scrollbar-track { background: transparent; }
div[data-testid="element-container"]::-webkit-scrollbar-thumb { background: rgba(0,0,0,0.12); border-radius: 2px; }
div[data-testid="element-container"]::-webkit-scrollbar-thumb:hover { background: rgba(0,0,0,0.25); }
div[data-testid="element-container"] { scrollbar-width: thin; scrollbar-color: rgba(0,0,0,0.12) transparent; }
/* B区纵向间距 */
hr { margin: 0.3rem 0 !important; }
div[data-testid="column"]:nth-of-type(2) div[data-testid="stCaptionContainer"] { margin: 0 !important; }
div[data-testid="column"]:nth-of-type(2) div[data-testid="stNotification"] { padding: 0.2rem 0.5rem !important; }
div[data-testid="column"]:nth-of-type(2) textarea { margin-bottom: -4px !important; }
div[data-testid="column"]:nth-of-type(2) details[data-testid="stExpander"] { margin: 0 !important; }

/* ── A区：合格率卡片（v1.24.5） ── */
.vk-stat-card {
    border: 1px solid rgba(128,128,128,.20);
    border-radius: 10px;
    padding: 9px 10px 8px;
    background: rgba(128,128,128,.06);
    margin-bottom: 8px;
}
.vk-stat-head { display: flex; align-items: baseline; justify-content: space-between; gap: 6px; }
.vk-stat-head .vk-label { font-size: .74rem; opacity: .72; letter-spacing: .02em; }
.vk-stat-head .vk-rate { font-size: 1.32rem; font-weight: 700; line-height: 1.1; font-variant-numeric: tabular-nums; }
.vk-stack {
    display: flex; height: 9px; border-radius: 5px; overflow: hidden;
    background: rgba(128,128,128,.20); margin: 8px 0 7px;
}
.vk-stack > span { display: block; height: 100%; transition: width .35s ease; }
.vk-stack > span + span { box-shadow: inset 1px 0 0 rgba(255,255,255,.22); }
.vk-stat-sub { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 2px 6px; font-size: .72rem; opacity: .78; }
.vk-stat-sub b { font-variant-numeric: tabular-nums; font-weight: 600; }
.vk-stat-note { font-size: .66rem; opacity: .55; margin-top: 3px; line-height: 1.35; }

/* ── A区：3×2 状态筛选按钮（st.button 带 key 后出现 st-key-* 类） ── */
div[class*="st-key-fbtn_"] button {
    position: relative;
    width: 100%;
    min-height: 44px;
    padding: 5px 4px 5px 14px !important;
    border-radius: 8px !important;
    border: 1px solid rgba(128,128,128,.26) !important;
    background: rgba(128,128,128,.07) !important;
    color: inherit !important;
    transition: background .2s ease, border-color .2s ease, color .2s ease;
}
div[class*="st-key-fbtn_"] button p {
    white-space: pre-line !important;
    text-align: center !important;
    font-size: .70rem !important;
    line-height: 1.22 !important;
    margin: 0 !important;
    font-variant-numeric: tabular-nums;
}
div[class*="st-key-fbtn_"] button p strong {
    font-size: .80rem !important;
    font-weight: 700 !important;
    line-height: 1.15 !important;
}
div[class*="st-key-fbtn_"] button::before {
    content: "";
    position: absolute;
    left: 6px; top: 50%;
    width: 6px; height: 6px;
    border-radius: 50%;
    transform: translateY(-50%);
    transition: opacity .2s ease;
}
div[class*="st-key-fbtn_"] button:hover { border-color: rgba(128,128,128,.5) !important; }

div.st-key-fbtn_all button::before { background: #475569; }
div.st-key-fbtn_unchecked button::before { background: #9ca3af; }
div.st-key-fbtn_pass button::before { background: #22c55e; }
div.st-key-fbtn_modified button::before { background: #3b82f6; }
div.st-key-fbtn_fail button::before { background: #ef4444; }
div.st-key-fbtn_hold button::before { background: #f5c518; }

div[class*="st-key-fbtn_"] button[data-testid="stBaseButton-primary"] {
    color: #fff !important;
    border-color: transparent !important;
}
div[class*="st-key-fbtn_"] button[data-testid="stBaseButton-primary"]::before { opacity: 0; }
div.st-key-fbtn_all button[data-testid="stBaseButton-primary"] { background: #475569 !important; }
div.st-key-fbtn_unchecked button[data-testid="stBaseButton-primary"] { background: #9ca3af !important; }
div.st-key-fbtn_pass button[data-testid="stBaseButton-primary"] { background: #22c55e !important; }
div.st-key-fbtn_modified button[data-testid="stBaseButton-primary"] { background: #3b82f6 !important; }
div.st-key-fbtn_fail button[data-testid="stBaseButton-primary"] { background: #ef4444 !important; }
div.st-key-fbtn_hold button[data-testid="stBaseButton-primary"] { background: #f5c518 !important; }
div.st-key-fbtn_hold button[data-testid="stBaseButton-primary"] { color: #4a2f00 !important; }

/* A区：导出「按二级分类」勾选框，窄栏内允许换行，不撑破布局 */
div[class*="st-key-export_by_l2_cb"] label {
    white-space: normal !important;
    align-items: flex-start !important;
    line-height: 1.25 !important;
}
div[class*="st-key-export_by_l2_cb"] label p {
    font-size: .78rem !important;
    word-break: break-word !important;
}

/* ── 自定义读取规则：紧凑横排 ── */
div[class*="st-key-sr_rules_wrap"] { max-width: 620px; }
.vk-row-no {
    display: inline-flex; align-items: center; justify-content: center;
    width: 20px; height: 20px; border-radius: 50%;
    background: rgba(128,128,128,.14);
    font-size: .68rem; font-weight: 700;
    flex: 0 0 auto;
}
div[class*="st-key-sr_blk_row_"] button,
div[class*="st-key-sr_img_row_"] button,
div[class*="st-key-sr_txt_row_"] button {
    min-width: 2rem !important;
    padding: 0.25rem 0.4rem !important;
}
.vk-rule-chips { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; margin: 2px 0 4px; }
.vk-chip {
    display: inline-flex; align-items: center; gap: 4px;
    font-size: .70rem; line-height: 1.3;
    padding: 3px 7px; border-radius: 6px;
    background: rgba(128,128,128,.10);
    border: 1px solid rgba(128,128,128,.18);
    word-break: break-all;
}
.vk-chip b {
    display: inline-flex; align-items: center; justify-content: center;
    width: 14px; height: 14px; border-radius: 50%;
    background: rgba(128,128,128,.22); font-size: .62rem; font-weight: 700;
}
.vk-chip-plus { font-size: .70rem; opacity: .45; }
.vk-rule-regex {
    font-family: Consolas, "Courier New", monospace;
    font-size: .68rem; opacity: .6;
    margin: 2px 0 8px; word-break: break-all;
}

/* ── 1.27 管理台外壳（侧边栏 / 顶栏 / 统计 / 看板） ── */
header[data-testid="stHeader"], footer { display: none !important; }
[data-testid="stToolbar"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"], #MainMenu { display: none !important; }

.stApp {
    --vk-bg: #f5f7fb;
    --vk-panel: #ffffff;
    --vk-panel2: #f8fafc;
    --vk-card-bg: #ffffff;
    --vk-card-border: #e6ebf2;
    --vk-line2: #eef2f7;
    --vk-card-shadow: 0 6px 20px rgba(15, 23, 42, .06);
    --vk-text: #1f2937;
    --vk-muted: #6b7280;
    --vk-muted2: #9aa4b2;
    --vk-track: #eef2f7;
    --vk-accent: #2563eb;
}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
    background: var(--vk-bg) !important;
}
[data-testid="stAppViewBlockContainer"], .block-container {
    padding: 14px 18px 26px !important;
    max-width: 100% !important;
}

/* ── 侧边栏 ── */
section[data-testid="stSidebar"] {
    width: 238px !important; min-width: 238px !important;
    background: var(--vk-panel) !important;
    border-right: 1px solid var(--vk-card-border);
}
section[data-testid="stSidebar"] > div:first-child {
    padding: 16px 12px 12px !important;
    background: transparent !important;
}
[data-testid="stSidebarHeader"] { display: none !important; }
[data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"] {
    display: none !important;
}
.vk-brand { display: flex; align-items: center; gap: 10px; padding: 2px 6px 14px; }
.vk-brand .vk-brand-text { display: flex; flex-direction: column; line-height: 1.15; min-width: 0; }
.vk-brand b { font-size: 14px; letter-spacing: .3px; color: var(--vk-text); white-space: nowrap; }
.vk-brand small { color: var(--vk-muted2); font-size: 9.5px; letter-spacing: 1.3px; }
.vk-logo {
    width: 34px; height: 34px; border-radius: 10px; flex: 0 0 auto;
    background: linear-gradient(135deg, #2563eb, #38bdf8); position: relative;
    box-shadow: 0 6px 16px rgba(37, 99, 235, .22);
}
.vk-logo::after {
    content: ""; position: absolute; inset: 9px; border-radius: 6px;
    background: #fff; opacity: .92;
}
.vk-side-label {
    color: var(--vk-muted2); font-size: 10.5px; letter-spacing: 1.4px;
    padding: 0 8px 6px;
}
.vk-side-sep { height: 1px; background: var(--vk-card-border); margin: 12px 4px; }
section[data-testid="stSidebar"] div[data-testid="stPopover"] button {
    justify-content: flex-start !important; width: 100% !important;
    background: transparent !important; border: 1px solid transparent !important;
    box-shadow: none !important; color: var(--vk-muted) !important;
    padding: 6px 10px !important; min-height: 32px !important;
    border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] button p {
    font-size: 12px !important; text-align: left !important; width: 100%;
}
section[data-testid="stSidebar"] div[data-testid="stPopover"] button:hover {
    background: #f3f6fb !important; color: var(--vk-text) !important;
}
div[class*="st-key-work_nav"] {
    background: rgba(255, 255, 255, .9); border: 1px solid var(--vk-card-border);
    border-radius: 14px; padding: 8px 12px; margin-bottom: 12px;
    box-shadow: var(--vk-card-shadow);
}
div[class*="st-key-work_nav"] div[data-testid="stHorizontalBlock"] {
    gap: 10px !important; align-items: center !important; flex-wrap: nowrap !important;
}
div[class*="st-key-work_nav"] .vk-brand { padding-bottom: 0; }

/* 侧边栏团队单选：每行像列表项 */
div[class*="st-key-batch_team"] div[role="radiogroup"] { gap: 2px !important; }
div[class*="st-key-batch_team"] label {
    width: 100%; margin: 0 !important; padding: 8px 10px !important;
    border: 1px solid transparent !important; border-radius: 9px !important;
    transition: background .15s ease, border-color .15s ease;
}
div[class*="st-key-batch_team"] label:hover { background: #f3f6fb; }
div[class*="st-key-batch_team"] label > div:first-child { display: none !important; }
div[class*="st-key-batch_team"] label p {
    font-size: 12.5px !important; color: var(--vk-muted) !important;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
div[class*="st-key-batch_team"] label:has(input:checked) {
    background: #eef4ff; border-color: #dbe7ff;
}
div[class*="st-key-batch_team"] label:has(input:checked) p {
    color: #1d4ed8 !important; font-weight: 600;
}

/* 侧边栏快捷按钮 */
div[class*="st-key-side_nav_"] button,
div[class*="st-key-side_theme"] button,
div[class*="st-key-side_switch"] button {
    justify-content: flex-start !important; width: 100% !important;
    background: transparent !important; border: 1px solid transparent !important;
    box-shadow: none !important; color: var(--vk-muted) !important;
    padding: 6px 10px !important; min-height: 34px !important; border-radius: 8px !important;
}
div[class*="st-key-side_nav_"] button p,
div[class*="st-key-side_theme"] button p,
div[class*="st-key-side_switch"] button p {
    font-size: 12.5px !important; text-align: left !important; width: 100%;
}
div[class*="st-key-side_nav_"] button:hover,
div[class*="st-key-side_theme"] button:hover,
div[class*="st-key-side_switch"] button:hover {
    background: #f3f6fb !important; color: var(--vk-text) !important;
}
div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] {
    background: #eef4ff !important; border-color: #dbe7ff !important;
}
div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] p {
    color: #1d4ed8 !important; font-weight: 600;
}
.vk-user-card {
    display: flex; align-items: center; gap: 10px; padding: 10px; margin-top: 6px;
    background: var(--vk-panel); border: 1px solid var(--vk-card-border);
    border-radius: 12px; box-shadow: var(--vk-card-shadow);
}
.vk-avatar {
    width: 32px; height: 32px; border-radius: 9px; flex: 0 0 auto;
    background: linear-gradient(135deg, #2563eb, #38bdf8); color: #fff;
    display: grid; place-items: center; font-weight: 700; font-size: 13px;
}
.vk-u-name { font-size: 12.5px; font-weight: 600; color: var(--vk-text); line-height: 1.25; }
.vk-u-team { font-size: 10.5px; color: var(--vk-muted2); line-height: 1.25; }

/* ── 主区顶栏 / 筛选条 ── */
div[class*="st-key-top_bar"], div[class*="st-key-filter_bar"] {
    background: rgba(255, 255, 255, .9);
    border: 1px solid var(--vk-card-border);
    border-radius: 14px; padding: 10px 12px;
    box-shadow: var(--vk-card-shadow); margin-bottom: 12px;
}
div[class*="st-key-top_bar"] div[data-testid="stHorizontalBlock"],
div[class*="st-key-filter_bar"] div[data-testid="stHorizontalBlock"] {
    gap: 10px !important; align-items: center !important; flex-wrap: nowrap !important;
}
div[class*="st-key-top_bar"] div[data-baseweb="input"],
div[class*="st-key-top_bar"] div[data-baseweb="select"] > div,
div[class*="st-key-filter_bar"] div[data-baseweb="input"],
div[class*="st-key-filter_bar"] div[data-baseweb="select"] > div {
    min-height: 36px !important; border-radius: 9px !important;
    background: var(--vk-panel2) !important;
    border: 1px solid var(--vk-card-border) !important;
}
div[class*="st-key-top_bar"] input,
div[class*="st-key-filter_bar"] input {
    font-size: 12.5px !important; color: var(--vk-text) !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"],
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] {
    gap: 6px !important; flex-wrap: wrap !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button {
    border-radius: 20px !important; min-height: 28px !important;
    padding: 2px 9px !important; font-size: 11.5px !important;
    background: var(--vk-panel) !important;
    border: 1px solid var(--vk-card-border) !important;
    color: var(--vk-muted) !important; white-space: nowrap;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button {
    padding: 2px 7px !important; font-size: 11px !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button p {
    font-size: 11px !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button p,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button p {
    font-size: 11.5px !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"],
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] {
    background: #eef4ff !important; border-color: #dbe7ff !important;
    color: #2563eb !important; font-weight: 600;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] p,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button[data-testid="stBaseButton-pillsActive"] p {
    color: #2563eb !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButton"] button,
div[class*="st-key-filter_bar"] div[data-testid="stButton"] button,
div[class*="st-key-view_bar"] div[data-testid="stButton"] button {
    min-height: 34px !important; border-radius: 9px !important;
    padding: 4px 10px !important; font-size: 12px !important;
}
div[class*="st-key-board_toolbar"] { margin: 2px 0 10px; }
div[class*="st-key-board_toolbar"] div[data-testid="stHorizontalBlock"] {
    align-items: center !important;
}
div[class*="st-key-board_toolbar"] div[class*="st-key-batch_card_limit"] {
    max-width: 100px; margin-left: auto;
}
div[class*="st-key-board_toolbar"] div[class*="st-key-batch_card_limit"] div[data-baseweb="select"] > div {
    min-height: 30px !important; border-radius: 8px !important;
    font-size: 12px !important;
}
.vk-top-chips {
    display: flex; align-items: center; justify-content: flex-end;
    gap: 8px; height: 38px;
}
.vk-ro {
    display: inline-flex; align-items: center; gap: 6px;
    font-size: 11px; color: #16a34a; background: #f0fdf4;
    border: 1px solid #dcfce7; padding: 6px 10px; border-radius: 20px;
    white-space: nowrap;
}
.vk-ro .led { width: 6px; height: 6px; border-radius: 50%; background: #16a34a; }
.vk-verifier {
    display: inline-flex; align-items: center; gap: 8px;
    background: var(--vk-panel); border: 1px solid var(--vk-card-border);
    border-radius: 20px; padding: 4px 12px 4px 5px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, .05); white-space: nowrap;
}
.vk-v-avatar {
    width: 26px; height: 26px; border-radius: 50%;
    background: linear-gradient(135deg, #2563eb, #38bdf8); color: #fff;
    display: grid; place-items: center; font-size: 11px; font-weight: 700;
}
.vk-v-label { display: block; font-size: 9.5px; color: var(--vk-muted2); line-height: 1.1; }
.vk-v-name { display: block; font-size: 12px; font-weight: 600; color: var(--vk-text); line-height: 1.2; }

/* ── 统计卡 ── */
.vk-stats {
    display: grid; grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px; margin: 2px 0 16px;
}
.vk-stat {
    background: var(--vk-card-bg); border: 1px solid var(--vk-card-border);
    border-radius: 12px; padding: 13px 15px; position: relative; overflow: hidden;
    box-shadow: var(--vk-card-shadow);
}
.vk-stat::before {
    content: ""; position: absolute; left: 0; top: 0; bottom: 0;
    width: 3px; background: var(--vk-accent);
}
.vk-stat.b::before { background: #3b82f6; }
.vk-stat.g::before { background: #22c55e; }
.vk-stat.a::before { background: #f59e0b; }
.vk-stat.p::before { background: #8b5cf6; }
.vk-stat .k { font-size: 11px; color: var(--vk-muted); margin-bottom: 6px; }
.vk-stat .v {
    font-size: 22px; font-weight: 700; letter-spacing: .3px;
    color: var(--vk-text); line-height: 1.15;
}
.vk-stat .v small { font-size: 11px; font-weight: 500; color: var(--vk-muted2); margin-left: 4px; }
.vk-stat .sub { font-size: 10.5px; color: var(--vk-muted2); margin-top: 4px; }

/* ── 看板列 ── */
div[class*="st-key-board_col_"] {
    background: #eef2f7 !important; border: 1px solid #eef2f7 !important;
    border-radius: 14px !important; padding: 12px !important;
}
div[class*="st-key-board_col_"] div[data-testid="stVerticalBlock"] { gap: 11px !important; }
.vk-board-head {
    display: flex; align-items: center; gap: 8px;
    padding: 2px 4px 4px; margin-bottom: 9px;
    font-weight: 700; font-size: 12.5px; color: var(--vk-text);
}
.vk-board-head .vk-dot { width: 7px; height: 7px; border-radius: 50%; background: #94a3b8; flex: 0 0 auto; }
.vk-board-head.pending .vk-dot { background: #94a3b8; }
.vk-board-head.doing .vk-dot { background: #2563eb; }
.vk-board-head.done .vk-dot { background: #22c55e; }
.vk-board-head.pending .vk-title { color: #64748b; }
.vk-board-head.doing .vk-title { color: #2563eb; }
.vk-board-head.done .vk-title { color: #16a34a; }
.vk-board-head .vk-count {
    font-size: 10.5px; font-weight: 500; color: var(--vk-muted2);
    background: var(--vk-panel); border: 1px solid var(--vk-card-border);
    border-radius: 20px; padding: 0 7px;
}
.vk-board-head .vk-bar { flex: 1; height: 1px; background: #dde4ee; }

/* ── 批次卡片 ── */
div[class*="st-key-batch_card_"], div[class*="st-key-pending_"] {
    border-radius: 12px !important;
    border: 1px solid var(--vk-card-border) !important;
    background: var(--vk-card-bg) !important;
    box-shadow: var(--vk-card-shadow) !important;
    padding: 12px 13px 10px !important;
    transition: box-shadow .15s ease, transform .15s ease, border-color .15s ease;
}
div[class*="st-key-batch_card_"]:hover, div[class*="st-key-pending_"]:hover {
    box-shadow: 0 10px 26px rgba(15, 23, 42, .10) !important;
    transform: translateY(-1px); border-color: #d6dfeb !important;
}
div[class*="st-key-batch_card_"] div[data-testid="stVerticalBlock"],
div[class*="st-key-pending_"] div[data-testid="stVerticalBlock"] { gap: 7px !important; }
.vk-batch-row { display: flex; align-items: flex-start; gap: 8px; }
.vk-batch-title {
    flex: 1; font-size: 12.8px; font-weight: 600; line-height: 1.4;
    color: var(--vk-text); word-break: break-word;
}
.vk-pill {
    font-size: 10px; padding: 2px 8px; border-radius: 20px;
    white-space: nowrap; flex: 0 0 auto; border: 1px solid transparent;
}
.vk-pill.todo { color: #64748b; background: #f1f5f9; border-color: #e2e8f0; }
.vk-pill.doing { color: #2563eb; background: #eff6ff; border-color: #dbeafe; }
.vk-pill.done { color: #16a34a; background: #f0fdf4; border-color: #dcfce7; }
.vk-pill.wait { color: #d97706; background: #fffbeb; border-color: #fde68a; }
.vk-batch-meta {
    display: flex; align-items: center; gap: 6px 10px; flex-wrap: wrap;
    font-size: 10.5px; color: var(--vk-muted2); margin: 6px 0 8px;
}
.vk-batch-meta b { color: var(--vk-muted); font-weight: 500; }
.vk-batch-meta .vk-meta-main { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.vk-rate { color: #16a34a; font-weight: 600; }
.vk-rate.bad { color: #dc2626; }
.vk-batch-bar { height: 6px; border-radius: 20px; background: var(--vk-track); overflow: hidden; }
.vk-batch-fill { height: 100%; border-radius: 20px; }
.vk-batch-nums {
    display: flex; justify-content: space-between;
    font-size: 10.5px; color: var(--vk-muted); margin-top: 5px;
    font-variant-numeric: tabular-nums;
}
.vk-path {
    font-size: 10px; color: var(--vk-muted2); word-break: break-all;
    margin: 2px 0 4px;
}
div[class*="st-key-batch_card_"] div[data-testid="stButton"] { margin-top: 2px; }
div[class*="st-key-batch_card_"] div[data-testid="stButton"] button,
div[class*="st-key-pending_"] div[data-testid="stButton"] button {
    min-height: 30px !important; border-radius: 8px !important;
    padding: 3px 10px !important; font-size: 11.5px !important;
}
div[class*="st-key-batch_card_"] div[data-testid="stButton"] button p,
div[class*="st-key-pending_"] div[data-testid="stButton"] button p {
    font-size: 11.5px !important;
}
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-primary"],
div[class*="st-key-pending_"] button[data-testid="stBaseButton-primary"] {
    background: linear-gradient(180deg, #3b82f6, #2563eb) !important;
    border: 1px solid #2563eb !important; color: #fff !important;
    box-shadow: 0 4px 10px rgba(37, 99, 235, .20);
}
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-primary"] p,
div[class*="st-key-pending_"] button[data-testid="stBaseButton-primary"] p {
    color: #fff !important;
}
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-secondary"],
div[class*="st-key-pending_"] button[data-testid="stBaseButton-secondary"] {
    background: var(--vk-panel) !important; border: 1px solid var(--vk-card-border) !important;
    color: var(--vk-muted) !important;
}
div[class*="st-key-batch_card_"] button[data-testid="stBaseButton-secondary"] p,
div[class*="st-key-pending_"] button[data-testid="stBaseButton-secondary"] p {
    color: var(--vk-muted) !important;
}
.vk-page-title { font-size: 16px; font-weight: 700; color: var(--vk-text); margin: 2px 0 4px; }
.vk-page-sub { font-size: 11.5px; color: var(--vk-muted2); margin-bottom: 14px; }
.vk-empty {
    background: var(--vk-card-bg); border: 1px solid var(--vk-card-border);
    border-radius: 14px; padding: 34px 20px; text-align: center;
    box-shadow: var(--vk-card-shadow); color: var(--vk-muted);
}
.vk-empty .vk-empty-icon { font-size: 26px; margin-bottom: 6px; }
.vk-empty b { color: var(--vk-text); font-size: 13px; }

/* 身份门：居中登录卡片 */
div[class*="st-key-identity_gate"] {
    max-width: 480px !important;
    margin: 7vh auto 0 !important;
    padding: 10px 14px 6px !important;
    border-radius: 16px !important;
    border: 1px solid var(--vk-card-border) !important;
    background: var(--vk-card-bg) !important;
    box-shadow: 0 10px 40px rgba(16, 24, 40, .08) !important;
}
.vk-gate-brand {
    font-size: .68rem; letter-spacing: 2px; color: var(--vk-muted);
    text-transform: uppercase; margin-bottom: 2px;
}

/* ── 侧边栏控件覆盖（压过通用按钮/标签样式） ── */
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button {
    justify-content: flex-start !important; width: 100% !important;
    background: transparent !important; border: 1px solid transparent !important;
    box-shadow: none !important; color: var(--vk-muted) !important;
    padding: 6px 10px !important; min-height: 34px !important; border-radius: 8px !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button p,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button p {
    font-size: 12.5px !important; text-align: left !important; width: 100%;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button > div,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button > div,
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button span,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button span {
    justify-content: flex-start !important; width: 100% !important; text-align: left !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] div[data-testid="stButton"] button:hover,
section[data-testid="stSidebar"] div[class*="st-key-side_theme"] div[data-testid="stButton"] button:hover {
    background: #f3f6fb !important; color: var(--vk-text) !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] {
    background: #eef4ff !important; border-color: #dbe7ff !important;
}
section[data-testid="stSidebar"] div[class*="st-key-side_nav_"] button[data-testid="stBaseButton-primary"] p {
    color: #1d4ed8 !important; font-weight: 600;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] div[role="radiogroup"] { gap: 2px !important; }
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label {
    width: 100% !important; margin: 0 !important; padding: 8px 10px !important;
    border: 1px solid transparent !important; border-radius: 9px !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:hover {
    background: #f3f6fb !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label > div:first-child {
    display: none !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label p {
    font-size: 12.5px !important; color: var(--vk-muted) !important;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:has(input:checked) {
    background: #eef4ff !important; border-color: #dbe7ff !important;
}
section[data-testid="stSidebar"] div[class*="st-key-batch_team"] label:has(input:checked) p {
    color: #1d4ed8 !important; font-weight: 600;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] > div,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] > div {
    flex-wrap: wrap !important; gap: 6px !important;
}
div[class*="st-key-top_bar"] div[data-testid="stButtonGroup"] button,
div[class*="st-key-filter_bar"] div[data-testid="stButtonGroup"] button {
    white-space: nowrap !important; flex: 0 0 auto !important; max-width: none !important;
}
div[class*="st-key-filter_bar"] div[data-testid="stButton"] button p {
    white-space: nowrap !important;
}
</style>
"""

STATUS_BUTTON_JS = """
<script>
(function() {
    var doc = window.parent.document;
    function tagStatusButtons() {
        var btns = doc.querySelectorAll('div[data-testid="stButton"] button');
        btns.forEach(function(btn) {
            if (btn.dataset.status) return;
            var t = btn.innerText.trim();
            if (t === '合格') btn.dataset.status = 'pass';
            else if (t === '不合格') btn.dataset.status = 'fail';
            else if (t === '修改后合格') btn.dataset.status = 'modified';
            else if (t === '待定') btn.dataset.status = 'pending';
        });
    }
    tagStatusButtons();
    new MutationObserver(tagStatusButtons).observe(doc.body, {childList: true, subtree: true});
})();
</script>
"""


def build_textarea_auto_js(mode="auto", max_height=400, fixed_height=68):
    """生成文本框高度脚本。
    mode:
      'auto'  — 高度随内容自适应（上限 max_height），超过上限出现滚动条
      'fixed' — 固定高度 fixed_height
    """
    mode_js = "auto" if mode == "auto" else "fixed"
    return f"""
<script>
(function() {{
    var doc = window.parent.document;
    var MODE = '{mode_js}';
    var MAX_H = {int(max_height)};
    var FIXED_H = {int(fixed_height)};

    function fit(ta) {{
        if (MODE === 'fixed') {{
            ta.style.height = FIXED_H + 'px';
            ta.style.overflowY = FIXED_H < ta.scrollHeight ? 'auto' : 'hidden';
            return;
        }}
        ta.style.height = 'auto';
        var h = ta.scrollHeight;
        if (h > MAX_H) {{
            ta.style.height = MAX_H + 'px';
            ta.style.overflowY = 'auto';
        }} else {{
            ta.style.height = h + 'px';
            ta.style.overflowY = 'hidden';
        }}
    }}

    function attach() {{
        var list = doc.querySelectorAll('div[data-testid="stTextArea"] textarea');
        for (var i = 0; i < list.length; i++) {{
            var ta = list[i];
            if (!ta.dataset.fitBound) {{
                ta.dataset.fitBound = '1';
                ta.addEventListener('input', function () {{ fit(this); }});
            }}
            fit(ta);
        }}
    }}

    attach();

    if (window.parent._taFitObserver) {{ window.parent._taFitObserver.disconnect(); }}
    window.parent._taFitObserver = new MutationObserver(function () {{ attach(); }});
    window.parent._taFitObserver.observe(doc.body, {{childList: true, subtree: true}});
}})();
</script>
"""

