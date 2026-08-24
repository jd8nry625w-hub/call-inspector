# -*- coding: utf-8 -*-
"""工作台视觉主题 —— 参考 Cursor 设计语言（cursor-DESIGN.md）。

颜色收敛到 2+1：
  - 品牌橙  --brand  （激活 tab / 主按钮 / 进度 / 选中高亮）
  - 警示红  --danger（错误提示 / 巡检问题标签 / 破坏性操作）
  - 成功绿  --ok     （+1 语义强调：成功 / 完成 / 正常）
  - 其余为中性色（墨黑文字 + 发丝线 + 画布），不计入彩色。
字号统一为 5 级层级，间距全部落在 8pt 网格（4 / 8 / 12 / 16 / 24 / 32 / 40）。
在 app.py 里 `st.markdown(theme.CSS, unsafe_allow_html=True)` 注入即可。
"""

# ------- 设计令牌（供注释与一致性参考，实际值写在 CSS :root 中） -------
# 字号层级：display 28 / title 20 / subtitle 16 / body 14 / caption 13 / micro 12
# 间距网格：4 8 12 16 24 32 40（单位 px）

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400&display=swap');

:root {
  /* 2+1 彩色（品牌橙 / 警示红 / 成功绿） */
  --brand: #f54e00;
  --brand-active: #d04200;
  --danger: #cf2d56;
  --ok: #1f8a65;

  /* 中性色（文字 / 线条 / 背景），不计入彩色 */
  --ink: #26251e;
  --body: #5a5852;
  --muted: #807d72;
  --muted-soft: #a09c92;
  --hairline: #e6e5e0;
  --hairline-soft: #efeee8;
  --hairline-strong: #cfcdc4;
  --canvas: #f7f7f4;
  --canvas-soft: #fafaf7;
  --card: #ffffff;
  --surface-strong: #e6e5e0;

  --font-sans: 'Inter', system-ui, 'Helvetica Neue', Helvetica, Arial, sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', monospace;

  /* 字号层级（统一 6 级） */
  --fs-display: 28px;
  --fs-title: 20px;
  --fs-subtitle: 16px;
  --fs-body: 14px;
  --fs-caption: 13px;
  --fs-micro: 12px;
}

/* ---------- 画布与正文 ---------- */
.stApp { background: var(--canvas); }
section.main > .block-container { max-width: 1200px; padding-top: 40px; padding-bottom: 64px; }
.stApp, .stMarkdown, p, li, label, .stMarkdown p { color: var(--body); }
.stMarkdown p, li { font-size: var(--fs-body); line-height: 1.6; }
.stMarkdown strong { color: var(--ink); font-weight: 600; }
.stMarkdown a { color: var(--ink); text-decoration: underline; text-decoration-color: var(--hairline-strong); }
.stMarkdown a:hover { color: var(--brand); text-decoration-color: var(--brand); }
::selection { background: rgba(245, 78, 0, .16); }
footer { visibility: hidden; }

/* ---------- 标题：统一字号层级 ---------- */
h1, h2, h3, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
  color: var(--ink); font-family: var(--font-sans); }
.stMarkdown h1 { font-size: var(--fs-display); line-height: 1.25; letter-spacing: -0.4px; font-weight: 600; }
.stMarkdown h2, [data-testid="stMarkdownContainer"] h2 {
  font-size: var(--fs-title); line-height: 1.3; letter-spacing: -0.1px; font-weight: 600;
  padding-bottom: 8px; border-bottom: 1px solid var(--hairline); }
.stMarkdown h3 { font-size: var(--fs-subtitle); letter-spacing: 0; font-weight: 600; }
.stCaption, [data-testid="stCaptionContainer"], small { color: var(--muted); font-size: var(--fs-caption); }

/* ---------- 页头 wordmark ---------- */
.ci-hero { padding: 4px 0 16px; }
.ci-eyebrow {
  font-family: var(--font-sans); font-size: var(--fs-subtitle); line-height: 1.5;
  letter-spacing: 0.2px; font-weight: 600; color: var(--ink); }
.ci-eyebrow-note {
  font-family: var(--font-sans); font-size: var(--fs-body); line-height: 1.5;
  font-weight: 400; color: var(--muted); margin-left: 8px; }
