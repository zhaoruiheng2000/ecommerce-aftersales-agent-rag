# -*- coding: utf-8 -*-
"""生成指标看板样例与工单样例数据（个人项目/模拟数据/沙盒验证）。"""
import csv
import json
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent
EVAL = BASE.parent / "05_评测"

FIELDS = ["字段名", "轮次", "占位值", "沙盒实测值", "样本量", "口径说明"]
METRICS = [
    ("首轮解决率", "【首轮解决率】", "first_turn_resolve", "n_self", "首轮答对且未转人工 / 应自助样本"),
    ("转人工准确率", "【转人工准确率】", "handoff_accuracy", "n_should_handoff", "应转人工且实际转人工 / 应转人工样本"),
    ("知识引用准确率", "【知识引用准确率】", "cite_accuracy", "n_kb", "必需条目全命中且无跨主题冲突 / 知识型样本"),
    ("转人工率", "【转人工率】", "handoff_rate", "n", "实际转人工 / 全量样本"),
    ("误触发率", "【误触发率】", "false_trigger_rate", "n_self", "应自助却误转人工 / 应自助样本"),
    ("平均响应时长", "【平均响应时长】", "avg_ms", "n", "Σ单条耗时 / 总请求条数（本地单线程 ms）"),
]

rows = []
for rnd in ["round0", "round1", "round2", "round3"]:
    d = json.loads((EVAL / f"{rnd}_replay.json").read_text(encoding="utf-8"))
    m = d["metrics"]
    for name, ph, key, nkey, desc in METRICS:
        val = f"{m[key]:.2f} ms" if key == "avg_ms" else f"{m[key]:.2f}%"
        rows.append([name, rnd, ph, val, f"【{m[nkey]}】({m[nkey]})", desc + "｜个人项目/模拟数据/沙盒验证"])

with (BASE / "06_指标看板样例.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(FIELDS)
    w.writerows(rows)

# 从运行中演示服务拉取真实工单（如服务未启动则留空并提示）
ticket_fields = ["ticket_id", "created_at", "session_id", "user_id", "user_masked_phone", "order_id",
                 "intent", "trigger_rule_id", "trigger_reason", "risk_level", "status", "assignee",
                 "notified_at", "sla_deadline", "escalated_flag", "escalation_reason",
                 "conversation_snapshot", "cited_kb_ids", "resolution_note", "verify_result", "closed_at", "reopen_count"]
try:
    with urllib.request.urlopen("http://127.0.0.1:8765/api/tickets", timeout=3) as resp:
        tickets = json.loads(resp.read().decode("utf-8"))
except Exception as e:
    tickets = []
    print("WARN: 演示服务未响应，工单样例为空:", e)

with (BASE / "06_工单样例数据.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=ticket_fields, extrasaction="ignore")
    w.writeheader()
    for t in tickets:
        w.writerow({k: (";".join(t[k]) if isinstance(t.get(k), list) else t.get(k, "")) for k in ticket_fields})

print("OK: 06_指标看板样例.csv rows=", len(rows), "| 06_工单样例数据.csv rows=", len(tickets))
