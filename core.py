# -*- coding: utf-8 -*-
"""AI 外呼通话巡检工作台 - 核心逻辑

负责：配置管理（API key 混淆存储）、话术管理、巡检批次管理、
LLM 分析调用、离线导出/导入、断点续跑。
数据目录：~/.call_inspector/
"""
import base64
import json
import os
import re
import shutil
import threading
import time
from datetime import datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

APP_DIR = Path(os.environ.get("CALL_INSPECTOR_DATA_DIR") or Path.home() / ".call_inspector")
CONFIG_FILE = APP_DIR / "config.json"
SCRIPTS_DIR = APP_DIR / "scripts"
BATCHES_DIR = APP_DIR / "batches"
TRASH_DIR = APP_DIR / "trash"

MAX_DIALOGUE_CHARS = 12000

# ---------------- 标准问题类型（模型从中选择，复核时下拉勾选） ----------------
STANDARD_ISSUE_TYPES = [
    # 话术/流程类
    "答非所问",
    "机械重复同一话术",
    "话术流程错误",
    "打断客户",
    "关键信息未介绍(价格/活动等)",
    "产品或价格信息错误",
    "超范围承诺",
    # 客户处理类
    "客户明确拒绝后仍推销",
    "客户投诉未处理",
    "客户要求转人工未响应",
    "客户负面情绪未安抚",
    # 意向判定类
    "意向误判嫌疑",
    # 兜底
    "其他",
]
# 仅备注、不算业务问题的类型（如 ASR 识别不准，暂不听录音不做深究）
NOTE_ONLY_TYPES = ["ASR识别不准"]

INTENT_LEVELS = ["A", "B", "C", "D"]

