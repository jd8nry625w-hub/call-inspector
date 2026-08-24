# -*- coding: utf-8 -*-
"""工作台视觉主题 —— 参考 Cursor 设计语言（cursor-DESIGN.md）。

暖米画布 + 墨黑文字 + 唯一品牌橙；发丝线卡片、无阴影；
Inter 作正文/标题（CursorGothic 替代），JetBrains Mono 作代码面。
在 app.py 里 `st.markdown(theme.CSS, unsafe_allow_html=True)` 注入即可。
"""

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400&display=swap');

:root {
  --primary: #f54e00;
  --primary-active: #d04200;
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
  --error: #cf2d56;
  --success: #1f8a65;
  --tl-thinking: #dfa88f;
  --tl-grep: #9fc9a2;
  --tl-read: #9fbbe0;
  --tl-edit: #c0a8dd;
  --tl-done: #c08532;
  --font-sans: 'Inter', system-ui, 'Helvetica Neue', Helvetica, Arial, sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}

/* ---------- 画布与正文 ---------- */
.stApp { background: var(--canvas); }
section.main > .block-container { max-width: 1200px; padding-top: 2.5rem; padding-bottom: 4rem; }
.stApp, .stMarkdown, p, li, label, .stMarkdown p { color: var(--body); }
.stMarkdown p, li { font-size: 14px; line-height: 1.55; }
.stMarkdown strong { color: var(--ink); font-weight: 600; }
.stMarkdown a { color: var(--ink); text-decoration: underline; text-decoration-color: var(--hairline-strong); }
.stMarkdown a:hover { color: var(--primary); text-decoration-color: var(--primary); }
::selection { background: rgba(245, 78, 0, .16); }
footer { visibility: hidden; }

/* ---------- 标题：杂志感紧字距 ---------- */
h1, h2, h3, .stMarkdown h1, .stMarkdown h2, .stMarkdown h3 {
  color: var(--ink); font-family: var(--font-sans); }
.stMarkdown h1 { font-size: 36px; line-height: 1.2; letter-spacing: -0.72px; font-weight: 400; }
.stMarkdown h2, [data-testid="stMarkdownContainer"] h2 {
  font-size: 22px; line-height: 1.3; letter-spacing: -0.11px; font-weight: 500;
  padding-bottom: 10px; border-bottom: 1px solid var(--hairline); }
.stMarkdown h3 { font-size: 16px; letter-spacing: 0; font-weight: 600; }
.stCaption, [data-testid="stCaptionContainer"], small { color: var(--muted); font-size: 13px; }

/* ---------- 页头 wordmark ---------- */
.ci-hero { padding: 4px 0 12px; }
.ci-eyebrow {
  font-family: var(--font-sans); font-size: 14px; line-height: 1.5;
  letter-spacing: 0.2px; font-weight: 600; color: var(--ink); }
.ci-eyebrow-note {
  font-family: var(--font-sans); font-size: 14px; line-height: 1.5;
  font-weight: 400; color: var(--muted); margin-left: 12px; }
.ci-eyebrow strong { color: var(--ink); font-weight: 600; }
.ci-eyebrow::before {
  content: ""; display: inline-block; width: 8px; height: 8px;
  background: var(--primary); border-radius: 2px; margin-right: 8px; }
.ci-title {
  font-size: 36px; line-height: 1.2; letter-spacing: -0.72px;
  font-weight: 400; color: var(--ink); margin: 6px 0 0; }
.ci-subtitle {
  color: var(--body); font-size: 16px; line-height: 1.5;
  max-width: 640px; margin: 14px 0 0; }

/* ---------- 指标卡 ---------- */
[data-testid="stMetric"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; padding: 16px 20px; }
[data-testid="stMetricValue"] {
  color: var(--ink); font-size: 26px; line-height: 1.25;
  letter-spacing: -0.325px; font-weight: 500; font-family: var(--font-sans); }
[data-testid="stMetricLabel"] {
  color: var(--muted); font-size: 11px; letter-spacing: 0.88px;
  text-transform: uppercase; }
[data-testid="stMetricDelta"] { color: var(--muted); }

/* ---------- 标签页 ---------- */
[data-testid="stTabs"] [data-baseweb="tab-list"] {
  border-bottom: 1px solid var(--hairline); gap: 8px; background: transparent; }
[data-testid="stTabs"] button[data-baseweb="tab"] {
  color: var(--muted); font-size: 14px; padding: 10px 14px;
  border-bottom: 2px solid transparent; }
[data-testid="stTabs"] button[data-baseweb="tab"]:hover { color: var(--ink); }
[data-testid="stTabs"] button[aria-selected="true"] {
  color: var(--ink); font-weight: 500;
  border-bottom: 2px solid var(--primary); background: transparent; }

