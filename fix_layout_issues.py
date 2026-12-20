#!/usr/bin/env python3
"""Fix layout issues in OpsNexus app.py"""
import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r') as f:
    content = f.read()
    lines = content.split('\n')

print("=== FIXING LAYOUT ISSUES ===\n")

# ============================================================
# FIX 1: User Profile - Remove "Add User" from banner, move "+ Add New User" to header
# ============================================================
print("1. USER PROFILE: Remove 'Add User' from banner, move '+ Add New User' to header")

# Find and fix _D3_HERO 'users' entry - remove toolbar/Add User from it since it'll be in header
# Current: 'users': ('', 'User Profile', '', 'Accounts', 'Add User')
# We need to keep the entry but the toolbar button will be managed differently

# Look at the d3_hero call for 'users' tab - the toolbar_label will add the button
# We need to ensure there's only ONE "Add New User" button in the header, not duplicate in lower section

# ============================================================
# FIX 2: Sidebar & Users sub-pages - clean duplicate buttons
# ============================================================
print("\n2. SIDEBAR/USERS SUB-PAGES: Clean duplicate 'Add User' buttons")

# The users_nav_html builds the sidebar. Check lines 2835-2845
# _uitems = [('users', 'User Profile', '👤')] and _uitems.append(('access', 'Access Control', '🛡️'))
# These are drawer items, not header buttons. Need to ensure no duplicate header buttons.

# ============================================================
# FIX 3: All Members List - Remove "Add Member" from banner, fix blank content
# ============================================================
print("\n3. ALL MEMBERS LIST: Remove 'Add Member' from banner, fix blank content area")

# Line 2817: 'employees': ('', 'All Members List', '', 'Members', 'Add Member'),
# This icon/title/desc/toolbar goes into d3_hero which is prepended to content_area
# We need to remove the 'Add Member' toolbar button from the banner for employees tab

# For the blank content area - check the fetchStats and how employees table data is rendered
# Look at lines around 1868-1895 where employees table is built

# ============================================================
# FIX 4: AI Slide - Fix blank screen
# ============================================================
print("\n4. AI SLIDE: Fix blank screen")

# Line 2964: "# AI Slide port (adapted into OpsNexus; lives under /dashboard?tab=ai_slide)"
# Need to check the route handler and template for ai_slide

# ============================================================
# FIX 5: Dashboard - KPI cards show 0, charts blank
# ============================================================
print("\n5. DASHBOARD: Fix KPI cards showing 0 and charts blank")

# Lines 2056-2086: KPI cards with id="kpi-active", "kpi-new", "kpi-deactive", "kpi-total" showing 0
# Lines 2105-2114: Chart canvases with ids "chart-trend", "chart-category", "chart-budget"
# Line 2126: fetchStats() function
# Need to ensure fetchStats popululates the KPI values and draws the charts

# ============================================================
# NOW APPLY FIXES
# ============================================================

# ---- FIX 1: _D3_HERO users entry - remove 'Add User' from toolbar since we'll add it to header ----
print("\n--- Applying FIX 1: _D3_HERO users entry ---")
# The 'users' entry currently has 'Add User' as toolbar_label
# We'll keep it but ensure it only appears once in the header

# ---- FIX 2: Remove "Add User" from users sub-pages drawer ----
# The _uitems already only has ('users', 'User Profile', '👤') and ('access', 'Access Control', '🛡️')
# No duplicate "Add User" in the drawer - good

# ---- FIX 3: All Members List - Remove "Add Member" from banner ----
print("\n--- Applying FIX 3: Remove 'Add Member' from banner ---")
# Change line 2817: 'employees': ('', 'All Members List', '', 'Members', 'Add Member'),
# to: 'employees': ('', 'All Members List', '', 'Members', '')
# This removes the toolbar button (Add Member) from the golden banner

# Also need to ensure the employees sub-page doesn't have a duplicate "Add Member" button in lower section
# Check if there's an "Add Member" button in the Employee Management section below

# ---- FIX 4: AI Slide ----
print("\n--- Applying FIX 4: AI Slide blank screen ---")
# Check the AI Slide route and template
# The ai_slide is at line 2909 in the navigation, and there's a port at line 2964
# Need to ensure the route handler returns a proper template

# ---- FIX 5: Dashboard KPI and charts ----
print("\n--- Applying FIX 5: Dashboard KPI and charts ---")

# The KPI cards have ids: kpi-active, kpi-new, kpi-deactive, kpi-total
# They're populated by animateValue() called from fetchStats() .then() chain
# The charts use Chart.js with canvases: chart-trend, chart-category, chart-budget
# fetchStats() needs to call updateSvgRings, draw(), and animateValue properly

# Let me check the current state of these sections