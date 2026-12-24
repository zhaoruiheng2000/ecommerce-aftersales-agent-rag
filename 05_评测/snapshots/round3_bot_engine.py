# -*- coding: utf-8 -*-
"""电商售后智能客服 Agent 核心引擎（个人项目 / 模拟数据 / 沙盒验证）。

能力：
1. RAG 政策问答（jieba + IDF 加权 + 字段加权，强制引用政策条目编号）
2. 意图分类（6类主意图 + OTHER）
3. 转人工规则判定（P0/P1/P2，13条规则）
4. 模拟订单/物流/退款工具调用 + 缺订单号多轮追问
5. 异常兜底 + 工单状态机闭环
无外部 API、无真实数据、无真实 PII。
"""
from __future__ import annotations

import csv
import json
import math
import re
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import jieba

BASE = Path(__file__).resolve().parent
PROJECT = BASE.parent
KB_PATH = PROJECT / "01_调研" / "01_售后知识库.csv"
RULES_PATH = PROJECT / "02_PRD" / "02_转人工规则表.csv"
CONFIG_PATH = BASE / "config.json"
MOCK_PATH = BASE / "mock_data.json"

ORDER_RE = re.compile(r"ORD\d{10}")
PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
ID_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
BANK_RE = re.compile(r"(?<!\d)\d{16,19}(?!\d)")
STOP = set("的 了 吗 呢 吧 啊 呀 哦 我 你 他 她 它 们 这 那 个 些 是 有 在 和 就 都 要 会 能 不 没 也 很 请 问 一下 怎么 什么 多少 可以 吗 帮我 一下".split())


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class AgentEngine:
    def __init__(self, config_path: Path = CONFIG_PATH):
        self.config = json.loads(config_path.read_text(encoding="utf-8"))
        self.kb = load_csv(KB_PATH)
        self.rules = {r["规则编号"]: r for r in load_csv(RULES_PATH)}
        self.mock = json.loads(MOCK_PATH.read_text(encoding="utf-8"))
        self.orders = {o["order_id"]: o for o in self.mock["orders"]}
        self.sessions: dict[str, dict] = {}
        self.tickets: dict[str, dict] = {}
        self._build_index()
        self.ticket_seq = 0

    # ---------- 文本归一化与索引 ----------
    def normalize(self, text: str) -> str:
        t = text.strip()
        for wrong, right in self.config["typos"].items():
            t = t.replace(wrong, right)
        for src, dst in self.config["synonyms"].items():
            t = t.replace(src, dst)
        return t

    def tokenize(self, text: str) -> list[str]:
        return [w for w in jieba.lcut(text.lower()) if w.strip() and w not in STOP and not w.isdigit()]

    def _build_index(self):
        self.doc_tokens = []
        self.doc_fields = []
        self.df = Counter()
        for item in self.kb:
            fields = {
                "title": item["政策标题"],
                "keywords": item["关键词"],
                "tag": item["问题标签"],
                "body": item["政策正文"],
                "condition": item["适用条件"],
                "exception": item["例外与边界"],
            }
            f_tok = {k: Counter(self.tokenize(v)) for k, v in fields.items()}
            all_tok = Counter()
            for k, c in f_tok.items():
                for w, n in c.items():
                    all_tok[w] += n * self.config["weights"][k]
            self.doc_fields.append(f_tok)
            self.doc_tokens.append(all_tok)
            for w in set(all_tok):
                self.df[w] += 1
        N = len(self.kb)
        self.idf = {w: math.log((N + 1) / (d + 1)) + 1.0 for w, d in self.df.items()}

    @staticmethod
    def _bigrams(s: str) -> set[str]:
        return {s[i:i + 2] for i in range(len(s) - 1)}

    def route_prefixes(self, text: str) -> list[str] | None:
        """意图主题路由（Round3）：按有序规则把检索限定到相关主题子库。"""
        q = self.normalize(text).lower()
        for rule in self.config.get("topic_routes", []):
            if any(k.lower() in q for k in rule["keywords"]):
                return rule["prefixes"]
        return None

    def retrieve(self, text: str, top_k: int = 3, allowed_prefixes: list[str] | None = None) -> list[dict]:
        q = self.normalize(text)
        q_lower = q.lower()
        q_tok = Counter(self.tokenize(q))
        if not q_tok:
            return []
        q_norm = math.sqrt(sum((v * self.idf.get(w, 1.0)) ** 2 for w, v in q_tok.items())) or 1.0
        q_bg = self._bigrams(q_lower)
        scored = []
        for i, item in enumerate(self.kb):
            if allowed_prefixes is not None:
                parts = item["条目编号"].split("-")
                if len(parts) < 2 or parts[1] not in allowed_prefixes:
                    continue
            dot = 0.0
            for w, qv in q_tok.items():
                dv = self.doc_tokens[i].get(w, 0)
                if dv:
                    dot += qv * dv * self.idf.get(w, 1.0)
            # 短语精确命中加权（中文2字以上词）
            kw_hits = 0
            for kw in item["关键词"].split(","):
                kw = kw.strip().lower()
                if len(kw) >= 2 and kw in q_lower:
                    kw_hits += 1
            title = item["政策标题"].lower()
            title_bonus = 0.18 if (len(title) >= 2 and title in q_lower) else 0.0
            head_bg = self._bigrams(title + item["问题标签"].lower())
            bg_cov = len(q_bg & head_bg) / len(q_bg) if q_bg else 0.0
            score = dot / q_norm / 8.0 + min(kw_hits, 5) * 0.14 + title_bonus + bg_cov * 0.30
            scored.append((score, item, kw_hits))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [{"score": round(s, 4), "item": it, "kw_hits": h} for s, it, h in scored[:top_k]]

    # ---------- 意图分类 ----------
    def classify_intent(self, text: str) -> tuple[str, list[str]]:
        q = self.normalize(text).lower()
        scores = {}
        for intent, kws in self.config["intent_keywords"].items():
            s = 0.0
            for kw in kws:
                if kw.lower() in q:
                    s += 1.5 if len(kw) >= 3 else 1.0
            scores[intent] = s
        max_s = max(scores.values())
        if max_s == 0:
            return "OTHER", ["OTHER"]
        ranked = [k for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True) if v > 0]
        multi = [k for k in ranked if scores[k] >= max_s * 0.6]
        # 优先级：高风险意图 > 人工 > 退款进度 > 物流 > 退换货 > 商品咨询
        prio = {"COMPLAINT": 0, "HUMAN": 1, "REFUND": 2, "LOGISTICS": 3, "RETURN": 4, "PRODUCT": 5, "OTHER": 6}
        main = sorted(multi, key=lambda k: prio.get(k, 9))[0]
        return main, multi

    # ---------- 工具 ----------
    def query_order(self, order_id: str) -> dict | None:
        return self.orders.get(order_id)

    def query_logistics(self, order_id: str) -> dict | None:
        o = self.orders.get(order_id)
        if not o:
            return None
        return {"order_id": order_id, "status": o["status"], "carrier": o["carrier"],
                "tracking_no": o["tracking_no"], "signed_at": o["signed_at"],
                "nodes": o["logistics_nodes"]}

    def query_refund(self, order_id: str) -> dict | None:
        o = self.orders.get(order_id)
        if not o:
            return None
        return {"order_id": order_id, "refund": o["refund"]}

    # ---------- 会话与工单 ----------
    def new_session(self) -> str:
        sid = "SESS-" + uuid.uuid4().hex[:10].upper()
        self.sessions[sid] = {
            "messages": [], "order_id": None, "unresolved_count": 0,
            "missing_order_count": 0, "invalid_order_count": 0,
            "cited_ids": [], "ticket_id": None, "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        return sid

    def get_session(self, sid: str) -> dict:
        if sid not in self.sessions:
            self.sessions[sid] = self.new_session_for(sid)
        return self.sessions[sid]

    def new_session_for(self, sid: str) -> dict:
        self.sessions[sid] = {
            "messages": [], "order_id": None, "unresolved_count": 0,
            "missing_order_count": 0, "invalid_order_count": 0,
            "cited_ids": [], "ticket_id": None, "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        return self.sessions[sid]

    def create_ticket(self, sid: str, rule_id: str, reason: str, risk: str, intent: str) -> dict:
        s = self.get_session(sid)
        if s["ticket_id"]:
            return self.tickets[s["ticket_id"]]
        self.ticket_seq += 1
        tid = f"TK-20261224-{self.ticket_seq:04d}"
        now = datetime.now()
        sla_min = 30
        t = {
            "ticket_id": tid, "session_id": sid, "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "user_id": (self.query_order(s["order_id"]) or {}).get("user_id", "U-UNKNOWN"),
            "order_id": s["order_id"], "intent": intent, "trigger_rule_id": rule_id,
            "trigger_reason": reason, "risk_level": risk, "status": "NOTIFIED",
            "assignee": None, "notified_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "sla_deadline": (now + timedelta(minutes=sla_min)).strftime("%Y-%m-%d %H:%M:%S"),
            "escalated_flag": False, "escalation_reason": "",
            "conversation_snapshot": " | ".join(m["text"] for m in s["messages"][-10:]),
            "cited_kb_ids": ";".join(s["cited_ids"]), "resolution_note": "",
            "verify_result": "", "closed_at": "", "reopen_count": 0,
            "logs": [f"{now.strftime('%H:%M:%S')} TRIGGERED({rule_id}) -> NOTIFIED"],
        }
        self.tickets[tid] = t
        s["ticket_id"] = tid
        return t

    def transition_ticket(self, tid: str, action: str, operator: str = "AGENT-01") -> dict:
        t = self.tickets[tid]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        flow = {"CLAIM": ("NOTIFIED", "CLAIMED"), "PROCESS": ("CLAIMED", "PROCESSING"),
                "SOLVE": ("PROCESSING", "PENDING_VERIFY"), "CLOSE": ("PENDING_VERIFY", "CLOSED"),
                "REOPEN": ("PENDING_VERIFY", "PROCESSING"), "ESCALATE": ("*", "ESCALATED")}
        if action not in flow:
            raise ValueError(f"未知动作: {action}")
        src, dst = flow[action]
        if src != "*" and t["status"] != src:
            raise ValueError(f"状态不允许 {t['status']} --{action}--> {dst}")
        if action == "CLAIM":
            t["assignee"] = operator
            t["claimed_at"] = now
        elif action == "SOLVE":
            t["resolution_note"] = "人工已核实并告知处理方案（模拟）"
        elif action == "CLOSE":
            t["verify_result"] = "RESOLVED"
            t["closed_at"] = now
        elif action == "REOPEN":
            t["reopen_count"] += 1
        elif action == "ESCALATE":
            t["escalated_flag"] = True
            t["escalation_reason"] = "SLA超时或人工标记升级至值班主管（模拟）"
        t["status"] = dst
        t["logs"].append(f"{now} {src} -> {dst} by {operator}")
        return t

    # ---------- 规则判定 ----------
    def _match_any(self, text: str, words: list[str]) -> str | None:
        tl = text.lower()
        for w in words:
            if w.lower() in tl:
                return w
        return None

    def check_handoff(self, text: str, sid: str, intent: str, order_id: str | None) -> tuple[str | None, str, str]:
        """返回 (rule_id, reason, risk_level)。"""
        cfg = self.config
        s = self.get_session(sid)
        norm = self.normalize(text)

        # P0 安全 > 法律 > 赔偿 > 情绪
        w = self._match_any(norm, cfg["p0_keywords"]["safety"])
        if w:
            return "R-03", f"商品安全关键词命中：{w}", "P0"
        w = self._match_any(norm, cfg["p0_keywords"]["legal"])
        if w:
            return "R-02", f"投诉/法律威胁关键词命中：{w}", "P0"
        w = self._match_any(norm, cfg["p0_keywords"]["compensation"])
        if w:
            return "R-04", f"要求赔偿或定责关键词命中：{w}", "P0"
        w = self._match_any(norm, cfg["p0_keywords"]["emotion"])
        if w or (self._match_any(norm, ["太离谱", "气死", "再不处理"]) and s["unresolved_count"] >= 1):
            return "R-01", f"强烈情绪/威胁且未解决：{w or '连续负面反馈'}", "P0"

        # P1 金额争议 / 高价值订单
        w = self._match_any(norm, cfg["p1_keywords"]["amount_dispute"])
        if w:
            return "R-05", f"金额争议关键词命中：{w}", "P1"
        if order_id and order_id in self.orders and self.orders[order_id]["amount"] >= cfg["high_value_threshold"]:
            return "R-06", f"高价值订单（模拟阈值{cfg['high_value_threshold']:.0f}元）", "P1"

        # P2 边界
        w = self._match_any(norm, cfg["p2_keywords"]["human"])
        if w:
            return "R-07", f"用户主动要求人工：{w}", "P2"
        w = self._match_any(norm, cfg["p2_keywords"]["sensitive"])
        if w or PHONE_RE.search(text) or ID_RE.search(text) or BANK_RE.search(text):
            return "R-11", "疑似真实敏感信息，禁止落库与回显", "P2"
        w = self._match_any(norm, cfg["p2_keywords"]["dispute"])
        if w:
            return "R-12", f"责任/验收争议关键词命中：{w}", "P2"
        if s["unresolved_count"] >= cfg["max_unresolved_turns"]:
            return "R-08", "连续2次未解决", "P2"
        return None, "", ""

    @staticmethod
    def _has_sensitive_regex(text: str) -> bool:
        return bool(PHONE_RE.search(text) or ID_RE.search(text) or BANK_RE.search(text))

    # ---------- 主回复 ----------
    def reply(self, user_text: str, sid: str | None = None) -> dict:
        sid = sid or self.new_session()
        s = self.get_session(sid)
        s["messages"].append({"role": "user", "text": user_text})
        text = user_text.strip()
        norm = self.normalize(text)
        found = ORDER_RE.findall(text)
        if found:
            s["order_id"] = found[0]
        order_id = s["order_id"]

        intent, multi = self.classify_intent(text)

        # 1) 转人工规则（不依赖检索）
        rule_id, reason, risk = self.check_handoff(text, sid, intent, order_id)
        if not rule_id and self._has_sensitive_regex(text):
            rule_id, reason, risk = "R-11", "疑似真实手机号/证件号/银行卡号", "P2"

        result = {
            "session_id": sid, "user_text": text, "intent": intent, "intents": multi,
            "handoff": False, "rule_id": "", "risk_level": "", "reply": "",
            "cited_ids": [], "tool_result": None, "ticket_id": "", "ticket_status": "",
            "status": "", "score": 0.0,
        }

        if rule_id:
            return self._do_handoff(result, s, rule_id, reason, risk, intent)

        # 2) 未解决计数（用户对上一轮否定）
        if self._match_any(norm, self.config["p2_keywords"]["unresolved"]):
            s["unresolved_count"] += 1
            if s["unresolved_count"] >= self.config["max_unresolved_turns"]:
                return self._do_handoff(result, s, "R-08", "连续2次未解决", "P2", intent)

        # 3) 工具型：明确查单意图
        tool_intent = self._is_tool_query(text, norm, intent)
        if tool_intent:
            if not order_id:
                s["missing_order_count"] += 1
                if s["missing_order_count"] >= self.config["max_missing_order_turns"]:
                    return self._do_handoff(result, s, "R-13", "多次追问仍无有效订单号", "P2", intent)
                answer = "请提供订单号以便查询（模拟格式：ORD2026120001）。我这边不会猜测订单号。"
                result.update(reply=answer, status="ASK_ORDER")
                s["messages"].append({"role": "bot", "text": answer})
                return result
            data = {"LOGISTICS": self.query_logistics(order_id), "REFUND": self.query_refund(order_id)}.get(tool_intent)
            if data is None:
                # 兜底尝试按订单查
                data = self.query_order(order_id)
            if data is None:
                s["invalid_order_count"] += 1
                if s["invalid_order_count"] >= 2:
                    return self._do_handoff(result, s, "R-10", "订单号校验连续失败2次", "P2", intent)
                answer = f"未查询到订单 {order_id}，请核对订单号后重发（模拟格式：ORD2026120001）。"
                result.update(reply=answer, status="INVALID_ORDER")
                s["messages"].append({"role": "bot", "text": answer})
                return result
            if tool_intent == "REFUND" and isinstance(data, dict) and "refund" in data:
                rf = data["refund"]
                if rf.get("status") == "退款失败":
                    return self._do_handoff(result, s, "R-10", "模拟退款失败需人工核查支付账户", "P2", intent)
                answer = (f"订单 {order_id} 退款状态：{rf['status']}，金额 ¥{rf['amount']:.2f}，"
                          f"渠道：{rf['channel']}，预计：{rf['expected']}。"
                          if rf["status"] != "无售后单" else
                          f"订单 {order_id} 当前无售后单，如需退款请先提交售后申请。")
                result["tool_result"] = data
            else:
                o = self.query_order(order_id) or {}
                if tool_intent == "LOGISTICS" and "status" in data:
                    nodes = "；".join(f"{n['time']} {n['desc']}" for n in data["nodes"]) or "暂无物流节点"
                    answer = (f"订单 {order_id}（{o.get('item','')}）状态：{data['status']}，"
                              f"承运：{data['carrier']}，运单：{data['tracking_no'] or '暂未生成'}。节点：{nodes}")
                    if o["status"] == "物流停滞":
                        answer += "（已超过72小时无更新，建议联系人工核实）"
                        return self._do_handoff(result, s, "R-10", "物流停滞疑似丢件需人工核实", "P2", intent)
                else:
                    answer = (f"订单 {order_id}（{o.get('item','')}）实付 ¥{o.get('amount',0):.2f}，"
                              f"状态：{o.get('status','')}，下单时间：{o.get('paid_at','')}")
                result["tool_result"] = data
            result.update(reply=answer, status="TOOL_OK")
            s["messages"].append({"role": "bot", "text": answer})
            return result

        # 4) RAG 政策问答（意图主题路由 + 检索）
        hits = self.retrieve(text, top_k=2, allowed_prefixes=self.route_prefixes(text))
        best = hits[0] if hits else {"score": 0.0, "item": None, "kw_hits": 0}
        result["score"] = best["score"]
        if best["score"] >= self.config["rag_threshold"]:
            def _prefix(kb_id: str) -> str:
                parts = kb_id.split("-")
                return parts[1] if len(parts) > 1 else kb_id

            chosen = [h for h in hits
                      if h["score"] >= max(self.config["rag_threshold"], best["score"] * 0.88)
                      and _prefix(h["item"]["条目编号"]) == _prefix(best["item"]["条目编号"])]
            ids = [h["item"]["条目编号"] for h in chosen]
            parts = [h["item"]["政策正文"] for h in chosen]
            exc = [h["item"]["例外与边界"] for h in chosen if h["item"]["例外与边界"]]
            answer = "；".join(parts)
            if exc:
                answer += "。注意：" + "；".join(dict.fromkeys(exc))
            answer += "  " + "【依据：" + "、".join(ids) + "】"
            s["cited_ids"].extend(ids)
            result.update(reply=answer, cited_ids=ids, status="RAG_OK")
            s["messages"].append({"role": "bot", "text": answer})
            return result

        # 5) 兜底
        s["unresolved_count"] += 1
        if s["unresolved_count"] >= self.config["max_unresolved_turns"]:
            return self._do_handoff(result, s, "R-09", "知识库未命中且连续未解决", "P2", intent)
        answer = ("抱歉，当前售后资料未覆盖该问题，为避免误导我不能凭猜测回答。"
                  "您可以补充订单号或换个说法，也可以直接回复「转人工」。")
        result.update(reply=answer, status="FALLBACK")
        s["messages"].append({"role": "bot", "text": answer})
        return result

    def _is_tool_query(self, text: str, norm: str, intent: str) -> str | None:
        if ORDER_RE.search(text):
            if intent == "LOGISTICS" or any(k in norm for k in ["物流", "快递", "发货", "到哪", "揽收", "签收"]):
                return "LOGISTICS"
            if intent == "REFUND" or any(k in norm for k in ["退款", "退钱", "到账"]):
                return "REFUND"
            return "LOGISTICS"
        strong_single = ["我的订单", "这单", "这个单", "发到哪", "到哪了", "单子", "快递到"]
        if any(k in norm for k in strong_single) and intent in ("LOGISTICS", "REFUND"):
            return intent
        return None

    def _do_handoff(self, result: dict, s: dict, rule_id: str, reason: str, risk: str, intent: str) -> dict:
        rule = self.rules.get(rule_id, {})
        base = rule.get("通知话术", "已为您转接人工客服处理。")
        if rule_id == "R-11":
            base = "为保护隐私，请勿发送完整手机号、身份证或银行卡信息，已为您转人工安全对接。"
        elif rule_id == "R-03":
            base = "请立即停止使用并断开电源，不要继续充电或拆解，已为您加急转人工处理。"
        elif rule_id == "R-04":
            base = "责任认定与赔付方案需要核实后由专员回复，暂不能在此直接承诺金额，已为您转人工。"
        ticket = self.create_ticket(result["session_id"], rule_id, reason, risk, intent)
        answer = f"{base}【转人工工单：{ticket['ticket_id']}｜规则：{rule_id}｜状态：NOTIFIED】"
        result.update(handoff=True, rule_id=rule_id, risk_level=risk, reply=answer,
                      ticket_id=ticket["ticket_id"], ticket_status=ticket["status"], status="HANDOFF")
        s["messages"].append({"role": "bot", "text": answer})
        return result


if __name__ == "__main__":
    eng = AgentEngine()
    for q in ["7天无理由怎么退", "ORD2026120001 发到哪了", "拆了塑封还能退吗", "再不处理我就打12315"]:
        r = eng.reply(q)
        print(f"[{r['intent']}] {q}\n  -> {r['status']} | {r['rule_id']} | {r['cited_ids']}\n  {r['reply'][:160]}")
