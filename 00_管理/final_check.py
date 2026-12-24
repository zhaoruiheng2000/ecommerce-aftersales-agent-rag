# -*- coding: utf-8 -*-
"""阶段6 最终自动核对：门禁文件、数据规模、路径隔离（个人项目/模拟数据）。"""
import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
M = ROOT / "00_管理"

DIRS = ["00_管理", "01_调研", "02_PRD", "03_原型", "04_Agent搭建", "05_评测",
        "06_数据与看板", "07_交付文档", "08_截图与演示"]

REQUIRED = [
    "00_管理/00_项目章程.txt", "00_管理/00_任务清单.txt", "00_管理/00_验收清单.txt",
    "00_管理/00_数据与隐私说明.txt", "00_管理/00_阻塞记录.txt", "00_管理/00_变更记录.txt",
    "00_管理/阶段0_验收.txt", "00_管理/阶段1_验收.txt", "00_管理/阶段2_验收.txt",
    "00_管理/阶段3_验收.txt", "00_管理/阶段4_验收.txt", "00_管理/阶段5_验收.txt",
    "01_调研/01_类目与用户画像.txt", "01_调研/01_场景清单.txt", "01_调研/01_售后知识库.csv",
    "01_调研/01_知识库说明.txt", "01_调研/01_指标口径.txt",
    "02_PRD/02_PRD.md", "02_PRD/02_会话流程图.txt", "02_PRD/02_会话流程图.png",
    "02_PRD/02_转人工状态机.txt", "02_PRD/02_工单字段表.csv",
    "02_PRD/02_人工工作台原型说明.txt", "02_PRD/02_转人工规则表.csv",
    "03_原型/03_人工工作台原型.png",
    "04_Agent搭建/app.py", "04_Agent搭建/bot_engine.py", "04_Agent搭建/config.json",
    "04_Agent搭建/mock_data.json", "04_Agent搭建/04_Agent配置.txt",
    "04_Agent搭建/04_SystemPrompt.txt", "04_Agent搭建/04_知识库配置.txt",
    "04_Agent搭建/04_意图列表.csv", "04_Agent搭建/04_工具调用说明.txt",
    "04_Agent搭建/04_转人工配置.txt", "04_Agent搭建/04_演示脚本.txt",
    "05_评测/05_评测集.csv", "05_评测/05_BadCase迭代记录.csv",
    "05_评测/05_评测报告.txt", "05_评测/05_评测结论与改进清单.txt",
    "06_数据与看板/06_指标看板样例.csv", "06_数据与看板/06_工单样例数据.csv",
    "07_交付文档/07_README.md", "07_交付文档/07_简历项目写法.txt",
    "07_交付文档/07_面试问答.txt", "07_交付文档/07_作品集清单.txt",
    "08_截图与演示/08_Bot演示界面.png", "08_截图与演示/08_Bot演示对话与工单.png",
    "08_截图与演示/08_演示链接与截图说明.txt",
]

FINAL = ["00_管理/09_最终验收报告.txt", "00_管理/09_交付物清单.txt"]


def csv_rows(rel):
    with (ROOT / rel).open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def main():
    errs = []
    for d in DIRS:
        if not (ROOT / d).is_dir():
            errs.append(f"缺少目录: {d}")
    for rel in REQUIRED:
        if not (ROOT / rel).is_file():
            errs.append(f"缺少文件: {rel}")
    kb = csv_rows("01_调研/01_售后知识库.csv")
    ev = csv_rows("05_评测/05_评测集.csv")
    bc = csv_rows("05_评测/05_BadCase迭代记录.csv")
    rules = csv_rows("02_PRD/02_转人工规则表.csv")
    demo = (ROOT / "04_Agent搭建/04_演示脚本.txt").read_text(encoding="utf-8")
    scenes = len(re.findall(r"^## D\d\d｜", demo, re.M))
    if not (50 <= len(kb) <= 100):
        errs.append(f"知识库条数越界: {len(kb)}")
    if len(ev) < 100:
        errs.append(f"评测集不足100: {len(ev)}")
    rounds_set = set(r["轮次"] for r in bc)
    if len(rounds_set) < 3:
        errs.append("迭代轮次不足")
    if scenes < 10:
        errs.append(f"演示脚本场景不足10: {scenes}")
    assert list(ev[0].keys()) == ["编号", "问句", "意图", "期望答案要点", "是否应转人工",
                                 "引用条目", "实际结果", "是否答对", "备注"], "评测集字段不符"
    # 路径隔离扫描
    allowed = str(ROOT).replace("/", "\\").lower()
    abs_hits = []
    for p in ROOT.rglob("*"):
        if p.is_file() and p.name not in ("final_check.py", "final_check_result.json") and p.suffix.lower() in (".txt", ".md", ".csv", ".json", ".py"):
            try:
                txt = p.read_text(encoding="utf-8-sig")
            except Exception:
                continue
            for m in re.finditer(r"[A-Za-z]:[\\/][^\s\"'<>（）()]+", txt):
                s = re.sub(r"\\+", lambda _: chr(92), m.group(0).replace("/", "\\"))
                if s.lower().startswith("c:\\windows\\fonts"):
                    continue
                if s.lower().startswith("d:\\") and not s.lower().startswith(allowed):
                    abs_hits.append((str(p.relative_to(ROOT)), s))
                elif s.lower().startswith("d:/") and not s.lower().startswith(allowed.replace("\\", "/")):
                    abs_hits.append((str(p.relative_to(ROOT)), s))
    if abs_hits:
        errs.append(f"发现跨项目绝对路径: {abs_hits[:5]}")
    # 全量文件清单
    files = sorted(str(p.relative_to(ROOT)).replace("\\", "/") for p in ROOT.rglob("*") if p.is_file())
    summary = {
        "目录数": len(DIRS), "必需文件数": len(REQUIRED), "缺失": errs,
        "知识库条数": len(kb), "场景类别": 6, "规则条数": len(rules),
        "演示场景数": scenes, "评测集条数": len(ev), "迭代记录行数": len(bc),
        "迭代轮次": sorted(rounds_set), "跨项目引用": abs_hits,
        "文件总数": len(files), "文件清单": files,
    }
    (M / "final_check_result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "文件清单"}, ensure_ascii=False, indent=2))
    if errs:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
