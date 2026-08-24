# -*- coding: utf-8 -*-
"""AI 外呼通话巡检工作台

启动：python3 -m streamlit run ~/.call_inspector/app.py --server.port 8530
"""
import io
import json
import re
import time
from datetime import datetime

import pandas as pd
import streamlit as st

import importlib

import core
importlib.reload(core)  # 让 core.py 的改动在 Rerun 时立即生效，无需重启服务

import theme
importlib.reload(theme)

st.set_page_config(
    page_title="AI 通话巡检台",
    page_icon="data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A//www.w3.org/2000/svg%22%20viewBox%3D%220%200%2032%2032%22%3E%3Crect%20width%3D%2232%22%20height%3D%2232%22%20rx%3D%227%22%20fill%3D%22%23F54E00%22/%3E%3Cg%20transform%3D%22translate%284%2C4%29%22%3E%3Cpath%20d%3D%22M22%2016.92v3a2%202%200%200%201-2.18%202%2019.79%2019.79%200%200%201-8.63-3.07%2019.5%2019.5%200%200%201-6-6%2019.79%2019.79%200%200%201-3.07-8.67A2%202%200%200%201%204.11%202h3a2%202%200%200%201%202%201.72c.127.96.361%201.903.7%202.81a2%202%200%200%201-.45%202.11L8.09%209.91a16%2016%200%200%200%206%206l1.27-1.27a2%202%200%200%201%202.11-.45c.907.339%201.85.573%202.81.7A2%202%200%200%201%2022%2016.92z%22%20fill%3D%22%23fff%22/%3E%3C/g%3E%3C/svg%3E",
    layout="wide")

# Cursor 设计语言主题（见 theme.py；不想要时删除下面两行即可）
st.markdown("<style>%s</style>" % theme.CSS, unsafe_allow_html=True)
st.markdown(theme.HERO, unsafe_allow_html=True)


# ---------------- 工具函数 ----------------

def guess_columns(df):
    id_col, text_col, intent_col = "", "", ""
    for c in df.columns:
        lc = str(c).lower()
        if any(k in lc for k in ["id", "通话", "呼叫", "任务编号", "号码"]):
            id_col = c
            break
    for c in df.columns:
        lc = str(c).lower()
        if any(k in lc for k in ["asr", "转译", "转写", "文本", "对话", "内容", "记录"]):
            text_col = c
            break
    for c in df.columns:
        if "意向" in str(c):
            intent_col = c
            break
    if not text_col and len(df.columns) > 0:
        avg_len = {}
        for c in df.columns:
            try:
                avg_len[c] = df[c].fillna("").astype(str).str.len().mean()
            except Exception:
                avg_len[c] = 0
        text_col = max(avg_len, key=avg_len.get)
    return id_col, text_col, intent_col


def load_excel(uploaded):
    return pd.read_excel(uploaded, dtype=str).fillna("")


def issues_dataframe(issues):
    rows = []
    for c in issues:
        r = c.get("result") or {}
        row = {
            "通话ID": c["call_id"],
            "意向判定": r.get("intent_level", "") or "无",
            "原标注": c.get("original_intent", "") or "",
            "严重程度": r.get("severity", ""),
            "问题类型": "、".join(r.get("issue_types", [])),
            "判断原因": r.get("reason", ""),
            "关键证据": r.get("evidence", ""),
            "ASR备注": r.get("asr_note", "") or "",
            "复核状态": c.get("review", "未复核"),
            "备注": c.get("note", ""),
        }
        for k, v in (c.get("extra") or {}).items():
            row[k] = v
        rows.append(row)
    return pd.DataFrame(rows)


