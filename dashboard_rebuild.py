#!/usr/bin/env python3
import sys

PATH = r"E:\My Data Base My Work\OPS Nexus-project\app.py"
with open(PATH, "r", encoding="utf-8") as f:
    content = f.read()

# ============================================================
# 1. Dashboard overview template rebuild
# ============================================================
# Replace the old overview template (lines 2010-2150) with new layout

new_overview = '''        content_area = '''<div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px;">
            <div>
                <h2 style="margin: 0; color: var(--text); font-size: 20px;">Dashboard</h2>
                <p style="margin: 3px 0 0 0; color: var(--text-muted); font-size: 13px;">Live business overview</p>
            </div>
            <div style="display: flex; gap: 8px; align-items: center;">
                <button class="btn-refresh" style="padding: 6px 12px; background: var(--accent); color: var(--on-accent); border: none; border-radius: 6px; font-size: 12px; cursor: pointer;" title="Manual refresh">Refresh</button>
                <span class="live-indicator" style="color: var(--warning); font-size: 12px;">Live</span>
            </div>
        </div>

        <!-- KPI cards: Active / New / Deactive / Total Users -->
        <div class="metrics-grid" style="--gap: 12px;">
            <a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--accent-soft); color: var(--accent);">User</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Active Users</h3>
                        <div class="kpi-val" id="kpi-active">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used > 0</div>
                    </div>
                </div>
            </a>
            <a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--primary-soft); color: var(--primary);">New</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">New Users</h3>
                        <div class="kpi-val" id="kpi-new">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">balance > 0</div>
                    </div>
                </div>
            </a>
            <a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--warning-soft); color: var(--warning);">Deactive</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Deactive Users</h3>
                        <div class="kpi-val" id="kpi-deactive">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used == 0 and balance > 0</div>
                    </div>
                </div>
            </a>
            <a class="metric-card kpi-card" href="#" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--surface); color: var(--text);">Total</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Total Users</h3>
                        <div class="kpi-val" id="kpi-total">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">all members</div>
                    </div>
                </div>
            </a>
        </div>

        <!-- SVG Rings + Bars for KPI cards -->
        <div class="kpi-svg-container" style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 16px; margin-top: 14px;">
            <div class="svg-ring" data-kpi="active" style="--target: 0; --color: var(--accent);"></div>
            <div class="svg-ring" data-kpi="new" style="--target: 0; --color: var(--primary);"></div>
            <div class="svg-ring" data-kpi="deactive" style="--target: 0; --color: var(--warning);"></div>
            <div class="svg-ring" data-kpi="total" style="--target: 0; --color: var(--text);"></div>
        </div>

        <!-- Charts row -->
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 14px;">
            <div class="panel" style="height: 300px; display: flex; flex-direction: column;">
                <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expense Trend</div>
                <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-trend" style="width: 100%; height: 100%;"></canvas></div>
            </div>
            <div class="panel" style="height: 300px; display: flex; flex-direction: column;">
                <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">All Expenses By Category</div>
                <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-category" style="width: 100%; height: 100%;"></canvas></div>
            </div>
        </div>
        <div class="panel" style="height: 250px; display: flex; flex-direction: column;">
            <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expenses Vs Budget</div>
            <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-budget" style="width: 100%; height: 100%;"></canvas></div>
        </div>

        <script>
        (function(){
            var root = document.documentElement;
            function getVar(name, fallback){ var v = getComputedStyle(root).getPropertyValue(name); return (v && v.trim()) || fallback; }
            function palette(){ return {
                text: getVar('--text','#1e293b'),
                text2: getVar('--text2','#64748b'),
                muted: getVar('--text-muted','#94a3b8'),
                border: getVar('--border','#cbd5e1'),
                surface: getVar('--surface','#ffffff'),
                c1: getVar('--chart-1','#2563eb'), c2: getVar('--chart-2','#059669'),
                c3: getVar('--chart-3','#ca8a04'), c4: getVar('--chart-4','#be123c'), c5: getVar('--chart-5','#0891b2')
            }; }
            var p = palette();
            var charts = {};
            function hexRgba(hex, a){
                var c = String(hex).replace('#','');
                if(c.length===3) c = c[0]+c[0]+c[1]+c[1]+c[2]+c[2];
                var r = parseInt(c.substr(0,2),16), g = parseInt(c.substr(2,2),16), b = parseInt(c.substr(4,2),16);
                return 'rgba('+r+','+g+','+b+','+a+')';
            }
            function expand(val, n){ return Array.isArray(val)? val : (Array.isArray(n)? Array(n).fill(val) : Array((n&&n.length||1)).fill(val)); }
            function draw(kind, labels, datasets){
                p = palette();
                var common = {responsive: true, maintainAspectRatio: false,
                    plugins: {legend: {labels: {color: p.text, font: {size: 11}}, position: 'bottom'}},
                    scales: {x: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}},
                             y: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}, beginAtZero: true}}};
                if(kind==='category') common.cutout = '70%';
                var n = labels.length;
                var cfg = {type: kind, data: {labels: labels, datasets: datasets.map(function(d){
                    var bg = expand(d.backgroundColor, n);
                    var bd = expand(d.borderColor, n);
                    return Object.assign({borderWidth: 1, fill: false, tension: 0.3}, d, {
                        backgroundColor: bg.map(function(x){ return hexRgba(x, 0.7); }),
                        borderColor: bd.map(function(x){ return hexRgba(x, 1); })
                    });
                })}, options: common};
                var el = document.getElementById('chart-'+kind);
                if(!el) return;
                if(charts[kind]){ charts[kind].data = cfg.data; charts[kind].options = cfg.options; charts[kind].update('resize'); }
                else { charts[kind] = new Chart(el.getContext('2d'), cfg); }
            }
            function animateValue(id, start, end, dur){
                var el = document.getElementById(id); if(!el) return;
                var startTime = null;
                function step(t){ if(!startTime) startTime = t; var progress = Math.min(1,(t - startTime)/dur); el.textContent = Math.floor(progress*(end-start)+start).toLocaleString('en-US'); if(progress<1) requestAnimationFrame(step); }
                requestAnimationFrame(step);
            }
            function updateSvgRings(data){
                var rings = document.querySelectorAll('.svg-ring');
                var kpiVals = {active: data.active_users||0, new: data.new_users||0, deactive: data.deactive_users||0, total: data.total_employees||0};
                var ringColors = {active: p.c1, new: p.c2, deactive: p.c3, total: p.c4};
                rings.forEach(function(ring){
                    var k = ring.dataset.kpi;
                    var target = kpiVals[k];
                    var circumference = Math.PI * 80;
                    var offset = circumference - (target / Math.max(data.total_employees||1, 1) * circumference);
                    ring.style.strokeDashoffset = Math.max(0, offset);
                    var valEl = ring.querySelector('.svg-ring-val');
                    if(valEl) valEl.textContent = target;
                });
            }
            function fetchStats(){
                fetch('/api/dashboard_stats', {headers: {'X-Requested-With': 'fetch'}, credentials: 'same-origin'}).then(function(r){ return r.json(); }).then(function(data){
                    var curBudget = parseInt(document.getElementById('kpi-budget').textContent.replace(/,/g,'')||0);
                    var curExpense = parseInt(document.getElementById('kpi-expense').textContent.replace(/,/g,'')||0);
                    var curTrend = parseInt(document.getElementById('kpi-trend').textContent.replace(/,/g,'')||0);
                    animateValue('kpi-budget', curBudget, data.total_budget||0, 700);
                    animateValue('kpi-expense', curExpense, data.total_expense||0, 700);
                    animateValue('kpi-trend', curTrend, (data.trend&&data.trend.data?data.trend.data.reduce(function(a,b){return a+b;},0):0), 700);
                    document.getElementById('kpi-counts').textContent = (data.employees_count||0) + ' / ' + (data.requisitions_count||0);
                    if(data.trend) draw('trend', data.trend.labels, [{label: 'Expense', data: data.trend.data, backgroundColor: p.c1, borderColor: p.c1}]);
                    if(data.category) draw('category', data.category.labels, [{label: 'Expense', data: data.category.data, backgroundColor: [p.c1,p.c2,p.c3,p.c4,p.c5], borderColor: [p.c1,p.c2,p.c3,p.c4,p.c5]}]);
                    if(data.budget_vs_expense) draw('budget', data.budget_vs_expense.labels, [
                        {label: 'Budget', data: data.budget_vs_expense.budget, backgroundColor: p.c2, borderColor: p.c2},
                        {label: 'Expense', data: data.budget_vs_expense.expense, backgroundColor: p.c1, borderColor: p.c1}
                    ]);
                    updateSvgRings(data);
                    animateValue('kpi-active', parseInt(document.getElementById('kpi-active').textContent)||0, data.active_users||0, 800);
                    animateValue('kpi-new', parseInt(document.getElementById('kpi-new').textContent)||0, data.new_users||0, 800);
                    animateValue('kpi-deactive', parseInt(document.getElementById('kpi-deactive').textContent)||0, data.deactive_users||0, 800);
                    animateValue('kpi-total', parseInt(document.getElementById('kpi-total').textContent)||0, data.total_employees||0, 800);
                }).catch(function(){});
            }
            fetchStats();
            setInterval(fetchStats, 30000);
            new MutationObserver(function(){ fetchStats(); }).observe(root, {attributes: true, attributeFilter: ['data-theme']});
            if(window.matchMedia('(prefers-reduced-motion: reduce)').matches){
                fetchStats();
            }
        })();
        </script>'''

# Find the old content_area assignment in the overview section
# The old template starts after "if not bv_labels:" and the assignment

# Locate the exact old marker
old_marker_start = """        if not bv_labels:
            bv_labels, bv_budget, bv_expense = ['--'], [0], [0]

        content_area = '''
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 18px:
            <div>
                <h2 style="margin: 0; color: var (--text); font-size: 20px;">Dashboard</h2>
                <p style="margin: 3px 0 0 0; color: var (--text-muted); font-size: 13px;">Live business overview</p>
            </div>
        </div>

        <!-- KPI cards: Total Budget, Expense Trend, All Expenses By Category, Expenses Vs Budget -->
        <div class="metrics-grid" style="--gap: 12px;">
            <a class="metric-card kpi-card" href="'''+ lnk_balance +'''" title="Open details" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--accent-soft); color: var(--accent);">💰</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Total Budget</h3>
                        <div class="kpi-val" id="kpi-budget">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">available across members</div>
                    </div>
                </div>
            </a>
            <a class="metric-card kpi-card" href="'''+ lnk_used +'''" title="Open details" style="text-decoration:none;color:inherit;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: #fef2f2; color: var(--text2);">⚡</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Total Expense</h3>
                        <div class="kpi-val" id="kpi-expense">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">used / recharged amount</div>
                    </div>
                </div>
            </a>
            <div class="metric-card kpi-card" style="text-decoration:none;color:inherit;cursor:default;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: var(--accent-soft); color: var(--accent);">📈</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Expense Trend (7d)</h3>
                        <div class="kpi-val" id="kpi-trend">0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">from fund transactions</div>
                    </div>
                </div>
            </div>
            <div class="metric-card kpi-card" style="text-decoration:none;color:inherit;cursor:default;">
                <div class="kpi-wrap">
                    <div class="kpi-icon" style="background: #f0fdf4; color: var(--text2);">✅</div>
                    <div class="kpi-info">
                        <h3 style="margin:0 0 6px 0; color: var(--text2); font-size: 12px; text-transform: uppercase; letter-spacing: .4px;">Members / Requisitions</h3>
                        <div class="kpi-val" id="kpi-counts">0 / 0</div>
                        <div class="kpi-sub" style="color: var(--text-muted); font-size: 11px;">live counts</div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Charts row -->
        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 14px;">
            <div class="panel" style="height: 300px; display: flex; flex-direction: column;">
                <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expense Trend</div>
                <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-trend" style="width: 100%; height: 100%;"></canvas></div>
            </div>
            <div class="panel" style="height: 300px; display: flex; flex-direction: column;">
                <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">All Expenses By Category</div>
                <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-category" style="width: 100%; height: 100%;"></canvas></div>
            </div>
        </div>
        <div class="panel" style="height: 250px; display: flex; flex-direction: column;">
            <div style="color: var(--text2); font-size: 13px; font-weight: 600; padding: 12px 16px 0 16px; border-bottom: 1px solid var(--border); flex: 0 0 auto;">Expenses Vs Budget</div>
            <div style="flex: 1; padding: 12px 16px 16px 16px;"><canvas id="chart-budget" style="width: 100%; height: 100%;"></canvas></div>
        </div>

        <script>
        (function(){
            var root = document.documentElement;
            function getVar(name, fallback){ var v = getComputedStyle(root).getPropertyValue(name); return (v && v.trim()) || fallback; }
            function palette(){ return {
                text: getVar('--text','#1e293b'),
                text2: getVar('--text2','#64748b'),
                muted: getVar('--text-muted','#94a3b8'),
                border: getVar('--border','#cbd5e1'),
                surface: getVar('--surface','#ffffff'),
                c1: getVar('--chart-1','#2563eb'), c2: getVar('--chart-2','#059669'),
                c3: getVar('--chart-3','#ca8a04'), c4: getVar('--chart-4','#be123c'), c5: getVar('--chart-5','#0891b2')
            }; }
            var p = palette();
            var charts = {};
            function hexRgba(hex, a){
                var c = String(hex).replace('#','');
                if(c.length===3) c = c[0]+c[0]+c[1]+c[1]+c[2]+c[2];
                var r = parseInt(c.substr(0,2),16), g = parseInt(c.substr(2,2),16), b = parseInt(c.substr(4,2),16);
                return 'rgba('+r+','+g+','+b+','+a+')';
            }
            function expand(val, n){ return Array.isArray(val)? val : (Array.isArray(n)? Array(n).fill(val) : Array((n&&n.length||1)).fill(val)); }
            function draw(kind, labels, datasets){
                p = palette();
                var common = {responsive: true, maintainAspectRatio: false,
                    plugins: {legend: {labels: {color: p.text, font: {size: 11}}, position: 'bottom'}},
                    scales: {x: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}},
                             y: {ticks: {color: p.text2, font: {size: 10}}, grid: {color: p.border}, beginAtZero: true}}};
                if(kind==='category') common.cutout = '70%';
                var n = labels.length;
                var cfg = {type: kind, data: {labels: labels, datasets: datasets.map(function(d){
                    var bg = expand(d.backgroundColor, n);
                    var bd = expand(d.borderColor, n);
                    return Object.assign({borderWidth: 1, fill: false, tension: 0.3}, d, {
                        backgroundColor: bg.map(function(x){ return hexRgba(x, 0.7); }),
                        borderColor: bd.map(function(x){ return hexRgba(x, 1); })
                    });
                })}, options: common};
                var el = document.getElementById('chart-'+kind);
                if(!el) return;
                if(charts[kind]){ charts[kind].data = cfg.data; charts[kind].options = cfg.options; charts[kind].update('resize'); }
                else { charts[kind] = new Chart(el.getContext('2d'), cfg); }
            }
            function animateValue(id, start, end, dur){
                var el = document.getElementById(id); if(!el) return;
                var startTime = null;
                function step(t){ if(!startTime) startTime = t; var progress = Math.min(1,(t - startTime)/dur); el.textContent = Math.floor(progress*(end-start)+start).toLocaleString('en-US'); if(progress<1) requestAnimationFrame(step); }
                requestAnimationFrame(step);
            }
            function fetchStats(){
                fetch('/api/dashboard_stats', {headers: {'X-Requested-With': 'fetch'}, credentials: 'same-origin'}).then(function(r){ return r.json(); }).then(function(data){
                    var curBudget = parseInt(document.getElementById('kpi-budget').textContent.replace(/,/g,'')||0);
                    var curExpense = parseInt(document.getElementById('kpi-expense').textContent.replace(/,/g,'')||0);
                    var curTrend = parseInt(document.getElementById('kpi-trend').textContent.replace(/,/g,'')||0);
                    animateValue('kpi-budget', curBudget, data.total_budget||0, 700);
                    animateValue('kpi-expense', curExpense, data.total_expense||0, 700);
                    animateValue('kpi-trend', curTrend, (data.trend&&data.trend.data?data.trend.data.reduce(function(a,b){return a+b;},0):0), 700);
                    document.getElementById('kpi-counts').textContent = (data.employees_count||0) + ' / ' + (data.requisitions_count||0);
                    if(data.trend) draw('trend', data.trend.labels, [{label: 'Expense', data: data.trend.data, backgroundColor: p.c1, borderColor: p.c1}]);
                    if(data.category) draw('category', data.category.labels, [{label: 'Expense', data: data.category.data, backgroundColor: [p.c1,p.c2,p.c3,p.c4,p.c5], borderColor: [p.c1,p.c2,p.c3,p.c4,p.c5]}]);
                    if(data.budget_vs_expense) draw('budget', data.budget_vs_expense.labels, [
                        {label: 'Budget', data: data.budget_vs_expense.budget, backgroundColor: p.c2, borderColor: p.c2},
                        {label: 'Expense', data: data.budget_vs_expense.expense, backgroundColor: p.c1, borderColor: p.c1}
                    ]);
                }).catch(function(){});
            }
            fetchStats();
            setInterval(fetchStats, 4000);
            new MutationObserver(function(){ fetchStats(); }).observe(root, {attributes: true, attributeFilter: ['data-theme']});
        })();
        </script>"""

print(f"Current content length: {len(content)}")
print(f"Looking for old marker...")

if old_marker_start in content:
    print("Found old marker! Replacing...")
    content = content.replace(old_marker_start, new_overview)
    print("Dashboard overview template replaced successfully!")
else:
    print("ERROR: Could not find old marker")
    # Try to find it differently
    idx = content.find("content_area = '''\n        <div style=\"display: flex")
    if idx >= 0:
        print(f"Found alternative marker at {idx}")
    else:
        print("Alternative marker not found either")
        # Show what's around line 2010
        lines = content.split('\n')
        for i in range(2008, 2015):
            if i < len(lines):
                print(f"Line {i+1}: {repr(lines[i][:100])}")

# ============================================================
# 2. API endpoint: extend api_dashboard_stats()
# ============================================================
old_api_marker = """    return jsonify({
        'total_budget': total_balance,
        'total_expense': total_used,
        'employees_count': len(employees),
        'requisitions_count': len(requisitions),
        'trend': {'labels': trend_labels, 'data': trend_data},
        'category': {'labels': cat_labels, 'data': cat_data},
        'budget_vs_expense': {'labels': bv_labels, 'budget': bv_budget, 'expense': bv_expense}
    })"""

new_api_marker_end = """    # New KPI fields
    active_users = len([emp for emp in employees if int(emp['used'] or 0) > 0])
    new_users = len([emp for emp in employees if int(emp['balance'] or 0) > 0])
    deactive_users = len([emp for emp in employees if int(emp['used'] or 0) == 0 and int(emp['balance'] or 0) > 0])

    # Monthly bars (last 5 months + current)
    month_labels = ['Jan','Feb','Mar','Apr','May']
    month_data = [0,0,0,0,0]
    try:
        mconn = sqlite3.connect(DB_NAME)
        mconn.row_factory = sqlite3.Row
        for r in mconn.execute("SELECT strftime('%b', entry_date) as month, SUM(amount) AS amt FROM fund_transactions GROUP BY month ORDER BY entry_date LIMIT 5"):
            month_data[month_labels.index(r['month'])] = int(r['amt'] or 0)
        mconn.close()
    except Exception:
        pass

    # Category rows with percentages
    cat_rows = []
    for emp in employees:
        used = int(emp['used'] or 0)
        balance = int(emp['balance'] or 0)
        total = used + balance
        pct = (used / total * 100) if total > 0 else 0
        cat_rows.append({
            'name': esc(emp['name']),
            'used': used,
            'balance': balance,
            'percentage': round(pct, 1)
        })

    # Table rows: serial # + employee data
    table_rows = []
    for idx, emp in enumerate(employees, 1):
        used = int(emp['used'] or 0)
        balance = int(emp['balance'] or 0)
        table_rows.append({
            '#': idx,
            'name': esc(emp['name']),
            'used': used,
            'balance': balance,
            'status': 'Active' if used > 0 else ('New' if balance > 0 and used == 0 else 'Deactive')
        })

    return jsonify({
        'total_budget': total_balance,
        'total_expense': total_used,
        'active_users': active_users,
        'new_users': new_users,
        'deactive_users': deactive_users,
        'total_employees': len(employees),
        'requisitions_count': len(requisitions),
        'trend': {'labels': trend_labels, 'data': trend_data},
        'category': {'labels': cat_labels, 'data': cat_data},
        'budget_vs_expense': {'labels': bv_labels, 'budget': bv_budget, 'expense': bv_expense},
        'monthly_bars': {'labels': month_labels, 'data': month_data},
        'category_rows': cat_rows,
        'table_rows': table_rows
    })"""

if old_api_marker in content:
    print("Found old API marker! Replacing...")
    content = content.replace(old_api_marker, new_api_marker_end)
    print("API endpoint extended successfully!")
else:
    print("ERROR: Could not find old API marker")
    sys.exit(1)

# ============================================================
# 3. Save modified content
# ============================================================
with open(PATH, "w", encoding="utf-8") as f:
    f.write(content)

print(f"\nAll modifications saved to {PATH}")
sys.exit(0)