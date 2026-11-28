#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
T-20261128-04 / T-20261128-05 渲染脚本（只做壳，不算数）
- 03_CII看板.html   ← T-20261128-01_附件/03_cii_dashboard_full.json（65 船真实 YTD）
- 05_CII整改看板.html ← T-20261128-01_附件/05_cii_de_action.json（25 艘 D/E）
数据照录 JSON，不推算、不改评级；建议动作文字照录 05_CII_DE整改建议.md。
"""
import json, pathlib, re

HANDOFF = pathlib.Path("/Users/shawn/handoff")
ATT = HANDOFF / "to_book/T-20261128-01_附件"
OUT = HANDOFF / "from_book/航速CII界面_T-20261128-01"
OUT.mkdir(parents=True, exist_ok=True)
(OUT / "data").mkdir(exist_ok=True)

CALIBER = "YTD 2026（SMIS 1–8月 + 午报 8/19起）；评级按 IMO 参考线计算，非船级社正式评级"

# ---------- 03_CII看板.html（T-04：仅换数据源，布局不变） ----------
full = json.loads((ATT / "03_cii_dashboard_full.json").read_text(encoding="utf-8"))
(OUT / "data/cii_dashboard.json").write_text(
    json.dumps(full, ensure_ascii=False, indent=1), encoding="utf-8")

TPL_03 = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CII 看板 · 测试版</title>
<style>
:root{--bg:#f5f6f7;--card:#fff;--line:#e3e5e7;--ink:#1f2328;--muted:#6b7280;--blue:#185fa5;--blue-bg:#e6f1fb}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-size:14px;line-height:1.5}
.wrap{max-width:1080px;margin:0 auto;padding:16px}
h1{font-size:18px;font-weight:600;margin:0 0 2px}
.meta{font-size:12px;color:var(--muted);margin-bottom:6px}
.caliber{font-size:12px;color:#854f0b;background:#faeeda;border-radius:7px;padding:7px 10px;margin-bottom:12px}
.tools{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-bottom:12px}
select,input[type=search]{font:inherit;font-size:13px;padding:6px 9px;border:1px solid var(--line);border-radius:7px;background:#fff;color:var(--ink)}
.stat{display:grid;grid-template-columns:repeat(auto-fit,minmax(96px,1fr));gap:10px;margin-bottom:12px}
.sbox{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.sbox .l{font-size:12px;color:var(--muted)}
.sbox .v{font-size:21px;font-weight:600;font-variant-numeric:tabular-nums}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;min-width:760px}
th{text-align:left;font-weight:500;color:var(--muted);font-size:12px;padding:8px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th.num,td.num{text-align:right;font-variant-numeric:tabular-nums}
td{padding:8px 8px;border-bottom:1px solid #f0f1f2;white-space:nowrap}
tbody tr:hover{background:#f8fafb}
.rate{display:inline-block;min-width:22px;text-align:center;padding:1px 7px;border-radius:9px;font-weight:600;font-size:12px}
.rA,.rB{background:#e1f5ee;color:#0f6e56}
.rC{background:#faeeda;color:#854f0b}
.rD{background:#faece7;color:#993c1d}
.rE{background:#fcebeb;color:#a32d2d}
.rNone{background:#eceef0;color:#9ca3af}
.over{color:#a32d2d;font-weight:600}
.todo{color:#9ca3af}
.warnrow{background:#fff7f6}
.badge{display:inline-block;font-size:10px;color:#a32d2d;border:1px solid #a32d2d;border-radius:6px;padding:0 4px;margin-left:5px;vertical-align:1px}
.sec{font-size:13px;font-weight:600;color:#a32d2d;margin:16px 0 8px}
.note{font-size:12px;color:var(--muted);background:#fafbfb;border-radius:7px;padding:9px 11px;margin-top:10px;line-height:1.7}
.empty{padding:28px;text-align:center;color:var(--muted)}
.foot{font-size:11px;color:var(--muted);text-align:center;margin-top:14px;line-height:1.7}
</style>
</head>
<body>
<div class="wrap">
  <h1>CII 看板</h1>
  <div class="meta" id="meta"></div>
  <div class="caliber" id="caliber"></div>

  <div class="stat" id="stat"></div>

  <div class="tools">
    <label>部门 <select id="fDept"><option value="">全部</option></select></label>
    <label>评级 <select id="fRate"><option value="">全部</option><option>A</option><option>B</option><option>C</option><option>D</option><option>E</option><option value="待补">待补</option></select></label>
    <label>排序 <select id="fSort"><option value="aer_desc">AER 高→低</option><option value="aer_asc">AER 低→高</option><option value="name">船名</option></select></label>
    <input type="search" id="fName" placeholder="搜索船名">
  </div>

  <div class="card">
    <table>
      <thead><tr>
        <th>船名</th><th>部门</th><th class="num">DWT</th>
        <th class="num">YTD AER</th><th class="num">要求值</th><th class="num">余量 %</th><th class="num">预算已用 %</th><th>推算评级</th>
      </tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>

  <div id="alerts"></div>

  <div class="note">
    数据来源：mini T-20261128-01 附件 03_cii_dashboard_full.json（65 船真实 YTD，2026-11-28 16:56）<br>
    口径：__CALIBER__<br>
    AER = 全船 CO₂（主机+副机+锅炉，不含滑油） ÷ (DWT × 里程) ｜ 碳系数 HFO 3.114 / LFO 3.151 / MGO 3.206<br>
    余量 % 为负 = 超标（红色）；D / E 级加落级预警角标 ｜ 缺数显示「—」，不推算、不填常见值 ｜ 部门缺失显示「未分配」
  </div>
  <div class="foot">只读展示，不算数、不写库、不登录改造 ｜ 测试版，先内部用</div>
</div>

<script type="application/json" id="inline-data">
__DATA_JSON__
</script>

<script>
(function(){
  function esc(s){return (s===undefined||s===null||s==='')?'—':String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function n(v,d){return (v===undefined||v===null||v==='')?'<span class="todo">—</span>':Number(v).toFixed(d);}
  function rateHtml(r,proj){
    if(!r) return '<span class="rate rNone">—</span>';
    var k=String(r).charAt(0).toUpperCase();
    var h='<span class="rate r'+k+'">'+esc(r)+'</span>';
    if(proj&&(k==='D'||k==='E')) h+='<span class="badge">落级预警</span>';
    return h;
  }
  function norm(s){
    return {
      name:s.name, dept:s.dept||'未分配', dwt:s.dwt,
      aer:(s.ytd_aer!==undefined)?s.ytd_aer:s.aer,
      required:s.required,
      margin:(s.margin_pct!==undefined)?s.margin_pct:null,
      budget:(s.budget_used_pct!==undefined)?s.budget_used_pct:null,
      rating:(s.projected_rating!==undefined)?s.projected_rating:(s.rating||'')
    };
  }
  function render(d){
    if(!d||!Array.isArray(d.ships)){
      document.getElementById('rows').innerHTML='<tr><td colspan="8" class="empty">数据格式不符：缺少 ships 数组，不渲染猜测数据。</td></tr>';return;
    }
    document.getElementById('meta').textContent='生成 '+esc(d.generated)+' ｜ 共 '+d.ships.length+' 艘 ｜ '+esc(d.note||'');
    document.getElementById('caliber').textContent='口径：__CALIBER__';
    var ships=d.ships.map(norm);

    var depts={}; ships.forEach(function(s){depts[s.dept]=1;});
    var sel=document.getElementById('fDept');
    Object.keys(depts).sort().forEach(function(k){var o=document.createElement('option');o.value=k;o.textContent=k;sel.appendChild(o);});

    var cnt={A:0,B:0,C:0,D:0,E:0,None:0};
    ships.forEach(function(s){var k=s.rating?String(s.rating).charAt(0).toUpperCase():'None'; if(cnt[k]!==undefined)cnt[k]++;});
    document.getElementById('stat').innerHTML=
      '<div class="sbox"><div class="l">船舶总数</div><div class="v">'+ships.length+'</div></div>'+
      ['A','B','C','D','E'].map(function(k){return '<div class="sbox"><div class="l">'+k+' 级</div><div class="v">'+cnt[k]+'</div></div>';}).join('');

    var alerts=ships.filter(function(s){return s.rating&&(String(s.rating).toUpperCase()==='D'||String(s.rating).toUpperCase()==='E');})
      .sort(function(a,b){return (a.aer===null||b.aer===null)?0:b.aer-a.aer;});
    document.getElementById('alerts').innerHTML = alerts.length ?
      ('<div class="sec">落级预警：D / E 级船舶（'+alerts.length+' 艘）</div><div class="card"><table><thead><tr><th>船名</th><th>部门</th><th class="num">AER</th><th class="num">要求值</th><th class="num">余量 %</th><th class="num">预算已用 %</th><th>评级</th><th>建议动作</th></tr></thead><tbody>'+
       alerts.map(function(s){var m=(s.margin===null)?'<span class="todo">—</span>':('<span class="'+(s.margin<0?'over':'')+'">'+n(s.margin,1)+'</span>');
         return '<tr class="warnrow"><td>'+esc(s.name)+'</td><td>'+esc(s.dept)+'</td><td class="num">'+n(s.aer,3)+'</td><td class="num">'+n(s.required,3)+'</td><td class="num">'+m+'</td><td class="num">'+n(s.budget,1)+'</td><td>'+rateHtml(s.rating,true)+'</td><td>核算剩余碳预算，必要时压速并列入水下清洗评估</td></tr>';}).join('')+
       '</tbody></table></div>') : '';

    function draw(){
      var fd=sel.value, fr=document.getElementById('fRate').value,
          fs=document.getElementById('fSort').value, fn=document.getElementById('fName').value.trim().toUpperCase();
      var list=ships.filter(function(s){
        if(fd && s.dept!==fd) return false;
        var rk=s.rating?String(s.rating).charAt(0).toUpperCase():'待补';
        if(fr && rk!==fr) return false;
        if(fn && s.name.toUpperCase().indexOf(fn)<0) return false;
        return true;
      });
      list.sort(function(a,b){
        if(fs==='name') return a.name.localeCompare(b.name);
        var av=(typeof a.aer==='number')?a.aer:(fs==='aer_asc'?Infinity:-Infinity);
        var bv=(typeof b.aer==='number')?b.aer:(fs==='aer_asc'?Infinity:-Infinity);
        return fs==='aer_asc'?av-bv:bv-av;
      });
      var html='';
      list.forEach(function(s){
        var mHtml=(s.margin===null)?'<span class="todo">—</span>':('<span class="'+(s.margin<0?'over':'')+'">'+n(s.margin,1)+'</span>');
        var bHtml=(s.budget===null)?'<span class="todo">—</span>':('<span class="'+(s.budget>100?'over':'')+'">'+n(s.budget,1)+'</span>');
        html+='<tr><td>'+esc(s.name)+'</td><td>'+esc(s.dept)+'</td><td class="num">'+n(s.dwt,0)+'</td>'+
          '<td class="num">'+n(s.aer,3)+'</td><td class="num">'+n(s.required,3)+'</td><td class="num">'+mHtml+'</td><td class="num">'+bHtml+'</td><td>'+rateHtml(s.rating,true)+'</td></tr>';
      });
      document.getElementById('rows').innerHTML=html||'<tr><td colspan="8" class="empty">无匹配船舶</td></tr>';
    }
    ['fDept','fRate','fSort'].forEach(function(id){document.getElementById(id).addEventListener('change',draw);});
    document.getElementById('fName').addEventListener('input',draw);
    draw();
  }
  var inline=JSON.parse(document.getElementById('inline-data').textContent);
  render(inline);
  fetch('data/cii_dashboard.json').then(function(x){return x.ok?x.json():null;}).then(function(d){if(d)render(d);}).catch(function(){});
})();
</script>
</body>
</html>
"""