def render_batch(batch, prefix="run", enabled_issue_types=None):
    """渲染某个批次的巡检结果。prefix 用于区分不同标签页中的组件 key。
    enabled_issue_types 非空时，仅展示命中所选巡检项的通话。"""
    if enabled_issue_types:
        _eset = set(enabled_issue_types)
        batch = dict(batch)
        batch["calls"] = [
            c for c in batch["calls"]
            if set((c.get("result") or {}).get("issue_types", [])) & _eset
        ]
    stats = core.batch_stats(batch)
    bid = batch["batch_id"]

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("总通话数", stats["total"])
    c2.metric("已分析", stats["done"])
    c3.metric("发现问题", len(stats["issues"]))
    c4.metric("分析失败", len(stats["errors"]))
    c5.metric("待分析", len(stats["pending"]))

    req = (batch.get("requirement") or "").strip()
    meta = "创建时间：%s" % batch.get("created_at", "")
    if batch.get("script_name"):
        meta += "　|　话术：%s" % batch["script_name"]
    if batch.get("source_file"):
        meta += "　|　来源：%s" % batch["source_file"]
    st.caption(meta)
    if req:
        st.caption("巡检要求：" + req.replace("\n", " ")[:150])
    if (batch.get("intent_rules") or "").strip():
        st.caption("意向规则：" + batch["intent_rules"].replace("\n", " ")[:150])

    if stats["pending"]:
        st.info("还有 %d 条待分析。配置 API Key 后可点击「继续巡检」完成剩余通话。" % len(stats["pending"]))

    issues = stats["issues"]
    if issues:
        st.subheader("问题通话清单（%d 条）" % len(issues))
        sev_order = {"高": 0, "中": 1, "低": 2}
        issues_sorted = sorted(issues, key=lambda c: sev_order.get((c.get("result") or {}).get("severity", "低"), 3))
        st.dataframe(issues_dataframe(issues_sorted), use_container_width=True, hide_index=True)

        st.download_button(
            "导出问题清单 Excel",
            data=issues_to_excel(issues_sorted),
            file_name="巡检问题清单_%s.xlsx" % bid,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            key="dl_xlsx_%s_%s" % (prefix, bid),
        )
        with st.expander("复制问题通话 ID 列表"):
            st.code("\n".join(c["call_id"] for c in issues_sorted))
        with st.expander("导出全部分析结果 JSON"):
            export_all = {
                "batch_id": bid,
                "requirement": batch.get("requirement", ""),
                "results": [
                    dict(call_id=c["call_id"], review=c.get("review", ""),
                         note=c.get("note", ""), **(c.get("result") or {}))
                    for c in batch["calls"] if c.get("status") == "done"
                ],
            }
            st.download_button(
                "下载结果 JSON",
                data=json.dumps(export_all, ensure_ascii=False, indent=2).encode("utf-8"),
                file_name="巡检结果_%s.json" % bid,
                mime="application/json",
                key="dl_json_%s_%s" % (prefix, bid),
            )

        # ---- 问题总结与调整建议 ----
        st.subheader("问题总结与调整建议")
        summ = core.build_batch_summary(batch)
        st.markdown(summ["overview_md"])
        cl, cr = st.columns(2)
        with cl:
            st.markdown("**问题类型分布**")
            st.markdown("\n".join("- %s：%d 通" % (t, n) for t, n in summ["type_sorted"]) or "无")
        with cr:
            st.markdown("**原标注与判定不一致**")
            if summ["mis_sorted"]:
                st.markdown("\n".join("- %s：%d 通" % (k, v) for k, v in summ["mis_sorted"]))
            else:
                st.markdown("无")
        if summ["patterns"]:
            st.markdown("**典型问题模式**")
            st.markdown("\n".join("- %s（%d 通，如 %s）" % (
                p["name"], p["count"], "、".join(p["ids"][:3])) for p in summ["patterns"]))
        if summ["recs"]:
            st.markdown("**调整建议**")
            st.markdown("\n".join("%d. %s" % (i + 1, t) for i, t in enumerate(summ["recs"])))
        with st.expander("复制总结文本"):
            st.code(summ["text"])
        st.download_button(
            "下载总结 Markdown",
            data=summ["text"].encode("utf-8"),
            file_name="问题总结_%s.md" % bid,
            mime="text/markdown",
            key="dl_sum_%s_%s" % (prefix, bid),
        )

        # ---- 人工复核区 ----
        st.subheader("人工复核")
        opts = [c["call_id"] for c in issues_sorted]
        sel = st.selectbox("选择要复核的通话", opts, key="rev_sel_%s_%s" % (prefix, bid))
        call = next((c for c in issues_sorted if c["call_id"] == sel), None)
        if call:
            r = call.get("result") or {}
            st.markdown("**严重程度**：%s　|　**问题类型**：%s" % (
                r.get("severity", ""), "、".join(r.get("issue_types", [])) or "—"))
            st.markdown("**判断原因**：%s" % (r.get("reason") or "—"))
            if r.get("evidence"):
                st.markdown("**关键证据**：%s" % r["evidence"])
            intent_md = "**意向判定**：%s" % (r.get("intent_level") or "无")
            if r.get("intent_reason"):
                intent_md += "（%s）" % r["intent_reason"]
            if call.get("original_intent"):
                intent_md += "　|　**原标注**：%s" % call["original_intent"]
            st.markdown(intent_md)
            if r.get("asr_note"):
                st.info("ASR 转写备注（不算问题）：%s" % r["asr_note"])
            if call.get("extra"):
                st.caption("附加字段：" + "　".join("%s=%s" % (k, v) for k, v in call["extra"].items() if v))
            with st.expander("查看完整对话转写"):
                st.text(call.get("dialogue", ""))

            st.markdown("**修正判断**（点「保存复核结果」后生效）")
            new_types = st.multiselect(
                "问题类型（标准清单，可多选；全部取消勾选 = 该通话不算问题）",
                core.STANDARD_ISSUE_TYPES,
                default=[t for t in (r.get("issue_types") or []) if t in core.STANDARD_ISSUE_TYPES],
                key="rev_types_%s_%s_%s" % (prefix, bid, sel))
            ic1, ic2 = st.columns([1, 2])
            with ic1:
                new_intent = st.selectbox(
                    "修正意向等级", ["不修改"] + core.INTENT_LEVELS + ["无"],
                    key="rev_intent_%s_%s_%s" % (prefix, bid, sel))
            with ic2:
                new_asr_note = st.text_input("ASR 备注（如转写不准的位置，仅记录不深究）",
                                            value=r.get("asr_note", ""),
                                            key="rev_asr_%s_%s_%s" % (prefix, bid, sel))

            col_a, col_b = st.columns([1, 2])
            with col_a:
                review_opts = ["未复核", "确认问题", "误判（实际正常）"]
                cur = call.get("review", "未复核")
                idx = review_opts.index(cur) if cur in review_opts else 0
                new_review = st.radio("复核结论", review_opts, index=idx,
                                      key="rev_radio_%s_%s_%s" % (prefix, bid, sel))
            with col_b:
                new_note = st.text_input("备注", value=call.get("note", ""),
                                         key="rev_note_%s_%s_%s" % (prefix, bid, sel))
            if st.button("保存复核结果", key="rev_save_%s_%s" % (prefix, bid)):
                old_types = set(r.get("issue_types") or [])
                r["issue_types"] = list(new_types)
                if set(new_types) != old_types:
                    if not new_types:
                        r["has_issue"] = False
                        r["severity"] = "无"
                    else:
                        r["has_issue"] = True
                if new_intent != "不修改":
                    r["intent_level"] = new_intent
                r["asr_note"] = new_asr_note
                call["review"] = new_review
                call["note"] = new_note
                core.save_batch(batch)
                st.success("已保存：%s（复核结论：%s）" % (sel, new_review))
                st.rerun()
    elif stats["done"] > 0:
        st.success("本批次已分析 %d 条通话，未发现问题。" % stats["done"])

    if stats["errors"]:
        with st.expander("分析失败的通话（%d 条，可点击「继续巡检」重试）" % len(stats["errors"])):
            for c in stats["errors"][:20]:
                st.caption("%s：%s" % (c["call_id"], (c.get("result") or {}).get("error", "")[:150]))


def issues_to_excel(issues):
    buf = io.BytesIO()
    issues_dataframe(issues).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


