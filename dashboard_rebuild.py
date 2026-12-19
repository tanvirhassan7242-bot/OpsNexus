#!/usr/bin/env python3
import sys
import os

PATH = r"E:\My Data Base My Work\OPS Nexus-project\app.py"
with open(PATH, "r", encoding="utf-8") as f:
    content = f.read()

lines = content.split('\n')

# Find content_area = ''' start
start_idx = None
for i, line in enumerate(lines):
    if 'content_area = ''' in line and i > 2000:
        start_idx = i
        break

if start_idx is None:
    print("ERROR: Could not find old content_area start")
    sys.exit(1)

print("Found content_area at line %d" % (start_idx+1))

# Find end - closing triple quote before elif tab/ai_slide
end_idx = None
for i in range(start_idx + 1, len(lines)):
    stripped = lines[i].strip()
    if stripped == "'''" and i - start_idx > 50:
        remaining = '\n'.join(lines[i+1:])
        if 'elif tab' in remaining or 'ai_slide' in remaining:
            end_idx = i
            break

if end_idx is None:
    print("ERROR: Could not find end")
    sys.exit(1)

print("Found end at line %d" % (end_idx+1))

before = '\n'.join(lines[:start_idx])
after = '\n'.join(lines[end_idx+1:])
if not before.endswith('\n'):
    before += '\n'

# Build new content area - use simple concatenation, no triple-nesting
new_area = '<div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">'
new_area += '<div>'
new_area += '<h2 style="margin: 0; color: var(--text); font-size: 20px;">Dashboard</h2>'
new_area += '<p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">Live business overview</p>'
new_area += '</div>'
new_area += '<div style="display: flex; gap: 8px; align-items: center;">'
new_area += '<button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>'
new_area += '<span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>'
new_area += '</div>'
new_area += '</div>\n\n'

new_kpi = '<!-- KPI cards: Active / New / Deactive / Total Users -->\n'
new_kpi += '<div class="metrics-grid" style="--gap: 12px;">'
new_kpi += '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">'
new_kpi += '<div class="kpi-wrap">'
new_kpi += '<div class="kpi-icon" style="background: var(--accent-soft); color: var(--accent);">User</div>'
new_kpi += '<div class="kpi-info">'
new_kpi += '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Active Users</h3>'
new_kpi += '<div class="kpi-val" id="kpi-active">0</div>'
new_kpi += '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used > 0</div>'
new_kpi += '</div>'
new_kpi += '</div>'
new_kpi += '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">'
new_kpi += '<div class="kpi-wrap">'
new_kpi += '<div class="kpi-icon" style="background: var(--primary-soft); color: var(--primary);">New</div>'
new_kpi += '<div class="kpi-info">'
new_kpi += '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">New Users</h3>'
new_kpi += '<div class="kpi-val" id="kpi-new">0</div>'
new_kpi += '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">balance > 0</div>'
new_kpi += '</div>'
new_kpi += '</div>'
new_kpi += '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">'
new_kpi += '<div class="kpi-wrap">'
new_kpi += '<div class="kpi-icon" style="background: var(--warning-soft); color: var(--warning);">Deactive</div>'
new_kpi += '<div class="kpi-info">'
new_kpi += '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Deactive Users</h3>'
new_kpi += '<div class="kpi-val" id="kpi-deactive">0</div>'
new_kpi += '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used == 0 and balance > 0</div>'
new_kpi += '</div>'
new_kpi += '</div>'
new_kpi += '<a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">'
new_kpi += '<div class="kpi-wrap">'
new_kpi += '<div class="kpi-icon" style="background: var(--surface); color: var(--text);">Total</div>'
new_kpi += '<div class="kpi-info">'
new_kpi += '<h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Total Users</h3>'
new_kpi += '<div class="kpi-val" id="kpi-total">0</div>'
new_kpi += '<div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">all members</div>'
new_kpi += '</div>'
new_kpi += '</div>'
new_kpi += '</div>\n\n'

