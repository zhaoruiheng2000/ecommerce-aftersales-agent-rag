# -*- coding: utf-8 -*-
"""本地 Web 演示服务（个人项目 / 模拟数据 / 沙盒验证）。

启动：python -X utf8 app.py
访问：http://127.0.0.1:8765
无外部依赖（仅 Python 标准库 + jieba），不采集、不外传任何数据。
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from bot_engine import AgentEngine

engine = AgentEngine()
PORT = 8765

HTML = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>电商售后智能客服 Agent · 演示（个人项目/模拟数据）</title>
<style>
*{box-sizing:border-box}body{margin:0;font-family:"Microsoft YaHei",sans-serif;background:#f1f5f9;color:#0f172a}
header{background:#1e3a5f;color:#fff;padding:14px 24px;display:flex;justify-content:space-between;align-items:center}
header h1{font-size:18px;margin:0}header span{font-size:12px;color:#cbd5e1}
.wrap{max-width:1280px;margin:18px auto;display:grid;grid-template-columns:1fr 340px;gap:16px;padding:0 16px}
.card{background:#fff;border:1px solid #cbd5e1;border-radius:10px;overflow:hidden}
.card h2{font-size:14px;margin:0;padding:12px 16px;background:#f8fafc;border-bottom:1px solid #e2e8f0}
#chat{height:460px;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:10px}
.msg{max-width:82%;padding:10px 12px;border-radius:10px;font-size:13px;line-height:1.6;white-space:pre-wrap}
.user{align-self:flex-end;background:#dbeafe;border:1px solid #93c5fd}
.bot{align-self:flex-start;background:#f8fafc;border:1px solid #e2e8f0}
.meta{display:inline-block;margin-top:6px;font-size:11px;color:#475569;background:#eef2ff;padding:2px 6px;border-radius:4px;margin-right:4px}
.handoff{background:#fef2f2;border-color:#fca5a5}
.bar{display:flex;gap:8px;padding:12px;border-top:1px solid #e2e8f0}
input{flex:1;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:14px}
button{padding:9px 14px;border:0;border-radius:8px;background:#2563eb;color:#fff;cursor:pointer;font-size:13px}
button.sec{background:#64748b}button:hover{opacity:.9}
.quick{padding:10px 12px;border-bottom:1px solid #e2e8f0;display:flex;flex-wrap:wrap;gap:6px}
.quick button{background:#eff6ff;color:#1d4ed8;border:1px solid #bfdbfe;padding:5px 8px;font-size:11px}
#tickets{padding:12px;max-height:560px;overflow-y:auto;font-size:12px}
.tk{border:1px solid #e2e8f0;border-radius:8px;padding:10px;margin-bottom:8px;background:#f8fafc}
.tk b{color:#1e3a5f}.tk .r{color:#dc2626}
.tk .acts{margin-top:8px;display:flex;gap:4px;flex-wrap:wrap}
.tk .acts button{padding:4px 7px;font-size:11px;background:#0f766e}
</style></head><body>
<header><h1>电商售后智能客服 Agent · 可演示 Bot</h1>
<span>个人项目 / 模拟数据 / 沙盒验证｜RAG 82条｜规则13条｜工单闭环</span></header>
<div class="wrap">
<div class="card"><h2>售后会话（模拟）</h2>
<div class="quick" id="quick"></div>
<div id="chat"></div>
<div class="bar"><input id="q" placeholder="输入售后问题，例如：ORD2026120001 发到哪了 / 拆了塑封还能退吗 / 我要打12315" autofocus>
<button onclick="send()">发送</button><button class="sec" onclick="reset()">新会话</button></div>
</div>
<div class="card"><h2>转人工工单与状态机（模拟）</h2><div id="tickets"></div></div>
</div>
<script>
let sid = '';
const demos = ['7天无理由怎么退','运费险赔多少','ORD2026120001 发到哪了','发到哪了','拆了塑封还能退吗',
'冲不进电怎么办','耳机老断连','退款多久到账','ORD2026120009 退款进度','我要打12315投诉你们',
'这破充电头鼓包了还冒烟','赔我钱','转人工','你们这破玩意坑人吧'];
document.getElementById('quick').innerHTML = demos.map(d=>`<button onclick="fill('${d}')">${d}</button>`).join('');
function fill(t){document.getElementById('q').value=t;}
function add(role,text,meta,handoff){
  const el=document.createElement('div');
  el.className='msg '+role+(handoff?' handoff':'');
  el.textContent=text;
  if(meta){const m=document.createElement('div');m.className='meta';m.textContent=meta;el.appendChild(m);}
  document.getElementById('chat').appendChild(el);
  document.getElementById('chat').scrollTop=99999;
}
async function send(){
  const inp=document.getElementById('q');const msg=inp.value.trim();if(!msg)return;
  inp.value='';add('user',msg,'');
  const r=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({message:msg,session_id:sid})}).then(x=>x.json());
  sid=r.session_id;
  add('bot',r.reply,`意图:${r.intent} | 状态:${r.status}`+(r.rule_id?' | 规则:'+r.rule_id:'')+(r.cited_ids.length?' | 引用:'+r.cited_ids.join(','):''),r.handoff);
  loadTickets();
}
async function reset(){sid='';document.getElementById('chat').innerHTML='';}
async function act(tid,action){
  await fetch('/api/ticket/'+tid+'/transition',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action})});
  loadTickets();
}
async function loadTickets(){
  const list=await fetch('/api/tickets').then(x=>x.json());
  document.getElementById('tickets').innerHTML=list.map(t=>{
    const acts=[['CLAIM','认领'],['PROCESS','处理中'],['SOLVE','提交方案'],['CLOSE','关闭'],['REOPEN','重开'],['ESCALATE','超时升级']];
    return `<div class="tk"><b>${t.ticket_id}</b> <span class="r">${t.risk_level} ${t.trigger_rule_id}</span><br>
    状态：${t.status}｜${t.trigger_reason}<br>订单：${t.order_id||'-'}｜SLA：${t.sla_deadline}<br>
    <div class="acts">${acts.map(a=>`<button onclick="act('${t.ticket_id}','${a[0]}')">${a[1]}</button>`).join('')}</div></div>`;
  }).join('')||'<p style="color:#64748b">暂无工单。触发转人工后自动生成。</p>';
}
document.getElementById('q').addEventListener('keydown',e=>{if(e.key==='Enter')send();});
loadTickets();
if(location.pathname==='/demo'){
  const seq=['7天无理由怎么退','ORD2026120001 发到哪了','再不处理我就打12315'];
  let i=0;
  const next=async()=>{if(i>=seq.length)return;document.getElementById('q').value=seq[i++];await send();setTimeout(next,500);};
  setTimeout(next,400);
}
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html", "/demo"):
            self._send(200, HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif path == "/api/tickets":
            self._send(200, json.dumps(list(engine.tickets.values()), ensure_ascii=False).encode("utf-8"))
        elif path == "/api/health":
            self._send(200, json.dumps({"ok": True, "kb": len(engine.kb), "rules": len(engine.rules),
                                        "orders": len(engine.orders)}, ensure_ascii=False).encode("utf-8"))
        else:
            self._send(404, b'{"error":"not found"}')

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8")) if length else {}
        except Exception:
            self._send(400, b'{"error":"bad json"}')
            return
        try:
            if path == "/api/chat":
                r = engine.reply(data.get("message", ""), data.get("session_id") or None)
                self._send(200, json.dumps(r, ensure_ascii=False).encode("utf-8"))
            elif path.startswith("/api/ticket/") and path.endswith("/transition"):
                tid = path.split("/")[3]
                t = engine.transition_ticket(tid, data.get("action", ""))
                self._send(200, json.dumps(t, ensure_ascii=False).encode("utf-8"))
            else:
                self._send(404, b'{"error":"not found"}')
        except Exception as e:
            self._send(400, json.dumps({"error": str(e)}, ensure_ascii=False).encode("utf-8"))


if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Bot 演示服务已启动：http://127.0.0.1:{PORT}（个人项目/模拟数据/沙盒验证）")
    srv.serve_forever()