html03 = TPL_03.replace("__DATA_JSON__", json.dumps(full, ensure_ascii=False, indent=1))
html03 = html03.replace("__CALIBER__", CALIBER)
(OUT / "03_CII看板.html").write_text(html03, encoding="utf-8")

# ---------- 05_CII整改看板.html（T-05：新页面，不动现有 4 件） ----------
de = json.loads((ATT / "05_cii_de_action.json").read_text(encoding="utf-8"))

# 建议动作：逐字照录《05_CII_DE整改建议.md》表格（2026-11-28 17:12），不做改写
ACTIONS = {
  "WINNING EXCELLENCE": "已低速，降速无效→查污底/主机效率/数据",
  "WINNING RICH": "降速 7.3% 不现实→查污底+主机+数据三项",
  "SUNNY LINK": "降速 5.5% 不现实→查污底+主机+数据三项",
  "SUNNY SIGUIRI": "降速 5.0% 不现实→查污底+主机+数据三项",
  "WINNING JOY": "可降速约 4.5%（≈0.4 kn）",
  "SUNNY NZKORE": "可降速约 4.1%（≈0.4 kn）",
  "WINNING RISING": "可降速约 3.9%（≈0.4 kn）",
  "WINNING BROTHER": "可降速约 3.5%（≈0.4 kn）",
  "SUNNY KINDIA": "可降速约 3.5%（≈0.4 kn）",
  "SUNNY COYAH": "可降速约 3.3%（≈0.4 kn）",
  "WINNING PEACE": "可降速约 3.2%（≈0.3 kn）",
  "WINNING FAITH": "可降速约 3.1%（≈0.3 kn）",
  "SUNNY RIVER": "可降速约 3.0%（≈0.3 kn）",
  "WINNING SPIRIT": "可降速约 2.9%（≈0.3 kn）",
  "SUNNY BEYLA": "可降速约 2.8%（≈0.3 kn）",
  "SUNNY LABE": "可降速约 2.7%（≈0.3 kn）",
  "SUNNY KALOUM": "可降速约 2.6%（≈0.3 kn）",
  "WINNING PRIDE": "可降速约 2.6%（≈0.3 kn）",
  "WINNING DILIGENCE": "可降速约 2.6%（≈0.3 kn）",
  "SUNNY SKY": "可降速约 2.4%（≈0.3 kn）",
  "WINNING CONFIDENCE": "可降速约 2.3%（≈0.3 kn）",
  "SUNNY FARANAH": "可降速约 2.3%（≈0.3 kn）",
  "WINNING WORLD": "可降速约 2.2%（≈0.2 kn）",
  "SUNNY CONAKRY": "可降速约 2.1%（≈0.2 kn）",
  "WINNING ENDURANCE": "可降速约 1.9%（≈0.2 kn）",
}
missing = [s["name"] for s in de["ships"] if s["name"] not in ACTIONS]
if missing:
    raise SystemExit("建议动作表缺船，拒渲染猜测值：" + ", ".join(missing))
