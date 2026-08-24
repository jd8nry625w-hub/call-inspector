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
st.divider()

cfg = core.load_config()

# ============ 巡检页 ============
if _selected == "通话巡检":
    st.markdown(
        '<div class="ci-eyebrow">工作流 · 通话巡检'
        '<span class="ci-help" data-tooltip="上传通话数据，按勾选的巡检项自动巡检，定位问题并给出调整建议。\n'
        '完整流程：1) 上传含 ASR 转写列的 Excel；\n'
        '2) 确认列映射，勾选巡检项、填写巡检要求与意向规则；\n'
        '3) 点击「开始 AI 巡检」创建批次；4) 复核问题通话并导出总结。">?</span></div>',
        unsafe_allow_html=True)

    # ---- 选择巡检规则模板（必须放在多选框/文本框之前，否则改 session_state 会触发 widget 绑定冲突）----
    _itpls = cfg.get("issue_templates") or {}
    _itpl_choice = st.selectbox("选择已保存的巡检规则模板",
                                ["（不使用）"] + list(_itpls.keys()), key="issue_tpl_choice")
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

    # ---- 巡检项（多选标签，含用户自定义项） ----
    st.markdown(
        '<div class="ci-eyebrow"><strong>巡检项</strong>'
        '<span class="ci-eyebrow-note">以下为可选巡检项，勾选即纳入本次巡检；ASR 识别不准仅作备注，不计为问题。</span></div>',
        unsafe_allow_html=True)
    _all_issue_types = core.allowed_issue_types(cfg)
    st.multiselect(
        "巡检项（可多选，取消勾选即从本次巡检中剔除）",
        _all_issue_types,
        default=st.session_state.get("selected_issues", list(core.STANDARD_ISSUE_TYPES)),
        key="selected_issues")

    # ---- 自定义「其他」巡检项 ----
    _selected_now = st.session_state.get("selected_issues", [])
    if "其他" in _selected_now:
        st.markdown(
            "<div style='border:1px solid var(--hairline-strong);border-radius:12px;padding:12px 16px;margin:8px 0;'>"
            "<div style='font-size:0.85rem;color:var(--muted);margin-bottom:8px;'>"
            "「其他」支持自定义巡检项，多个用逗号或回车分隔。添加后会成为常驻选项。"
            "</div>", unsafe_allow_html=True)
        c1, c2 = st.columns([3, 1])
        with c1:
            _custom_input = st.text_input("输入其他巡检项", key="custom_issue_input",
                                          placeholder="例如：用户插队、用户辱骂")
        with c2:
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
                        st.session_state.pop("custom_issue_input", None)
                        st.success("已添加：%s" % "、".join(_added))
                        st.rerun()
                    else:
                        st.warning("输入的项已存在或为空。")
                else:
                    st.warning("请先输入要添加的巡检项。")
        st.markdown("</div>", unsafe_allow_html=True)

    _up_col, _tpl_col = st.columns([3, 1])
    with _up_col:
        uploaded = st.file_uploader("通话数据 Excel（.xlsx / .xls）", type=["xlsx", "xls"],
                                    key="run_upload")
    with _tpl_col:
        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
        st.download_button(
            "下载示例 Excel 模板",
            data=sample_template_bytes(),
            file_name="通话巡检示例模板.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True)
    st.caption("支持 XLSX / XLS，单文件最大 200MB；文件须包含 ASR 转写文本列，否则无法巡检。")
    if uploaded is not None:
        sig = (uploaded.name, uploaded.size)
        if st.session_state.get("uploaded_sig") != sig:
            try:
                df_new = load_excel(uploaded)
                st.session_state["uploaded_sig"] = sig
                st.session_state["new_df"] = df_new
                st.session_state["new_file_name"] = uploaded.name
                st.session_state.pop("batch_id", None)
            except Exception as e:
                st.error("Excel 读取失败：%s" % e)
                st.stop()
    else:
        st.session_state.pop("uploaded_sig", None)

    df = st.session_state.get("new_df")
    if df is not None:
        with st.expander("数据预览（前 5 行，共 %d 行）" % len(df), expanded=True):
            st.dataframe(df.head(5), use_container_width=True, hide_index=True)

        guess_id, guess_text, guess_intent = guess_columns(df)
        saved_id = cfg.get("id_column") or ""
        saved_text = cfg.get("text_column") or ""
        saved_intent = cfg.get("intent_column") or ""
        cols = list(df.columns)
        id_default = saved_id if saved_id in cols else (guess_id or (cols[0] if cols else ""))
        text_default = saved_text if saved_text in cols else (guess_text or (cols[-1] if cols else ""))

        m1, m2 = st.columns(2)
        with m1:
            id_col = st.selectbox("通话 ID 列", cols,
                                  index=cols.index(id_default) if id_default in cols else 0,
                                  help="用于唯一标识每通通话，导出问题清单时给出")
        with m2:
            text_col = st.selectbox("ASR 转写文本列", cols,
                                    index=cols.index(text_default) if text_default in cols else 0,
                                    help="包含整通通话 ASR 转写内容的列")
        im1, im2 = st.columns([1, 2])
        with im1:
            intent_options = ["（无意向列）"] + cols
            intent_default = saved_intent if saved_intent in cols else guess_intent
            intent_sel = st.selectbox(
                "原意向标注列（可选）", intent_options,
                index=intent_options.index(intent_default) if intent_default in intent_options else 0,
                help="数据里若已有系统标注的意向等级（A/B/C/D 或 高/中/低），选上后会自动与模型判定比对，不一致自动标记「意向误判嫌疑」")
        intent_col = "" if intent_sel == "（无意向列）" else intent_sel
        with im2:
            extra_cols = st.multiselect("附加展示列（可选，会随问题清单一起展示/导出）", cols,
                                        default=[c for c in (cfg.get("extra_columns") or []) if c in cols])

        scripts = core.list_scripts()
        s1, s2 = st.columns([1, 2])
        with s1:
            script_name = st.selectbox("话术脚本", ["（不使用话术）"] + scripts)
        with s2:
            tpls = cfg.get("requirement_templates") or {}
            tpl_names = list(tpls.keys())
            tpl_choice = st.selectbox("要求模板（含巡检要求+意向规则）", ["（不使用模板）"] + tpl_names)
            if tpl_choice != "（不使用模板）":
                tpl_val = tpls[tpl_choice]
                if isinstance(tpl_val, dict):
                    st.session_state["req_text"] = tpl_val.get("requirement", "")
                    st.session_state["intent_rules_text"] = tpl_val.get("intent_rules", "")
                else:
                    st.session_state["req_text"] = tpl_val
                    st.session_state["intent_rules_text"] = ""

        requirement = st.text_area(
            "巡检要求（用自然语言描述你要初筛的问题，例如：客户明确拒绝后机器人仍继续推销；机器人未介绍产品价格；出现辱骂/投诉未安抚等）",
            height=100, key="req_text")
        intent_rules = st.text_area(
            "意向规则（可选。例如：A=高意向：主动询问价格/办理方式、明确表达兴趣；B=中意向：愿意继续听但未明确表态；C=低意向：敷衍回应；D=拒绝。注意：\"嗯/哦/知道了\"这类敷衍回应不算 A）",
            height=100, key="intent_rules_text")

        # ---- 动作行 ----
        a1, a2, a3 = st.columns([1, 1, 1])
        with a1:
            start = st.button("开始 AI 巡检", type="primary",
                              disabled=not core.has_api_key(cfg),
                              help=None if core.has_api_key(cfg) else "未配置 API Key，请先到「设置」页配置，或使用离线模式")
        with a2:
            show_preview = st.button("预览已选规则")
        with a3:
            if st.button("重置", help="清空已选文件、巡检项与要求，重新开始"):
                for _k in ["new_df", "uploaded_sig", "batch_id", "req_text",
                           "intent_rules_text", "selected_issues", "tpl_name",
                           "_issue_tpl_prev", "issue_tpl_choice"]:
                    st.session_state.pop(_k, None)
                st.rerun()

        if show_preview:
            _sel = st.session_state.get("selected_issues", core.STANDARD_ISSUE_TYPES)
            st.info("本次巡检将启用以下巡检项（%d 项）：%s" % (
                len(_sel), "、".join(_sel) or "（未选择，将使用全部标准项）"))
            if str(requirement).strip():
                st.caption("巡检要求：" + str(requirement).strip()[:300])
            if str(intent_rules).strip():
                st.caption("意向规则：" + str(intent_rules).strip()[:300])

        # ---- 保存要求模板（完整巡检规则模板请去「巡检规则模板」页管理）----
        s1, s2 = st.columns([1, 2])
        with s1:
            if st.button("保存当前要求为模板"):
                _nm = st.session_state.get("tpl_name", "").strip()
                if not _nm:
                    _nm = ((str(requirement).strip() or "规则")[:18].replace("\n", " "))
                cfg.setdefault("requirement_templates", {})
                cfg["requirement_templates"][_nm] = {
                    "requirement": str(requirement).strip(),
                    "intent_rules": str(intent_rules).strip()}
                core.save_config(cfg)
                st.success("已保存要求模板：%s" % _nm)
        with s2:
            st.text_input("模板名称（留空则自动截取前 18 字）", key="tpl_name")

        if not core.has_api_key(cfg):
            st.warning("尚未配置 API Key：可先在「设置」页配置实现全自动分析；"
                       "也可以点下方「仅创建批次（离线模式）」，把导出的批次文件交给外部分析（如 WorkBuddy）后再导回。")
            start_anyway = st.button("仅创建批次（离线模式）")
        else:
            start_anyway = False

        if start or start_anyway:
            if not str(requirement).strip() and not str(intent_rules).strip():
                st.error("巡检要求和意向规则至少填写一项。")
                st.stop()
            cfg["id_column"], cfg["text_column"], cfg["extra_columns"] = id_col, text_col, extra_cols
            cfg["intent_column"] = intent_col
            core.save_config(cfg)
            batch = core.create_batch(
                df, id_col, text_col, extra_cols,
                str(requirement).strip(),
                "" if script_name == "（不使用话术）" else script_name,
                st.session_state.get("new_file_name", ""),
                intent_col=intent_col, intent_rules=str(intent_rules).strip(),
                enabled_issue_types=st.session_state.get("selected_issues", core.STANDARD_ISSUE_TYPES))
            st.session_state["batch_id"] = batch["batch_id"]
            st.session_state.pop("new_df", None)
            if start:
                st.rerun()
            else:
                st.success("批次已创建（%s），共 %d 条通话。请使用下方离线模式导出分析。"
                           % (batch["batch_id"], len(batch["calls"])))

    # ---- 当前批次 ----
    batch_id = st.session_state.get("batch_id")
    if batch_id:
        try:
            batch = core.load_batch(batch_id)
        except Exception:
            st.session_state.pop("batch_id", None)
            st.stop()
        st.divider()
        st.markdown('<div class="ci-eyebrow">结果明细</div>', unsafe_allow_html=True)
        st.subheader("巡检结果：%s" % batch_id)
        stats = core.batch_stats(batch)

        if core.has_api_key(cfg) and (stats["pending"] or stats["errors"]):
            if st.button("%s" % ("开始分析（%d 条）" % (len(stats["pending"]) + len(stats["errors"]))
                                    if stats["done"] == 0 else
                                    "继续巡检（剩余 %d 条）" % (len(stats["pending"]) + len(stats["errors"])))):
                bar = st.progress(0.0, text="准备中…")

                def on_progress(done_n, total_n, cid, ok):
                    bar.progress(done_n / max(total_n, 1),
                                 text="已完成 %d/%d　最近：%s（%s）" % (done_n, total_n, cid, "成功" if ok else "失败"))

                core.run_batch(batch_id, cfg, on_progress)
                st.rerun()

        render_batch(batch, prefix="run",
                      enabled_issue_types=batch.get("enabled_issue_types"))

        with st.expander("离线模式（无 API Key 时，导出批次交给外部分析，再导回结果）"):
            b = core.load_batch(batch_id)
            if core.batch_stats(b)["pending"] or core.batch_stats(b)["errors"]:
                export = core.build_offline_export(b)
                st.download_button(
                    "导出待分析批次 JSON（%d 条）" % len(export["calls"]),
                    data=json.dumps(export, ensure_ascii=False, indent=2).encode("utf-8"),
                    file_name="待分析批次_%s.json" % batch_id,
                    mime="application/json")
                st.caption("把这个文件交给外部分析（如 WorkBuddy），说「帮我分析这个巡检批次」，拿到结果文件后在下方导入。")
            imp = st.file_uploader("导入分析结果 JSON", type=["json"],
                                   key="imp_%s" % batch_id)
            if imp is not None:
                try:
                    result_data = json.loads(imp.read().decode("utf-8"))
                    if result_data.get("batch_id") != batch_id:
                        st.warning("结果文件的 batch_id（%s）与当前批次不一致，仍尝试按通话ID匹配导入。"
                                   % result_data.get("batch_id"))
                    merged, missed = core.merge_offline_results(batch_id, result_data)
                    st.success("导入完成：成功 %d 条，未匹配 %d 条。" % (merged, missed))
                    st.rerun()
                except Exception as e:
                    st.error("导入失败：%s" % e)
    else:
        summaries = core.list_batches()
        if summaries:
            st.divider()
            _last = summaries[0]
            if _last["errors"] > 0:
                _status, _dot = "异常", "err"
            elif _last["done"] == _last["total"]:
                _status, _dot = "完成", "ok"
            else:
                _status, _dot = "进行中", "warn"
            _export_id = _last.get("source_file") or _last["batch_id"]
            _card = (
                '<div class="ci-recbatch">'
                '<div class="ci-recbatch-head">'
                '<span class="ci-recbatch-dot %s"></span>'
                '<span class="ci-recbatch-time">%s</span>'
                '<span class="ci-recbatch-status %s">%s</span>'
                '</div>'
                '<div class="ci-recbatch-meta">共 %d 条 · 问题 %d 条 · 导出ID '
                '<span class="ci-recbatch-id">%s</span></div>'
                '</div>') % (_dot, _last["created_at"][:16], _dot, _status,
                             _last["total"], _last["issues"], str(_export_id)[:24])
            st.markdown(_card, unsafe_allow_html=True)
            _rc1, _rc2 = st.columns(2)
            with _rc1:
                if st.button("打开此批次", key="rec_open"):
                    st.session_state["batch_id"] = _last["batch_id"]
                    st.rerun()
            with _rc2:
                if st.button("在历史记录查看", key="rec_hist"):
                    st.session_state["_active_tab"] = "历史记录"
                    st.rerun()

# ============ 话术管理 ============
elif _selected == "话术管理":
    left, right = st.columns(2)
    with left:
        st.subheader("新建话术")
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
        if st.button("保存话术", type="primary"):
            if not sname.strip():
                st.error("请填写话术名称。")
            elif not script_text_new.strip():
                st.error("话术内容为空。")
            else:
                saved_name = core.save_script(sname, script_text_new)
                st.success("已保存话术：%s" % saved_name)
                st.rerun()
    with right:
        st.subheader("已有话术")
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
                    st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
                    if st.button("×", key=f"script_del_{_i}", help="删除话术：%s" % _sname):
                        _to_del_script = _sname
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

    left, right = st.columns([1, 1])
    with left:
        st.subheader("模板内容")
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
        st.subheader("操作")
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
                    if st.button("×", key=f"tpl_del_{_i}", help="删除模板：%s" % _n):
                        _to_delete = _n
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
    summaries = core.list_batches()
    if not summaries:
        st.info("暂无历史批次。")
    else:
        label_pick = st.selectbox("选择历史批次", [s["label"] for s in summaries])
        picked = next(s for s in summaries if s["label"] == label_pick)
        if st.button("打开此批次（载入到巡检页）"):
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
                st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
                if st.button("恢复", key="trash_restore_%s" % _it["filename"],
                             use_container_width=True):
                    _restore_file = _it["filename"]
            with c4:
                st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)
                if st.button("×", key="trash_del_%s" % _it["filename"],
                             help="永久删除", use_container_width=True):
                    _delete_file = _it["filename"]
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
    st.subheader("模型接口配置（OpenAI 兼容格式）")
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
        if st.button("保存配置", type="primary"):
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
        if st.button("测试连接"):
            use_key = api_key.strip() or saved_key
            if not use_key:
                st.error("请先填写并保存 API Key。")
            else:
                with st.spinner("测试中…"):
                    ok, msg = core.test_connection(base_url.strip(), model.strip(), use_key)
                (st.success if ok else st.error)(msg)

    st.caption("配置与数据均保存在本机 ~/.call_inspector/ 目录下；删除的话术/批次会移入 ~/.call_inspector/trash/。")
