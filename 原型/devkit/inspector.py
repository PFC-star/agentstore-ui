"""Web Inspector（图50）：把当前 run 的开发者瀑布流轨迹渲染成看板式网页。

新增模式，不覆盖 ESC 全屏浏览。F12 或 /inspect 触发：
- 把 stream 里的 OP 序列序列化成 trajectory JSON（吸收 session.jsonl 字段：
  hierarchy / status / payload / result / schema / timing）
- 起一个本地 http.server（后台线程），用 webbrowser 打开
- 页面是自包含单页：左侧事件列表（turn/step 分组），右侧详情 5 标签

参考真实 harness（DeepSeek Harness 的 dsh-client-ui-trajectory 插件）与
/Users/panfuchang.1/Downloads/session.jsonl 的字段结构。
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import List, Optional

from .style import strip_ansi


def _node_to_obj(node) -> dict:
    """Node → 可序列化 dict（保留 key/value/children 树）。"""
    obj = {"key": strip_ansi(node.key or ""), "value": strip_ansi(node.value or "")}
    if node.children:
        obj["children"] = [_node_to_obj(c) for c in node.children]
    return obj


def _section_value(op, key: str):
    """取某个顶层 section 的值（叶子返回 value，容器返回 children obj）。"""
    for n in op.sections:
        if n.key == key:
            if n.children:
                return [_node_to_obj(c) for c in n.children]
            return strip_ansi(n.value or "")
    return None


def op_to_event(op, seq: int) -> dict:
    """OP → trajectory 事件（对齐 session.jsonl 的 request/tool 详情字段）。

    分类（category）决定右侧详情面板形态：
      request  —— assistant/final_response（显 Summary/Options/Usage/Timing）
      tool     —— tool_call / skill_call（显 Summary/Payload/Result/Schema/Timing）
      user     —— 需求收集/审批等用户交互
      event    —— step/node 骨架、session/turn 等
    """
    status = "error" if op.symbol == "✗" else ("warning" if op.symbol == "⚠" else "completed")
    payload = _section_value(op, "payload")
    if payload is None:
        payload = _section_value(op, "input")
    result = _section_value(op, "result")
    if result is None:
        result = _section_value(op, "output")
    if result is None:
        result = _section_value(op, "message")
    timing = _section_value(op, "timing")

    ot = op.op_type
    label = strip_ansi(op.label or "")
    # 注意：_tree_op 把所有非 step/node op 的 op_type 都设成 tool_call，
    # 故分类以 label 为主信号（对齐参考站 badge：USER/ASSISTANT/TOOL/CONTEXT/SYSTEM）。
    lab = label.lower()
    if label == "final_response" or ot == "agent.final_response" or lab.startswith("final_response"):
        category, role = "request", "ASSISTANT"
    elif lab.startswith("approval."):
        category, role = "approval", "APPROVAL"
    elif lab.startswith(("user.ask", "user.answer")) or "需求收集" in label:
        category, role = "user", ("USER" if ("answer" in lab or "已回答" in label) else "ASSISTANT")
    elif lab.startswith(("prompt_rendered", "artifact.", "alias.", "delivery.")):
        category, role = "context", "CONTEXT"
    elif lab.startswith(("tool.", "skill", "hook.", "tdc")):
        category, role = "tool", "TOOL"
    elif op.kind == "step":
        category, role = "event", "STEP"
    elif op.kind == "node":
        category, role = "event", "NODE"
    elif ot in ("session_start", "turn.started", "workflow.invocation"):
        category, role = "system", "SYSTEM"
    else:
        category, role = "event", ""

    return {
        "seq": seq,
        "op_id": op.op_id,
        "kind": op.kind,
        "op_type": ot,
        "category": category,
        "role": role,
        "label": label,
        "summary": strip_ansi(op.summary or ""),
        "status": status,
        "symbol": op.symbol,
        "depth": op.depth,
        "parent_id": op.parent_id,
        "tier": getattr(op, "tier", "user"),
        "timestamp": op.timestamp,
        "duration": op.duration,
        "hierarchy": _section_value(op, "hierarchy"),
        "payload": payload,
        "result": result,
        "timing": timing,
        "usage": _section_value(op, "usage"),
        "trace_ref": op.trace_ref,
        "inline_hint": [strip_ansi(h) for h in (op.inline_hint or [])],
        "sections": [_node_to_obj(n) for n in op.sections],
    }


def _lane_of(ev: dict) -> str:
    """timeline 泳道归类：input（用户）/ model（assistant/step/node/审批）/ tools（工具）。"""
    if ev["category"] == "tool":
        return "tools"
    if ev["role"] in ("USER",) or ev["category"] == "user":
        return "input"
    return "model"


def build_trajectory(app) -> dict:
    """从 app.stream 收集全部 OP（含所有 tier），组装 turn/step 分组的 trajectory。

    对齐参考站（DeepSeek Harness trajectory）：turn 分组 + 顶部 timeline 泳道 +
    右侧上下文详情面板。
    """
    events = []
    seq = 0
    cur_turn = 0
    cur_step = 0
    for m in app.stream.messages:
        if not m.op:
            continue
        op = m.op
        # turn/step 归属：step kind 起新 step；node 不改 turn；顶层 step 递增 turn
        if op.kind == "step":
            cur_turn += 1
            cur_step = cur_turn
        seq += 1
        ev = op_to_event(op, seq)
        ev["turn"] = max(1, cur_turn)
        ev["step"] = max(1, cur_step)
        ev["lane"] = _lane_of(ev)
        events.append(ev)

    # 汇总统计（供顶部标签）
    turns = sorted({e["turn"] for e in events}) if events else []
    tool_calls = sum(1 for e in events if e["category"] == "tool")
    meta = {
        "session": app.state.current_session or "",
        "workspace": app.state.current_workspace or "",
        "project": app.state.current_project or "",
        "run_kind": getattr(app.state, "run_kind", ""),
        "run_structure": getattr(app.state, "run_structure", "automatic"),
        "model": getattr(app.state, "model_name", "") or "auto",
        "provider": "trismind-devkit",
        "turns": len(turns),
        "tool_calls": tool_calls,
    }
    return {**meta, "events": events}



_HTML = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>DevKit Inspector</title>
<style>
:root{
  /* 取自 DeepSeek Harness 真实调色板（--dsw-static-*，从 client.js bundle 逆出）*/
  --c-bg:#ffffff;--c-bg2:rgb(249,250,251);--c-bg3:rgb(235,238,242);
  --c-border:rgb(225,229,238);--c-border2:rgb(173,178,184);
  --c-text:rgb(27,27,28);--c-dim:rgb(129,133,140);--c-dim2:rgb(173,178,184);
  --c-user:rgb(65,118,230);--c-asst:rgb(150,86,150);--c-tool:rgb(221,134,41);--c-ctx:rgb(34,197,94);
  --c-accent:rgb(65,118,230);--c-ok:rgb(34,197,94);--c-warn:rgb(221,134,41);--c-err:rgb(242,90,90);
  --c-tool-bg:rgb(254,245,231);--c-user-bg:rgb(237,242,253);--c-asst-bg:rgb(245,238,245);--c-ctx-bg:rgb(236,250,241);
  --c-hover:rgb(249,250,251);--c-sel:rgb(237,242,253);--c-sel-border:rgb(65,118,230);
  --r:6px;--r2:4px;
  font-size:13px;
}
*{box-sizing:border-box;margin:0;padding:0}
body{font:13px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:var(--c-bg);color:var(--c-text);height:100vh;overflow:hidden}
/* ── TOP TOOLBAR ── */
.toolbar{display:flex;align-items:center;gap:0;border-bottom:1px solid var(--c-border);padding:0 16px;height:40px;background:var(--c-bg)}
.toolbar-tabs{display:flex;gap:0;height:100%;align-items:stretch}
.ttab{display:flex;align-items:center;gap:6px;padding:0 14px;cursor:pointer;font-size:12px;color:var(--c-dim);border-bottom:2px solid transparent;white-space:nowrap;transition:color .12s}
.ttab:hover{color:var(--c-text)}
.ttab.on{color:var(--c-accent);border-bottom-color:var(--c-accent)}
.ttab svg{width:13px;height:13px;flex-shrink:0}
.toolbar-sep{width:1px;background:var(--c-border);margin:8px 0;align-self:stretch}
.tsearch{margin-left:auto;display:flex;align-items:center;gap:8px;padding:6px 12px;background:var(--c-bg3);border:1px solid var(--c-border);border-radius:var(--r);height:28px;width:200px}
.tsearch input{border:none;outline:none;background:transparent;font:inherit;width:100%;color:var(--c-text)}
.tsearch input::placeholder{color:var(--c-dim2)}
/* ── TIMELINE STRIP ── */
.timeline{border-bottom:1px solid var(--c-border);background:var(--c-bg);padding:6px 16px 6px;display:flex;flex-direction:column;gap:3px;min-height:52px}
.tl-row{display:flex;align-items:center;gap:8px;height:14px}
.tl-label{font-size:11px;color:var(--c-dim);width:42px;flex-shrink:0;text-align:right}
.tl-track{flex:1;position:relative;height:10px;border-radius:var(--r2);overflow:visible}
.tl-seg{position:absolute;height:8px;top:1px;border-radius:3px;cursor:pointer;transition:opacity .1s}
.tl-seg:hover{opacity:.8;z-index:2}
/* ── MAIN 2-COLUMN ── */
.main{display:flex;height:calc(100vh - 40px - 52px);overflow:hidden}
/* ── EVENT LIST ── */
.evtlist{width:55%;min-width:340px;overflow-y:auto;border-right:1px solid var(--c-border);background:var(--c-bg)}
.turn-header{padding:6px 16px 4px;font-size:11px;font-weight:600;color:var(--c-dim);background:var(--c-bg3);border-bottom:1px solid var(--c-border);border-top:1px solid var(--c-border);position:sticky;top:0;z-index:1;display:flex;align-items:center;gap:6px}
.evt{display:flex;align-items:baseline;gap:10px;padding:7px 16px;border-bottom:1px solid var(--c-border);cursor:pointer;transition:background .1s}
.evt:hover{background:var(--c-hover)}
.evt.sel{background:var(--c-sel);border-left:2px solid var(--c-accent)}
.evt.sel .badge{border-color:var(--c-accent)}
.badge{font-size:10px;font-weight:700;padding:1px 7px;border-radius:10px;border:1px solid var(--c-border);flex-shrink:0;letter-spacing:.04em}
.badge.USER{color:var(--c-user);border-color:var(--c-user);background:var(--c-user-bg)}
.badge.ASSISTANT{color:var(--c-asst);border-color:var(--c-asst);background:var(--c-asst-bg)}
.badge.TOOL,.badge.SUBTOOL{color:var(--c-tool);border-color:var(--c-tool);background:var(--c-tool-bg)}
.badge.CONTEXT,.badge.STEP,.badge.NODE,.badge.SYSTEM,.badge.COMPACTED{color:var(--c-ctx);border-color:var(--c-ctx);background:var(--c-ctx-bg)}
.badge.APPROVAL{color:var(--c-err);border-color:var(--c-err);background:rgb(254,240,240)}
.evt-label{font-size:12px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:180px}
.evt-arrow{color:var(--c-dim2);font-size:11px}
.evt-preview{font-size:12px;color:var(--c-dim);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1}
.evt-status{font-size:11px;flex-shrink:0}
.evt-status.err{color:var(--c-err)}
.evt-status.warn{color:var(--c-warn)}
.evt-status.ok{color:var(--c-ok)}
.dot{width:6px;height:6px;border-radius:50%;background:var(--c-border2);flex-shrink:0;margin-top:5px}
.dot.ok{background:var(--c-ok)}.dot.err{background:var(--c-err)}.dot.warn{background:var(--c-warn)}
/* ── DETAIL PANEL ── */
.detail{flex:1;overflow-y:auto;background:var(--c-bg);padding:0}
.detail-header{padding:14px 20px 10px;border-bottom:1px solid var(--c-border);display:flex;align-items:center;gap:10px}
.detail-title{font-size:13px;font-weight:600}
.detail-sub{font-size:12px;color:var(--c-dim)}
.detail-close{margin-left:auto;cursor:pointer;color:var(--c-dim);font-size:18px;line-height:1;padding:2px 6px}
.detail-close:hover{color:var(--c-text)}
.dtabs{display:flex;border-bottom:1px solid var(--c-border);padding:0 20px;background:var(--c-bg)}
.dtab{padding:8px 14px;cursor:pointer;font-size:12px;color:var(--c-dim);border-bottom:2px solid transparent;transition:color .1s}
.dtab:hover{color:var(--c-text)}
.dtab.on{color:var(--c-accent);border-bottom-color:var(--c-accent);font-weight:500}
.dpane{padding:16px 20px}
.kv-row{display:flex;gap:12px;margin:5px 0;font-size:12px}
.kv-row.top{align-items:flex-start}
.kv-k{color:var(--c-dim);width:100px;flex-shrink:0}
.kv-v{color:var(--c-text);flex:1;white-space:pre-wrap;word-break:break-word}
.kv-v a{color:var(--c-accent);text-decoration:none}
.kv-v a:hover{text-decoration:underline}
.status-badge{display:inline-block;font-size:11px;font-weight:600;padding:2px 9px;border-radius:10px;border:1px solid}
.status-badge.completed{color:var(--c-ok);border-color:#a7f3d0;background:#ecfdf5}
.status-badge.error{color:var(--c-err);border-color:#fca5a5;background:#fef2f2}
.status-badge.warning{color:var(--c-warn);border-color:#fde68a;background:#fffbeb}
.section-head{font-size:11px;font-weight:600;color:var(--c-dim);text-transform:uppercase;letter-spacing:.08em;margin:18px 0 8px;padding-top:14px;border-top:1px solid var(--c-border)}
.code-block{font:12px/1.6 'SF Mono','Fira Code',monospace;background:var(--c-bg3);border:1px solid var(--c-border);border-radius:var(--r);padding:10px 12px;white-space:pre-wrap;word-break:break-word;margin:4px 0;max-height:320px;overflow-y:auto;color:var(--c-text)}
.code-block .sk{color:#8b5cf6}.code-block .sv{color:#d97706}
.tree-node{font-size:12px;margin:2px 0 2px 12px;border-left:1px solid var(--c-border);padding-left:8px}
.tree-k{color:var(--c-dim);font-weight:500}
.tree-v{color:var(--c-text);margin-left:6px}
.usage-row{display:flex;align-items:center;gap:10px;margin:4px 0;font-size:12px}
.usage-bar{height:4px;border-radius:2px;flex:1;background:var(--c-bg3);overflow:hidden}
.usage-bar-fill{height:100%;border-radius:2px}
.empty-state{padding:40px 20px;text-align:center;color:var(--c-dim2);font-size:13px}
</style></head><body>
<div class="toolbar">
  <div class="toolbar-tabs">
    <div class="ttab on" data-view="duration"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3"><circle cx="8" cy="8" r="6"/><path d="M8 5v3l2 1.5"/></svg>Duration</div>
    <div class="ttab" data-view="turns"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3"><rect x="2.5" y="3" width="11" height="2.5"/><rect x="2.5" y="7" width="11" height="2.5"/><rect x="2.5" y="11" width="7" height="2.5"/></svg>Turns</div>
    <div class="ttab" data-view="calls"><svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3"><rect x="2.5" y="2.5" width="11" height="11" rx="1.5"/><path d="M5.5 6.5l2 1.5-2 1.5M9 9.5h2.5"/></svg>Calls</div>
  </div>
  <div class="tsearch"><svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="#9ca3af" stroke-width="1.3"><circle cx="7" cy="7" r="4.5"/><path d="M10.5 10.5l3 3"/></svg><input id="search" placeholder="搜索"/></div>
</div>
<div class="timeline" id="timeline"></div>
<div class="main">
  <div class="evtlist" id="evtlist"></div>
  <div class="detail" id="detail"><div class="empty-state">选择左侧事件查看详情</div></div>
</div>
<script>
const DATA = __DATA__;
let sel = null, dtab = 'Summary', query = '';
const LANES = ['input','model','tools'];
const LANE_LABEL = {input:'Input',model:'Model',tools:'Tools'};
const LANE_COLOR = {input:'#3b82f6', model:'#8b5cf6', tools:'#f59e0b'};
function esc(s){return (s==null?'':''+s).replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}
function statusCls(s){return s==='error'?'err':s==='warning'?'warn':'ok';}

// ── timeline: 每个 lane 一行，事件按序等宽排布 ──
function renderTimeline(){
  const el=document.getElementById('timeline'); el.innerHTML='';
  const evs=DATA.events;
  const n=Math.max(1,evs.length);
  LANES.forEach(lane=>{
    const row=document.createElement('div'); row.className='tl-row';
    row.innerHTML=`<div class="tl-label">${LANE_LABEL[lane]}</div>`;
    const track=document.createElement('div'); track.className='tl-track';
    evs.forEach((e,i)=>{
      if(e.lane!==lane) return;
      const seg=document.createElement('div'); seg.className='tl-seg';
      seg.style.left=(i/n*100)+'%';
      seg.style.width=Math.max(0.6,(1/n*100)-0.2)+'%';
      seg.style.background=e.status==='error'?'#ef4444':LANE_COLOR[lane];
      seg.style.opacity=e.status==='error'?'1':'0.85';
      seg.title=`${e.role||e.kind} · ${e.label}`;
      seg.onclick=()=>{sel=i;render();scrollToSel();};
      track.appendChild(seg);
    });
    row.appendChild(track); el.appendChild(row);
  });
}

// ── event list: Turn 分组 + USER/ASSISTANT/TOOL 徽章 + 预览 ──
function renderList(){
  const el=document.getElementById('evtlist'); el.innerHTML='';
  let lastTurn=null;
  DATA.events.forEach((e,i)=>{
    if(query){
      const hay=(e.label+' '+e.summary+' '+(e.role||'')).toLowerCase();
      if(!hay.includes(query)) return;
    }
    if(e.turn!==lastTurn){
      lastTurn=e.turn;
      const th=document.createElement('div'); th.className='turn-header';
      th.textContent='Turn '+e.turn;
      el.appendChild(th);
    }
    const d=document.createElement('div');
    d.className='evt'+(i===sel?' sel':''); d.dataset.i=i;
    const badge=e.role?`<span class="badge ${e.role}">${e.role}</span>`:`<span class="dot ${statusCls(e.status)}"></span>`;
    const preview=e.summary?`<span class="evt-arrow">→</span><span class="evt-preview">${esc(e.summary)}</span>`:'';
    const st=e.status==='error'?'<span class="evt-status err">✗</span>':e.status==='warning'?'<span class="evt-status warn">⚠</span>':'';
    d.innerHTML=badge+`<div class="evt-content"><span class="evt-label">${esc(e.label)}</span>${preview}</div>`+st;
    d.onclick=()=>{sel=i;dtab=defaultTab(e);render();};
    el.appendChild(d);
  });
}
function defaultTab(e){return 'Summary';}
function scrollToSel(){const n=document.querySelector('.evt.sel');if(n)n.scrollIntoView({block:'nearest'});}

// ── detail panel：Request 类=Summary/Options/Usage/Timing；Tool 类=Summary/Payload/Result/Schema/Timing ──
function tabsFor(e){
  if(e.category==='request') return ['Summary','Options','Usage','Timing'];
  if(e.category==='tool') return ['Summary','Payload','Result','Schema','Timing'];
  if(e.category==='approval') return ['Summary','Payload','Timing'];
  if(e.category==='user') return ['Summary','Result','Timing'];
  return ['Summary','Schema','Timing'];
}
function kv(k,v,link){const vv=link?`<a href="#" onclick="return false">${esc(v)}</a>`:esc(v);
  return `<div class="kv-row"><span class="kv-k">${esc(k)}</span><span class="kv-v">${vv}</span></div>`;}
function jsonBlock(obj){
  if(obj==null) return '<div class="empty-state">—</div>';
  if(typeof obj==='string') return `<div class="code-block">${esc(obj)}</div>`;
  // array of {key,value,children} → 拟 JSON 高亮
  let lines=['{'];
  const walk=(nodes,ind)=>{nodes.forEach(n=>{
    const pad='  '.repeat(ind);
    if(n.children&&n.children.length){lines.push(`${pad}<span class="sk">${esc(n.key)}</span>:`);walk(n.children,ind+1);}
    else lines.push(`${pad}<span class="sk">${esc(n.key)}</span>: <span class="sv">${esc(n.value)}</span>`);
  });};
  walk(obj,1); lines.push('}');
  return `<div class="code-block">${lines.join('\n')}</div>`;
}
function treeBlock(nodes){if(!nodes||!nodes.length)return '<div class="empty-state">—</div>';
  let h='';const walk=ns=>ns.forEach(n=>{h+=`<div class="tree-node"><span class="tree-k">${esc(n.key)}</span>${n.value?'<span class="tree-v">'+esc(n.value)+'</span>':''}`;
    if(n.children&&n.children.length){const s=h;h=s+'';walk(n.children);}h+='</div>';});
  walk(nodes);return h;}
function findVal(nodes,key){if(!Array.isArray(nodes))return null;const n=nodes.find(x=>x.key===key);return n?(n.value||n.children):null;}

function renderDetail(){
  const el=document.getElementById('detail');
  if(sel==null){el.innerHTML='<div class="empty-state">选择左侧事件查看详情</div>';return;}
  const e=DATA.events[sel];
  const tabs=tabsFor(e);
  if(!tabs.includes(dtab)) dtab=tabs[0];
  const kindMap={request:'Request',tool:'Tool',approval:'Approval',user:'User',context:'Context',system:'System'};
  const kind=kindMap[e.category]||e.role||'Event';
  let h=`<div class="detail-header"><span class="dot ${statusCls(e.status)}"></span>`+
    `<span class="detail-title">${esc(kind)}</span>`+
    `<span class="detail-sub">Turn ${e.turn} · Step ${e.step}</span>`+
    `<span class="detail-close" onclick="sel=null;render()">×</span></div>`;
  h+=`<div class="dtabs">`+tabs.map(t=>`<span class="dtab ${t===dtab?'on':''}" onclick="dtab='${t}';renderDetail()">${t}</span>`).join('')+`</div>`;
  h+='<div class="dpane">'+paneHtml(e,dtab)+'</div>';
  el.innerHTML=h;
}
function paneHtml(e,t){
  if(t==='Summary'){
    let h=kv('Label',e.label);
    h+=`<div class="kv-row"><span class="kv-k">Status</span><span class="kv-v"><span class="status-badge ${e.status}">${e.status==='completed'?'Completed':e.status==='error'?'Error':'Warning'}</span></span></div>`;
    if(e.category==='request'){
      h+=kv('Provider',DATA.provider);h+=kv('Model',DATA.model);
      h+=kv('Tool calls',String(toolCallsInStep(e)));
      h+=kv('Result',e.summary||'Assistant Message',true);
    } else if(e.category==='tool'){
      h+=kv('Hierarchy',(typeof e.hierarchy==='string'?e.hierarchy:('turn '+e.turn+' · step '+e.step+' · '+e.label)),true);
    } else {
      h+=kv('Kind',e.kind+' / '+e.op_type);
      if(e.hierarchy&&typeof e.hierarchy==='string')h+=kv('Hierarchy',e.hierarchy);
    }
    if(e.summary&&e.category!=='request')h+=kv('Summary',e.summary);
    if(e.inline_hint&&e.inline_hint.length){h+='<div class="section-head">Notes</div>';e.inline_hint.forEach(x=>h+=`<div class="code-block">${esc(x)}</div>`);}
    return h;
  }
  if(t==='Options'){
    return '<div class="section-head" style="border:0;padding:0;margin:0 0 8px">Request options</div>'+
      jsonBlock([{key:'provider',value:DATA.provider},{key:'model',value:DATA.model},
        {key:'run_structure',value:DATA.run_structure},{key:'capability',value:'auto'}]);
  }
  if(t==='Usage'){
    const u=e.usage;
    let h='<div class="section-head" style="border:0;padding:0;margin:0 0 8px">Token usage</div>';
    if(u==null) return h+'<div class="empty-state">该事件无 token 用量</div>';
    if(typeof u==='string'){
      // "tokens=2400 cost=$0.03" → 拆成 kv
      u.split(/\s+/).forEach(p=>{const kvp=p.split('=');if(kvp.length===2)h+=kv(kvp[0],kvp[1]);});
      return h;
    }
    return h+jsonBlock(u);
  }
  if(t==='Payload'){return '<div class="section-head" style="border:0;padding:0;margin:0 0 8px">Payload</div>'+jsonBlock(e.payload);}
  if(t==='Result'){return '<div class="section-head" style="border:0;padding:0;margin:0 0 8px">Result</div>'+jsonBlock(e.result);}
  if(t==='Schema'){return '<div class="section-head" style="border:0;padding:0;margin:0 0 8px">Sections</div>'+treeBlock(e.sections);}
  if(t==='Timing'){
    let h=kv('Started',e.timestamp||'—');h+=kv('Total duration',e.duration||'—');
    if(e.timing){const src=findVal(e.timing,'source');h+=kv('Timing source',src||'session timestamps');}
    else h+=kv('Timing source','session timestamps');
    if(e.trace_ref)h+=kv('Trace',e.trace_ref,true);
    return h;
  }
  return '';
}
function toolCallsInStep(e){
  // 同一 node（parent_id）下的工具调用数，更贴近"这一步用了几个工具"
  return DATA.events.filter(x=>x.category==='tool'&&x.parent_id===e.parent_id).length;
}
function usageBars(e){return '<div class="empty-state">该事件无 token 用量</div>';}

function render(){renderTimeline();renderList();renderDetail();updateMeta();scrollToSel();}
function updateMeta(){/* toolbar 无独立 meta 区，Turns/Calls 数在标签中体现 */}
document.getElementById('search').addEventListener('input',ev=>{query=ev.target.value.toLowerCase();renderList();});
document.querySelectorAll('.ttab').forEach(t=>t.onclick=()=>{
  document.querySelectorAll('.ttab').forEach(x=>x.classList.remove('on'));t.classList.add('on');});
render();
</script></body></html>
"""







def render_html(traj: dict) -> str:
    return _HTML.replace("__DATA__", json.dumps(traj, ensure_ascii=False))


class _Handler(BaseHTTPRequestHandler):
    html = ""
    traj = None

    def log_message(self, *_a):
        pass

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = self.html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/trajectory.json":
            body = json.dumps(self.traj, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


class InspectorServer:
    """单例式本地 inspector 服务（后台线程，可刷新 trajectory）。"""

    _instance: Optional["InspectorServer"] = None

    def __init__(self, port: int = 0):
        self._httpd = HTTPServer(("127.0.0.1", port), _Handler)
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)

    def start(self):
        self._thread.start()

    def update(self, traj: dict):
        _Handler.traj = traj
        _Handler.html = render_html(traj)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}/"

    @classmethod
    def ensure(cls, traj: dict) -> "InspectorServer":
        """首次启动服务并注入数据；后续只刷新数据。返回单例。"""
        if cls._instance is None:
            inst = cls(port=0)
            inst.update(traj)
            inst.start()
            cls._instance = inst
        else:
            cls._instance.update(traj)
        return cls._instance