extra = [k for k in ACTIONS if k not in {s["name"] for s in de["ships"]}]
if extra:
    raise SystemExit("建议动作表多出船名：" + ", ".join(extra))

(OUT / "data/cii_de_action.json").write_text(
    json.dumps(de, ensure_ascii=False, indent=1), encoding="utf-8")

TPL_05 = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CII D/E 整改看板 · 测试版</title>
<style>
:root{--bg:#f5f6f7;--card:#fff;--line:#e3e5e7;--ink:#1f2328;--muted:#6b7280;--blue:#185fa5}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-size:14px;line-height:1.5}
.wrap{max-width:1180px;margin:0 auto;padding:16px}
h1{font-size:18px;font-weight:600;margin:0 0 2px}
.meta{font-size:12px;color:var(--muted);margin-bottom:6px}
.caliber{font-size:12px;color:#854f0b;background:#faeeda;border-radius:7px;padding:7px 10px;margin-bottom:12px}
.tools{display:flex;flex-wrap:wrap;gap:12px;align-items:center;margin-bottom:12px}
select,input[type=search]{font:inherit;font-size:13px;padding:6px 9px;border:1px solid var(--line);border-radius:7px;background:#fff;color:var(--ink)}
label.chk{display:flex;align-items:center;gap:5px;font-size:13px}
.stat{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:12px}
.sbox{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.sbox .l{font-size:12px;color:var(--muted)}
.sbox .v{font-size:22px;font-weight:600;font-variant-numeric:tabular-nums}
.sbox.d .v{color:#c26a1b}.sbox.e .v{color:#a32d2d}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:12px;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:13px;min-width:980px}
th{text-align:left;font-weight:500;color:var(--muted);font-size:12px;padding:8px 8px;border-bottom:1px solid var(--line);white-space:nowrap}
th.num,td.num{text-align:right;font-variant-numeric:tabular-nums}
td{padding:8px 8px;border-bottom:1px solid #f0f1f2;white-space:nowrap}
tbody tr:hover{background:#f8fafb}
.rate{display:inline-block;min-width:22px;text-align:center;padding:1px 7px;border-radius:9px;font-weight:600;font-size:12px}
.rD{background:#fdeedd;color:#c26a1b}
.rE{background:#fcebeb;color:#a32d2d}
.gap{font-weight:600}
.gap.big{color:#a32d2d;font-weight:700}
.rowE{background:#fdf3f2}
.rowD{background:#fffaf3}
.todo{color:#9ca3af}
.note{font-size:12px;color:var(--muted);background:#fafbfb;border-radius:7px;padding:9px 11px;margin-top:10px;line-height:1.7}
.empty{padding:28px;text-align:center;color:var(--muted)}
.foot{font-size:11px;color:var(--muted);text-align:center;margin-top:14px;line-height:1.7}
</style>
</head>
<body>
<div class="wrap">
  <h1>CII D/E 整改看板</h1>
  <div class="meta" id="meta"></div>
  <div class="caliber">口径：YTD 2026（SMIS 1–8月 + 午报 8/19起）；评级按 IMO 参考线推算，非船级社正式评级</div>

  <div class="stat">
    <div class="sbox d"><div class="l">D 级</div><div class="v" id="cd">—</div></div>
    <div class="sbox e"><div class="l">E 级</div><div class="v" id="ce">—</div></div>
    <div class="sbox"><div class="l">合计 / 占比</div><div class="v" id="ct">—</div></div>
  </div>

  <div class="tools">
    <label>部门 <select id="fDept"><option value="">全部</option></select></label>
    <label>评级 <select id="fRate"><option value="">全部</option><option>D</option><option>E</option></select></label>
    <label class="chk"><input type="checkbox" id="fSlow">只看降速无效类</label>
    <input type="search" id="fName" placeholder="搜索船名">
  </div>

  <div class="card">
    <table>
      <thead><tr>
        <th>船名</th><th>部门</th><th class="num">DWT</th>
        <th class="num">AER</th><th class="num">要求</th><th class="num">缺口 %</th><th class="num">等效降速 %</th>
        <th class="num">当前 SOG</th><th class="num">航行日耗</th><th>建议动作</th>
      </tr></thead>
      <tbody id="rows"></tbody>
    </table>
  </div>

  <div class="note">
    数据来源：mini T-20261128-01 附件 05_cii_de_action.json（25 艘 D/E 明细，2026-11-28 17:11）；建议动作文字照录《05_CII_DE整改建议.md》（2026-11-28 17:12）<br>
    缺口 % = (AER − 要求) / 要求 ｜ 等效降速 % 按油耗立方关系折算 ｜ 降速无效类 = 建议动作含「不现实 / 降速无效」（E 级 3 艘 + SIGUIRI）<br>
    缺数显示「—」，不推算、不改评级 ｜ 另见《05_CII_DE整改建议.md》第五节数据可信度提示（航行日&lt;60 天先核午报，勿据此下结论）
  </div>
  <div class="foot">只读展示，不算数、不写库 ｜ 测试版，独立页面便于与 CII 看板（03）A/B 对比</div>
</div>

<script type="application/json" id="inline-data">
__DATA_JSON__
</script>

<script>
(function(){
  function esc(s){return (s===undefined||s===null||s==='')?'—':String(s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c];});}
  function n(v,d){return (v===undefined||v===null||v==='')?'<span class="todo">—</span>':Number(v).toFixed(d);}
  function rateHtml(r){
    if(!r) return '<span class="rate" style="background:#eceef0;color:#9ca3af">—</span>';
    var k=String(r).charAt(0).toUpperCase();
    return '<span class="rate r'+k+'">'+esc(r)+'</span>';
  }
  var DATA=null;
  function render(d){
    if(!d||!Array.isArray(d.ships)){
      document.getElementById('rows').innerHTML='<tr><td colspan="10" class="empty">数据格式不符：缺少 ships 数组，不渲染猜测数据。</td></tr>';return;
    }
    DATA=d;
    var ships=d.ships;
    document.getElementById('meta').textContent='生成 '+esc(d.generated)+' ｜ D/E 明细 '+ships.length+' 艘（65 艘中 D 22 / E 3）';
    var cd=ships.filter(function(s){return s.rating==='D';}).length;
    var ce=ships.filter(function(s){return s.rating==='E';}).length;
    document.getElementById('cd').textContent=cd;
    document.getElementById('ce').textContent=ce;
    document.getElementById('ct').textContent=ships.length+'（38%）';

    var depts={}; ships.forEach(function(s){var k=s.dept||'未分配';depts[k]=1;});
    var sel=document.getElementById('fDept');
    Object.keys(depts).sort().forEach(function(k){var o=document.createElement('option');o.value=k;o.textContent=k;sel.appendChild(o);});
    draw();
  }
  function draw(){
    if(!DATA) return;
    var fd=document.getElementById('fDept').value, fr=document.getElementById('fRate').value,
        fs=document.getElementById('fSlow').checked, fn=document.getElementById('fName').value.trim().toUpperCase();
    var list=DATA.ships.filter(function(s){
      if(fd && (s.dept||'未分配')!==fd) return false;
      if(fr && s.rating!==fr) return false;
      if(fs && String(s.action||'').indexOf('不现实')<0 && String(s.action||'').indexOf('降速无效')<0) return false;
      if(fn && s.name.toUpperCase().indexOf(fn)<0) return false;
      return true;
    });
    list.sort(function(a,b){return b.gap_pct-a.gap_pct;});  // 按缺口%降序
    var html='';
    list.forEach(function(s){
      var cls=s.rating==='E'?'rowE':(s.rating==='D'?'rowD':'');
      var g=s.gap_pct;
      var gHtml='<span class="gap'+(g>20?' big':'')+'">'+n(g,1)+'</span>';
      html+='<tr class="'+cls+'"><td>'+esc(s.name)+'</td><td>'+esc(s.dept||'未分配')+'</td><td class="num">'+n(s.dwt,0)+'</td>'+
        '<td class="num">'+n(s.aer,3)+'</td><td class="num">'+n(s.required,3)+'</td><td class="num">'+gHtml+'</td>'+
        '<td class="num">'+n(s.eq_slow_pct,1)+'</td><td class="num">'+n(s.avg_sog,2)+'</td><td class="num">'+n(s.foc_sailing_day,1)+' t</td>'+
        '<td>'+esc(s.action||'待补')+'</td></tr>';
    });
    document.getElementById('rows').innerHTML=html||'<tr><td colspan="10" class="empty">无匹配船舶</td></tr>';
  }
  ['fDept','fRate'].forEach(function(id){document.getElementById(id).addEventListener('change',draw);});
  document.getElementById('fSlow').addEventListener('change',draw);
  document.getElementById('fName').addEventListener('input',draw);
  var inline=JSON.parse(document.getElementById('inline-data').textContent);
  inline.ships=inline.ships.map(function(s){s.action=__ACTION_JSON__[s.name]||null;return s;});
  render(inline);
  fetch('data/cii_de_action.json').then(function(x){return x.ok?x.json():null;}).then(function(d){
    if(d){d.ships=d.ships.map(function(s){s.action=__ACTION_JSON__[s.name]||null;return s;});render(d);}
  }).catch(function(){});
})();
</script>
</body>
</html>
"""

html05 = TPL_05.replace("__DATA_JSON__", json.dumps(de, ensure_ascii=False, indent=1))
html05 = html05.replace("__ACTION_JSON__", json.dumps(ACTIONS, ensure_ascii=False))
(OUT / "05_CII整改看板.html").write_text(html05, encoding="utf-8")

print("OK: 03_CII看板.html / 05_CII整改看板.html / data/*.json 已渲染")