.ci-eyebrow strong { color: var(--ink); font-weight: 600; }
.ci-eyebrow::before {
  content: ""; display: inline-block; width: 8px; height: 8px;
  background: var(--brand); border-radius: 2px; margin-right: 8px; }
.ci-title {
  font-size: var(--fs-display); line-height: 1.25; letter-spacing: -0.4px;
  font-weight: 600; color: var(--ink); margin: 8px 0 0; }
.ci-subtitle {
  color: var(--body); font-size: var(--fs-body); line-height: 1.6;
  max-width: 640px; margin: 8px 0 0; }

/* ---------- 指标卡 ---------- */
[data-testid="stMetric"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; padding: 16px 24px; }
[data-testid="stMetricValue"] {
  color: var(--ink); font-size: var(--fs-title); line-height: 1.25;
  letter-spacing: -0.2px; font-weight: 600; font-family: var(--font-sans); }
[data-testid="stMetricLabel"] {
  color: var(--muted); font-size: var(--fs-micro); letter-spacing: 0.5px;
  text-transform: uppercase; }
[data-testid="stMetricDelta"] { color: var(--muted); }

/* ---------- 标签页（激活橙色保留） ---------- */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  border-bottom: 1px solid var(--hairline); gap: 8px; background: transparent; }
[data-testid="stTabs"] button[data-baseweb="tab"] {
  color: var(--muted); font-size: var(--fs-body); padding: 8px 16px;
  border-bottom: 2px solid transparent; }
[data-testid="stTabs"] button[data-baseweb="tab"]:hover { color: var(--ink); }
[data-testid="stTabs"] button[aria-selected="true"] {
  color: var(--ink); font-weight: 600;
  border-bottom: 2px solid var(--brand); background: transparent; }

/* ---------- 按钮 ---------- */
.stButton button, [data-testid^="stBaseButton"] {
  font-family: var(--font-sans); font-size: var(--fs-body); border-radius: 8px;
  height: 40px; padding: 8px 16px; transition: all .12s ease; }
button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--brand); color: #fff; border: none; }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover {
  background: var(--brand-active); color: #fff; }
button[kind="secondary"], [data-testid="stBaseButton-secondary"] {
  background: var(--card); color: var(--ink);
  border: 1px solid var(--hairline-strong); }
button[kind="secondary"]:hover, [data-testid="stBaseButton-secondary"]:hover {
  border-color: var(--ink); color: var(--ink); background: var(--card); }

/* ---------- 输入控件 ---------- */
.stTextInput input, .stTextArea textarea, .stNumberInput input,
[data-baseweb="select"] > div, .stFileUploader [data-testid="stFileUploader"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 8px; color: var(--ink); font-size: var(--fs-body); }
.stTextInput input, .stNumberInput input { height: 40px; padding: 8px 16px; }
.stTextArea textarea { padding: 8px 16px; }
.stTextInput input:focus, .stTextArea textarea:focus,
[data-baseweb="select"]:focus-within > div {
  border-color: var(--brand) !important;
  box-shadow: 0 0 0 3px rgba(245, 78, 0, .12) !important; }
