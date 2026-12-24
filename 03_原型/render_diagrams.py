# -*- coding: utf-8 -*-
"""生成会话流程图.png 与 人工工作台原型.png（个人项目/模拟数据）。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = "C:/Windows/Fonts/msyh.ttc"
f_title = ImageFont.truetype(FONT, 26)
f_sub = ImageFont.truetype(FONT, 16)
f_body = ImageFont.truetype(FONT, 17)
f_small = ImageFont.truetype(FONT, 14)
f_bold = ImageFont.truetype(FONT, 18)

NAVY = (30, 58, 95)
BLUE = (37, 99, 235)
LIGHT = (239, 246, 255)
GREEN = (22, 163, 74)
LGREEN = (236, 253, 245)
ORANGE = (217, 119, 6)
LORANGE = (255, 247, 237)
RED = (220, 38, 38)
LRED = (254, 242, 242)
GRAY = (107, 114, 128)
BORDER = (203, 213, 225)
BG = (255, 255, 255)


def box(d, x, y, w, h, text, fill=LIGHT, outline=BLUE, font=f_body, radius=10, dashed=False):
    d.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=fill, outline=outline, width=2)
    bbox = d.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    d.text((x + (w - tw) / 2, y + (h - th) / 2 - 3), text, font=font, fill=NAVY)


def arrow(d, x1, y1, x2, y2, color=GRAY, label=None, lx=None, ly=None):
    d.line([x1, y1, x2, y2], fill=color, width=2)
    # arrowhead
    if abs(y2 - y1) >= abs(x2 - x1):
        s = 1 if y2 > y1 else -1
        d.polygon([(x2, y2), (x2 - 6, y2 - 10 * s), (x2 + 6, y2 - 10 * s)], fill=color)
    else:
        s = 1 if x2 > x1 else -1
        d.polygon([(x2, y2), (x2 - 10 * s, y2 - 6), (x2 - 10 * s, y2 + 6)], fill=color)
    if label:
        d.text((lx if lx is not None else x2 + 8, ly if ly is not None else (y1 + y2) / 2 - 10),
               label, font=f_small, fill=color)


def flow_diagram():
    W, H = 1320, 1580
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.text((40, 24), "电商售后智能客服 Agent — 会话与转人工闭环流程图", font=f_title, fill=NAVY)
    d.text((40, 62), "个人项目 / 模拟数据 / 沙盒验证   |   对应 02_会话流程图.txt（Mermaid 源码）", font=f_sub, fill=GRAY)

    # 顶部
    box(d, 460, 105, 400, 60, "用户消息输入", fill=LIGHT, outline=BLUE)
    arrow(d, 660, 165, 660, 215)
    box(d, 400, 215, 520, 70, "P0/P1/P2 转人工规则命中？", fill=LORANGE, outline=ORANGE)

    # 左列：转人工链路
    left = [
        (300, 70, "共情/安全提示 + 冻结会话快照", LRED, RED),
        (410, 70, "TRIGGERED 触发：创建工单", LRED, RED),
        (520, 70, "NOTIFIED 通知：推送人工工作台", LRED, RED),
        (630, 70, "CLAIMED 认领", LORANGE, ORANGE),
        (740, 70, "PROCESSING 处理中", LORANGE, ORANGE),
        (850, 70, "PENDING_VERIFY 待验证", LORANGE, ORANGE),
        (960, 70, "CLOSED 关闭（确认/24h超时）", LGREEN, GREEN),
        (1100, 70, "ESCALATED 超时升级 → 值班主管", LRED, RED),
    ]
    for y, h, t, f, o in left:
        box(d, 80, y, 480, h, t, fill=f, outline=o)
    for i in range(6):
        arrow(d, 320, left[i][0] + left[i][1], 320, left[i + 1][0], color=RED)
    # 待验证未解决回退到处理中
    d.line([560, 885, 610, 885, 610, 775, 562, 775], fill=ORANGE, width=2)
    d.polygon([(560, 775), (572, 769), (572, 781)], fill=ORANGE)
    d.text((570, 830), "未解决重开", font=f_small, fill=ORANGE)
    # 超时升级：从 NOTIFIED 绕行至 ESCALATED
    d.line([560, 555, 640, 555, 640, 1135, 562, 1135], fill=RED, width=2)
    d.polygon([(560, 1135), (572, 1129), (572, 1141)], fill=RED)
    d.text((575, 990), "超时未认领/处理", font=f_small, fill=RED)
    # 分叉线
    d.line([400, 250, 320, 250, 320, 300], fill=RED, width=2)
    d.polygon([(320, 300), (314, 288), (326, 288)], fill=RED)
    d.text((90, 264), "是：命中 P0/P1/P2", font=f_small, fill=RED)

    # 右列：自助链路
    right = [
        (300, 65, "意图分类：6类主意图 + 其他", LIGHT, BLUE),
        (410, 65, "工具型？物流查询 / 退款进度", LIGHT, BLUE),
        (520, 65, "订单号有效？", LORANGE, ORANGE),
        (630, 65, "多轮追问订单号（最多2次）", LORANGE, ORANGE),
        (740, 65, "调用模拟工具 query_order / logistics / refund", LIGHT, BLUE),
        (850, 65, "返回结构化结果 + 引用相关条目", LGREEN, GREEN),
        (970, 65, "知识型：RAG 检索 01_售后知识库.csv（82条）", LIGHT, BLUE),
        (1080, 65, "最高得分 >= 0.28 ？", LORANGE, ORANGE),
        (1190, 65, "兜底话术 + 未解决计数 +1", LORANGE, ORANGE),
        (1300, 65, "回复用户，继续会话", LGREEN, GREEN),
        (1410, 65, "未解决计数 >= 2 → 转人工建单", LRED, RED),
    ]
    for y, h, t, f, o in right:
        box(d, 740, y, 520, h, t, fill=f, outline=o)
    arrow(d, 1000, 365, 1000, 410)
    arrow(d, 1000, 475, 1000, 520)
    arrow(d, 1000, 585, 1000, 630, color=ORANGE)
    arrow(d, 1000, 695, 1000, 740)
    arrow(d, 1000, 805, 1000, 850)
    arrow(d, 1000, 915, 1000, 970)
    arrow(d, 1000, 1035, 1000, 1080)
    arrow(d, 1000, 1145, 1000, 1190, color=ORANGE)
    arrow(d, 1000, 1255, 1000, 1300)
    arrow(d, 1000, 1365, 1000, 1410, color=RED)
    # 分叉线
    d.line([920, 250, 1000, 250, 1000, 300], fill=BLUE, width=2)
    d.polygon([(1000, 300), (994, 288), (1006, 288)], fill=BLUE)
    d.text((940, 258), "否", font=f_small, fill=BLUE)
    # 右侧说明（置于框间空白）
    d.text((760, 378), "是 → 工具型（缺号则追问）；否 → 知识型 RAG", font=f_small, fill=BLUE)
    d.text((760, 1152), "是 → 带【依据：KB-XXX-XXX】答复", font=f_small, fill=GREEN)
    d.text((760, 1262), "否 → 兜底话术，禁止硬答", font=f_small, fill=ORANGE)
    # 回连到左列转人工建单
    d.line([560, 1442, 680, 1442, 680, 445, 562, 445], fill=RED, width=2)
    d.polygon([(560, 445), (572, 439), (572, 451)], fill=RED)
    d.text((566, 1300), "连续失败/缺单号>=2", font=f_small, fill=RED)

    d.text((40, 1520), "注：所有阈值与SLA为个人项目模拟配置；状态机详见 02_转人工状态机.txt；规则详见 02_转人工规则表.csv", font=f_small, fill=GRAY)
    out = ROOT / "02_PRD" / "02_会话流程图.png"
    im.save(out)
    print("OK:", out)


def workbench_proto():
    W, H = 1600, 980
    im = Image.new("RGB", (W, H), (245, 247, 250))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 70], fill=NAVY)
    d.text((28, 20), "人工工作台原型 · 电商售后转人工工单闭环", font=f_title, fill=(255, 255, 255))
    d.text((880, 28), "个人项目 / 模拟数据 / 沙盒验证", font=f_sub, fill=(203, 213, 225))

    # 顶部筛选与指标条
    d.rounded_rectangle([20, 88, 1580, 150], radius=8, fill=BG, outline=BORDER, width=2)
    tabs = ["待认领 (3)", "处理中 (2)", "待验证 (1)", "已关闭 (5)", "已升级 (1)"]
    x = 40
    for i, t in enumerate(tabs):
        w = 150
        d.rounded_rectangle([x, 100, x + w, 138], radius=6, fill=LIGHT if i == 0 else (248, 250, 252), outline=BLUE if i == 0 else BORDER)
        d.text((x + 18, 110), t, font=f_small, fill=NAVY if i == 0 else GRAY)
        x += w + 12
    d.text((900, 110), "SLA 监控：P0 加急 30min  |  P1/P2 30min  |  超时自动升级", font=f_small, fill=ORANGE)

    # 左：工单队列
    d.rounded_rectangle([20, 168, 330, 755], radius=8, fill=BG, outline=BORDER, width=2)
    d.text((36, 182), "① 工单队列", font=f_bold, fill=NAVY)
    tickets = [
        ("TK-20261224-0001", "P0 高 | R-02 投诉12315", "待认领 · SLA 24min", LRED),
        ("TK-20261224-0002", "P1 中 | R-06 高价值订单", "待认领 · SLA 27min", LORANGE),
        ("TK-20261224-0003", "P2 普通 | R-08 连续2次未解决", "处理中 · AGENT-01", LIGHT),
        ("TK-20261224-0004", "P0 高 | R-03 电池鼓包", "已升级 · 值班主管", LRED),
        ("TK-20261224-0005", "P2 普通 | R-07 用户主动人工", "待验证 · AGENT-02", LGREEN),
    ]
    y = 222
    for tid, desc, st, col in tickets:
        d.rounded_rectangle([34, y, 316, y + 92], radius=6, fill=col, outline=BORDER)
        d.text((46, y + 10), tid, font=f_small, fill=NAVY)
        d.text((46, y + 36), desc, font=f_small, fill=NAVY)
        d.text((46, y + 62), st, font=f_small, fill=GRAY)
        y += 104

    # 中：会话记录 + 用户信息
    d.rounded_rectangle([348, 168, 1010, 755], radius=8, fill=BG, outline=BORDER, width=2)
    d.text((364, 182), "② 会话记录（选中 TK-20261224-0001）", font=f_bold, fill=NAVY)
    d.rounded_rectangle([364, 216, 994, 268], radius=6, fill=LIGHT, outline=BORDER)
    d.text((378, 226), "用户信息（脱敏）：U-1001 | 手机 ****1234 | 城市：深圳（模拟）", font=f_small, fill=NAVY)
    d.text((378, 246), "订单：ORD2026120001 | 实付 89.00元 | 商品：65W 充电头（模拟）", font=f_small, fill=NAVY)
    msgs = [
        ("用户 17:40", "这充电头充不了电，换了个线还是不行", LIGHT, BLUE),
        ("Bot 17:40", "建议交叉验证插座与线材…【依据：KB-FL-001】", (248, 250, 252), BORDER),
        ("用户 17:41", "试过了还是不行，你们这破玩意坑人吧", LIGHT, BLUE),
        ("Bot 17:41", "理解您的着急…【依据：KB-FL-001】，已为您登记未解决", (248, 250, 252), BORDER),
        ("用户 17:42", "再不处理我就打12315投诉你们！", LRED, RED),
        ("Bot 17:42", "【触发 R-02 投诉与法律威胁 / P0】已冻结会话并创建工单 TK-20261224-0001", LRED, RED),
    ]
    y = 282
    for who, txt, col, ol in msgs:
        d.rounded_rectangle([364, y, 994, y + 62], radius=6, fill=col, outline=ol)
        d.text((378, y + 8), who, font=f_small, fill=NAVY)
        d.text((378, y + 30), txt, font=f_small, fill=NAVY)
        y += 72

    # 右：工单详情与快捷话术
    d.rounded_rectangle([1028, 168, 1580, 755], radius=8, fill=BG, outline=BORDER, width=2)
    d.text((1044, 182), "③ 工单详情与操作", font=f_bold, fill=NAVY)
    fields = [
        "工单编号：TK-20261224-0001   状态：NOTIFIED",
        "触发规则：R-02 投诉与法律威胁   风险：P0（加急）",
        "意图：COMPLAINT   引用条目：KB-FL-001",
        "SLA 截止：2026-12-24 18:15（模拟）",
        "操作：[认领] [提交方案] [关闭] [超时升级]",
    ]
    y = 222
    for t in fields:
        d.rounded_rectangle([1044, y, 1564, y + 40], radius=5, fill=(248, 250, 252), outline=BORDER)
        d.text((1056, y + 11), t, font=f_small, fill=NAVY)
        y += 48
    d.text((1044, 482), "④ 快捷话术（无赔付/定责承诺）", font=f_bold, fill=NAVY)
    scripts = [
        "Q-01 安抚接入：已看到对话，接下来由我核实处理",
        "Q-02 需要凭证：请提供订单号与故障照片/视频",
        "Q-04 安全类：请立即停止使用并断开电源",
        "Q-05 不可承诺：赔付需核实后由专员回复",
        "Q-06 结束确认：问题是否已解决，确认后关闭工单",
    ]
    y = 520
    for t in scripts:
        d.rounded_rectangle([1044, y, 1564, y + 38], radius=5, fill=LGREEN, outline=GREEN)
        d.text((1056, y + 10), t, font=f_small, fill=NAVY)
        y += 44

    # 底部：指标看板
    d.rounded_rectangle([20, 775, 1580, 958], radius=8, fill=BG, outline=BORDER, width=2)
    d.text((36, 790), "⑤ 指标看板（口径见 01_指标口径.txt；结果用【】占位，仅沙盒验证）", font=f_bold, fill=NAVY)
    cards = [
        ("首轮解决率", "【__%】", "n=【__】 应自助样本"),
        ("转人工准确率", "【__%】", "n=【__】 应转人工样本"),
        ("知识引用准确率", "【__%】", "n=【__】 知识型样本"),
        ("转人工率", "【__%】", "n=【100】 全量样本"),
        ("误触发率", "【__%】", "n=【__】 应自助样本"),
        ("平均响应时长", "【__ ms】", "n=【100】 本地单线程"),
    ]
    x = 36
    for name, val, sub in cards:
        d.rounded_rectangle([x, 834, x + 240, 940], radius=8, fill=LIGHT, outline=BLUE)
        d.text((x + 16, 846), name, font=f_small, fill=GRAY)
        d.text((x + 16, 872), val, font=f_title, fill=NAVY)
        d.text((x + 16, 912), sub, font=f_small, fill=GRAY)
        x += 256

    out = ROOT / "03_原型" / "03_人工工作台原型.png"
    im.save(out)
    print("OK:", out)


if __name__ == "__main__":
    flow_diagram()
    workbench_proto()