new_svg = '<!-- SVG Rings + Bars for KPI cards -->\n'
new_svg += '<div class="kpi-svg-container" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 14px;">'
new_svg += '<div class="svg-ring" data-kpi="active" style="--target: 0; --color: var(--accent);"></div>'
new_svg += '<div class="svg-ring" data-kpi="new" style="--target: 0; --color: var(--primary);"></div>'
new_svg += '<div class="svg-ring" data-kpi="deactive" style="--target: 0; --color: var(--warning);"></div>'
new_svg += '<div class="svg-ring" data-kpi="total" style="--target: 0; --color: var(--text);"></div>'
new_svg += '</div>\n\n'

new_charts = '<!-- Charts row -->\n'
new_charts += '<div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 14px;">'
new_charts += '<div class="panel" style="height: 300px; display: flex; flex-direction: column;">'
new_charts += '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expense Trend</div>'
new_charts += '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-trend" style="width: 100%; height: 100%;"></canvas></div>'
new_charts += '</div>'
new_charts += '<div class="panel" style="height: 300px; display: flex; flex-direction: column;">'
new_charts += '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">All Expenses By Category</div>'
new_charts += '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-category" style="width: 100%; height: 100%;"></canvas></div>'
new_charts += '</div>'
new_charts += '</div>'
new_charts += '<div class="panel" style="height: 250px; display: flex; flex-direction: column;">'
new_charts += '<div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expenses Vs Budget</div>'
new_charts += '<div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-budget" style="width: 100%; height: 100%;"></canvas></div>'
new_charts += '</div>'
new_charts += '</div>\n\n'

