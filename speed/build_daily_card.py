#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_daily_card.py — 「每日航速与油耗卡」渲染器（任务 T-20261128-07）
输入: data/daily_card_input.json（mini 每日生成，本脚本只读）
输出: 06_每日航速油耗卡.html（单屏手机可读，四段固定顺序）
口径: 缺数据一律「—」，不补造；转速 0.1｜航速 0.01｜百分比 0.1%
     ?view=captain → 隐藏成本（油价/租金脚注）
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
IN_PATH = os.path.join(BASE, "data", "daily_card_input.json")
OUT_PATH = os.path.join(BASE, "06_每日航速油耗卡.html")

DASH = "—"


def fmt_num(v, ndigits):
    """数值格式化；缺失/None/非法一律「—」，不补造。"""
    if v is None or v == "":
        return DASH
    try:
        return f"{float(v):.{ndigits}f}"
    except (TypeError, ValueError):
        return DASH


def esc(s):
    if s is None or s == "":
        return DASH
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def main():
    with open(IN_PATH, "r", encoding="utf-8") as f:
        d = json.load(f)

    date = esc(d.get("date"))
    inputs = d.get("inputs") or {}
    hsfo = inputs.get("hsfo_usd_t")
    hire = inputs.get("hire_usd_day")
    hire_source = inputs.get("hire_source")
    price_date = inputs.get("price_date")

    speed = d.get("speed") or []
    anomaly = d.get("anomaly") or {}
    cii = d.get("cii") or []

    # ── 1) 今日结论（一行：几艘需调整 / 几艘维持 / 有无异常）──
    n_adjust = sum(1 for s in speed if s.get("action") not in (None, "", "维持当前"))
    n_keep = len(speed) - n_adjust
    counts = [
        ("跳变", anomaly.get("jump")),
        ("池化", anomaly.get("pool")),
        ("漂移", anomaly.get("drift")),
        ("近限", anomaly.get("near")),
    ]
    count_str = "、".join(f"{name} {fmt_num(v, 0)}" for name, v in counts)
    has_anomaly = any(isinstance(v, (int, float)) and v > 0 for _, v in counts)
    anomaly_verdict = "有异常需关注" if has_anomaly else "未见异常"
    conclusion = (
        f"转速建议：{n_adjust} 艘需调整 / {n_keep} 艘维持；"
        f"油耗异常：{count_str} —— {anomaly_verdict}"
    )

    # ── 2) 转速建议表（最多 4 行：船｜载态｜建议转速｜变化(kn)｜置信）──
    speed_rows = ""
    for s in speed[:4]:
        speed_rows += (
            "<tr>"
            f"<td>{esc(s.get('ship'))}</td>"
            f"<td>{esc(s.get('state'))}</td>"
            f"<td class='num'>{fmt_num(s.get('rpm'), 1)}</td>"
            f"<td class='num'>{fmt_num(s.get('delta_kn'), 2)}</td>"
            f"<td>{esc(s.get('confidence'))}</td>"
            "</tr>"
        )
    if not speed_rows:
        speed_rows = "<tr><td colspan='5' class='empty'>待补（无输入数据）</td></tr>"

    # ── 3) 油耗异常（最多 3 条：船｜日期｜现象一句话）──
    anom_rows = ""
    for a in (anomaly.get("top") or [])[:3]:
        anom_rows += (
            "<tr>"
            f"<td>{esc(a.get('ship'))}</td>"
            f"<td>{esc(a.get('date'))}</td>"
            f"<td>{esc(a.get('note'))}</td>"
            "</tr>"
        )
    if not anom_rows:
        anom_rows = "<tr><td colspan='3' class='empty'>无</td></tr>"

    # ── 4) CII 提醒（最多 3 艘：船｜评级｜余量%）──
    cii_rows = ""
    for c in cii[:3]:
        rating = esc(c.get("rating"))
        cls = ""
        if rating == "E":
            cls = " class='rate-e'"
        elif rating == "D":
            cls = " class='rate-d'"
        cii_rows += (
            "<tr>"
            f"<td>{esc(c.get('ship'))}</td>"
            f"<td{cls}>{rating}</td>"
            f"<td class='num'>{fmt_num(c.get('margin_pct'), 1)}%</td>"
            "</tr>"
        )
    if not cii_rows:
        cii_rows = "<tr><td colspan='3' class='empty'>无</td></tr>"

    # ── 底部小字（机务版显示成本；?view=captain 由 JS 隐藏）──
    cost_line = (
        f"油价 {fmt_num(hsfo, 1)}（{esc(price_date)}）｜"
        f"租金 {fmt_num(hire, 0)}（{esc(hire_source)}）｜"
        f"口径 SOG/全船油耗"
    )
    nocost_line = "口径 SOG/全船油耗"

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>每日航速与油耗卡 {date}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
         background: #f5f6f8; color: #1a1a1a; padding: 12px; max-width: 640px;
         margin: 0 auto; }}
  .card {{ background: #fff; border-radius: 10px; padding: 14px 16px;
          box-shadow: 0 1px 4px rgba(0,0,0,.08); }}
  h1 {{ font-size: 16px; margin-bottom: 4px; }}
  .date {{ color: #666; font-size: 12px; margin-bottom: 10px; }}
  h2 {{ font-size: 13px; margin: 12px 0 6px; color: #0056b3; }}
  .conclusion {{ background: #eef4fb; border-left: 3px solid #0056b3;
                padding: 8px 10px; font-size: 13px; line-height: 1.5;
                border-radius: 0 6px 6px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th, td {{ border-bottom: 1px solid #e5e7eb; padding: 6px 6px; text-align: left; }}
  th {{ color: #555; font-weight: 600; background: #fafafa; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  td.empty {{ color: #999; text-align: center; }}
  .rate-e {{ color: #c0392b; font-weight: 700; }}
  .rate-d {{ color: #d68910; font-weight: 700; }}
  .footer {{ margin-top: 12px; font-size: 11px; color: #888;
            border-top: 1px dashed #ddd; padding-top: 8px; }}
  body.captain .cost {{ display: none; }}
</style>
</head>
<body>
<div class="card">
  <h1>每日航速与油耗卡</h1>
  <div class="date">{date}</div>

  <h2>① 今日结论</h2>
  <div class="conclusion">{conclusion}</div>

  <h2>② 转速建议</h2>
  <table>
    <tr><th>船</th><th>载态</th><th class="num">建议转速</th>
        <th class="num">变化(kn)</th><th>置信</th></tr>
    {speed_rows}
  </table>

  <h2>③ 油耗异常</h2>
  <table>
    <tr><th>船</th><th>日期</th><th>现象</th></tr>
    {anom_rows}
  </table>

  <h2>④ CII 提醒</h2>
  <table>
    <tr><th>船</th><th>评级</th><th class="num">余量%</th></tr>
    {cii_rows}
  </table>

  <div class="footer">
    <span class="cost">{cost_line}</span>
    <span class="no-cost">{nocost_line}</span>
  </div>
</div>
<script>
  // ?view=captain → 船长版：隐藏成本（油价/租金），仅保留口径行
  if (new URLSearchParams(window.location.search).get("view") === "captain") {{
    document.body.classList.add("captain");
  }}
</script>
</body>
</html>
"""

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"OK -> {OUT_PATH}")


if __name__ == "__main__":
    sys.exit(main())