PROVIDERS = {
    "DashScope（通义千问）": ("https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    "DeepSeek": ("https://api.deepseek.com/v1", "deepseek-chat"),
    "OpenAI": ("https://api.openai.com/v1", "gpt-4o-mini"),
    "自定义（OpenAI 兼容接口）": ("", ""),
}

DEFAULT_CONFIG = {
    "provider": "DashScope（通义千问）",
    "base_url": PROVIDERS["DashScope（通义千问）"][0],
    "model": "qwen-plus",
    "api_key_b64": "",
    "concurrency": 5,
    "id_column": "",
    "text_column": "",
    "intent_column": "",
    "extra_columns": [],
    "requirement_templates": {},
    "issue_templates": {},
    "custom_issue_types": [],
}


def allowed_issue_types(cfg=None):
    """返回标准巡检项 + 用户自定义巡检项的完整列表（去重并保持顺序）。"""
    custom = []
    if cfg and isinstance(cfg, dict):
        custom = cfg.get("custom_issue_types") or []
    return list(dict.fromkeys(STANDARD_ISSUE_TYPES + [c for c in custom if isinstance(c, str) and c.strip()]))

def build_system_prompt(issue_types=None):
    """根据当前启用的巡检项列表生成系统提示词。"""
    if issue_types is None:
        issue_types = STANDARD_ISSUE_TYPES
    issue_list = "、".join(issue_types)
    return (
        "你是一名资深的 AI 外呼通话巡检员。请根据给定的话术脚本、巡检要求和意向规则，"
        "审查一通 AI 外呼通话的 ASR 转写文本并输出判断。\n\n"
        "判断规范：\n"
        "1. ASR 转写可能存在同音字、断句错误，结合上下文容错理解。转写不准不影响业务判断，"
        "只在 asr_note 字段备注（例如\"客户姓名被识别成同音字\"），不算业务问题。\n"
        "2. 严格按巡检要求逐条核对；若提供话术脚本，检查机器人是否按话术流程执行、"
        "是否答非所问、是否遗漏关键话术环节。\n"
        "3. issue_types 必须且只能从以下名称中选择，可多选，都不符合时用\"其他\"：\n"
        "   " + issue_list + "\n"
        "4. 意向判定：严格按给定的意向规则判断客户意向等级，并给出简短依据。"
        "敷衍、含糊的回应（如\"嗯\"\"哦\"\"知道了\"\"再说吧\"）不得判为高意向(A)。"
        "未提供意向规则时 intent_level 输出\"无\"。\n"
        "5. 通话正常完成话术目标且未命中任何巡检要求时判为无问题，不要过度挑刺；"
        "拿不准时倾向标记（严重程度设为低），交由人工复核。\n\n"
        "只输出一个 JSON 对象，不要输出任何其他内容，格式：\n"
        '{"has_issue": true或false, "issue_types": ["巡检项名称"], '
        '"severity": "高/中/低/无", "reason": "50字以内的判断依据", '
        '"evidence": "引用对话中支持判断的关键原文", '
        '"intent_level": "A/B/C/D/无", "intent_reason": "30字以内意向判断依据", '
        '"asr_note": "ASR转写不准的备注，没有则留空字符串"}'
    )


# 兼容旧调用：未传入 issue_types 时使用标准列表
SYSTEM_PROMPT = build_system_prompt()


# ---------------- 基础工具 ----------------

def ensure_dirs():
    for d in (APP_DIR, SCRIPTS_DIR, BATCHES_DIR, TRASH_DIR):
        d.mkdir(parents=True, exist_ok=True)


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def new_batch_id():
    return datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + base64.b32encode(
        str(time.time()).encode()).decode().rstrip("=")[-4:].lower()


def obfuscate(text):
    return base64.b64encode((text or "").encode("utf-8")).decode("ascii")


def deobfuscate(b64):
    try:
        return base64.b64decode((b64 or "").encode("ascii")).decode("utf-8")
    except Exception:
        return ""


# ---------------- 配置 ----------------

def load_config():
    ensure_dirs()
    seed_runtime()
    cfg = dict(DEFAULT_CONFIG)
    cfg["requirement_templates"] = {}
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg.update(json.load(f))
        except Exception:
            pass
    return cfg


def save_config(cfg):
    ensure_dirs()
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def seed_runtime():
    """首次运行时，用仓库自带的 config.json / scripts/*.txt 播种运行目录。

    云端（Streamlit Community Cloud）的运行目录是容器 home，读不到仓库里的
    配置与话术，故在配置缺失时从 core.py 同级目录拷贝一份，避免云端版本为空。
    """
    try:
        repo = Path(__file__).resolve().parent
        if not CONFIG_FILE.exists():
            seed = repo / "config.json"
            if seed.exists():
                shutil.copy(seed, CONFIG_FILE)
        repo_scripts = repo / "scripts"
        if repo_scripts.is_dir():
            SCRIPTS_DIR.mkdir(parents=True, exist_ok=True)
            if not list(SCRIPTS_DIR.glob("*.txt")):
                for f in repo_scripts.glob("*.txt"):
                    shutil.copy(f, SCRIPTS_DIR / f.name)
    except Exception:
        pass


def get_api_key(cfg):
    key = deobfuscate(cfg.get("api_key_b64", ""))
    if not key:
        # 云端部署：key 来自 Streamlit Secrets（仪表盘配置），不落盘
        try:
            import streamlit as st
            key = (st.secrets.get("api_key") or "").strip()
        except Exception:
            pass
    if not key:
        # Hugging Face Spaces 等平台把 Secrets 以环境变量形式注入进程
        key = (os.environ.get("API_KEY") or os.environ.get("api_key") or "").strip()
    return key


def has_api_key(cfg):
    return bool(get_api_key(cfg).strip())


def test_connection(base_url, model, api_key):
    """用一条极简请求测试 OpenAI 兼容接口连通性。"""
    try:
        resp = requests.post(
            (base_url or "").rstrip("/") + "/chat/completions",
            headers={"Authorization": "Bearer " + api_key,
                     "Content-Type": "application/json"},
            json={"model": model,
                  "messages": [{"role": "user", "content": "回复ok"}],
                  "max_tokens": 10, "temperature": 0},
            timeout=30,
        )
        if resp.status_code != 200:
            return False, "HTTP %s: %s" % (resp.status_code, resp.text[:200])
        content = resp.json()["choices"][0]["message"]["content"]
        return True, "连接成功，模型回复：%s" % content.strip()[:50]
    except Exception as e:
        return False, "连接失败：%s" % str(e)[:200]


# ---------------- 话术管理 ----------------

def _safe_name(name):
    return re.sub(r'[\\/:*?"<>|\r\n]+', "_", (name or "").strip()) or "未命名话术"


def list_scripts():
    ensure_dirs()
    return sorted([p.stem for p in SCRIPTS_DIR.glob("*.txt")])


def save_script(name, text):
    ensure_dirs()
    path = SCRIPTS_DIR / (_safe_name(name) + ".txt")
    path.write_text(text or "", encoding="utf-8")
    return path.stem


def load_script(name):
    path = SCRIPTS_DIR / (_safe_name(name) + ".txt")
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def trash_script(name):
    path = SCRIPTS_DIR / (_safe_name(name) + ".txt")
    if path.exists():
        ensure_dirs()
        target = TRASH_DIR / ("script-%s-%s.txt" % (datetime.now().strftime("%Y%m%d%H%M%S"), path.name))
        path.rename(target)


def excel_to_text(uploaded_file) -> str:
    """把上传的话术 Excel/TXT 转成纯文本。"""
    name = getattr(uploaded_file, "name", "") or ""
    if name.lower().endswith((".txt", ".md", ".csv")):
        data = uploaded_file.read()
        for enc in ("utf-8", "gbk", "utf-16"):
            try:
                return data.decode(enc)
            except Exception:
                continue
        return data.decode("utf-8", errors="ignore")
    sheets = pd.read_excel(uploaded_file, sheet_name=None, header=None, dtype=str)
    parts = []
    for sheet_name, df in sheets.items():
        lines = []
        if len(sheets) > 1:
            lines.append("【%s】" % sheet_name)
        for _, row in df.iterrows():
            cells = [str(v).strip() for v in row.tolist()
                     if v is not None and str(v).strip() and str(v).strip().lower() != "nan"]
            if cells:
                lines.append("  ".join(cells))
        if lines:
            parts.append("\n".join(lines))
    return "\n\n".join(parts)


def truncate_dialogue(text):
    text = str(text or "")
    if len(text) <= MAX_DIALOGUE_CHARS:
        return text
    half = MAX_DIALOGUE_CHARS // 2
    return text[:half] + "\n…（中间内容过长已省略）…\n" + text[-half:]


# ---------------- 批次管理 ----------------

def batch_path(batch_id):
    return BATCHES_DIR / (batch_id + ".json")


def save_batch(batch):
    ensure_dirs()
    with open(batch_path(batch["batch_id"]), "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False)


def load_batch(batch_id):
    with open(batch_path(batch_id), "r", encoding="utf-8") as f:
        return json.load(f)


def trash_batch(batch_id):
    path = batch_path(batch_id)
    if path.exists():
        ensure_dirs()
        target = TRASH_DIR / ("batch-%s-%s.json" % (datetime.now().strftime("%Y%m%d%H%M%S"), path.name))
        path.rename(target)


def list_batches():
    """返回批次摘要，按创建时间倒序。"""
    ensure_dirs()
    summaries = []
    for p in BATCHES_DIR.glob("*.json"):
        try:
            with open(p, "r", encoding="utf-8") as f:
                b = json.load(f)
            calls = b.get("calls", [])
            done = [c for c in calls if c.get("status") == "done"]
            issues = [c for c in done if (c.get("result") or {}).get("has_issue")]
            errors = [c for c in calls if c.get("status") == "error"]
            req = (b.get("requirement") or "").replace("\n", " ")
            summaries.append({
                "batch_id": b["batch_id"],
                "created_at": b.get("created_at", ""),
                "source_file": b.get("source_file", ""),
                "script_name": b.get("script_name") or "",
                "requirement_snippet": req[:40],
                "total": len(calls),
                "done": len(done),
                "issues": len(issues),
                "errors": len(errors),
                "label": "%s · %d条 · 问题%d · %s" % (
                    b.get("created_at", "")[:16], len(calls), len(issues),
                    (b.get("source_file") or b["batch_id"])[:24]),
            })
        except Exception:
            continue
    summaries.sort(key=lambda s: s["created_at"], reverse=True)
    return summaries


# ---------------- 回收站 ----------------

def list_trash():
    """返回回收站条目，按删除时间倒序。"""
    ensure_dirs()
    items = []
    for p in TRASH_DIR.glob("*"):
        if not p.is_file():
            continue
        name = p.name
        kind = "其他"
        deleted_at = ""
        original_name = name
        if name.startswith("script-"):
            kind = "话术"
            parts = name.split("-", 2)
            if len(parts) == 3:
                deleted_at = parts[1]
                original_name = parts[2]
        elif name.startswith("batch-"):
            kind = "批次"
            parts = name.split("-", 2)
            if len(parts) == 3:
                deleted_at = parts[1]
                original_name = parts[2]
        items.append({
            "path": str(p),
            "filename": name,
            "kind": kind,
            "original_name": original_name,
            "deleted_at": deleted_at,
        })
    items.sort(key=lambda x: x["deleted_at"], reverse=True)
    return items


def restore_trash_item(filename):
    """从回收站恢复话术或批次。"""
    ensure_dirs()
    src = TRASH_DIR / filename
    if not src.exists():
        return False
    parts = filename.split("-", 2)
    if len(parts) != 3:
        return False
    prefix, _ts, rest = parts
    if prefix == "script":
        dst = SCRIPTS_DIR / rest
    elif prefix == "batch":
        dst = BATCHES_DIR / rest
    else:
        return False
    if dst.exists():
        dst.unlink()
    src.rename(dst)
    return True


def delete_trash_item(filename):
    """永久删除回收站中的条目。"""
    src = TRASH_DIR / filename
    if src.exists():
        src.unlink()
        return True
    return False


def clear_trash():
    """清空回收站。"""
    ensure_dirs()
    for p in TRASH_DIR.glob("*"):
        if p.is_file():
            p.unlink()


def create_batch(df, id_col, text_col, extra_cols, requirement, script_name, source_file,
                 intent_col="", intent_rules="", enabled_issue_types=None):
    calls = []
    seen = {}
    for i, (_, row) in enumerate(df.iterrows()):
        if id_col:
            cid = str(row.get(id_col, "")).strip()
            if not cid or cid.lower() == "nan":
                cid = "call_%d" % (i + 1)
        else:
            cid = "call_%d" % (i + 1)
        if cid in seen:
            seen[cid] += 1
            cid = "%s(%d)" % (cid, seen[cid])
        else:
            seen[cid] = 1
        extra = {}
        for c in extra_cols:
            v = row.get(c, "")
            v = "" if v is None or str(v).lower() == "nan" else str(v)
            extra[c] = v
        dialogue = row.get(text_col, "")
        dialogue = "" if dialogue is None or str(dialogue).lower() == "nan" else str(dialogue)
        original_intent = ""
        if intent_col:
            v = row.get(intent_col, "")
            original_intent = "" if v is None or str(v).lower() == "nan" else str(v).strip()
        calls.append({
            "call_id": cid,
            "dialogue": dialogue,
            "extra": extra,
            "original_intent": original_intent,
            "status": "pending",
            "result": None,
            "review": "未复核",
            "note": "",
        })
    batch = {
        "batch_id": new_batch_id(),
        "created_at": now_str(),
        "source_file": source_file,
        "script_name": script_name or "",
        "requirement": requirement,
        "intent_rules": intent_rules or "",
        "columns": {"id_col": id_col, "text_col": text_col,
                    "intent_col": intent_col, "extra_cols": extra_cols},
        "enabled_issue_types": list(enabled_issue_types) if enabled_issue_types else [],
        "calls": calls,
    }
    save_batch(batch)
    return batch


def merge_offline_results(batch_id, result_data):
    """导入离线分析结果 JSON，返回 (合并条数, 未匹配条数)。"""
    batch = load_batch(batch_id)
    _enabled = batch.get("enabled_issue_types") or allowed_issue_types()
    results = result_data.get("results") or []
    by_id = {c["call_id"]: c for c in batch["calls"]}
    merged, missed = 0, 0
    for r in results:
        cid = str(r.get("call_id", "")).strip()
        call = by_id.get(cid)
        if not call:
            missed += 1
            continue
        try:
            parsed = parse_llm_json(json.dumps(r, ensure_ascii=False),
                                    allowed_issue_types=_enabled)
        except Exception:
            parsed = {
                "has_issue": bool(r.get("has_issue", False)),
                "issue_types": r.get("issue_types") or [],
                "severity": r.get("severity") or "无",
                "reason": str(r.get("reason", "")),
                "evidence": str(r.get("evidence", "")),
                "intent_level": str(r.get("intent_level", "无")),
                "intent_reason": str(r.get("intent_reason", "")),
                "asr_note": str(r.get("asr_note", "")),
            }
        call["result"] = parsed
        postprocess_call(call, allowed_issue_types=_enabled)
        call["status"] = "done"
        if call.get("review") not in ("确认问题", "误判（实际正常）"):
            call["review"] = "未复核"
        merged += 1
    save_batch(batch)
    return merged, missed


def build_offline_export(batch):
    """导出未完成分析的通话，供外部（如 QoderWork）离线分析。"""
    pending = [c for c in batch["calls"] if c.get("status") != "done"]
    return {
        "type": "call-inspection-batch",
        "batch_id": batch["batch_id"],
        "exported_at": now_str(),
        "requirement": batch.get("requirement", ""),
        "intent_rules": batch.get("intent_rules", ""),
        "script_name": batch.get("script_name", ""),
        "script_text": load_script(batch["script_name"]) if batch.get("script_name") else "",
        "calls": [
            {"call_id": c["call_id"], "dialogue": c["dialogue"],
             "extra": c.get("extra", {}),
             "original_intent": c.get("original_intent", "")}
            for c in pending
        ],
    }


# ---------------- LLM 分析 ----------------

def parse_llm_json(content, allowed_issue_types=None):
    """解析模型输出的 JSON。allowed_issue_types 指定本次巡检允许的巡检项列表，
    非列表内名称归入\"其他\"并保留原说法。"""
    if allowed_issue_types is None:
        allowed_issue_types = STANDARD_ISSUE_TYPES
    allowed_set = set(allowed_issue_types)
    s = (content or "").strip()
    s = re.sub(r"^```(?:json)?\s*", "", s)
    s = re.sub(r"\s*```$", "", s)
    start, end = s.find("{"), s.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("模型输出中未找到 JSON")
    data = json.loads(s[start:end + 1])
    has_issue = data.get("has_issue", False)
    if isinstance(has_issue, str):
        has_issue = has_issue.strip().lower() in ("true", "yes", "是", "1", "有问题")
    issue_types = data.get("issue_types", data.get("issue_type", []))
    if isinstance(issue_types, str):
        issue_types = [t.strip() for t in re.split(r"[,，、;；/]", issue_types) if t.strip()]
    if not isinstance(issue_types, list):
        issue_types = []
    # 约束到当前允许的巡检项列表；非允许名称归入"其他"并保留原说法
    std, foreign = [], []
    for t in issue_types:
        t = str(t).strip()
        if not t:
            continue
        if t in allowed_set:
            if t not in std:
                std.append(t)
        else:
            foreign.append(t)
    if foreign:
        if "其他" not in std:
            std.append("其他")
    reason = str(data.get("reason", "")).strip()[:300]
    if foreign:
        reason = (reason + "（模型原表述：%s）" % "、".join(foreign))[:300]
    has_issue = bool(has_issue)
    severity = str(data.get("severity", "")).strip()
    if severity not in ("高", "中", "低", "无"):
        severity = "中" if has_issue else "无"
    intent_level = normalize_intent(data.get("intent_level", ""))
    return {
        "has_issue": has_issue,
        "issue_types": std[:5],
        "severity": severity if has_issue else "无",
        "reason": reason,
        "evidence": str(data.get("evidence", "")).strip()[:500],
        "intent_level": intent_level or "无",
        "intent_reason": str(data.get("intent_reason", "")).strip()[:200],
        "asr_note": str(data.get("asr_note", "")).strip()[:300],
    }


def normalize_intent(v):
    """把各种写法的意向标签归一化为 A/B/C/D，无法识别返回空串。"""
    if v is None:
        return ""
    s = str(v).strip().upper()
    if not s or s in ("无", "NAN", "-", "—", ""):
        return ""
    s2 = s.replace("类", "").replace("级", "").replace("意向", "")
    for lv in INTENT_LEVELS:
        if s2 == lv or s == lv:
            return lv
    m = re.match(r"^([A-D])(?![A-Z0-9])\s*[（(：:]", s)
    if m:
        return m.group(1)
    if "高" in s:
        return "A"
    if "中" in s:
        return "B"
    if "低" in s:
        return "C"
    if any(k in s for k in ("拒绝", "无意", "无效", "黑名单")):
        return "D"
    if "HIGH" in s:
        return "A"
    if "MID" in s:
        return "B"
    if "LOW" in s:
        return "C"
    return ""


def postprocess_call(call, allowed_issue_types=None):
    """分析完成后的规整：意向归一化；若批次带原意向标签且与模型判定不一致，
    自动追加标准问题类型「意向误判嫌疑」。allowed_issue_types 用于校验解析结果。"""
    r = call.get("result") or {}
    if r.get("error"):
        return
    model_intent = normalize_intent(r.get("intent_level", ""))
    r["intent_level"] = model_intent or "无"
    orig = normalize_intent(call.get("original_intent", ""))
    if orig in INTENT_LEVELS and model_intent in INTENT_LEVELS and orig != model_intent:
        types = r.get("issue_types") or []
        if "意向误判嫌疑" not in types:
            types = types + ["意向误判嫌疑"]
        r["issue_types"] = types
        r["has_issue"] = True
        if r.get("severity") in ("无", "", None):
            r["severity"] = "低"
        r["reason"] = ("%s（原标注意向%s，模型判定%s）" % (
            r.get("reason") or "", orig, model_intent))[:300]
    call["result"] = r


def analyze_call(cfg, requirement, script_text, dialogue, intent_rules="",
                 enabled_issue_types=None):
    api_key = get_api_key(cfg)
    base_url = (cfg.get("base_url") or "").rstrip("/")
    model = cfg.get("model") or ""
    if not (api_key and base_url and model):
        raise RuntimeError("未配置 API Key / Base URL / 模型，请先到「设置」页保存")
    _allowed = enabled_issue_types if enabled_issue_types else allowed_issue_types(cfg)
    user_prompt = (
        "【话术脚本】\n%s\n\n【巡检要求】\n%s\n\n【意向规则】\n%s\n\n【通话转写】\n%s\n\n"
        "请输出JSON判断结果。" % (
            script_text.strip() or "（未提供，仅按巡检要求判断）",
            requirement.strip() or "（无额外要求，按常规外呼巡检标准判断）",
            intent_rules.strip() or "（未提供，intent_level 输出\"无\"）",
            truncate_dialogue(dialogue),
        ))
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": build_system_prompt(_allowed)},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0,
    }
    last_err = None
    for attempt in range(3):
        try:
            resp = requests.post(
                base_url + "/chat/completions",
                headers={"Authorization": "Bearer " + api_key,
                         "Content-Type": "application/json"},
                json=payload, timeout=120,
            )
            if resp.status_code != 200:
                raise RuntimeError("HTTP %s: %s" % (resp.status_code, resp.text[:200]))
            content = resp.json()["choices"][0]["message"]["content"]
            return parse_llm_json(content)
        except Exception as e:
            last_err = e
            time.sleep(1 + attempt * 2)
    raise RuntimeError(str(last_err)[:300])


def run_batch(batch_id, cfg, on_progress=None):
    """批量分析，支持断点续跑（只处理 status != done 的通话）。"""
    batch = load_batch(batch_id)
    requirement = batch.get("requirement", "")
    intent_rules = batch.get("intent_rules", "")
    script_text = load_script(batch["script_name"]) if batch.get("script_name") else ""
    pending = [c for c in batch["calls"] if c.get("status") != "done"]
    total = len(batch["calls"])
    counter = {"done": total - len(pending)}
    lock = threading.Lock()

    _enabled_issue_types = batch.get("enabled_issue_types") or allowed_issue_types(cfg)

    def work(call):
        try:
            call["result"] = analyze_call(cfg, requirement, script_text,
                                          call["dialogue"], intent_rules,
                                          enabled_issue_types=_enabled_issue_types)
            postprocess_call(call, allowed_issue_types=_enabled_issue_types)
            call["status"] = "done"
            ok = True
        except Exception as e:
            call["result"] = {"error": str(e)[:300]}
            call["status"] = "error"
            ok = False
        with lock:
            counter["done"] += 1
            save_batch(batch)
            if on_progress:
                on_progress(counter["done"], total, call["call_id"], ok)
        return ok

    workers = max(1, min(int(cfg.get("concurrency", 5) or 5), 10))
    if pending:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            list(ex.map(work, pending))
        save_batch(batch)
    return load_batch(batch_id)


def batch_stats(batch):
    calls = batch.get("calls", [])
    done = [c for c in calls if c.get("status") == "done"]
    issues = [c for c in done if (c.get("result") or {}).get("has_issue")]
    errors = [c for c in calls if c.get("status") == "error"]
    pending = [c for c in calls if c.get("status") == "pending"]
    return {"total": len(calls), "done": len(done), "issues": issues,
            "errors": errors, "pending": pending}


def _orig_label_key(v):
    """原标注标签取首字母（兼容 R/A/B/C/D 开头写法），无法识别返回空串。"""
    s = str(v or "").strip().upper()
    if s and s[0] in "RABCD":
        return s[0]
    return normalize_intent(v)


def build_batch_summary(batch):
    """基于已存储的分析结果，生成批次问题总结与调整建议（纯规则统计，不调用模型）。"""
    stats = batch_stats(batch)
    done = [c for c in batch.get("calls", []) if c.get("status") == "done"]
    issues = stats["issues"]
    n_done, n_issue = len(done), len(issues)

    sev_cnt = {"高": 0, "中": 0, "低": 0}
    type_cnt = {}
    intent_cnt = {}
    for c in done:
        r = c.get("result") or {}
        lv = r.get("intent_level") or "无"
        intent_cnt[lv] = intent_cnt.get(lv, 0) + 1
        if not r.get("has_issue"):
            continue
        sev = r.get("severity") or "低"
        if sev in sev_cnt:
            sev_cnt[sev] += 1
        for t in (r.get("issue_types") or []):
            type_cnt[t] = type_cnt.get(t, 0) + 1
    type_sorted = sorted(type_cnt.items(), key=lambda kv: -kv[1])

    # 原标注 vs 模型判定不一致方向统计（只统计已标「意向误判嫌疑」的通话，
    # 与清单展示口径一致；原标注无法解析为 R/A-D 时记为「?」。）
    mis_dir = {}
    for c in issues:
        r = c.get("result") or {}
        if "意向误判嫌疑" not in (r.get("issue_types") or []):
            continue
        o = _orig_label_key(c.get("original_intent", "")) or "?"
        j = normalize_intent(r.get("intent_level", "")) or "?"
        if o != j:
            k = "%s-%s" % (o, j)
            mis_dir[k] = mis_dir.get(k, 0) + 1
    mis_sorted = sorted(mis_dir.items(), key=lambda kv: -kv[1])

    # 典型问题模式扫描（基于原因/证据文本）
    def scan(pred):
        return [c["call_id"] for c in issues if pred(
            ((c.get("result") or {}).get("reason", "") or "") + " "
            + ((c.get("result") or {}).get("evidence", "") or ""))]

    patterns = []

    def add_pattern(name, ids):
        if ids:
            patterns.append({"name": name, "count": len(ids), "ids": ids})

    add_pattern("用户反馈「没加上/没收到/链接失效」等负向信号被忽略，仍按成功收尾",
                scan(lambda s: "成功收尾" in s and any(
                    k in s for k in ("没加", "没收到", "失效", "看不到",
                                     "发不出", "没搜", "失败", "没搞", "没弄"))))
    add_pattern("把「嗯/哦/好好好」等敷衍回应当作明确同意",
                scan(lambda s: "敷衍" in s))
    add_pattern("添加对象错误（加错微信/对象不明）",
                scan(lambda s: any(k in s for k in ("加错", "添加对象", "对象不明", "错误对象"))))
    add_pattern("用户已明确拒绝/道别后仍继续推销",
                scan(lambda s: any(k in s for k in ("拒绝", "再见", "先挂", "不需要", "不用了", "不办"))))
    add_pattern("用户开车/开会/在忙等不便场景未识别预约回拨",
                scan(lambda s: any(k in s for k in ("开车", "开会", "在忙", "很忙"))))
    add_pattern("用户提问（价格/身份/规则等）未被正面回答",
                scan(lambda s: any(k in s for k in ("答非所问", "未正面", "未回答", "没有回答", "未回应"))))

    # 调整建议（由问题分布数据驱动）
    recs = []

    def rec(text, n):
        if n:
            recs.append("%s（涉及 %d 通）" % (text, n))

    n_flow = type_cnt.get("话术流程错误", 0)
    if n_flow:
        rec("收紧「加微成功」确认口径：仅当用户明确说出「加上了/添加了/通过了」才进入成功收尾，"
            "「嗯/哦/好好好」等敷衍回应不触发成功节点", n_flow)
    n_fail = next((p["count"] for p in patterns if "负向信号" in p["name"]), 0)
    if n_fail:
        rec("增加负向反馈熔断：识别「没加上/连接失败/没收到/链接失效/看不到/发不出去/没搜出来」时"
            "停止成功收尾，改换引导路径或转人工", n_fail)
    n_wrong = next((p["count"] for p in patterns if "添加对象" in p["name"]), 0)
    if n_wrong:
        rec("引导添加前增加对象回读校验：机器人播报目标微信号/昵称并请用户确认，防止加错对象", n_wrong)
    n_noans = type_cnt.get("答非所问", 0)
    if n_noans:
        rec("建立高频提问标准应答库：对「多少钱/是否收费/你是谁/哪个公司/能否寄外地/是否必须看直播」"
            "等高频问题配置正面应答节点", n_noans)
    n_rep = type_cnt.get("机械重复同一话术", 0)
    if n_rep:
        rec("同一引导语重复上限设为 2 次：超限后换路径或转人工；用户多次称已添加/已操作时停止重复", n_rep)
    n_refuse = type_cnt.get("客户明确拒绝后仍推销", 0)
    if n_refuse:
        rec("强化拒绝识别：「不需要/不用了/不办了/再见/先挂了」触发停止推销，挽留至多一次即礼貌结束", n_refuse)
    n_emo = type_cnt.get("客户负面情绪未安抚", 0) + type_cnt.get("打断客户", 0)
    if n_emo:
        rec("情绪安抚与停说倾听：烦躁/辱骂/质疑诈骗先安抚再推进；用户说「你听我说/不要说了」立即停说", n_emo)
    n_scene = next((p["count"] for p in patterns if "不便场景" in p["name"]), 0)
    if n_scene:
        rec("增加场景识别：用户开车/开会/在忙时不强行推进，改为预约回拨或先发微信", n_scene)
    if mis_sorted:
        n_mis = sum(v for _, v in mis_sorted)
        rec("统一意向标注口径：先核对原标注口径与本次判定规则是否一致（不一致集中在相邻等级、"
            "如 A-B 时多为口径差异，不必逐通按误判处理）；确认口径后再复核。"
            "本批次原标注与判定不一致共 %d 通" % n_mis, 1)
        recs[-1] = recs[-1].replace("（涉及 1 通）", "")

    # 概况
    rate = (100.0 * n_issue / n_done) if n_done else 0.0
    intent_md = "、".join("%s %d" % (k, intent_cnt[k])
                          for k in ("A", "B", "C", "D", "无") if intent_cnt.get(k))
    overview_md = ("已完成分析 **%d** 通，发现问题 **%d** 通（高 %d / 中 %d / 低 %d），"
                   "问题率 **%.0f%%**。　意向判定分布：%s。"
                   % (n_done, n_issue, sev_cnt["高"], sev_cnt["中"], sev_cnt["低"], rate, intent_md))
    if mis_sorted:
        overview_md += "　原标注与模型判定不一致 **%d** 通（详见下方）。" % sum(v for _, v in mis_sorted)

    # 纯文本版（可复制/下载）
    lines = ["【批次 %s 问题总结】" % batch.get("batch_id", ""),
             "生成时间：%s" % time.strftime("%Y-%m-%d %H:%M"),
             "", "一、概况", overview_md.replace("**", ""),
             "", "二、问题类型分布"]
    if type_sorted:
        lines += ["- %s：%d 通" % (t, n) for t, n in type_sorted]
    else:
        lines.append("- 未发现问题")
    lines += ["", "三、典型问题模式"]
    if patterns:
        lines += ["- %s（%d 通，如 %s）" % (p["name"], p["count"], "、".join(p["ids"][:3]))
                  for p in patterns]
    else:
        lines.append("- 无")
    lines += ["", "四、原标注与模型判定不一致"]
    if mis_sorted:
        lines += ["- %s：%d 通" % (k, v) for k, v in mis_sorted]
    else:
        lines.append("- 无")
    lines += ["", "五、调整建议"]
    if recs:
        lines += ["%d. %s" % (i + 1, t) for i, t in enumerate(recs)]
    else:
        lines.append("- 本批次未发现需要调整的系统性问题")

    return {"overview_md": overview_md, "type_sorted": type_sorted,
            "mis_sorted": mis_sorted, "patterns": patterns, "recs": recs,
            "intent_cnt": intent_cnt, "text": "\n".join(lines)}