new_script = '<script>' 
new_script += '(function(){'
new_script += 'var root = document.documentElement;'
new_script += 'function getVar(name, fallback){ var v = getComputedStyle(root).getPropertyValue(name); return (v && v.trim()) || fallback; }'
new_script += 'function palette(){ return { text: getVar(--text,#1e293b), text2: getVar(--text2,#64748b), muted: getVar(--text-muted,#94a3b8), border: getVar(--border,#cbd5e1), surface: getVar(--surface,#ffffff), c1: getVar(--chart-1,#2563eb), c2: getVar(--chart-2,#059669), c3: getVar(--chart-3,#ca8a04), c4: getVar(--chart-4,#be123c), c5: getVar(--chart-5,#0891b2) }; }'
new_script += 'var p = palette(); var charts = {};'
new_script += 'function hexRgba(hex, a){ var c = String(hex).replace(#,); if(c.length===3) c = c[0]+c[0]+c[1]+c[1]+c[2]+c[2]; var r = parseInt(c.substr(0,2),16), g = parseInt(c.substr(2,2),16), b = parseInt(c.substr(4,2),16); return rgba(r,g,b,a); }'
new_script += 'function expand(val, n){ return Array.isArray(val)? val : (Array.isArray(n)? Array(n).fill(val) : Array((n&&n.length||1)).fill(val)); }'
new_script += 'function draw(kind, labels, datasets){ p = palette(); var common = {responsive: true, maintainAspectRatio: false, plugins: {legend: {labels: {color: p.text, font: {size: 11}}, position: bottom}}, scales: {x: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}}, y: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}, beginAtZero: true}}; if(kind===category) common.cutout = 70%; var n = labels.length; var cfg = {type: kind, data: {labels: labels, datasets: datasets.map(function(d){ var bg = expand(d.backgroundColor, n); var bd = expand(d.borderColor, n); return Object.assign({borderWidth: 1, fill: false, tension: 0.3}, d, { backgroundColor: bg.map(function(x){ return hexRgba(x, 0.7); }), borderColor: bd.map(function(x){ return hexRgba(x, 1); }) }); })}, options: common}; var el = document.getElementById(chart-+kind); if(!el) return; if(charts[kind]){ charts[kind].data = cfg.data; charts[kind].options = cfg.options; charts[kind].update(resize); } else { charts[kind] = new Chart(el.getContext(2d), cfg); } }'
new_script += 'function animateValue(id, start, end, dur){ var el = document.getElementById(id); if(!el) return; var startTime = null; function step(t){ if(!startTime) startTime = t; var progress = Math.min(1,(t - startTime)/dur); el.textContent = Math.floor(progress*(end-start)+start).toLocaleString(en-US); if(progress<1) requestAnimationFrame(step); } requestAnimationFrame(step); }'
new_script += 'function updateSvgRings(data){ var rings = document.querySelectorAll(.svg-ring); var kpiVals = {active: data.active_users||0, new: data.new_users||0, deactive: data.deactive_users||0, total: data.total_employees||0}; var ringColors = {active: p.c1, new: p.c2, deactive: p.c3, total: p.c4}; rings.forEach(function(ring){ var k = ring.dataset.kpi; var target = kpiVals[k]; var circumference = Math.PI * 80; var offset = circumference - (target / Math.max(data.total_employees||1, 1) * circumference); ring.style.strokeDashoffset = Math.max(0, offset); var valEl = ring.querySelector(.svg-ring-val); if(valEl) valEl.textContent = target; }); }'
new_script += 'function fetchStats(){ fetch(/api/dashboard_stats, {headers: {X-Requested-With: fetch}, credentials: same-origin}).then(function(r){ return r.json(); }).then(function(data){ var curBudget = parseInt(document.getElementById(kpi-budget).textContent.replace(/,/g,0)||0); var curExpense = parseInt(document.getElementById(kpi-expense).textContent.replace(/,/g,0)||0); var curTrend = parseInt(document.getElementById(kpi-trend).textContent.replace(/,/g,0)||0); animateValue(kpi-budget, curBudget, data.total_budget||0, 700); animateValue(kpi-expense, curExpense, data.total_expense||0, 700); animateValue(kpi-trend, curTrend, (data.trend&&data.trend.data?data.trend.data.reduce(function(a,b){return a+b;},0):0), 700); document.getElementById(kpi-counts).textContent = (data.employees_count||0) + / + (data.requisitions_count||0); if(data.trend) draw(trend, data.trend.labels, [{label: Expense, data: data.trend.data, backgroundColor: p.c1, borderColor: p.c1}]); if(data.category) draw(category, data.category.labels, [{label: Expense, data: data.category.data, backgroundColor: [p.c1,p.c2,p.c3,p.c4,p.c5], borderColor: [p.c1,p.c2,p.c3,p.c4,p.c5]}]); if(data.budget_vs_expense) draw(budget, data.budget_vs_expense.labels, [{label: Budget, data: data.budget_vs_expense.budget, backgroundColor: p.c2, borderColor: p.c2},{label: Expense, data: data.budget_vs_expense.expense, backgroundColor: p.c1, borderColor: p.c1}]); updateSvgRings(data); animateValue(kpi-active, parseInt(document.getElementById(kpi-active).textContent)||0, data.active_users||0, 800); animateValue(kpi-new, parseInt(document.getElementById(kpi-new).textContent)||0, data.new_users||0, 800); animateValue(kpi-deactive, parseInt(document.getElementById(kpi-deactive).textContent)||0, data.deactive_users||0, 800); animateValue(kpi-total, parseInt(document.getElementById(kpi-total).textContent)||0, data.total_employees||0, 800); }).catch(function(){}); }'
new_script += 'fetchStats(); setInterval(fetchStats, 30000); new MutationObserver(function(){ fetchStats(); }).observe(root, {attributes: true, attributeFilter: [data-theme]}); if(window.matchMedia( prefers-reduced-motion: reduce ).matches){ fetchStats(); } });'
new_script += '</script>'

new_content = before + new_area + new_kpi + new_svg + new_charts + new_script + after

with open(PATH, "w", encoding="utf-8") as f:
    f.write(new_content)

print("SUCCESS: Dashboard overview template replaced!")
print("Wrote %d chars" % len(new_content))