/* ---------- 按钮 ---------- */
.stButton button, [data-testid^="stBaseButton"] {
  font-family: var(--font-sans); font-size: 14px; border-radius: 8px;
  height: 40px; padding: 10px 18px; transition: all .12s ease; }
button[kind="primary"], [data-testid="stBaseButton-primary"] {
  background: var(--primary); color: #fff; border: none; }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover {
  background: var(--primary-active); color: #fff; }
button[kind="secondary"], [data-testid="stBaseButton-secondary"] {
  background: var(--card); color: var(--ink);
  border: 1px solid var(--hairline-strong); }
button[kind="secondary"]:hover, [data-testid="stBaseButton-secondary"]:hover {
  border-color: var(--ink); color: var(--ink); background: var(--card); }

/* ---------- 输入控件 ---------- */
.stTextInput input, .stTextArea textarea, .stNumberInput input,
[data-baseweb="select"] > div, .stFileUploader [data-testid="stFileUploader"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 8px; color: var(--ink); font-size: 14px; }
.stTextInput input, .stNumberInput input { height: 44px; padding: 12px 16px; }
.stTextArea textarea { padding: 12px 16px; }
.stTextInput input:focus, .stTextArea textarea:focus,
[data-baseweb="select"]:focus-within > div {
  border-color: var(--primary) !important;
  box-shadow: 0 0 0 3px rgba(245, 78, 0, .12) !important; }
.stMarkdown label, label { color: var(--ink); font-size: 13px; font-weight: 500; }
[data-baseweb="tag"] {
  background: var(--error); color: #fff; border-radius: 9999px; font-weight: 500; }
[data-baseweb="tag"] svg { fill: #fff; }
[data-baseweb="tag"] button { color: #fff; }
.stSlider [role="slider"] { border-color: var(--primary); }
[data-testid="stProgress"] > div > div { background: var(--primary) !important; }

/* ---------- 折叠区 / 卡片 ---------- */
[data-testid="stExpander"] {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; }
[data-testid="stExpander"] summary { font-size: 14px; color: var(--ink); }
[data-testid="stExpander"]:hover { border-color: var(--hairline-strong); }

/* ---------- 表格 ---------- */
[data-testid="stDataFrame"] {
  background: var(--card); border: 1px solid var(--hairline); border-radius: 12px; }
[data-testid="stDataFrame"] table { font-size: 13px; }

/* ---------- 代码 / 转写面（ide pane） ---------- */
code, pre, .stCode, [data-testid="stCodeBlock"], [data-testid="stText"] {
  font-family: var(--font-mono) !important; font-size: 13px; line-height: 1.5; }
[data-testid="stCodeBlock"], [data-testid="stText"] {
  background: var(--canvas-soft) !important; border: 1px solid var(--hairline);
  border-radius: 8px; color: var(--body); }

/* ---------- 提示条 ---------- */
[data-testid="stAlert"] {
  border-radius: 8px; background: var(--canvas-soft);
  border: 1px solid var(--hairline); font-size: 14px; }
[data-testid="stSuccess"] { border-left: 3px solid var(--success); }
[data-testid="stError"] { border-left: 3px solid var(--error); }
[data-testid="stWarning"] { border-left: 3px solid var(--tl-done); }
[data-testid="stInfo"] { border-left: 3px solid var(--tl-read); }

/* ---------- 分隔线 / 杂项 ---------- */
hr, [data-testid="stDivider"] hr { border-color: var(--hairline); }
[data-testid="stFileUploadDropzone"] {
  background: var(--card); border: 1px dashed var(--hairline-strong);
  border-radius: 12px; }
button:focus-visible, a:focus-visible {
  outline: 2px solid var(--primary); outline-offset: 2px; }

/* ---------- 自定义标签页栏（支持外部跳转） ---------- */
.ci-tabrow { display: flex; gap: 6px; flex-wrap: wrap; }
.ci-tabrow .stButton { width: 100%; }
.ci-tabrow .stButton > button { width: 100%; border-radius: 8px; }

/* ---------- 帮助图标（自定义悬浮提示，几乎无延迟） ---------- */
.ci-help {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px; margin-left: 10px;
  border: 1px solid var(--hairline-strong); border-radius: 9999px;
  color: var(--muted); font-size: 12px; font-family: var(--font-sans);
  cursor: help; vertical-align: -2px; position: relative; }
.ci-help::before {
  content: attr(data-tooltip);
  position: absolute;
  bottom: calc(100% + 8px);
  left: 50%;
  transform: translateX(-30%);
  background: var(--ink);
  color: #fff;
  padding: 10px 14px;
  border-radius: 10px;
  font-size: 13px;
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
  border-radius: 12px; padding: 16px 18px; margin-top: 10px; }
.ci-recbatch-head { display: flex; align-items: center; gap: 10px; }
.ci-recbatch-dot { width: 8px; height: 8px; border-radius: 9999px; background: var(--muted-soft); }
.ci-recbatch-dot.ok { background: var(--success); }
.ci-recbatch-dot.warn { background: var(--tl-done); }
.ci-recbatch-dot.err { background: var(--error); }
.ci-recbatch-time { color: var(--ink); font-weight: 600; font-size: 14px; }
.ci-recbatch-status { margin-left: auto; font-size: 12px; padding: 2px 10px;
  border-radius: 9999px; border: 1px solid var(--hairline); color: var(--muted); }
.ci-recbatch-status.ok { color: var(--success); border-color: rgba(31,138,101,.4); }
.ci-recbatch-status.err { color: var(--error); border-color: rgba(207,45,86,.4); }
.ci-recbatch-status.warn { color: var(--tl-done); border-color: rgba(192,133,50,.4); }
.ci-recbatch-meta { color: var(--muted); font-size: 13px; margin-top: 8px; }
.ci-recbatch-id { font-family: var(--font-mono); font-size: 12px; color: var(--muted-soft); }

/* ---------- 上传区中文化（覆盖框架默认英文） ---------- */
[data-testid="stFileUploadDropzone"] [data-testid="stMarkdownContainer"] { font-size: 0; }
[data-testid="stFileUploadDropzone"] [data-testid="stMarkdownContainer"]::before {
  content: "将文件拖拽至此处"; font-size: 14px; color: var(--muted); }
[data-testid="stFileUploadDropzone"] button { font-size: 0; }
[data-testid="stFileUploadDropzone"] button::before {
  content: "浏览文件"; font-size: 14px; color: var(--primary); }

/* ---------- 区块间距 ---------- */
.ci-section { margin-top: 28px; }
[data-testid="stFileUploader"] { max-width: 100%; }

/* ---------- 面包屑导航 ---------- */
.ci-breadcrumb {
  font-family: var(--font-sans); font-size: 13px; color: var(--muted);
  letter-spacing: 0; margin: 0 0 4px; }
/* 压缩标签栏与面包屑之间的空白 */
[data-testid="stTabs"],
.ci-tabrow + [data-testid="stHorizontalBlock"],
.ci-breadcrumb + div { margin-top: 0 !important; }
[data-testid="stButton"] { margin-bottom: 0 !important; }
.ci-breadcrumb .ci-crumb-sep { margin: 0 8px; color: var(--muted-soft); }
.ci-breadcrumb .ci-crumb-cur { color: var(--ink); font-weight: 600; }

/* ---------- 模块卡片（卡片划分，仅用现有 token，不新增颜色） ---------- */
.ci-card {
  background: var(--card); border: 1px solid var(--hairline);
  border-radius: 12px; padding: 16px 18px; margin: 10px 0; }
.ci-card-title {
  font-family: var(--font-sans); font-size: 16px; font-weight: 600;
  color: var(--ink); margin-bottom: 3px; }
.ci-card-desc { font-size: 13px; color: var(--muted); margin-bottom: 10px; }
/* 压缩卡片内部 Streamlit 原生元素产生的多余空白 */
.ci-card [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlockBorderWrapper"] {
  margin-bottom: 0 !important; }
.ci-card p { margin-bottom: 0.25rem; }

/* ---------- 标签页 hover 交互（激活橙色保留） ---------- */
.ci-tabrow .stButton > button:hover { border-color: var(--ink); }

/* ---------- 上传区橙色拖拽高亮（复用 --primary，不新增颜色） ---------- */
[data-testid="stFileUploadDropzone"] {
  border: 1.5px dashed var(--primary) !important;
  transition: border-color .12s ease, background .12s ease; }
[data-testid="stFileUploadDropzone"]:hover,
[data-testid="stFileUploadDropzone"]:focus-within {
  border-color: var(--primary-active) !important;
  background: rgba(245, 78, 0, .05) !important; }

/* ---------- 示例模板下载按钮放大（提升权重） ---------- */
.ci-card [data-testid="stDownloadButton"] button {
  height: 46px !important; font-size: 15px !important; font-weight: 600 !important; }
"""

HERO = """
<div class="ci-hero">
  <span class="ci-eyebrow">AI Call Inspection · 通话巡检</span>
  <h1 class="ci-title">AI 通话巡检台</h1>
  <p class="ci-subtitle">上传通话 Excel，依据巡检规则自动巡检通话，输出问题与优化建议。</p>
</div>
"""