.stMarkdown label, label { color: var(--ink); font-size: var(--fs-caption); font-weight: 500; }
[data-baseweb="tag"] {
  background: var(--danger); color: #fff; border-radius: 9999px; font-weight: 500; }
[data-baseweb="tag"] svg { fill: #fff; }
[data-baseweb="tag"] button { color: #fff; }
.stSlider [role="slider"] { border-color: var(--brand); }
[data-testid="stProgress"] > div > div { background: var(--brand) !important; }

/* ---------- 折叠区 / 卡片 ---------- */
[data-testid="stExpander"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; }
[data-testid="stExpander"] summary { font-size: var(--fs-body); color: var(--ink); }
[data-testid="stExpander"]:hover { border-color: var(--hairline-strong); }

/* ---------- 表格 ---------- */
[data-testid="stDataFrame"] {
  background: var(--card); border: 1px solid var(--hairline); border-radius: 12px; }
[data-testid="stDataFrame"] table { font-size: var(--fs-caption); }

/* ---------- 代码 / 转写面（ide pane） ---------- */
code, pre, .stCode, [data-testid="stCodeBlock"], [data-testid="stText"] {
  font-family: var(--font-mono) !important; font-size: var(--fs-caption); line-height: 1.6; }
[data-testid="stCodeBlock"], [data-testid="stText"] {
  background: var(--canvas-soft) !important; border: 1px solid var(--hairline);
  border-radius: 8px; color: var(--body); }

/* ---------- 提示条（语义色：成功绿 / 警示红 / 信息中性） ---------- */
[data-testid="stAlert"] {
  border-radius: 8px; background: var(--canvas-soft);
  border: 1px solid var(--hairline); font-size: var(--fs-body); }
[data-testid="stSuccess"] { border-left: 3px solid var(--ok); }
[data-testid="stError"] { border-left: 3px solid var(--danger); }
[data-testid="stWarning"] { border-left: 3px solid var(--danger); }
[data-testid="stInfo"] { border-left: 3px solid var(--hairline-strong); }

/* ---------- 分隔线 / 杂项 ---------- */
hr, [data-testid="stDivider"] hr { border-color: var(--hairline); }
[data-testid="stFileUploadDropzone"] {
  background: var(--card); border: 1px dashed var(--hairline-strong);
  border-radius: 12px; }
button:focus-visible, a:focus-visible {
  outline: 2px solid var(--brand); outline-offset: 2px; }

/* ---------- 自定义标签页栏（支持外部跳转） ---------- */
.ci-tabrow { display: flex; gap: 8px; flex-wrap: wrap; }
.ci-tabrow .stButton { width: 100%; }
.ci-tabrow .stButton > button { width: 100%; border-radius: 8px; }

/* ---------- 帮助图标（自定义悬浮提示，几乎无延迟） ---------- */
.ci-help {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px; margin-left: 8px;
  border: 1px solid var(--hairline-strong); border-radius: 9999px;
  color: var(--muted); font-size: var(--fs-micro); font-family: var(--font-sans);
  cursor: help; vertical-align: -2px; position: relative; }
.ci-help::before {
  content: attr(data-tooltip);
  position: absolute;
  bottom: calc(100% + 8px);
  left: 50%;
  transform: translateX(-30%);
  background: var(--ink);
  color: #fff;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: var(--fs-caption);
  line-height: 1.5;
  font-weight: 400;
  white-space: pre-wrap;
  text-align: left;
  max-width: 340px;
  min-width: 220px;
  opacity: 0;
  visibility: hidden;
  transition: opacity 0.12s ease, visibility 0.12s ease;
  pointer-events: none;
  z-index: 1000;
  box-shadow: 0 4px 16px rgba(0,0,0,.12); }
.ci-help:hover::before {
  opacity: 1;
  visibility: visible; }
.ci-help::after {
  content: "";
  position: absolute;
  bottom: calc(100% + 2px);
  left: 50%;
  transform: translateX(-30%);
  border-width: 6px;
  border-style: solid;
  border-color: var(--ink) transparent transparent transparent;
  opacity: 0;
  visibility: hidden;
  transition: opacity 0.12s ease, visibility 0.12s ease; }
.ci-help:hover::after {
  opacity: 1;
  visibility: visible; }

/* ---------- 最近批次卡片 ---------- */
.ci-recbatch {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; padding: 16px 24px; margin-top: 8px; }
.ci-recbatch-head { display: flex; align-items: center; gap: 8px; }
.ci-recbatch-dot { width: 8px; height: 8px; border-radius: 9999px; background: var(--muted-soft); }
.ci-recbatch-dot.ok { background: var(--ok); }
.ci-recbatch-dot.warn { background: var(--brand); }
.ci-recbatch-dot.err { background: var(--danger); }
.ci-recbatch-time { color: var(--ink); font-weight: 600; font-size: var(--fs-body); }
.ci-recbatch-status { margin-left: auto; font-size: var(--fs-micro); padding: 2px 8px;
  border-radius: 9999px; border: 1px solid var(--hairline); color: var(--muted); }
.ci-recbatch-status.ok { color: var(--ok); border-color: rgba(31,138,101,.4); }
.ci-recbatch-status.err { color: var(--danger); border-color: rgba(207,45,86,.4); }
.ci-recbatch-status.warn { color: var(--brand); border-color: rgba(245,78,0,.4); }
.ci-recbatch-meta { color: var(--muted); font-size: var(--fs-caption); margin-top: 8px; }
.ci-recbatch-id { font-family: var(--font-mono); font-size: var(--fs-micro); color: var(--muted-soft); }

/* ---------- 上传区中文化（覆盖框架默认英文） ---------- */
[data-testid="stFileUploadDropzone"] [data-testid="stMarkdownContainer"] { font-size: 0; }
[data-testid="stFileUploadDropzone"] [data-testid="stMarkdownContainer"]::before {
  content: "将文件拖拽至此处"; font-size: var(--fs-body); color: var(--muted); }
[data-testid="stFileUploadDropzone"] button { font-size: 0; }
[data-testid="stFileUploadDropzone"] button::before {
  content: "浏览文件"; font-size: var(--fs-body); color: var(--brand); }

/* ---------- 区块间距（8pt 网格） ---------- */
.ci-section { margin-top: 24px; }
[data-testid="stFileUploader"] { max-width: 100%; }

/* ---------- 面包屑导航 ---------- */
.ci-breadcrumb {
  font-family: var(--font-sans); font-size: var(--fs-caption); color: var(--muted);
  letter-spacing: 0; margin: 0 0 8px; }
[data-testid="stTabs"],
.ci-tabrow + [data-testid="stHorizontalBlock"],
.ci-breadcrumb + div { margin-top: 0 !important; }
[data-testid="stButton"] { margin-bottom: 0 !important; }
.ci-breadcrumb .ci-crumb-sep { margin: 0 8px; color: var(--muted-soft); }
.ci-breadcrumb .ci-crumb-cur { color: var(--ink); font-weight: 600; }

/* ---------- 模块卡片（Streamlit container border=True 作卡片容器，避免手写 div 产生空 white box） ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--card) !important;
  border: 1px solid var(--hairline) !important;
  border-radius: 12px !important;
  padding: 16px 24px !important;
  margin: 8px 0 !important; }
/* 卡片内相邻元素间距：统一 8pt */
[data-testid="stVerticalBlockBorderWrapper"] > div > [data-testid="stVerticalBlock"] > div {
  margin-bottom: 8px !important; }
[data-testid="stVerticalBlockBorderWrapper"] > div > [data-testid="stVerticalBlock"] > div:last-child {
  margin-bottom: 0 !important; }
.ci-card-title {
  font-family: var(--font-sans); font-size: var(--fs-subtitle); font-weight: 600;
  color: var(--ink); margin-bottom: 4px; }
.ci-card-desc { font-size: var(--fs-caption); color: var(--muted); margin-bottom: 8px; }

/* ---------- 列表项操作按钮列：与左侧标题/expander 垂直居中对齐 ---------- */
.ci-action-col {
  display: flex; align-items: center; justify-content: flex-end;
  min-height: 40px; }

/* ---------- 标签页 hover 交互（激活橙色保留） ---------- */
.ci-tabrow .stButton > button:hover { border-color: var(--ink); }

/* ---------- 上传区橙色拖拽高亮（复用 --brand，不新增颜色） ---------- */
[data-testid="stFileUploadDropzone"] {
  border: 1.5px dashed var(--brand) !important;
  transition: border-color .12s ease, background .12s ease; }
[data-testid="stFileUploadDropzone"]:hover,
[data-testid="stFileUploadDropzone"]:focus-within {
  border-color: var(--brand-active) !important;
  background: rgba(245, 78, 0, .05) !important; }

/* ---------- 示例模板下载按钮放大（提升权重，仍用统一字号） ---------- */
.ci-card [data-testid="stDownloadButton"] button {
  height: 48px !important; font-size: var(--fs-subtitle) !important; font-weight: 600 !important; }
"""

HERO = """
<div class="ci-hero">
  <span class="ci-eyebrow">AI Call Inspection · 通话巡检</span>
  <h1 class="ci-title">AI 通话巡检台</h1>
  <p class="ci-subtitle">上传通话 Excel，依据巡检规则自动巡检通话，输出问题与优化建议。</p>
</div>
"""