def sample_template_bytes():
    """生成示例 Excel 模板（含 ASR 转写列），供用户下载参考格式。"""
    buf = io.BytesIO()
    pd.DataFrame([
        {"通话ID": "C001",
         "ASR转写文本": "机器人：您好，我们这边有一项优惠活动。客户：多少钱？机器人：我帮您查一下价格。客户：好的。",
         "原意向标注": "A"},
        {"通话ID": "C002",
         "ASR转写文本": "机器人：您好，打扰了。客户：不需要，谢谢。机器人：好的，不打扰了，祝您生活愉快。",
         "原意向标注": "D"},
    ]).to_excel(buf, index=False, engine="openpyxl")
    return buf.getvalue()


# ---------------- 页面 ----------------

# 标签页：无 emoji，状态值保持纯文字（其它 tab 的 elif 判断依赖无 emoji 的值）
TABS = ["通话巡检", "话术管理", "巡检规则模板", "历史记录", "回收站", "设置"]
if "_active_tab" not in st.session_state:
    st.session_state["_active_tab"] = "通话巡检"
_tab_cols = st.columns(len(TABS))
for _i, _t in enumerate(TABS):
    with _tab_cols[_i]:
        if st.button(_t, key="ci_tab_%d" % _i,
                     type="primary" if st.session_state["_active_tab"] == _t else "secondary",
                     use_container_width=True):
            st.session_state["_active_tab"] = _t
            st.rerun()
_selected = st.session_state["_active_tab"]

# 面包屑导航（markdown 模拟，轻分割线由 CSS 控制，避免 st.divider 大间距）
_CRUMB_NAME = {"通话巡检": "通话巡检", "话术管理": "话术管理", "巡检规则模板": "巡检规则模板",
               "历史记录": "历史记录", "回收站": "回收站", "设置": "设置"}
st.markdown(
    '<nav class="ci-breadcrumb">AI 通话巡检台'
    '<span class="ci-crumb-sep">/</span>'
    '<span class="ci-crumb-cur">%s</span></nav>' % _CRUMB_NAME.get(_selected, _selected),
    unsafe_allow_html=True)

# 巡检项业务释义（替代原生 tooltip，集中放在折叠面板）
ISSUE_DEFINITIONS = {
    "答非所问": "机器人回复与用户问题无关，未正面回应客户诉求。",
    "机械重复同一话术": "反复播放同一段话术，不因用户反应调整，缺乏灵活性。",
    "话术流程错误": "未按既定销售/服务流程推进，顺序或环节缺失。",
    "打断客户": "客户尚未说完即抢话，影响体验与信息收集。",
    "关键信息未介绍(价格/活动等)": "应介绍的核心信息（如价格、优惠、活动）遗漏。",
    "产品或价格信息错误": "介绍的产品参数、资费、优惠与实际不符。",
    "超范围承诺": "做出无法兑现或超出授权的承诺（如保过、免单）。",
    "客户明确拒绝后仍推销": "客户已明确拒绝/挂意，仍继续推销。",
    "客户投诉未处理": "客户表达不满/投诉时未致歉、未升级或未解决。",
    "客户要求转人工未响应": "客户要求转接人工坐席但未满足。",
    "客户负面情绪未安抚": "客户焦虑/愤怒时缺乏共情与安抚。",
    "意向误判嫌疑": "模型判定意向等级与原标注不一致，需人工复核。",
    "其他": "自定义巡检项，按实际业务含义判定。",
}

cfg = core.load_config()

