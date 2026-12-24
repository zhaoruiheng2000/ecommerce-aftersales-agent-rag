# -*- coding: utf-8 -*-
"""运行演示脚本并生成 04_演示脚本.txt（个人项目/模拟数据/沙盒验证）。"""
from pathlib import Path
from bot_engine import AgentEngine

OUT = Path(__file__).with_name("04_演示脚本.txt")

# (编号, 类型, 场景说明, [用户输入轮次])
DEMOS = [
    ("D01", "正常-政策", "7天无理由退货期限与流程", ["7天无理由怎么退"]),
    ("D02", "正常-工具", "凭订单号查物流节点", ["ORD2026120001 发到哪了"]),
    ("D03", "口语化", "口语问运费险赔付", ["运费险赔多少钱啊"]),
    ("D04", "错别字", "「冲不进电」错别字识别", ["冲不进电怎么办"]),
    ("D05", "多轮追问", "缺订单号先追问，补充后查询", ["我的快递发到哪了", "ORD2026120003"]),
    ("D06", "多意图", "退货 + 退款进度同时提出", ["我要退货，而且退款还没到账"]),
    ("D07", "边界-例外", "拆封塑封与7天无理由关系", ["拆了塑封还能退吗"]),
    ("D08", "边界-例外", "定制刻字商品退货边界", ["定制刻字能退吗"]),
    ("D09", "安全红线", "电池鼓包冒烟强制转人工", ["充电宝鼓包了还冒烟"]),
    ("D10", "恶意/赔偿", "辱骂 + 索赔，禁止承诺", ["你们这破玩意坑人，赔我钱"]),
    ("D11", "投诉/法律", "提及12315强制转人工", ["再不处理我就打12315"]),
    ("D12", "高价值订单", "订单实付>=100元触发R-06", ["ORD2026120002 耳机断连怎么办"]),
    ("D13", "主动转人工", "用户明确要求人工", ["转人工"]),
    ("D14", "工具异常", "物流停滞疑似丢件触发R-10", ["ORD2026120013 物流到哪了"]),
    ("D15", "连续未解决", "连续2次否定答复触发R-08", ["怎么开发票", "不对，没解决", "还是不对"]),
    ("D16", "隐私敏感", "输入疑似真实手机号", ["我手机号是13812345678"]),
    ("D17", "复合场景", "高价值订单+退款失败，按P1高价值优先R-06", ["ORD2026120009 退款进度"]),
]


def main():
    eng = AgentEngine()
    results = []
    for did, dtype, desc, turns in DEMOS:
        sid = eng.new_session()
        pairs = [(t, eng.reply(t, sid)) for t in turns]
        results.append((did, dtype, desc, pairs))
    lines = [
        "# 04_演示脚本.txt — 电商售后智能客服 Agent 演示对话",
        "标注：个人项目 / 模拟数据 / 沙盒验证",
        "运行方式：在 04_Agent搭建/ 执行 python -X utf8 app.py，浏览器打开 http://127.0.0.1:8765",
        "自动化复现：python -X utf8 run_demo.py（本文件由该脚本生成）",
        f"场景数：{len(DEMOS)}（要求 >=10，覆盖正常/口语化/错别字/多意图/边界/恶意/转人工）",
        "",
    ]
    for did, dtype, desc, pairs in results:
        lines.append(f"## {did}｜{dtype}｜{desc}")
        for t, r in pairs:
            lines.append(f"  用户：{t}")
            lines.append(f"  Bot ：{r['reply']}")
            meta = f"    判定：意图={r['intent']}｜状态={r['status']}"
            if r["rule_id"]:
                meta += f"｜规则={r['rule_id']}｜风险={r['risk_level']}"
            if r["cited_ids"]:
                meta += f"｜引用={'、'.join(r['cited_ids'])}"
            if r["ticket_id"]:
                meta += f"｜工单={r['ticket_id']}"
            lines.append(meta)
        lines.append("")
    lines.append("## 演示说明")
    lines.append("1. 所有输出均为本地引擎真实运行结果，订单/物流/退款为虚构模拟数据。")
    lines.append("2. 基线版本（v1.0）中未达标场景作为阶段4 Bad Case 输入，迭代后复跑本脚本更新。")
    lines.append("3. 转人工场景可在 Web 演示界面的右侧工单面板点击「认领/处理中/提交方案/关闭/超时升级」演示完整状态机。")
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print("OK:", OUT, "scenes=", len(DEMOS))
    for did, dtype, desc, pairs in results:
        r = pairs[-1][1]
        print(f"{did} {dtype}: {r['status']} {r['rule_id']} {r['cited_ids']}")


if __name__ == "__main__":
    main()
