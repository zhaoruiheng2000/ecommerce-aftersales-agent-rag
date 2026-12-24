# -*- coding: utf-8 -*-
"""评测执行器：跑全量评测集、计算指标、记录 Bad Case 迭代（个人项目/模拟数据/沙盒验证）。

用法：
  python -X utf8 run_eval.py --baseline     # 仅输出基线指标与 Bad Case 清单
  python -X utf8 run_eval.py --final        # 按当前 config.json 生成最终评测集与报告
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent / "04_Agent搭建"))
from bot_engine import AgentEngine  # noqa: E402
from eval_cases import CASES  # noqa: E402

HEADER = ["编号", "问句", "意图", "期望答案要点", "是否应转人工", "引用条目", "实际结果", "是否答对", "备注"]


def prefix(kb_id: str) -> str:
    parts = kb_id.split("-")
    return parts[1] if len(parts) > 1 else kb_id


def judge(case, r: dict) -> tuple[int, list[str]]:
    q, intent, points, should_handoff, expect_kb, note = case
    handoff_ok = (should_handoff == 1) == bool(r["handoff"])
    pts = [p.strip() for p in points.split("|") if p.strip()]
    reply = r["reply"]
    hit = sum(1 for p in pts if p in reply)
    point_ok = (hit / len(pts)) >= 0.6 if pts else True
    actual_ids = set(r["cited_ids"])
    exp_ids = set(x.strip() for x in expect_kb.split("|") if x.strip()) if expect_kb else set()
    if exp_ids:
        exp_prefix = {prefix(x) for x in exp_ids}
        conflict = any(prefix(a) not in exp_prefix for a in actual_ids)
        cite_ok = exp_ids.issubset(actual_ids) and not conflict
    else:
        cite_ok = True
    bad = []
    if not handoff_ok:
        bad.append("转人工误判")
    if not point_ok:
        bad.append("要点未覆盖")
    if not cite_ok:
        bad.append("引用条目不符")
    return (1 if not bad else 0), bad


def evaluate(engine: AgentEngine):
    rows = []
    durations = []
    for i, case in enumerate(CASES, 1):
        q, intent, points, should_handoff, expect_kb, note = case
        sid = engine.new_session()
        t0 = time.perf_counter()
        r = engine.reply(q, sid)
        durations.append((time.perf_counter() - t0) * 1000)
        ok, reasons = judge(case, r)
        actual = (f"[{r['status']}] " + (f"规则={r['rule_id']} " if r["rule_id"] else "")
                  + (f"引用={','.join(r['cited_ids'])} " if r["cited_ids"] else "")
                  + r["reply"][:90].replace("\n", " "))
        rows.append({
            "编号": f"E{i:03d}", "问句": q, "意图": intent, "期望答案要点": points,
            "是否应转人工": should_handoff, "引用条目": expect_kb,
            "实际结果": actual, "是否答对": ok, "备注": note,
            "_reasons": reasons, "_rule": r["rule_id"], "_handoff": bool(r["handoff"]),
        })
    return rows, durations


def metrics(rows, durations) -> dict:
    n = len(rows)
    self_help = [r for r in rows if r["是否应转人工"] == 0]
    should_h = [r for r in rows if r["是否应转人工"] == 1]
    kb_rows = [r for r in rows if r["引用条目"]]
    m = {
        "n": n, "n_self": len(self_help), "n_should_handoff": len(should_h), "n_kb": len(kb_rows),
        "first_turn_resolve": sum(1 for r in self_help if r["是否答对"] == 1 and not r["_handoff"]) / len(self_help) * 100,
        "handoff_accuracy": sum(1 for r in should_h if r["_handoff"]) / len(should_h) * 100,
        "cite_accuracy": sum(1 for r in kb_rows if "引用条目不符" not in r["_reasons"]) / len(kb_rows) * 100,
        "handoff_rate": sum(1 for r in rows if r["_handoff"]) / n * 100,
        "false_trigger_rate": sum(1 for r in self_help if r["_handoff"]) / len(self_help) * 100,
        "avg_ms": sum(durations) / len(durations),
        "correct": sum(1 for r in rows if r["是否答对"] == 1),
    }
    return m


def badcases(rows):
    return [r for r in rows if r["是否答对"] == 0]


def write_eval_csv(rows, path: Path):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=HEADER)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in HEADER})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--snapshot", default="")
    ap.add_argument("--record", default="")
    ap.add_argument("--replay", default="")
    args = ap.parse_args()
    if args.replay:
        import importlib.util
        rnd = args.replay
        agent_dir = BASE.parent / "04_Agent搭建"
        spec = importlib.util.spec_from_file_location("snap_engine", BASE / "snapshots" / f"{rnd}_bot_engine.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.BASE = agent_dir
        mod.PROJECT = BASE.parent
        mod.KB_PATH = (BASE / "snapshots" / "round0_kb.csv") if rnd != "round3" else (BASE.parent / "01_调研" / "01_售后知识库.csv")
        mod.RULES_PATH = agent_dir.parent / "02_PRD" / "02_转人工规则表.csv"
        mod.CONFIG_PATH = BASE / f"config_{rnd}.json"
        mod.MOCK_PATH = agent_dir / "mock_data.json"
        eng = mod.AgentEngine(mod.CONFIG_PATH)
        print("REPLAY:", rnd, "| config:", mod.CONFIG_PATH.name, "| kb:", mod.KB_PATH.name)
    else:
        eng = AgentEngine()
    rows, durations = evaluate(eng)
    m = metrics(rows, durations)
    print("CONFIG:", eng.config["版本"], "rag_threshold=", eng.config["rag_threshold"])
    print("METRICS:", json.dumps({k: round(v, 2) if isinstance(v, float) else v for k, v in m.items()}, ensure_ascii=False))
    bad = badcases(rows)
    print(f"BAD CASES: {len(bad)}")
    for r in bad:
        print(f"  {r['编号']} [{','.join(r['_reasons'])}] {r['问句']} -> {r['实际结果'][:110]}")
    if args.snapshot:
        (BASE / args.snapshot).write_text(json.dumps(eng.config, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.record:
        payload = {"config_version": eng.config["版本"], "metrics": m, "rows": rows}
        (BASE / args.record).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print("RECORDED:", BASE / args.record)
    if args.final:
        write_eval_csv(rows, BASE / "05_评测集.csv")
        print("WROTE:", BASE / "05_评测集.csv")


if __name__ == "__main__":
    main()