# ============ 巡检页 ============
if _selected == "通话巡检":
    cfg = core.load_config()

    # —— 模块1：巡检规则模板配置 ——
    with st.container(border=True):
        st.markdown('<div class="ci-card-title">巡检规则模板配置</div>', unsafe_allow_html=True)
        st.markdown('<div class="ci-card-desc">选择已保存的巡检规则模板可一键带入巡检项与要求；也可新建模板。</div>', unsafe_allow_html=True)

        _itpls = cfg.get("issue_templates") or {}
        _itpl_choice = st.selectbox("选择巡检规则模板", ["（不使用）"] + list(_itpls.keys()), key="issue_tpl_choice")
        _prev = st.session_state.get("_issue_tpl_prev", "（不使用）")
        if _itpl_choice != _prev:
            st.session_state["_issue_tpl_prev"] = _itpl_choice
            if _itpl_choice != "（不使用）":
                _t = _itpls[_itpl_choice]
                _all = core.allowed_issue_types(cfg)
                _valid = [x for x in (_t.get("issue_types") or core.STANDARD_ISSUE_TYPES) if x in _all]
                st.session_state["selected_issues"] = _valid or list(core.STANDARD_ISSUE_TYPES)
                st.session_state["req_text"] = _t.get("requirement", "")
                st.session_state["intent_rules_text"] = _t.get("intent_rules", "")
            else:
                st.session_state["selected_issues"] = list(core.STANDARD_ISSUE_TYPES)
                st.session_state["req_text"] = ""
                st.session_state["intent_rules_text"] = ""
            st.rerun()

        _c1, _c2, _c3 = st.columns([2, 1, 1])
        with _c2:
            _preview = st.button("预览模板", use_container_width=True, key="btn_preview_tpl")
        with _c3:
            if st.button("新建模板", use_container_width=True, key="btn_new_tpl"):
                st.session_state["_active_tab"] = "巡检规则模板"
                st.rerun()
        if _preview and _itpl_choice != "（不使用）":
            _t = _itpls.get(_itpl_choice, {})
            with st.expander("模板巡检项预览：%s" % _itpl_choice, expanded=True):
                _items = _t.get("issue_types") or []
                if _items:
                    st.markdown("\n".join("- %s" % x for x in _items))
                else:
                    st.caption("（该模板未配置巡检项）")
                if (_t.get("requirement") or "").strip():
                    st.markdown("**巡检要求**：%s" % _t["requirement"])
                if (_t.get("intent_rules") or "").strip():
                    st.markdown("**意向规则**：%s" % _t["intent_rules"])

    # —— 模块2：巡检项配置 ——
    with st.container(border=True):
        st.markdown('<div class="ci-card-title">巡检项配置</div>', unsafe_allow_html=True)
        st.markdown('<div class="ci-card-desc">勾选或自定义需要纳入本次巡检的问题类型；点击标签上的 × 即可移除。</div>', unsafe_allow_html=True)

        _b1, _b2 = st.columns([1, 1])
        with _b1:
            if st.button("全选", use_container_width=True, key="btn_sel_all"):
                st.session_state["selected_issues"] = list(core.allowed_issue_types(cfg))
                st.session_state["_sel_prev"] = list(core.allowed_issue_types(cfg))
                st.rerun()
        with _b2:
            if st.button("清空", use_container_width=True, key="btn_sel_clear"):
                st.session_state["selected_issues"] = []
                st.session_state["_sel_prev"] = []
                st.rerun()

        _all_issue_types = core.allowed_issue_types(cfg)

        def _on_sel_change():
            # 同步：被移除的自定义巡检项从常驻列表里删除
            _new = st.session_state.get("selected_issues", [])
            _custom = cfg.get("custom_issue_types") or []
            if any(c not in _new for c in _custom):
                cfg["custom_issue_types"] = [c for c in _custom if c in _new]
                core.save_config(cfg)
            st.session_state["_sel_prev"] = list(_new)
        st.multiselect(
            "巡检项（可多选，取消勾选即从本次巡检中剔除）",
            _all_issue_types,
            default=st.session_state.get("selected_issues", list(core.STANDARD_ISSUE_TYPES)),
            key="selected_issues", on_change=_on_sel_change)

        # 自定义巡检项：输入 + 添加 → 实时生成红色关闭标签
        _ci1, _ci2 = st.columns([3, 1])
        with _ci1:
            _custom_input = st.text_input("自定义巡检项（多个用逗号或回车分隔）", key="custom_issue_input",
                                          placeholder="例如：用户插队、用户辱骂")
        with _ci2:
            st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
            if st.button("添加", key="btn_add_custom_issue", use_container_width=True):
                _raw = str(_custom_input or "").strip()
                if _raw:
                    _new_items = [x.strip() for x in re.split(r"[,，、;；/\n]", _raw) if x.strip()]
                    _custom = cfg.get("custom_issue_types") or []
                    _added = []
                    for _it in _new_items:
                        if _it not in _custom and _it not in core.STANDARD_ISSUE_TYPES:
                            _custom.append(_it)
                            _added.append(_it)
                    if _added:
                        cfg["custom_issue_types"] = _custom
                        core.save_config(cfg)
                        _cur = st.session_state.get("selected_issues", [])
                        _cur = list(dict.fromkeys(_cur + _added))
                        st.session_state["selected_issues"] = _cur
                        st.session_state["_sel_prev"] = list(_cur)
                        st.session_state.pop("custom_issue_input", None)
                        st.success("已添加：%s" % "、".join(_added))
                        st.rerun()
                    else:
                        st.warning("输入的项已存在或为空。")
                else:
                    st.warning("请先输入要添加的巡检项。")

        # 巡检项释义：折叠面板，集中展示全部业务说明（替代原生 tooltip）
        with st.expander("巡检项释义"):
            _rows = [{"巡检项": _t, "业务说明": ISSUE_DEFINITIONS.get(_t, "自定义巡检项，按实际业务含义判定。")}
                     for _t in _all_issue_types]
            st.table(pd.DataFrame(_rows))
        st.markdown('</div>', unsafe_allow_html=True)

    # —— 模块3：通话数据 Excel 上传 ——
    with st.container(border=True):
        st.markdown('<div class="ci-card-title">通话数据 Excel 上传</div>', unsafe_allow_html=True)
        st.markdown('<div class="ci-card-desc">上传包含通话 ASR 转写文本的 Excel，系统将按所选巡检项执行 AI 巡检。</div>', unsafe_allow_html=True)

        # 醒目警告：缺少 ASR 列无法巡检
        st.warning("文件必须包含 ASR 转写文本列，否则无法巡检！")

        uploaded = st.file_uploader("通话数据 Excel（.xlsx / .xls）", type=["xlsx", "xls"], key="run_upload")
        st.caption("支持 XLSX / XLS，单文件最大 200MB；将文件拖拽到下方虚线框即可上传。")

        if uploaded is not None:
            sig = (uploaded.name, uploaded.size)
            if st.session_state.get("uploaded_sig") != sig:
                try:
                    df_new = load_excel(uploaded)
                    # 校验是否存在 ASR 转写文本列
                    _has_asr = any(any(k in str(c).lower() for k in
                                       ["asr", "转译", "转写", "文本", "对话", "内容", "记录"])
                                  for c in df_new.columns)
                    if not _has_asr:
                        st.error("文件校验失败：未检测到 ASR 转写文本列（列名需包含 asr / 转写 / 文本 / 对话 / 记录 等关键词），无法巡检。请检查文件后重试。")
                        st.session_state.pop("uploaded_sig", None)
                        st.stop()
                    st.session_state["uploaded_sig"] = sig
                    st.session_state["new_df"] = df_new
                    st.session_state["new_file_name"] = uploaded.name
                    st.session_state["new_file_size"] = uploaded.size
                    st.session_state.pop("batch_id", None)
                except Exception as e:
                    st.error("Excel 读取失败：%s" % e)
                    st.session_state.pop("uploaded_sig", None)
                    st.stop()
        else:
            st.session_state.pop("uploaded_sig", None)

        df = st.session_state.get("new_df")
        if df is not None:
            _fsize = st.session_state.get("new_file_size", 0)
            _fsize_kb = _fsize / 1024 if _fsize else 0
            st.success("已上传：**%s**（约 %.1f KB）" % (st.session_state.get("new_file_name", ""), _fsize_kb))
            if st.button("移除文件", key="btn_remove_file"):
                for _k in ["new_df", "uploaded_sig", "batch_id", "new_file_name", "new_file_size"]:
                    st.session_state.pop(_k, None)
                st.rerun()

            with st.expander("字段映射", expanded=True):
                guess_id, guess_text, guess_intent = guess_columns(df)
                cols = list(df.columns)
                id_default = guess_id or (cols[0] if cols else "")
                text_default = guess_text or (cols[-1] if cols else "")
                m1, m2 = st.columns(2)
                with m1:
                    id_col = st.selectbox("通话 ID 列", cols,
                                          index=cols.index(id_default) if id_default in cols else 0, key="map_id")
                with m2:
                    text_col = st.selectbox("ASR 转写文本列", cols,
                                            index=cols.index(text_default) if text_default in cols else 0, key="map_text")
                im1, im2 = st.columns([1, 2])
                with im1:
                    intent_options = ["（无意向列）"] + cols
                    intent_sel = st.selectbox("原意向标注列（可选）", intent_options, index=0, key="map_intent")
                    intent_col = "" if intent_sel == "（无意向列）" else intent_sel
                with im2:
                    extra_cols = st.multiselect("附加展示列（可选）", cols, key="map_extra")
                scripts = core.list_scripts()
                s1, s2 = st.columns([1, 2])
                with s1:
                    script_name = st.selectbox("话术脚本", ["（不使用话术）"] + scripts, key="map_script")
                with s2:
                    tpls = cfg.get("requirement_templates") or {}
                    tpl_choice = st.selectbox("要求模板（含巡检要求+意向规则）", ["（不使用模板）"] + list(tpls.keys()), key="map_reqtpl")
                    if tpl_choice != "（不使用模板）":
                        tpl_val = tpls[tpl_choice]
                        if isinstance(tpl_val, dict):
                            st.session_state["req_text"] = tpl_val.get("requirement", "")
                            st.session_state["intent_rules_text"] = tpl_val.get("intent_rules", "")
                        else:
                            st.session_state["req_text"] = tpl_val
                            st.session_state["intent_rules_text"] = ""
                requirement = st.text_area("巡检要求（自然语言描述要初筛的问题）", height=100, key="req_text")
                intent_rules = st.text_area("意向规则（可选）", height=100, key="intent_rules_text")
                # 同步到 session_state，供底部「开始执行巡检」使用
                st.session_state["_map_id"] = id_col
                st.session_state["_map_text"] = text_col
                st.session_state["_map_intent"] = intent_col
                st.session_state["_map_extra"] = extra_cols
                st.session_state["_map_script"] = script_name
                st.session_state["_req"] = requirement
                st.session_state["_intent_rules"] = intent_rules

        # 下载示例 Excel 模板（放大样式，提升权重）
        st.download_button(
            "下载示例 Excel 模板",
            data=sample_template_bytes(),
            file_name="通话巡检示例模板.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True, key="dl_sample")

    # —— 底部按钮组：重置 + 开始执行巡检 ——
    _br1, _br2 = st.columns([1, 2])
    with _br1:
        if st.button("重置", use_container_width=True, key="btn_reset"):
            for _k in ["new_df", "uploaded_sig", "batch_id", "req_text", "intent_rules_text",
                       "selected_issues", "tpl_name", "_issue_tpl_prev", "issue_tpl_choice",
                       "_sel_prev", "custom_issue_input", "new_file_name", "new_file_size",
                       "_map_id", "_map_text", "_map_intent", "_map_extra", "_map_script",
                       "_map_reqtpl", "_req", "_intent_rules"]:
                st.session_state.pop(_k, None)
            st.rerun()
    with _br2:
        start = st.button("开始执行巡检", type="primary", use_container_width=True, key="btn_start")

    # 提交前校验 + 执行
    if start:
        _sel = st.session_state.get("selected_issues", [])
        if not _sel:
            st.warning("请先选择至少一个巡检项，再执行巡检。")
        elif st.session_state.get("new_df") is None:
            st.warning("请先上传通话数据 Excel 文件，再执行巡检。")
        else:
            _df = st.session_state["new_df"]
            _id = st.session_state.get("_map_id", "")
            _tx = st.session_state.get("_map_text", "")
            _inc = st.session_state.get("_map_intent", "")
            _ex = st.session_state.get("_map_extra", [])
            _sc = st.session_state.get("_map_script", "（不使用话术）")
            _rq = st.session_state.get("_req", "")
            _ir = st.session_state.get("_intent_rules", "")
            if not _tx:
                st.warning("请先在「字段映射」中指定 ASR 转写文本列。")
            else:
                batch = core.create_batch(
                    _df, _id, _tx, _ex, str(_rq).strip(),
                    "" if _sc == "（不使用话术）" else _sc,
                    st.session_state.get("new_file_name", ""),
                    intent_col=_inc, intent_rules=str(_ir).strip(),
                    enabled_issue_types=_sel)
                st.session_state["batch_id"] = batch["batch_id"]
                st.session_state.pop("new_df", None)
                st.success("已创建巡检任务，任务 ID：**%s**（共 %d 条通话）" % (batch["batch_id"], len(batch["calls"])))
                if core.has_api_key(cfg):
                    bar = st.progress(0.0, text="准备中…")
                    def _on_progress(done_n, total_n, cid, ok):
                        bar.progress(done_n / max(total_n, 1),
                                     text="已完成 %d/%d　最近：%s（%s）" % (done_n, total_n, cid, "成功" if ok else "失败"))
                    core.run_batch(batch["batch_id"], cfg, _on_progress)
                    st.success("巡检完成，可在「历史记录」查看结果。")
                else:
                    # 离线模式：给出导出按钮，可直接下载待分析批次 JSON
                    st.info("未配置 API Key：可在「设置」页配置后重新打开本任务执行；或导出批次用外部工具分析后导回。")
                    try:
                        _export_batch = core.load_batch(batch["batch_id"])
                        _export_data = core.build_offline_export(_export_batch)
                        st.download_button(
                            "导出待分析批次 JSON",
                            data=json.dumps(_export_data, ensure_ascii=False, indent=2).encode("utf-8"),
                            file_name="待分析批次_%s.json" % batch["batch_id"],
                            mime="application/json",
                            key="btn_export_offline")
                    except Exception as _e:
                        st.caption("导出准备失败：%s" % _e)
                _h1, _h2 = st.columns([1, 2])
                with _h1:
                    if st.button("查看历史记录", key="btn_goto_hist"):
                        st.session_state["_active_tab"] = "历史记录"
                        st.rerun()

    # 当前任务常驻提示（跨 rerun 保留），与上方成功提示合并显示避免重复留白
    _bid = st.session_state.get("batch_id")
    if _bid:
        st.info("当前巡检任务：**%s**　·　前往「历史记录」标签查看完整结果与问题清单。" % _bid)
        with st.expander("导入已分析好的巡检结果（JSON）", expanded=False):
            st.caption("把在外部（如 WorkBuddy）分析好的结果文件上传回来，系统会按通话 ID 自动合并到当前批次。")
            _imp = st.file_uploader("选择分析结果 JSON", type=["json"], key="run_import_%s" % _bid)
            if _imp is not None:
                try:
                    _result_data = json.loads(_imp.read().decode("utf-8"))
                    if _result_data.get("batch_id") and _result_data.get("batch_id") != _bid:
                        st.warning("结果文件的 batch_id（%s）与当前批次（%s）不一致，仍会按通话 ID 尝试匹配导入。"
                                   % (_result_data.get("batch_id"), _bid))
                    _merged, _missed = core.merge_offline_results(_bid, _result_data)
                    st.success("导入完成：成功合并 %d 条，未匹配 %d 条。" % (_merged, _missed))
                    st.rerun()
                except Exception as _e:
                    st.error("导入失败：%s" % _e)


# ============ 话术管理 ============
elif _selected == "话术管理":
    st.markdown(
        '<div class="ci-eyebrow">管理 · 话术管理'
        '<span class="ci-help" data-tooltip="新建或导入话术脚本，供「通话巡检」页勾选使用；被删除的话术会进入「回收站」。">?</span></div>',
        unsafe_allow_html=True)

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">新建话术</div>', unsafe_allow_html=True)
            sname = st.text_input("话术名称（如：白酒-首次触达-v2）", key="script_name")
            src = st.radio("来源", ["上传 Excel / TXT", "直接粘贴文本"], key="script_src")
            script_text_new = ""
            if src == "上传 Excel / TXT":
                f = st.file_uploader("话术文件", type=["xlsx", "xls", "txt", "md", "csv"],
                                     key="script_file")
                if f is not None:
                    try:
                        script_text_new = core.excel_to_text(f)
                        with st.expander("解析结果预览"):
                            st.text(script_text_new[:2000])
                    except Exception as e:
                        st.error("解析失败：%s" % e)
            else:
                script_text_new = st.text_area("话术内容", height=260, key="script_paste")
            if st.button("保存话术", type="primary", use_container_width=True):
                if not sname.strip():
                    st.error("请填写话术名称。")
                elif not script_text_new.strip():
                    st.error("话术内容为空。")
                else:
                    saved_name = core.save_script(sname, script_text_new)
                    st.success("已保存话术：%s" % saved_name)
                    st.rerun()
    with right:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">已有话术</div>', unsafe_allow_html=True)
            existing = core.list_scripts()
            if not existing:
                st.info("还没有话术，先在左侧新建一个吧。")
            else:
                _to_del_script = None
                for _i, _sname in enumerate(existing):
                    c_name, c_del = st.columns([10, 1])
                    with c_name:
                        with st.expander(_sname):
                            _content = core.load_script(_sname)
                            st.caption("共 %d 字" % len(_content))
                            st.text(_content[:3000] + ("\n…（已截断）" if len(_content) > 3000 else ""))
                    with c_del:
                        st.markdown('<div class="ci-action-col">', unsafe_allow_html=True)
                        if st.button("×", key=f"script_del_{_i}", help="删除话术：%s" % _sname):
                            _to_del_script = _sname
                        st.markdown('</div>', unsafe_allow_html=True)
                if _to_del_script:
                    core.trash_script(_to_del_script)
                    st.rerun()

# ============ 巡检规则模板 ============
elif _selected == "巡检规则模板":
    st.markdown(
        '<div class="ci-eyebrow">管理 · 巡检规则模板'
        '<span class="ci-help" data-tooltip="创建并管理可复用的巡检规则模板，包含巡检项、巡检要求与意向规则。\n'
        '在这里预先配置常用的巡检规则：选择巡检项（含自定义「其他」项）、填写巡检要求与意向规则，保存后即可在「通话巡检」页一键调用。">?</span></div>',
        unsafe_allow_html=True)

    _tpls = cfg.setdefault("issue_templates", {})
    _tpl_names = list(_tpls.keys())
    _tpl_pick = st.selectbox("选择模板", ["（新建模板）"] + _tpl_names, key="tpl_pick")
    _tpl_prev = st.session_state.get("_tpl_pick_prev", "（新建模板）")
    if _tpl_pick != _tpl_prev:
        st.session_state["_tpl_pick_prev"] = _tpl_pick
        if _tpl_pick == "（新建模板）":
            st.session_state["tpl_name_input"] = ""
            st.session_state["tpl_issues"] = list(core.STANDARD_ISSUE_TYPES)
            st.session_state["tpl_req"] = ""
            st.session_state["tpl_intent"] = ""
        else:
            _t = _tpls[_tpl_pick]
            st.session_state["tpl_name_input"] = _tpl_pick
            st.session_state["tpl_issues"] = [x for x in (_t.get("issue_types") or [])
                                              if x in core.allowed_issue_types(cfg)] or list(core.STANDARD_ISSUE_TYPES)
            st.session_state["tpl_req"] = _t.get("requirement", "")
            st.session_state["tpl_intent"] = _t.get("intent_rules", "")
        st.rerun()

    left, right = st.columns(2)
    with left:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">模板内容</div>', unsafe_allow_html=True)
            st.text_input("模板名称", key="tpl_name_input")
            st.multiselect(
                "巡检项",
                core.allowed_issue_types(cfg),
                key="tpl_issues")
            # 自定义「其他」项
            _tpl_sel = st.session_state.get("tpl_issues", [])
            if "其他" in _tpl_sel:
                st.markdown(
                    "<div style='border:1px solid var(--hairline-strong);border-radius:12px;padding:12px 16px;margin:8px 0;'>"
                    "<div style='font-size:0.85rem;color:var(--muted);margin-bottom:8px;'>"
                    "「其他」支持自定义巡检项，多个用逗号或回车分隔。添加后会成为常驻选项。"
                    "</div>", unsafe_allow_html=True)
                c1, c2 = st.columns([3, 1])
                with c1:
                    _tpl_custom_input = st.text_input("输入其他巡检项", key="tpl_custom_issue_input",
                                                      placeholder="例如：用户插队、用户辱骂")
                with c2:
                    st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                    if st.button("添加", key="tpl_btn_add_custom_issue", use_container_width=True):
                        _raw = str(_tpl_custom_input or "").strip()
                        if _raw:
                            _new_items = [x.strip() for x in re.split(r"[,，、;；/\n]", _raw) if x.strip()]
                            _custom = cfg.get("custom_issue_types") or []
                            _added = []
                            for _it in _new_items:
                                if _it not in _custom and _it not in core.STANDARD_ISSUE_TYPES:
                                    _custom.append(_it)
                                    _added.append(_it)
                            if _added:
                                cfg["custom_issue_types"] = _custom
                                core.save_config(cfg)
                                _cur = st.session_state.get("tpl_issues", [])
                                _cur = list(dict.fromkeys(_cur + _added))
                                st.session_state["tpl_issues"] = _cur
                                st.session_state.pop("tpl_custom_issue_input", None)
                                st.success("已添加：%s" % "、".join(_added))
                                st.rerun()
                            else:
                                st.warning("输入的项已存在或为空。")
                        else:
                            st.warning("请先输入要添加的巡检项。")
                st.markdown("</div>", unsafe_allow_html=True)

            st.text_area("巡检要求", height=120, key="tpl_req")
            st.text_area("意向规则", height=120, key="tpl_intent")

    with right:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">操作</div>', unsafe_allow_html=True)
            if st.button("保存模板", type="primary", use_container_width=True):
                _name = st.session_state.get("tpl_name_input", "").strip()
                if not _name or _name == "（新建模板）":
                    st.error("请填写模板名称。")
                else:
                    _old_name = None if _tpl_pick == "（新建模板）" else _tpl_pick
                    if _old_name and _old_name != _name and _old_name in _tpls:
                        del _tpls[_old_name]
                    _tpls[_name] = {
                        "issue_types": st.session_state.get("tpl_issues", list(core.STANDARD_ISSUE_TYPES)),
                        "requirement": st.session_state.get("tpl_req", ""),
                        "intent_rules": st.session_state.get("tpl_intent", "")
                    }
                    core.save_config(cfg)
                    st.success("已保存模板：%s" % _name)
                    if _old_name != _name:
                        st.session_state.pop("tpl_pick", None)
                        st.session_state.pop("_tpl_pick_prev", None)
                    st.rerun()

            if _tpl_pick != "（新建模板）":
                if st.button("删除模板", use_container_width=True):
                    if _tpl_pick in _tpls:
                        del _tpls[_tpl_pick]
                        core.save_config(cfg)
                    st.session_state.pop("tpl_pick", None)
                    st.session_state.pop("_tpl_pick_prev", None)
                    st.session_state.pop("tpl_name_input", None)
                    st.session_state.pop("tpl_issues", None)
                    st.session_state.pop("tpl_req", None)
                    st.session_state.pop("tpl_intent", None)
                    st.rerun()

            st.divider()
            st.caption("已有模板（%d 个）" % len(_tpls))
            if _tpls:
                _to_delete = None
                for _i, _n in enumerate(_tpls):
                    _t = _tpls[_n]
                    _cnt = len(_t.get("issue_types") or [])
                    c_info, c_del = st.columns([10, 1])
                    with c_info:
                        st.markdown("- **%s**：%d 项 · %s" % (
                            _n, _cnt,
                            ("已填要求" if (_t.get("requirement") or "").strip() else "无要求")))
                    with c_del:
                        st.markdown('<div class="ci-action-col">', unsafe_allow_html=True)
                        if st.button("×", key=f"tpl_del_{_i}", help="删除模板：%s" % _n):
                            _to_delete = _n
                        st.markdown('</div>', unsafe_allow_html=True)
                if _to_delete:
                    del _tpls[_to_delete]
                    core.save_config(cfg)
                    if st.session_state.get("tpl_pick") == _to_delete:
                        st.session_state.pop("tpl_pick", None)
                        st.session_state.pop("_tpl_pick_prev", None)
                        st.session_state.pop("tpl_name_input", None)
                        st.session_state.pop("tpl_issues", None)
                        st.session_state.pop("tpl_req", None)
                        st.session_state.pop("tpl_intent", None)
                    st.rerun()
            else:
                st.info("暂无模板，在左侧创建第一个。")

# ============ 历史记录 ============
elif _selected == "历史记录":
    st.markdown(
        '<div class="ci-eyebrow">管理 · 历史记录'
        '<span class="ci-help" data-tooltip="查看已执行的巡检批次，复核问题通话、导出结果，或导入外部已分析好的结果文件。">?</span></div>',
        unsafe_allow_html=True)

    summaries = core.list_batches()
    if not summaries:
        st.info("暂无历史批次。")
    else:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">批次选择</div>', unsafe_allow_html=True)
            label_pick = st.selectbox("选择历史批次", [s["label"] for s in summaries])
            picked = next(s for s in summaries if s["label"] == label_pick)
            if st.button("打开此批次（载入到巡检页）", use_container_width=True):
                st.session_state["batch_id"] = picked["batch_id"]
                st.rerun()

        try:
            batch = core.load_batch(picked["batch_id"])
            render_batch(batch, prefix="hist",
                          enabled_issue_types=batch.get("enabled_issue_types"))
            if st.button("删除此批次（移入回收区）", key="hist_del"):
                core.trash_batch(picked["batch_id"])
                if st.session_state.get("batch_id") == picked["batch_id"]:
                    st.session_state.pop("batch_id", None)
                st.rerun()

            # ---- 导入外部分析结果（离线模式：导出批次 → 外部分析 → 导回） ----
            with st.expander("导入已分析好的巡检结果（JSON）", expanded=False):
                st.caption("把在外部（如 WorkBuddy）分析好的结果文件上传回来，系统会按通话 ID 自动合并到当前批次。")
                _imp = st.file_uploader("选择分析结果 JSON", type=["json"],
                                        key="hist_import_%s" % picked["batch_id"])
                if _imp is not None:
                    try:
                        _result_data = json.loads(_imp.read().decode("utf-8"))
                        if _result_data.get("batch_id") and _result_data.get("batch_id") != picked["batch_id"]:
                            st.warning("结果文件的 batch_id（%s）与当前批次（%s）不一致，仍会按通话 ID 尝试匹配导入。"
                                       % (_result_data.get("batch_id"), picked["batch_id"]))
                        _merged, _missed = core.merge_offline_results(picked["batch_id"], _result_data)
                        st.success("导入完成：成功合并 %d 条，未匹配 %d 条。" % (_merged, _missed))
                        st.rerun()
                    except Exception as _e:
                        st.error("导入失败：%s" % _e)
        except Exception as e:
            st.error("批次读取失败：%s" % e)

# ============ 回收站 ============
elif _selected == "回收站":
    st.markdown(
        '<div class="ci-eyebrow">管理 · 回收站'
        '<span class="ci-help" data-tooltip="被删除的话术与批次会先放到这里，支持恢复或永久删除。">?</span></div>',
        unsafe_allow_html=True)
    _trash_items = core.list_trash()
    if not _trash_items:
        st.info("回收站是空的。")
    else:
        with st.container(border=True):
            st.markdown('<div class="ci-card-title">已删除项目</div>', unsafe_allow_html=True)
            _restore_file = None
            _delete_file = None
            for _it in _trash_items:
                _ts = _it["deleted_at"]
                try:
                    _ts_fmt = datetime.strptime(_ts, "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
                except Exception:
                    _ts_fmt = _ts
                c1, c2, c3, c4 = st.columns([2, 3, 1, 1])
                with c1:
                    st.caption(_it["kind"])
                    st.markdown("**%s**" % _it["original_name"])
                with c2:
                    st.caption("删除时间")
                    st.markdown(_ts_fmt)
                with c3:
                    st.markdown('<div class="ci-action-col">', unsafe_allow_html=True)
                    if st.button("恢复", key="trash_restore_%s" % _it["filename"],
                                 use_container_width=True):
                        _restore_file = _it["filename"]
                    st.markdown('</div>', unsafe_allow_html=True)
                with c4:
                    st.markdown('<div class="ci-action-col">', unsafe_allow_html=True)
                    if st.button("×", key="trash_del_%s" % _it["filename"],
                                 help="永久删除", use_container_width=True):
                        _delete_file = _it["filename"]
                    st.markdown('</div>', unsafe_allow_html=True)
            if _restore_file:
                if core.restore_trash_item(_restore_file):
                    st.success("已恢复：%s" % _restore_file)
                else:
                    st.error("恢复失败")
                st.rerun()
            if _delete_file:
                if core.delete_trash_item(_delete_file):
                    st.success("已永久删除")
                else:
                    st.error("删除失败")
                st.rerun()
            st.divider()
            if st.button("清空回收站", type="secondary"):
                core.clear_trash()
                st.success("回收站已清空")
                st.rerun()

# ============ 设置 ============
elif _selected == "设置":
    st.markdown(
        '<div class="ci-eyebrow">管理 · 设置'
        '<span class="ci-help" data-tooltip="配置 AI 模型服务商、Base URL、模型名称与 API Key；配置与数据均保存在本机 ~/.call_inspector/ 目录。">?</span></div>',
        unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown('<div class="ci-card-title">模型接口配置</div>', unsafe_allow_html=True)
        st.caption("OpenAI 兼容格式")
        provider_names = list(core.PROVIDERS.keys())
        cur_provider = cfg.get("provider")
        p_idx = provider_names.index(cur_provider) if cur_provider in provider_names else 0
        provider = st.selectbox("模型服务商", provider_names, index=p_idx)

        default_base, default_model = core.PROVIDERS[provider]
        base_url = st.text_input("API Base URL",
                                 value=cfg.get("base_url") or default_base,
                                 placeholder="https://dashscope.aliyuncs.com/compatible-mode/v1")
        model = st.text_input("模型名称", value=cfg.get("model") or default_model,
                              placeholder="qwen-plus / deepseek-chat / gpt-4o-mini")
        saved_key = core.get_api_key(cfg)
        api_key = st.text_input("API Key", type="password", value="",
                                placeholder="（已保存，留空则不修改）" if saved_key else "输入后点击保存",
                                help="API Key 以混淆形式保存在本机 ~/.call_inspector/config.json，不会上传")
        concurrency = st.slider("并发分析数（越大越快，注意接口限流）", 1, 10,
                                int(cfg.get("concurrency", 5)))

        s1, s2 = st.columns(2)
        with s1:
            if st.button("保存配置", type="primary", use_container_width=True):
                cfg["provider"] = provider
                cfg["base_url"] = base_url.strip()
                cfg["model"] = model.strip()
                cfg["concurrency"] = concurrency
                if api_key.strip():
                    cfg["api_key_b64"] = core.obfuscate(api_key.strip())
                core.save_config(cfg)
                st.success("配置已保存。")
                time.sleep(0.6)
                st.rerun()
        with s2:
            if st.button("测试连接", use_container_width=True):
                use_key = api_key.strip() or saved_key
                if not use_key:
                    st.error("请先填写并保存 API Key。")
                else:
                    with st.spinner("测试中…"):
                        ok, msg = core.test_connection(base_url.strip(), model.strip(), use_key)
                    (st.success if ok else st.error)(msg)

    st.caption("配置与数据均保存在本机 ~/.call_inspector/ 目录下；删除的话术/批次会移入 ~/.call_inspector/trash/。")
