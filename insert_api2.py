#!/usr/bin/env python
"""Insert dashboard API endpoints into app.py"""
import re

path = r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py'

with open(path, 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the line after "return api_ai_history()" and before "@app.route('/verify'"
insert_idx = None
for i, line in enumerate(lines):
    if 'return api_ai_history()' in line:
        # Find the next @app.route
        for j in range(i+1, len(lines)):
            if lines[j].strip().startswith('@app.route'):
                insert_idx = j
                break
        break

if insert_idx is None:
    print("Could not find insertion point")
else:
    print(f"Inserting at line {insert_idx+1}")
    
    new_endpoints = '''\n# ===== Dashboard Live API Endpoints =====\n@app.route('/api/dashboard/kpi')\ndef api_dashboard_kpi():\n    """Return live KPI data for dashboard cards."""\n    if not session.get('logged_in'):\n        return jsonify({'error': 'unauthorized'}), 401\n    \n    can_mem = perm('members', 'view')\n    can_req = perm('requisitions', 'view')\n    \n    conn = sqlite3.connect(DB_NAME)\n    conn.row_factory = sqlite3.Row\n    \n    # Total members\n    total_members = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] if can_mem else 0\n    \n    # Active members (have balance > 0 or used > 0)\n    active_members = conn.execute("SELECT COUNT(*) FROM employees WHERE balance > 0 OR used > 0").fetchone()[0] if can_mem else 0\n    \n    # New members this month\n    current_month = datetime.now().strftime('%Y-%m')\n    new_members = conn.execute(\n        "SELECT COUNT(*) FROM employees WHERE strftime('%Y-%m', created_date) = ?", \n        (current_month,)\n    ).fetchone()[0] if can_mem else 0\n    \n    # Inactive members\n    inactive_members = total_members - active_members\n    \n    # Budget data\n    total_budget = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Deposit'").fetchone()[0]\n    total_expenses = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Expense'").fetchone()[0]\n    total_approved_req = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM requisitions WHERE status = 'Approved'").fetchone()[0]\n    \n    # Monthly expense trend (last 6 months)\n    months = []\n    expense_trend = []\n    for i in range(5, -1, -1):\n        d = datetime.now() - timedelta(days=30*i)\n        month_key = d.strftime('%Y-%m')\n        month_label = d.strftime('%b %Y')\n        months.append(month_label)\n        amt = conn.execute(\n            "SELECT COALESCE(SUM(amount), 0) FROM requisitions WHERE status = 'Approved' AND strftime('%Y-%m', created_date) = ?",\n            (month_key,)\n        ).fetchone()[0]\n        expense_trend.append(amt)\n    \n    # Expense categories (by requisition type)\n    cat_rows = conn.execute(\"\"\"\n        SELECT type, COALESCE(SUM(amount), 0) as total\n        FROM requisitions\n        WHERE status = 'Approved' AND amount > 0\n        GROUP BY type\n    \"\"\").fetchall()\n    categories = [{'type': r['type'], 'total': r['total']} for r in cat_rows]\n    \n    conn.close()\n    \n    return jsonify({\n        'total_members': total_members,\n        'active_members': active_members,\n        'new_members': new_members,\n        'inactive_members': inactive_members,\n        'total_budget': total_budget,\n        'total_expenses': total_expenses + total_approved_req,\n        'expense_trend': expense_trend,\n        'expense_months': months,\n        'categories': categories,\n        'timestamp': datetime.now().isoformat()\n    })\n\n\n@app.route('/api/dashboard/expenses_vs_budget')\ndef api_dashboard_expenses_vs_budget():\n    """Return expenses vs budget table data."""\n    if not session.get('logged_in'):\n        return jsonify({'error': 'unauthorized'}), 401\n    \n    can_mem = perm('members', 'view')\n    can_req = perm('requisitions', 'view')\n    \n    conn = sqlite3.connect(DB_NAME)\n    conn.row_factory = sqlite3.Row\n    \n    # Get budget deposits\n    total_budget = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Deposit'").fetchone()[0]\n    \n    # Get expenses by category (requisition types)\n    cat_rows = conn.execute(\"\"\"\n        SELECT type, COALESCE(SUM(amount), 0) as total\n        FROM requisitions\n        WHERE status = 'Approved' AND amount > 0\n        GROUP BY type\n    \"\"\").fetchall()\n    \n    # Get monthly expenses\n    monthly_rows = conn.execute(\"\"\"\n        SELECT strftime('%Y-%m', created_date) as month, COALESCE(SUM(amount), 0) as total\n        FROM requisitions\n        WHERE status = 'Approved' AND amount > 0\n        GROUP BY strftime('%Y-%m', created_date)\n        ORDER BY month DESC\n        LIMIT 12\n    \"\"\").fetchall()\n    \n    conn.close()\n    \n    return jsonify({\n        'total_budget': total_budget,\n        'categories': [{'type': r['type'], 'total': r['total']} for r in cat_rows],\n        'monthly': [{'month': r['month'], 'total': r['total']} for r in monthly_rows],\n        'timestamp': datetime.now().isoformat()\n    })\n\n\n'''
    
    lines.insert(insert_idx, new_endpoints)
    
    with open(path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    print("API endpoints inserted successfully")