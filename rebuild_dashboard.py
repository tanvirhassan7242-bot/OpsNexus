#!/usr/bin/env python3
"""Rebuild the dashboard overview template in app.py - clean replacement."""
import sys

PATH = r"E:\My Data Base My Work\OPS Nexus-project\app.py"

with open(PATH, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Find 'elif tab == 'overview':' line
overview_idx = None
for i in range(len(lines)):
    if lines[i].strip() == "elif tab == 'overview':":
        overview_idx = i
        break

if overview_idx is None:
    print("ERROR: Could not find 'elif tab == 'overview':'")
    sys.exit(1)
print(f"Found 'elif tab == 'overview':' at line {overview_idx+1}")

# Find 'elif tab == 'requisitions':' line
req_idx = None
for i in range(overview_idx + 1, len(lines)):
    if lines[i].strip() == "elif tab == 'requisitions':":
        req_idx = i
        break

if req_idx is None:
    print("ERROR: Could not find 'elif tab == 'requisitions':' after overview")
    sys.exit(1)
print(f"Found 'elif tab == 'requisitions':' at line {req_idx+1}")

# The content_area block for 'overview' goes from the line after setup code to just before 'elif tab == 'requisitions':'
# Find content_area = ''' starting after overview_idx
content_start = None
for i in range(overview_idx, req_idx):
    if 'content_area = ''' in lines[i]:
        content_start = i
        break

if content_start is None:
    print("ERROR: Could not find content_area = ''' between overview and requisitions")
    sys.exit(1)
print(f"Found content_area = ''' at line {content_start+1}")

# before: lines 0 to content_start-1
before = "".join(lines[:content_start])
# after: lines from req_idx onwards
after = "".join(lines[req_idx:])

print(f"Before length: {len(before)} chars")
print(f"After first 200 chars: {after[:200]}")

# Get indentation from the 'elif tab == 'overview':' line
indent = len(lines[overview_idx]) - len(lines[overview_idx].lstrip())
print(f"Indentation: {indent} spaces")
indent_str = " " * indent

# Build the new content_area block
new_lines = []

# Opening triple quote (properly indented)
new_lines.append(indent_str + "content_area = '''\n")

# Banner area
new_lines.append(indent_str + "  " + "<div style=\"display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;\">\n")
new_lines.append(indent_str + "    " + "<div>\n")
new_lines.append(indent_str + "      " + '<h2 style="margin: 0; color: var(--text); font-size: 20px;">Dashboard</h2>\n')
new_lines.append(indent_str + "      " + '<p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">Live business overview</p>\n')
new_lines.append(indent_str + "    " + "</div>\n")
new_lines.append(indent_str + "    " + '<div style="display: flex; gap: 8px; align-items: center;">\n')
new_lines.append(indent_str + "      " + '<button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>\n')
new_lines.append(indent_str + "      " + '<span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>\n')
new_lines.append(indent_str + "    " + "</div>\n")
new_lines.append(indent_str + "  " + "</div>\n")
new_lines.append("\n")

# KPI cards
new_lines.append(indent_str + "  " + "<!-- KPI cards: Active / New / Deactive / Total Users -->\n")
new_lines.append(indent_str + "  " + '<div class="metrics-grid" style="--gap: 12px;">\n')
new_lines.append(indent_str + "    " + '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">\n')
new_lines.append(indent_str + "      " + '<div class="kpi-wrap">\n')
new_lines.append(indent_str + "        " + '<div class="kpi-icon" style="background: var(--accent-soft); color: var(--accent);">User</div>\n')
new_lines.append(indent_str + "        " + '<div class="kpi-info">\n')
new_lines.append(indent_str + "          " + '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Active Users</h3>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-val" id="kpi-active">0</div>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used > 0</div>\n')
new_lines.append(indent_str + "        " + "</div>\n")
new_lines.append(indent_str + "      " + "</div>\n")
new_lines.append(indent_str + "    " + "</a>\n")
new_lines.append(indent_str + "    " + '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">\n')
new_lines.append(indent_str + "      " + '<div class="kpi-wrap">\n')
new_lines.append(indent_str + "        " + '<div class="kpi-icon" style="background: var(--primary-soft); color: var(--primary);">New</div>\n')
new_lines.append(indent_str + "        " + '<div class="kpi-info">\n')
new_lines.append(indent_str + "          " + '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">New Users</h3>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-val" id="kpi-new">0</div>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">balance > 0</div>\n')
new_lines.append(indent_str + "        " + "</div>\n")
new_lines.append(indent_str + "      " + "</div>\n")
new_lines.append(indent_str + "    " + "</a>\n")
new_lines.append(indent_str + "    " + '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">\n')
new_lines.append(indent_str + "      " + '<div class="kpi-wrap">\n')
new_lines.append(indent_str + "        " + '<div class="kpi-icon" style="background: var(--warning-soft); color: var(--warning);">Deactive</div>\n')
new_lines.append(indent_str + "        " + '<div class="kpi-info">\n')
new_lines.append(indent_str + "          " + '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Deactive Users</h3>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-val" id="kpi-deactive">0</div>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used == 0 and balance > 0</div>\n')
new_lines.append(indent_str + "        " + "</div>\n")
new_lines.append(indent_str + "      " + "</div>\n")
new_lines.append(indent_str + "    " + "</a>\n")
new_lines.append(indent_str + "    " + '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">\n')
new_lines.append(indent_str + "      " + '<div class="kpi-wrap">\n')
new_lines.append(indent_str + "        " + '<div class="kpi-icon" style="background: var(--surface); color: var(--text);">Total</div>\n')
new_lines.append(indent_str + "        " + '<div class="kpi-info">\n')
new_lines.append(indent_str + "          " + '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Total Users</h3>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-val" id="kpi-total">0</div>\n')
new_lines.append(indent_str + "          " + '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">all members</div>\n')
new_lines.append(indent_str + "        " + "</div>\n")
new_lines.append(indent_str + "      " + "</div>\n")
new_lines.append(indent_str + "    " + "</a>\n")
new_lines.append(indent_str + "  " + "</div>\n")
new_lines.append("\n")

# SVG Rings
new_lines.append(indent_str + "  " + "<!-- SVG Rings + Bars for KPI cards -->\n")
new_lines.append(indent_str + "  " + '<div class="kpi-svg-container" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 14px;">\n')
new_lines.append(indent_str + "    " + '<div class="svg-ring" data-kpi="active" style="--target: 0; --color: var(--accent);"></div>\n')
new_lines.append(indent_str + "    " + '<div class="svg-ring" data-kpi="new" style="--target: 0; --color: var(--primary);"></div>\n')
new_lines.append(indent_str + "    " + '<div class="svg-ring" data-kpi="deactive" style="--target: 0; --color: var(--warning);"></div>\n')
new_lines.append(indent_str + "    " + '<div class="svg-ring" data-kpi="total" style="--target: 0; --color: var(--text);"></div>\n')
new_lines.append(indent_str + "  " + "</div>\n")
new_lines.append("\n")

# Charts row
new_lines.append(indent_str + "  " + "<!-- Charts row -->\n")
new_lines.append(indent_str + "  " + '<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 14px;">\n')
new_lines.append(indent_str + "    " + '<div class="panel" style="height: 300px; display: flex; flex-direction: column;">\n')
new_lines.append(indent_str + "      " + '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expense Trend</div>\n')
new_lines.append(indent_str + "      " + '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-trend" style="width: 100%; height: 100%;"></canvas></div>\n')
new_lines.append(indent_str + "    " + "</div>\n")
new_lines.append(indent_str + "    " + '<div class="panel" style="height: 300px; display: flex; flex-direction: column;">\n')
new_lines.append(indent_str + "      " + '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">All Expenses By Category</div>\n')
new_lines.append(indent_str + "      " + '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-category" style="width: 100%; height: 100%;"></canvas></div>\n')
new_lines.append(indent_str + "    " + "</div>\n")
new_lines.append(indent_str + "  " + "</div>\n")
new_lines.append(indent_str + "  " + '<div class="panel" style="height: 250px; display: flex; flex-direction: column;">\n')
new_lines.append(indent_str + "    " + '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expenses Vs Budget</div>\n')
new_lines.append(indent_str + "    " + '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-budget" style="width: 100%; height: 100%;"></canvas></div>\n')
new_lines.append(indent_str + "  " + "</div>\n")
new_lines.append("</div>\n")
new_lines.append("\n")

# Script tag
new_lines.append(indent_str + "  " + "<script>\n")
new_lines.append(indent_str + "    " + "(function(){\n")
new_lines.append(indent_str + "      " + "var root = document.documentElement;\n")
new_lines.append(indent_str + "      " + 'function getVar(name, fallback){ var v = getComputedStyle(root).getPropertyValue(name); return (v && v.trim()) || fallback; }\n')
new_lines.append(indent_str + "      " + 'function palette(){ return { text: getVar(--text,#1e293b), text2: getVar(--text2,#64748b), muted: getVar(--text-muted,#94a3b8), border: getVar(--border,#cbd5e1), surface: getVar(--surface,#ffffff), c1: getVar(--chart-1,#2563eb), c2: getVar(--chart-2,#059669), c3: getVar(--chart-3,#ca8a04), c4: getVar(--chart-4,#be123c), c5: getVar(--chart-5,#0891b2) }; }\n')
new_lines.append(indent_str + "      " + "var p = palette(); var charts = {};\n")
new_lines.append(indent_str + "      " + 'function hexRgba(hex, a){ var c = String(hex).replace("#",""); if(c.length===3) c = c[0]+c[0]+c[1]+c[1]+c[2]+c[2]; var r = parseInt(c.substr(0,2),16), g = parseInt(c.substr(2,2),16), b = parseInt(c.substr(4,2),16); return "rgba("+r+","+g+","+b+","+a+")"; }\n')
new_lines.append(indent_str + "      " + 'function expand(val, n){ return Array.isArray(val)? val : (Array.isArray(n)? Array(n).fill(val) : Array((n&&n.length||1)).fill(val)); }\n')
new_lines.append(indent_str + "      " + 'function draw(kind, labels, datasets){ p = palette(); var common = {responsive: true, maintainAspectRatio: false, plugins: {legend: {labels: {color: p.text, font: {size: 11}}, position: bottom}}, scales: {x: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}}, y: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}, beginAtZero: true}}; if(kind===category) common.cutout = 70%; var n = labels.length; var cfg = {type: kind, data: {labels: labels, datasets: datasets.map(function(d){ var bg = expand(d.backgroundColor, n); var bd = expand(d.borderColor, n); return Object.assign({borderWidth: 1, fill: false, tension: 0.3}, d, { backgroundColor: bg.map(function(x){ return hexRgba(x, 0.7); }), borderColor: bd.map(function(x){ return hexRgba(x, 1); }) }); })}, options: common}; var el = document.getElementById("chart-" + kind); if(!el) return; if(charts[kind]){ charts[kind].data = cfg.data; charts[kind].options = cfg.options; charts[kind].update(resize); } else { charts[kind] = new Chart(el.getContext("2d"), cfg); } }\n')
new_lines.append(indent_str + "      " + 'function animateValue(id, start, end, dur){ var el = document.getElementById(id); if(!el) return; var startTime = null; function step(t){ if(!startTime) startTime = t; var progress = Math.min(1,(t - startTime)/dur); el.textContent = Math.floor(progress*(end-start)+start).toLocaleString(); if(progress<1) requestAnimationFrame(step); } requestAnimationFrame(step); }\n')
new_lines.append(indent_str + "      " + 'function updateSvgRings(data){ var rings = document.querySelectorAll(".svg-ring"); var kpiVals = {active: data.active_users||0, new: data.new_users||0, deactive: data.deactive_users||0, total: data.total_employees||0}; var ringColors = {active: p.c1, new: p.c2, deactive: p.c3, total: p.c4}; rings.forEach(function(ring){ var k = ring.dataset.kpi; var target = kpiVals[k]; var circumference = Math.PI * 80; var offset = circumference - (target / Math.max(data.total_employees||1, 1) * circumference); ring.style.strokeDashoffset = Math.max(0, offset); var valEl = ring.querySelector(".svg-ring-val"); if(valEl) valEl.textContent = target; }); }\n')
new_lines.append(indent_str + "      " + 'function fetchStats(){ fetch("/api/dashboard_stats", {headers: {X-Requested-With: "XMLHttpRequest"}, credentials: "same-origin"}).then(function(r){ return r.json(); }).then(function(data){ animateValue("kpi-active", parseInt(document.getElementById("kpi-active").textContent)||0, data.active_users||0, 800); animateValue("kpi-new", parseInt(document.getElementById("kpi-new").textContent)||0, data.new_users||0, 800); animateValue("kpi-deactive", parseInt(document.getElementById("kpi-deactive").textContent)||0, data.deactive_users||0, 800); animateValue("kpi-total", parseInt(document.getElementById("kpi-total").textContent)||0, data.total_employees||0, 800); }).catch(function(){ }); }\n')
new_lines.append(indent_str + "      " + 'fetchStats(); setInterval(fetchStats, 30000); new MutationObserver(function(){ fetchStats(); }).observe(root, {attributes: true, attributeFilter: [data-theme]}); if(window.matchMedia("(prefers-reduced-motion: reduce)").matches){ fetchStats(); } });\n')
new_lines.append(indent_str + "    " + "})\n")
new_lines.append(indent_str + "  " + "</script>\n")

# Closing triple quote (properly indented)
new_lines.append(indent_str + "'''\n")

new_block = "".join(new_lines)
new_content = before + new_block + after

with open(PATH, "w", encoding="utf-8") as f:
    f.write(new_content)

print("\nSUCCESS: Dashboard overview template replaced!")

import subprocess
result = subprocess.run(["python", "-m", "py_compile", PATH], capture_output=True, text=True)
if result.returncode == 0:
    print("python -m py_compile: PASS")
else:
    print("python -m py_compile: FAIL")
    print(result.stderr)