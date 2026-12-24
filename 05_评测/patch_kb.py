# -*- coding: utf-8 -*-
"""阶段4 Round3 知识库迭代：为口语问法补充条目关键词（个人项目/模拟数据）。

基线快照：05_评测/snapshots/round0_kb.csv
修改目标：01_调研/01_售后知识库.csv 的「关键词」列，条目编号与政策正文不变。
记录输出：05_评测/snapshots/round3_kb_diff.txt
"""
import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent
KB = BASE.parent / "01_调研" / "01_售后知识库.csv"
DIFF = BASE / "snapshots" / "round3_kb_diff.txt"

PATCH = {
    "KB-RT-002": "拆封,塑封,包装,完好,二次销售,拆了塑封",
    "KB-RT-003": "激活,刻字,定制,拆封,不支持退货,激活了还能退",
    "KB-RT-007": "到付,拒收,垫付运费,快递到付",
    "KB-RT-010": "运费险和无理由,能不能一起,理赔,一起用,同时使用,叠加",
    "KB-TY-001": "运费险,赔多少,首重,保额,怎么赔,运险费怎么赔",
    "KB-TY-002": "运费险过期,时效,几天内,过期,失效,什么时候过期",
    "KB-TY-004": "多次理赔,一次,拆单,几次,能赔几次",
    "KB-TY-005": "换货运费险,换货赔不赔,换货有运费险,换货不赔",
    "KB-TY-010": "运费险和无理由,能不能一起,理赔,一起用,同时使用,叠加",
    "KB-EX-001": "15天换货,质量问题,免费换货",
    "KB-EX-002": "人为损坏,摔了,进水,烧了,摔坏,进水了",
    "KB-EX-003": "照片,视频,凭证,故障证据,拍视频,要视频",
    "KB-EX-006": "破损,压坏,快递损坏,拒收,盒子压坏",
    "KB-EX-007": "换货还是保修,换新,保修期内,换还是修,过15天",
    "KB-EX-008": "退货地址,寄到哪里,退回哪里,寄到,哪个地址",
    "KB-EX-010": "仅退款,不退货只退钱,只退款,没发货只退款",
    "KB-EX-012": "定制,刻字,退不了,定制商品质量",
    "KB-FA-001": "多久发货,48小时,现货,什么时候发,发或要多久,什么时候发出",
    "KB-FA-004": "不发货,超时,取消订单,催发,超过承诺时间",
    "KB-RF-001": "退到哪,原路退回,支付宝,微信,银行卡,哪个账户",
    "KB-RF-002": "多久到账,退款进度,还没到账,钱啥时候退回来,啥时候退",
    "KB-RF-005": "退多少钱,优惠券,退款少了吗,分摊规则",
    "KB-IN-002": "多久开票,发票什么时候给,邮箱,开出来,开具,多久开具,开具时限",
    "KB-IN-006": "在哪开发票,怎么申请发票,申请入口,在哪里申请开票,在哪里开票,开票入口,开票",
    "KB-IN-008": "赠品发票,运费发票,保险发票,单独开发票",
    "KB-FL-001": "充不进电,充不了电,没反应,交叉验证,更换插座",
    "KB-FL-006": "充电宝没电,充不了手机,不输出,不放电",
    "KB-FL-007": "发热,发烫,烫手,温度高,有点发热,正常发热,温升",
    "KB-WY-004": "保修凭证,订单号,没有订单号,寄修凭证",
    "KB-WY-010": "换货还是保修,15天后坏了,超过15天,保修与15天换货",
}

with (BASE / "snapshots" / "round0_kb.csv").open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
    fields = list(rows[0].keys())

lines = ["# Round3 知识库关键词迭代差异（条目编号与政策正文不变）", ""]
for r in rows:
    kid = r["条目编号"]
    if kid in PATCH:
        old = r["关键词"]
        new = PATCH[kid]
        lines.append(f"{kid}: {old}  ==>  {new}")
        r["关键词"] = new
        r["版本"] = "v1.1"
with KB.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
DIFF.write_text("\n".join(lines), encoding="utf-8")
print("OK patched:", len(PATCH), "rows total:", len(rows))
