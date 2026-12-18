from flask import Flask, render_template_string, request, redirect, url_for, session, jsonify, g, has_request_context, Response, send_file
import base64
from letterhead_data import LETTERHEAD_B64
from werkzeug.security import generate_password_hash, check_password_hash
import random
import secrets
import sqlite3
import os
import shutil
import tempfile
import re
import json
import html
from datetime import datetime as _DT, timedelta as _TD, timezone as _TZ
import hashlib
import hmac
import io
import time
import requests
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn, nsdecls
from pptx.util import Inches as In, Pt

app = Flask(__name__)
# NOTE: Production-e environment variable diye set korben (SECRET_KEY, ADMIN_IDENTIFIER, ADMIN_PASSWORD)
app.secret_key = os.environ.get('SECRET_KEY', 'opsnexus_secret_key')
# Stay logged in for 12 hours (refreshed on every click) so the session does not drop while working
app.config['PERMANENT_SESSION_LIFETIME'] = _TD(hours=12)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

ADMIN_IDENTIFIER = os.environ.get('ADMIN_IDENTIFIER', "tanvir.hassan7242@gmail.com")
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', "T@nv1r#2022")

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_NAME = os.path.join(APP_DIR, 'fu_infotech.db')
if os.environ.get('VERCEL') == '1':
    DB_NAME = os.path.join(tempfile.gettempdir(), 'fu_infotech.db')
    if not os.path.exists(DB_NAME):
        shutil.copy2(os.path.join(APP_DIR, 'fu_infotech.db'), DB_NAME)
DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

# ===========================================================================
# AI SLIDE MAKER  (integrated from the standalone AI Slide project)
# ===========================================================================
# Env: GEMINI_API_KEY, PEXELS_API_KEY (photos), GROQ_API_KEY (backup AI)
AI_THEMES = {
    "Midnight": ("0B1026", "1E2A5A", "1B2450", "5EEAD4", "F4F7FF"),
    "Ivory": ("FBF8F1", "EDE6D6", "FFFFFF", "C2410C", "26221C"),
    "Emerald": ("052E2B", "0F5C4F", "0E4A41", "FBBF24", "F0FDF9"),
    "Royal": ("1E0B36", "4C1D95", "351663", "F0ABFC", "FAF5FF"),
    "Sky": ("EFF6FF", "CFE2FF", "FFFFFF", "1D4ED8", "12213D"),
}
AI_TYPES = {
    "Education": "learning objectives, key concepts, examples, summary, questions",
    "Business Pitch": "problem, solution, market, business model, roadmap",
    "Project Report": "overview, progress, results, challenges, next steps",
    "Marketing Plan": "audience, goals, channels, campaign, budget",
    "Research": "background, question, method, findings, conclusion",
    "Product Launch": "need, product, features, pricing, timeline",
    "Portfolio": "introduction, skills, experience, projects, contact",
}
AI_AUD = {
    "Education": ["School students", "University students", "Teachers", "Parents", "General learners"],
    "Business Pitch": ["Investors", "Potential customers", "Business partners", "Executive team", "Mentors and judges"],
    "Project Report": ["Manager or supervisor", "Team members", "Clients", "Stakeholders", "Board of directors"],
    "Marketing Plan": ["Marketing team", "Management", "Clients", "Sales team", "Investors"],
    "Research": ["Academic panel", "Supervisors", "Researchers and peers", "Students", "General audience"],
    "Product Launch": ["Customers", "Media and press", "Sales team", "Investors", "Internal team"],
    "Portfolio": ["Hiring managers", "Clients", "Recruiters", "Admissions committee", "Peers and community"],
}
AI_ICONS = {"Education": "\U0001F4DA", "Business Pitch": "\U0001F4BC", "Project Report": "\U0001F4CB",
            "Marketing Plan": "\U0001F4E3", "Research": "\U0001F52C", "Product Launch": "\U0001F680",
            "Portfolio": "\U0001F3A8"}
AI_BN = re.compile(r'[\u0980-\u09ff]')
AI_SLIDE_CSS = '''
* { box-sizing: border-box; }
body { margin: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; background: #0b1026; color: #e2e8f0; }
.topbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 12px 20px; background: #111a3a; border-bottom: 1px solid #26335c; position: sticky; top: 0; z-index: 50; }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 18px; }
.logo { width: 34px; height: 34px; display: grid; place-items: center; border-radius: 10px; background: linear-gradient(135deg, #5eead4, #818cf8); color: #0b1026; }
.brand-sub { color: #94a3b8; font-weight: 500; font-size: 13px; margin-left: 6px; }
.top-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.quota { font-size: 12px; color: #94a3b8; background: #0b1026; border: 1px solid #26335c; padding: 6px 10px; border-radius: 999px; }
.quota.low { color: #fca5a5; border-color: #7f1d1d; }
.layout { display: grid; grid-template-columns: 340px 1fr; gap: 16px; padding: 16px; align-items: start; }
@media (max-width: 1000px) { .layout { grid-template-columns: 1fr; } }
.panel { background: #111a3a; border: 1px solid #26335c; border-radius: 14px; padding: 16px; margin-bottom: 16px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.panel-title { font-weight: 700; font-size: 16px; }
.preview-tools { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.muted { color: #94a3b8; }
.field { margin-bottom: 12px; display: flex; flex-direction: column; gap: 6px; }
.field label { font-size: 13px; color: #cbd5e1; font-weight: 600; }
input, select, textarea { background: #0b1026; color: #e2e8f0; border: 1px solid #26335c; border-radius: 8px; padding: 9px 11px; font: inherit; width: 100%; }
textarea { resize: vertical; }
.grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.row { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.check { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #cbd5e1; }
.check input { width: auto; }
button { font: inherit; border-radius: 8px; padding: 9px 14px; cursor: pointer; border: 1px solid transparent; }
button:disabled { opacity: .5; cursor: not-allowed; }
.primary { background: linear-gradient(135deg, #5eead4, #818cf8); color: #0b1026; font-weight: 700; }
.ghost { background: #1b2450; color: #e2e8f0; border-color: #26335c; }
.ghost:hover { background: #243164; }
.small { padding: 6px 10px; font-size: 13px; }
.danger { color: #fca5a5; }
.hint { font-size: 12px; color: #94a3b8; margin-top: 10px; }
.stage { background: #0b1026; border: 1px solid #26335c; border-radius: 12px; padding: 10px; overflow: auto; }
.slide-inner { min-height: 420px; display: flex; flex-direction: column; justify-content: center; }
.preview-foot { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
.status { font-size: 13px; margin-top: 10px; min-height: 18px; }
.status.ok { color: #86efac; }
.status.err { color: #fca5a5; }
.log { max-height: 220px; overflow: auto; background: #0b1026; border: 1px solid #26335c; border-radius: 8px; padding: 8px; font-size: 12px; margin-top: 10px; }
.log-line { padding: 3px 0; border-bottom: 1px solid #1b2450; }
.log-line.ok { color: #86efac; }
.log-line.err { color: #fca5a5; }
.log-line.info { color: #cbd5e1; }
.menu { position: fixed; right: 16px; top: 64px; background: #111a3a; border: 1px solid #26335c; border-radius: 12px; padding: 10px; display: flex; flex-direction: column; gap: 6px; z-index: 100; min-width: 220px; }
.menu-head { font-weight: 700; font-size: 13px; color: #94a3b8; }
.modal { position: fixed; inset: 0; background: rgba(2,6,23,.75); display: grid; place-items: center; z-index: 200; padding: 20px; }
.modal.hidden { display: none; }
.modal-box { background: #111a3a; border: 1px solid #26335c; border-radius: 14px; padding: 16px; width: min(680px, 95vw); max-height: 85vh; overflow: auto; }
.modal-box.wide { width: min(900px, 96vw); }
.hist-list, .pm-list { display: flex; flex-direction: column; gap: 8px; margin-top: 10px; }
.hist-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; background: #0b1026; border: 1px solid #26335c; border-radius: 10px; padding: 10px; }
.toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: #111a3a; border: 1px solid #26335c; color: #e2e8f0; padding: 10px 16px; border-radius: 10px; z-index: 300; transition: opacity .3s; }
.toast.err { border-color: #7f1d1d; color: #fca5a5; }
.busy #go { opacity: .6; }
@media print { body { background: #fff; color: #000; } .topbar, .layout > aside, .preview-foot, .preview-tools, .log, .menu, .modal, .toast { display: none !important; } .layout { display: block; padding: 0; } .panel { border: none; padding: 0; } }'''


# ---------------------------------------------------------------------------
# Helper functions (XSS protection / validation)
# ---------------------------------------------------------------------------
def esc(value):
    """HTML escape for text and attribute values."""
    return html.escape('' if value is None else str(value), quote=True)


def js_attr(value):
    """Safe JS literal to be used inside an HTML attribute (onclick="...")."""
    return html.escape(json.dumps(value), quote=True)


def js_str(value):
    """Safe JS string literal to be used inside a <script> block."""
    return json.dumps(value).replace('</', '<\\/')


def safe_date(value):
    value = (value or '').strip()
    return value if DATE_RE.match(value) else ''


def fmt_msg(msg):
    """Escape message but keep the harmless <b></b> tags used by the app."""
    m = html.escape(msg or '')
    return m.replace('&lt;b&gt;', '<b>').replace('&lt;/b&gt;', '</b>')


def popup_info(msg):
    """Return (icon, title, text) for the centered popup, matched to the action."""
    m = (msg or '').strip()
    low = m.lower()
    if low.startswith('error') or low.startswith('invalid') or low == 'requisition not found!':
        text = m.split(':', 1)[1].strip() if low.startswith('error:') else m
        return 'error', 'Action Failed!', text
    if low.startswith('no ') and 'selected' in low:
        return 'warning', 'Nothing Selected!', m
    if 'added successfully' in low:
        return 'success', 'Member Added!', m
    if low.startswith('balance updated'):
        return 'success', 'Balance Updated!', m
    if low.startswith('profile settings'):
        return 'success', 'Profile Updated!', m
    if 'submitted successfully' in low:
        return 'success', 'Requisition Submitted!', m
    if low.startswith('requisition') and 'rejected' in low:
        return 'error', 'Requisition Rejected!', m
    if low.startswith('requisition') and 'approved' in low:
        return 'success', 'Requisition Approved!', m
    if low.startswith('requisition') and 'pending' in low:
        return 'info', 'Status Changed!', m
    if low.startswith('requisition') and 'updated' in low:
        return 'success', 'Requisition Updated!', m
    if low.startswith('fund'):
        return 'success', 'Fund Updated!', m
    if low.startswith('access control'):
        return 'success', 'Access Control Saved!', m
    return 'success', 'Success!', m


def _swal_cleanup():
    """Remove any leftover SweetAlert2 modals/backdrops from the DOM so they never stick."""
    return """
        try {
            document.querySelectorAll('.swal2-container, .swal2-backdrop, [class*="swal2-"]').forEach(function(el){
                if (el && el.parentNode) el.parentNode.removeChild(el);
            });
        } catch(e) {}
        try { Swal.close(); } catch(e) {}
"""


def _swal_close_and_clear(param_name):
    """Close modal, strip backdrop from DOM, clear URL trigger param, and stop re-showing."""
    return _swal_cleanup() + """
        const u = new URL(window.location);
        u.searchParams.delete('""" + param_name + """');
        window.history.replaceState({}, '', u);
"""


def to_int(value, default=0):
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return default


def is_owner():
    """The fixed owner account: logs in as HR post but has full (admin-level) access."""
    return bool(session.get('logged_in') and session.get('owner')
                and (session.get('user') or '').lower() == ADMIN_IDENTIFIER.lower())


def is_full():
    """Full access = real Admin role OR the fixed owner (HR post)."""
    return bool(session.get('logged_in') and (session.get('role') == 'Admin' or is_owner()))


REPORT_META = [
    ('mobile_bill', '📱', 'Monthly Mobile Bill Report', 'Member-wise mobile balance, usage and bill updates for a month'),
    ('requisition_stats', '📊', 'Monthly Requisition Statistics', 'Approved / pending / rejected counts and type-wise breakdown'),
    ('user_report', '👤', 'User Management Report', 'All system users, roles, status and new accounts'),
    ('balance_report', '💰', 'Operator & Balance Report', 'Operator-wise members, balance, usage and low-balance list'),
    ('activity_report', '🕒', 'Activity Log Report', 'Everything that happened in the system during a month'),
    ('fund_report', '💼', 'Fund Management Report', 'Monthly fund received, spent, closing balance and full monitoring'),
]


# ---------------------------------------------------------------------------
# RECYCLE BIN (HR only): every deleted user / member / requisition is kept here
# with full details and who deleted it.
# ---------------------------------------------------------------------------
def recycle_ensure(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS recycle_bin (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_type TEXT NOT NULL,
        item_ref INTEGER,
        item_title TEXT,
        item_data TEXT,
        deleted_by_name TEXT,
        deleted_by_role TEXT,
        deleted_by_uid TEXT,
        deleted_by_email TEXT,
        deleted_at TEXT
    )""")

def recycle_add(conn, item_type, item_ref, title, data):
    """Store a snapshot of a deleted record. `data` is a dict (never include password hashes)."""
    recycle_ensure(conn)
    now = _DT.now(_TZ(_TD(hours=6))).strftime('%Y-%m-%d %H:%M:%S')
    conn.execute(
        "INSERT INTO recycle_bin (item_type,item_ref,item_title,item_data,deleted_by_name,deleted_by_role,deleted_by_uid,deleted_by_email,deleted_at) VALUES (?,?,?,?,?,?,?,?,?)",
        (item_type, item_ref, title, json.dumps(data, ensure_ascii=False, default=str),
         session.get('name') or '', session.get('role') or '', session.get('user_id') or '',
         session.get('user') or '', now))

def column_exists(cursor, table, column):
    return any(row[1] == column for row in cursor.execute(f"PRAGMA table_info({table})").fetchall())


def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            designation TEXT NOT NULL,
            operator TEXT NOT NULL,
            balance INTEGER DEFAULT 0,
            used INTEGER DEFAULT 0,
            created_date DATE DEFAULT CURRENT_DATE
        )
    ''')
    # SQLite does not allow ADD COLUMN with a non-constant default, so add plain column then fill it
    if not column_exists(cursor, 'employees', 'created_date'):
        cursor.execute("ALTER TABLE employees ADD COLUMN created_date DATE")
        cursor.execute("UPDATE employees SET created_date = date('now') WHERE created_date IS NULL")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS requisitions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            emp_name TEXT NOT NULL,
            type TEXT NOT NULL,
            details TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            created_date DATE DEFAULT CURRENT_DATE,
            remark TEXT
        )
    ''')
    if not column_exists(cursor, 'requisitions', 'created_date'):
        cursor.execute("ALTER TABLE requisitions ADD COLUMN created_date DATE")
        cursor.execute("UPDATE requisitions SET created_date = date('now') WHERE created_date IS NULL")
    # Reject remark column (auto-migrates old databases without losing data)
    if not column_exists(cursor, 'requisitions', 'remark'):
        cursor.execute("ALTER TABLE requisitions ADD COLUMN remark TEXT")

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS app_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            user_id TEXT NOT NULL UNIQUE COLLATE NOCASE,
            email TEXT UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('Admin','HR','Member')),
            status TEXT NOT NULL DEFAULT 'Active',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            approved_by TEXT,
            approved_at DATETIME
        )
    ''')
    schema_row = cursor.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='app_users'").fetchone()
    if schema_row and "'HR'" not in (schema_row[0] or ""):
        cursor.execute('''
            CREATE TABLE app_users_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                user_id TEXT NOT NULL UNIQUE COLLATE NOCASE,
                email TEXT UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('Admin','HR','Member')),
                status TEXT NOT NULL DEFAULT 'Active',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                approved_by TEXT,
                approved_at DATETIME
            )
        ''')
        cursor.execute('''INSERT INTO app_users_new
            (id,full_name,user_id,email,password_hash,role,status,created_at)
            SELECT id,full_name,user_id,email,password_hash,role,status,created_at FROM app_users''')
        cursor.execute('DROP TABLE app_users')
        cursor.execute('ALTER TABLE app_users_new RENAME TO app_users')
    if not column_exists(cursor, 'app_users', 'approved_by'):
        cursor.execute("ALTER TABLE app_users ADD COLUMN approved_by TEXT")
    if not column_exists(cursor, 'app_users', 'approved_at'):
        cursor.execute("ALTER TABLE app_users ADD COLUMN approved_at DATETIME")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            action TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # --- Forgot password / self sign-up: OTP is delivered to HR via notification bell ---
    if not column_exists(cursor, 'app_users', 'phone'):
        cursor.execute("ALTER TABLE app_users ADD COLUMN phone TEXT")
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS auth_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT NOT NULL UNIQUE,
            purpose TEXT NOT NULL,
            full_name TEXT,
            email TEXT,
            phone TEXT,
            password_hash TEXT,
            target_user_id INTEGER,
            otp TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'pending',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hr_notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            kind TEXT NOT NULL,
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            request_id INTEGER,
            is_read INTEGER NOT NULL DEFAULT 0,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    # --- who did each activity (per-user activity log), fund ledger, access-control table ---
    for _col in ('actor_key', 'actor_name', 'actor_role'):
        if not column_exists(cursor, 'activity_logs', _col):
            cursor.execute("ALTER TABLE activity_logs ADD COLUMN %s TEXT" % _col)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS fund_ledger (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            entry_date TEXT NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('in','out')),
            amount INTEGER NOT NULL CHECK(amount > 0),
            source TEXT,
            note TEXT,
            created_by_key TEXT,
            created_by_name TEXT,
            created_at TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS role_permissions (
            role TEXT NOT NULL,
            module TEXT NOT NULL,
            action TEXT NOT NULL,
            allowed INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (role, module, action)
        )
    ''')
    # Owner account is permanently on the HR post (no data is deleted, only the role value is set)
    cursor.execute("UPDATE app_users SET role='HR' WHERE (email=? COLLATE NOCASE OR user_id=? COLLATE NOCASE) AND role!='HR'",
                   (ADMIN_IDENTIFIER, ADMIN_IDENTIFIER))
    # --- AI Slide Maker tables (usage quota + generated deck history) ---
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_slide_usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_key TEXT NOT NULL,
            day TEXT NOT NULL,
            kind TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_key, day, kind)
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_slide_history (
            id TEXT PRIMARY KEY,
            user_key TEXT NOT NULL,
            title TEXT NOT NULL,
            slides INTEGER NOT NULL DEFAULT 0,
            created TEXT NOT NULL,
            data TEXT NOT NULL,
            lang TEXT,
            theme TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()
DEFAULT_SETTINGS={'company_name':'OpsNexus','currency_symbol':'৳','date_format':'DD-MM-YYYY','rows_per_page':'10','active_operators':['GP','Robi','Banglalink','Airtel','Teletalk'],'operator_prefixes':{'GP':'017,013','Robi':'018','Banglalink':'019,014','Airtel':'016','Teletalk':'015'},'default_balance':'0','min_balance':'0','max_balance':'100000','low_balance_limit':'100','designations':'Executive, Manager, Officer, Staff','allow_duplicate_phone':False,'default_member_status':'active','requisition_types':'Phone Bill Increase, Accessories, Others','reject_remark_required':True,'max_requisition_amount':'50000','approval_roles':['Admin','HR'],'otp_expiry':'5','session_timeout':'30','wrong_login_limit':'5','otp_login_enabled':True,'notifications_enabled':True,'requisition_notifications':True,'low_balance_notifications':True,'log_retention_days':'90','print_header':'Official Company Report','print_footer':'System Generated Report','show_prepared_by':True,'show_approved_by':True,'theme_mode':'light','admin_password':''}
def load_settings():
 c=sqlite3.connect(DB_NAME); c.execute('CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
 rows=c.execute('SELECT key,value FROM app_settings').fetchall(); c.close(); d=dict(DEFAULT_SETTINGS)
 for k,v in rows:
  try:d[k]=json.loads(v)
  except (ValueError,TypeError):d[k]=v
 return d
def save_settings(d):
 c=sqlite3.connect(DB_NAME); c.execute('CREATE TABLE IF NOT EXISTS app_settings(key TEXT PRIMARY KEY,value TEXT NOT NULL)')
 for k,v in d.items(): c.execute('INSERT INTO app_settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',(k,json.dumps(v,ensure_ascii=False)))
 c.commit(); c.close()
otp_storage = {}

# ===========================================================================
# ACTIVITY-LOG OWNER  /  ACCESS CONTROL  /  FUND LEDGER  /  SESSION GUARD
# (all NEW code + NEW tables; nothing existing is removed)
# ===========================================================================
BD_TZ = _TZ(_TD(hours=6))


def bd_now():
    """Current Bangladesh time (UTC+6)."""
    return _DT.now(BD_TZ)


def is_hr():
    """Role HR (the owner is on the HR post too). Only HR sees the fund boxes and everybody's activity log."""
    return bool(session.get('logged_in') and session.get('role') == 'HR')


def log_act(conn, action):
    """Insert an activity-log row together with WHO did it (so each user can see only his own log)."""
    key = name = role = None
    if has_request_context() and session.get('logged_in'):
        key = session.get('actor_key')
        name = session.get('name')
        role = session.get('role')
    conn.execute("INSERT INTO activity_logs (action, actor_key, actor_name, actor_role) VALUES (?,?,?,?)",
                 (action, key, name, role))


# ---------------------------- Access control ------------------------------
PERM_ROLES = ['Admin', 'HR', 'Member']
# (module key, icon, title, description, [(action key, label), ...])
PERM_MODULES = [
    ('members', '👥', 'Members', 'Member list, balance and recharge',
     [('view', 'View'), ('add', 'Add'), ('edit', 'Edit balance'), ('delete', 'Delete')]),
    ('requisitions', '📋', 'Office Requisition', 'Submit, approve and manage requisitions',
     [('view', 'View'), ('add', 'Submit'), ('edit', 'Edit'), ('approve', 'Approve / Reject'), ('delete', 'Delete')]),
    ('users', '👤', 'User Profile', 'User accounts, roles and approvals',
     [('view', 'View'), ('add', 'Create'), ('edit', 'Edit'), ('approve', 'Approve / Reject'), ('delete', 'Delete')]),
    ('reports', '📑', 'Reports', 'Monthly printable reports',
     [('view', 'View & Print')]),
    ('fund', '💼', 'Fund Management', 'Company fund, fund report',
     [('view', 'View'), ('add', 'Add / Record')]),
    ('settings', '⚙️', 'Settings', 'System settings, backup, export',
     [('view', 'View'), ('edit', 'Change')]),
]
# Default access = exactly how the app behaved before (A = Admin, H = HR, M = Member)
_PERM_DEFAULT = {
    ('members', 'view'): 'AHM', ('members', 'add'): 'AH', ('members', 'edit'): 'AH', ('members', 'delete'): 'AH',
    ('requisitions', 'view'): 'AHM', ('requisitions', 'add'): 'AHM', ('requisitions', 'edit'): 'AH',
    ('requisitions', 'approve'): 'AH', ('requisitions', 'delete'): 'AH',
    ('users', 'view'): 'AH', ('users', 'add'): 'AH', ('users', 'edit'): 'AH', ('users', 'approve'): 'H', ('users', 'delete'): 'AH',
    ('reports', 'view'): 'AH',
    ('fund', 'view'): 'H', ('fund', 'add'): 'H',
    ('settings', 'view'): 'A', ('settings', 'edit'): 'A',
}


def load_perms():
    """{(role, module, action): bool}  = defaults overridden by what the owner saved in Access Control."""
    if has_request_context() and hasattr(g, '_perms'):
        return g._perms
    perms = {}
    for r in PERM_ROLES:
        for m, _ic, _ti, _de, acts in PERM_MODULES:
            for a, _lb in acts:
                perms[(r, m, a)] = r[0] in _PERM_DEFAULT.get((m, a), '')
    try:
        c = sqlite3.connect(DB_NAME)
        for r, m, a, v in c.execute("SELECT role,module,action,allowed FROM role_permissions").fetchall():
            if (r, m, a) in perms:
                perms[(r, m, a)] = bool(v)
        c.close()
    except sqlite3.Error:
        pass
    if has_request_context():
        g._perms = perms
    return perms


def perm(module, action='view'):
    """Can the logged-in user do `action` in `module`? The owner can always do everything."""
    if not session.get('logged_in'):
        return False
    if is_owner():
        return True
    p = load_perms()
    role = session.get('role')
    # Any action (add / edit / delete / approve) only works when the role can also VIEW that module.
    if action != 'view' and not p.get((role, module, 'view'), False):
        return False
    return bool(p.get((role, module, action), False))


def _deny():
    """Used when a permission check fails: back to login if not logged in, otherwise to the dashboard with a clear popup."""
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    return redirect(url_for('dashboard', tab='overview', denied='1'))


# ===========================================================================
# AI SLIDE MAKER  (helpers)
# ===========================================================================
def _ai_lang(d):
    if d.get('lang') in ('English', 'Bangla'):
        return d['lang']
    return 'Bangla' if AI_BN.search(str(d.get('prompt'))) else 'English'


def _ai_rgb(h):
    return RGBColor.from_string(h)


def _ai_effect_3d(shape):
    sp = shape._element.spPr
    for x in (
        f'<a:effectLst {nsdecls("a")}><a:outerShdw blurRad="330000" dist="140000" dir="5400000" algn="ctr" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="38000"/></a:srgbClr></a:outerShdw></a:effectLst>',
        f'<a:scene3d {nsdecls("a")}><a:camera prst="orthographicFront"/><a:lightRig rig="threePt" dir="t"/></a:scene3d>',
        f'<a:sp3d {nsdecls("a")}><a:bevelT w="88900" h="50800"/></a:sp3d>',
    ):
        sp.append(parse_xml(x))


def _ai_box(slide, x, y, w, h, color, kind=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(kind, In(x), In(y), In(w), In(h))
    s.fill.solid()
    s.fill.fore_color.rgb = _ai_rgb(color)
    s.line.fill.background()
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    _ai_effect_3d(s)
    return s


def _ai_style(paragraph, text, size, color, bold, heading, face=None):
    run = paragraph.add_run()
    run.text = text
    bangla = bool(AI_BN.search(text))
    face = face or ('Kalpurush' if bangla else ('Georgia' if heading else 'Segoe UI'))
    f = run.font
    f.size, f.bold, f.name = Pt(size), bold, face
    f.color.rgb = _ai_rgb(color)
    rpr = run._r.get_or_add_rPr()
    rpr.set('lang', 'bn-BD' if bangla else 'en-US')
    at = list(rpr).index(rpr.find(qn('a:latin'))) + 1
    for i, tag in enumerate(('ea', 'cs')):
        rpr.insert(at + i, parse_xml(f'<a:{tag} {nsdecls("a")} typeface="{face}"/>'))


def _ai_write(shape, lines, size, color, bold=False, heading=False, face=None, align=PP_ALIGN.LEFT, gap=0, anchor=None):
    tf = shape.text_frame
    tf.word_wrap = True
    if anchor is not None:
        tf.vertical_anchor = anchor
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap)
        _ai_style(p, line, size, color, bold, heading, face)


def _ai_text(slide, x, y, w, h, lines, size, color, **kw):
    _ai_write(slide.shapes.add_textbox(In(x), In(y), In(w), In(h)), lines, size, color, **kw)


@lru_cache(maxsize=128)
def _ai_photo(query, topic=''):
    """Fetch a photo from Pexels (returns raw bytes or None)."""
    key = os.getenv('PEXELS_API_KEY')
    if not key:
        return None
    for q in (query, topic):
        if not q:
            continue
        try:
            r = requests.get('https://api.pexels.com/v1/search', headers={'Authorization': key},
                             params={'query': q, 'per_page': 1, 'orientation': 'landscape'}, timeout=10)
            img = requests.get(r.json()['photos'][0]['src']['large'], timeout=15)
            img.raise_for_status()
            return img.content
        except Exception:
            continue
    return None


def _ai_picture(slide, data, x, y, w, h):
    pic = slide.shapes.add_picture(io.BytesIO(data), In(x), In(y))
    have, want = pic.width / pic.height, w / h
    if have > want:
        pic.crop_left = pic.crop_right = (1 - want / have) / 2
    else:
        pic.crop_top = pic.crop_bottom = (1 - have / want) / 2
    pic.width, pic.height = In(w), In(h)
    _ai_effect_3d(pic)


def _ai_build_deck(deck, theme, noimg=False):
    bg1, bg2, card, accent, ink = AI_THEMES.get(theme, AI_THEMES['Midnight'])
    slides = deck['slides'][:12]
    topic = str(deck.get('image', ''))
    jobs = [(topic, '')] + [(str(s.get('image', '')), topic) for s in slides]
    with ThreadPoolExecutor(6) as pool:
        photos = [None] * len(jobs) if noimg else list(pool.map(lambda a: _ai_photo(*a), jobs))
    prs = Presentation()
    prs.slide_width, prs.slide_height = In(13.333), In(7.5)

    def new(title, x, y, w, h, size):
        s = prs.slides.add_slide(prs.slide_layouts[5])  # title only
        fill = s.background.fill
        fill.gradient()
        fill.gradient_angle = 315
        fill.gradient_stops[0].color.rgb = _ai_rgb(bg1)
        fill.gradient_stops[1].color.rgb = _ai_rgb(bg2)
        t = s.shapes.title
        t.left, t.top, t.width, t.height = In(x), In(y), In(w), In(h)
        _ai_write(t, [title], size, ink, bold=True, heading=True, anchor=MSO_ANCHOR.MIDDLE)
        return s

    def badge(s, emoji, x, y, d, size):
        c = _ai_box(s, x, y, d, d, accent, MSO_SHAPE.OVAL)
        _ai_write(c, [emoji or '\u2728'], size, bg1, face='Segoe UI Emoji', align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    def visual(s, data, emoji, x, y, w, h):
        if data:
            _ai_picture(s, data, x, y, w, h)
        else:
            c = _ai_box(s, x, y, w, h, card)
            _ai_write(c, [emoji or '\u2728'], 96, ink, face='Segoe UI Emoji', align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    s = new(str(deck.get('title', '')), 0.8, 1.9, 6.4, 2.4, 40)
    badge(s, deck.get('emoji'), 0.8, 0.8, 1.0, 40)
    _ai_box(s, 0.9, 4.45, 2.2, 0.12, accent)
    _ai_text(s, 0.8, 4.8, 6.4, 1.5, [str(deck.get('subtitle', ''))], 20, ink)
    visual(s, photos[0], deck.get('emoji'), 7.5, 0.9, 5.0, 5.7)
    if deck.get('notes'):
        s.notes_slide.notes_text_frame.text = deck['notes']

    for item, data in zip(slides, photos[1:]):
        bullets = [str(b) for b in item.get('bullets', [])[:6]]
        s = new(str(item.get('title', '')), 1.8, 0.45, 6.0, 1.1, 30)
        badge(s, item.get('emoji'), 0.7, 0.55, 0.9, 28)
        _ai_box(s, 0.7, 1.9, 7.0, 5.0, card)
        _ai_text(s, 1.0, 2.2, 6.4, 4.4, ['\u2022 ' + b for b in bullets], 17 if len(bullets) >= 5 else 20, ink, gap=10)
        visual(s, data, item.get('emoji'), 8.1, 1.9, 4.5, 5.0)
        if item.get('notes'):
            s.notes_slide.notes_text_frame.text = item['notes']
    out = io.BytesIO()
    prs.save(out)
    out.seek(0)
    return out


def _ai_clean_slide(sl):
    sl = sl if isinstance(sl, dict) else {}
    bl = sl.get('bullets') if isinstance(sl.get('bullets'), list) else []
    return {'title': str(sl.get('title') or '')[:150], 'emoji': str(sl.get('emoji') or '\u2728')[:8],
            'image': str(sl.get('image') or '')[:80], 'notes': str(sl.get('notes') or '')[:800],
            'bullets': [str(b)[:200] for b in bl[:6]]}


def _ai_clean_deck(d):
    d = d if isinstance(d, dict) else {}
    sl = d.get('slides') if isinstance(d.get('slides'), list) else []
    return {'title': str(d.get('title') or '')[:150], 'subtitle': str(d.get('subtitle') or '')[:250],
            'emoji': str(d.get('emoji') or '\u2728')[:8], 'image': str(d.get('image') or '')[:80],
            'notes': str(d.get('notes') or '')[:800], 'lang': str(d.get('lang') or '')[:10],
            'pics': d.get('pics') is not False, 'slides': [_ai_clean_slide(x) for x in sl[:12]]}


def _ai_hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 200_000).hex()


def _ai_check_pw(pw, rec):
    return hmac.compare_digest(_ai_hash_pw(pw, rec['salt']), rec['hash'])


def _ai_admin_only():
    return session.get('ai_slide_admin') is True


def _ai_allowed():
    return bool(session.get('logged_in'))


def _ai_day():
    return _DT.now(_TZ.utc).strftime('%Y-%m-%d')


def _ai_quota_left(kind='deck'):
    """(allowed, used, limit) for the signed-in user. The owner account is unlimited."""
    if is_owner():
        return True, 0, None
    if not _ai_allowed():
        return False, 0, 0
    try:
        c = sqlite3.connect(DB_NAME)
        row = c.execute('SELECT COALESCE(SUM(id),0) FROM ai_slide_usage WHERE user_key=? AND day=? AND kind=?',
                        (session.get('actor_key') or 'X', _ai_day(), kind)).fetchone()
        used = int(row[0] or 0)
        limit = 12
        c.close()
        return used < limit, used, limit
    except Exception:
        return True, 0, None


def _ai_bump(kind='deck'):
    if is_owner() or not _ai_allowed():
        return
    try:
        c = sqlite3.connect(DB_NAME)
        c.execute('INSERT INTO ai_slide_usage (user_key,day,kind) VALUES (?,?,?)',
                  (session.get('actor_key') or 'X', _ai_day(), kind))
        c.commit()
        c.close()
    except Exception:
        pass


def _ai_discover_models(key):
    try:
        r = requests.get('https://generativelanguage.googleapis.com/v1beta/models?pageSize=200',
                         headers={'x-goog-api-key': key}, timeout=10)
        out = []
        skip = ('image', 'tts', 'audio', 'live', 'embed', 'robotics', 'vision', 'computer', 'learnlm', 'gemma', 'aqa', 'imagen', 'veo')
        for m in r.json().get('models', []):
            n = m.get('name', '').split('/')[-1]
            if n.startswith('gemini') and 'generateContent' in m.get('supportedGenerationMethods', []) and not any(x in n for x in skip):
                out.append(n)
        out.sort(key=lambda n: ('preview' in n or 'exp' in n, 'pro' in n))
        return out
    except Exception:
        return []


def _ai_call_model(key, model, system, ask):
    body, status = {}, 0
    for thinking in (True, False):
        cfg = {'responseMimeType': 'application/json', 'maxOutputTokens': 8000}
        if thinking:
            cfg['thinkingConfig'] = {'thinkingLevel': 'low'}
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',
                timeout=40, headers={'x-goog-api-key': key},
                json={'systemInstruction': {'parts': [{'text': system}]},
                      'contents': [{'role': 'user', 'parts': [{'text': ask}]}],
                      'generationConfig': cfg})
        except requests.exceptions.RequestException:
            return {'error': {'message': 'Request timed out.'}}, 504
        status = r.status_code
        body = r.json() if r.headers.get('content-type', '').startswith('application/json') else {}
        if status == 400 and thinking:
            continue
        break
    return body, status


def _ai_ask_gemini(key, system, ask):
    first = [m for m in (os.getenv('GEMINI_MODEL'), 'gemini-3.8-flash', 'gemini-4-hydrogen') if m]
    started, tried, limit_hit = time.time(), [], None
    body, status = {}, 0
    queue = list(dict.fromkeys(first))
    while queue or len(tried) < 6:
        if not queue:
            queue = [m for m in _ai_discover_models(key) if m not in tried][:3]
            if not queue:
                break
        model = queue.pop(0)
        tried.append(model)
        for attempt in (1, 2):
            body, status = _ai_call_model(key, model, system, ask)
            if status == 200:
                return body, 200
            if status == 429 and limit_hit is None:
                limit_hit = (body, status)
            if status == 503 and attempt == 1 and time.time() - started < 60:
                time.sleep(2)
                continue
            break
        if time.time() - started > 100:
            break
    return limit_hit or (body, status)


def _ai_backup_text(system, ask):
    key = os.getenv('GROQ_API_KEY')
    if not key:
        return None
    try:
        r = requests.post('https://api.groq.com/openai/v1/chat/completions', timeout=45,
            headers={'Authorization': f'Bearer {key}'},
            json={'model': os.getenv('GROQ_MODEL', 'openai/gpt-oss-120b'), 'temperature': 0.7, 'max_tokens': 6000,
                  'messages': [{'role': 'system', 'content': system}, {'role': 'user', 'content': ask}]})
        if r.ok:
            return r.json()['choices'][0]['message']['content']
        app.logger.error('backup AI %s %s', r.status_code, r.text[:300])
    except Exception:
        app.logger.exception('backup AI failed')
    return None


def _ai_json(system, ask):
    key = os.getenv('GEMINI_API_KEY')
    text, err = None, ({'code': 'config', 'error': 'The service is not set up correctly. Please contact the admin.'}, 500)
    if key:
        body, status = _ai_ask_gemini(key, system, ask)
        if status == 200:
            try:
                text = ''.join(p.get('text', '') for p in body['candidates'][0]['content']['parts'] if not p.get('thought'))
            except Exception:
                text = None
        else:
            err = _ai_friendly(body, status)
    if text is None:
        text = _ai_backup_text(system, ask)
    if text is None:
        return None, err
    try:
        return json.loads(text[text.find('{'):text.rfind('}') + 1]), None
    except Exception:
        app.logger.exception('AI reply was not JSON')
        return None, ({'code': 'error', 'error': 'The AI reply could not be understood. Please try again.'}, 502)


def _ai_friendly(body, status):
    app.logger.error('AI error %s: %s', status, json.dumps(body)[:500])
    if status == 429:
        return {'code': 'limit', 'daily': True, 'error': 'You have reached your usage limit. Please try again tomorrow.'}, 429
    if status in (500, 502, 503, 504, 0):
        return {'code': 'busy', 'error': 'Server issue: the AI service is very busy right now. Please try again in a minute.'}, 503
    if status in (401, 403):
        return {'code': 'config', 'error': 'The service is not set up correctly. Please contact the admin.'}, 502
    return {'code': 'error', 'error': 'Something went wrong on the server. Please try again.'}, 502


# ------------------------------ Fund ledger -------------------------------
def fund_balance(conn):
    """Money currently in the fund = everything received - everything spent."""
    row = conn.execute("SELECT COALESCE(SUM(CASE WHEN kind='in' THEN amount ELSE -amount END),0) FROM fund_ledger").fetchone()
    return int(row[0] or 0)


def fund_record(conn, kind, amount, source, note='', entry_date=None):
    conn.execute(
        "INSERT INTO fund_ledger (entry_date,kind,amount,source,note,created_by_key,created_by_name,created_at) VALUES (?,?,?,?,?,?,?,?)",
        (entry_date or bd_now().strftime('%Y-%m-%d'), 'out' if kind == 'out' else 'in', int(amount), source, note,
         session.get('actor_key') if has_request_context() else None,
         session.get('name') if has_request_context() else None,
         bd_now().strftime('%Y-%m-%d %H:%M:%S')))


# ------------------------------ Session guard -----------------------------
_GUARD_SKIP = {'login', 'logout', 'register', 'forgot_password', 'auth_otp', 'auth_new_password', 'verify_otp', 'static'}


@app.before_request
def _session_guard():
    """1) A deleted / inactive user is logged out immediately.
       2) The role is always re-read from the database, so nobody can promote himself.
       3) Every session gets a stable `actor_key` (used by the per-user activity log)."""
    if not session.get('logged_in') or request.endpoint in _GUARD_SKIP:
        return None
    session.permanent = True   # sliding 12h session
    if is_owner():
        session['actor_key'] = 'owner'
        return None
    row = None
    try:
        c = sqlite3.connect(DB_NAME)
        c.row_factory = sqlite3.Row
        if session.get('db_id'):
            row = c.execute("SELECT id,role,status FROM app_users WHERE id=?", (session['db_id'],)).fetchone()
        else:
            ident = session.get('user') or ''
            row = c.execute("SELECT id,role,status FROM app_users WHERE email=? COLLATE NOCASE OR user_id=? COLLATE NOCASE",
                            (ident, ident)).fetchone()
        c.close()
    except sqlite3.Error:
        return None
    if row is None and os.environ.get('VERCEL') == '1' and session.get('db_id'):
        # Vercel keeps the SQLite file in /tmp, which is separate for every serverless instance.
        # A fresh instance may simply not contain this user yet - do NOT log the person out for that.
        return None
    if row is None or row['status'] != 'Active':
        session.clear()
        return redirect(url_for('login'))
    session['db_id'] = row['id']
    session['actor_key'] = 'U%d' % row['id']
    session['role'] = row['role']
    return None

# ======================= PER-USER THEME SYSTEM =======================
# Each user (Admin / HR / Member) picks their own theme. Stored in a NEW table
# (user_themes) so no existing data is touched.
def _t(name, desc, dark, bg, surface, surface2, border, inborder, text, text2, muted, accent, hover, soft, head, onaccent='#ffffff', inp=None):
    return dict(name=name, desc=desc, dark=dark, bg=bg, surface=surface, surface2=surface2, border=border,
                inborder=inborder, text=text, text2=text2, muted=muted, accent=accent, hover=hover, soft=soft,
                head=head, onaccent=onaccent, inp=inp or (surface2 if dark else surface))

THEMES = {
    'default':  _t('Classic Blue',   'Original clean look',          False, '#f4f6f9', '#ffffff', '#f8fafc', '#e2e8f0', '#cbd5e1', '#1e293b', '#475569', '#64748b', '#2563eb', '#1d4ed8', '#eff6ff', '#1e293b'),
    'ocean':    _t('Ocean Breeze',   'Fresh cyan & aqua tones',      False, '#ecfeff', '#ffffff', '#f0fdfa', '#cffafe', '#a5d8e6', '#0f172a', '#334155', '#64748b', '#0891b2', '#0e7490', '#cffafe', '#164e63'),
    'emerald':  _t('Emerald Fresh',  'Calm natural green',           False, '#f0fdf4', '#ffffff', '#f7fef9', '#d1fae5', '#a7dfc3', '#0f172a', '#334155', '#64748b', '#059669', '#047857', '#d1fae5', '#064e3b'),
    'violet':   _t('Royal Violet',   'Elegant purple accents',       False, '#f5f3ff', '#ffffff', '#faf5ff', '#ddd6fe', '#c4b5fd', '#1e1b4b', '#3f3a6b', '#6b6896', '#7c3aed', '#6d28d9', '#ede9fe', '#3b0764'),
    'sunset':   _t('Sunset Orange',  'Warm & energetic orange',      False, '#fff7ed', '#ffffff', '#fffaf5', '#fed7aa', '#fdba74', '#1c1917', '#44403c', '#78716c', '#ea580c', '#c2410c', '#ffedd5', '#7c2d12'),
    'rose':     _t('Rose Blossom',   'Soft pink & crimson',          False, '#fff1f2', '#ffffff', '#fff5f6', '#fecdd3', '#fda4af', '#1f1315', '#4c2a30', '#7a5a60', '#e11d48', '#be123c', '#ffe4e6', '#881337'),
    'midnight': _t('Midnight Dark',  'Deep navy dark mode',          True,  '#0b1220', '#111a2e', '#16213a', '#25324d', '#334463', '#e5edf9', '#cbd5e1', '#8b9bb8', '#3b82f6', '#2563eb', '#1b2a4d', '#0a1020'),
    'charcoal': _t('Charcoal Amber', 'Neutral black with amber',     True,  '#121212', '#1c1c1e', '#252528', '#333336', '#46464a', '#f4f4f5', '#d4d4d8', '#a1a1aa', '#f59e0b', '#d97706', '#3a2e12', '#0d0d0e', onaccent='#111111'),
    'forest':   _t('Deep Forest',    'Dark mode with forest green',  True,  '#0c1511', '#12201a', '#182a22', '#234034', '#2f5543', '#e6f4ec', '#c4dccf', '#86a898', '#22c55e', '#16a34a', '#14352a', '#08110d', onaccent='#052e16'),
    'aurora':   _t('Aurora Night',   'Dark mode with purple glow',   True,  '#120d1f', '#1a1330', '#221a3d', '#34285a', '#473a75', '#f0eafc', '#d6cdf0', '#a699c9', '#a855f7', '#9333ea', '#2d1f52', '#0e0a1a'),
    'indigo':   _t('Indigo Classic',  'Professional indigo & white',    False, '#f5f6ff', '#ffffff', '#f8f9ff', '#e0e3fa', '#c7cbf0', '#1e2142', '#3f4373', '#6b6f99', '#4f46e5', '#4338ca', '#e0e7ff', '#312e81'),
    'teal':     _t('Teal Corporate',  'Calm business teal',             False, '#f2f8f8', '#ffffff', '#f6fbfb', '#d5e7e8', '#b6d3d5', '#0f2a2e', '#35565a', '#668084', '#0f766e', '#115e59', '#ccfbf1', '#134e4a'),
    'sand':     _t('Desert Sand',     'Warm beige with copper accent',  False, '#faf6ef', '#fffdf9', '#fbf7f0', '#eadfcb', '#d9c8a8', '#2b2418', '#5a4d38', '#8a7b62', '#b45309', '#92400e', '#fdebc8', '#78350f'),
    'slate':    _t('Cool Slate',      'Minimal grey, executive look',   False, '#eef1f5', '#ffffff', '#f4f6f9', '#d9dee6', '#bcc4d1', '#111827', '#374151', '#6b7280', '#334155', '#1e293b', '#e2e8f0', '#0f172a'),
    'orchid':   _t('Orchid Pink',     'Vibrant fuchsia on light',       False, '#fdf4ff', '#ffffff', '#fef7ff', '#f3d9fa', '#e9b8f5', '#2a1033', '#5b3a66', '#8b6a96', '#c026d3', '#a21caf', '#fae8ff', '#701a75'),
    'obsidian': _t('Obsidian Black',  'Pure black with cyan accent',    True,  '#050505', '#0d0d0f', '#151518', '#26262b', '#3a3a41', '#f5f5f7', '#d1d1d6', '#8e8e96', '#06b6d4', '#0891b2', '#0c2f38', '#000000', onaccent='#04181c'),
    'deepsea':  _t('Deep Sea',        'Dark ocean teal',                True,  '#07181c', '#0c2329', '#112e35', '#1c4650', '#28606c', '#e3f5f7', '#bcdfe3', '#7fa9b0', '#14b8a6', '#0d9488', '#0f3d3b', '#04100f', onaccent='#031a17'),
    'crimson':  _t('Crimson Night',   'Dark mode with red highlights',  True,  '#150a0c', '#1f1013', '#29161a', '#43232a', '#5c3039', '#fbeaec', '#e6c3c8', '#b08a90', '#ef4444', '#dc2626', '#3d1519', '#0d0507'),
    'espresso': _t('Espresso Copper', 'Dark coffee with copper tone',   True,  '#140f0b', '#1e1712', '#281f18', '#3d3025', '#54432f', '#f6efe7', '#dccdb9', '#a8967f', '#d6a05a', '#c28a40', '#3a2b17', '#0c0805', onaccent='#1a1006'),
    'nord':     _t('Nordic Frost',    'Cool arctic dark palette',       True,  '#242933', '#2e3440', '#353c4a', '#434c5e', '#556079', '#eceff4', '#d8dee9', '#9aa5b8', '#88c0d0', '#6fb0c2', '#3b4a56', '#1c2028', onaccent='#1b2630'),
    'opsnexus': _t('OpsNexus Brand',  'Logo teal, blue & lime',         False, '#f2faf8', '#ffffff', '#f6fcfa', '#cfe8e4', '#a9d4cd', '#0c2f3a', '#2f5963', '#5f8790', '#0e8a9a', '#0b6f7d', '#dbf3ef', '#0b4f5f'),
    'opsdark':  _t('OpsNexus Night',  'Brand teal on dark',             True,  '#08161b', '#0d2128', '#122b34', '#1d4551', '#2a5f6e', '#e4f6f4', '#bfe0dc', '#80aaa8', '#a3cf2a', '#8ab51f', '#17332a', '#05100f', onaccent='#10200a'),
    'sky':      _t('Sky Light',       'Bright airy sky blue',           False, '#f0f9ff', '#ffffff', '#f5fbff', '#cfe9fb', '#a8d4f2', '#0c2a43', '#34546f', '#648199', '#0284c7', '#0369a1', '#e0f2fe', '#075985'),
    'lime':     _t('Fresh Lime',      'Lively lime green',              False, '#f7fee7', '#ffffff', '#fafff0', '#dcf0b0', '#c3e283', '#1a2e05', '#3f5a14', '#6b8444', '#65a30d', '#4d7c0f', '#ecfccb', '#365314'),
    'mint':     _t('Mint Cream',      'Soft pastel mint',               False, '#effcf6', '#ffffff', '#f5fdf9', '#c9f0dd', '#9fe0c3', '#0b2e22', '#31574a', '#5f8a7b', '#10b981', '#059669', '#d1fae5', '#065f46'),
    'lavender': _t('Lavender Mist',   'Gentle lilac tones',             False, '#f8f6ff', '#ffffff', '#fbf9ff', '#e4defa', '#cfc5f2', '#251c4d', '#4b4276', '#7a7299', '#8b5cf6', '#7c3aed', '#ede9fe', '#4c1d95'),
    'peach':    _t('Peach Cream',     'Warm soft peach',                False, '#fff6f0', '#ffffff', '#fffaf6', '#fde0cf', '#f9c6a8', '#33190d', '#6a3f2a', '#9a735f', '#f97316', '#ea580c', '#ffe8d9', '#9a3412'),
    'gold':     _t('Royal Gold',      'Luxury gold & cream',            False, '#fffcf0', '#ffffff', '#fffdf5', '#f5e8b8', '#ead58a', '#2e2506', '#5e4e17', '#8d7c45', '#ca8a04', '#a16207', '#fef3c7', '#713f12'),
    'steel':    _t('Steel Blue',      'Corporate steel & navy',         False, '#f1f5f9', '#ffffff', '#f6f8fb', '#d6e0ec', '#b6c6da', '#0f2137', '#364e69', '#667f9a', '#1d4ed8', '#1e40af', '#dbeafe', '#172554'),
    'coral':    _t('Coral Reef',      'Vivid coral & aqua',             False, '#fff5f5', '#ffffff', '#fff8f8', '#fdd5d2', '#f9b3ad', '#2d1210', '#663733', '#97625e', '#f43f5e', '#e11d48', '#ffe4e6', '#9f1239'),
    'graphite': _t('Graphite Pro',    'Dark grey, clean & modern',      True,  '#17181b', '#202226', '#2a2c31', '#383b42', '#4b4f58', '#f1f2f4', '#d2d5da', '#9a9ea8', '#60a5fa', '#3b82f6', '#1f2d47', '#0e0f11', onaccent='#06142b'),
    'plum':     _t('Plum Velvet',     'Dark mode with pink-plum glow',  True,  '#170c18', '#211223', '#2b182e', '#432645', '#5c3860', '#f8eaf9', '#e2c8e5', '#ae8ab1', '#e879f9', '#d946ef', '#3c1a40', '#0e060f', onaccent='#2e0a33'),
    'ink':      _t('Ink Blue',        'Very dark ink with sky accent',  True,  '#060b16', '#0b1324', '#101b33', '#1c2c4d', '#2a3f69', '#e8f0ff', '#c3d2f0', '#8197be', '#38bdf8', '#0ea5e9', '#0d2a45', '#030610', onaccent='#04202f'),
    'ember':    _t('Ember Glow',      'Dark mode with fiery orange',    True,  '#170d07', '#22130b', '#2d1a0f', '#4a2b18', '#643b21', '#fdf0e6', '#ecd0b8', '#b8957a', '#fb923c', '#f97316', '#42220f', '#0f0804', onaccent='#2a1004'),
    'moss':     _t('Moss Night',      'Dark olive-green calm',          True,  '#0f130c', '#171d12', '#1f2718', '#323f26', '#445433', '#eef5e6', '#d0dcc2', '#97a88a', '#a3e635', '#84cc16', '#2a3815', '#090c06', onaccent='#1a2604'),
}

def _inl(props, vals):
    """Attribute selectors that catch inline style="prop:value" (so old hard-coded colours follow the theme)."""
    sels = []
    for p in props:
        for v in vals:
            for f in (p + ':' + v, p + ': ' + v):
                sels.append('[style*="' + f + ';" i]')
                sels.append('[style$="' + f + '" i]')
    return sels

def _build_theme_css():
    P = ':where(html[data-theme]:not([data-theme="default"])) '
    out = []
    # 1) variables for every theme
    for k, t in THEMES.items():
        out.append('html[data-theme="%s"]{--t-bg:%s;--t-surface:%s;--t-surface2:%s;--t-border:%s;--t-inborder:%s;--t-text:%s;--t-text2:%s;--t-muted:%s;--t-accent:%s;--t-hover:%s;--t-soft:%s;--t-head:%s;--t-onaccent:%s;--t-input:%s;color-scheme:%s}' % (
            k, t['bg'], t['surface'], t['surface2'], t['border'], t['inborder'], t['text'], t['text2'], t['muted'],
            t['accent'], t['hover'], t['soft'], t['head'], t['onaccent'], t['inp'], 'dark' if t['dark'] else 'light'))
    def rule(sels, body):
        out.append(P + ':is(' + sels + '){' + body + '}')
    # 2) page structure
    out.append(P + 'body{background:var(--t-bg)!important;color:var(--t-text)}')
    rule('.main-content', 'background:var(--t-bg)!important')
    rule('.top-header,.sidebar,.profile-dropdown,.panel,.metric-card,.users-card,.user-modal,.settings-form,.report-folder,.user-menu,.dropdown-content,.filter-dropdown-box',
         'background:var(--t-surface)!important;border-color:var(--t-border)!important')
    rule('.report-folder,.users-card,.user-modal,.settings-form', 'color:var(--t-text)!important')
    rule('.settings-drawer', 'background:var(--t-surface2)!important')
    rule('.sidebar a', 'color:var(--t-text2)')
    rule('.sidebar a:hover,.sidebar a.active', 'background:var(--t-surface2);color:var(--t-accent);border-left-color:var(--t-accent)')
    rule('.settings-drawer-item', 'color:var(--t-text2)!important;border-left-color:var(--t-border)!important')
    rule('.settings-drawer-item:hover,.settings-drawer-item.current', 'background:var(--t-soft)!important;color:var(--t-accent)!important;border-left-color:var(--t-accent)!important')
    rule('.settings-drawer-item:hover span:last-child,.settings-drawer-item.current span:last-child,.settings-drawer-item:hover .settings-drawer-arrow,.settings-drawer-item.current .settings-drawer-arrow', 'color:var(--t-accent)!important')
    rule('.settings-drawer-arrow', 'color:var(--t-muted)')
    # 3) header / profile
    rule('.user-avatar,.dropdown-header-info', 'background:var(--t-head)!important')
    rule('.user-name-display,.metric-info .val,.user-modal-head h3,.settings-form h3,.rf-title', 'color:var(--t-text)!important')
    rule('.user-id-display,.metric-info h3,.rf-desc,.user-modal-close', 'color:var(--t-muted)!important')
    rule('.brand-text span', 'color:var(--t-accent)')
    rule('.profile-dropdown a,.dropdown-content a', 'color:var(--t-text2)')
    rule('.profile-dropdown a:hover,.dropdown-content a:hover', 'background:var(--t-surface2);color:var(--t-accent)')
    rule('.profile-dropdown a.logout-btn,.dropdown-content a.delete-item', 'color:#ef4444')
    rule('.profile-dropdown a.logout-btn', 'border-top-color:var(--t-border)')
    # 4) tables / forms
    rule('th,.users-table th', 'background:var(--t-surface2)!important;color:var(--t-text2)!important')
    rule('th,td,.users-table th,.users-table td,.user-modal-head', 'border-bottom-color:var(--t-border)!important')
    rule('input:not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button]):not([type=file]):not(.invalid-field),select,textarea',
         'background:var(--t-input)!important;color:var(--t-text)!important;border-color:var(--t-inborder)')
    rule('.users-grid label,.setting-field>label', 'color:var(--t-text2)!important')
    out.append(P + '::placeholder{color:var(--t-muted);opacity:.8}')
    out.append(P + 'input[type=checkbox],input[type=radio]{accent-color:var(--t-accent)}')
    # 5) buttons (class based buttons such as .btn-danger keep their own colour)
    out.append(P + 'button{background-color:var(--t-accent);color:var(--t-onaccent)}')
    out.append(P + 'button:hover{background-color:var(--t-hover)}')
    rule('.dropbtn', 'background:var(--t-surface2)!important;color:var(--t-text2)!important;border-color:var(--t-border)!important')
    rule('.dropbtn:hover,.user-dots:hover', 'background:var(--t-soft)!important')
    rule('.user-dots', 'color:var(--t-text2)!important;background:transparent!important')
    rule('.user-menu button', 'background:transparent!important;color:var(--t-text2)!important')
    rule('.user-menu button:hover', 'background:var(--t-surface2)!important')
    rule('.user-menu .reject-user-action', 'color:#ef4444!important')
    rule('.user-cancel-btn', 'background:var(--t-border)!important;color:var(--t-text2)!important')
    rule('.users-toolbar', 'background:var(--t-accent)!important')
    rule('.add-user-btn', 'background:var(--t-surface)!important;color:var(--t-accent)!important')
    rule('.rf-num', 'background:var(--t-accent)!important;color:var(--t-onaccent)!important')
    rule('.report-folder:hover', 'border-color:var(--t-accent)!important')
    # 6) SweetAlert popups
    rule('.swal2-popup', 'background:var(--t-surface)!important')
    rule('.swal2-title', 'color:var(--t-text)!important')
    rule('.swal2-html-container', 'color:var(--t-text2)!important')
    # 7) old inline colours -> follow the theme
    rule(','.join(_inl(['background', 'background-color'], ['#fff', '#ffffff', 'white'])), 'background:var(--t-surface)!important')
    rule(','.join(_inl(['background', 'background-color'], ['#f8fafc', '#f1f5f9'])), 'background:var(--t-surface2)!important')
    rule(','.join(_inl(['background', 'background-color'], ['#f4f6f9'])), 'background:var(--t-bg)!important')
    rule(','.join(_inl(['background', 'background-color'], ['#eff6ff', '#eaf2ff'])), 'background:var(--t-soft)!important')
    rule(','.join(_inl(['background', 'background-color'], ['#2563eb'])), 'background:var(--t-accent)!important')
    rule(','.join(_inl(['color'], ['#1e293b'])), 'color:var(--t-text)!important')
    rule(','.join(_inl(['color'], ['#64748b'])), 'color:var(--t-muted)!important')
    rule(','.join(_inl(['color'], ['#475569', '#334155', '#333'])), 'color:var(--t-text2)!important')
    rule('[style^="color:#2563eb" i],[style*=";color:#2563eb" i],[style*=" color:#2563eb" i],[style^="color: #2563eb" i],[style*="; color: #2563eb" i],[style*=" color: #2563eb" i]', 'color:var(--t-accent)!important')
    rule('[style*="solid #e2e8f0" i],[style*="solid #cbd5e1" i],[style*="solid #f1f5f9" i]', 'border-color:var(--t-border)!important')
    return '<style id="themeCss">' + '\n'.join(out) + '</style>'

THEME_CSS = _build_theme_css()
_D3_DARK = ','.join('[data-theme="%s"]' % k for k, t in THEMES.items() if t['dark'])
D3_CSS = '<style id="d3Css">\n.d3-page{--d-acc:var(--t-accent,#2563eb);--d-hov:var(--t-hover,#1d4ed8);--d-surf:var(--t-surface,#fff);--d-surf2:var(--t-surface2,#f8fafc);--d-bord:var(--t-border,#e2e8f0);--d-text:var(--t-text,#1e293b);--d-text2:var(--t-text2,#475569);--d-muted:var(--t-muted,#64748b);--d-soft:var(--t-soft,#eff6ff);--d-head:var(--t-head,#1e293b);--d-on:var(--t-onaccent,#fff);\n--d-edge:color-mix(in srgb,var(--d-bord) 70%,#000);--d-glow:color-mix(in srgb,var(--d-acc) 50%,transparent);--d-hi:rgba(255,255,255,.9);--d-sh:rgba(15,23,42,.24);color:var(--d-text)}\nhtml:is(__DARK__) .d3-page{--d-hi:rgba(255,255,255,.09);--d-sh:rgba(0,0,0,.65);--d-edge:color-mix(in srgb,var(--d-bord) 50%,#000)}\n\n/* ---------- hero banner ---------- */\n.d3-hero{position:relative;overflow:hidden;border-radius:18px;padding:24px 28px;margin-bottom:24px;color:#fff;\nbackground:linear-gradient(135deg,var(--d-head),color-mix(in srgb,var(--d-acc) 40%,var(--d-head)) 62%,color-mix(in srgb,var(--d-acc) 68%,var(--d-head)));\nborder:1px solid color-mix(in srgb,var(--d-acc) 45%,transparent);\nbox-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 7px 0 -1px color-mix(in srgb,var(--d-head) 65%,#000),0 28px 40px -22px var(--d-sh)}\n.d3-hero::before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.08) 1px,transparent 1px);background-size:34px 34px;-webkit-mask-image:linear-gradient(90deg,transparent,#000 78%);mask-image:linear-gradient(90deg,transparent,#000 78%);animation:d3Grid 22s linear infinite}\n.d3-hero::after{content:"";position:absolute;right:-70px;top:-90px;width:270px;height:270px;border-radius:50%;background:radial-gradient(circle,color-mix(in srgb,var(--d-acc) 70%,#fff) 0,transparent 68%);opacity:.5;animation:d3Pulse 5s ease-in-out infinite}\n.d3-hero-in{position:relative;z-index:1;display:flex;align-items:center;gap:18px;flex-wrap:wrap;perspective:600px}\n.d3-ico{width:58px;height:58px;border-radius:17px;display:flex;align-items:center;justify-content:center;font-size:29px;flex:none;\nbackground:linear-gradient(145deg,rgba(255,255,255,.28),rgba(255,255,255,.06));border:1px solid rgba(255,255,255,.4);\nbox-shadow:0 6px 0 rgba(0,0,0,.35),0 0 26px var(--d-glow),inset 0 1px 0 rgba(255,255,255,.45);transform:rotateX(12deg) rotateY(-14deg);animation:d3Float 4s ease-in-out infinite}\nhtml .d3-hero h2{margin:0;font-size:23px;color:#fff!important;letter-spacing:.3px;text-shadow:0 2px 0 rgba(0,0,0,.25)}\nhtml .d3-hero p{margin:5px 0 0;font-size:13px;color:rgba(255,255,255,.78)!important;max-width:640px;line-height:1.5}\nhtml .d3-hero p b{color:#fff}\n.d3-badge{margin-left:auto;display:flex;align-items:center;gap:8px;font-size:11.5px;font-weight:800;letter-spacing:1px;text-transform:uppercase;color:#fff;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.38);padding:7px 14px;border-radius:20px;box-shadow:0 3px 0 rgba(0,0,0,.28),inset 0 1px 0 rgba(255,255,255,.3)}\n.d3-badge i{width:8px;height:8px;border-radius:50%;background:#4ade80;box-shadow:0 0 10px #4ade80;animation:d3Blink 1.4s infinite}\n\n/* ---------- 3D slabs (cards / panels) ---------- */\nhtml .d3-page :is(.d3-card,.panel,.users-card,.settings-form,.metric-card,.report-folder){\nbackground:linear-gradient(165deg,var(--d-surf),var(--d-surf2))!important;border:1px solid var(--d-bord)!important;border-radius:16px!important;color:var(--d-text);\nbox-shadow:inset 0 1px 0 var(--d-hi),0 5px 0 var(--d-edge),0 26px 34px -20px var(--d-sh)!important}\nhtml .d3-page :is(.metric-card,.report-folder){transition:transform .2s ease,box-shadow .25s ease}\nhtml .d3-page .metric-card:hover{transform:translateY(-3px)}\n.d3-tilt{animation-fill-mode:backwards!important;transform-style:preserve-3d;transition:transform .16s ease-out,box-shadow .25s ease;will-change:transform}\n.d3-tilt .rf-icon,.d3-tilt .ac-mico,.d3-tilt .ac-ring{transform:translateZ(26px)}\nhtml .d3-page .report-folder:hover{box-shadow:inset 0 1px 0 var(--d-hi),0 8px 0 var(--d-edge),0 34px 40px -20px var(--d-sh),0 0 0 2px var(--d-glow)!important}\nhtml .d3-page .rf-icon{filter:drop-shadow(0 8px 6px var(--d-sh))}\nhtml .d3-page .rf-num{box-shadow:0 3px 0 rgba(0,0,0,.28)}\nhtml .d3-page :is(.metric-icon){box-shadow:0 4px 0 rgba(0,0,0,.18),inset 0 1px 0 rgba(255,255,255,.5)}\n\n/* ---------- toolbars ---------- */\nhtml .d3-page :is(.d3-toolbar,.users-toolbar){display:flex;justify-content:flex-end;align-items:center;gap:10px;padding:12px 18px!important;margin-bottom:24px!important;border-radius:16px!important;\nbackground:linear-gradient(165deg,var(--d-surf),var(--d-surf2))!important;border:1px solid var(--d-bord);box-shadow:inset 0 1px 0 var(--d-hi),0 5px 0 var(--d-edge),0 22px 30px -20px var(--d-sh)}\n.d3-toolbar>div{display:flex;gap:10px;align-items:center;flex-wrap:wrap}\n\n/* ---------- 3D buttons ---------- */\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn){\nbackground:linear-gradient(180deg,color-mix(in srgb,var(--d-acc) 82%,#fff),var(--d-acc))!important;color:var(--d-on)!important;border:0;border-radius:10px;\nbox-shadow:0 4px 0 var(--d-hov),0 12px 18px -8px var(--d-glow);transition:transform .12s ease,box-shadow .12s ease,filter .15s}\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn):hover{filter:brightness(1.07);transform:translateY(-1px)}\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn):active{transform:translateY(3px);box-shadow:0 1px 0 var(--d-hov)}\nhtml .d3-page .btn-danger{background:linear-gradient(180deg,#f87171,#dc2626)!important;color:#fff!important;box-shadow:0 4px 0 #991b1b,0 12px 18px -8px rgba(220,38,38,.5)}\nhtml .d3-page :is(.user-cancel-btn){background:linear-gradient(180deg,var(--d-surf),var(--d-surf2))!important;color:var(--d-text2)!important;box-shadow:0 4px 0 var(--d-edge);border:1px solid var(--d-bord)!important;border-radius:10px}\nhtml .d3-page :is(.dropbtn,.user-dots){border-radius:9px;box-shadow:0 3px 0 var(--d-edge)}\nhtml .d3-page :is(.dropbtn,.user-dots):active{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge)}\n\n/* ---------- 3D table rows ---------- */\nhtml .d3-page table{border-collapse:separate!important;border-spacing:0 10px!important}\nhtml .d3-page thead th{background:linear-gradient(180deg,var(--d-surf),var(--d-surf2))!important;color:var(--d-text2)!important;border:1px solid var(--d-bord)!important;border-left:0!important;border-right:0!important;box-shadow:0 3px 0 var(--d-edge);text-transform:uppercase;font-size:11.5px;letter-spacing:.6px}\nhtml .d3-page thead th:first-child{border-left:1px solid var(--d-bord)!important;border-radius:12px 0 0 12px}\nhtml .d3-page thead th:last-child{border-right:1px solid var(--d-bord)!important;border-radius:0 12px 12px 0}\nhtml .d3-page tbody td{background:var(--d-surf)!important;border:0!important;border-top:1px solid var(--d-bord)!important;border-bottom:1px solid var(--d-bord)!important;box-shadow:0 4px 0 var(--d-edge);transition:background .15s}\nhtml .d3-page tbody td:first-child{border-left:1px solid var(--d-bord)!important;border-radius:12px 0 0 12px}\nhtml .d3-page tbody td:last-child{border-right:1px solid var(--d-bord)!important;border-radius:0 12px 12px 0}\nhtml .d3-page tbody tr{transition:transform .15s ease}\nhtml .d3-page tbody tr:hover{transform:translateY(-2px)}\nhtml .d3-page tbody tr:hover td{background:var(--d-soft)!important}\n\n/* ---------- inputs / settings ---------- */\nhtml .d3-page :is(input:not([type=checkbox]):not([type=radio]),select,textarea){border-radius:10px;box-shadow:inset 0 2px 4px rgba(0,0,0,.12),0 1px 0 var(--d-hi)}\nhtml .d3-page .settings-form h3{padding-bottom:12px;border-bottom:2px solid var(--d-bord)}\nhtml .d3-page .settings-extra a{display:inline-block;padding:8px 14px;border-radius:10px;font-weight:700;text-decoration:none;color:var(--d-acc);background:linear-gradient(180deg,var(--d-surf),var(--d-surf2));border:1px solid var(--d-bord);box-shadow:0 3px 0 var(--d-edge);margin:0 6px 6px 0}\nhtml .d3-page .settings-extra a:active{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge)}\n\n\n/* ---------- modals / popups / forms : 3D layers ---------- */\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div,html .d3-page .user-modal,html .d3-page #addMemberModal,html .d3-page .filter-dropdown-box{\nbackground:linear-gradient(165deg,var(--d-surf),var(--d-surf2))!important;border:1px solid var(--d-bord)!important;border-radius:20px!important;\nbox-shadow:inset 0 1px 0 var(--d-hi),0 8px 0 var(--d-edge),0 44px 60px -22px rgba(0,0,0,.6)!important}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div,html .d3-page .user-modal{animation:d3ModalIn .38s cubic-bezier(.2,.9,.3,1.15) backwards;transform-origin:50% 100%}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal,.user-modal-backdrop){backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px)}\nhtml .d3-page #addMemberModal{border-radius:16px!important;box-shadow:inset 0 1px 0 var(--d-hi),0 5px 0 var(--d-edge),0 26px 34px -20px var(--d-sh)!important}\nhtml .d3-page .user-modal-head{background:linear-gradient(180deg,var(--d-surf2),transparent);border-bottom:2px solid var(--d-bord)!important}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div h3{padding-bottom:10px;border-bottom:2px solid var(--d-bord)}\nhtml .d3-page :is(.dropdown-content,.user-menu){border-radius:12px!important;box-shadow:0 4px 0 var(--d-edge),0 22px 30px -10px var(--d-sh)!important}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close){border-radius:10px;box-shadow:0 4px 0 rgba(0,0,0,.3),0 12px 16px -8px rgba(0,0,0,.35);transition:transform .12s,box-shadow .12s,filter .15s}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close):hover{filter:brightness(1.08);transform:translateY(-1px)}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close):active{transform:translateY(3px);box-shadow:0 1px 0 rgba(0,0,0,.3)}\nhtml .d3-page .badge{box-shadow:0 2px 0 rgba(0,0,0,.18);border-radius:20px}\n/* SweetAlert popups (they live outside the page, so they read the theme variables directly) */\nhtml .swal2-popup{background:linear-gradient(165deg,var(--t-surface,#fff),var(--t-surface2,#f8fafc))!important;border:1px solid var(--t-border,#e2e8f0)!important;border-radius:22px!important;\nbox-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 8px 0 color-mix(in srgb,var(--t-border,#cbd5e1) 65%,#000),0 44px 60px -22px rgba(0,0,0,.6)!important;animation:d3ModalIn .38s cubic-bezier(.2,.9,.3,1.15) backwards}\nhtml .swal2-styled{border-radius:10px!important;box-shadow:0 4px 0 rgba(0,0,0,.3)!important;transition:transform .12s,box-shadow .12s!important}\nhtml .swal2-styled:active{transform:translateY(3px)!important;box-shadow:0 1px 0 rgba(0,0,0,.3)!important}\n@keyframes d3ModalIn{from{opacity:0;transform:perspective(900px) rotateX(16deg) translateY(34px) scale(.93)}to{opacity:1;transform:none}}\n\n@keyframes d3Grid{to{background-position:34px 34px,34px 34px}}\n@keyframes d3Pulse{50%{transform:scale(1.16);opacity:.32}}\n@keyframes d3Float{50%{transform:rotateX(12deg) rotateY(-14deg) translateY(-5px)}}\n@keyframes d3Blink{50%{opacity:.25}}\n@media (prefers-reduced-motion:reduce){.d3-page *,.d3-page *::before,.d3-page *::after{animation:none!important;transition:none!important}}\n@media(max-width:600px){.d3-hero{padding:18px}.d3-badge{margin-left:0}}\n</style>'.replace('__DARK__', _D3_DARK)
D3_JS = "<script>(function(){\nif(window.__d3tilt)return;window.__d3tilt=1;\nvar mq=function(q){return window.matchMedia&&window.matchMedia(q).matches};\nif(mq('(prefers-reduced-motion:reduce)')||mq('(hover:none)'))return;\ndocument.addEventListener('mousemove',function(e){\n  var el=e.target.closest?e.target.closest('.d3-tilt'):null; if(!el)return;\n  var r=el.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;\n  el.style.transform='perspective(900px) rotateX('+(-y*6).toFixed(2)+'deg) rotateY('+(x*8).toFixed(2)+'deg) translateY(-4px)';\n},{passive:true});\ndocument.addEventListener('mouseout',function(e){\n  var el=e.target.closest?e.target.closest('.d3-tilt'):null;\n  if(el&&!el.contains(e.relatedTarget))el.style.transform='';\n});\n})();</script>"


def d3_hero(icon, title, desc, badge='', dot=False, actions='', clean=False):
    """3D hero banner used on top of Members / User Profile / Settings / Reports / Access Control."""
    if clean:
        # Clean header banner: keep gradient/border container, drop icon/title/subtitle/badge,
        # and surface action buttons on the right side of the banner itself.
        return ('<div class="d3-hero"><div class="d3-hero-in">'
                '<div class="d3-hero-actions" style="margin-left:auto;display:flex;gap:10px;align-items:center;flex-wrap:wrap">' + actions + '</div>'
                '</div></div>')
    b = ('<div class="d3-badge">' + ('<i></i>' if dot else '') + esc(badge) + '</div>') if badge else ''
    return ('<div class="d3-hero"><div class="d3-hero-in"><div class="d3-ico">' + icon + '</div>'
            '<div><h2>' + esc(title) + '</h2><p>' + desc + '</p></div>' + b + '</div></div>')

def build_theme_head(key):
    t = THEMES.get(key, THEMES['default'])
    js = '<script>if(window.Chart){Chart.defaults.color="%s";Chart.defaults.borderColor="%s";}</script>' % (
        t['text2'] if key != 'default' else '#666666', t['border'] if key != 'default' else 'rgba(0,0,0,0.1)')
    return THEME_CSS + D3_CSS + js + D3_JS

def get_user_theme(user_key):
    if not user_key:
        return 'default'
    try:
        c = sqlite3.connect(DB_NAME)
        c.execute('CREATE TABLE IF NOT EXISTS user_themes(user_key TEXT PRIMARY KEY, theme TEXT NOT NULL)')
        row = c.execute('SELECT theme FROM user_themes WHERE user_key=?', (str(user_key).strip().lower(),)).fetchone()
        c.close()
    except sqlite3.Error:
        return 'default'
    return row[0] if row and row[0] in THEMES else 'default'

def set_user_theme(user_key, theme):
    c = sqlite3.connect(DB_NAME)
    c.execute('CREATE TABLE IF NOT EXISTS user_themes(user_key TEXT PRIMARY KEY, theme TEXT NOT NULL)')
    c.execute('INSERT INTO user_themes(user_key,theme) VALUES(?,?) ON CONFLICT(user_key) DO UPDATE SET theme=excluded.theme',
              (str(user_key).strip().lower(), theme))
    c.commit(); c.close()

def theme_picker_html(current):
    cards = []
    for k, t in THEMES.items():
        pv = '--p-bg:%s;--p-surface:%s;--p-border:%s;--p-accent:%s;--p-head:%s' % (t['bg'], t['surface'], t['border'], t['accent'], t['head'])
        cards.append(
            '<label class="tp-card%s" data-key="%s" data-name="%s">'
            '<input type="radio" name="theme" value="%s"%s>'
            '<div class="tp-prev" style="%s"><div class="tp-ph"><b></b><b></b><b></b></div>'
            '<div class="tp-body"><div class="tp-sb"><i class="a"></i><i></i><i></i></div>'
            '<div class="tp-ct"><div class="tp-box"></div><div class="tp-box s"></div><div class="tp-btn"></div></div></div></div>'
            '<div class="tp-name">%s<span class="tp-tag">%s</span></div><div class="tp-desc">%s</div>'
            '</label>' % (
                ' sel' if k == current else '', k, esc(t['name']), k, ' checked' if k == current else '', pv,
                esc(t['name']), 'Dark' if t['dark'] else 'Light', esc(t['desc'])))
    return '''<style>
.tp-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:16px;margin:20px 0}
.tp-card{position:relative;display:block;cursor:pointer;border:2px solid var(--t-border,#e2e8f0);border-radius:12px;padding:10px;background:var(--t-surface,#fff);transition:transform .15s,box-shadow .15s,border-color .15s}
.tp-card:hover{transform:translateY(-3px);box-shadow:0 10px 22px rgba(0,0,0,.12)}
.tp-card.sel{border-color:var(--t-accent,#2563eb);box-shadow:0 0 0 3px var(--t-soft,#eff6ff)}
.tp-card input{position:absolute;opacity:0;pointer-events:none}
.tp-prev{height:96px;border:1px solid var(--p-border);border-radius:8px;overflow:hidden;background:var(--p-bg);display:flex;flex-direction:column}
.tp-ph{height:15px;background:var(--p-surface);border-bottom:1px solid var(--p-border);display:flex;align-items:center;gap:3px;padding:0 6px}
.tp-ph b{width:5px;height:5px;border-radius:50%;background:var(--p-border)}
.tp-ph b:first-child{background:var(--p-accent)}
.tp-body{flex:1;display:flex}
.tp-sb{width:27%;background:var(--p-surface);border-right:1px solid var(--p-border);padding:6px 5px}
.tp-sb i{display:block;height:4px;border-radius:2px;background:var(--p-border);margin-bottom:5px}
.tp-sb i.a{background:var(--p-accent)}
.tp-ct{flex:1;padding:7px;display:flex;flex-direction:column;gap:5px}
.tp-box{height:17px;border-radius:4px;background:var(--p-surface);border:1px solid var(--p-border)}
.tp-box.s{width:70%}
.tp-btn{width:32px;height:9px;border-radius:3px;background:var(--p-accent)}
.tp-name{margin-top:10px;font-weight:700;font-size:14px;color:var(--t-text,#1e293b);display:flex;align-items:center;justify-content:space-between;gap:6px}
.tp-tag{font-size:10px;font-weight:700;padding:2px 7px;border-radius:10px;background:var(--t-soft,#eff6ff);color:var(--t-accent,#2563eb)}
.tp-desc{font-size:12px;color:var(--t-muted,#64748b);margin-top:3px}
.tp-note{font-size:13px;color:var(--t-muted,#64748b);min-height:20px}
</style>
<div class="panel" style="max-width:980px;margin:auto;">
  <h3>&#127912; Theme Settings</h3>
  <p style="color:#64748b;margin-bottom:4px;">Click any theme and it is applied and saved instantly. Your choice is saved for your own account only.</p>
  <form method="POST" action="/save_theme" id="themeForm">
    <div class="tp-grid">''' + ''.join(cards) + '''</div>
    <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap;">
      <span class="tp-note" id="tpNote">Current theme: <b>''' + esc(THEMES[current]['name']) + '''</b></span>
    </div>
  </form>
</div>
<script>
(function(){
  var saved = document.documentElement.getAttribute('data-theme') || 'default';
  document.querySelectorAll('.tp-card input').forEach(function(r){
    r.addEventListener('change', function(){
      document.querySelectorAll('.tp-card').forEach(function(c){ c.classList.remove('sel'); });
      var card = r.closest('.tp-card'); card.classList.add('sel');
      document.documentElement.setAttribute('data-theme', r.value);
      var note = document.getElementById('tpNote');
      note.innerHTML = 'Saving <b>' + card.dataset.name + '</b>...';
      var fd = new FormData(); fd.append('theme', r.value);
      fetch('/save_theme', {method:'POST', body: fd, headers: {'X-Requested-With':'fetch'}, credentials:'same-origin'})
        .then(function(x){ return x.json(); })
        .then(function(d){ saved = r.value; note.innerHTML = 'Current theme: <b>' + (d.name || card.dataset.name) + '</b>'; })
        .catch(function(){ note.innerHTML = 'Could not save - please try again.'; });
    });
  });
})();
</script>'''


BASE_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en" data-theme="{{ theme_key|default('default') }}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{ title }}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
    <style>
        * { box-sizing: border-box; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f6f9; margin: 0; padding: 0; color: #333; }
        
        /* Top Header */
        .top-header { background: #ffffff; height: 65px; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; padding: 0 20px; position: fixed; top: 0; left: 0; right: 0; z-index: 1000; }
        
        /* Brand Logo Container */
        .brand-logo-container { display: flex; align-items: center; gap: 12px; font-family: 'Inter', system-ui, sans-serif; text-decoration: none; }
        .brand-text { font-size: 20px; font-weight: 700; color: #0F172A; letter-spacing: -0.5px; }
        .brand-text span { color: #2563EB; }
        .brand-text, .brand-anim { animation: brandColorCycle 36s linear infinite; }
        .brand-anim { transition: color 2s ease; }
        @keyframes brandColorCycle {
            0% { color: hsl(0,88%,48%); }
            8% { color: hsl(30,88%,48%); }
            17% { color: hsl(60,88%,48%); }
            25% { color: hsl(90,88%,48%); }
            33% { color: hsl(120,88%,48%); }
            42% { color: hsl(150,88%,48%); }
            50% { color: hsl(180,88%,48%); }
            58% { color: hsl(210,88%,48%); }
            67% { color: hsl(240,88%,48%); }
            75% { color: hsl(270,88%,48%); }
            83% { color: hsl(300,88%,48%); }
            92% { color: hsl(330,88%,48%); }
            100% { color: hsl(360,88%,48%); }
        }
        @media (prefers-reduced-motion: reduce) { .brand-text, .brand-anim { animation-duration: 120s; } }

        .user-profile-area { position: relative; display: flex; align-items: center; gap: 12px; cursor: pointer; user-select: none; }
        .user-avatar { width: 38px; height: 38px; background: #1e293b; color: #ffffff; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-weight: bold; font-size: 15px; overflow: hidden; }
        .user-avatar img { width: 100%; height: 100%; object-fit: cover; }
        .user-meta { display: flex; flex-direction: column; text-align: right; }
        .user-name-display { font-size: 14px; font-weight: bold; color: #1e293b; display: flex; align-items: center; gap: 6px; justify-content: flex-end; }
        .user-id-display { font-size: 11px; color: #64748b; font-weight: 600; }
        
        .profile-dropdown { display: none; position: absolute; top: 52px; right: 0; background: #ffffff; min-width: 220px; box-shadow: 0 10px 25px rgba(0,0,0,0.2); border: 1px solid #e2e8f0; border-radius: 8px; overflow: hidden; z-index: 99999; }
        .profile-dropdown.show { display: block !important; }
        .dropdown-header-info { padding: 15px; background: #1e293b; color: white; border-bottom: 1px solid #334155; }
        .profile-dropdown a { display: flex; align-items: center; gap: 12px; padding: 12px 16px; color: #334155; text-decoration: none; font-size: 14px; transition: background 0.2s; }
        .profile-dropdown a:hover { background-color: #f1f5f9; }
        .profile-dropdown a.logout-btn { color: #dc2626; border-top: 1px solid #e2e8f0; }

        /* Layout & Sidebar */
        .app-layout { display: flex; margin-top: 65px; min-height: calc(100vh - 65px); }
        .sidebar { width: 250px; background: #ffffff; border-right: 1px solid #e2e8f0; padding-top: 10px; position: fixed; height: calc(100vh - 65px); overflow-y: auto; }
        .sidebar a { display: flex; align-items: center; justify-content: space-between; color: #475569; text-decoration: none; padding: 11px 18px; font-size: 14px; border-left: 3px solid transparent; transition: all 0.2s; }
        .sidebar a:hover, .sidebar a.active { background: #f8fafc; color: #3b82f6; border-left-color: #3b82f6; font-weight: 600; }
        .main-content { margin-left: 250px; padding: 25px; width: calc(100% - 250px); background: #f4f6f9; }
        .settings-drawer { overflow: hidden; padding: 5px 8px 10px 18px; background: #f8fafc; animation: settingsSlideDown .24s ease-out both; }
        .settings-drawer-item { display: flex !important; justify-content: flex-start !important; gap: 9px; align-items: center; padding: 9px 10px 9px 12px !important; border: 0 !important; border-left: 2px solid #dbeafe !important; border-radius: 0 6px 6px 0; font-size: 12.5px !important; color: #475569 !important; }
        .settings-drawer-item:hover, .settings-drawer-item.current { background: #eaf2ff !important; color: #2563eb !important; border-left-color: #2563eb !important; }
        .settings-drawer-arrow { font-size: 17px; color: #94a3b8; transition: color .18s, transform .18s; }
        .settings-drawer-item:hover .settings-drawer-arrow, .settings-drawer-item.current .settings-drawer-arrow { color: #2563eb; transform: translateX(3px); }
        .settings-drawer-item span:last-child { transition: color .18s; }
        .settings-drawer-item:hover span:last-child, .settings-drawer-item.current span:last-child { color: #2563eb; }
        @keyframes settingsSlideDown { from { opacity: 0; max-height: 0; transform: translateY(-6px); } to { opacity: 1; max-height: 520px; transform: translateY(0); } }

        /* Dashboard Metric Cards */
        .metrics-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 20px; margin-bottom: 25px; }
        .metric-card { background: #ffffff; padding: 20px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); border: 1px solid #e2e8f0; display: flex; align-items: center; gap: 15px; }
        a.metric-card { text-decoration: none; color: inherit; cursor: pointer; transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease; }
        a.metric-card:hover { transform: translateY(-3px); box-shadow: 0 10px 22px rgba(15,23,42,.14); border-color: var(--t-accent, #2563eb); }
        .metric-icon { width: 48px; height: 48px; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 22px; }
        .metric-info h3 { margin: 0 0 5px 0; font-size: 11px; color: #64748b; font-weight: 600; letter-spacing: 0.5px; text-transform: uppercase; }
        .metric-info .val { font-size: 22px; font-weight: bold; color: #1e293b; }

        .panel { background: #ffffff; border-radius: 8px; padding: 20px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); border: 1px solid #e2e8f0; margin-bottom: 25px; }
        table { width: 100%; border-collapse: collapse; margin-top: 15px; }
        th, td { border-bottom: 1px solid #e2e8f0; padding: 12px 10px; text-align: left; font-size: 14px; }
        th { background-color: #f8fafc; color: #475569; font-weight: 600; }
        input[type="text"], input[type="password"], input[type="number"], input[type="date"], select { padding: 8px 12px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 14px; width: 100%; box-sizing: border-box; margin-top: 5px; }
        input.invalid-field { border: 2px solid #dc2626 !important; background-color: #fef2f2; }
        button { background-color: #2563EB; color: white; padding: 8px 16px; border: none; border-radius: 6px; font-size: 14px; cursor: pointer; transition: background 0.3s; }
        button:hover { background-color: #1d4ed8; }
        .btn-danger { background-color: #dc2626; color: white; }
        .btn-danger:hover { background-color: #b91c1c; }
        .badge { padding: 3px 8px; border-radius: 12px; font-size: 10px; font-weight: bold; }
        .badge-hr { background: #e0f2fe; color: #0284c7; }
        .badge-admin { background: #fee2e2; color: #dc2626; }
        .badge-member { background: #dcfce7; color: #16a34a; }
        .badge-pending { background: #fef3c7; color: #d97706; }
        .badge-approved { background: #dcfce7; color: #16a34a; }
        .badge-rejected { background: #fee2e2; color: #dc2626; }
        
        /* ===== Login: animated aurora background + glass-lit card ===== */
        .login-body { display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; position: relative; overflow: hidden; isolation: isolate; background: #050a16; }
        .login-body::before { content: ""; position: absolute; inset: -22%; z-index: 0; pointer-events: none;
            background: radial-gradient(38% 42% at 18% 22%, rgba(37,99,235,.58), transparent 70%), radial-gradient(34% 38% at 82% 18%, rgba(6,182,212,.44), transparent 70%), radial-gradient(40% 44% at 72% 86%, rgba(124,58,237,.44), transparent 70%), radial-gradient(30% 34% at 14% 84%, rgba(16,185,129,.30), transparent 70%);
            filter: blur(30px); animation: lbAurora 22s ease-in-out infinite alternate; }
        .login-body::after { content: ""; position: absolute; inset: 0; z-index: 0; pointer-events: none;
            background-image: linear-gradient(rgba(148,163,184,.08) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,.08) 1px, transparent 1px);
            background-size: 52px 52px; animation: lbGrid 40s linear infinite;
            -webkit-mask-image: radial-gradient(ellipse at center, #000 12%, transparent 70%); mask-image: radial-gradient(ellipse at center, #000 12%, transparent 70%); }
        .lb-fx { position: absolute; inset: 0; z-index: 1; pointer-events: none; overflow: hidden; }
        .lb-fx b { position: absolute; left: 50%; top: 50%; border-radius: 50%; border: 1px solid rgba(96,165,250,.22); transform: translate(-50%, -50%); }
        .lb-fx b.r1 { width: 560px; height: 560px; border-style: dashed; animation: lbSpin 60s linear infinite; }
        .lb-fx b.r2 { width: 780px; height: 780px; border-color: rgba(34,211,238,.15); animation: lbSpin 90s linear infinite reverse; }
        .lb-fx i { position: absolute; bottom: -14px; width: 6px; height: 6px; border-radius: 50%; background: rgba(147,197,253,.85); box-shadow: 0 0 12px 2px rgba(96,165,250,.6); opacity: 0; animation: lbRise 16s linear infinite; }
        .lb-fx i:nth-of-type(1) { left: 5%; animation-delay: 0s; animation-duration: 15s; }
        .lb-fx i:nth-of-type(2) { left: 13%; animation-delay: 4s; animation-duration: 19s; width: 4px; height: 4px; }
        .lb-fx i:nth-of-type(3) { left: 22%; animation-delay: 8s; animation-duration: 14s; }
        .lb-fx i:nth-of-type(4) { left: 31%; animation-delay: 2s; animation-duration: 21s; width: 8px; height: 8px; background: rgba(103,232,249,.8); }
        .lb-fx i:nth-of-type(5) { left: 40%; animation-delay: 11s; animation-duration: 17s; width: 4px; height: 4px; }
        .lb-fx i:nth-of-type(6) { left: 49%; animation-delay: 6s; animation-duration: 20s; }
        .lb-fx i:nth-of-type(7) { left: 58%; animation-delay: 1s; animation-duration: 16s; width: 5px; height: 5px; background: rgba(196,181,253,.85); }
        .lb-fx i:nth-of-type(8) { left: 66%; animation-delay: 9s; animation-duration: 22s; }
        .lb-fx i:nth-of-type(9) { left: 74%; animation-delay: 3s; animation-duration: 15s; width: 8px; height: 8px; background: rgba(103,232,249,.8); }
        .lb-fx i:nth-of-type(10) { left: 82%; animation-delay: 12s; animation-duration: 18s; width: 4px; height: 4px; }
        .lb-fx i:nth-of-type(11) { left: 90%; animation-delay: 5s; animation-duration: 17s; }
        .lb-fx i:nth-of-type(12) { left: 96%; animation-delay: 10s; animation-duration: 21s; width: 5px; height: 5px; background: rgba(196,181,253,.85); }
        .login-card { background: rgba(255,255,255,.97); padding: 40px; border-radius: 18px; width: 100%; max-width: 400px; border: 1px solid rgba(255,255,255,.35); box-shadow: 0 30px 80px -15px rgba(0,0,0,.7), 0 0 0 1px rgba(255,255,255,.06), 0 0 70px -10px rgba(59,130,246,.5); text-align: center; position: relative; z-index: 2; overflow: hidden; animation: lbCardIn .7s cubic-bezier(.2,.8,.2,1) both; }
        .login-card::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 4px; background: linear-gradient(90deg, #2563eb, #06b6d4, #7c3aed, #2563eb); background-size: 200% 100%; animation: lbBar 6s linear infinite; }
        .lg-logo { width: 66px; height: 66px; margin: 0 auto 12px; display: flex; align-items: center; justify-content: center; border-radius: 20px; background: linear-gradient(135deg, #eff6ff, #ecfeff); box-shadow: 0 10px 24px -8px rgba(37,99,235,.55); animation: lbFloat 4s ease-in-out infinite; }
        .login-card input:not([type=checkbox]) { transition: border-color .2s, box-shadow .2s; border-radius: 8px; }
        .login-card input:not([type=checkbox]):focus { outline: none; border-color: #2563eb !important; box-shadow: 0 0 0 3px rgba(37,99,235,.18); }
        .login-card button[type=submit] { background: linear-gradient(135deg, #2563eb, #1d4ed8); box-shadow: 0 6px 14px -4px rgba(37,99,235,.55); font-weight: 600; letter-spacing: .3px; border-radius: 8px; }
        .login-card button[type=submit]:hover { background: linear-gradient(135deg, #3b82f6, #2563eb); }
        @keyframes lbAurora { 0% { transform: translate3d(-3%,-2%,0) rotate(0deg) scale(1); } 50% { transform: translate3d(3%,2%,0) rotate(6deg) scale(1.08); } 100% { transform: translate3d(-2%,3%,0) rotate(-5deg) scale(1.04); } }
        @keyframes lbGrid { from { background-position: 0 0, 0 0; } to { background-position: 52px 52px, 52px 52px; } }
        @keyframes lbSpin { to { transform: translate(-50%, -50%) rotate(360deg); } }
        @keyframes lbRise { 0% { transform: translateY(0) scale(.6); opacity: 0; } 10% { opacity: .95; } 90% { opacity: .7; } 100% { transform: translateY(-108vh) scale(1.1); opacity: 0; } }
        @keyframes lbCardIn { from { opacity: 0; transform: translateY(24px) scale(.97); } to { opacity: 1; transform: none; } }
        @keyframes lbBar { to { background-position: 200% 0; } }
        @keyframes lbFloat { 50% { transform: translateY(-4px); } }
        @media (prefers-reduced-motion: reduce) { .login-body::before, .login-body::after, .lb-fx b, .lb-fx i, .login-card, .login-card::before, .lg-logo { animation: none !important; } }
        @media (max-width: 480px) { .login-card { padding: 30px 22px; margin: 0 14px; } .lb-fx b { display: none; } }
        .error { color: #dc2626; font-size: 13px; margin-bottom: 15px; }
        
        /* Table Row Dropdown Fix */
        .dropdown { position: relative; display: inline-block; }
        .dropbtn { background: #f8fafc; color: #475569; width: 32px; height: 32px; font-size: 16px; border: 1px solid #e2e8f0; border-radius: 6px; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.2s ease; }
        .dropbtn:hover { background: #f1f5f9; color: #1e293b; border-color: #cbd5e1; }
        .dropdown-content { display: none; position: absolute; right: 0; top: 38px; background-color: #ffffff; min-width: 145px; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1); z-index: 9999; border-radius: 8px; border: 1px solid #e2e8f0; overflow: hidden; padding: 6px; }
        .dropdown-content a { color: #334155; padding: 8px 12px; text-decoration: none; display: flex; align-items: center; gap: 10px; font-size: 13px; font-weight: 500; border-radius: 5px; }
        .dropdown-content a:hover { background-color: #f8fafc; color: #2563EB; }
        .dropdown-content a.delete-item { color: #dc2626; }
        .dropdown-content a.delete-item:hover { background-color: #fee2e2; color: #b91c1c; }
        .dropdown.show .dropdown-content { display: block; }
        
        input[type="checkbox"] { width: 18px; height: 18px; cursor: pointer; margin: 0; vertical-align: middle; }

        @keyframes dropIntoBin {
            0% { transform: translateY(-20px) scale(1) rotate(0deg); opacity: 1; }
            50% { transform: translateY(5px) scale(0.7) rotate(-20deg); opacity: 0.9; }
            100% { transform: translateY(22px) scale(0.2) rotate(45deg); opacity: 0; }
        }
        .falling-paper {
            display: inline-block;
            animation: dropIntoBin 0.9s ease-in-out infinite;
        }

        .filter-dropdown-box { display: none; position: absolute; right: 180px; top: 60px; background: white; border: 1px solid #cbd5e1; border-radius: 8px; padding: 15px; box-shadow: 0 10px 25px rgba(0,0,0,0.15); z-index: 1000; width: 300px; }
        .filter-dropdown-box.show { display: block; }

        /* Centered popup styling (SweetAlert2) */
        .swal2-popup { border-radius: 16px !important; padding: 1.8em 1.5em !important; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif !important; box-shadow: 0 20px 45px rgba(15, 23, 42, 0.25) !important; }
        .swal2-title { color: #1e293b !important; font-size: 22px !important; font-weight: 700 !important; }
        .swal2-html-container { color: #475569 !important; font-size: 15px !important; }
        .swal2-confirm, .swal2-cancel { border-radius: 8px !important; padding: 10px 26px !important; font-weight: 600 !important; }
        .swal2-container.swal2-backdrop-show { background: rgba(15, 23, 42, 0.55) !important; backdrop-filter: blur(2px); }
    </style>
    {{ theme_head|default('')|safe }}
</head>
<body>
    {{ content | safe }}
    <script>
        function toggleProfileMenu(event) {
            if (event) event.stopPropagation();
            const dropdown = document.getElementById('profileDropdown');
            if (dropdown) {
                dropdown.classList.toggle('show');
            }
        }

        function toggleRowDropdown(id, event) {
            event.stopPropagation();
            event.preventDefault();
            
            document.querySelectorAll('.dropdown-content').forEach(el => {
                if(el.id !== 'dropdown-content-' + id) {
                    el.style.display = 'none';
                    el.parentElement.classList.remove('show');
                }
            });

            const dropdownContainer = document.getElementById('dropdown-' + id);
            const dropdownMenu = document.getElementById('dropdown-content-' + id);
            
            if (dropdownMenu) {
                if (dropdownMenu.style.display === 'block') {
                    dropdownMenu.style.display = 'none';
                    dropdownContainer.classList.remove('show');
                } else {
                    dropdownMenu.style.display = 'block';
                    dropdownContainer.classList.add('show');
                }
            }
        }

        function toggleFilterCalendar(event) {
            event.stopPropagation();
            const box = document.getElementById('filterCalendarBox');
            if(box) box.classList.toggle('show');
        }

        function confirmDelete(id, name) {
            Swal.fire({
                title: 'Are you sure?',
                text: "You will not be able to recover this data afterwards!",
                icon: 'warning',
                iconColor: '#f97316',
                showCancelButton: true,
                confirmButtonColor: '#2563EB',
                cancelButtonColor: '#64748b',
                confirmButtonText: 'Yes, delete!',
                cancelButtonText: 'Cancel'
            }).then((result) => {
                if (result.isConfirmed) {
                    window.location.href = '/delete_member/' + id;
                }
            });
        }

        function confirmDeleteReq(id) {
            Swal.fire({
                title: 'Are you sure?',
                text: "You will not be able to recover this data afterwards!",
                icon: 'warning',
                iconColor: '#f97316',
                showCancelButton: true,
                confirmButtonColor: '#2563EB',
                cancelButtonColor: '#64748b',
                confirmButtonText: 'Yes, delete!',
                cancelButtonText: 'Cancel'
            }).then((result) => {
                if (result.isConfirmed) {
                    window.location.href = '/delete_requisition/' + id;
                }
            });
        }

        function toggleSelectAll(master, className, btnId) {
            const checkboxes = document.querySelectorAll('.' + className);
            checkboxes.forEach(cb => cb.checked = master.checked);
            checkSelectedCount(className, btnId);
        }

        function checkSelectedCount(className, btnId) {
            const checkedCount = document.querySelectorAll('.' + className + ':checked').length;
            const btn = document.getElementById(btnId);
            if (btn) {
                if (checkedCount > 0) {
                    btn.style.display = 'inline-block';
                } else {
                    btn.style.display = 'none';
                }
            }
        }

        function submitBulkDelete(formId, itemName, className) {
            const checkedCount = document.querySelectorAll('#' + formId + ' .' + className + ':checked').length;
            if (checkedCount === 0) {
                return;
            }

            Swal.fire({
                title: 'Are you sure?',
                text: "You will not be able to recover these " + checkedCount + " selected " + itemName + "(s) afterwards!",
                icon: 'warning',
                iconColor: '#f97316',
                showCancelButton: true,
                confirmButtonColor: '#2563EB',
                cancelButtonColor: '#64748b',
                confirmButtonText: 'Yes, delete!',
                cancelButtonText: 'Cancel'
            }).then((result) => {
                if (result.isConfirmed) {
                    document.getElementById(formId).submit();
                }
            });
        }

        window.onclick = function(event) {
            if (!event.target.closest('.user-profile-area') && !event.target.closest('.dropdown') && !event.target.closest('.filter-dropdown-box') && !event.target.closest('#filterBtn')) {
                const dropdowns = document.getElementsByClassName('profile-dropdown');
                for (let i = 0; i < dropdowns.length; i++) {
                    dropdowns[i].classList.remove('show');
                }
                document.querySelectorAll('.dropdown').forEach(el => {
                    el.classList.remove('show');
                    const content = el.querySelector('.dropdown-content');
                    if(content) content.style.display = 'none';
                });
                const filterBox = document.getElementById('filterCalendarBox');
                if(filterBox) filterBox.classList.remove('show');
            }
        }
    </script>
    <script>
    (function(){
      function parseMsg(code){
        code = code || '';
        var i = code.indexOf('confirm(');
        if(i < 0) return null;
        var rest = code.slice(i + 8).trim();
        var q = rest.charAt(0);
        if(q !== '"' && q !== "'") return null;
        var j = rest.indexOf(q, 1);
        return j > 0 ? rest.slice(1, j) : null;
      }
      function ask(msg, go){
        var danger = /delete|clear|reject|reset|remove/i.test(msg);
        if(!window.Swal){ if(window.confirm(msg)) go(); return; }
        Swal.fire({
          icon: danger ? 'warning' : 'question',
          title: danger ? 'Are you sure?' : 'Please confirm',
          text: msg,
          showCancelButton: true,
          confirmButtonText: danger ? 'Yes, do it' : 'OK',
          cancelButtonText: 'Cancel',
          confirmButtonColor: danger ? '#dc2626' : '#2563eb',
          cancelButtonColor: '#64748b',
          reverseButtons: true,
          focusCancel: danger
        }).then(function(r){ if(r.isConfirmed) go(); });
      }
      document.addEventListener('submit', function(e){
        var f = e.target;
        if(!f || !f.getAttribute) return;
        var msg = parseMsg(f.getAttribute('onsubmit'));
        if(msg === null) return;
        e.preventDefault(); e.stopImmediatePropagation();
        ask(msg, function(){ f.removeAttribute('onsubmit'); HTMLFormElement.prototype.submit.call(f); });
      }, true);
      document.addEventListener('click', function(e){
        var el = e.target.closest ? e.target.closest('[onclick*="confirm("]') : null;
        if(!el) return;
        var msg = parseMsg(el.getAttribute('onclick'));
        if(msg === null) return;
        e.preventDefault(); e.stopImmediatePropagation();
        ask(msg, function(){
          el.removeAttribute('onclick');
          if(el.tagName === 'A' && el.href){ window.location.href = el.href; }
          else { el.click(); }
        });
      }, true);
    })();
    </script>
</body>
</html>
'''

LOGIN_FX_HTML = '<div class="lb-fx" aria-hidden="true"><b class="r1"></b><b class="r2"></b>' + '<i></i>' * 12 + '</div>'
LOGIN_LOGO_HTML = ('<div class="lg-logo"><svg width="40" height="40" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">'
    '<defs><linearGradient id="lgGrad" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#2563EB"/><stop offset="100%" stop-color="#06B6D4"/></linearGradient></defs>'
    '<path d="M24 4L40 13.24V34.76L24 44L8 34.76V13.24L24 4Z" fill="url(#lgGrad)" opacity="0.18"/>'
    '<path d="M24 8L36 15V33L24 40L12 33V15L24 8Z" stroke="url(#lgGrad)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="24" cy="24" r="5" fill="url(#lgGrad)"/><circle cx="24" cy="12" r="3" fill="#2563EB"/><circle cx="34" cy="30" r="3" fill="#06B6D4"/><circle cx="14" cy="30" r="3" fill="#2563EB"/>'
    '<path d="M24 15V19" stroke="url(#lgGrad)" stroke-width="2.5" stroke-linecap="round"/><path d="M28 26.5L32 28.5" stroke="url(#lgGrad)" stroke-width="2.5" stroke-linecap="round"/><path d="M20 26.5L16 28.5" stroke="url(#lgGrad)" stroke-width="2.5" stroke-linecap="round"/></svg></div>')


@app.route('/', methods=['GET', 'POST'])
def login():
    error = ""
    identifier = ""
    if request.method == 'POST':
        identifier = request.form.get('identifier', '').strip()
        password = request.form.get('password', '').strip()
        if identifier and password:
            if identifier.lower() == ADMIN_IDENTIFIER.lower() and password == (load_settings().get('admin_password') or ADMIN_PASSWORD):
                session['logged_in'] = True
                session['user'] = identifier
                session['role'] = 'HR'
                session['owner'] = True
                session['actor_key'] = 'owner'
                session['name'] = 'Md Tanvir Hassan'
                session['user_id'] = 'ADMIN-7242'
                session['profile_pic'] = ''
                
                conn = sqlite3.connect(DB_NAME)
                log_act(conn, "HR (Owner, full access) logged in directly with password")
                conn.commit()
                conn.close()
                return redirect(url_for('dashboard'))
            else:
                # Accounts created by an administrator use direct ID/email + password login.
                user_conn = sqlite3.connect(DB_NAME)
                user_conn.row_factory = sqlite3.Row
                account = user_conn.execute(
                    "SELECT * FROM app_users WHERE (user_id=? COLLATE NOCASE OR email=? COLLATE NOCASE) AND status='Active'",
                    (identifier, identifier)
                ).fetchone()
                user_conn.close()
                if account and check_password_hash(account['password_hash'], password):
                    session['logged_in'] = True
                    session['user'] = account['email'] or account['user_id']
                    session['role'] = account['role']
                    session['name'] = account['full_name']
                    session['user_id'] = account['user_id']
                    session['db_id'] = account['id']
                    session['actor_key'] = 'U%d' % account['id']
                    session['profile_pic'] = ''
                    log_conn = sqlite3.connect(DB_NAME)
                    log_act(log_conn, f"{account['role']} account {account['user_id']} logged in")
                    log_conn.commit()
                    log_conn.close()
                    return redirect(url_for('dashboard'))
                # Login failed: tell the user why. Unknown people can NOT log in (no OTP login any more).
                if identifier.lower() == ADMIN_IDENTIFIER.lower():
                    error = "Incorrect password. Please try again."
                else:
                    chk_conn = sqlite3.connect(DB_NAME)
                    chk_conn.row_factory = sqlite3.Row
                    any_acc = chk_conn.execute(
                        "SELECT password_hash,status FROM app_users WHERE user_id=? COLLATE NOCASE OR email=? COLLATE NOCASE",
                        (identifier, identifier)).fetchone()
                    chk_conn.close()
                    if not any_acc:
                        error = "No account found with this User ID / Email. Please create an account first."
                    elif not check_password_hash(any_acc['password_hash'], password):
                        error = "Incorrect password. Please try again."
                    elif any_acc['status'] == 'Pending':
                        error = "Your account is still waiting for HR approval."
                    elif any_acc['status'] == 'Rejected':
                        error = "Your account request was rejected. Please contact HR."
                    else:
                        error = "This account cannot log in right now. Please contact HR."
        else:
            error = "Please enter both User ID/Email and Password."
            
    body_content = '''
    <div class="login-body">
        ''' + LOGIN_FX_HTML + '''
        <div class="login-card">
            ''' + LOGIN_LOGO_HTML + '''
            <h2 class="brand-anim" style="color: #1e293b; margin: 0 0 24px; font-size: 28px; letter-spacing: 1px;">OpsNexus</h2>
            ''' + (f'<div class="error">{error}</div>' if error else '') + '''
            <form method="POST">
                <input type="text" name="identifier" placeholder="User ID / Email" required autocomplete="off" value="''' + esc(identifier) + '''" style="margin-bottom: 12px;">
                <input type="password" name="password" placeholder="Password" required autocomplete="off" style="margin-bottom: 15px;">
                <button type="submit" style="width: 100%; padding: 10px;">Login</button>
            </form>
            <div style="margin-top: 14px; text-align: center;">
                <a href="/forgot" style="color: #2563eb; font-size: 13px; text-decoration: none; font-weight: 600;">Forgot password?</a>
            </div>
            <div style="display: flex; align-items: center; gap: 10px; margin: 16px 0 12px; color: #94a3b8; font-size: 12px;"><span style="flex: 1; height: 1px; background: #e2e8f0;"></span>or<span style="flex: 1; height: 1px; background: #e2e8f0;"></span></div>
            <a href="/register" style="display: block; padding: 10px; border: 1px solid #2563eb; border-radius: 6px; color: #2563eb; font-size: 14px; font-weight: 600; text-decoration: none;">Create account</a>
        </div>
    </div>
    '''
    return render_template_string(BASE_TEMPLATE, title="Login - OpsNexus", content=body_content)


# ===========================================================================
# AI SLIDE MAKER  (integrated page + API routes)
# ===========================================================================
AI_PAGE_HTML = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Slide Maker - OpsNexus</title>
<style>__AI_CSS__</style>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
</head>
<body>
<div class="topbar">
  <div class="brand"><span class="logo">\u2728</span> OpsNexus <span class="brand-sub">AI Slide Maker</span></div>
  <div class="top-actions">
    <span class="quota" id="quota">Checking quota...</span>
    <button class="ghost" id="aiHist" title="History">\U0001F5C2 History</button>
    <button class="ghost" id="aiExport" title="Export slides">\U0001F4E5 Export</button>
    <a class="ghost" href="/" title="Back to OpsNexus">\u2190 Back</a>
  </div>
</div>

<div class="layout">
  <aside class="panel">
    <div class="panel-title">Slide Request</div>
    <div class="field">
      <label for="prompt">What should this deck be about?</label>
      <textarea id="prompt" rows="3" placeholder="e.g. A 12-slide onboarding guide for new employees at the Dhaka office"></textarea>
    </div>
    <div class="field">
      <label for="img">Topic for the cover photo</label>
      <input id="img" value="office collaboration">
    </div>
    <div class="grid2">
      <div class="field">
        <label for="type">Deck type</label>
        <select id="type">__TYPELIST__</select>
      </div>
      <div class="field">
        <label for="lang">Language</label>
        <select id="lang">
          <option value="English">English</option>
          <option value="Bangla">Bangla</option>
        </select>
      </div>
    </div>
    <div class="grid2">
      <div class="field">
        <label for="theme">Theme</label>
        <select id="theme">__THEMEJSON__</select>
      </div>
      <div class="field">
        <label for="aud">Audience</label>
        <select id="aud">__AUDJSON__</select>
      </div>
    </div>
    <div class="field">
      <label class="check"><input type="checkbox" id="pics" checked> Include cover and slide photos</label>
      <label class="check"><input type="checkbox" id="admin"> Admin: create extra usable models</label>
    </div>
    <div class="row">
      <button class="primary" id="go">\u2728 Create slides</button>
      <button class="ghost" id="more">More options</button>
    </div>
    <div class="hint" id="prompt-hint">Tip: describe the outcome, audience, and length. Up to 12 slides.</div>
  </aside>

  <main class="work">
    <div class="panel">
      <div class="panel-head">
        <div class="panel-title">Slide Preview</div>
        <div class="preview-tools">
          <span id="stage-name" class="muted">Draft your deck</span>
          <button class="ghost small" id="regen" title="Regenerate current slide">\u21BB Regenerate</button>
          <button class="ghost small" id="present" title="Present">\U0001F3A0 Present</button>
          <button class="ghost small" id="download" title="Download .pptx">\U0001F4BE Download</button>
          <button class="ghost small" id="excel" title="Export .xlsx">\U0001F4CA Excel</button>
          <button class="ghost small" id="pdf" title="Print / Save PDF">\U0001F4C4 PDF</button>
          <button class="primary small" id="save" title="Save to workspace">\u2713 Save</button>
        </div>
      </div>
      <div id="stage" class="stage"><div id="stage-inner" class="slide-inner"><div class="muted">The generated preview will appear here.</div></div></div>
      <div class="preview-foot">
        <button class="ghost small" id="prev">\u2190 Previous</button>
        <span class="muted" id="stage-pos">Slide 0 / 0</span>
        <button class="ghost small" id="next">Next \u2192</button>
      </div>
    </div>

    <div class="panel">
      <div class="panel-title">Edits</div>
      <div class="field">
        <label for="edTitle">Current slide title</label>
        <input id="edTitle" placeholder="Slide title">
      </div>
      <div class="field">
        <label for="edBullets">Bullets (one per line)</label>
        <textarea id="edBullets" rows="5" placeholder="Bullet 1&#10;Bullet 2&#10;Bullet 3"></textarea>
      </div>
      <div class="field">
        <label for="edImage">Topic for this slide's photo</label>
        <input id="edImage" placeholder="e.g. office teamwork">
      </div>
      <div class="row">
        <button class="ghost small" id="bgImage">Use photo background</button>
        <button class="ghost small" id="removeBg">Remove background</button>
        <button class="primary small" id="applyEdit">Apply edits</button>
      </div>
      <div id="edit-status" class="status"></div>
    </div>

    <div class="panel">
      <div class="panel-title">Deck notes &amp; audit</div>
      <div class="grid2">
        <div class="field">
          <label for="notes">Presenter notes (all slides)</label>
          <textarea id="notes" rows="3" placeholder="Add talking points or guidance..."></textarea>
        </div>
        <div class="field">
          <label for="qs">Quick select model</label>
          <input id="qs" list="models" placeholder="Type a model name...">
          <datalist id="models"></datalist>
        </div>
      </div>
      <div class="row">
        <button class="ghost small" id="addSlide">Add slide</button>
        <button class="ghost small" id="delSlide">Delete current slide</button>
        <button class="ghost small" id="presentAgain">\U0001F3A0 Present</button>
      </div>
      <div class="status" id="notes-status"></div>
      <div class="log" id="log"></div>
    </div>
  </main>
</div>

<div id="aiMenu" class="menu">
  <div class="menu-head">AI helpers</div>
  <button class="ghost small" id="aiRegen">Regenerate current slide</button>
  <button class="ghost small" id="aiRecrop">Reframe / crop current slide</button>
  <button class="ghost small" id="aiPresent">Present</button>
  <button class="ghost small" id="aiPm">Slide manager</button>
  <button class="ghost small" id="aiExportAll">Export all (pptx)</button>
</div>

<div id="aiHistDlg" class="modal hidden" role="dialog" aria-modal="true" aria-label="AI slide history">
  <div class="modal-box">
    <div class="panel-head">
      <div class="panel-title">Slide history</div>
      <button class="ghost small" id="closeHist">\u2715</button>
    </div>
    <div id="histList" class="hist-list"></div>
  </div>
</div>

<div id="aiPm" class="modal hidden" role="dialog" aria-modal="true" aria-label="Slide manager">
  <div class="modal-box wide">
    <div class="panel-head">
      <div class="panel-title">Slide manager</div>
      <button class="ghost small" id="closePm">\u2715</button>
    </div>
    <div id="pmList" class="pm-list"></div>
  </div>
</div>

<div id="aiSfx" aria-hidden="true"></div>
<script>
const ME = __ME__;
const DECK = __DECKJSON__;
const TYPES = __TYPESJSON__;
const AUD = __AUDJSON__;
const MODELS = __MODELSJSON__;
const STYLE = __STYLEJSON__;
const SLIDES = Array.isArray(DECK.slides) ? DECK.slides.slice() : [];
let idx = 0, presentation = false, stageTimer = null, busy = false, lastReq = null;

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

function log(msg, kind='info') {
  const box = $('log');
  if (!box) return;
  const d = document.createElement('div');
  d.className = 'log-line ' + kind;
  d.textContent = msg;
  box.prepend(d);
  while (box.children.length > 120) box.removeChild(box.lastChild);
}

function setStatus(msg, kind='ok') {
  const box = $('edit-status');
  if (!box) return;
  box.textContent = msg;
  box.className = 'status ' + kind;
}

function toast(msg, kind='ok') {
  let t = $('aiSfx');
  if (!t) return;
  const d = document.createElement('div');
  d.className = 'toast ' + kind;
  d.textContent = msg;
  t.appendChild(d);
  setTimeout(() => { d.style.opacity = '0'; }, 2200);
  setTimeout(() => d.remove(), 2600);
}

function updateQuota() {
  fetch('/api/ai/quota').then(r => r.json()).then(d => {
    const el = $('quota');
    if (!el) return;
    if (d.allowed === false) el.textContent = 'Limit reached (' + d.used + '/' + d.limit + ')';
    else el.textContent = d.limit ? (d.limit - d.used) + ' creations left today' : 'Unlimited';
    el.classList.toggle('low', d.allowed === false);
  }).catch(() => {});
}

function stageHas() { return !!$('stage-inner') && !$('stage-inner').classList.contains('empty'); }

function renderStage() {
  const inner = $('stage-inner');
  if (!inner) return;
  if (!SLIDES.length) {
    inner.innerHTML = '<div class="muted">Draft your deck</div>';
    inner.classList.add('empty');
    $('stage-pos').textContent = 'Slide 0 / 0';
    $('stage-name').textContent = 'Draft your deck';
    $('edTitle').value = ''; $('edBullets').value = ''; $('edImage').value = '';
    return;
  }
  inner.classList.remove('empty');
  const s = SLIDES[idx];
  $('stage-name').textContent = 'Slide ' + (idx + 1) + ' / ' + SLIDES.length + ' \u2014 ' + s.title;
  $('stage-pos').textContent = 'Slide ' + (idx + 1) + ' / ' + SLIDES.length;
  $('edTitle').value = s.title || '';
  $('edBullets').value = (s.bullets || []).join('\n');
  $('edImage').value = s.image || '';
  const card = STYLE.card || '#1E2A5A';
  const ink = STYLE.ink || '#F4F7FF';
  inner.style.background = STYLE.bg1 || '#0B1026';
  inner.style.color = ink;
  inner.innerHTML = '<div class="slide-inner" style="background:' + STYLE.bg2 + ';color:' + ink + ';border-radius:16px;padding:28px;position:relative;min-height:420px;display:flex;flex-direction:column;justify-content:center;">'
    + '<div style="font-size:26px;font-weight:700;margin-bottom:14px;">' + esc(s.title) + '</div>'
    + '<ul style="margin:0;padding-left:20px;line-height:1.6;">' + (s.bullets || []).map(b => '<li>' + esc(b) + '</li>').join('') + '</ul>'
    + (s.image ? '<div style="margin-top:18px;font-size:12px;opacity:.8;">Photo topic: ' + esc(s.image) + '</div>' : '')
    + '</div>';
  if (presentation) inner.style.boxShadow = '0 30px 90px rgba(0,0,0,.55)';
}

function renderList() {
  $('stage-pos').textContent = 'Slide ' + (idx + 1) + ' / ' + SLIDES.length;
  $('prev').disabled = idx === 0;
  $('next').disabled = idx >= SLIDES.length - 1;
}

function go(i) {
  idx = Math.max(0, Math.min(SLIDES.length - 1, i));
  renderStage(); renderList();
}

function busyToggle(on) {
  busy = on;
  document.body.classList.toggle('busy', on);
  const btn = $('go');
  if (btn) btn.disabled = on;
}

function parseBullets(text) {
  return String(text || '').split(/\r?\n/).map(x => x.trim()).filter(Boolean).slice(0, 12);
}

async function callAPI(path, body) {
  const r = await fetch(path, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})});
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(d.error || d.message || ('HTTP ' + r.status)), d);
  return d;
}

async function generate() {
  const prompt = ($('prompt') || {}).value || '';
  if (!prompt.trim()) { toast('Please describe the deck first.', 'err'); return; }
  busyToggle(true);
  log('Generating deck...', 'info');
  try {
    const d = await callAPI('/api/ai/generate', {
      prompt: prompt, image: ($('img') || {}).value || '', type: ($('type') || {}).value || 'Education',
      lang: ($('lang') || {}).value || 'English', theme: ($('theme') || {}).value || 'Midnight',
      aud: ($('aud') || {}).value || '', admin: !!(($('admin') || {}).checked), pics: !!(($('pics') || {}).checked)
    });
    if (d.error) throw new Error(d.error);
    if (d.data && d.data.slides) SLIDES.length = 0, SLIDES.push(...d.data.slides.slice(0, 12));
    if (d.data) {
      $('notes').value = d.data.notes || '';
      if (d.deck) { DECK.title = d.deck.title; DECK.subtitle = d.deck.subtitle; DECK.image = d.deck.image; DECK.emoji = d.deck.emoji; }
    }
    idx = 0;
    renderStage(); renderList();
    lastReq = {prompt, type: ($('type') || {}).value, theme: ($('theme') || {}).value};
    log('Deck ready: ' + (d.data?.slides?.length || 0) + ' slides.', 'ok');
    toast('Deck generated.');
    updateQuota();
  } catch (e) {
    log('Generate failed: ' + e.message, 'err');
    toast(e.message, 'err');
  } finally { busyToggle(false); }
}

async function regenerate() {
  if (!SLIDES.length) return;
  busyToggle(true);
  log('Regenerating slide ' + (idx + 1) + '...', 'info');
  try {
    const d = await callAPI('/api/ai/regen', {index: idx, prompt: ($('prompt') || {}).value, type: ($('type') || {}).value});
    if (d.error) throw new Error(d.error);
    if (d.data && d.data.slides) SLIDES[idx] = d.data.slides[0];
    renderStage(); log('Slide regenerated.', 'ok');
  } catch (e) { log('Regenerate failed: ' + e.message, 'err'); toast(e.message, 'err'); }
  finally { busyToggle(false); }
}

async function applyEdit() {
  const s = SLIDES[idx];
  if (!s) return;
  s.title = ($('edTitle') || {}).value || s.title;
  s.bullets = parseBullets(($('edBullets') || {}).value);
  s.image = ($('edImage') || {}).value || s.image;
  renderStage();
  setStatus('Edits applied to the current slide.', 'ok');
}

async function addSlide() {
  if (!SLIDES.length) return;
  SLIDES.splice(idx + 1, 0, {title: 'New slide', bullets: ['Add the key point here'], image: '', emoji: '\u2728'});
  idx += 1; renderStage(); renderList(); log('Slide added.', 'ok');
}

async function delSlide() {
  if (SLIDES.length <= 1) { toast('Keep at least one slide.', 'err'); return; }
  SLIDES.splice(idx, 1);
  idx = Math.min(idx, SLIDES.length - 1);
  renderStage(); renderList(); log('Slide deleted.', 'ok');
}

async function background() {
  const s = SLIDES[idx];
  if (!s) return;
  try {
    const d = await callAPI('/api/ai/photo', {prompt: s.image || ($('prompt') || {}).value || 'office'});
    if (d.data) {
      s.image = d.data.prompt || 'office';
      s.imageData = d.data.data;
      renderStage(); toast('Photo background applied.');
    }
  } catch (e) { toast(e.message, 'err'); }
}

async function exportFile(kind) {
  try {
    const d = await callAPI(kind === 'excel' ? '/api/ai/excel' : '/api/ai/download', {mode: kind === 'excel' ? 'xlsx' : 'pptx'});
    if (d.data) {
      const a = document.createElement('a');
      a.href = 'data:application/octet-stream;base64,' + d.data;
      a.download = d.filename || 'slides.' + (kind === 'excel' ? 'xlsx' : 'pptx');
      a.click();
      toast('Exported.');
    } else toast('Export failed.', 'err');
  } catch (e) { toast(e.message, 'err'); }
}

async function openHist() {
  try {
    const d = await fetch('/api/ai/history').then(r => r.json());
    const list = $('histList');
    if (!list) return;
    list.innerHTML = (d.data || []).map((h, i) => '<div class="hist-item"><div><strong>' + esc(h.title) + '</strong><div class="muted">' + esc(h.slides) + ' slides \u00b7 ' + esc(h.created) + '</div></div><div class="row"><button class="ghost small" data-hist="' + h.id + '">Open</button><button class="ghost small danger" data-hist-del="' + h.id + '">\u2715</button></div></div>').join('') || '<div class="muted">No history yet.</div>';
    document.querySelectorAll('[data-hist]').forEach(b => b.onclick = () => {
      const h = (d.data || []).find(x => String(x.id) === b.dataset.hist);
      if (h) { if (h.slides && h.slides.length) { SLIDES.length = 0; SLIDES.push(...h.slides.slice(0, 12)); idx = 0; renderStage(); renderList(); } closeHist(); }
    });
    document.querySelectorAll('[data-hist-del]').forEach(b => b.onclick = () => {
      fetch('/api/ai/history/delete', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({id: b.dataset.histDel})}).then(() => openHist());
    });
    $('aiHistDlg').classList.remove('hidden');
  } catch (e) { toast(e.message, 'err'); }
}

async function openPm() {
  try {
    const d = await fetch('/api/ai/slides').then(r => r.json());
    const list = $('pmList');
    if (!list) return;
    list.innerHTML = (d.data || []).map((s, i) => '<div class="hist-item"><div><strong>' + esc(s.title) + '</strong><div class="muted">' + esc((s.bullets || []).slice(0, 3).join(' \u00b7 ')) + '</div></div><div class="row"><button class="ghost small" data-pm="' + i + '">Edit</button><button class="ghost small danger" data-pm-del="' + i + '">\u2715</button></div></div>').join('') || '<div class="muted">No slides.</div>';
    document.querySelectorAll('[data-pm]').forEach(b => b.onclick = () => { go(+b.dataset.pm); closePm(); });
    document.querySelectorAll('[data-pm-del]').forEach(b => b.onclick = () => { delSlide(); closePm(); });
    $('aiPm').classList.remove('hidden');
  } catch (e) { toast(e.message, 'err'); }
}

function closeHist() { $('aiHistDlg').classList.add('hidden'); }
function closePm() { $('aiPm').classList.add('hidden'); }

function bind() {
  $('go').onclick = generate;
  $('regen').onclick = regenerate;
  $('prev').onclick = () => go(idx - 1);
  $('next').onclick = () => go(idx + 1);
  $('applyEdit').onclick = applyEdit;
  $('addSlide').onclick = addSlide;
  $('delSlide').onclick = delSlide;
  $('bgImage').onclick = background;
  $('removeBg').onclick = () => { if (SLIDES[idx]) { SLIDES[idx].imageData = null; renderStage(); setStatus('Background removed.', 'ok'); } };
  $('download').onclick = () => exportFile('pptx');
  $('excel').onclick = () => exportFile('excel');
  $('pdf').onclick = () => window.print();
  $('save').onclick = () => toast('Saved to this workspace.');
  $('present').onclick = () => { presentation = !presentation; document.body.classList.toggle('present', presentation); renderStage(); };
  $('more').onclick = () => $('aiMenu').classList.toggle('hidden');
  $('aiRegen').onclick = regenerate;
  $('aiPresent').onclick = () => $('present').click();
  $('aiExportAll').onclick = () => exportFile('pptx');
  $('aiHist').onclick = openHist;
  $('closeHist').onclick = closeHist;
  $('aiPm').onclick = (e) => { if (e.target === $('aiPm')) closePm(); };
  $('closePm').onclick = closePm;
  $('aiPmStage').onclick = () => openPm();
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { closeHist(); closePm(); $('aiMenu').classList.add('hidden'); }
    if (e.key === 'ArrowRight') go(idx + 1);
    if (e.key === 'ArrowLeft') go(idx - 1);
    if (e.key === ' ' && !['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) { e.preventDefault(); $('present').click(); }
  });
  setInterval(() => { if (document.hidden === false && SLIDES.length && !presentation) {} }, 1000);
  updateQuota();
  if (DECK && DECK.slides && DECK.slides.length) { SLIDES.length = 0; SLIDES.push(...DECK.slides.slice(0, 12)); idx = 0; renderStage(); renderList(); }
}

document.addEventListener('DOMContentLoaded', bind);
</script>
</body>
</html>'''


def _ai_slide_content(deck, me):
    theme = AI_THEMES.get(deck.get('theme', 'Midnight'), AI_THEMES['Midnight'])
    type_key = deck.get('type', 'Education')
    aud = (deck.get('audience') or '')
    aud_opts = AI_AUD.get(type_key, AI_AUD['Education'])
    default_aud = aud if aud in aud_opts else (aud_opts[0] if aud_opts else '')
    opts = []
    for t, desc in AI_TYPES.items():
        sel = ' selected' if t == type_key else ''
        opts.append('<option value="%s">%s \u2014 %s</option>' % (esc(t), esc(t), esc(desc)))
    type_json = ','.join('"%s"' % esc(t) for t in AI_TYPES)
    theme_json = ','.join('"%s"' % esc(t) for t in AI_THEMES)
    theme_opts = ['<option value="%s">%s</option>' % (esc(t), esc(t)) for t in AI_THEMES]
    aud_json = ','.join('"%s"' % esc(a) for a in aud_opts)
    aud_opts_html = ['<option value="%s">%s</option>' % (esc(a), esc(a)) for a in aud_opts]
    if default_aud:
        aud_opts_html = ['<option value="%s">%s</option>' % (esc(a), esc(a)) for a in aud_opts]
    return AI_PAGE_HTML.replace('__AI_CSS__', AI_SLIDE_CSS).replace(
        '__ME__', json.dumps({'name': me, 'admin': _ai_admin_only()}, default=str)).replace(
        '__DECKJSON__', json.dumps(deck, default=str)).replace(
        '__TYPELIST__', ''.join(opts)).replace(
        '__THEMEJSON__', ''.join(theme_opts)).replace(
        '__AUDJSON__', ''.join(aud_opts_html)).replace(
        '__MODELSJSON__', json.dumps([])).replace(
        '__STYLEJSON__', json.dumps({'bg1': theme[0], 'bg2': theme[1], 'card': theme[2], 'accent': theme[3], 'ink': theme[4]}))


def _ai_deck_prompt(prompt, type_key, aud):
    return ('Build a practical, presentation-ready deck. Theme: %s. Type: %s. Audience: %s. '
            'Return a JSON object with keys: title (short deck title), subtitle (one line), emoji (single emoji), '
            'image (short English photo topic for the cover), notes (presenter notes), slides: an array of exactly '
            '8-12 slide objects, each with: title (short), emoji (single emoji), image (short English photo topic or ""), '
            'bullets (3-6 concise strings), notes (optional). Use the requested language for all text. '
            'Keep bullets short and scannable, no more than 14 words each.') % (type_key, type_key, aud or 'general professionals')


@app.route('/ai-slide')
def ai_slide_page():
    if not _ai_allowed():
        return _deny()
    deck = {'title': 'AI Slide Maker', 'subtitle': 'Generate polished presentation slides from a simple request.', 'emoji': '\U0001F3A0',
            'image': 'office presentation', 'notes': '', 'lang': _ai_lang({'prompt': ''}), 'theme': 'Midnight',
            'type': 'Education', 'audience': 'General professionals', 'slides': []}
    return render_template_string(_ai_slide_content(deck, session.get('name') or session.get('user') or 'User'))


@app.route('/api/ai/quota')
def api_ai_quota():
    if not _ai_allowed():
        return jsonify({'allowed': False, 'error': 'Please log in first.'}), 401
    allowed, used, limit = _ai_quota_left('deck')
    return jsonify({'allowed': allowed, 'used': used, 'limit': limit})


@app.route('/api/ai/generate', methods=['POST'])
def api_ai_generate():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    allowed, used, limit = _ai_quota_left('deck')
    if not allowed:
        return jsonify({'error': 'You have reached your daily creation limit (%d/%d). Try again tomorrow.' % (used, limit)}), 429
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({'error': 'Invalid request.'}), 400
    prompt = str(data.get('prompt') or '').strip()[:4000]
    if not prompt:
        return jsonify({'error': 'Please describe the deck first.'}), 400
    type_key = str(data.get('type') or 'Education')
    if type_key not in AI_TYPES:
        type_key = 'Education'
    aud = str(data.get('aud') or 'general professionals')
    lang = _ai_lang(data)
    theme = str(data.get('theme') or 'Midnight')
    if theme not in AI_THEMES:
        theme = 'Midnight'
    pics = data.get('pics') is not False
    system = ('You are an expert presentation designer. Respond only with valid JSON. '
              'Create clear, original slide content. Use the requested language. Do not include markdown fences.')
    ask = _ai_deck_prompt(prompt, type_key, aud)
    deck, err = _ai_json(system, ask)
    if err:
        return jsonify({'error': err[0].get('error', 'The AI service is unavailable. Please try again.'), 'code': err[0].get('code')}), err[1]
    if not deck or not isinstance(deck.get('slides'), list):
        return jsonify({'error': 'The AI did not return a valid deck. Please try again.'}), 502
    deck['type'] = type_key
    deck['audience'] = aud
    deck['lang'] = lang
    deck['theme'] = theme
    deck['pics'] = pics
    cleaned = _ai_clean_deck(deck)
    if not cleaned['slides']:
        cleaned['slides'] = [{'title': 'Welcome', 'bullets': ['Thank you for this presentation.'], 'image': '', 'emoji': '\u2728'}]
    _ai_bump('deck')
    history = {'id': secrets.token_hex(8), 'user_key': session.get('actor_key') or 'X', 'title': cleaned['title'][:150],
               'slides': len(cleaned['slides']), 'created': _DT.now().strftime('%Y-%m-%d %H:%M'),
               'data': cleaned, 'lang': lang, 'theme': theme}
    try:
        c = sqlite3.connect(DB_NAME)
        c.execute('INSERT INTO ai_slide_history (id,user_key,title,slides,created,data,lang,theme) VALUES (?,?,?,?,?,?,?,?)',
                  (history['id'], history['user_key'], history['title'], history['slides'], history['created'],
                   json.dumps(cleaned, ensure_ascii=False), lang, theme))
        c.commit()
        c.close()
    except Exception:
        app.logger.exception('could not save AI slide history')
    return jsonify({'deck': cleaned, 'history': history, 'quota': _ai_quota_left('deck')})


@app.route('/api/ai/regen', methods=['POST'])
def api_ai_regen():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    allowed, used, limit = _ai_quota_left('regen')
    if not allowed:
        return jsonify({'error': 'You have reached your daily limit for regenerating slides.'}), 429
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({'error': 'Invalid request.'}), 400
    idx = int(data.get('index') or 0)
    prompt = str(data.get('prompt') or '').strip()[:4000]
    type_key = str(data.get('type') or 'Education')
    if type_key not in AI_TYPES:
        type_key = 'Education'
    system = 'You are an expert presentation designer. Respond only with valid JSON.'
    ask = ('Rewrite this one slide in the requested language, keeping it useful and concise. Type: %s. '
           'Existing slide: %s. Return JSON: {"slides":[{...}]} with one slide object having title, emoji, image, bullets, notes.') % (type_key, prompt[:1200])
    obj, err = _ai_json(system, ask)
    if err:
        return jsonify({'error': err[1], 'code': err[0].get('code')}), err[1]
    if not obj or not isinstance(obj.get('slides'), list) or not obj['slides']:
        return jsonify({'error': 'The AI did not return a valid slide.'}), 502
    _ai_bump('regen')
    return jsonify({'data': {'slides': [_ai_clean_slide(obj['slides'][0])]}})


@app.route('/api/ai/photo', methods=['POST'])
def api_ai_photo():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({'error': 'Invalid request.'}), 400
    prompt = str(data.get('prompt') or 'office presentation')[:500]
    key = os.getenv('PEXELS_API_KEY')
    if not key:
        return jsonify({'error': 'Photos are not configured. Please contact the admin.'}), 503
    try:
        r = requests.get('https://api.pexels.com/v1/search', headers={'Authorization': key},
                         params={'query': prompt, 'per_page': 1, 'orientation': 'landscape'}, timeout=15)
        r.raise_for_status()
        photos = r.json().get('photos') or []
        if not photos:
            return jsonify({'error': 'No photo found for that topic.'}), 404
        img = requests.get(photos[0]['src']['large'], timeout=20)
        img.raise_for_status()
        return jsonify({'data': base64.b64encode(img.content).decode(), 'prompt': prompt})
    except Exception as e:
        app.logger.exception('photo error')
        return jsonify({'error': 'Could not fetch a photo. Please try another topic.'}), 502


@app.route('/api/ai/download')
def api_ai_download():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({'error': 'Invalid request.'}), 400
    deck = data.get('deck') or {}
    theme = str(data.get('theme') or deck.get('theme') or 'Midnight')
    if theme not in AI_THEMES:
        theme = 'Midnight'
    cleaned = _ai_clean_deck(deck)
    if not cleaned['slides']:
        return jsonify({'error': 'There is nothing to download.'}), 400
    try:
        out = _ai_build_deck(cleaned, theme, noimg=not cleaned.get('pics', True))
        return send_file(out, mimetype='application/vnd.openxmlformats-officedocument.presentationml.presentation',
                         as_attachment=True, download_name='opsnexus-slides.pptx')
    except Exception as e:
        app.logger.exception('pptx export failed: %s', e)
        return jsonify({'error': 'Could not create the PowerPoint file. Please try again.'}), 500


@app.route('/api/ai/excel')
def api_ai_excel():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    try:
        data = request.get_json(force=True) or {}
    except Exception:
        return jsonify({'error': 'Invalid request.'}), 400
    deck = data.get('deck') or {}
    cleaned = _ai_clean_deck(deck)
    if not cleaned['slides']:
        return jsonify({'error': 'There is nothing to export.'}), 400
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = Workbook()
        ws = wb.active
        ws.title = 'Slides'
        headers = ['Slide #', 'Title', 'Emoji', 'Image topic', 'Bullets', 'Notes']
        ws.append(headers)
        for i, s in enumerate(cleaned['slides'], 1):
            ws.append([i, s.get('title', ''), s.get('emoji', ''), s.get('image', ''), '\n'.join(s.get('bullets', []) or []), s.get('notes', '')])
        fill = PatternFill('solid', fgColor='1E2A5A')
        for cell in ws[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = fill
            cell.alignment = Alignment(vertical='center')
        for row in ws.iter_rows(min_row=2):
            for cell in row:
                cell.alignment = Alignment(vertical='top', wrap_text=True)
        ws.freeze_panes = 'A2'
        ws.column_dimensions['B'].width = 30
        ws.column_dimensions['E'].width = 80
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        return send_file(out, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                         as_attachment=True, download_name='opsnexus-slides.xlsx')
    except Exception as e:
        app.logger.exception('xlsx export failed: %s', e)
        return jsonify({'error': 'Could not create the Excel file. Please try again.'}), 500


@app.route('/api/ai/history')
def api_ai_history():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    try:
        c = sqlite3.connect(DB_NAME)
        rows = c.execute('SELECT id,title,slides,created FROM ai_slide_history WHERE user_key=? ORDER BY created DESC LIMIT 30',
                        (session.get('actor_key') or 'X',)).fetchall()
        c.close()
        return jsonify({'data': [{'id': r[0], 'title': r[1], 'slides': r[2], 'created': r[3]} for r in rows]})
    except Exception:
        return jsonify({'data': []})


@app.route('/api/ai/history/delete', methods=['POST'])
def api_ai_history_delete():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    try:
        data = request.get_json(force=True) or {}
        hid = str(data.get('id') or '')
        c = sqlite3.connect(DB_NAME)
        c.execute('DELETE FROM ai_slide_history WHERE id=? AND user_key=?', (hid, session.get('actor_key') or 'X'))
        c.commit()
        c.close()
        return jsonify({'ok': True})
    except Exception:
        return jsonify({'error': 'Could not delete that history item.'}), 500


@app.route('/api/ai/slides')
def api_ai_slides():
    if not _ai_allowed():
        return jsonify({'error': 'Please log in first.'}), 401
    # The current deck is kept client-side; this endpoint returns the latest history for the slide manager.
    return api_ai_history()


# ===== Dashboard Live API Endpoints =====
@app.route('/api/dashboard/kpi')
def api_dashboard_kpi():
    """Return live KPI data for dashboard cards."""
    if not session.get('logged_in'):
        return jsonify({'error': 'unauthorized'}), 401
    
    can_mem = perm('members', 'view')
    can_req = perm('requisitions', 'view')
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    
    # Total members
    total_members = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] if can_mem else 0
    
    # Active members (have balance > 0 or used > 0)
    active_members = conn.execute("SELECT COUNT(*) FROM employees WHERE balance > 0 OR used > 0").fetchone()[0] if can_mem else 0
    
    # New members this month
    current_month = _DT.now().strftime('%Y-%m')
    new_members = conn.execute(
        "SELECT COUNT(*) FROM employees WHERE strftime('%Y-%m', created_date) = ?", 
        (current_month,)
    ).fetchone()[0] if can_mem else 0
    
    # Inactive members
    inactive_members = total_members - active_members
    
    # Budget data
    total_budget = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Deposit'").fetchone()[0]
    total_expenses = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Expense'").fetchone()[0]
    total_approved_req = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM requisitions WHERE status = 'Approved'").fetchone()[0]
    
    # Monthly expense trend (last 6 months)
    months = []
    expense_trend = []
    for i in range(5, -1, -1):
        d = _DT.now() - _TD(days=30*i)
        month_key = d.strftime('%Y-%m')
        month_label = d.strftime('%b %Y')
        months.append(month_label)
        amt = conn.execute(
            "SELECT COALESCE(SUM(amount), 0) FROM requisitions WHERE status = 'Approved' AND strftime('%Y-%m', created_date) = ?",
            (month_key,)
        ).fetchone()[0]
        expense_trend.append(amt)
    
    # Expense categories (by requisition type)
    cat_rows = conn.execute("""
        SELECT type, COALESCE(SUM(amount), 0) as total
        FROM requisitions
        WHERE status = 'Approved' AND amount > 0
        GROUP BY type
    """).fetchall()
    categories = [{'type': r['type'], 'total': r['total']} for r in cat_rows]
    
    conn.close()
    
    return jsonify({
        'total_members': total_members,
        'active_members': active_members,
        'new_members': new_members,
        'inactive_members': inactive_members,
        'total_budget': total_budget,
        'total_expenses': total_expenses + total_approved_req,
        'expense_trend': expense_trend,
        'expense_months': months,
        'categories': categories,
        'timestamp': _DT.now().isoformat()
    })


@app.route('/api/dashboard/expenses_vs_budget')
def api_dashboard_expenses_vs_budget():
    """Return expenses vs budget table data."""
    if not session.get('logged_in'):
        return jsonify({'error': 'unauthorized'}), 401
    
    can_mem = perm('members', 'view')
    can_req = perm('requisitions', 'view')
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    
    # Get budget deposits
    total_budget = conn.execute("SELECT COALESCE(SUM(amount), 0) FROM fund_transactions WHERE kind = 'Deposit'").fetchone()[0]
    
    # Get expenses by category (requisition types)
    cat_rows = conn.execute("""
        SELECT type, COALESCE(SUM(amount), 0) as total
        FROM requisitions
        WHERE status = 'Approved' AND amount > 0
        GROUP BY type
    """).fetchall()
    
    # Get monthly expenses
    monthly_rows = conn.execute("""
        SELECT strftime('%Y-%m', created_date) as month, COALESCE(SUM(amount), 0) as total
        FROM requisitions
        WHERE status = 'Approved' AND amount > 0
        GROUP BY strftime('%Y-%m', created_date)
        ORDER BY month DESC
        LIMIT 12
    """).fetchall()
    
    conn.close()
    
    return jsonify({
        'total_budget': total_budget,
        'categories': [{'type': r['type'], 'total': r['total']} for r in cat_rows],
        'monthly': [{'month': r['month'], 'total': r['total']} for r in monthly_rows],
        'timestamp': _DT.now().isoformat()
    })


@app.route('/verify', methods=['GET', 'POST'])
def verify_otp():
    temp_user = session.get('temp_user')
    if not temp_user:
        return redirect(url_for('login'))
    error = ""
    if request.method == 'POST':
        entered_otp = request.form.get('otp')
        if otp_storage.get(temp_user) == entered_otp:
            # OTP one-time use: remove after successful verification
            otp_storage.pop(temp_user, None)
            session.pop('temp_user', None)
            session['logged_in'] = True
            session['user'] = temp_user
            
            if temp_user.lower() == "hr@opsnexus.com" or temp_user.lower() == "tanvir.hr7242@gmail.com":
                session['role'] = 'HR'
                session['name'] = 'HR Manager'
                session['user_id'] = 'HR-7242'
            else:
                session['role'] = 'Member'
                session['name'] = 'Team Member'
                session['user_id'] = f"EMP-{random.randint(1000, 9999)}"
                
            session['profile_pic'] = ''
            
            conn = sqlite3.connect(DB_NAME)
            log_act(conn, f"User logged in as {session['role']}")
            conn.commit()
            conn.close()
            return redirect(url_for('dashboard'))
        else:
            error = "Invalid OTP! Please try again."
            
    body_content = '''
    <div class="login-body">
        <div class="login-card">
            <h2 style="color: #1e293b; margin-top:0;">Verify OTP</h2>
            <p style="color: #64748b; font-size: 14px;">Enter the 4-digit code sent to server</p>
            ''' + (f'<div class="error">{error}</div>' if error else '') + '''
            <form method="POST">
                <input type="text" name="otp" placeholder="4-digit OTP" required maxlength="4" autocomplete="off" style="margin-bottom: 15px; text-align: center; letter-spacing: 5px; font-size: 18px;">
                <button type="submit" style="width: 100%; padding: 10px;">Verify & Login</button>
            </form>
        </div>
    </div>
    '''
    return render_template_string(BASE_TEMPLATE, title="Verify OTP - OpsNexus", content=body_content)

# ===========================================================================
# FORGOT PASSWORD / CREATE ACCOUNT  (OTP is delivered to HR through the bell icon)
# Uses NEW tables only (auth_requests, hr_notifications) + one new app_users.phone column.
# ===========================================================================
EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
# Only mail from well-known providers is accepted on sign-up (company / random / mistyped domains are rejected).
ALLOWED_EMAIL_DOMAINS = {
    'gmail.com', 'googlemail.com', 'yahoo.com', 'ymail.com', 'rocketmail.com',
    'outlook.com', 'hotmail.com', 'live.com', 'msn.com', 'icloud.com', 'me.com', 'mac.com',
    'aol.com', 'proton.me', 'protonmail.com', 'pm.me', 'zoho.com', 'gmx.com', 'mail.com', 'yandex.com',
}
# regional versions of the big providers, e.g. yahoo.co.uk, hotmail.co.uk, outlook.com.bd
ALLOWED_EMAIL_REGIONAL_RE = re.compile(r'^(yahoo|hotmail|outlook|live)\.([a-z]{2,3}|co\.[a-z]{2}|com\.[a-z]{2})$')
EMAIL_LOCAL_RE = re.compile(r'^(?!\.)(?!.*\.\.)[A-Za-z0-9._%+-]{1,64}(?<!\.)$')
BD_PHONE_RE = re.compile(r'^(?:\+?88)?(01[3-9]\d{8})$')
OTP_MAX_ATTEMPTS = 5
TS_FMT = '%Y-%m-%d %H:%M:%S'
PW_RULE_TEXT = ('Password must be at least 8 characters and include an uppercase letter, '
                'a lowercase letter, a number and a special character.')


def _utc_now():
    return _DT.now(_TZ.utc).replace(tzinfo=None)


def _otp_minutes():
    return max(1, min(60, to_int(load_settings().get('otp_expiry', 5), 5)))


def _is_expired(ts):
    try:
        return _DT.strptime(ts, TS_FMT) < _utc_now()
    except (ValueError, TypeError):
        return True


def _minutes_left(ts):
    try:
        secs = (_DT.strptime(ts, TS_FMT) - _utc_now()).total_seconds()
    except (ValueError, TypeError):
        return 1
    return max(1, int(-(-secs // 60)))


def email_provider_ok(email):
    local, _, domain = email.rpartition('@')
    if not local or not EMAIL_LOCAL_RE.match(local):
        return False
    return domain in ALLOWED_EMAIL_DOMAINS or bool(ALLOWED_EMAIL_REGIONAL_RE.match(domain))


def normalize_phone(value):
    m = BD_PHONE_RE.match(re.sub(r'[\s-]', '', value or ''))
    return m.group(1) if m else None


def password_ok(pw):
    return bool(8 <= len(pw) <= 128 and re.search(r'[a-z]', pw) and re.search(r'[A-Z]', pw)
                and re.search(r'\d', pw) and re.search(r'[^A-Za-z0-9]', pw))


def _db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def _cleanup_auth(conn):
    conn.execute("DELETE FROM auth_requests WHERE created_at < datetime('now','-1 day')")
    conn.execute("DELETE FROM hr_notifications WHERE created_at < datetime('now','-30 day')")


def _recent_request(conn, purpose, email=None, target_id=None):
    if purpose == 'register':
        row = conn.execute("SELECT 1 FROM auth_requests WHERE purpose='register' AND email=? COLLATE NOCASE "
                           "AND created_at > datetime('now','-60 seconds')", (email,)).fetchone()
    else:
        row = conn.execute("SELECT 1 FROM auth_requests WHERE purpose='reset' AND target_user_id=? "
                           "AND created_at > datetime('now','-60 seconds')", (target_id,)).fetchone()
    return bool(row)


def _new_request(conn, purpose, notif_kind, notif_title, notif_message, minutes, **f):
    """Create the OTP request and the notification that HR sees in the bell. Returns the session token."""
    otp = str(100000 + secrets.randbelow(900000))
    token = secrets.token_urlsafe(24)
    expires = (_utc_now() + _TD(minutes=minutes)).strftime(TS_FMT)
    cur = conn.execute(
        "INSERT INTO auth_requests (token,purpose,full_name,email,phone,password_hash,target_user_id,otp,expires_at) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (token, purpose, f.get('full_name'), f.get('email'), f.get('phone'), f.get('password_hash'),
         f.get('target_user_id'), otp, expires))
    conn.execute("INSERT INTO hr_notifications (kind,title,message,request_id) VALUES (?,?,?,?)",
                 (notif_kind, notif_title, notif_message, cur.lastrowid))
    return token


AUTH_CSS = '''<style>
.auth-card { text-align: left; }
.auth-heading { font-size: 19px; font-weight: 700; color: #1e293b; text-align: center; margin-top: 6px; }
.auth-sub { color: #64748b; font-size: 13.5px; text-align: center; margin: 6px 0 18px; line-height: 1.5; }
.auth-field { margin-bottom: 14px; text-align: left; }
.auth-field label { display: block; font-size: 12.5px; font-weight: 600; color: #334155; margin-bottom: 5px; }
.auth-field input { width: 100%; padding: 10px 12px; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 14px; box-sizing: border-box; margin: 0; background: #fff; color: #1e293b; }
.auth-field input:focus { outline: none; border-color: #2563eb; box-shadow: 0 0 0 3px rgba(37,99,235,.15); }
.auth-field input.otp-input { text-align: center; letter-spacing: 8px; font-size: 22px; font-weight: 700; }
.pw-wrap { position: relative; }
.pw-wrap input { padding-right: 58px; }
.pw-toggle { position: absolute; right: 6px; top: 50%; transform: translateY(-50%); background: none; border: 0; color: #64748b; padding: 4px 8px; font-size: 12px; font-weight: 600; cursor: pointer; }
.pw-toggle:hover { background: none; color: #1e293b; }
.pw-rules { list-style: none; margin: -4px 0 14px; padding: 0; display: grid; grid-template-columns: 1fr 1fr; gap: 3px 10px; font-size: 12px; color: #94a3b8; }
.pw-rules li::before { content: '\\25CB  '; }
.pw-rules li.ok { color: #16a34a; }
.pw-rules li.ok::before { content: '\\2713  '; }
.pw-match { font-size: 12px; margin: -6px 0 12px; min-height: 14px; }
.pw-match.ok { color: #16a34a; }
.pw-match.bad { color: #dc2626; }
.auth-submit { display: block; width: 100%; padding: 11px; background: #2563eb; color: #fff; border: 0; border-radius: 8px; font-size: 14px; font-weight: 600; cursor: pointer; text-align: center; text-decoration: none; box-sizing: border-box; }
.auth-submit:hover { background: #1d4ed8; }
.auth-note { margin-top: 14px; padding: 10px 12px; background: #f1f5f9; border-radius: 8px; color: #475569; font-size: 12.5px; line-height: 1.5; }
.auth-links { margin-top: 16px; text-align: center; font-size: 13px; }
.auth-links a { color: #2563eb; text-decoration: none; font-weight: 600; }
.auth-ok-icon { width: 58px; height: 58px; margin: 4px auto 10px; border-radius: 50%; background: #dcfce7; color: #16a34a; font-size: 30px; display: flex; align-items: center; justify-content: center; }
.auth-id-box { margin: 12px 0 18px; padding: 12px; border: 1px dashed #94a3b8; border-radius: 8px; text-align: center; color: #475569; font-size: 13px; }
.auth-id-box b { display: block; margin-top: 4px; font-size: 20px; letter-spacing: 1px; color: #0f172a; }
@media (max-width: 480px) { .pw-rules { grid-template-columns: 1fr; } }
</style>'''

PW_RULES_HTML = '''<ul class="pw-rules">
<li data-rule="len">8+ characters</li><li data-rule="up">Uppercase letter</li>
<li data-rule="low">Lowercase letter</li><li data-rule="num">Number</li>
<li data-rule="sp">Special character</li></ul>'''

PW_JS = '''<script>
(function(){
  var pw=document.getElementById('pw'), cf=document.getElementById('pw2'), form=document.getElementById('authForm');
  if(!pw) return;
  var rules={len:function(v){return v.length>=8;},up:function(v){return /[A-Z]/.test(v);},
             low:function(v){return /[a-z]/.test(v);},num:function(v){return /\\d/.test(v);},
             sp:function(v){return /[^A-Za-z0-9]/.test(v);}};
  function check(){
    var v=pw.value, all=true;
    Object.keys(rules).forEach(function(k){
      var ok=rules[k](v), li=document.querySelector('[data-rule="'+k+'"]');
      if(li) li.classList.toggle('ok',ok);
      if(!ok) all=false;
    });
    var m=document.getElementById('pwMatch');
    if(cf && m){
      if(!cf.value){m.textContent='';m.className='pw-match';}
      else if(cf.value===v){m.textContent='Passwords match';m.className='pw-match ok';}
      else{m.textContent='Passwords do not match';m.className='pw-match bad';}
    }
    return all && (!cf || cf.value===v);
  }
  pw.addEventListener('input',check);
  if(cf) cf.addEventListener('input',check);
  document.querySelectorAll('.pw-toggle').forEach(function(b){
    b.addEventListener('click',function(){
      var inp=document.getElementById(b.getAttribute('data-target'));
      var show=inp.type==='password'; inp.type=show?'text':'password'; b.textContent=show?'Hide':'Show';
    });
  });
  if(form) form.addEventListener('submit',function(e){
    if(!check()){
      e.preventDefault();
      if(window.Swal){Swal.fire({icon:'warning',title:'Check your password',text:'Use a strong password and make sure both fields match.'});}
    }
  });
})();
</script>'''


def _pw_field(label, field_id, name):
    return ('<div class="auth-field"><label for="' + field_id + '">' + label + '</label>'
            '<div class="pw-wrap"><input type="password" id="' + field_id + '" name="' + name + '" required '
            'maxlength="128" autocomplete="new-password">'
            '<button type="button" class="pw-toggle" data-target="' + field_id + '">Show</button></div></div>')


def _auth_page(title, heading, sub, inner, notice='', wide=False):
    notice_html = ('<div class="error" style="text-align:left;">' + esc(notice) + '</div>') if notice else ''
    body = (AUTH_CSS
            + '<div class="login-body" style="height:auto;min-height:100vh;padding:24px 12px;">' + LOGIN_FX_HTML
            + '<div class="login-card auth-card" style="max-width:' + ('460px' if wide else '400px') + ';">'
            + '<h2 class="brand-anim" style="color:#1e293b;margin:0 0 4px;font-size:26px;letter-spacing:1px;text-align:center;">OpsNexus</h2>'
            + '<div class="auth-heading">' + esc(heading) + '</div>'
            + '<p class="auth-sub">' + esc(sub) + '</p>'
            + notice_html + inner + '</div></div>')
    return render_template_string(BASE_TEMPLATE, title=title + ' - OpsNexus', content=body)


def _auth_dead_end(purpose, message):
    link, label = ('/register', 'Create account again') if purpose == 'register' else ('/forgot', 'Request a new code')
    inner = ('<a class="auth-submit" href="' + link + '">' + label + '</a>'
             '<div class="auth-links"><a href="/">&larr; Back to login</a></div>')
    return _auth_page('Verification', 'Code no longer valid', message, inner)


@app.route('/register', methods=['GET', 'POST'])
def register():
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
    error = ''
    vals = {'full_name': '', 'email': '', 'phone': ''}
    if request.method == 'POST':
        full_name = ' '.join(request.form.get('full_name', '').split())
        email = request.form.get('email', '').strip().lower()
        phone_raw = request.form.get('phone', '').strip()
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        vals = {'full_name': full_name, 'email': email, 'phone': phone_raw}
        phone = normalize_phone(phone_raw)
        if not full_name or len(full_name) > 100:
            error = 'Please enter your full name.'
        elif not EMAIL_RE.match(email) or len(email) > 120:
            error = 'Please enter a valid email address.'
        elif not email_provider_ok(email):
            error = 'Please use a valid email from a known provider such as Gmail, Yahoo, Outlook, Hotmail or iCloud.'
        elif not phone:
            error = 'Please enter a valid Bangladeshi mobile number (e.g. 01712345678).'
        elif not password_ok(password):
            error = PW_RULE_TEXT
        elif password != confirm:
            error = 'Passwords do not match.'
        else:
            mins = _otp_minutes()
            conn = _db()
            try:
                _cleanup_auth(conn)
                dup = conn.execute("SELECT 1 FROM app_users WHERE email=? COLLATE NOCASE OR phone=?",
                                   (email, phone)).fetchone()
                if dup or email == ADMIN_IDENTIFIER.lower():
                    error = 'An account with this email or phone number already exists.'
                elif _recent_request(conn, 'register', email=email):
                    error = 'A request was just sent to HR. Please wait a minute before trying again.'
                else:
                    conn.execute("UPDATE auth_requests SET status='cancelled', password_hash=NULL "
                                 "WHERE status='pending' AND purpose='register' AND email=? COLLATE NOCASE", (email,))
                    token = _new_request(
                        conn, 'register', 'new_account', 'New account request',
                        f"{full_name} | {email} | {phone} wants to create a new account.", mins,
                        full_name=full_name, email=email, phone=phone,
                        password_hash=generate_password_hash(password))
                    conn.commit()
                    session['auth_token'] = token
                    return redirect(url_for('auth_otp'))
            finally:
                conn.close()

    inner = ('<form method="POST" id="authForm">'
             '<div class="auth-field"><label>Full name</label><input type="text" name="full_name" value="' + esc(vals['full_name']) + '" required maxlength="100" autocomplete="name"></div>'
             '<div class="auth-field"><label>Email</label><input type="email" name="email" value="' + esc(vals['email']) + '" required maxlength="120" autocomplete="email" placeholder="name@gmail.com"></div>'
             '<div class="auth-field"><label>Mobile number</label><input type="tel" name="phone" value="' + esc(vals['phone']) + '" required placeholder="01XXXXXXXXX" maxlength="16" autocomplete="tel"></div>'
             + _pw_field('Password', 'pw', 'password') + PW_RULES_HTML
             + _pw_field('Confirm password', 'pw2', 'confirm_password') + '<div id="pwMatch" class="pw-match"></div>'
             '<button type="submit" class="auth-submit">Create account</button></form>'
             '<div class="auth-note">A verification code will be sent to the HR panel. Ask HR for the code to finish creating your account.</div>'
             '<div class="auth-links">Already have an account? <a href="/">Login</a></div>' + PW_JS)
    return _auth_page('Create Account', 'Create account', 'Fill in your details to get started.', inner, error, wide=True)


@app.route('/forgot', methods=['GET', 'POST'])
def forgot_password():
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
    error = ''
    ident = ''
    if request.method == 'POST':
        ident = request.form.get('identifier', '').strip()[:120]
        if not ident:
            error = 'Please enter your User ID or Email.'
        else:
            mins = _otp_minutes()
            conn = _db()
            try:
                _cleanup_auth(conn)
                acc = conn.execute("SELECT * FROM app_users WHERE (user_id=? COLLATE NOCASE OR email=? COLLATE NOCASE) "
                                   "AND status='Active'", (ident, ident)).fetchone()
                is_owner_acc = bool(acc) and ADMIN_IDENTIFIER.lower() in ((acc['email'] or '').lower(), (acc['user_id'] or '').lower())
                if not acc or is_owner_acc:
                    error = 'No active account found with this User ID / Email.'
                elif _recent_request(conn, 'reset', target_id=acc['id']):
                    error = 'A request was just sent to HR. Please wait a minute before trying again.'
                else:
                    conn.execute("UPDATE auth_requests SET status='cancelled' WHERE status='pending' "
                                 "AND purpose='reset' AND target_user_id=?", (acc['id'],))
                    token = _new_request(
                        conn, 'reset', 'forgot_password', 'Forgot password request',
                        f"{acc['full_name']} ({acc['user_id']}) | {acc['email'] or 'no email'} | "
                        f"{acc['phone'] or 'no phone on file'} asked to reset the password.", mins,
                        target_user_id=acc['id'])
                    conn.commit()
                    session['auth_token'] = token
                    return redirect(url_for('auth_otp'))
            finally:
                conn.close()

    inner = ('<form method="POST">'
             '<div class="auth-field"><label>User ID / Email</label><input type="text" name="identifier" value="' + esc(ident) + '" required maxlength="120" autocomplete="off"></div>'
             '<button type="submit" class="auth-submit">Send request to HR</button></form>'
             '<div class="auth-note">The reset code appears in the HR panel. Contact HR to get the code, then enter it on the next page to set a new password.</div>'
             '<div class="auth-links"><a href="/">&larr; Back to login</a></div>')
    return _auth_page('Forgot Password', 'Forgot password?', 'Enter your User ID or Email to request a reset code.', inner, error)


@app.route('/auth/otp', methods=['GET', 'POST'])
def auth_otp():
    mins = _otp_minutes()
    conn = _db()
    try:
        token = session.get('auth_token')
        req = conn.execute("SELECT * FROM auth_requests WHERE token=?", (token,)).fetchone() if token else None
        if not req or req['status'] != 'pending':
            session.pop('auth_token', None)
            return redirect(url_for('login'))
        purpose = req['purpose']
        error = ''
        if request.method == 'POST':
            entered = re.sub(r'\D', '', request.form.get('otp', ''))
            if _is_expired(req['expires_at']):
                conn.execute("UPDATE auth_requests SET status='expired', password_hash=NULL WHERE id=?", (req['id'],))
                conn.commit()
                session.pop('auth_token', None)
                return _auth_dead_end(purpose, 'This code has expired. Please start again to get a new one.')
            if not secrets.compare_digest(entered, req['otp']):
                attempts = (req['attempts'] or 0) + 1
                if attempts >= OTP_MAX_ATTEMPTS:
                    conn.execute("UPDATE auth_requests SET status='locked', attempts=?, password_hash=NULL WHERE id=?",
                                 (attempts, req['id']))
                    conn.commit()
                    session.pop('auth_token', None)
                    return _auth_dead_end(purpose, 'Too many wrong attempts. Please start again to get a new code.')
                conn.execute("UPDATE auth_requests SET attempts=? WHERE id=?", (attempts, req['id']))
                conn.commit()
                error = f"Incorrect code. {OTP_MAX_ATTEMPTS - attempts} attempt(s) left."
            elif purpose == 'register':
                dup = conn.execute("SELECT 1 FROM app_users WHERE email=? COLLATE NOCASE OR phone=?",
                                   (req['email'], req['phone'])).fetchone()
                new_id = None
                for _ in range(40):
                    cand = f"USR-{1000 + secrets.randbelow(9000)}"
                    if not conn.execute("SELECT 1 FROM app_users WHERE user_id=? COLLATE NOCASE", (cand,)).fetchone():
                        new_id = cand
                        break
                if dup or not new_id:
                    conn.execute("UPDATE auth_requests SET status='cancelled', password_hash=NULL WHERE id=?", (req['id'],))
                    conn.commit()
                    session.pop('auth_token', None)
                    return _auth_dead_end(purpose, 'An account with this email or phone number already exists.')
                try:
                    conn.execute(
                        "INSERT INTO app_users (full_name,user_id,email,password_hash,role,status,phone,approved_by,approved_at) "
                        "VALUES (?,?,?,?,'Member','Active',?,?,CURRENT_TIMESTAMP)",
                        (req['full_name'], new_id, req['email'], req['password_hash'], req['phone'], 'HR OTP verification'))
                    conn.execute("UPDATE auth_requests SET status='used', password_hash=NULL WHERE id=?", (req['id'],))
                    log_act(conn, f"New Member account {new_id} created after HR OTP verification")
                    conn.commit()
                except sqlite3.IntegrityError:
                    conn.rollback()
                    session.pop('auth_token', None)
                    return _auth_dead_end(purpose, 'An account with this email already exists.')
                session.pop('auth_token', None)
                inner = ('<div class="auth-ok-icon">&#10003;</div>'
                         '<div class="auth-id-box">Your User ID<b>' + esc(new_id) + '</b></div>'
                         '<a class="auth-submit" href="/">Go to login</a>'
                         '<div class="auth-note">You can log in with this User ID or your email and the password you just set.</div>')
                return _auth_page('Account Created', 'Account created!', 'Your account is ready to use.', inner)
            else:
                new_exp = (_utc_now() + _TD(minutes=mins)).strftime(TS_FMT)
                conn.execute("UPDATE auth_requests SET status='verified', expires_at=? WHERE id=?", (new_exp, req['id']))
                conn.commit()
                session.pop('auth_token', None)
                session['reset_token'] = req['token']
                return redirect(url_for('auth_new_password'))

        title = 'Verify your account' if purpose == 'register' else 'Verify password reset'
        inner = ('<form method="POST"><div class="auth-field"><input type="text" name="otp" class="otp-input" inputmode="numeric" '
                 'pattern="[0-9]{6}" maxlength="6" required placeholder="------" autocomplete="one-time-code" autofocus></div>'
                 '<button type="submit" class="auth-submit">Verify</button></form>'
                 '<div class="auth-note">The 6-digit code has been sent to the HR panel. Ask HR for the code. '
                 'It expires in about ' + str(_minutes_left(req['expires_at'])) + ' minute(s).</div>'
                 '<div class="auth-links"><a href="/">&larr; Back to login</a></div>')
        return _auth_page('Verify', title, 'Enter the code you got from HR.', inner, error)
    finally:
        conn.close()


@app.route('/auth/new-password', methods=['GET', 'POST'])
def auth_new_password():
    conn = _db()
    try:
        token = session.get('reset_token')
        req = conn.execute("SELECT * FROM auth_requests WHERE token=? AND purpose='reset' AND status='verified'",
                           (token,)).fetchone() if token else None
        if not req or _is_expired(req['expires_at']):
            session.pop('reset_token', None)
            return _auth_dead_end('reset', 'Your reset session has expired. Please request a new code.')
        error = ''
        if request.method == 'POST':
            pw = request.form.get('password', '')
            confirm = request.form.get('confirm_password', '')
            if not password_ok(pw):
                error = PW_RULE_TEXT
            elif pw != confirm:
                error = 'Passwords do not match.'
            else:
                acc = conn.execute("SELECT id,user_id FROM app_users WHERE id=? AND status='Active'",
                                   (req['target_user_id'],)).fetchone()
                if not acc:
                    session.pop('reset_token', None)
                    return _auth_dead_end('reset', 'This account is no longer active.')
                conn.execute("UPDATE app_users SET password_hash=? WHERE id=?", (generate_password_hash(pw), acc['id']))
                conn.execute("UPDATE auth_requests SET status='used' WHERE id=?", (req['id'],))
                log_act(conn, f"Password reset for {acc['user_id']} after HR OTP verification")
                conn.commit()
                session.pop('reset_token', None)
                inner = ('<div class="auth-ok-icon">&#10003;</div><a class="auth-submit" href="/">Go to login</a>')
                return _auth_page('Password Updated', 'Password updated!', 'You can now log in with your new password.', inner)
        inner = ('<form method="POST" id="authForm">' + _pw_field('New password', 'pw', 'password') + PW_RULES_HTML
                 + _pw_field('Confirm new password', 'pw2', 'confirm_password') + '<div id="pwMatch" class="pw-match"></div>'
                 '<button type="submit" class="auth-submit">Save new password</button></form>' + PW_JS)
        return _auth_page('New Password', 'Set a new password', 'Choose a strong password for your account.', inner, error)
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# HR notification bell (only HR users see it and can read these endpoints)
# ---------------------------------------------------------------------------
@app.route('/notifications/data')
def notifications_data():
    if not session.get('logged_in') or session.get('role') != 'HR':
        return jsonify({'error': 'forbidden'}), 403
    conn = _db()
    try:
        rows = conn.execute(
            "SELECT n.id,n.kind,n.title,n.message,n.is_read,n.created_at,r.otp,r.status,r.expires_at "
            "FROM hr_notifications n LEFT JOIN auth_requests r ON r.id=n.request_id ORDER BY n.id DESC LIMIT 30").fetchall()
        unread = conn.execute("SELECT COUNT(*) FROM hr_notifications WHERE is_read=0").fetchone()[0]
    finally:
        conn.close()
    items = []
    for r in rows:
        state, otp = 'expired', None
        if r['status'] == 'pending' and not _is_expired(r['expires_at']):
            state, otp = 'waiting', r['otp']
        elif r['status'] in ('used', 'verified'):
            state = 'used'
        elif r['status'] == 'cancelled':
            state = 'cancelled'
        items.append({'id': r['id'], 'kind': r['kind'], 'title': r['title'], 'message': r['message'],
                      'is_read': bool(r['is_read']), 'created_at': r['created_at'], 'otp': otp, 'state': state})
    resp = jsonify({'unread': unread, 'items': items})
    resp.headers['Cache-Control'] = 'no-store'
    return resp


@app.route('/notifications/read', methods=['POST'])
def notifications_read():
    if not session.get('logged_in') or session.get('role') != 'HR':
        return jsonify({'error': 'forbidden'}), 403
    conn = _db()
    try:
        conn.execute("UPDATE hr_notifications SET is_read=1 WHERE is_read=0")
        conn.commit()
    finally:
        conn.close()
    return jsonify({'ok': True})


HR_BELL_HTML = '''<style>
.notif-wrap { position: relative; }
.notif-bell { position: relative; width: 40px; height: 40px; border-radius: 50%; background: #f1f5f9; border: 1px solid #e2e8f0; color: #334155; display: flex; align-items: center; justify-content: center; cursor: pointer; padding: 0; }
.notif-bell:hover { background: #e2e8f0; }
.notif-bell svg { width: 20px; height: 20px; }
.notif-badge { position: absolute; top: -4px; right: -4px; min-width: 18px; height: 18px; padding: 0 5px; border-radius: 9px; background: #dc2626; color: #fff; font-size: 11px; font-weight: 700; display: none; align-items: center; justify-content: center; box-sizing: border-box; }
.notif-badge.show { display: flex; }
.notif-bell.ring svg { animation: bellRing .8s ease; transform-origin: 50% 10%; }
@keyframes bellRing { 0%,100% { transform: rotate(0); } 15% { transform: rotate(14deg); } 30% { transform: rotate(-12deg); } 45% { transform: rotate(9deg); } 60% { transform: rotate(-6deg); } 75% { transform: rotate(3deg); } }
.notif-panel { display: none; position: absolute; top: 50px; right: 0; width: 360px; max-width: 92vw; background: #fff; border: 1px solid #e2e8f0; border-radius: 10px; box-shadow: 0 10px 25px rgba(0,0,0,.2); z-index: 99999; overflow: hidden; color: #1e293b; }
.notif-panel.show { display: block; }
.notif-head { padding: 12px 14px; font-weight: 700; font-size: 14px; border-bottom: 1px solid #e2e8f0; }
.notif-list { max-height: 420px; overflow-y: auto; }
.notif-item { padding: 12px 14px; border-bottom: 1px solid #f1f5f9; font-size: 13px; text-align: left; }
.notif-item.unread { background: #eff6ff; }
.notif-title { font-weight: 700; margin-bottom: 3px; }
.notif-msg { color: #475569; line-height: 1.4; }
.notif-otp { margin-top: 8px; display: flex; align-items: center; gap: 8px; }
.notif-otp code { font-size: 20px; font-weight: 700; letter-spacing: 4px; background: #f1f5f9; border-radius: 6px; padding: 4px 10px; color: #0f172a; }
.notif-otp button { padding: 4px 10px; font-size: 12px; }
.notif-meta { margin-top: 6px; font-size: 11px; color: #94a3b8; }
.notif-empty { padding: 26px; text-align: center; color: #94a3b8; font-size: 13px; }
</style>
<div class="notif-wrap">
  <button type="button" class="notif-bell" id="notifBell" aria-label="Notifications" title="Notifications">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
    <span class="notif-badge" id="notifBadge">0</span>
  </button>
  <div class="notif-panel" id="notifPanel">
    <div class="notif-head">Notifications</div>
    <div class="notif-list" id="notifList"><div class="notif-empty">Loading...</div></div>
  </div>
</div>
<script>
(function(){
  var bell=document.getElementById('notifBell'), panel=document.getElementById('notifPanel'),
      badge=document.getElementById('notifBadge'), list=document.getElementById('notifList');
  if(!bell) return;
  var lastUnread=null;
  var STATE={waiting:'Waiting for the user to enter the code',used:'Code used',expired:'Code expired',cancelled:'Replaced by a newer request'};
  function ago(ts){
    var d=new Date(String(ts).replace(' ','T')+'Z'), s=Math.floor((Date.now()-d.getTime())/1000);
    if(isNaN(s)) return '';
    if(s<60) return 'just now';
    if(s<3600) return Math.floor(s/60)+' min ago';
    if(s<86400) return Math.floor(s/3600)+' hr ago';
    return Math.floor(s/86400)+' day ago';
  }
  function render(items){
    list.textContent='';
    if(!items.length){var e=document.createElement('div');e.className='notif-empty';e.textContent='No notifications yet';list.appendChild(e);return;}
    items.forEach(function(n){
      var it=document.createElement('div'); it.className='notif-item'+(n.is_read?'':' unread');
      var t=document.createElement('div'); t.className='notif-title'; t.textContent=(n.kind==='forgot_password'?'\\uD83D\\uDD11 ':'\\uD83D\\uDC64 ')+n.title;
      var m=document.createElement('div'); m.className='notif-msg'; m.textContent=n.message;
      it.appendChild(t); it.appendChild(m);
      if(n.otp){
        var o=document.createElement('div'); o.className='notif-otp';
        var c=document.createElement('code'); c.textContent=n.otp;
        var b=document.createElement('button'); b.type='button'; b.textContent='Copy';
        b.onclick=function(ev){ev.stopPropagation(); if(navigator.clipboard){navigator.clipboard.writeText(n.otp);} b.textContent='Copied'; setTimeout(function(){b.textContent='Copy';},1500);};
        o.appendChild(c); o.appendChild(b); it.appendChild(o);
      }
      var meta=document.createElement('div'); meta.className='notif-meta'; meta.textContent=ago(n.created_at)+' \\u00B7 '+(STATE[n.state]||'');
      it.appendChild(meta); list.appendChild(it);
    });
  }
  function load(markRead){
    fetch('/notifications/data',{credentials:'same-origin',cache:'no-store'})
      .then(function(r){return r.ok?r.json():null;})
      .then(function(d){
        if(!d) return;
        render(d.items);
        badge.textContent=d.unread>99?'99+':d.unread; badge.classList.toggle('show',d.unread>0);
        if(lastUnread!==null && d.unread>lastUnread){
          bell.classList.remove('ring'); void bell.offsetWidth; bell.classList.add('ring');
          if(window.Swal && !panel.classList.contains('show')){Swal.fire({toast:true,position:'top-end',icon:'info',title:'New notification in the HR panel',showConfirmButton:false,timer:3500});}
        }
        lastUnread=d.unread;
        if(markRead && d.unread>0){
          fetch('/notifications/read',{method:'POST',credentials:'same-origin'}).then(function(){lastUnread=0;badge.classList.remove('show');});
        }
      }).catch(function(){});
  }
  bell.addEventListener('click',function(e){e.stopPropagation(); var open=panel.classList.toggle('show'); if(open) load(true);});
  panel.addEventListener('click',function(e){e.stopPropagation();});
  document.addEventListener('click',function(){panel.classList.remove('show');});
  load(false);
  setInterval(function(){ if(!document.hidden) load(panel.classList.contains('show')); },10000);
})();
</script>'''


@app.route('/dashboard')
def dashboard():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
        
    user_id = session.get('user_id', 'ADMIN-7242')
    name = session.get('name', 'User')
    role = session.get('role', 'Member')
    user_email = session.get('user', 'tanvir@opsnexus.com')
    profile_pic = session.get('profile_pic', '')
    tab = request.args.get('tab', 'overview')
    theme_key = get_user_theme(session.get('user') or session.get('user_id'))

    # Escaped versions for safe HTML output
    name_e = esc(name)
    user_id_e = esc(user_id)
    user_email_e = esc(user_email)
    role_e = esc('Super Admin' if is_owner() else role)
    profile_pic_e = esc(profile_pic)
    
    delete_msg = request.args.get('delete_msg', '')
    success_msg = request.args.get('success_msg', '')
    
    from_date = safe_date(request.args.get('from_date', ''))
    to_date = safe_date(request.args.get('to_date', ''))
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    
    show_no_data_popup = False
    if tab == 'employees':
        if from_date and to_date:
            employees = conn.execute("SELECT * FROM employees WHERE created_date BETWEEN ? AND ?", (from_date, to_date)).fetchall()
            if len(employees) == 0:
                show_no_data_popup = True
        else:
            employees = conn.execute("SELECT * FROM employees").fetchall()
    else:
        employees = conn.execute("SELECT * FROM employees").fetchall()

    if tab == 'requisitions':
        if from_date and to_date:
            requisitions = conn.execute("SELECT * FROM requisitions WHERE created_date BETWEEN ? AND ?", (from_date, to_date)).fetchall()
            if len(requisitions) == 0:
                show_no_data_popup = True
        else:
            requisitions = conn.execute("SELECT * FROM requisitions").fetchall()
    else:
        requisitions = conn.execute("SELECT * FROM requisitions").fetchall()
        
    # Activity log: HR (and the owner) see everybody's; every other user sees ONLY his own activities.
    if is_hr():
        logs = conn.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 15").fetchall()
    else:
        logs = conn.execute("SELECT * FROM activity_logs WHERE actor_key=? ORDER BY id DESC LIMIT 15",
                            (session.get('actor_key') or '-',)).fetchall()
    
    total_balance = sum(emp['balance'] for emp in employees)
    total_used = sum(emp['used'] for emp in employees)
    total_employees = len(employees)
    total_requisitions = len(requisitions)
    approved_requisitions = len([r for r in requisitions if r['status'] == 'Approved'])
    conn.close()
    
    avatar_html = f'<img src="{profile_pic_e}" alt="Profile">' if profile_pic else esc(name[0].upper() if name else '?')
    
    company_name = esc(load_settings().get('company_name', 'OpsNexus'))
    brand_logo_html = f'''
    <a href="/dashboard?tab=overview" class="brand-logo-container">
        <svg width="36" height="36" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
            <defs>
                <linearGradient id="opsGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#2563EB" />
                    <stop offset="100%" stop-color="#06B6D4" />
                </linearGradient>
            </defs>
            <path d="M24 4L40 13.24V34.76L24 44L8 34.76V13.24L24 4Z" fill="url(#opsGradient)" opacity="0.15" />
            <path d="M24 8L36 15V33L24 40L12 33V15L24 8Z" stroke="url(#opsGradient)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round" />
            <circle cx="24" cy="24" r="5" fill="url(#opsGradient)" />
            <circle cx="24" cy="12" r="3" fill="#2563EB" />
            <circle cx="34" cy="30" r="3" fill="#06B6D4" />
            <circle cx="14" cy="30" r="3" fill="#2563EB" />
            <path d="M24 15V19" stroke="url(#opsGradient)" stroke-width="2.5" stroke-linecap="round" />
            <path d="M28 26.5L32 28.5" stroke="url(#opsGradient)" stroke-width="2.5" stroke-linecap="round" />
            <path d="M20 26.5L16 28.5" stroke="url(#opsGradient)" stroke-width="2.5" stroke-linecap="round" />
        </svg>
        <span class="brand-text">{company_name}</span>
    </a>
    '''
    
    badge_class = 'badge-member'
    if role == 'HR':
        badge_class = 'badge-hr'
    elif role == 'Admin':
        badge_class = 'badge-admin'

    popup_action_js = ""

    if delete_msg:
        popup_action_js = """
        <script>
            document.addEventListener('DOMContentLoaded', function() {
                Swal.fire({
                    title: 'Moved to Recycle Bin!',
                    html: '<div style="font-size: 36px; margin: 12px 0; position: relative; height: 50px;"><span class="falling-paper" style="position: absolute; left: calc(50% - 22px);">📄</span><span style="position: absolute; left: calc(50% - 15px); top: 15px;">🗑️</span></div>' + """ + js_str(fmt_msg(delete_msg)) + """,
                    icon: 'success',
                    confirmButtonText: 'OK',
                    confirmButtonColor: '#2563EB'
                }).then(function() {
                    """ + _swal_close_and_clear('delete_msg') + """
                });
            });
        </script>
        """
    elif success_msg:
        p_icon, p_title, p_text = popup_info(success_msg)
        p_color = '#dc2626' if p_icon == 'error' else '#2563EB'
        popup_action_js = """
        <script>
            document.addEventListener('DOMContentLoaded', function() {
                // Ensure any stuck modal/backdrop from a previous flow is cleared first
                document.querySelectorAll('.swal2-backdrop-show, .swal2-container').forEach(function(el){
                    el.classList.remove('swal2-backdrop-show');
                });
                Swal.fire({
                    icon: """ + js_str(p_icon) + """,
                    title: """ + js_str(p_title) + """,
                    text: """ + js_str(p_text) + """,
                    confirmButtonText: 'OK',
                    confirmButtonColor: '""" + p_color + """',
                    allowOutsideClick: false,
                    showCloseButton: false
                }).then(function() {
                    """ + _swal_close_and_clear('success_msg') + """
                });
            });
        </script>
        """

    if request.args.get('denied') and not popup_action_js:
        popup_action_js = """
        <script>
            document.addEventListener('DOMContentLoaded', function() {
                Swal.fire({icon: 'error', title: 'Access denied', text: 'You do not have permission to do that. Please ask the owner for access.', confirmButtonText: 'OK', confirmButtonColor: '#dc2626'}).then(function() {
                    """ + _swal_close_and_clear('denied') + """
                });
            });
        </script>
        """

    content_area = ""
    _can_reports = perm('reports', 'view')
    _can_mem = perm('members', 'view')
    _can_req = perm('requisitions', 'view')
    lnk_members = '/dashboard?tab=employees' if _can_mem else '#'
    lnk_balance = '/report/balance_report' if _can_reports else ('/dashboard?tab=employees' if _can_mem else '#')
    lnk_used = '/report/mobile_bill' if _can_reports else ('/dashboard?tab=employees' if _can_mem else '#')
    lnk_reqs = '/dashboard?tab=requisitions' if _can_req else '#'
    # Overview numbers are hidden for roles that may not open that module (no data leak through the dashboard)
    _v_emp = str(total_employees) if _can_mem else '—'
    _v_bal = '৳' + str(total_balance) if _can_mem else '—'
    _v_used = '৳' + str(total_used) if _can_mem else '—'
    _v_req = str(total_requisitions) if _can_req else '—'
    _tab_perm = {'employees': ('members', 'view'), 'requisitions': ('requisitions', 'view'),
                 'users': ('users', 'view'), 'reports': ('reports', 'view')}
    _denied = tab in _tab_perm and not perm(*_tab_perm[tab])
    if _denied:
        content_area = '<div class="panel"><h3>Access denied</h3><p>You do not have permission to open this section. Please ask the owner for access.</p></div>'
    elif tab == 'overview':
        # Live animated dashboard - will be populated via JS from /api/dashboard/kpi
        content_area = '''
        <!-- Live Dashboard Styles -->
        <style>
            /* --- Dashboard theme tokens (follow active OpsNexus theme) --- */
            /* These map to the theme's --t-* tokens defined by _build_theme_css() on html[data-theme]. */
            html .d3-page {
                --dash-bg: var(--t-bg, #f4f6f9);
                --dash-surface: var(--t-surface, #ffffff);
                --dash-surface2: var(--t-surface2, #f8fafc);
                --dash-border: var(--t-border, #e2e8f0);
                --dash-inborder: var(--t-inborder, #cbd5e1);
                --dash-text: var(--t-text, #1e293b);
                --dash-text2: var(--t-text2, #475569);
                --dash-muted: var(--t-muted, #64748b);
                --dash-accent: var(--t-accent, #2563eb);
                --dash-accent-hover: var(--t-hover, #1d4ed8);
                --dash-accent-soft: var(--t-soft, #eff6ff);
                --dash-shadow: rgba(15, 23, 42, 0.08);
                --dash-on: var(--t-onaccent, #ffffff);
                --dash-head: var(--t-head, var(--t-text));
                --dash-chart-0: var(--t-accent, #2563eb);
                --dash-chart-1: #10b981;
                --dash-chart-2: #f59e0b;
                --dash-chart-3: #ef4444;
                --dash-chart-4: #8b5cf6;
                --dash-chart-5: #ec4899;
            }
            /* Dashboard Header Actions */
            .dashboard-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 24px;
                padding-bottom: 16px;
                border-bottom: 1px solid var(--dash-border);
                flex-wrap: wrap;
                gap: 12px;
            }
            .dashboard-title h2 {
                margin: 0;
                color: var(--dash-text);
                font-size: 22px;
                font-weight: 700;
            }
            .dashboard-title p {
                margin: 4px 0 0 0;
                color: var(--dash-muted);
                font-size: 13px;
            }
            .dashboard-actions {
                display: flex;
                align-items: center;
                gap: 10px;
            }
            .btn-action {
                display: inline-flex;
                align-items: center;
                gap: 8px;
                padding: 8px 16px;
                border-radius: 8px;
                font-size: 13px;
                font-weight: 600;
                text-decoration: none;
                cursor: pointer;
                border: none;
                transition: all 0.2s ease;
            }
            .btn-action.secondary {
                background: var(--dash-surface2);
                color: var(--dash-text2);
                border: 1px solid var(--dash-border);
            }
            .btn-action.secondary:hover {
                background: var(--dash-border);
                color: var(--dash-text);
            }
            .btn-action.primary {
                background: linear-gradient(135deg, var(--dash-accent), var(--dash-accent-hover));
                color: var(--dash-on, #ffffff);
            }
            .btn-action.primary:hover {
                filter: brightness(1.08);
            }
            .live-indicator {
                display: inline-flex;
                align-items: center;
                gap: 6px;
                padding: 4px 10px;
                background: var(--dash-accent-soft);
                border: 1px solid color-mix(in srgb, var(--dash-accent) 55%, transparent);
                border-radius: 20px;
                font-size: 11px;
                color: var(--dash-head, var(--dash-text));
                font-weight: 600;
            }
            .live-indicator .dot {
                width: 6px;
                height: 6px;
                background: var(--dash-accent);
                border-radius: 50%;
                animation: pulse 2s infinite;
            }
            .live-indicator.paused .dot {
                animation: none;
                background: var(--dash-chart-2, #f59e0b);
            }
            .live-indicator.error .dot {
                animation: none;
                background: var(--dash-chart-3, #ef4444);
            }
            @keyframes pulse {
                0%, 100% { opacity: 1; transform: scale(1); }
                50% { opacity: 0.5; transform: scale(1.1); }
            }
            @media (prefers-reduced-motion: reduce) {
                .live-indicator .dot { animation: none; }
            }

            /* KPI Cards - Animated */
            .kpi-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
                gap: 20px;
                margin-bottom: 24px;
            }
            .kpi-card {
                background: var(--dash-surface);
                border: 1px solid var(--dash-border);
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 1px 3px var(--dash-shadow);
                position: relative;
                overflow: hidden;
                opacity: 0;
                transform: translateY(20px);
                animation: cardIn 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) forwards;
            }
            .kpi-card:nth-child(1) { animation-delay: 0.05s; }
            .kpi-card:nth-child(2) { animation-delay: 0.1s; }
            .kpi-card:nth-child(3) { animation-delay: 0.15s; }
            .kpi-card:nth-child(4) { animation-delay: 0.2s; }
            .kpi-card:nth-child(5) { animation-delay: 0.25s; }
            .kpi-card:nth-child(6) { animation-delay: 0.3s; }
            @keyframes cardIn {
                to { opacity: 1; transform: translateY(0); }
            }
            @media (prefers-reduced-motion: reduce) {
                .kpi-card { opacity: 1; transform: none; animation: none; }
            }
            .kpi-card::before {
                content: '';
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                height: 3px;
                background: var(--dash-card-accent, var(--dash-accent));
            }
            .kpi-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 12px;
            }
            .kpi-icon {
                width: 44px;
                height: 44px;
                border-radius: 10px;
                display: flex;
                align-items: center;
                justify-content: center;
                font-size: 20px;
            }
            .kpi-label {
                font-size: 11px;
                color: var(--dash-muted);
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.5px;
                margin: 0 0 6px 0;
            }
            .kpi-value {
                font-size: 28px;
                font-weight: 700;
                color: var(--dash-text);
                line-height: 1.2;
                font-variant-numeric: tabular-nums;
            }
            .kpi-progress {
                margin-top: 16px;
            }
            .kpi-progress-bar {
                height: 8px;
                background: var(--dash-surface2);
                border-radius: 4px;
                overflow: hidden;
            }
            .kpi-progress-fill {
                height: 100%;
                border-radius: 4px;
                width: 0;
                transition: width 1.2s cubic-bezier(0.2, 0.8, 0.2, 1);
                background: var(--dash-progress-color, var(--dash-accent));
            }
            .kpi-ring {
                position: relative;
                width: 64px;
                height: 64px;
            }
            .kpi-ring svg {
                transform: rotate(-90deg);
                width: 100%;
                height: 100%;
            }
            .kpi-ring circle.bg {
                fill: none;
                stroke: var(--dash-border);
                stroke-width: 6;
            }
            .kpi-ring circle.fg {
                fill: none;
                stroke: var(--dash-ring-color, var(--dash-accent));
                stroke-width: 6;
                stroke-linecap: round;
                stroke-dasharray: 188.5;
                stroke-dashoffset: 188.5;
                transition: stroke-dashoffset 1.2s cubic-bezier(0.2, 0.8, 0.2, 1);
            }
            .kpi-ring .ring-value {
                position: absolute;
                inset: 0;
                display: flex;
                flex-direction: column;
                align-items: center;
                justify-content: center;
                pointer-events: none;
            }
            .kpi-ring .ring-main {
                font-size: 16px;
                font-weight: 700;
                color: var(--dash-text);
            }
            .kpi-ring .ring-label {
                font-size: 10px;
                color: var(--dash-muted);
                text-transform: uppercase;
                letter-spacing: 0.3px;
            }

            /* Panel Charts */
            .charts-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(380px, 1fr));
                gap: 20px;
                margin-bottom: 24px;
            }
            .panel-card {
                background: var(--dash-surface);
                border: 1px solid var(--dash-border);
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 1px 3px var(--dash-shadow);
                opacity: 0;
                transform: translateY(20px);
                animation: cardIn 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) forwards;
            }
            .panel-card:nth-child(1) { animation-delay: 0.25s; }
            .panel-card:nth-child(2) { animation-delay: 0.3s; }
            .panel-card:nth-child(3) { animation-delay: 0.35s; }
            .panel-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 16px;
            }
            .panel-title {
                font-size: 14px;
                font-weight: 600;
                color: var(--dash-text);
                margin: 0;
            }
            .panel-subtitle {
                font-size: 12px;
                color: var(--dash-muted);
                margin: 2px 0 0 0;
            }
            .panel-chart {
                position: relative;
                height: 200px;
            }
            
            /* Expense Trend Bars (Vertical) */
            .expense-trend-chart {
                display: flex;
                align-items: flex-end;
                justify-content: space-between;
                height: 160px;
                gap: 8px;
                padding: 0 4px 20px;
            }
            .trend-bar-wrap {
                flex: 1;
                display: flex;
                flex-direction: column;
                align-items: center;
                gap: 8px;
            }
            .trend-bar {
                width: 100%;
                max-width: 48px;
                background: linear-gradient(180deg, var(--dash-chart-0), var(--dash-accent-hover));
                border-radius: 4px 4px 0 0;
                height: 0;
                transition: height 1s cubic-bezier(0.2, 0.8, 0.2, 1);
                position: relative;
                cursor: pointer;
            }
            .trend-bar:hover {
                filter: brightness(1.1);
            }
            .trend-bar .bar-value {
                position: absolute;
                top: -24px;
                left: 50%;
                transform: translateX(-50%);
                font-size: 10px;
                font-weight: 600;
                color: var(--dash-text);
                white-space: nowrap;
                opacity: 0;
                transition: opacity 0.2s;
            }
            .trend-bar:hover .bar-value {
                opacity: 1;
            }
            .trend-label {
                font-size: 10px;
                color: var(--dash-muted);
                text-align: center;
                text-transform: uppercase;
                letter-spacing: 0.3px;
                line-height: 1.2;
                max-width: 60px;
            }

            /* Category Progress Bars (Horizontal) */
            .category-list {
                display: flex;
                flex-direction: column;
                gap: 14px;
            }
            .category-item {
                display: flex;
                flex-direction: column;
                gap: 6px;
            }
            .category-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
            }
            .category-name {
                font-size: 12px;
                font-weight: 500;
                color: var(--dash-text2);
            }
            .category-value {
                font-size: 12px;
                font-weight: 600;
                color: var(--dash-text);
                font-variant-numeric: tabular-nums;
            }
            .category-bar {
                height: 10px;
                background: var(--dash-surface2);
                border-radius: 5px;
                overflow: hidden;
            }
            .category-fill {
                height: 100%;
                border-radius: 5px;
                width: 0;
                transition: width 1.2s cubic-bezier(0.2, 0.8, 0.2, 1);
                background: linear-gradient(90deg, var(--cat-color), var(--cat-color-light));
            }
            .category-fill[data-color="0"] { --cat-color: var(--dash-chart-0); --cat-color-light: color-mix(in srgb, var(--dash-chart-0) 65%, var(--dash-surface)); }
            .category-fill[data-color="1"] { --cat-color: var(--dash-chart-1); --cat-color-light: color-mix(in srgb, var(--dash-chart-1) 65%, var(--dash-surface)); }
            .category-fill[data-color="2"] { --cat-color: var(--dash-chart-2); --cat-color-light: color-mix(in srgb, var(--dash-chart-2) 65%, var(--dash-surface)); }
            .category-fill[data-color="3"] { --cat-color: var(--dash-chart-3); --cat-color-light: color-mix(in srgb, var(--dash-chart-3) 65%, var(--dash-surface)); }
            .category-fill[data-color="4"] { --cat-color: var(--dash-chart-4); --cat-color-light: color-mix(in srgb, var(--dash-chart-4) 65%, var(--dash-surface)); }
            .category-fill[data-color="5"] { --cat-color: var(--dash-chart-5); --cat-color-light: color-mix(in srgb, var(--dash-chart-5) 65%, var(--dash-surface)); }

            /* Wave Chart (Total Budget) */
            .wave-chart {
                height: 180px;
                position: relative;
            }
            .wave-chart svg { width: 100%; height: 100%; }

            /* Expenses vs Budget Section */
            .evb-section {
                background: var(--dash-surface);
                border: 1px solid var(--dash-border);
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 1px 3px var(--dash-shadow);
                opacity: 0;
                transform: translateY(20px);
                animation: cardIn 0.5s cubic-bezier(0.2, 0.8, 0.2, 1) forwards;
                animation-delay: 0.4s;
            }
            .evb-header {
                display: flex;
                align-items: center;
                justify-content: space-between;
                margin-bottom: 16px;
                flex-wrap: wrap;
                gap: 12px;
            }
            .evb-title {
                font-size: 15px;
                font-weight: 600;
                color: var(--dash-text);
                margin: 0;
            }
            .evb-summary {
                display: flex;
                gap: 20px;
                font-size: 12px;
            }
            .evb-summary-item {
                display: flex;
                align-items: center;
                gap: 6px;
            }
            .evb-summary-label { color: var(--dash-muted); }
            .evb-summary-value { font-weight: 600; color: var(--dash-text); font-variant-numeric: tabular-nums; }
            .evb-summary-value.expense { color: var(--dash-chart-3); }
            .evb-summary-value.budget { color: var(--dash-chart-1); }
            .evb-summary-value.remaining { color: var(--dash-chart-2); }
            .evb-chart {
                height: 220px;
                margin-bottom: 20px;
            }
            .evb-table {
                width: 100%;
                border-collapse: collapse;
                font-size: 13px;
            }
            .evb-table th,
            .evb-table td {
                padding: 12px 10px;
                border-bottom: 1px solid var(--dash-border);
                text-align: left;
            }
            .evb-table th {
                background: var(--dash-surface2);
                color: var(--dash-text2);
                font-weight: 600;
                font-size: 11px;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }
            .evb-table tr:last-child td { border-bottom: none; }
            .evb-table td.category { font-weight: 500; color: var(--dash-text2); }
            .evb-table td.amount { color: var(--dash-chart-3); font-weight: 600; font-variant-numeric: tabular-nums; }
            .evb-table td.pct { color: var(--dash-muted); font-variant-numeric: tabular-nums; }
            .evb-table td.bar-cell { width: 40%; }
            .evb-table .mini-bar {
                height: 8px;
                background: var(--dash-surface2);
                border-radius: 4px;
                overflow: hidden;
            }
            .evb-table .mini-fill {
                height: 100%;
                border-radius: 4px;
                width: 0;
                transition: width 1s cubic-bezier(0.2, 0.8, 0.2, 1);
            }
            .evb-table .mini-fill[data-color="0"] { background: var(--dash-chart-0); }
            .evb-table .mini-fill[data-color="1"] { background: var(--dash-chart-1); }
            .evb-table .mini-fill[data-color="2"] { background: var(--dash-chart-2); }
            .evb-table .mini-fill[data-color="3"] { background: var(--dash-chart-3); }
            .evb-table .mini-fill[data-color="4"] { background: var(--dash-chart-4); }
            .evb-table .mini-fill[data-color="5"] { background: var(--dash-chart-5); }
        </style>

        <!-- Dashboard Header -->
        <div class="dashboard-header">
            <div class="dashboard-title">
                <h2>Dashboard</h2>
                <p>Live business overview &mdash; auto-refreshes every 30s</p>
            </div>
            <div class="dashboard-actions">
                <span class="live-indicator" id="liveIndicator">
                    <span class="dot"></span>
                    <span>Live</span>
                </span>
                <button class="btn-action secondary" onclick="refreshDashboard()" id="refreshBtn" title="Refresh now">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M23 4v6h-6"/><path d="M1 20v-6h6"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
                    Refresh
                </button>
                <button class="btn-action primary" onclick="printDashboard()" title="Print dashboard">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="6 9 6 2 18 2 18 9"/><path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><rect x="6" y="14" width="12" height="8"/></svg>
                    Print
                </button>
                <button class="btn-action secondary" onclick="openGeneralSettings()" title="General Settings">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
                    Settings
                </button>
            </div>
        </div>

        <!-- KPI Cards Row -->
        <div class="kpi-grid" id="kpiGrid">
            <!-- Active Users (Ring) -->
            <div class="kpi-card" style="--dash-card-accent: var(--dash-chart-0); --dash-progress-color: var(--dash-chart-0); --dash-ring-color: var(--dash-chart-0);">
                <div class="kpi-header">
                    <div class="kpi-icon" style="background: var(--dash-surface2); color: var(--dash-chart-0);">👥</div>
                </div>
                <div class="kpi-label">Active Users</div>
                <div class="kpi-value" id="kpiActiveUsers">--</div>
                <div class="kpi-ring" id="activeUsersRing" data-total="0">
                    <svg viewBox="0 0 64 64">
                        <circle class="bg" cx="32" cy="32" r="30"></circle>
                        <circle class="fg" cx="32" cy="32" r="30" style="--dash-ring-color: var(--dash-chart-0);"></circle>
                    </svg>
                    <div class="ring-value">
                        <span class="ring-main" id="activeRingVal">--</span>
                        <span class="ring-label">of Total</span>
                    </div>
                </div>
            </div>
            <!-- New Users (Bar) -->
            <div class="kpi-card" style="--dash-card-accent: var(--dash-chart-1); --dash-progress-color: var(--dash-chart-1);">
                <div class="kpi-header">
                    <div class="kpi-icon" style="background: var(--dash-surface2); color: var(--dash-chart-1);">✨</div>
                </div>
                <div class="kpi-label">New Users This Month</div>
                <div class="kpi-value" id="kpiNewUsers">--</div>
                <div class="kpi-progress">
                    <div class="kpi-progress-bar">
                        <div class="kpi-progress-fill" id="newUsersBar" style="--dash-progress-color: var(--dash-chart-1);"></div>
                    </div>
                </div>
            </div>
            <!-- Deactive Users (Ring) -->
            <div class="kpi-card" style="--dash-card-accent: var(--dash-chart-2); --dash-progress-color: var(--dash-chart-2); --dash-ring-color: var(--dash-chart-2);">
                <div class="kpi-header">
                    <div class="kpi-icon" style="background: var(--dash-surface2); color: var(--dash-chart-2);">😴</div>
                </div>
                <div class="kpi-label">Deactive Users</div>
                <div class="kpi-value" id="kpiInactiveUsers">--</div>
                <div class="kpi-ring" id="inactiveUsersRing" data-total="0">
                    <svg viewBox="0 0 64 64">
                        <circle class="bg" cx="32" cy="32" r="30"></circle>
                        <circle class="fg" cx="32" cy="32" r="30" style="--dash-ring-color: var(--dash-chart-2);"></circle>
                    </svg>
                    <div class="ring-value">
                        <span class="ring-main" id="inactiveRingVal">--</span>
                        <span class="ring-label">of Total</span>
                    </div>
                </div>
            </div>
            <!-- Total Users (Bar) -->
            <div class="kpi-card" style="--dash-card-accent: var(--dash-chart-4); --dash-progress-color: var(--dash-chart-4);">
                <div class="kpi-header">
                    <div class="kpi-icon" style="background: var(--dash-surface2); color: var(--dash-chart-4);">📋</div>
                </div>
                <div class="kpi-label">Total Users</div>
                <div class="kpi-value" id="kpiTotalUsers">--</div>
                <div class="kpi-progress">
                    <div class="kpi-progress-bar">
                        <div class="kpi-progress-fill" id="totalUsersBar" style="--dash-progress-color: var(--dash-chart-4);"></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Charts Row -->
        <div class="charts-grid">
            <!-- Total Budget (Wave Chart) -->
            <div class="panel-card">
                <div class="panel-header">
                    <div>
                        <h3 class="panel-title">Total Budget</h3>
                        <p class="panel-subtitle">Available funds &amp; utilization</p>
                    </div>
                </div>
                <div class="panel-chart wave-chart" id="budgetWaveChart"></div>
                <div style="display:flex;gap:16px;margin-top:12px;font-size:12px;">
                    <div class="evb-summary-item"><span class="evb-summary-label">Budget:</span><span class="evb-summary-value budget" id="waveBudget">৳0</span></div>
                    <div class="evb-summary-item"><span class="evb-summary-label">Used:</span><span class="evb-summary-value expense" id="waveUsed">৳0</span></div>
                    <div class="evb-summary-item"><span class="evb-summary-label">Remaining:</span><span class="evb-summary-value remaining" id="waveRemaining">৳0</span></div>
                </div>
            </div>
            <!-- Expense Trend (Vertical Bars) -->
            <div class="panel-card">
                <div class="panel-header">
                    <div>
                        <h3 class="panel-title">Expense Trend</h3>
                        <p class="panel-subtitle">Monthly approved expenses</p>
                    </div>
                </div>
                <div class="expense-trend-chart" id="expenseTrendChart"></div>
            </div>
            <!-- All Expenses By Category (Horizontal Bars) -->
            <div class="panel-card">
                <div class="panel-header">
                    <div>
                        <h3 class="panel-title">All Expenses By Category</h3>
                        <p class="panel-subtitle">Approved requisitions by type</p>
                    </div>
                </div>
                <div class="category-list" id="categoryBars"></div>
            </div>
        </div>

        <!-- Expenses Vs Budget Section -->
        <div class="evb-section">
            <div class="evb-header">
                <h3 class="evb-title">Expenses Vs Budget</h3>
                <div class="evb-summary" id="evbSummary">
                    <div class="evb-summary-item"><span class="evb-summary-label">Total Budget:</span><span class="evb-summary-value budget" id="evbTotalBudget">৳0</span></div>
                    <div class="evb-summary-item"><span class="evb-summary-label">Total Expenses:</span><span class="evb-summary-value expense" id="evbTotalExpenses">৳0</span></div>
                    <div class="evb-summary-item"><span class="evb-summary-label">Remaining:</span><span class="evb-summary-value remaining" id="evbRemaining">৳0</span></div>
                </div>
            </div>
            <div class="evb-chart" id="evbChart"></div>
            <table class="evb-table" id="evbTable">
                <thead>
                    <tr>
                        <th>Category</th>
                        <th>Expenses</th>
                        <th>% of Budget</th>
                        <th>Visual</th>
                    </tr>
                </thead>
                <tbody></tbody>
            </table>
        </div>

        <!-- Live Dashboard JavaScript -->
        <script>
        (function() {
            'use strict';
            
            // State
            let refreshInterval = null;
            let charts = { budgetWave: null, evb: null };
            let isRefreshing = false;
            const REFRESH_MS = 30000; // 30 seconds
            const CURRENCY = '৳';
            
            // Utility
            const $ = (sel, ctx = document) => ctx.querySelector(sel);
            const $$ = (sel, ctx = document) => Array.from(ctx.querySelectorAll(sel));
            const fmt = (n) => CURRENCY + (typeof n === 'number' ? n.toLocaleString() : String(n));
            const fmtNum = (n) => (typeof n === 'number' ? n.toLocaleString() : String(n));
            
            // Live indicator
            function setLiveStatus(status) {
                const ind = $('#liveIndicator');
                if (!ind) return;
                ind.className = 'live-indicator ' + status;
            }
            
            // Animate number count-up
            function animateValue(el, start, end, duration = 800) {
                if (!el) return;
                const startTime = performance.now();
                function step(now) {
                    const progress = Math.min((now - startTime) / duration, 1);
                    const eased = 1 - Math.pow(1 - progress, 3); // easeOutCubic
                    const val = Math.round(start + (end - start) * eased);
                    el.textContent = fmtNum(val);
                    if (progress < 1) requestAnimationFrame(step);
                }
                requestAnimationFrame(step);
            }
            
            // Animate progress bar
            function animateBar(barEl, targetPct) {
                if (!barEl) return;
                barEl.style.width = targetPct + '%';
            }
            
            // Animate SVG ring
            function animateRing(ringEl, pct) {
                if (!ringEl) return;
                const circle = ringEl.querySelector('circle.fg');
                if (!circle) return;
                const radius = 30;
                const circumference = 2 * Math.PI * radius;
                const offset = circumference * (1 - pct / 100);
                circle.style.strokeDashoffset = offset;
            }
            
            // Build wave chart (SVG)
            function buildWaveChart(budget, used) {
                const container = $('#budgetWaveChart');
                if (!container) return;
                const remaining = budget - used;
                const usedPct = budget > 0 ? (used / budget) * 100 : 0;
                
                // Simple SVG wave
                const w = container.clientWidth || 400;
                const h = 180;
                const waveHeight = 60;
                const points = 50;
                let path = '';
                for (let i = 0; i <= points; i++) {
                    const x = (i / points) * w;
                    const wave = Math.sin((i / points) * Math.PI * 2 + Date.now() / 1000) * (waveHeight * 0.3);
                    const y = h - waveHeight - (usedPct / 100) * (h - waveHeight * 2) + wave;
                    path += (i === 0 ? 'M' : 'L') + x + ',' + y;
                }
                path += 'L' + w + ',' + h + 'L0,' + h + 'Z';
                
                container.innerHTML = '<svg viewBox="0 0 ' + w + ' ' + h + '" preserveAspectRatio="none">' +
                    '<defs>' +
                    '<linearGradient id="waveGrad" x1="0" y1="0" x2="0" y2="1">' +
                    '<stop offset="0%" stop-color="var(--dash-chart-0)" stop-opacity="0.45"/>' +
                    '<stop offset="100%" stop-color="var(--dash-chart-0)" stop-opacity="0.12"/>' +
                    '</linearGradient>' +
                    '</defs>' +
                    '<path d="' + path + '" fill="url(#waveGrad)"/>' +
                    '</svg>';
                
                // Update summary
                $('#waveBudget').textContent = fmt(budget);
                $('#waveUsed').textContent = fmt(used);
                $('#waveRemaining').textContent = fmt(remaining);
                
                // Animate wave
                let frame = 0;
                function animateWave() {
                    if (!container.querySelector('path')) return;
                    frame++;
                    let path = '';
                    for (let i = 0; i <= points; i++) {
                        const x = (i / points) * w;
                        const wave = Math.sin((i / points) * Math.PI * 2 + frame * 0.02) * (waveHeight * 0.3);
                        const y = h - waveHeight - (usedPct / 100) * (h - waveHeight * 2) + wave;
                        path += (i === 0 ? 'M' : 'L') + x + ',' + y;
                    }
                    path += 'L' + w + ',' + h + 'L0,' + h + 'Z';
                    container.querySelector('path').setAttribute('d', path);
                    requestAnimationFrame(animateWave);
                }
                // Respect reduced motion
                if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
                    animateWave();
                }
            }
            
            // Build expense trend vertical bars
            function buildExpenseTrend(months, values) {
                const container = $('#expenseTrendChart');
                if (!container) return;
                const maxVal = Math.max(...values, 1);
                
                container.innerHTML = months.map((month, i) => {
                    const val = values[i];
                    const h = maxVal > 0 ? (val / maxVal) * 100 : 0;
                    return '<div class="trend-bar-wrap">' +
                        '<div class="trend-bar" style="height: 0;" data-target-h="' + h + '">' +
                        '<span class="bar-value">' + fmt(val) + '</span>' +
                        '</div>' +
                        '<span class="trend-label">' + month + '</span>' +
                        '</div>';
                }).join('');
                
                // Animate bars
                setTimeout(() => {
                    $$('.trend-bar', container).forEach((bar, i) => {
                        const h = parseFloat(bar.dataset.targetH);
                        bar.style.height = h + '%';
                    });
                }, 50);
            }
            
            // Build category horizontal bars
            function buildCategoryBars(categories) {
                const container = $('#categoryBars');
                if (!container) return;
                const maxVal = Math.max(...categories.map(c => c.total), 1);
                
                container.innerHTML = categories.map((cat, i) => {
                    const pct = maxVal > 0 ? (cat.total / maxVal) * 100 : 0;
                    return '<div class="category-item">' +
                        '<div class="category-header">' +
                        '<span class="category-name">' + cat.type + '</span>' +
                        '<span class="category-value">' + fmt(cat.total) + '</span>' +
                        '</div>' +
                        '<div class="category-bar">' +
                        '<div class="category-fill" data-color="' + (i % 6) + '" style="width: 0;"></div>' +
                        '</div>' +
                        '</div>';
                }).join('');
                
                // Animate bars
                setTimeout(() => {
                    $$('.category-fill', container).forEach((fill, i) => {
                        const cat = categories[i];
                        const pct = maxVal > 0 ? (cat.total / maxVal) * 100 : 0;
                        fill.style.width = pct + '%';
                    });
                }, 50);
            }
            
            // Build Expenses vs Budget Chart (Chart.js)
            function buildEvbChart(data) {
                const ctx = document.getElementById('evbChart');
                if (!ctx) return;
                
                // Destroy existing
                if (charts.evb) {
                    charts.evb.destroy();
                }
                
                const cats = data.categories || [];
                const labels = cats.map(c => c.type);
                const values = cats.map(c => c.total);
                
                // Read theme-aware chart colors from computed CSS vars
                const dashEl = document.querySelector('.d3-page');
                const comp = dashEl ? getComputedStyle(dashEl) : null;
                const chartBg = i => {
                    if (!comp) return ['#2563eb','#10b981','#f59e0b','#ef4444','#8b5cf6','#ec4899'][i];
                    return comp.getPropertyValue('--dash-chart-' + i).trim() || ['#2563eb','#10b981','#f59e0b','#ef4444','#8b5cf6','#ec4899'][i];
                };
                const doughnutColors = cats.map((_, i) => chartBg(i % 6));
                
                charts.evb = new Chart(ctx, {
                    type: 'doughnut',
                    data: {
                        labels: labels,
                        datasets: [{
                            data: values,
                            backgroundColor: doughnutColors,
                            borderWidth: 0,
                            borderRadius: 4,
                            spacing: 2
                        }]
                    },
                    options: {
                        responsive: true,
                        maintainAspectRatio: false,
                        cutout: '70%',
                        plugins: {
                            legend: {
                                display: false
                            },
                            tooltip: {
                                callbacks: {
                                    label: (ctx) => ctx.label + ': ' + fmt(ctx.raw)
                                }
                            }
                        },
                        animation: {
                            animateRotate: true,
                            animateScale: true,
                            duration: 1000,
                            easing: 'easeOutCubic'
                        }
                    }
                });
            }
            
            // Build EVB Table
            function buildEvbTable(data) {
                const tbody = $('#evbTable tbody');
                if (!tbody) return;
                
                const budget = data.total_budget || 0;
                const cats = data.categories || [];
                
                tbody.innerHTML = cats.map((cat, i) => {
                    const pct = budget > 0 ? ((cat.total / budget) * 100).toFixed(1) : 0;
                    return '<tr>' +
                        '<td class="category">' + cat.type + '</td>' +
                        '<td class="amount">' + fmt(cat.total) + '</td>' +
                        '<td class="pct">' + pct + '%</td>' +
                        '<td class="bar-cell">' +
                        '<div class="mini-bar">' +
                        '<div class="mini-fill" data-color="' + (i % 6) + '" style="width: 0;"></div>' +
                        '</div>' +
                        '</td>' +
                        '</tr>';
                }).join('');
                
                // Animate mini bars
                setTimeout(() => {
                    $$('.mini-fill', tbody).forEach((fill, i) => {
                        const cat = cats[i];
                        const pct = budget > 0 ? (cat.total / budget) * 100 : 0;
                        fill.style.width = pct + '%';
                    });
                }, 50);
            }
            
            // Main fetch & render
            async function fetchDashboard() {
                if (isRefreshing) return;
                isRefreshing = true;
                
                const btn = $('#refreshBtn');
                if (btn) btn.disabled = true;
                
                try {
                    setLiveStatus('ok');
                    
                    // Fetch KPI data
                    const kpiRes = await fetch('/api/dashboard/kpi', { credentials: 'same-origin' });
                    const kpi = await kpiRes.json();
                    window.__lastKpi = kpi;
                    
                    if (kpi.error) throw new Error(kpi.error);
                    
                    // Render KPIs
                    animateValue($('#kpiActiveUsers'), 0, kpi.active_members || 0);
                    animateValue($('#kpiNewUsers'), 0, kpi.new_members || 0);
                    animateValue($('#kpiInactiveUsers'), 0, kpi.inactive_members || 0);
                    animateValue($('#kpiTotalUsers'), 0, kpi.total_members || 0);
                    
                    // Animate rings
                    const total = kpi.total_members || 1;
                    const activePct = total > 0 ? ((kpi.active_members || 0) / total) * 100 : 0;
                    const inactivePct = total > 0 ? ((kpi.inactive_members || 0) / total) * 100 : 0;
                    setTimeout(() => {
                        animateRing($('#activeUsersRing'), activePct);
                        $('#activeRingVal').textContent = fmtNum(kpi.active_members || 0);
                        animateRing($('#inactiveUsersRing'), inactivePct);
                        $('#inactiveRingVal').textContent = fmtNum(kpi.inactive_members || 0);
                    }, 100);
                    
                    // Animate bars
                    const newPct = total > 0 ? ((kpi.new_members || 0) / total) * 100 : 0;
                    const totalPct = 100; // total is 100% of itself
                    setTimeout(() => {
                        animateBar($('#newUsersBar'), newPct);
                        animateBar($('#totalUsersBar'), totalPct);
                    }, 100);
                    
                    // Charts
                    buildWaveChart(kpi.total_budget || 0, kpi.total_expenses || 0);
                    buildExpenseTrend(kpi.expense_months || [], kpi.expense_trend || []);
                    buildCategoryBars(kpi.categories || []);
                    
                    // Fetch EVB data
                    const evbRes = await fetch('/api/dashboard/expenses_vs_budget', { credentials: 'same-origin' });
                    const evb = await evbRes.json();
                    window.__lastEvb = evb;
                    
                    if (!evb.error) {
                        // Update EVB summary
                        $('#evbTotalBudget').textContent = fmt(evb.total_budget || 0);
                        $('#evbTotalExpenses').textContent = fmt(
                            evb.categories.reduce((sum, c) => sum + c.total, 0)
                        );
                        $('#evbRemaining').textContent = fmt(
                            (evb.total_budget || 0) - evb.categories.reduce((sum, c) => sum + c.total, 0)
                        );
                        
                        buildEvbChart(evb);
                        buildEvbTable(evb);
                    }
                    
                    setLiveStatus('ok');
                } catch (e) {
                    console.error('Dashboard refresh error:', e);
                    setLiveStatus('error');
                } finally {
                    isRefreshing = false;
                    if (btn) btn.disabled = false;
                }
            }
            
            // Public refresh
            window.refreshDashboard = fetchDashboard;
            
            // Print
            window.printDashboard = function() {
                window.print();
            };
            
            // Settings
            window.openGeneralSettings = function() {
                window.location.href = '/dashboard?tab=settings';
            };

            // Re-render theme-driven visuals when the active theme changes
            function rethemeDashboard() {
                const dashEl = document.querySelector('.d3-page');
                const comp = dashEl ? getComputedStyle(dashEl) : null;

                // Keep Chart.js defaults in sync with the active theme
                if (window.Chart && comp) {
                    const t = comp.getPropertyValue('--dash-text').trim();
                    const b = comp.getPropertyValue('--dash-border').trim();
                    if (t) Chart.defaults.color = t;
                    if (b) Chart.defaults.borderColor = b;
                }

                // Rebuild charts & SVG so palettes re-read the new theme vars
                if (window.__lastKpi) {
                    buildWaveChart(window.__lastKpi.total_budget || 0, window.__lastKpi.total_expenses || 0);
                    buildExpenseTrend(window.__lastKpi.expense_months || [], window.__lastKpi.expense_trend || []);
                    buildCategoryBars(window.__lastKpi.categories || []);
                }
                if (window.__lastEvb && !window.__lastEvb.error) {
                    buildEvbChart(window.__lastEvb);
                    buildEvbTable(window.__lastEvb);
                }
            }

            // Theme change hook: MutationObserver on data-theme + storage event
            (function installThemeWatcher() {
                const html = document.documentElement;
                const observer = new MutationObserver(() => rethemeDashboard());
                observer.observe(html, { attributes: true, attributeFilter: ['data-theme', 'class'] });
                window.addEventListener('storage', rethemeDashboard);
            })();

            // Auto-refresh
            function startAutoRefresh() {
                if (refreshInterval) clearInterval(refreshInterval);
                refreshInterval = setInterval(fetchDashboard, REFRESH_MS);
            }
            function stopAutoRefresh() {
                if (refreshInterval) clearInterval(refreshInterval);
                refreshInterval = null;
            }
            
            // Pause when hidden
            document.addEventListener('visibilitychange', () => {
                if (document.hidden) stopAutoRefresh();
                else startAutoRefresh();
            });
            
            // Initial load
            fetchDashboard();
            startAutoRefresh();
            
            // Cleanup on unload
            window.addEventListener('beforeunload', () => {
                stopAutoRefresh();
                if (charts.budgetWave) charts.budgetWave.destroy();
                if (charts.evb) charts.evb.destroy();
            });
        })();
        </script>
        '''
        
    elif tab == 'employees':
        table_rows = ""
        if len(employees) == 0:
            table_rows = '<tr><td colspan="8" style="text-align: center; color: #64748b; padding: 20px;">No members available.</td></tr>'
        else:
            for emp in employees:
                created_dt = esc(emp['created_date'] if 'created_date' in emp.keys() and emp['created_date'] else '2026-11-10')
                e_name = esc(emp['name'])
                e_phone = esc(emp['phone'])
                e_desig = esc(emp['designation'])
                e_oper = esc(emp['operator'])
                e_name_js = js_attr(emp['name'])
                _m_edit = ('<a href="#" onclick="openEditModal(' + str(emp['id']) + ', ' + e_name_js + ', ' + str(emp['balance']) + '); return false;">✏️ Edit</a>') if perm('members', 'edit') else ''
                _m_del = ('<a href="#" onclick="confirmDelete(' + str(emp['id']) + ', ' + e_name_js + '); return false;" class="delete-item">🗑️ Delete</a>') if perm('members', 'delete') else ''
                checkbox_cell = f'<td style="width: 30px; text-align: center;"><input type="checkbox" name="emp_ids" value="{emp["id"]}" class="member-checkbox" onchange="checkSelectedCount(\'member-checkbox\', \'bulkDeleteMemberBtn\')"></td>' if perm('members', 'delete') else '<td></td>'
                
                table_rows += f'''
                    <tr>
                        {checkbox_cell}
                        <td><b>{e_name}</b></td>
                        <td>{e_phone}</td>
                        <td>{e_desig}</td>
                        <td>{e_oper}</td>
                        <td style="color: var(--dash-chart-1, #10b981); font-weight: bold;">৳{emp['balance']}</td>
                        <td>{created_dt}</td>
                        <td style="text-align: right;">
                            <div class="dropdown" id="dropdown-{emp['id']}">
                                <button type="button" onclick="toggleRowDropdown({emp['id']}, event)" class="dropbtn">⋮</button>
                                <div class="dropdown-content" id="dropdown-content-{emp['id']}">
                                    {_m_edit}
                                    <a href="/print_member/{emp['id']}" target="_blank">🖨️ Print</a>
                                    {_m_del}
                                </div>
                            </div>
                        </td>
                    </tr>
                '''
            
        add_form_section = ""
        if perm('members', 'add'):
            show_add = request.args.get('show_add') == '1'
            display_value = 'block' if show_add else 'none'
            add_form_section = """
            <div id="addMemberModal" style="display: """ + display_value + """; background: #ffffff; padding: 20px; border-radius: 8px; margin-bottom: 20px; border: 1px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.02);">
                <h4 style="margin-top: 0; color: #1e293b;">+ Add New Member</h4>
                <form id="addMemberForm" onsubmit="return handleAddMember(event)" style="display: grid; grid-template-columns: 1fr 1fr 1fr 1fr 1fr auto; gap: 10px; align-items: end;">
                    <div>
                        <label style="font-size: 12px; color: #64748b;">Name</label>
                        <input type="text" name="name" id="nameInput" placeholder="Full Name">
                    </div>
                    <div>
                        <label style="font-size: 12px; color: #64748b;">Phone</label>
                        <input type="text" name="phone" id="phoneInput" placeholder="017xxxxxxxx" maxlength="11">
                    </div>
                    <div>
                        <label style="font-size: 12px; color: #64748b;">Designation</label>
                        <input type="text" name="designation" id="desigInput" placeholder="Designation">
                    </div>
                    <div>
                        <label style="font-size: 12px; color: #64748b;">Operator</label>
                        <select name="operator" id="operatorSelect">
                            <option value="GP">GP</option>
                            <option value="Robi">Robi</option>
                            <option value="Banglalink">Banglalink</option>
                            <option value="Airtel">Airtel</option>
                            <option value="Teletalk">Teletalk</option>
                        </select>
                    </div>
                    <div>
                        <label style="font-size: 12px; color: #64748b;">Balance (৳)</label>
                        <input type="number" name="balance" id="balanceInput" placeholder="0" value="0">
                    </div>
                    <div>
                        <button type="submit">Save Member</button>
                    </div>
                </form>
            </div>
            
            <script>
                // Clear invalid highlight on input
                ['nameInput','phoneInput','desigInput','balanceInput'].forEach(id => {
                    const el = document.getElementById(id);
                    if (el) el.addEventListener('input', function() {
                        this.classList.remove('invalid-field');
                    });
                });

                function validateForm() {
                    // Only name, phone, designation are required. Balance (0 is valid) is optional.
                    const required = ['nameInput', 'phoneInput', 'desigInput'];
                    let hasEmpty = false;
                    
                    required.forEach(id => {
                        const input = document.getElementById(id);
                        if (!input.value.trim()) {
                            input.classList.add('invalid-field');
                            hasEmpty = true;
                        } else {
                            input.classList.remove('invalid-field');
                        }
                    });

                    if (hasEmpty) {
                        Swal.fire({
                            icon: 'error',
                            title: 'Required Fields Empty',
                            text: 'Please fill in all the highlighted fields to save the member!',
                            confirmButtonColor: '#dc2626'
                        }).then(function() {
                            """ + _swal_cleanup() + """
                        });
                        return false;
                    }

                    const phone = document.getElementById('phoneInput').value.trim();
                    const operator = document.getElementById('operatorSelect').value;
                    const phoneRegex = /^01[0-9]{9}$/;

                    if (!phoneRegex.test(phone)) {
                        document.getElementById('phoneInput').classList.add('invalid-field');
                        Swal.fire({
                            icon: 'error',
                            title: 'Invalid Phone Number',
                            text: 'Please enter a valid 11-digit Bangladeshi mobile number starting with 01.',
                            confirmButtonColor: '#2563EB'
                        }).then(function() {
                            """ + _swal_cleanup() + """
                        });
                        return false;
                    }
                    
                    const prefix = phone.substring(0, 3);
                    let valid = false;
                    let msg = '';

                    if (operator === 'GP') {
                        if (prefix === '017' || prefix === '013') valid = true;
                        else msg = 'GP number must start with 017 or 013!';
                    } else if (operator === 'Robi') {
                        if (prefix === '018') valid = true;
                        else msg = 'Robi number must start with 018!';
                    } else if (operator === 'Banglalink') {
                        if (prefix === '019' || prefix === '014') valid = true;
                        else msg = 'Banglalink number must start with 019 or 014!';
                    } else if (operator === 'Airtel') {
                        if (prefix === '016') valid = true;
                        else msg = 'Airtel number must start with 016!';
                    } else if (operator === 'Teletalk') {
                        if (prefix === '015') valid = true;
                        else msg = 'Teletalk number must start with 015!';
                    }

                    if (!valid) {
                        document.getElementById('phoneInput').classList.add('invalid-field');
                        Swal.fire({
                            icon: 'warning',
                            title: 'Operator Mismatch',
                            text: msg + ' You selected ' + operator + '.',
                            confirmButtonColor: '#2563EB'
                        }).then(function() {
                            """ + _swal_cleanup() + """
                        });
                        return false;
                    }

                    return true;
                }

                async function handleAddMember(event) {
                    event.preventDefault();
                    
                    if (!validateForm()) return false;

                    const form = document.getElementById('addMemberForm');
                    const formData = new FormData(form);
                    const btn = form.querySelector('button[type="submit"]');
                    const originalBtnText = btn ? btn.textContent : 'Save Member';
                    
                    if (btn) {
                        btn.disabled = true;
                        btn.textContent = 'Saving...';
                    }

                    try {
                        const res = await fetch('/add_employee', {
                            method: 'POST',
                            body: formData,
                            headers: { 'X-Requested-With': 'fetch' },
                            credentials: 'same-origin'
                        });
                        
                        const data = await res.json();
                        
                        if (!data.ok) {
                            Swal.fire({
                                icon: 'error',
                                title: 'Action Failed!',
                                text: data.error || 'Failed to add member.',
                                confirmButtonColor: '#dc2626'
                            }).then(function() {
                                """ + _swal_cleanup() + """
                            });
                            return false;
                        }

                        // Success: insert row into members table
                        const tbody = document.getElementById('membersTableBody');
                        if (tbody) {
                            // Remove "No members available" placeholder row if present
                            const placeholder = tbody.querySelector('tr[colspan]');
                            if (placeholder) placeholder.remove();
                            const row = document.createElement('tr');
                            row.innerHTML = data.row_html || '';
                            tbody.appendChild(row);
                            
                            // Update member count in panel header
                            const hdrs = Array.from(document.querySelectorAll('h3')).filter(h => h.textContent && h.textContent.startsWith('👥 All Members List'));
                            if (hdrs[0]) {
                                const match = hdrs[0].textContent.match(/\\((\\d+)\\)/);
                                if (match) {
                                    hdrs[0].textContent = '👥 All Members List (' + (parseInt(match[1]) + 1) + ')';
                                } else {
                                    hdrs[0].textContent = '👥 All Members List (1)';
                                }
                            }
                        }

                        // Refresh KPIs (cards, rings, bars, charts)
                        if (typeof window.refreshDashboard === 'function') {
                            window.refreshDashboard();
                        }

                        // Reset form
                        form.reset();
                        document.getElementById('balanceInput').value = '0';

                        // Close modal (hide div + clear URL param)
                        const modal = document.getElementById('addMemberModal');
                        if (modal) modal.style.display = 'none';
                        const url = new URL(window.location);
                        url.searchParams.delete('show_add');
                        window.history.replaceState({}, '', url);

                        // Show success toast
                        Swal.fire({
                            icon: 'success',
                            title: 'Member Added',
                            text: data.message || 'New member added successfully!',
                            timer: 2000,
                            showConfirmButton: false,
                            toast: true,
                            position: 'top-end'
                        });

                    } catch (e) {
                        console.error('Add member error:', e);
                        Swal.fire({
                            icon: 'error',
                            title: 'Action Failed!',
                            text: 'Network error or server unavailable.',
                            confirmButtonColor: '#dc2626'
                        }).then(function() {
                            """ + _swal_cleanup() + """
                        });
                    } finally {
                        if (btn) {
                            btn.disabled = false;
                            btn.textContent = originalBtnText;
                        }
                    }
                }

                // Helper for permissions in inline script
                function perm(module, action) {
                    // Server-rendered row HTML already respects permissions; this client-side perm() is a fallback.
                    return window.__perms && window.__perms[module] && window.__perms[module][action];
                }
            </script>
            """

        bulk_delete_btn = f'''<button type="button" id="bulkDeleteMemberBtn" onclick="submitBulkDelete('bulkDeleteMemberForm', 'member', 'member-checkbox')" class="btn-danger" style="display: none; padding: 7px 14px; font-weight: bold; margin-right: 8px;">🗑️ Delete Selected</button>''' if perm('members', 'delete') else ""
        add_button_html = f'''<a href="/dashboard?tab=employees&show_add=1" style="background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 14px; font-weight: bold; display: inline-flex; align-items: center; gap: 6px;">+ Add Member</a>''' if perm('members', 'add') else ""

        filter_button_html = '''
        <div style="position: relative; display: inline-block;">
            <button type="button" id="filterBtn" onclick="toggleFilterCalendar(event)" style="background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; border: none; font-size: 14px; font-weight: bold; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;">
                🔍 Filter
            </button>
            <div id="filterCalendarBox" class="filter-dropdown-box">
                <h4 style="margin-top: 0; font-size: 14px; color: #1e293b; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px;">Filter by Date Range</h4>
                <form method="GET" action="/dashboard" style="display: flex; flex-direction: column; gap: 10px;">
                    <input type="hidden" name="tab" value="employees">
                    <div>
                        <label style="font-size: 11px; color: #64748b; display: block;">From Date</label>
                        <input type="date" name="from_date" value="''' + from_date + '''" style="margin-top: 0; padding: 6px;">
                    </div>
                    <div>
                        <label style="font-size: 11px; color: #64748b; display: block;">To Date</label>
                        <input type="date" name="to_date" value="''' + to_date + '''" style="margin-top: 0; padding: 6px;">
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-top: 5px;">
                        <button type="submit" style="padding: 6px 12px; font-size: 13px;">Apply Filter</button>
                        <a href="/dashboard?tab=employees" style="font-size: 13px; color: #64748b; text-decoration: none; align-self: center;">Reset</a>
                    </div>
                </form>
            </div>
        </div>
        '''

        popup_js = ""
        if show_no_data_popup:
            popup_js = f"""
            <script>
                document.addEventListener('DOMContentLoaded', function() {{
                    Swal.fire({{
                        icon: 'warning',
                        title: 'No Data Found',
                        text: 'No member record found between {esc(from_date)} and {esc(to_date)}!',
                        confirmButtonColor: '#2563EB'
                    }});
                }});
            </script>
            """

        edit_modal_html = """
        <div id="editBalanceModal" style="display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 2000; justify-content: center; align-items: center;">
            <div style="background: white; padding: 30px; border-radius: 10px; width: 100%; max-width: 400px; box-shadow: 0 10px 25px rgba(0,0,0,0.2);">
                <h3 style="margin-top: 0; color: #1e293b;">Edit Balance for <span id="editEmpName" style="color: #2563EB;"></span></h3>
                <form action="/update_balance" method="POST">
                    <input type="hidden" name="emp_id" id="editEmpId">
                    <div style="margin-bottom: 20px;">
                        <label style="font-size: 13px; color: #64748b; font-weight: bold;">New Balance Amount (৳)</label>
                        <input type="number" name="new_balance" id="editEmpBalance" required style="margin-top: 8px;">
                    </div>
                    <div style="display: flex; justify-content: flex-end; gap: 10px;">
                        <button type="button" onclick="closeEditModal()" style="background: #64748b;">Cancel</button>
                        <button type="submit" style="background: #10b981;">Save Changes</button>
                    </div>
                </form>
            </div>
        </div>
        <script>
            function openEditModal(id, name, balance) {
                document.getElementById('editEmpId').value = id;
                document.getElementById('editEmpName').innerText = name;
                document.getElementById('editEmpBalance').value = balance;
                document.getElementById('editBalanceModal').style.display = 'flex';
            }
            function closeEditModal() {
                document.getElementById('editBalanceModal').style.display = 'none';
            }
        </script>
        """

        master_chk = f'<input type="checkbox" id="selectAllMember" onclick="toggleSelectAll(this, \'member-checkbox\', \'bulkDeleteMemberBtn\')">' if perm('members', 'delete') else ''

        # These two boxes are visible to HR only (Admin / Member do not see them)
        _hr_cards_m = ''
        if is_hr():
            _hr_cards_m = (
                '<div class="metric-card"><div class="metric-icon" style="background: var(--dash-chart-3, #fee2e2); color: var(--dash-chart-3, #dc2626);">💰</div>'
                '<div class="metric-info"><h3>Total Cost Balance</h3><div class="val" style="color: var(--dash-chart-3, #dc2626);">৳' + str(total_balance) + '</div></div></div>'
                '<div class="metric-card"><div class="metric-icon" style="background: var(--dash-chart-2, #fef3c7); color: var(--dash-chart-2, #d97706);">⚠️</div>'
                '<div class="metric-info"><h3>Need Balance</h3><div class="val" style="color: var(--dash-chart-2, #d97706);">৳0</div></div></div>')
        metrics_cards_html = f'''
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-icon" style="background: var(--dash-chart-0, #eff6ff); color: var(--dash-chart-0, #2563EB);">👥</div>
                <div class="metric-info">
                    <h3>Total Members</h3>
                    <div class="val">{total_employees}</div>
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-icon" style="background: var(--dash-chart-1, #dcfce7); color: var(--dash-chart-1, #10b981);">✅</div>
                <div class="metric-info">
                    <h3>Active Members</h3>
                    <div class="val">{total_employees}</div>
                </div>
            </div>
            {_hr_cards_m}
        </div>
        '''

        content_area = '''
        ''' + metrics_cards_html + '''

        ''' + add_form_section + '''

        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px;">
                <h3 style="margin: 0;">👥 All Members List (''' + str(len(employees)) + ''')</h3>
                <div>''' + bulk_delete_btn + '''</div>
            </div>
            <form id="bulkDeleteMemberForm" action="/bulk_delete_members" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;">''' + master_chk + '''</th>
                            <th>Name</th>
                            <th>Phone</th>
                            <th>Designation</th>
                            <th>Operator</th>
                            <th>Balance</th>
                            <th>Date Added</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody id="membersTableBody">
                        ''' + table_rows + '''
                    </tbody>
                </table>
            </form>
        </div>
        ''' + edit_modal_html + popup_js
        
    elif tab == 'requisitions':
        req_rows = ""
        if len(requisitions) == 0:
            req_rows = '<tr><td colspan="7" style="text-align: center; color: #64748b;">No requisitions submitted yet.</td></tr>'
        else:
            for req in requisitions:
                if req['status'] == "Pending":
                    status_badge = '<span class="badge badge-pending">Pending</span>'
                elif req['status'] == "Approved":
                    status_badge = '<span class="badge badge-approved">Approved</span>'
                else:
                    status_badge = '<span class="badge badge-rejected">Rejected</span>'
                
                req_remark = req['remark'] if 'remark' in req.keys() else None
                if req['status'] == "Rejected" and req_remark:
                    status_badge += f'<div style="font-size: 11px; color: #dc2626; margin-top: 4px; max-width: 220px;">Remark: {esc(req_remark)}</div>'

                approve_links = ""
                if perm('requisitions', 'approve') and req['status'] == "Pending":
                    approve_links = f'''
                        <a href="/update_requisition/{req['id']}/Approved" style="color: var(--dash-chart-1, #10b981); font-weight: bold; text-decoration: none;">Approve</a>
                        <a href="#" onclick="rejectRequisition({req['id']}); return false;" style="color: var(--dash-chart-3, #dc2626); font-weight: bold; text-decoration: none;">Reject</a>
                    '''

                r_type_js = js_attr(req['type'])
                r_details_js = js_attr(req['details'])
                _r_edit = ('<a href="#" onclick="openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + '); return false;">✏️ Edit</a>') if perm('requisitions', 'edit') else ''
                _r_del = ('<a href="#" onclick="confirmDeleteReq(' + str(req['id']) + '); return false;" class="delete-item">🗑️ Delete</a>') if perm('requisitions', 'delete') else ''

                action_dropdown = f'''
                    <div class="dropdown" id="dropdown-{req['id']}">
                        <button type="button" onclick="toggleRowDropdown({req['id']}, event)" class="dropbtn">⋮</button>
                        <div class="dropdown-content" id="dropdown-content-{req['id']}">
                            {_r_edit}
                            <a href="/print_requisition/{req['id']}" target="_blank">🖨️ Print</a>
                            {_r_del}
                        </div>
                    </div>
                '''
                
                chk_cell = f'<td style="width: 30px; text-align: center;"><input type="checkbox" name="req_ids" value="{req["id"]}" class="req-checkbox" onchange="checkSelectedCount(\'req-checkbox\', \'bulkDeleteReqBtn\')"></td>' if perm('requisitions', 'delete') else '<td></td>'

                req_rows += f'''
                    <tr>
                        {chk_cell}
                        <td>#{req['id']}</td>
                        <td><b>{esc(req['emp_name'])}</b></td>
                        <td>{esc(req['type'])}</td>
                        <td>{esc(req['details'])}</td>
                        <td>{status_badge}</td>
                        <td>
                            <div style="display: flex; align-items: center; justify-content: flex-end; gap: 10px;">
                                {approve_links}
                                {action_dropdown}
                            </div>
                        </td>
                    </tr>
                '''
            
        req_bulk_btn = f'''<button type="button" id="bulkDeleteReqBtn" onclick="submitBulkDelete('bulkDeleteReqForm', 'requisition', 'req-checkbox')" class="btn-danger" style="display: none; padding: 7px 14px; font-weight: bold;">🗑️ Delete Selected</button>''' if perm('requisitions', 'delete') else ""
        master_req_chk = f'<input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, \'req-checkbox\', \'bulkDeleteReqBtn\')">' if perm('requisitions', 'delete') else ''

        req_filter_button_html = '''
        <div style="position: relative; display: inline-block;">
            <button type="button" id="filterBtn" onclick="toggleFilterCalendar(event)" style="background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; border: none; font-size: 14px; font-weight: bold; cursor: pointer; display: inline-flex; align-items: center; gap: 6px;">
                🔍 Filter
            </button>
            <div id="filterCalendarBox" class="filter-dropdown-box">
                <h4 style="margin-top: 0; font-size: 14px; color: #1e293b; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px;">Filter by Date Range</h4>
                <form method="GET" action="/dashboard" style="display: flex; flex-direction: column; gap: 10px;">
                    <input type="hidden" name="tab" value="requisitions">
                    <div>
                        <label style="font-size: 11px; color: #64748b; display: block;">From Date</label>
                        <input type="date" name="from_date" value="''' + from_date + '''" style="margin-top: 0; padding: 6px;">
                    </div>
                    <div>
                        <label style="font-size: 11px; color: #64748b; display: block;">To Date</label>
                        <input type="date" name="to_date" value="''' + to_date + '''" style="margin-top: 0; padding: 6px;">
                    </div>
                    <div style="display: flex; justify-content: space-between; margin-top: 5px;">
                        <button type="submit" style="padding: 6px 12px; font-size: 13px;">Apply Filter</button>
                        <a href="/dashboard?tab=requisitions" style="font-size: 13px; color: #64748b; text-decoration: none; align-self: center;">Reset</a>
                    </div>
                </form>
            </div>
        </div>
        '''

        # Popup for "no data" in requisitions filter (was missing in the original)
        req_popup_js = ""
        if show_no_data_popup:
            req_popup_js = f"""
            <script>
                document.addEventListener('DOMContentLoaded', function() {{
                    Swal.fire({{
                        icon: 'warning',
                        title: 'No Data Found',
                        text: 'No requisition record found between {esc(from_date)} and {esc(to_date)}!',
                        confirmButtonColor: '#2563EB'
                    }});
                }});
            </script>
            """

        show_add_req = request.args.get('show_add_req') == '1'
        add_req_modal_html = f'''
        <div id="addReqModal" style="display: {'flex' if show_add_req else 'none'}; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 2000; justify-content: center; align-items: center;">
            <div style="background: white; padding: 30px; border-radius: 10px; width: 100%; max-width: 450px; box-shadow: 0 10px 25px rgba(0,0,0,0.2);">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 15px;">
                    <h3 style="margin: 0; color: #1e293b;">Submit New Requisition</h3>
                    <a href="/dashboard?tab=requisitions" style="font-size: 18px; color: #64748b; text-decoration: none; font-weight: bold;">&times;</a>
                </div>
                <form action="/add_requisition" method="POST" style="display: flex; flex-direction: column; gap: 15px;">
                    <div>
                        <label style="font-size: 13px; color: #64748b; font-weight: bold;">Request Type</label>
                        <select name="req_type" required>
                            <option value="Phone Bill Increase">Phone Bill Increase</option>
                            <option value="Accessories">Accessories (Headphone/Charger)</option>
                            <option value="Others">Others</option>
                        </select>
                    </div>
                    <div>
                        <label style="font-size: 13px; color: #64748b; font-weight: bold;">Details Description</label>
                        <input type="text" name="details" placeholder="Describe your request..." required style="margin-top: 5px;">
                    </div>
                    <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 10px;">
                        <a href="/dashboard?tab=requisitions" style="background: #64748b; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 14px;">Cancel</a>
                        <button type="submit" style="background: #2563EB;">Submit Request</button>
                    </div>
                </form>
            </div>
        </div>
        '''

        edit_req_modal_html = """
        <div id="editReqModal" style="display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); z-index: 2000; justify-content: center; align-items: center;">
            <div style="background: white; padding: 30px; border-radius: 10px; width: 100%; max-width: 450px; box-shadow: 0 10px 25px rgba(0,0,0,0.2);">
                <h3 style="margin-top: 0; color: #1e293b;">Edit Requisition #<span id="editReqIdTitle"></span></h3>
                <form action="/update_requisition_details" method="POST" style="display: flex; flex-direction: column; gap: 15px;">
                    <input type="hidden" name="req_id" id="editReqId">
                    <div>
                        <label style="font-size: 13px; color: #64748b; font-weight: bold;">Request Type</label>
                        <select name="req_type" id="editReqType" required>
                            <option value="Phone Bill Increase">Phone Bill Increase</option>
                            <option value="Accessories">Accessories (Headphone/Charger)</option>
                            <option value="Others">Others</option>
                        </select>
                    </div>
                    <div>
                        <label style="font-size: 13px; color: #64748b; font-weight: bold;">Details Description</label>
                        <input type="text" name="details" id="editReqDetails" required style="margin-top: 5px;">
                    </div>
                    <div style="display: flex; justify-content: flex-end; gap: 10px; margin-top: 10px;">
                        <button type="button" onclick="closeEditReqModal()" style="background: #64748b;">Cancel</button>
                        <button type="submit" style="background: #10b981;">Save Changes</button>
                    </div>
                </form>
            </div>
        </div>
        <script>
            function openEditReqModal(id, type, details) {
                document.getElementById('editReqId').value = id;
                document.getElementById('editReqIdTitle').innerText = id;
                document.getElementById('editReqType').value = type;
                document.getElementById('editReqDetails').value = details;
                document.getElementById('editReqModal').style.display = 'flex';
            }
            function closeEditReqModal() {
                document.getElementById('editReqModal').style.display = 'none';
            }

            function rejectRequisition(id) {
                Swal.fire({
                    title: 'Reject Requisition #' + id,
                    input: 'textarea',
                    inputLabel: 'Remark / Reason for rejection',
                    inputPlaceholder: 'Write your remark here...',
                    inputAttributes: { 'aria-label': 'Remark' },
                    showCancelButton: true,
                    confirmButtonText: 'Submit',
                    confirmButtonColor: '#dc2626',
                    cancelButtonColor: '#64748b',
                    cancelButtonText: 'Cancel',
                    inputValidator: (value) => {
                        if (!value || !value.trim()) {
                            return 'Remark is required to reject a requisition!';
                        }
                    }
                }).then((result) => {
                    if (result.isConfirmed) {
                        const form = document.createElement('form');
                        form.method = 'POST';
                        form.action = '/reject_requisition';

                        const idInput = document.createElement('input');
                        idInput.type = 'hidden';
                        idInput.name = 'req_id';
                        idInput.value = id;
                        form.appendChild(idInput);

                        const remarkInput = document.createElement('input');
                        remarkInput.type = 'hidden';
                        remarkInput.name = 'remark';
                        remarkInput.value = result.value.trim();
                        form.appendChild(remarkInput);

                        document.body.appendChild(form);
                        form.submit();
                    }
                });
            }
        </script>
        """

        add_req_btn_html = '''<a href="/dashboard?tab=requisitions&show_add_req=1" style="background: #2563EB; color: white; padding: 8px 16px; border-radius: 6px; text-decoration: none; font-size: 14px; font-weight: bold; display: inline-flex; align-items: center; gap: 6px;">+ Add New Requisition</a>'''

        # Office Requisition: "Total Cost Balance" + "Total Balance" (= money available in the fund). HR only.
        _hr_cards_r = ''
        if is_hr():
            _fc = sqlite3.connect(DB_NAME)
            _fund_bal = fund_balance(_fc)
            _fc.close()
            _fund_col = 'var(--dash-chart-1, #10b981)' if _fund_bal >= 0 else 'var(--dash-chart-3, #dc2626)'
            _tb_link = perm('fund', 'view')
            _hr_cards_r = (
                '<div class="metric-card"><div class="metric-icon" style="background: var(--dash-chart-3, #fee2e2); color: var(--dash-chart-3, #dc2626);">💰</div>'
                '<div class="metric-info"><h3>Total Cost Balance</h3><div class="val" style="color: var(--dash-chart-3, #dc2626);">৳' + str(total_balance) + '</div></div></div>'
                + ('<a class="metric-card" href="/dashboard?tab=settings&section=fund" title="Open Fund Management">' if _tb_link else '<div class="metric-card">')
                + '<div class="metric-icon" style="background: var(--dash-chart-1, #dcfce7); color: var(--dash-chart-1, #10b981);">🏦</div>'
                '<div class="metric-info"><h3>Total Balance</h3><div class="val" style="color: ' + _fund_col + ';">৳' + str(_fund_bal) + '</div></div>'
                + ('</a>' if _tb_link else '</div>'))
        req_metrics_cards_html = f'''
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-icon" style="background: var(--dash-chart-4, #eff6ff); color: var(--dash-chart-4, #2563EB);">📋</div>
                <div class="metric-info">
                    <h3>Total Requisitions</h3>
                    <div class="val">{total_requisitions}</div>
                </div>
            </div>
            <div class="metric-card">
                <div class="metric-icon" style="background: var(--dash-chart-1, #dcfce7); color: var(--dash-chart-1, #10b981);">✅</div>
                <div class="metric-info">
                    <h3>Active Requisitions</h3>
                    <div class="val">{approved_requisitions}</div>
                </div>
            </div>
            {_hr_cards_r}
        </div>
        '''

        content_area = '''
        ''' + req_metrics_cards_html + '''

        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <table>
                    <thead>
                        <tr>
                            <th style="width: 30px; text-align: center;">''' + master_req_chk + '''</th>
                            <th>ID</th>
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
            </form>
        </div>
        ''' + add_req_modal_html + edit_req_modal_html + req_popup_js
        
    elif tab == 'users':
        if not perm('users', 'view'):
            content_area = '<h2>Access denied</h2><p>You do not have permission to manage user accounts.</p>'
        else:
            user_conn = sqlite3.connect(DB_NAME)
            user_conn.row_factory = sqlite3.Row
            user_rows = user_conn.execute(
                "SELECT id,full_name,user_id,email,role,status,created_at FROM app_users ORDER BY id DESC"
            ).fetchall()
            user_conn.close()
            rows_html = ''
            for u in user_rows:
                status = u['status']
                status_style = 'background:#dcfce7;color:#15803d' if status == 'Active' else ('background:#fef3c7;color:#92400e' if status == 'Pending' else 'background:#fee2e2;color:#b91c1c')
                rows_html += f'''<tr>
                  <td><b>{esc(u["full_name"])}</b></td><td>{esc(u["user_id"])}</td>
                  <td>{esc(u["email"] or "-")}</td><td>{esc('Super Admin' if ADMIN_IDENTIFIER.lower() in ((u["email"] or '').lower(), (u["user_id"] or '').lower()) else u["role"])}</td>
                  <td><span style="display:inline-block;padding:4px 9px;border-radius:20px;{status_style};font-size:11px;font-weight:700">{esc(status)}</span></td>
                  <td>{esc(u["created_at"])}</td>
                  <td><div class="user-row-menu">
                    <button type="button" class="user-dots" onclick="toggleUserMenu({u['id']})" aria-label="User options">⋮</button>
                    <div class="user-menu" id="userMenu{u['id']}">
                      {('<button type="button" onclick="openEditUser(' + str(u['id']) + ', this)" data-name="' + esc(u["full_name"]) + '" data-uid="' + esc(u["user_id"]) + '" data-email="' + esc(u["email"] or "") + '" data-role="' + esc(u["role"]) + '">✎ Edit Profile</button>') if perm('users', 'edit') and (is_full() or u["role"] == 'Member') else ''}
                      {('<form method="POST" action="/approve_user/' + str(u['id']) + '"><button type="submit">✓ Approve</button></form><form method="POST" action="/reject_user/' + str(u['id']) + '" onsubmit="return confirm(&quot;Reject this account?&quot;)"><button type="submit" class="reject-user-action">✕ Reject</button></form>') if perm('users', 'approve') and status == 'Pending' else ''}
                      {('<form method="POST" action="/delete_user/' + str(u['id']) + '" onsubmit="return confirm(&quot;Delete this user permanently? This cannot be undone.&quot;)"><button type="submit" class="reject-user-action">🗑️ Delete</button></form>') if perm('users', 'delete') and (is_owner() or u["role"] == 'Member') and ('U%d' % u['id']) != session.get('actor_key') and (u["user_id"] or '').lower() != (session.get('user_id') or '').lower() and ADMIN_IDENTIFIER.lower() not in ((u["email"] or '').lower(), (u["user_id"] or '').lower()) else ''}
                    </div>
                  </div></td></tr>'''
            if not rows_html:
                rows_html = '<tr><td colspan="7" style="text-align:center;padding:24px;color:#64748b">No user accounts created yet.</td></tr>'
            role_options = '<option value="Member">Member</option>' if not is_full() else '<option value="Member">Member</option><option value="HR">HR</option><option value="Admin">Admin</option>'
            content_area = f'''<style>
            .users-toolbar{{background:#2563eb;padding:12px 20px;border-radius:8px;display:flex;justify-content:flex-end;margin-bottom:22px}}
            .add-user-btn{{background:#fff;color:#2563eb;border:0;border-radius:6px;padding:10px 17px;font-size:14px;font-weight:700;cursor:pointer}}
            .users-card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:22px}}
            .users-table{{width:100%;border-collapse:collapse;font-size:13px}}
            .users-table th,.users-table td{{padding:12px 11px;border-bottom:1px solid #e2e8f0;text-align:left;white-space:nowrap}}
            .users-table th{{background:#f8fafc;color:#334155}}
            .user-modal-backdrop{{display:none;position:fixed;inset:0;background:rgba(15,23,42,.58);z-index:3000;align-items:flex-start;justify-content:center;padding:7vh 16px 24px;overflow-y:auto}}
            .user-modal-backdrop.show{{display:flex}}
            .user-modal{{background:#fff;width:100%;max-width:560px;border-radius:13px;box-shadow:0 22px 60px rgba(15,23,42,.28);overflow:hidden}}
            .user-modal-head{{display:flex;justify-content:space-between;align-items:center;padding:19px 22px;border-bottom:1px solid #e2e8f0}}
            .user-modal-head h3{{margin:0;color:#1e293b;font-size:18px}}
            .user-modal-close{{background:transparent;color:#64748b;font-size:25px;border:0;cursor:pointer}}
            .user-modal-body{{padding:22px}}
            .users-grid{{display:grid;grid-template-columns:1fr 1fr;gap:15px}}
            .users-grid label{{display:block;font-size:13px;font-weight:600;color:#334155;margin-bottom:6px}}
            .users-grid input,.users-grid select{{box-sizing:border-box;width:100%;padding:10px 11px;border:1px solid #cbd5e1;border-radius:7px;font-size:14px}}
            .user-form-actions{{display:flex;justify-content:flex-end;gap:10px;margin-top:22px}}
            .user-form-actions button{{padding:9px 15px;border:0;border-radius:6px;cursor:pointer;font-weight:600}}
            .user-cancel-btn{{background:#e2e8f0;color:#334155}}
            .user-row-menu{{position:relative;display:inline-block}}
            .user-dots{{border:0;background:transparent;border-radius:6px;font-size:23px;line-height:25px;cursor:pointer;padding:3px 10px;color:#475569}}
            .user-dots:hover{{background:#eff6ff}}
            .user-menu{{display:none;position:absolute;right:0;top:32px;min-width:155px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;box-shadow:0 8px 24px #0f172a22;z-index:20;padding:5px}}
            .user-menu.show{{display:block}}
            .user-menu button{{width:100%;text-align:left;padding:9px 10px;border:0;background:#fff;border-radius:5px;cursor:pointer;color:#334155;font-size:13px}}
            .user-menu button:hover{{background:#f1f5f9}}
            .user-menu .reject-user-action{{color:#b91c1c}}
            @media(max-width:700px){{.users-grid{{grid-template-columns:1fr}}.users-card{{padding:12px}}}}
            </style>
            <div class="users-card">
              <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:14px">
                <div><h2 style="margin:0;color:#1e293b;font-size:20px">👤 User Management</h2><p style="margin:4px 0 0;color:#64748b;font-size:13px">Accounts and approval status</p></div>
                <b style="font-size:12px;color:#64748b">{len(user_rows)} user(s)</b>
              </div>
              <div style="overflow-x:auto"><table class="users-table">
                <thead><tr><th>Name</th><th>User ID</th><th>Email</th><th>Role</th><th>Status</th><th>Created</th><th>Options</th></tr></thead>
                <tbody>{rows_html}</tbody>
              </table></div>
            </div>
            <div id="addUserModal" class="user-modal-backdrop" role="dialog" aria-modal="true">
              <div class="user-modal"><div class="user-modal-head"><h3>＋ Create New User</h3><button class="user-modal-close" type="button" onclick="closeUserModal()">×</button></div>
                <div class="user-modal-body"><form method="POST" action="/create_user">
                  <div class="users-grid">
                    <div><label>Full Name</label><input name="full_name" required maxlength="100"></div>
                    <div><label>User ID</label><input name="user_id" required minlength="3" maxlength="40" pattern="[A-Za-z0-9._-]+"></div>
                    <div><label>Email</label><input type="email" name="email" maxlength="120"></div>
                    <div><label>Password</label><input type="password" name="password" required minlength="8" autocomplete="new-password"></div>
                    <div><label>Role</label><select name="role" required>{role_options}</select></div>
                  </div>
                  <p style="font-size:12px;color:#92400e;margin:14px 0 0">New accounts remain Pending until HR approves them.</p>
                  <div class="user-form-actions"><button type="button" class="user-cancel-btn" onclick="closeUserModal()">Cancel</button><button type="submit">Create User</button></div>
                </form></div>
              </div>
            </div>
            <div id="editUserModal" class="user-modal-backdrop" role="dialog" aria-modal="true">
              <div class="user-modal"><div class="user-modal-head"><h3>✎ Edit User Profile</h3><button class="user-modal-close" type="button" onclick="closeEditUser()">×</button></div>
                <div class="user-modal-body"><form method="POST" action="/edit_user">
                  <input type="hidden" name="id" id="editUserId">
                  <div class="users-grid">
                    <div><label>Full Name</label><input name="full_name" id="editFullName" required maxlength="100"></div>
                    <div><label>User ID</label><input name="user_id" id="editLoginId" required minlength="3" maxlength="40" pattern="[A-Za-z0-9._-]+"></div>
                    <div><label>Email</label><input type="email" name="email" id="editEmail" maxlength="120"></div>
                    <div><label>New Password (optional)</label><input type="password" name="password" minlength="8" autocomplete="new-password" placeholder="Leave blank to keep current"></div>
                    <div><label>Role</label><select name="role" id="editRole">{role_options}</select></div>
                  </div>
                  <div class="user-form-actions"><button type="button" class="user-cancel-btn" onclick="closeEditUser()">Cancel</button><button type="submit">Save Changes</button></div>
                </form></div>
              </div>
            </div>
            <script>
            function openUserModal(){{document.getElementById('addUserModal').classList.add('show');document.body.style.overflow='hidden';}}
            function closeUserModal(){{document.getElementById('addUserModal').classList.remove('show');document.body.style.overflow='';}}
            function closeEditUser(){{document.getElementById('editUserModal').classList.remove('show');document.body.style.overflow='';}}
            function openEditUser(id,button){{
              document.getElementById('editUserId').value=id;
              document.getElementById('editFullName').value=button.dataset.name;
              document.getElementById('editLoginId').value=button.dataset.uid;
              document.getElementById('editEmail').value=button.dataset.email;
              document.getElementById('editRole').value=button.dataset.role;
              document.getElementById('editUserModal').classList.add('show');
              document.body.style.overflow='hidden';
              document.querySelectorAll('.user-menu').forEach(m=>m.classList.remove('show'));
            }}
            function toggleUserMenu(id){{
              const target=document.getElementById('userMenu'+id);
              document.querySelectorAll('.user-menu').forEach(m=>{{if(m!==target)m.classList.remove('show');}});
              target.classList.toggle('show');
            }}
            document.addEventListener('click',function(e){{
              if(!e.target.closest('.user-row-menu'))document.querySelectorAll('.user-menu').forEach(m=>m.classList.remove('show'));
              if(e.target.classList.contains('user-modal-backdrop')){{e.target.classList.remove('show');document.body.style.overflow='';}}
            }});
            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});
            </script>'''
    elif tab == 'recycle':
        if role != 'HR':
            content_area = '<div class="panel"><h3>Access denied</h3><p>Only HR can open the Recycle Bin.</p></div>'
        else:
            rb_conn = sqlite3.connect(DB_NAME)
            rb_conn.row_factory = sqlite3.Row
            recycle_ensure(rb_conn)
            rb_rows = rb_conn.execute("SELECT * FROM recycle_bin ORDER BY id DESC").fetchall()
            rb_conn.close()
            type_icon = {'User': '👤', 'Member': '👥', 'Requisition': '📋'}
            rb_html = ''
            for r_ in rb_rows:
                try:
                    payload = json.loads(r_['item_data'] or '{}')
                except ValueError:
                    payload = {}
                detail = {
                    'type': r_['item_type'], 'title': r_['item_title'], 'ref': r_['item_ref'],
                    'by_name': r_['deleted_by_name'], 'by_role': r_['deleted_by_role'],
                    'by_uid': r_['deleted_by_uid'], 'by_email': r_['deleted_by_email'],
                    'at': r_['deleted_at'], 'data': payload}
                rb_html += (
                    '<tr data-type="' + esc(r_['item_type']) + '">'
                    '<td>' + str(r_['id']) + '</td>'
                    '<td><span class="rb-type rb-' + esc(r_['item_type']) + '">' + type_icon.get(r_['item_type'], '🗂️') + ' ' + esc(r_['item_type']) + '</span></td>'
                    '<td><b>' + esc(r_['item_title']) + '</b></td>'
                    '<td>#' + esc(r_['item_ref']) + '</td>'
                    '<td>' + esc(r_['deleted_by_name'] or '-') + '<div class="rb-sub">' + esc(r_['deleted_by_role'] or '') + ' &middot; ID: ' + esc(r_['deleted_by_uid'] or '-') + '</div></td>'
                    '<td>' + esc(r_['deleted_at']) + '</td>'
                    '<td><button type="button" class="rb-view" data-detail="' + esc(json.dumps(detail, ensure_ascii=False)) + '" onclick="rbOpen(this)">View details</button></td>'
                    '</tr>')
            if not rb_html:
                rb_html = '<tr><td colspan="7" style="text-align:center;padding:30px;color:#64748b">Recycle Bin is empty. Deleted users, members and requisitions will appear here.</td></tr>'
            content_area = """<style>
            .rb-card{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:22px}
            .rb-table{width:100%;border-collapse:collapse;font-size:13px}
            .rb-table th,.rb-table td{padding:11px 10px;border-bottom:1px solid #e2e8f0;text-align:left;vertical-align:top}
            .rb-sub{font-size:11px;color:#64748b;margin-top:2px}
            .rb-type{display:inline-block;padding:3px 9px;border-radius:20px;font-size:11px;font-weight:700;background:#eff6ff;color:#1d4ed8}
            .rb-Member{background:#dcfce7;color:#15803d}.rb-Requisition{background:#fef3c7;color:#92400e}
            .rb-view{padding:6px 12px;font-size:12px}
            .rb-tools{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
            .rb-tools input,.rb-tools select{padding:8px 10px;border:1px solid #cbd5e1;border-radius:6px;font-size:13px}
            .rb-back{position:fixed;inset:0;background:rgba(15,23,42,.55);display:none;align-items:center;justify-content:center;z-index:5000;padding:16px}
            .rb-back.show{display:flex}
            .rb-modal{background:#fff;border-radius:12px;width:100%;max-width:640px;max-height:88vh;overflow:auto;box-shadow:0 20px 50px rgba(0,0,0,.35)}
            .rb-mh{display:flex;justify-content:space-between;align-items:center;padding:16px 20px;border-bottom:1px solid #e2e8f0}
            .rb-mh h3{margin:0;font-size:17px}.rb-x{background:transparent!important;color:#64748b!important;font-size:22px;padding:0 6px}
            .rb-mb{padding:18px 20px}.rb-sec{font-size:12px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:#64748b;margin:16px 0 8px}
            .rb-kv{width:100%;border-collapse:collapse;font-size:13px}.rb-kv td{padding:8px 6px;border-bottom:1px solid #f1f5f9;vertical-align:top}
            .rb-kv td:first-child{width:38%;color:#64748b;font-weight:600}
            .rb-del{background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:4px 10px}
            </style>
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:18px">
              <span style="font-size:26px">🗑️</span>
              <div><h2 style="margin:0;color:#1e293b">Recycle Bin</h2>
              <p style="margin:3px 0 0;color:#64748b;font-size:13px">Everything deleted from the system, with who deleted it. Visible to HR only.</p></div>
            </div>
            <div class="rb-card">
              <div class="rb-tools">
                <input type="search" id="rbSearch" placeholder="Search name, ID, deleted by..." oninput="rbFilter()" style="min-width:240px">
                <select id="rbType" onchange="rbFilter()"><option value="">All types</option><option>User</option><option>Member</option><option>Requisition</option></select>
                <b style="margin-left:auto;align-self:center;font-size:12px;color:#64748b">""" + str(len(rb_rows)) + """ item(s)</b>
              </div>
              <div style="overflow-x:auto"><table class="rb-table">
                <thead><tr><th>#</th><th>Type</th><th>Deleted item</th><th>Original ID</th><th>Deleted by</th><th>Deleted at</th><th></th></tr></thead>
                <tbody id="rbBody">""" + rb_html + """</tbody>
              </table></div>
            </div>
            <div class="rb-back" id="rbBack"><div class="rb-modal">
              <div class="rb-mh"><h3 id="rbTitle">Details</h3><button type="button" class="rb-x" onclick="rbClose()">&times;</button></div>
              <div class="rb-mb" id="rbBodyM"></div>
            </div></div>
            <script>
            function rbEsc(v){var d=document.createElement('div');d.textContent=(v===null||v===undefined||v==='')?'-':String(v);return d.innerHTML;}
            function rbLabel(k){return k.replace(/_/g,' ').replace(/\\b\\w/g,function(c){return c.toUpperCase();});}
            function rbOpen(btn){
              var d=JSON.parse(btn.getAttribute('data-detail'));
              document.getElementById('rbTitle').textContent=d.type+' deleted: '+d.title;
              var h='<div class="rb-sec">Deleted by</div><table class="rb-kv">'
                +'<tr><td>Name</td><td>'+rbEsc(d.by_name)+'</td></tr>'
                +'<tr><td>Role</td><td>'+rbEsc(d.by_role)+'</td></tr>'
                +'<tr><td>Login ID used</td><td>'+rbEsc(d.by_uid)+'</td></tr>'
                +'<tr><td>Email</td><td>'+rbEsc(d.by_email)+'</td></tr>'
                +'<tr><td>Deleted at</td><td>'+rbEsc(d.at)+'</td></tr></table>';
              h+='<div class="rb-sec">Deleted '+rbEsc(d.type)+' (original ID #'+rbEsc(d.ref)+')</div><table class="rb-kv">';
              Object.keys(d.data||{}).forEach(function(k){h+='<tr><td>'+rbEsc(rbLabel(k))+'</td><td>'+rbEsc(d.data[k])+'</td></tr>';});
              h+='</table>';
              document.getElementById('rbBodyM').innerHTML=h;
              document.getElementById('rbBack').classList.add('show');
            }
            function rbClose(){document.getElementById('rbBack').classList.remove('show');}
            document.getElementById('rbBack').addEventListener('click',function(e){if(e.target===this)rbClose();});
            document.addEventListener('keydown',function(e){if(e.key==='Escape')rbClose();});
            function rbFilter(){
              var q=document.getElementById('rbSearch').value.toLowerCase(),t=document.getElementById('rbType').value;
              document.querySelectorAll('#rbBody tr').forEach(function(tr){
                var okT=!t||tr.getAttribute('data-type')===t, okQ=!q||tr.textContent.toLowerCase().indexOf(q)>-1;
                tr.style.display=(okT&&okQ)?'':'none';
              });
            }
            </script>"""
    elif tab == 'profile':
        role_input_html = f'''
            <input type="text" value="{role_e}" readonly style="background: #f1f5f9; cursor: not-allowed;">
        '''

        js_code = """
        <script>
            function compressAndPreview(event) {
                const file = event.target.files[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = function(e) {
                    const img = new Image();
                    img.onload = function() {
                        const canvas = document.createElement('canvas');
                        const ctx = canvas.getContext('2d');
                        const size = Math.min(img.width, img.height);
                        canvas.width = 100;
                        canvas.height = 100;
                        const startX = (img.width - size) / 2;
                        const startY = (img.height - size) / 2;
                        ctx.drawImage(img, startX, startY, size, size, 0, 0, 100, 100);
                        const compressedDataUrl = canvas.toDataURL('image/jpeg', 0.7);
                        document.getElementById('profileB64Input').value = compressedDataUrl;
                        document.getElementById('avatarPreviewContainer').innerHTML = '<img src="' + compressedDataUrl + '" alt="Profile" style="width:100%; height:100%; object-fit:cover;">';
                    };
                    img.src = e.target.result;
                };
                reader.readAsDataURL(file);
            }
        </script>
        """

        avatar_content = f'<img src="{profile_pic_e}" alt="Profile" style="width:100%; height:100%; object-fit:cover;">' if profile_pic else esc(name[0].upper() if name else '?')

        content_area = '''
        <div class="panel" style="max-width: 600px; margin: auto;">
            <form action="/update_profile" method="POST">
                <input type="hidden" name="profile_b64" id="profileB64Input" value="''' + profile_pic_e + '''">
                <div style="display: flex; align-items: center; gap: 15px; margin-bottom: 25px;">
                    <div id="avatarPreviewContainer" onclick="document.getElementById('profileImageInput').click();" style="width: 70px; height: 70px; background: #1e293b; color: white; border-radius: 50%; display: flex; justify-content: center; align-items: center; font-size: 26px; font-weight: bold; overflow: hidden; cursor: pointer; border: 3px solid #2563EB; position: relative;" title="Click to change profile picture">
                        ''' + avatar_content + '''
                        <div style="position: absolute; bottom: 0; background: rgba(0,0,0,0.6); width: 100%; font-size: 9px; text-align: center; color: white; padding: 2px;">Edit</div>
                    </div>
                    <input type="file" id="profileImageInput" accept="image/*" style="display: none;" onchange="compressAndPreview(event)">
                    <div>
                        <h3 style="margin: 0; color: #1e293b;">Profile Customization</h3>
                        <p style="margin: 2px 0 0 0; color: #64748b; font-size: 13px;">Click on the avatar icon to choose a picture from your gallery.</p>
                    </div>
                </div>
                <div style="margin-bottom: 15px;">
                    <label style="font-size: 13px; color: #64748b; font-weight: bold;">Full Name</label>
                    <input type="text" name="name" value="''' + name_e + '''" required>
                </div>
                <div style="margin-bottom: 15px;">
                    <label style="font-size: 13px; color: #64748b; font-weight: bold;">User ID</label>
                    <input type="text" name="user_id" value="''' + user_id_e + '''" required>
                </div>
                <div style="margin-bottom: 15px;">
                    <label style="font-size: 13px; color: #64748b; font-weight: bold;">Role</label>
                    ''' + role_input_html + '''
                </div>
                <button type="submit">Save Changes</button>
            </form>
        </div>
        ''' + js_code

    elif tab == 'activity_log':
        _hr_view = is_hr()
        log_rows = ""
        for log in logs:
            who = ''
            if _hr_view:
                who = '<td>' + esc(log['actor_name'] or '—') + ((' <span style="color:#64748b;font-size:11px">(' + esc(log['actor_role']) + ')</span>') if log['actor_role'] else '') + '</td>'
            log_rows += f'<tr><td>{esc(log["timestamp"])}</td>{who}<td>{esc(log["action"])}</td></tr>'

        _log_sub = 'Recent system actions and user activities of all users.' if _hr_view else 'Your own recent activities.'
        _user_th = '<th>User</th>' if _hr_view else ''
        _empty_cols = 3 if _hr_view else 2
        content_area = f'''
        <div class="panel">
            <h3>📜 {'System Activity Log' if _hr_view else 'My Activity Log'}</h3>
            <p style="color: #64748b; margin-bottom: 15px;">{_log_sub}</p>
            <table>
                <thead>
                    <tr>
                        <th>Timestamp</th>
                        {_user_th}
                        <th>Activity Description</th>
                    </tr>
                </thead>
                <tbody>
                    {log_rows if log_rows else '<tr><td colspan="' + str(_empty_cols) + '">No logs found.</td></tr>'}
                </tbody>
            </table>
        </div>
        '''

    elif tab == 'access':
        if not is_owner():
            content_area = '<div class="panel"><h3>Access denied</h3><p>Only the owner can manage Access Control.</p></div>'
        else:
            content_area = build_access_page()

    elif tab == 'theme':
        content_area = theme_picker_html(theme_key)

    elif tab == 'ai_slide':
        if not _ai_allowed():
            content_area = '<div class="panel"><h3>Access denied</h3><p>You do not have permission to access AI Slide Maker.</p></div>'
        else:
            # Reuse the existing ai_slide_page logic but embed in dashboard
            deck = {'title': 'AI Slide Maker', 'subtitle': 'Generate polished presentation slides from a simple request.', 'emoji': '\U0001F3A0',
                    'image': 'office presentation', 'notes': '', 'lang': _ai_lang({'prompt': ''}), 'theme': 'Midnight',
                    'type': 'Education', 'audience': 'General professionals', 'slides': []}
            content_area = _ai_slide_content(deck, session.get('name') or session.get('user') or 'User')

    elif tab == 'reports':
        if not perm('reports', 'view'):
            content_area = '<div class="panel"><h3>Access denied</h3></div>'
        else:
            cards = ''.join(
                f'''<a class="report-folder d3-tilt" href="/report/{k}" style="animation-delay:{i*0.08}s">
                    <div class="rf-icon">📁</div>
                    <div class="rf-num">{i}</div>
                    <div class="rf-emoji">{ic}</div>
                    <div class="rf-title">{esc(title)}</div>
                    <div class="rf-desc">{esc(desc)}</div>
                </a>''' for i, (k, ic, title, desc) in enumerate([m for m in REPORT_META if m[0] != 'fund_report' or perm('fund', 'view')], 1))
            content_area = """<style>
            .report-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:18px;margin-top:18px}
            .report-folder{position:relative;display:block;background:#fff;border:1px solid #e2e8f0;border-radius:14px;padding:22px 20px;text-decoration:none;color:#1e293b;box-shadow:0 1px 3px rgba(0,0,0,.05);transition:transform .3s ease,box-shadow .3s ease,border-color .3s ease;animation:rfIn .6s ease both}
            .report-folder:hover{transform:translateY(-5px);box-shadow:0 12px 24px rgba(37,99,235,.15);border-color:#2563EB}
            .rf-icon{font-size:46px;line-height:1}
            .rf-num{position:absolute;top:14px;right:16px;background:#2563EB;color:#fff;width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:13px;font-weight:700}
            .rf-emoji{font-size:22px;margin-top:10px}
            .rf-title{font-weight:700;font-size:16px;margin-top:6px}
            .rf-desc{color:#64748b;font-size:13px;margin-top:6px;line-height:1.45}
            @keyframes rfIn{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
            </style>
            <div class="report-grid">""" + cards + "</div>"

    elif tab == 'settings' and not (perm('settings', 'view') or perm('fund', 'view')):
        content_area = '<div class="panel"><h3>Access denied</h3><p>You do not have permission to open Settings.</p></div>'
    elif tab == 'settings' and (request.args.get('section') == 'fund' or not perm('settings', 'view')):
        content_area = build_fund_page()
    elif tab == 'settings':
        settings=load_settings()
        sections=[('general','1. General / Company',[('company_name','Company name','text'),('currency_symbol','Currency symbol','text'),('date_format','Date format','text'),('rows_per_page','Default rows per page','number')]),('operator','2. Operator ও Recharge',[('active_operators','Active operators (comma separated)','text'),('operator_prefixes','Operator phone prefixes JSON','json'),('default_balance','New member default balance','number'),('min_balance','Minimum balance','number'),('max_balance','Maximum balance','number'),('low_balance_limit','Low balance alert limit','number')]),('member','3. Member Settings',[('designations','Designation list','text'),('allow_duplicate_phone','Allow duplicate phone number','bool'),('default_member_status','Default member status','text')]),('requisition','4. Requisition Settings',[('requisition_types','Requisition types','text'),('reject_remark_required','Reject remark compulsory','bool'),('max_requisition_amount','Maximum amount limit','number'),('approval_roles','Approval roles (comma separated)','text')]),('roles','5. Role ও Permission',[(x,x.replace('_',' ').title(),'bool') for x in ['admin_can_add','admin_can_delete','admin_can_bulk_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_bulk_delete','hr_can_approve','member_can_view_balance','member_can_view_logs']]),('security','6. Security',[('admin_password','New admin password (blank = unchanged)','password'),('otp_expiry','OTP expiry minutes','number'),('session_timeout','Session timeout minutes','number'),('wrong_login_limit','Wrong login attempt limit','number'),('otp_login_enabled','OTP login on/off','bool')]),('notifications','7. Notifications',[('notifications_enabled','All notifications','bool'),('requisition_notifications','Requisition alerts','bool'),('low_balance_notifications','Low balance alerts','bool')]),('activity','8. Activity Log',[('log_retention_days','Log retention days','number')]),('backup','9. Data ও Backup',[('backup_note','Backup note','text')]),('print','10. Print Settings',[('print_header','Print header text','text'),('print_footer','Print footer text','text'),('show_prepared_by','Prepared by signature','bool'),('show_approved_by','Approved by signature','bool')]),('theme','11. Theme / Display',[('theme_mode','Light / Dark / System','text')])]
        key=request.args.get('section','general'); section=next((x for x in sections if x[0]==key),sections[0])
        fields=''
        for k,label,kind in section[2]:
            v=settings.get(k,DEFAULT_SETTINGS.get(k,''))
            if kind=='bool': ctrl=f'<label><input type="checkbox" name="{k}" value="true" {"checked" if v else ""}> Enabled</label>'
            elif kind=='json': ctrl=f'<textarea name="{k}" rows="5">{esc(json.dumps(v,ensure_ascii=False,indent=2))}</textarea>'
            else: ctrl=f'<input type="{kind}" name="{k}" value="{esc("" if kind=="password" else (", ".join(v) if isinstance(v,list) else v))}">'
            fields+=f'<div class="setting-field"><label>{esc(label)}</label>{ctrl}</div>'
        extra=''
        if key=='backup': extra='<a href="/settings/backup">Download database backup</a> | <a href="/settings/export">Export settings JSON</a>'
        if key=='activity': extra='<a href="/settings/export-logs">Export activity logs</a>' + (' | <a href="/settings/clear-logs" onclick="return confirm(\'Clear logs?\')">Clear activity logs</a>' if is_hr() else '')
        content_area=f'''<style>
        .settings-form{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.04)}}
        .settings-form h3{{margin:0 0 22px;color:#1e293b;font-size:20px}}
        .setting-field{{margin-bottom:18px}}
        .setting-field>label{{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#334155}}
        .setting-field input:not([type=checkbox]),.setting-field textarea{{width:100%;padding:11px 12px;border:1px solid #cbd5e1;border-radius:7px;background:#fff}}
        .settings-extra{{margin-top:18px;font-size:13px}}
        @media(max-width:800px){{.settings-form{{padding:18px}}}}
        </style>
        <div class="settings-form">
            <h3>{esc(section[1])}</h3>
            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>
            <div class="settings-extra">{extra}</div>
        </div>'''

    # ---- 3D page chrome: hero banner + theme-aware wrapper for Members / User Profile / Settings / Reports / Access ----
    _D3_HERO = {
        'employees': ('👥', 'All Members List', 'Member list, balance and recharge. Add members, update balances and print records.', 'Members'),
        'requisitions': ('📋', 'Office Requisition', 'Submit new requisitions, then approve, reject or print them. Every request is tracked here.', 'Requisitions'),
        'users': ('👤', 'User Profile', 'User accounts, roles and approvals. Create, edit and manage who can sign in.', 'Accounts'),
        'reports': ('📑', 'Reports', 'Open a folder to view a report. Every report can be printed on paper (A4).', 'Print ready'),
        'settings': ('⚙️', 'Settings', 'Manage your system preferences, backup and export.', 'System'),
    }
    if tab in ('employees', 'requisitions', 'users', 'reports', 'settings', 'access'):
        _fund_view = tab == 'settings' and (request.args.get('section') == 'fund' or not perm('settings', 'view')) and perm('fund', 'view')
        _blocked = ('Access denied' in content_area[:400]) and tab != 'access'
        if tab in _D3_HERO and not _fund_view and not _blocked:
            _hero_actions = ''
            if tab == 'employees':
                _hero_actions = filter_button_html + add_button_html
            if tab == 'requisitions':
                _hero_actions = req_filter_button_html + add_req_btn_html
            if tab == 'users' and perm('users', 'add'):
                _hero_actions = '<button type="button" class="add-user-btn" onclick="openUserModal()" style="background:#fff;color:#2563eb;border:0;border-radius:8px;padding:10px 17px;font-size:14px;font-weight:700;cursor:pointer">\uFF0B Add New User</button>'
            content_area = d3_hero(*_D3_HERO[tab], actions=_hero_actions, clean=True) + content_area
        content_area = '<div class="d3-page d3-p-' + tab + '">' + content_area + '</div>'

    # ---- Sidebar: Users (opens two animated items) and Settings (+ Fund Management) ----
    users_nav_html = ''
    if perm('users', 'view'):
        _uopen = tab in ('users', 'access')
        users_nav_html = ('<a href="/dashboard?tab=users" class="' + ('active' if _uopen else '') + '" aria-expanded="' + ('true' if _uopen else 'false') + '">👤 Users <span>' + ('⌄' if _uopen else '›') + '</span></a>')
        if _uopen:
            _uitems = [('users', 'User Profile', '👤')]
            if is_owner():
                _uitems.append(('access', 'Access Control', '🛡️'))
            users_nav_html += '<div class="settings-drawer">' + ''.join(
                '<a class="settings-drawer-item ' + ('current' if tab == k else '') + '" href="/dashboard?tab=' + k + '"><span class="settings-drawer-arrow">›</span><span>' + ic + ' ' + esc(lb) + '</span></a>'
                for k, lb, ic in _uitems) + '</div>'
    _can_settings = perm('settings', 'view')
    _can_fund_view = perm('fund', 'view')
    settings_nav_html = ''
    if _can_settings or _can_fund_view:
        _sopen = tab == 'settings'
        settings_nav_html = ('<a href="/dashboard?tab=settings' + ('' if _can_settings else '&section=fund') + '" class="' + ('active' if _sopen else '') + '" aria-expanded="' + ('true' if _sopen else 'false') + '">⚙️ Settings <span>' + ('⌄' if _sopen else '›') + '</span></a>')
        if _sopen:
            _sitems = []
            if _can_settings:
                _sitems += [('general', 'General / Company'), ('operator', 'Operator & Recharge'), ('member', 'Member Settings'), ('requisition', 'Requisition Settings'), ('roles', 'Role & Permission'), ('security', 'Security'), ('notifications', 'Notifications'), ('activity', 'Activity Log'), ('backup', 'Data & Backup'), ('print', 'Print Settings'), ('theme', 'Theme / Display')]
            if _can_fund_view:
                _sitems.append(('fund', '💼 Fund Management'))
            _cur_sec = request.args.get('section', 'general' if _can_settings else 'fund')
            settings_nav_html += '<div class="settings-drawer">' + ''.join(
                '<a class="settings-drawer-item ' + ('current' if _cur_sec == k else '') + '" href="/dashboard?tab=settings&section=' + k + '"><span class="settings-drawer-arrow">›</span><span>' + esc(lb) + '</span></a>'
                for k, lb in _sitems) + '</div>'
    notif_bell_html = HR_BELL_HTML if role == 'HR' else ''
    if role == 'HR':
        try:
            _rc = sqlite3.connect(DB_NAME)
            recycle_ensure(_rc)
            _bin_count = _rc.execute("SELECT COUNT(*) FROM recycle_bin").fetchone()[0]
            _rc.close()
        except sqlite3.Error:
            _bin_count = 0
        notif_bell_html = ('<a href="/dashboard?tab=recycle" class="notif-bell recycle-link" id="recycleBtn" title="Recycle Bin (' + str(_bin_count) + ')" aria-label="Recycle Bin" style="text-decoration:none;margin-right:10px;">'
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6"/><path d="M14 11v6"/></svg>'
            + ('<span class="notif-badge show" style="background:#64748b">' + (str(_bin_count) if _bin_count < 100 else '99+') + '</span>' if _bin_count else '') + '</a>') + notif_bell_html
    body_content = f'''
    <div class="top-header">
        {brand_logo_html}
        <div style="display:flex;align-items:center;gap:18px;">
        {notif_bell_html}
        <div class="user-profile-area" onclick="toggleProfileMenu(event)">
            <div class="user-meta">
                <div class="user-name-display">
                    <span class="badge {badge_class}">{role_e}</span>
                    {name_e}
                </div>
                <div class="user-id-display">ID: {user_id_e}</div>
            </div>
            <div class="user-avatar">
                {avatar_html}
            </div>
            <div class="profile-dropdown" id="profileDropdown">
                <div class="dropdown-header-info">
                    <div class="d-name">{name_e}</div>
                    <div class="d-email">{user_email_e}</div>
                </div>
                <a href="/dashboard?tab=profile">👤 Profile</a>
                <a href="/dashboard?tab=activity_log">🕒 Activity Log</a>
                <a href="/dashboard?tab=theme">🎨 Theme</a>
                <a href="/logout" class="logout-btn">🔴 Logout</a>
            </div>
        </div>
        </div>
    </div>
    <div class="app-layout">
        <div class="sidebar">
            <a href="/dashboard?tab=overview" class="{'active' if tab == 'overview' else ''}">📊 Dashboard <span>›</span></a>
            {('<a href="/dashboard?tab=employees" class="' + ('active' if tab == 'employees' else '') + '">👥 All Members List <span>›</span></a>') if _can_mem else ''}
            {('<a href="/dashboard?tab=requisitions" class="' + ('active' if tab == 'requisitions' else '') + '">📋 Office Requisition <span>›</span></a>') if _can_req else ''}
            {users_nav_html}
            {settings_nav_html}
            {('<a href="/dashboard?tab=ai_slide" class="' + ('active' if tab == 'ai_slide' else '') + '">✨ AI Slide <span>›</span></a>') if _ai_allowed() else ''}
            {('<a href="/dashboard?tab=reports" class="' + ('active' if tab == 'reports' else '') + '">📑 Report <span>›</span></a>') if perm('reports', 'view') else ''}
        </div>
        <div class="main-content">
            {content_area}
        </div>
    </div>
    ''' + popup_action_js
    return render_template_string(BASE_TEMPLATE, title="Dashboard - OpsNexus", content=body_content, theme_key=theme_key, theme_head=build_theme_head(theme_key))

@app.route('/create_user', methods=['POST'])
def create_user():
    actor_role = session.get('role')
    if not session.get('logged_in') or not perm('users', 'add'):
        return _deny()
    full_name = request.form.get('full_name', '').strip()
    user_id = request.form.get('user_id', '').strip()
    email = request.form.get('email', '').strip().lower() or None
    password = request.form.get('password', '').strip()
    new_role = request.form.get('role', 'Member')
    allowed_roles = ('Admin', 'HR', 'Member') if is_full() else ('Member',)
    email_valid = email is None or re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)
    if (not full_name or len(full_name) > 100
            or not re.fullmatch(r'[A-Za-z0-9._-]{3,40}', user_id)
            or len(password) < 8 or not email_valid or new_role not in allowed_roles):
        return redirect(url_for('dashboard', tab='users', success_msg='Invalid user details. Check fields and password (minimum 8 characters).'))
    conn = sqlite3.connect(DB_NAME)
    try:
        conn.execute("INSERT INTO app_users (full_name,user_id,email,password_hash,role,status) VALUES (?,?,?,?,?,'Pending')",
                     (full_name, user_id, email, generate_password_hash(password), new_role))
        log_act(conn, f"{actor_role} created {new_role} account awaiting HR approval: {user_id}")
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        conn.close()
        return redirect(url_for('dashboard', tab='users', success_msg='Error: This User ID or email already exists.'))
    conn.close()
    return redirect(url_for('dashboard', tab='users', success_msg=f"User {user_id} created and sent for HR approval."))


@app.route('/edit_user', methods=['POST'])
def edit_user():
    actor_role = session.get('role')
    if not session.get('logged_in') or not perm('users', 'edit'):
        return _deny()
    try:
        target_id = int(request.form.get('id', '0'))
    except ValueError:
        return redirect(url_for('dashboard', tab='users'))
    full_name = request.form.get('full_name', '').strip()
    user_id = request.form.get('user_id', '').strip()
    email = request.form.get('email', '').strip().lower() or None
    password = request.form.get('password', '').strip()
    new_role = request.form.get('role', 'Member')
    allowed_roles = ('Admin', 'HR', 'Member') if is_full() else ('Member',)
    email_valid = email is None or re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email)
    if (not full_name or len(full_name) > 100
            or not re.fullmatch(r'[A-Za-z0-9._-]{3,40}', user_id)
            or (password and len(password) < 8) or not email_valid or new_role not in allowed_roles):
        return redirect(url_for('dashboard', tab='users', success_msg='Invalid profile details.'))
    conn = sqlite3.connect(DB_NAME)
    if actor_role == 'HR' and not is_full():
        target = conn.execute("SELECT role FROM app_users WHERE id=?", (target_id,)).fetchone()
        if not target or target[0] != 'Member':
            conn.close()
            return redirect(url_for('dashboard', tab='users', success_msg='HR can edit Member profiles only.'))
    # Owner account stays on the HR post permanently
    if (email or '').lower() == ADMIN_IDENTIFIER.lower() or user_id.lower() == ADMIN_IDENTIFIER.lower():
        new_role = 'HR'
    else:
        _t = conn.execute("SELECT email,user_id FROM app_users WHERE id=?", (target_id,)).fetchone()
        if _t and ((_t[0] or '').lower() == ADMIN_IDENTIFIER.lower() or (_t[1] or '').lower() == ADMIN_IDENTIFIER.lower()):
            new_role = 'HR'
    try:
        fields = [full_name, user_id, email, new_role]
        sql = "UPDATE app_users SET full_name=?,user_id=?,email=?,role=?"
        if password:
            sql += ",password_hash=?"
            fields.append(generate_password_hash(password))
        sql += " WHERE id=?"
        fields.append(target_id)
        cur = conn.execute(sql, fields)
        if cur.rowcount != 1:
            conn.rollback()
            return redirect(url_for('dashboard', tab='users', success_msg='User not found.'))
        log_act(conn, f"{actor_role} edited user profile ID {target_id}")
        conn.commit()
    except sqlite3.IntegrityError:
        conn.rollback()
        return redirect(url_for('dashboard', tab='users', success_msg='That User ID or email is already in use.'))
    finally:
        conn.close()
    return redirect(url_for('dashboard', tab='users', success_msg='User profile updated successfully.'))


@app.route('/approve_user/<int:user_id>', methods=['POST'])
def approve_user(user_id):
    if not session.get('logged_in') or not perm('users', 'approve'):
        return _deny()
    conn = sqlite3.connect(DB_NAME)
    cur = conn.execute("UPDATE app_users SET status='Active',approved_by=?,approved_at=CURRENT_TIMESTAMP WHERE id=? AND status='Pending'",
                       (session.get('name') or session.get('user'), user_id))
    if cur.rowcount:
        log_act(conn, f"HR approved user account ID {user_id}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='users', success_msg='User approved and can now log in.' if cur.rowcount else 'Pending user was not found.'))


@app.route('/reject_user/<int:user_id>', methods=['POST'])
def reject_user(user_id):
    if not session.get('logged_in') or not perm('users', 'approve'):
        return _deny()
    conn = sqlite3.connect(DB_NAME)
    cur = conn.execute("UPDATE app_users SET status='Rejected' WHERE id=? AND status='Pending'", (user_id,))
    if cur.rowcount:
        log_act(conn, f"HR rejected user account ID {user_id}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='users', success_msg='User request rejected.' if cur.rowcount else 'Pending user was not found.'))


@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    actor_role = session.get('role')
    if not session.get('logged_in') or not perm('users', 'delete'):
        return _deny()
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    full_row = conn.execute("SELECT * FROM app_users WHERE id=?", (user_id,)).fetchone()
    target = (full_row['role'], full_row['email'], full_row['user_id']) if full_row else None
    if not target:
        conn.close()
        return redirect(url_for('dashboard', tab='users', success_msg='User not found.'))
    t_role, t_email, t_uid = target
    # The fixed owner account can never be deleted
    if ADMIN_IDENTIFIER.lower() in ((t_email or '').lower(), (t_uid or '').lower()):
        conn.close()
        return redirect(url_for('dashboard', tab='users', success_msg='The owner account cannot be deleted.'))
    # Nobody can delete their own account
    if session.get('actor_key') == 'U%d' % user_id or (t_uid or '').lower() == (session.get('user_id') or '').lower():
        conn.close()
        return redirect(url_for('dashboard', tab='users', success_msg='You cannot delete your own account.'))
    # Only the owner (main host) can delete Admin / HR profiles. Everybody else can delete Member accounts only.
    if not is_owner() and t_role != 'Member':
        conn.close()
        return redirect(url_for('dashboard', tab='users', success_msg='Error: Only the owner can delete Admin / HR profiles.'))
    snap = {k: full_row[k] for k in full_row.keys() if k != 'password_hash'}
    recycle_add(conn, 'User', user_id, f"{full_row['full_name']} ({t_uid})", snap)
    conn.execute("DELETE FROM app_users WHERE id=?", (user_id,))
    log_act(conn, f"{actor_role} deleted user account {t_uid} (ID {user_id})")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='users', success_msg=f'User {t_uid} deleted successfully.'))


@app.route('/save_settings',methods=['POST'])
def save_app_settings():
 if not session.get('logged_in') or not perm('settings', 'edit'): return _deny()
 d=load_settings(); sec=request.args.get('section','general')
 groups={'general':['company_name','currency_symbol','date_format','rows_per_page'],'operator':['active_operators','operator_prefixes','default_balance','min_balance','max_balance','low_balance_limit'],'member':['designations','allow_duplicate_phone','default_member_status'],'requisition':['requisition_types','reject_remark_required','max_requisition_amount','approval_roles'],'roles':['admin_can_add','admin_can_delete','admin_can_bulk_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_bulk_delete','hr_can_approve','member_can_view_balance','member_can_view_logs'],'security':['admin_password','otp_expiry','session_timeout','wrong_login_limit','otp_login_enabled'],'notifications':['notifications_enabled','requisition_notifications','low_balance_notifications'],'activity':['log_retention_days'],'backup':['backup_note'],'print':['print_header','print_footer','show_prepared_by','show_approved_by'],'theme':['theme_mode']}
 bools={'allow_duplicate_phone','reject_remark_required','admin_can_add','admin_can_delete','admin_can_bulk_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_bulk_delete','hr_can_approve','member_can_view_balance','member_can_view_logs','otp_login_enabled','notifications_enabled','requisition_notifications','low_balance_notifications','show_prepared_by','show_approved_by'}
 for k in groups.get(sec,[]):
  if k in bools:d[k]=request.form.get(k)=='true'
  elif k=='operator_prefixes':
   try:d[k]=json.loads(request.form.get(k,'{}'))
   except ValueError:return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Invalid JSON'))
  elif k=='admin_password':
   if request.form.get(k,'').strip():d[k]=request.form[k].strip()
  else:d[k]=request.form.get(k,'').strip()
 save_settings(d)
 return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Settings saved successfully!'))

@app.route('/settings/backup')
def settings_backup():
 if not session.get('logged_in') or not perm('settings', 'edit'):return _deny()
 from flask import send_file
 return send_file(DB_NAME,as_attachment=True,download_name='fu_infotech_backup.db')
@app.route('/settings/export')
def settings_export():
 if not session.get('logged_in') or not perm('settings', 'edit'):return _deny()
 from flask import jsonify
 return jsonify(load_settings())
@app.route('/settings/export-logs')
def settings_export_logs():
 # HR / owner export everybody's log; every other user exports only his own activities.
 if not session.get('logged_in') or not perm('settings', 'view'):return _deny()
 from flask import make_response
 c=sqlite3.connect(DB_NAME)
 if is_hr():
  rows=c.execute('SELECT timestamp,action,COALESCE(actor_name,\'\') FROM activity_logs').fetchall()
 else:
  rows=c.execute('SELECT timestamp,action,COALESCE(actor_name,\'\') FROM activity_logs WHERE actor_key=?',(session.get('actor_key') or '-',)).fetchall()
 c.close()
 data='Timestamp,User,Action\n'+'\n'.join('"'+str(a)+'","'+str(u).replace('"','""')+'","'+str(b).replace('"','""')+'"' for a,b,u in rows)
 r=make_response(data); r.headers['Content-Type']='text/csv'; r.headers['Content-Disposition']='attachment; filename=activity_logs.csv'; return r
@app.route('/settings/clear-logs')
def settings_clear_logs():
 # Clearing the whole log is allowed for HR / owner only.
 if not session.get('logged_in') or not is_hr():return redirect(url_for('login'))
 c=sqlite3.connect(DB_NAME); c.execute('DELETE FROM activity_logs'); c.commit(); c.close()
 return redirect(url_for('dashboard',tab='settings',section='activity',success_msg='Activity logs cleared'))

@app.route('/update_profile', methods=['POST'])
def update_profile():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    new_name = (request.form.get('name') or '').strip()
    new_user_id = (request.form.get('user_id') or '').strip()
    profile_b64 = request.form.get('profile_b64') or ''
    if new_name: session['name'] = new_name
    if new_user_id: session['user_id'] = new_user_id
    # Only accept real image data URLs for the profile picture
    if profile_b64 and profile_b64.startswith('data:image/'):
        session['profile_pic'] = profile_b64
    # Role can only be changed from the Users page by an authorised person (never from your own profile).
    conn = sqlite3.connect(DB_NAME)
    log_act(conn, "Updated profile settings")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='profile', success_msg="Profile settings updated successfully!"))

@app.route('/add_employee', methods=['POST'])
def add_employee():
    if not session.get('logged_in') or not perm('members', 'add'):
        return _deny()
    is_ajax = request.headers.get('X-Requested-With') == 'fetch'
    name = request.form.get('name', '').strip()
    phone = request.form.get('phone', '').strip()
    designation = request.form.get('designation', '').strip()
    operator = request.form.get('operator')
    app_settings = load_settings()
    balance_raw = request.form.get('balance', '').strip()
    balance = to_int(balance_raw, to_int(app_settings.get('default_balance', 0)))
    if balance_raw == '':
        balance = to_int(app_settings.get('default_balance', 0))
    if balance < to_int(app_settings.get('min_balance', 0)) or balance > to_int(app_settings.get('max_balance', 100000)):
        msg = 'Error: Balance is outside the configured limits!'
        return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
    active_ops = app_settings.get('active_operators', DEFAULT_SETTINGS['active_operators'])
    if isinstance(active_ops, str):
        active_ops = [x.strip() for x in active_ops.split(',') if x.strip()]
    if operator not in active_ops:
        msg = 'Error: This operator is disabled in Settings!'
        return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
    
    if not name or not phone or not designation:
        msg = "Error: All fields are required!"
        return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))

    if not phone.isdigit() or len(phone) != 11 or not phone.startswith('01'):
        msg = "Error: Invalid phone number format!"
        return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
    
    prefix = phone[:3]
    prefix_rules = app_settings.get('operator_prefixes', DEFAULT_SETTINGS['operator_prefixes'])
    allowed_prefixes = [x.strip() for x in str(prefix_rules.get(operator, '')).split(',') if x.strip()]
    valid = prefix in allowed_prefixes

    if not valid:
        msg = f"Error: Phone prefix {prefix} does not match selected operator {operator}!"
        return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
    
    conn = sqlite3.connect(DB_NAME)
    try:
        if not app_settings.get('allow_duplicate_phone', False):
            duplicate = conn.execute("SELECT 1 FROM employees WHERE phone = ? LIMIT 1", (phone,)).fetchone()
            if duplicate:
                conn.close()
                msg = 'Error: This phone number already exists!'
                return (jsonify(ok=False, error=msg), 400) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
        cur = conn.execute("INSERT INTO employees (name, phone, designation, operator, balance, used, created_date) VALUES (?, ?, ?, ?, ?, 0, CURRENT_DATE)",
                     (name, phone, designation, operator, balance))
        new_id = cur.lastrowid
        log_act(conn, f"New member added: {name} ({phone})")
        if balance > 0:
            fund_record(conn, 'out', balance, 'New member balance', f"Opening balance for {name}")
        conn.commit()
    except sqlite3.Error as e:
        conn.rollback()
        conn.close()
        msg = 'Error: Database error while adding member: ' + str(e)
        return (jsonify(ok=False, error=msg), 500) if is_ajax else redirect(url_for('dashboard', tab='employees', success_msg=msg))
    finally:
        try:
            conn.close()
        except Exception:
            pass
    new_emp = {
        'id': new_id,
        'name': name,
        'phone': phone,
        'designation': designation,
        'operator': operator,
        'balance': balance,
        'created_date': _DT.now().strftime('%Y-%m-%d'),
    }
    msg = f"New member '{name}' added successfully!"
    if is_ajax:
        # Render the table row server-side (respects permissions) so the frontend can insert it safely
        e_name = esc(new_emp['name'])
        e_phone = esc(new_emp['phone'])
        e_desig = esc(new_emp['designation'])
        e_oper = esc(new_emp['operator'])
        e_name_js = js_attr(new_emp['name'])
        _m_edit = ('<a href="#" onclick="openEditModal(' + str(new_id) + ', ' + e_name_js + ', ' + str(balance) + '); return false;">✏️ Edit</a>') if perm('members', 'edit') else ''
        _m_del = ('<a href="#" onclick="confirmDelete(' + str(new_id) + ', ' + e_name_js + '); return false;" class="delete-item">🗑️ Delete</a>') if perm('members', 'delete') else ''
        checkbox_cell = f'<td style="width: 30px; text-align: center;"><input type="checkbox" name="emp_ids" value="{new_id}" class="member-checkbox" onchange="checkSelectedCount(\'member-checkbox\', \'bulkDeleteMemberBtn\')"></td>' if perm('members', 'delete') else '<td></td>'
        row_html = '<tr>' + checkbox_cell + '<td><b>' + e_name + '</b></td>' + '<td>' + e_phone + '</td>' + '<td>' + e_desig + '</td>' + '<td>' + e_oper + '</td>' + '<td style="color: var(--dash-chart-1, #10b981); font-weight: bold;">৳' + str(balance) + '</td>' + '<td>' + new_emp['created_date'] + '</td>' + '<td style="text-align: right;">' + '<div class="dropdown" id="dropdown-' + str(new_id) + '">' + '<button type="button" onclick="toggleRowDropdown(' + str(new_id) + ', event)" class="dropbtn">⋮</button>' + '<div class="dropdown-content" id="dropdown-content-' + str(new_id) + '">' + _m_edit + '<a href="/print_member/' + str(new_id) + '" target="_blank">🖨️ Print</a>' + _m_del + '</div></div></td></tr>'
        return jsonify(ok=True, message=msg, employee=new_emp, row_html=row_html)
    return redirect(url_for('dashboard', tab='employees', success_msg=msg))

@app.route('/delete_member/<int:emp_id>')
def delete_member(emp_id):
    if not session.get('logged_in') or not perm('members', 'delete'):
        return _deny()
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    emp = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
    
    if emp:
        recycle_add(conn, 'Member', emp['id'], emp['name'], dict(emp))
        conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
        log_act(conn, f"Deleted member: {emp['name']}")
        conn.commit()
        msg = f"Member <b>'{emp['name']}'</b> has been moved to the recycle bin."
    else:
        msg = "Member not found!"
        
    conn.close()
    return redirect(url_for('dashboard', tab='employees', delete_msg=msg))

@app.route('/bulk_delete_members', methods=['POST'])
def bulk_delete_members():
    if not session.get('logged_in') or not perm('members', 'delete'):
        return _deny()
        
    emp_ids = request.form.getlist('emp_ids')
    if emp_ids:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        placeholders = ', '.join(['?'] * len(emp_ids))
        for _r in conn.execute(f"SELECT * FROM employees WHERE id IN ({placeholders})", emp_ids).fetchall():
            recycle_add(conn, 'Member', _r['id'], _r['name'], dict(_r))
        conn.execute(f"DELETE FROM employees WHERE id IN ({placeholders})", emp_ids)
        log_act(conn, f"Bulk deleted {len(emp_ids)} members")
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard', tab='employees', delete_msg=f"Successfully moved <b>{len(emp_ids)}</b> selected member(s) to the recycle bin!"))
        
    return redirect(url_for('dashboard', tab='employees', success_msg="No members were selected."))

@app.route('/delete_requisition/<int:req_id>')
def delete_requisition(req_id):
    if not session.get('logged_in') or not perm('requisitions', 'delete'):
        return _deny()
    
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    _r = conn.execute("SELECT * FROM requisitions WHERE id = ?", (req_id,)).fetchone()
    if _r:
        recycle_add(conn, 'Requisition', _r['id'], f"Requisition #{_r['id']} - {_r['type']} ({_r['emp_name']})", dict(_r))
    conn.execute("DELETE FROM requisitions WHERE id = ?", (req_id,))
    log_act(conn, f"Deleted requisition #{req_id}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='requisitions', delete_msg=f"Requisition <b>#{req_id}</b> has been moved to the recycle bin."))

@app.route('/bulk_delete_requisitions', methods=['POST'])
def bulk_delete_requisitions():
    if not session.get('logged_in') or not perm('requisitions', 'delete'):
        return _deny()
        
    req_ids = request.form.getlist('req_ids')
    if req_ids:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        placeholders = ', '.join(['?'] * len(req_ids))
        for _r in conn.execute(f"SELECT * FROM requisitions WHERE id IN ({placeholders})", req_ids).fetchall():
            recycle_add(conn, 'Requisition', _r['id'], f"Requisition #{_r['id']} - {_r['type']} ({_r['emp_name']})", dict(_r))
        conn.execute(f"DELETE FROM requisitions WHERE id IN ({placeholders})", req_ids)
        log_act(conn, f"Bulk deleted {len(req_ids)} requisitions")
        conn.commit()
        conn.close()
        return redirect(url_for('dashboard', tab='requisitions', delete_msg=f"Successfully moved <b>{len(req_ids)}</b> selected requisition(s) to the recycle bin!"))
        
    return redirect(url_for('dashboard', tab='requisitions', success_msg="No requisitions were selected."))

@app.route('/update_balance', methods=['POST'])
def update_balance():
    if not session.get('logged_in') or not perm('members', 'edit'):
        return _deny()
    emp_id = request.form.get('emp_id')
    new_balance = to_int(request.form.get('new_balance', 0))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    emp = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
    if emp:
        _old_bal = to_int(emp['balance'])
        conn.execute("UPDATE employees SET balance = ? WHERE id = ?", (new_balance, emp_id))
        log_act(conn, f"Updated balance for {emp['name']} to ৳{new_balance}")
        if new_balance > _old_bal:
            # recharge = money leaves the fund
            fund_record(conn, 'out', new_balance - _old_bal, 'Member recharge', f"{emp['name']}: ৳{_old_bal} to ৳{new_balance}")
        conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='employees', success_msg=f"Balance updated successfully for {emp['name'] if emp else 'Member'}!"))

@app.route('/print_member/<int:emp_id>')
def print_member(emp_id):
    if not session.get('logged_in') or not perm('members', 'view'):
        return _deny()
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    emp = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
    conn.close()
    if not emp:
        return "Member not found", 404

    created = emp['created_date'] if ('created_date' in emp.keys() and emp['created_date']) else '2026-11-10'

    # Values are passed as Jinja variables (auto-escaped) instead of f-string injection
    print_template = '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Print Report - {{ emp['name'] }}</title>
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 40px; color: #333; }
            .print-container { max-width: 700px; margin: auto; border: 2px solid #1e293b; padding: 35px; border-radius: 8px; background: #fff; }
            .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #2563EB; padding-bottom: 20px; margin-bottom: 25px; }
            .logo-area { display: flex; align-items: center; gap: 12px; }
            .company-title { font-size: 24px; font-weight: bold; color: #1e293b; letter-spacing: 1px; }
            .report-title { text-align: center; font-size: 18px; font-weight: bold; color: #475569; margin-bottom: 25px; text-transform: uppercase; letter-spacing: 1px; }
            .info-table { width: 100%; border-collapse: collapse; margin-bottom: 30px; }
            .info-table th, .info-table td { border: 1px solid #cbd5e1; padding: 12px 15px; font-size: 15px; text-align: left; }
            .info-table th { background-color: #f8fafc; color: #1e293b; width: 35%; }
            .footer { display: flex; justify-content: space-between; margin-top: 50px; padding-top: 20px; border-top: 1px solid #cbd5e1; font-size: 14px; color: #64748b; }
            .signature-box { text-align: center; margin-top: 60px; }
            .signature-line { border-top: 1px solid #333; width: 200px; margin: auto; margin-bottom: 5px; }

            @page { size: A4; margin: 0; }
            .pad-bg { display: none; }
            .pad-top, .pad-bot { height: 0; }
            table.pad-wrap { width: 100%; border-collapse: collapse; }
            table.pad-wrap > thead, table.pad-wrap > tfoot { display: table-header-group; }
            table.pad-wrap > tfoot { display: table-footer-group; }
            table.pad-wrap > tbody > tr > td, table.pad-wrap > thead > tr > td, table.pad-wrap > tfoot > tr > td { border: none; padding: 0; background: transparent; }
            @media print {
                body { margin: 0; background: #fff; }
                .print-container { border: none; padding: 0; }
                .no-print { display: none; }

                * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
                html { margin: 0 !important; padding: 0 !important; background: #fff !important; } body { margin: 0 !important; padding: 0 !important; background: transparent !important; } .sheet, .print-container { background: transparent !important; }
                .pad-bg { display: block; position: fixed; left: 0; top: 0; width: 210mm; height: 297mm; z-index: -1; }
                .pad-bg img { width: 100%; height: 100%; display: block; }
                .pad-top { height: 58mm; }
                .pad-bot { height: 32mm; }
                table.pad-wrap { width: 210mm; }
                table.pad-wrap > tbody > tr > td { padding: 0 15mm !important; }
                .print-container .header .company-title, .sheet .head .company { display: none; }
            }
        </style>
    </head>
    <body onload="window.print()">
<div class="pad-bg"><img src="/letterhead.jpg" alt=""></div>
<table class="pad-wrap"><thead><tr><td><div class="pad-top"></div></td></tr></thead><tfoot><tr><td><div class="pad-bot"></div></td></tr></tfoot><tbody><tr><td>
        <div class="print-container">
            <div class="header">
                <div class="logo-area">
                    <div class="company-title">OpsNexus</div>
                </div>
                <div style="text-align: right; font-size: 13px; color: #64748b;">
                    <div>Official Member Report</div>
                    <div>Date: {{ created }}</div>
                </div>
            </div>
            <div class="report-title">Member Financial Summary & Details</div>
            <table class="info-table">
                <tr>
                    <th>Member Name</th>
                    <td><b>{{ emp['name'] }}</b></td>
                </tr>
                <tr>
                    <th>Mobile Number</th>
                    <td>{{ emp['phone'] }}</td>
                </tr>
                <tr>
                    <th>Designation</th>
                    <td>{{ emp['designation'] }}</td>
                </tr>
                <tr>
                    <th>Operator</th>
                    <td>{{ emp['operator'] }}</td>
                </tr>
                <tr>
                    <th>Current Balance</th>
                    <td style="color: var(--dash-chart-1, #10b981); font-weight: bold; font-size: 16px;">৳{{ emp['balance'] }}</td>
                </tr>
                <tr>
                    <th>Registration Date</th>
                    <td>{{ created }}</td>
                </tr>
            </table>
            <div style="display: flex; justify-content: space-between; margin-top: 80px;">
                <div class="signature-box">
                    <div class="signature-line"></div>
                    <div style="font-size: 13px; font-weight: bold;">Prepared By</div>
                </div>
                <div class="signature-box">
                    <div class="signature-line"></div>
                    <div style="font-size: 13px; font-weight: bold;">Authorized Signature</div>
                </div>
            </div>
            <div class="footer">
                <div>OpsNexus Management System</div>
                <div>System Generated Report</div>
            </div>
        </div>

</td></tr></tbody></table>
        <div style="text-align: center; margin-top: 25px;" class="no-print">
            <button onclick="window.print()" style="background: #2563EB; padding: 10px 20px; font-size: 14px; border-radius: 6px; color: white; border: none; cursor: pointer;">Print Again</button>
            <button onclick="window.close()" style="background: #64748b; padding: 10px 20px; font-size: 14px; border-radius: 6px; color: white; border: none; cursor: pointer; margin-left: 10px;">Close</button>
        </div>
    </body>
    </html>
    '''
    return render_template_string(print_template, emp=emp, created=created)

@app.route('/print_requisition/<int:req_id>')
def print_requisition(req_id):
    if not session.get('logged_in') or not perm('requisitions', 'view'):
        return _deny()
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    req = conn.execute("SELECT * FROM requisitions WHERE id = ?", (req_id,)).fetchone()
    conn.close()
    if not req:
        return "Requisition not found", 404

    created = req['created_date'] if ('created_date' in req.keys() and req['created_date']) else '2026-11-10'
    status_color = '#10b981' if req['status'] == 'Approved' else ('#d97706' if req['status'] == 'Pending' else '#dc2626')

    print_template = '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Requisition Pad - #{{ req['id'] }}</title>
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 40px; color: #333; }
            .print-container { max-width: 700px; margin: auto; border: 2px solid #1e293b; padding: 35px; border-radius: 8px; background: #fff; }
            .header { display: flex; justify-content: space-between; align-items: center; border-bottom: 2px solid #2563EB; padding-bottom: 20px; margin-bottom: 25px; }
            .company-title { font-size: 24px; font-weight: bold; color: #1e293b; letter-spacing: 1px; }
            .report-title { text-align: center; font-size: 18px; font-weight: bold; color: #475569; margin-bottom: 25px; text-transform: uppercase; letter-spacing: 1px; }
            .info-table { width: 100%; border-collapse: collapse; margin-bottom: 30px; }
            .info-table th, .info-table td { border: 1px solid #cbd5e1; padding: 12px 15px; font-size: 15px; text-align: left; }
            .info-table th { background-color: #f8fafc; color: #1e293b; width: 35%; }
            .footer { display: flex; justify-content: space-between; margin-top: 50px; padding-top: 20px; border-top: 1px solid #cbd5e1; font-size: 14px; color: #64748b; }
            .signature-box { text-align: center; margin-top: 60px; }
            .signature-line { border-top: 1px solid #333; width: 200px; margin: auto; margin-bottom: 5px; }

            @page { size: A4; margin: 0; }
            .pad-bg { display: none; }
            .pad-top, .pad-bot { height: 0; }
            table.pad-wrap { width: 100%; border-collapse: collapse; }
            table.pad-wrap > thead, table.pad-wrap > tfoot { display: table-header-group; }
            table.pad-wrap > tfoot { display: table-footer-group; }
            table.pad-wrap > tbody > tr > td, table.pad-wrap > thead > tr > td, table.pad-wrap > tfoot > tr > td { border: none; padding: 0; background: transparent; }
            @media print {
                body { margin: 0; background: #fff; }
                .print-container { border: none; padding: 0; }
                .no-print { display: none; }

                * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
                html { margin: 0 !important; padding: 0 !important; background: #fff !important; } body { margin: 0 !important; padding: 0 !important; background: transparent !important; } .sheet, .print-container { background: transparent !important; }
                .pad-bg { display: block; position: fixed; left: 0; top: 0; width: 210mm; height: 297mm; z-index: -1; }
                .pad-bg img { width: 100%; height: 100%; display: block; }
                .pad-top { height: 58mm; }
                .pad-bot { height: 32mm; }
                table.pad-wrap { width: 210mm; }
                table.pad-wrap > tbody > tr > td { padding: 0 15mm !important; }
                .print-container .header .company-title, .sheet .head .company { display: none; }
            }
        </style>
    </head>
    <body onload="window.print()">
<div class="pad-bg"><img src="/letterhead.jpg" alt=""></div>
<table class="pad-wrap"><thead><tr><td><div class="pad-top"></div></td></tr></thead><tfoot><tr><td><div class="pad-bot"></div></td></tr></tfoot><tbody><tr><td>
        <div class="print-container">
            <div class="header">
                <div class="company-title">OpsNexus</div>
                <div style="text-align: right; font-size: 13px; color: #64748b;">
                    <div>Official Requisition Pad</div>
                    <div>Date: {{ created }}</div>
                </div>
            </div>
            <div class="report-title">Office Requisition Slip #{{ req['id'] }}</div>
            <table class="info-table">
                <tr>
                    <th>Requisition ID</th>
                    <td><b>#{{ req['id'] }}</b></td>
                </tr>
                <tr>
                    <th>Submitted By</th>
                    <td>{{ req['emp_name'] }}</td>
                </tr>
                <tr>
                    <th>Request Type</th>
                    <td>{{ req['type'] }}</td>
                </tr>
                <tr>
                    <th>Details Description</th>
                    <td>{{ req['details'] }}</td>
                </tr>
                <tr>
                    <th>Status</th>
                    <td><b style="color: {{ status_color }}">{{ req['status'] }}</b></td>
                </tr>
                {% if remark %}
                <tr>
                    <th>Rejection Remark</th>
                    <td>{{ remark }}</td>
                </tr>
                {% endif %}
                <tr>
                    <th>Submission Date</th>
                    <td>{{ created }}</td>
                </tr>
            </table>
            <div style="display: flex; justify-content: space-between; margin-top: 80px;">
                <div class="signature-box">
                    <div class="signature-line"></div>
                    <div style="font-size: 13px; font-weight: bold;">Applicant Signature</div>
                </div>
                <div class="signature-box">
                    <div class="signature-line"></div>
                    <div style="font-size: 13px; font-weight: bold;">Authorized Approval</div>
                </div>
            </div>
            <div class="footer">
                <div>OpsNexus Management System</div>
                <div>System Generated Slip</div>
            </div>
        </div>

</td></tr></tbody></table>
        <div style="text-align: center; margin-top: 25px;" class="no-print">
            <button onclick="window.print()" style="background: #2563EB; padding: 10px 20px; font-size: 14px; border-radius: 6px; color: white; border: none; cursor: pointer;">Print Again</button>
            <button onclick="window.close()" style="background: #64748b; padding: 10px 20px; font-size: 14px; border-radius: 6px; color: white; border: none; cursor: pointer; margin-left: 10px;">Close</button>
        </div>
    </body>
    </html>
    '''
    remark = req['remark'] if ('remark' in req.keys() and req['remark'] and req['status'] == 'Rejected') else ''
    return render_template_string(print_template, req=req, created=created, status_color=status_color, remark=remark)

@app.route('/add_requisition', methods=['POST'])
def add_requisition():
    if not session.get('logged_in') or not perm('requisitions', 'add'):
        return _deny()
    user = session.get('user_id', session.get('user'))
    req_type = request.form.get('req_type')
    details = request.form.get('details')
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO requisitions (emp_name, type, details, status, created_date) VALUES (?, ?, ?, 'Pending', CURRENT_DATE)",
                     (user, req_type, details))
    except sqlite3.OperationalError:
        cursor.execute("CREATE TABLE IF NOT EXISTS requisitions (id INTEGER PRIMARY KEY AUTOINCREMENT, emp_name TEXT NOT NULL, type TEXT NOT NULL, details TEXT NOT NULL, status TEXT DEFAULT 'Pending', created_date DATE DEFAULT CURRENT_DATE, remark TEXT)")
        cursor.execute("INSERT INTO requisitions (emp_name, type, details, status, created_date) VALUES (?, ?, ?, 'Pending', CURRENT_DATE)",
                     (user, req_type, details))
    log_act(conn, f"User submitted a requisition for {req_type}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='requisitions', success_msg="Requisition submitted successfully!"))

@app.route('/update_requisition_details', methods=['POST'])
def update_requisition_details():
    if not session.get('logged_in') or not perm('requisitions', 'edit'):
        return _deny()
    req_id = request.form.get('req_id')
    req_type = request.form.get('req_type')
    details = request.form.get('details')
    conn = sqlite3.connect(DB_NAME)
    conn.execute("UPDATE requisitions SET type = ?, details = ? WHERE id = ?", (req_type, details, req_id))
    log_act(conn, f"Updated requisition #{req_id}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='requisitions', success_msg=f"Requisition #{req_id} updated successfully!"))

@app.route('/update_requisition/<int:req_id>/<status>')
def update_requisition(req_id, status):
    if not session.get('logged_in') or not perm('requisitions', 'approve'):
        return _deny()
    # Only allow valid status values
    # Rejection must go through /reject_requisition (remark is required)
    if status == 'Rejected':
        return redirect(url_for('dashboard', tab='requisitions', success_msg="Error: A remark is required to reject a requisition!"))
    if status not in ['Approved', 'Pending']:
        return redirect(url_for('dashboard', tab='requisitions', success_msg="Invalid status!"))
    conn = sqlite3.connect(DB_NAME)
    conn.execute("UPDATE requisitions SET status = ?, remark = NULL WHERE id = ?", (status, req_id))
    log_act(conn, f"Marked requisition #{req_id} as {status}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='requisitions', success_msg=f"Requisition has been {status.lower()}!"))

@app.route('/reject_requisition', methods=['POST'])
def reject_requisition():
    if not session.get('logged_in') or not perm('requisitions', 'approve'):
        return _deny()
    req_id = to_int(request.form.get('req_id'), 0)
    remark = (request.form.get('remark') or '').strip()

    if not remark and load_settings().get('reject_remark_required', True):
        return redirect(url_for('dashboard', tab='requisitions', success_msg="Error: A remark is required to reject a requisition!"))

    conn = sqlite3.connect(DB_NAME)
    row = conn.execute("SELECT id FROM requisitions WHERE id = ?", (req_id,)).fetchone()
    if not row:
        conn.close()
        return redirect(url_for('dashboard', tab='requisitions', success_msg="Requisition not found!"))

    conn.execute("UPDATE requisitions SET status = 'Rejected', remark = ? WHERE id = ?", (remark, req_id))
    log_act(conn, f"Rejected requisition #{req_id} with remark: {remark}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='requisitions', success_msg=f"Requisition #{req_id} has been rejected!"))

# ---------------------------------------------------------------------------
# Reports (printable on A4 paper / pad)
# ---------------------------------------------------------------------------
MONTH_RE = re.compile(r'^\d{4}-\d{2}$')

REPORT_PAGE = """
<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }} - {{ month_label }}</title>
<style>
  @page { size: A4; margin: 14mm 12mm; }
  * { box-sizing: border-box; }
  body { font-family: 'Segoe UI', Tahoma, Arial, sans-serif; background:#f1f5f9; margin:0; padding:20px; color:#1e293b; }
  .toolbar { max-width:900px; margin:0 auto 14px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  .toolbar form { display:flex; gap:8px; align-items:center; margin:0; }
  .toolbar input[type=month]{ padding:8px 10px; border:1px solid #cbd5e1; border-radius:6px; }
  .btn { background:#2563EB; color:#fff; border:none; padding:9px 18px; border-radius:6px; font-size:14px; cursor:pointer; text-decoration:none; display:inline-block; }
  .btn.gray { background:#64748b; }
  .btn.green { background:#059669; }
  .sheet { max-width:900px; margin:auto; background:#fff; padding:32px 36px; border:1px solid #cbd5e1; border-radius:6px; }
  .head { display:flex; justify-content:space-between; align-items:flex-start; border-bottom:3px solid #2563EB; padding-bottom:14px; margin-bottom:16px; }
  .company { font-size:26px; font-weight:800; letter-spacing:1px; }
  .sub { font-size:12px; color:#64748b; text-align:right; line-height:1.6; }
  .rtitle { text-align:center; font-size:18px; font-weight:700; text-transform:uppercase; letter-spacing:1px; margin:6px 0 4px; }
  .rmonth { text-align:center; color:#475569; font-size:14px; margin-bottom:18px; }
  .cards { display:flex; flex-wrap:wrap; gap:10px; margin-bottom:18px; }
  .card { flex:1 1 140px; border:1px solid #cbd5e1; border-left:4px solid #2563EB; border-radius:6px; padding:10px 12px; background:#f8fafc; }
  .card .v { font-size:20px; font-weight:800; }
  .card .l { font-size:11px; color:#64748b; text-transform:uppercase; letter-spacing:.5px; }
  h3 { font-size:14px; margin:20px 0 8px; padding-bottom:4px; border-bottom:1px solid #cbd5e1; color:#1e293b; }
  table { width:100%; border-collapse:collapse; font-size:12.5px; margin-bottom:6px; }
  th, td { border:1px solid #cbd5e1; padding:6px 8px; text-align:left; vertical-align:top; }
  th { background:#f1f5f9; }
  tr { page-break-inside:avoid; }
  thead { display:table-header-group; }
  .empty { color:#64748b; font-style:italic; padding:8px 0; }
  .note { font-size:11.5px; color:#64748b; margin:6px 0; }
  .sign { display:flex; justify-content:space-between; margin-top:70px; }
  .sign div { text-align:center; width:200px; border-top:1px solid #333; padding-top:5px; font-size:13px; font-weight:600; }
  .foot { display:flex; justify-content:space-between; margin-top:28px; padding-top:10px; border-top:1px solid #cbd5e1; font-size:11.5px; color:#64748b; }

  @page { size: A4; margin: 0; }
  .pad-bg { display: none; }
  .pad-top, .pad-bot { height: 0; }
  table.pad-wrap { width: 100%; border-collapse: collapse; }
  table.pad-wrap > thead, table.pad-wrap > tfoot { display: table-header-group; }
  table.pad-wrap > tfoot { display: table-footer-group; }
  table.pad-wrap > tbody > tr > td, table.pad-wrap > thead > tr > td, table.pad-wrap > tfoot > tr > td { border: none; padding: 0; background: transparent; }
  @media print {
    body { background:#fff; padding:0; }
    .toolbar { display:none; }
    .sheet { border:none; padding:0; max-width:none; border-radius:0; }

    * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    html { margin: 0 !important; padding: 0 !important; background: #fff !important; } body { margin: 0 !important; padding: 0 !important; background: transparent !important; } .sheet, .print-container { background: transparent !important; }
    .pad-bg { display: block; position: fixed; left: 0; top: 0; width: 210mm; height: 297mm; z-index: -1; }
    .pad-bg img { width: 100%; height: 100%; display: block; }
    .pad-top { height: 58mm; }
    .pad-bot { height: 32mm; }
    table.pad-wrap { width: 210mm; }
    table.pad-wrap > tbody > tr > td { padding: 0 15mm !important; }
    .print-container .header .company-title, .sheet .head .company { display: none; }
  }
</style></head>
<body>
<div class="toolbar">
  <a class="btn gray" href="/dashboard?tab=reports">← Back to Reports</a>
  {% if use_month %}
  <form method="GET"><label>Month: <input type="month" name="month" value="{{ month }}"></label><button class="btn" type="submit">Show</button></form>
  {% endif %}
  <button class="btn green" onclick="window.print()">🖨️ Print</button>
</div>
<div class="pad-bg"><img src="/letterhead.jpg" alt=""></div>
<table class="pad-wrap"><thead><tr><td><div class="pad-top"></div></td></tr></thead><tfoot><tr><td><div class="pad-bot"></div></td></tr></tfoot><tbody><tr><td>
<div class="sheet">
  <div class="head">
    <div class="company">{{ company }}</div>
    <div class="sub"><div>{{ print_header }}</div><div>Generated: {{ generated }}</div><div>By: {{ prepared_by }}</div></div>
  </div>
  <div class="rtitle">{{ title }}</div>
  <div class="rmonth">{{ month_label }}</div>
  {% if cards %}<div class="cards">{% for l, v in cards %}<div class="card"><div class="v">{{ v }}</div><div class="l">{{ l }}</div></div>{% endfor %}</div>{% endif %}
  {% for s in sections %}
    <h3>{{ s.heading }}</h3>
    {% if s.rows %}
    <table><thead><tr>{% for h in s.headers %}<th>{{ h }}</th>{% endfor %}</tr></thead>
    <tbody>{% for r in s.rows %}<tr>{% for c in r %}<td>{{ c }}</td>{% endfor %}</tr>{% endfor %}</tbody></table>
    {% else %}<div class="empty">No data found.</div>{% endif %}
    {% if s.note %}<div class="note">{{ s.note }}</div>{% endif %}
  {% endfor %}
  {% if show_prepared or show_approved %}
  <div class="sign">
    {% if show_prepared %}<div>Prepared By</div>{% else %}<span></span>{% endif %}
    {% if show_approved %}<div>Approved By</div>{% else %}<span></span>{% endif %}
  </div>
  {% endif %}
  <div class="foot"><div>{{ company }} Management System</div><div>{{ print_footer }}</div></div>
</div>
</td></tr></tbody></table>
</body></html>
"""


@app.route('/report/<kind>')
def report_view(kind):
    if not session.get('logged_in') or not perm('reports', 'view'):
        return _deny()
    if kind == 'fund_report' and not perm('fund', 'view'):
        return "You do not have permission to open the Fund report.", 403
    meta = {k: (ic, title) for k, ic, title, _ in REPORT_META}
    if kind not in meta:
        return "Report not found", 404

    import datetime
    month = (request.args.get('month') or '').strip()
    if not MONTH_RE.match(month):
        month = datetime.date.today().strftime('%Y-%m')
    try:
        month_label = datetime.datetime.strptime(month, '%Y-%m').strftime('%B %Y')
    except ValueError:
        month = datetime.date.today().strftime('%Y-%m')
        month_label = datetime.date.today().strftime('%B %Y')

    st = load_settings()
    cur = str(st.get('currency_symbol', '৳'))
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    cards, sections, use_month = [], [], True
    title = meta[kind][1]

    if kind == 'mobile_bill':
        emps = conn.execute("SELECT * FROM employees WHERE substr(created_date,1,7) <= ? ORDER BY name", (month,)).fetchall()
        tb = sum(e['balance'] or 0 for e in emps); tu = sum(e['used'] or 0 for e in emps)
        bills = conn.execute("SELECT * FROM requisitions WHERE substr(created_date,1,7)=? AND lower(type) LIKE '%phone bill%' ORDER BY id", (month,)).fetchall()
        if is_hr():
            upd = conn.execute("SELECT timestamp, action FROM activity_logs WHERE substr(timestamp,1,7)=? AND action LIKE 'Updated balance%' ORDER BY id", (month,)).fetchall()
        else:
            upd = conn.execute("SELECT timestamp, action FROM activity_logs WHERE substr(timestamp,1,7)=? AND action LIKE 'Updated balance%' AND actor_key=? ORDER BY id", (month, session.get('actor_key') or '-')).fetchall()
        cards = [('Members', len(emps)), ('Total Balance', f"{cur}{tb}"), ('Total Used', f"{cur}{tu}"),
                 ('Bill Requests', len(bills)), ('Approved', len([b for b in bills if b['status'] == 'Approved']))]
        sections.append({'heading': '1. Member-wise Mobile Bill', 'headers': ['#', 'Name', 'Mobile', 'Operator', 'Designation', 'Balance', 'Used'],
                         'rows': [[i, e['name'], e['phone'], e['operator'], e['designation'], f"{cur}{e['balance'] or 0}", f"{cur}{e['used'] or 0}"] for i, e in enumerate(emps, 1)],
                         'note': 'Balance and Used are the current figures for each member registered up to this month.'})
        ops = {}
        for e in emps:
            o = ops.setdefault(e['operator'], [0, 0, 0]); o[0] += 1; o[1] += e['balance'] or 0; o[2] += e['used'] or 0
        sections.append({'heading': '2. Operator Summary', 'headers': ['Operator', 'Members', 'Balance', 'Used'],
                         'rows': [[k, v[0], f"{cur}{v[1]}", f"{cur}{v[2]}"] for k, v in sorted(ops.items())]})
        sections.append({'heading': '3. Phone Bill Requisitions (this month)', 'headers': ['ID', 'Member', 'Details', 'Status', 'Date'],
                         'rows': [[b['id'], b['emp_name'], b['details'], b['status'], b['created_date']] for b in bills]})
        sections.append({'heading': '4. Balance Updates (this month)', 'headers': ['Date & Time', 'Action'],
                         'rows': [[u['timestamp'], u['action']] for u in upd]})

    elif kind == 'requisition_stats':
        reqs = conn.execute("SELECT * FROM requisitions WHERE substr(created_date,1,7)=? ORDER BY id", (month,)).fetchall()
        cnt = lambda s: len([r for r in reqs if r['status'] == s])
        total = len(reqs); ap = cnt('Approved')
        cards = [('Total', total), ('Approved', ap), ('Pending', cnt('Pending')), ('Rejected', cnt('Rejected')),
                 ('Approval Rate', f"{(ap * 100 // total) if total else 0}%")]
        types = {}
        for r in reqs:
            d = types.setdefault(r['type'], {'Approved': 0, 'Pending': 0, 'Rejected': 0, 'n': 0})
            d['n'] += 1
            if r['status'] in d: d[r['status']] += 1
        sections.append({'heading': '1. Type-wise Statistics', 'headers': ['Type', 'Total', 'Approved', 'Pending', 'Rejected'],
                         'rows': [[k, v['n'], v['Approved'], v['Pending'], v['Rejected']] for k, v in sorted(types.items())]})
        per = {}
        for r in reqs:
            d = per.setdefault(r['emp_name'], [0, 0, 0, 0]); d[0] += 1
            if r['status'] == 'Approved': d[1] += 1
            elif r['status'] == 'Pending': d[2] += 1
            elif r['status'] == 'Rejected': d[3] += 1
        sections.append({'heading': '2. Member-wise Statistics', 'headers': ['Member', 'Total', 'Approved', 'Pending', 'Rejected'],
                         'rows': [[k] + v for k, v in sorted(per.items())]})
        sections.append({'heading': '3. All Requisitions', 'headers': ['ID', 'Member', 'Type', 'Details', 'Status', 'Date', 'Remark'],
                         'rows': [[r['id'], r['emp_name'], r['type'], r['details'], r['status'], r['created_date'], r['remark'] or '-'] for r in reqs]})

    elif kind == 'user_report':
        users = conn.execute("SELECT * FROM app_users ORDER BY id").fetchall()
        new_u = [u for u in users if (u['created_at'] or '')[:7] == month]
        emp_n = conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        cards = [('System Users', len(users)), ('Active', len([u for u in users if u['status'] == 'Active'])),
                 ('Pending', len([u for u in users if u['status'] == 'Pending'])),
                 ('New This Month', len(new_u)), ('Members (employees)', emp_n)]
        roles = {}
        for u in users:
            roles.setdefault(u['role'], [0, 0, 0]); roles[u['role']][0] += 1
            if u['status'] == 'Active': roles[u['role']][1] += 1
            else: roles[u['role']][2] += 1
        sections.append({'heading': '1. Role Summary', 'headers': ['Role', 'Total', 'Active', 'Other / Pending'],
                         'rows': [[k] + v for k, v in sorted(roles.items())]})
        sections.append({'heading': '2. User List', 'headers': ['#', 'Name', 'User ID', 'Email', 'Role', 'Status', 'Created', 'Approved By'],
                         'rows': [[i, u['full_name'], u['user_id'], u['email'] or '-', u['role'], u['status'], (u['created_at'] or '')[:10], u['approved_by'] or '-'] for i, u in enumerate(users, 1)]})
        sections.append({'heading': '3. New Users (this month)', 'headers': ['Name', 'User ID', 'Role', 'Status', 'Created'],
                         'rows': [[u['full_name'], u['user_id'], u['role'], u['status'], (u['created_at'] or '')[:10]] for u in new_u]})

    elif kind == 'balance_report':
        use_month = False
        month_label = 'As of ' + datetime.date.today().strftime('%d %B %Y')
        emps = conn.execute("SELECT * FROM employees ORDER BY operator, name").fetchall()
        limit = to_int(st.get('low_balance_limit', 100), 100)
        low = [e for e in emps if (e['balance'] or 0) <= limit]
        cards = [('Members', len(emps)), ('Total Balance', f"{cur}{sum(e['balance'] or 0 for e in emps)}"),
                 ('Total Used', f"{cur}{sum(e['used'] or 0 for e in emps)}"), (f'Low Balance (≤{limit})', len(low))]
        ops = {}
        for e in emps:
            o = ops.setdefault(e['operator'], [0, 0, 0]); o[0] += 1; o[1] += e['balance'] or 0; o[2] += e['used'] or 0
        sections.append({'heading': '1. Operator-wise Summary', 'headers': ['Operator', 'Members', 'Balance', 'Used'],
                         'rows': [[k, v[0], f"{cur}{v[1]}", f"{cur}{v[2]}"] for k, v in sorted(ops.items())]})
        sections.append({'heading': '2. Low Balance Members', 'headers': ['Name', 'Mobile', 'Operator', 'Balance'],
                         'rows': [[e['name'], e['phone'], e['operator'], f"{cur}{e['balance'] or 0}"] for e in low]})

    elif kind == 'activity_report':
        _hr_rep = is_hr()
        if _hr_rep:
            logs = conn.execute("SELECT * FROM activity_logs WHERE substr(timestamp,1,7)=? ORDER BY id DESC LIMIT 1000", (month,)).fetchall()
        else:
            logs = conn.execute("SELECT * FROM activity_logs WHERE substr(timestamp,1,7)=? AND actor_key=? ORDER BY id DESC LIMIT 1000", (month, session.get('actor_key') or '-')).fetchall()
        days = {}
        for l in logs: days[(l['timestamp'] or '')[:10]] = days.get((l['timestamp'] or '')[:10], 0) + 1
        cards = [('Total Activities', len(logs)), ('Active Days', len(days))]
        if _hr_rep:
            sections.append({'heading': '1. Activity Log', 'headers': ['Date & Time', 'User', 'Action'],
                             'rows': [[l['timestamp'], l['actor_name'] or '-', l['action']] for l in logs],
                             'note': 'Shows up to the latest 1000 entries of the month.'})
        else:
            sections.append({'heading': '1. My Activity Log', 'headers': ['Date & Time', 'Action'],
                             'rows': [[l['timestamp'], l['action']] for l in logs],
                             'note': 'Shows only your own activities (up to the latest 1000 entries of the month).'})

    elif kind == 'fund_report':
        frows = conn.execute("SELECT * FROM fund_ledger ORDER BY entry_date, id").fetchall()
        before = [r for r in frows if (r['entry_date'] or '')[:7] < month]
        mon = [r for r in frows if (r['entry_date'] or '')[:7] == month]
        _sum = lambda L, k: sum(r['amount'] for r in L if r['kind'] == k)
        opening = _sum(before, 'in') - _sum(before, 'out')
        f_in, f_out = _sum(mon, 'in'), _sum(mon, 'out')
        closing = opening + f_in - f_out
        cards = [('Opening Balance', f"{cur}{opening}"), ('Fund Received', f"{cur}{f_in}"),
                 ('Fund Spent', f"{cur}{f_out}"), ('Closing Balance', f"{cur}{closing}")]
        sections.append({'heading': '1. Fund Transactions (this month)', 'headers': ['Date', 'Type', 'Amount', 'Source / Purpose', 'Note', 'Entered By'],
                         'rows': [[r['entry_date'], 'Received' if r['kind'] == 'in' else 'Spent', f"{cur}{r['amount']}", r['source'] or '-', r['note'] or '', r['created_by_name'] or '-'] for r in mon]})
        by_src = {}
        for r in mon:
            d = by_src.setdefault(r['source'] or '-', [0, 0])
            d[0 if r['kind'] == 'in' else 1] += r['amount']
        sections.append({'heading': '2. Received / Spent by Source (this month)', 'headers': ['Source / Purpose', 'Received', 'Spent'],
                         'rows': [[k, f"{cur}{v[0]}", f"{cur}{v[1]}"] for k, v in sorted(by_src.items())]})
        months, run = {}, 0
        for r in frows:
            m_ = (r['entry_date'] or '')[:7]
            d = months.setdefault(m_, [0, 0])
            d[0 if r['kind'] == 'in' else 1] += r['amount']
        summary = []
        for m_ in sorted(months):
            run += months[m_][0] - months[m_][1]
            summary.append([m_, f"{cur}{months[m_][0]}", f"{cur}{months[m_][1]}", f"{cur}{months[m_][0] - months[m_][1]}", f"{cur}{run}"])
        sections.append({'heading': '3. Month-wise Summary (all months)', 'headers': ['Month', 'Received', 'Spent', 'Net', 'Closing Balance'],
                         'rows': summary,
                         'note': 'Member recharges (balance increases) are recorded automatically as Spent. Received amounts are added from Settings > Fund Management.'})
    conn.close()

    return render_template_string(
        REPORT_PAGE, title=title, month=month, month_label=month_label, use_month=use_month,
        company=st.get('company_name', 'OpsNexus'), print_header=st.get('print_header', 'Official Company Report'),
        print_footer=st.get('print_footer', 'System Generated Report'),
        show_prepared=st.get('show_prepared_by', True), show_approved=st.get('show_approved_by', True),
        generated=datetime.datetime.now().strftime('%d-%m-%Y %H:%M'), prepared_by=session.get('name', ''),
        cards=cards, sections=sections)


# ===========================================================================
# ACCESS CONTROL page (owner only)
# ===========================================================================
_AC_ROLE_META = {'Admin': ('#fb7185', '🛡️'), 'HR': ('#22d3ee', '🧑‍💼'), 'Member': ('#34d399', '👤')}

AC_CSS = '<style>\n.ac-wrap{color:var(--d-text,#1e293b)}\n.ac-roles{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:18px;margin-bottom:26px}\n.ac-role{display:flex;align-items:center;gap:14px;padding:16px 18px;position:relative;overflow:visible;animation:acIn .5s ease backwards}\n.ac-role::before{content:"";position:absolute;left:0;top:10px;bottom:10px;width:4px;border-radius:4px;background:var(--c);box-shadow:0 0 14px var(--c)}\n.ac-ring{--p:0;width:58px;height:58px;border-radius:50%;flex:none;display:flex;align-items:center;justify-content:center;background:conic-gradient(var(--c) calc(var(--p)*1%),color-mix(in srgb,var(--d-text,#1e293b) 14%,transparent) 0);position:relative;transition:background .3s;filter:drop-shadow(0 4px 6px color-mix(in srgb,var(--c) 45%,transparent))}\n.ac-ring::after{content:"";position:absolute;inset:6px;border-radius:50%;background:var(--d-surf,#fff);box-shadow:inset 0 2px 4px rgba(0,0,0,.18)}\n.ac-ring span{position:relative;z-index:1;font-size:12px;font-weight:800;color:var(--d-text,#1e293b)}\n.ac-rname{font-size:15px;font-weight:800;color:var(--d-text,#1e293b)}\n.ac-rsub{font-size:12px;color:var(--d-muted,#64748b);margin-top:3px;line-height:1.45}\n.ac-owner{--c:#fbbf24}\n.ac-owner .ac-ring{background:conic-gradient(#fbbf24 100%,color-mix(in srgb,var(--d-text,#1e293b) 14%,transparent) 0)}\n.ac-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:22px}\n.ac-mod{padding:18px;animation:acIn .55s ease backwards}\n.ac-mhead{display:flex;align-items:center;gap:12px;margin-bottom:14px}\n.ac-mico{width:44px;height:44px;border-radius:13px;display:flex;align-items:center;justify-content:center;font-size:21px;flex:none;background:linear-gradient(145deg,var(--d-soft,#eff6ff),var(--d-surf2,#f8fafc));border:1px solid var(--d-bord,#e2e8f0);box-shadow:0 4px 0 var(--d-edge,#94a3b8),inset 0 1px 0 var(--d-hi,#fff)}\n.ac-mtitle{font-size:15px;font-weight:800;color:var(--d-text,#1e293b)}\n.ac-mdesc{font-size:12px;color:var(--d-muted,#64748b);margin-top:2px}\n.ac-mcount{margin-left:auto;font-size:11px;font-weight:800;color:var(--d-acc,#2563eb);background:var(--d-soft,#eff6ff);border:1px solid var(--d-glow,#93c5fd);padding:4px 10px;border-radius:12px;white-space:nowrap;box-shadow:0 2px 0 var(--d-edge,#94a3b8)}\n.ac-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;padding:12px 0;border-top:1px dashed var(--d-bord,#e2e8f0)}\n.ac-rl{width:74px;flex:none;font-size:12.5px;font-weight:800;color:var(--d-text2,#475569);display:flex;align-items:center;gap:7px}\n.ac-rl i{width:9px;height:9px;border-radius:50%;background:var(--c);box-shadow:0 0 8px var(--c)}\n.ac-chips{display:flex;flex-wrap:wrap;gap:9px;flex:1}\n.ac-chip{position:relative;cursor:pointer;user-select:none}\n.ac-chip input{position:absolute;opacity:0;pointer-events:none}\n.ac-chip span{display:inline-flex;align-items:center;gap:6px;padding:6px 12px;border-radius:10px;font-size:12px;font-weight:700;color:var(--d-muted,#64748b);background:linear-gradient(180deg,var(--d-surf,#fff),var(--d-surf2,#f8fafc));border:1px solid var(--d-bord,#e2e8f0);box-shadow:0 3px 0 var(--d-edge,#94a3b8),inset 0 1px 0 var(--d-hi,#fff);transition:transform .12s,box-shadow .12s,background .18s,color .18s}\n.ac-chip span::before{content:"";width:7px;height:7px;border-radius:50%;background:var(--d-muted,#94a3b8);opacity:.6;transition:all .18s}\n.ac-chip:hover span{transform:translateY(-1px);color:var(--d-text,#1e293b)}\n.ac-chip input:checked+span{color:var(--d-on,#fff);background:linear-gradient(180deg,color-mix(in srgb,var(--d-acc,#2563eb) 78%,#fff),var(--d-acc,#2563eb));border-color:var(--d-acc,#2563eb);box-shadow:0 3px 0 var(--d-hov,#1d4ed8),0 0 18px -2px var(--d-glow,#60a5fa),inset 0 1px 0 rgba(255,255,255,.35)}\n.ac-chip input:checked+span::before{background:#fff;opacity:1;box-shadow:0 0 8px #fff}\n.ac-chip:active span{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge,#94a3b8)}\n.ac-chip input:checked:active+span,.ac-chip:active input:checked+span{box-shadow:0 1px 0 var(--d-hov,#1d4ed8)}\n.ac-chip input:focus-visible+span{outline:2px solid var(--d-acc,#2563eb);outline-offset:2px}\n.ac-all{flex:none;background:linear-gradient(180deg,var(--d-surf,#fff),var(--d-surf2,#f8fafc))!important;color:var(--d-acc,#2563eb)!important;border:1px solid var(--d-bord,#e2e8f0)!important;border-radius:9px;padding:5px 10px!important;font-size:11px!important;font-weight:800;cursor:pointer;box-shadow:0 3px 0 var(--d-edge,#94a3b8)}\n.ac-all:hover{background:var(--d-soft,#eff6ff)!important}\n.ac-all:active{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge,#94a3b8)}\n.ac-bar{position:sticky;bottom:14px;z-index:30;margin-top:26px;display:flex;align-items:center;gap:12px;flex-wrap:wrap;padding:14px 18px;border-radius:16px;background:color-mix(in srgb,var(--d-surf,#fff) 92%,transparent);border:1px solid var(--d-bord,#e2e8f0);backdrop-filter:blur(8px);box-shadow:inset 0 1px 0 var(--d-hi,#fff),0 5px 0 var(--d-edge,#94a3b8),0 24px 40px -14px var(--d-sh,rgba(0,0,0,.4))}\n.ac-bar .ac-msg{font-size:12.5px;color:var(--d-muted,#64748b);flex:1;min-width:200px}\n.ac-bar.dirty .ac-msg{color:#d97706;font-weight:700}\n.ac-bar.dirty .ac-msg::before{content:"● ";animation:acBlink 1.2s infinite}\n.ac-save{font-weight:800!important;padding:11px 24px!important;font-size:14px!important}\n.ac-reset{background:linear-gradient(180deg,var(--d-surf,#fff),var(--d-surf2,#f8fafc))!important;color:#e11d48!important;border:1px solid color-mix(in srgb,#e11d48 45%,var(--d-bord,#e2e8f0))!important;border-radius:10px;padding:10px 16px!important;font-size:13px!important;font-weight:800;box-shadow:0 4px 0 var(--d-edge,#94a3b8);cursor:pointer}\n.ac-reset:hover{background:color-mix(in srgb,#e11d48 10%,var(--d-surf,#fff))!important}\n.ac-reset:active{transform:translateY(3px);box-shadow:0 1px 0 var(--d-edge,#94a3b8)}\n.ac-note{margin-top:18px;font-size:12px;color:var(--d-muted,#64748b);line-height:1.6}\n@keyframes acBlink{50%{opacity:.25}}\n@keyframes acIn{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}\n@media (prefers-reduced-motion:reduce){.ac-wrap *,.ac-wrap *::before,.ac-wrap *::after{animation:none!important}}\n@media(max-width:560px){.ac-grid{grid-template-columns:1fr}.ac-rl{width:100%}}\n</style>'

AC_JS = '<script>\n(function(){\n  var form=document.getElementById(\'acForm\'); if(!form) return;\n  var bar=document.getElementById(\'acBar\'), dirty=false, submitting=false;\n  function refresh(){\n    document.querySelectorAll(\'.ac-role[data-role]\').forEach(function(card){\n      var r=card.getAttribute(\'data-role\');\n      var all=form.querySelectorAll(\'input[data-role="\'+r+\'"]\');\n      var on=form.querySelectorAll(\'input[data-role="\'+r+\'"]:checked\');\n      var p=all.length?Math.round(on.length*100/all.length):0;\n      card.querySelector(\'.ac-ring\').style.setProperty(\'--p\',p);\n      card.querySelector(\'.ac-ring span\').textContent=p+\'%\';\n      card.querySelector(\'.ac-en\').textContent=on.length;\n    });\n    document.querySelectorAll(\'.ac-mod\').forEach(function(m){\n      var all=m.querySelectorAll(\'input[type=checkbox]\'), on=m.querySelectorAll(\'input[type=checkbox]:checked\');\n      m.querySelector(\'.ac-mcount\').textContent=on.length+\' / \'+all.length+\' allowed\';\n    });\n  }\n  /* "View" is the key of every module: any other action needs View, and no View = nothing else */\n  function enforce(row, changed){\n    var view=row.querySelector(\'input[data-act="view"]\'); if(!view) return;\n    var others=row.querySelectorAll(\'input[type=checkbox]:not([data-act="view"])\');\n    if(changed && changed!==view && changed.checked && !view.checked) view.checked=true;\n    if(!view.checked) others.forEach(function(b){b.checked=false;});\n  }\n  function markDirty(){dirty=true; bar.classList.add(\'dirty\'); document.getElementById(\'acMsg\').textContent=\'Unsaved changes - press Save Access Control to apply.\'; refresh();}\n  form.addEventListener(\'change\',function(e){\n    var row=e.target.closest&&e.target.closest(\'.ac-row\'); if(row) enforce(row,e.target);\n    markDirty();\n  });\n  window.acRow=function(btn){\n    var row=btn.closest(\'.ac-row\'), boxes=row.querySelectorAll(\'input[type=checkbox]\');\n    var turnOn=Array.prototype.some.call(boxes,function(b){return !b.checked;});\n    boxes.forEach(function(b){b.checked=turnOn;});\n    markDirty();\n  };\n  form.addEventListener(\'submit\',function(){submitting=true;});\n  window.addEventListener(\'beforeunload\',function(e){if(dirty&&!submitting){e.preventDefault();e.returnValue=\'\';}});\n  refresh();\n})();\n</script>'


def build_access_page():
    perms = load_perms()
    counts = {r: 0 for r in PERM_ROLES}
    try:
        c = sqlite3.connect(DB_NAME)
        for r, n in c.execute("SELECT role, COUNT(*) FROM app_users GROUP BY role").fetchall():
            if r in counts:
                counts[r] = n
        c.close()
    except sqlite3.Error:
        pass
    total_each = sum(len(acts) for _k, _i, _t, _d, acts in PERM_MODULES)

    role_cards = ''
    for i, r in enumerate(PERM_ROLES):
        col, ic = _AC_ROLE_META[r]
        on = sum(1 for (rr, _m, _a), v in perms.items() if rr == r and v)
        pct = int(round(on * 100 / total_each)) if total_each else 0
        role_cards += (
            '<div class="ac-role d3-card d3-tilt" data-role="' + r + '" style="--c:' + col + ';animation-delay:' + str(i * 0.07) + 's">'
            '<div class="ac-ring" style="--p:' + str(pct) + '"><span>' + str(pct) + '%</span></div>'
            '<div><div class="ac-rname">' + ic + ' ' + r + '</div>'
            '<div class="ac-rsub">' + str(counts[r]) + ' user(s)<br><b class="ac-en">' + str(on) + '</b> / ' + str(total_each) + ' permissions on</div></div></div>')
    role_cards += (
        '<div class="ac-role ac-owner d3-card d3-tilt" style="animation-delay:.21s"><div class="ac-ring"><span>100%</span></div>'
        '<div><div class="ac-rname">👑 Owner (You)</div><div class="ac-rsub">Full access, always.<br>Cannot be locked out.</div></div></div>')

    mods = ''
    for mi, (key, icon, title, desc, acts) in enumerate(PERM_MODULES):
        rows = ''
        for r in PERM_ROLES:
            col = _AC_ROLE_META[r][0]
            chips = ''
            for a, label in acts:
                chk = ' checked' if perms.get((r, key, a)) else ''
                chips += ('<label class="ac-chip"><input type="checkbox" name="p__' + r + '__' + key + '__' + a + '" value="1" data-role="' + r + '" data-act="' + a + '"' + chk +
                          '><span>' + esc(label) + '</span></label>')
            rows += ('<div class="ac-row" style="--c:' + col + '"><div class="ac-rl"><i></i>' + r + '</div>'
                     '<div class="ac-chips">' + chips + '</div>'
                     '<button type="button" class="ac-all" onclick="acRow(this)" title="Allow / deny everything in this row">All</button></div>')
        mods += ('<div class="ac-mod d3-card d3-tilt" style="animation-delay:' + str(0.05 * mi) + 's">'
                 '<div class="ac-mhead"><div class="ac-mico">' + icon + '</div>'
                 '<div><div class="ac-mtitle">' + esc(title) + '</div><div class="ac-mdesc">' + esc(desc) + '</div></div>'
                 '<span class="ac-mcount">0 / 0 allowed</span></div>' + rows + '</div>')

    return (AC_CSS + '''
<div class="ac-wrap">
''' + d3_hero('🛡️', 'Access Control', 'Decide which role can open and use which module. Tap a key to switch a permission on (glowing) or off, then press <b>Save</b>. Changes apply to every Admin, HR and Member immediately.', 'System secured', True) + '''
  <div class="ac-roles">''' + role_cards + '''</div>
  <form method="POST" action="/access_control/save" id="acForm">
    <div class="ac-grid">''' + mods + '''</div>
    <div class="ac-bar" id="acBar">
      <div class="ac-msg" id="acMsg">All changes are saved. Only you (the owner) can change this page.</div>
      <button type="submit" class="ac-save">💾 Save Access Control</button>
      <button type="submit" class="ac-reset" formaction="/access_control/reset" formnovalidate onclick="return confirm('Reset every permission back to the original defaults?')">↺ Reset to defaults</button>
    </div>
  </form>
  <div class="ac-note">&#128274; The owner account always keeps full access. Only the owner can delete Admin / HR profiles - that is fixed and not part of this table. Fund boxes and everybody's activity log are visible to the HR role only.</div>
</div>''' + AC_JS)


@app.route('/access_control/save', methods=['POST'])
def access_control_save():
    if not is_owner():
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_NAME)
    for r in PERM_ROLES:
        for m, _ic, _ti, _de, acts in PERM_MODULES:
            ticked = {a: request.form.get('p__%s__%s__%s' % (r, m, a)) == '1' for a, _lb in acts}
            if any(v for a, v in ticked.items() if a != 'view'):
                ticked['view'] = True            # an action without View makes no sense -> View is switched on
            if not ticked.get('view'):
                ticked = {a: False for a in ticked}
            for a, _lb in acts:
                allowed = 1 if ticked[a] else 0
                conn.execute("INSERT INTO role_permissions (role,module,action,allowed) VALUES (?,?,?,?) "
                             "ON CONFLICT(role,module,action) DO UPDATE SET allowed=excluded.allowed", (r, m, a, allowed))
    log_act(conn, "Access control permissions updated")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='access', success_msg='Access control saved successfully. New permissions are active now.'))


@app.route('/access_control/reset', methods=['POST'])
def access_control_reset():
    if not is_owner():
        return redirect(url_for('login'))
    conn = sqlite3.connect(DB_NAME)
    conn.execute("DELETE FROM role_permissions")
    log_act(conn, "Access control permissions reset to defaults")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='access', success_msg='Access control reset to the original defaults.'))


# ===========================================================================
# FUND MANAGEMENT page (Settings > Fund Management)
# ===========================================================================
FM_CSS = '''<style>
.fm-hero{position:relative;overflow:hidden;border-radius:16px;padding:26px 28px;margin-bottom:20px;color:#fff;background:linear-gradient(135deg,var(--t-accent,#2563eb),#0891b2);box-shadow:0 18px 40px -18px rgba(37,99,235,.6)}
.fm-hero::after{content:"";position:absolute;right:-50px;top:-60px;width:220px;height:220px;border-radius:50%;background:radial-gradient(circle,rgba(255,255,255,.28),transparent 70%)}
.fm-hero .l{font-size:12px;letter-spacing:1.2px;text-transform:uppercase;opacity:.85;font-weight:700}
.fm-hero .v{font-size:38px;font-weight:800;margin:6px 0 14px;letter-spacing:.5px}
.fm-hero .v.neg{color:#fecaca}
.fm-mini{display:flex;gap:12px;flex-wrap:wrap;position:relative;z-index:1}
.fm-mini div{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.25);border-radius:10px;padding:8px 14px;font-size:12px}
.fm-mini b{display:block;font-size:16px;margin-top:2px}
.fm-hero a.fm-rep{position:relative;z-index:1;display:inline-block;margin-top:14px;background:#fff;color:#0f172a;text-decoration:none;font-weight:700;font-size:13px;padding:9px 16px;border-radius:8px}
.fm-form{display:grid;grid-template-columns:1fr 1fr 1.4fr 1fr;gap:12px;align-items:end}
.fm-form label{font-size:12px;font-weight:600;color:#64748b;display:block}
.fm-form .full{grid-column:1/-1}
.fm-in,.fm-out{display:inline-block;padding:3px 10px;border-radius:12px;font-size:11px;font-weight:700}
.fm-in{background:#dcfce7;color:#15803d}.fm-out{background:#fee2e2;color:#b91c1c}
@media(max-width:900px){.fm-form{grid-template-columns:1fr 1fr}}
@media(max-width:560px){.fm-form{grid-template-columns:1fr}}
</style>'''


def build_fund_page():
    if not perm('fund', 'view'):
        return '<div class="panel"><h3>Access denied</h3><p>You do not have permission to open Fund Management.</p></div>'
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    balance = fund_balance(conn)
    month = bd_now().strftime('%Y-%m')
    m_in = conn.execute("SELECT COALESCE(SUM(amount),0) FROM fund_ledger WHERE kind='in' AND substr(entry_date,1,7)=?", (month,)).fetchone()[0]
    m_out = conn.execute("SELECT COALESCE(SUM(amount),0) FROM fund_ledger WHERE kind='out' AND substr(entry_date,1,7)=?", (month,)).fetchone()[0]
    t_in = conn.execute("SELECT COALESCE(SUM(amount),0) FROM fund_ledger WHERE kind='in'").fetchone()[0]
    t_out = conn.execute("SELECT COALESCE(SUM(amount),0) FROM fund_ledger WHERE kind='out'").fetchone()[0]
    rows = conn.execute("SELECT * FROM fund_ledger ORDER BY entry_date DESC, id DESC LIMIT 100").fetchall()
    conn.close()

    body = ''
    for r in rows:
        is_in = r['kind'] == 'in'
        body += ('<tr><td>' + esc(r['entry_date']) + '</td>'
                 '<td><span class="' + ('fm-in">Received' if is_in else 'fm-out">Spent') + '</span></td>'
                 '<td style="font-weight:700;color:' + ('#16a34a' if is_in else '#dc2626') + '">' + ('+' if is_in else '-') + '৳' + str(r['amount']) + '</td>'
                 '<td>' + esc(r['source'] or '-') + '</td><td>' + esc(r['note'] or '') + '</td>'
                 '<td>' + esc(r['created_by_name'] or '-') + '</td></tr>')
    if not body:
        body = '<tr><td colspan="6" style="text-align:center;color:#64748b;padding:22px">No fund entry yet. Add your first fund amount above.</td></tr>'

    form_html = ''
    if perm('fund', 'add'):
        form_html = '''
<div class="panel">
  <h3 style="margin-top:0">➕ Add to Fund</h3>
  <form method="POST" action="/fund/add" class="fm-form">
    <div><label>Entry type</label><select name="kind"><option value="in">Fund In - money received</option><option value="out">Fund Out - money spent</option></select></div>
    <div><label>Amount (৳)</label><input type="number" name="amount" min="1" step="1" required placeholder="e.g. 50000"></div>
    <div><label>Source / purpose</label><input type="text" name="source" maxlength="120" placeholder="e.g. Company transfer, Cash, Bank"></div>
    <div><label>Date</label><input type="date" name="entry_date" value="''' + bd_now().strftime('%Y-%m-%d') + '''"></div>
    <div class="full"><label>Note (optional)</label><input type="text" name="note" maxlength="250" placeholder="Any extra detail"></div>
    <div class="full"><button type="submit">Save Entry</button>
    <span style="font-size:12px;color:#64748b;margin-left:10px">Every time a member balance is increased (recharge), the amount is automatically recorded as <b>Fund Out</b>.</span></div>
  </form>
</div>'''

    neg = ' neg' if balance < 0 else ''
    return (FM_CSS + '''
<div style="display:flex;align-items:center;gap:10px;margin-bottom:18px"><span style="font-size:25px">💼</span><div>
  <h2 style="margin:0;color:#1e293b">Fund Management</h2>
  <p style="margin:3px 0 0;color:#64748b;font-size:13px">How much money you hold in the fund, what came in and what went out.</p></div></div>
<div class="fm-hero">
  <div class="l">Total balance in fund</div>
  <div class="v''' + neg + '''">৳''' + str(balance) + '''</div>
  <div class="fm-mini">
    <div>This month received<b>৳''' + str(m_in) + '''</b></div>
    <div>This month spent<b>৳''' + str(m_out) + '''</b></div>
    <div>All-time received<b>৳''' + str(t_in) + '''</b></div>
    <div>All-time spent<b>৳''' + str(t_out) + '''</b></div>
  </div>
  <a class="fm-rep" href="/report/fund_report">📑 Open Fund Report (monthly)</a>
</div>''' + form_html + '''
<div class="panel">
  <h3 style="margin-top:0">🧾 Fund History <span style="font-weight:400;font-size:12px;color:#64748b">(latest 100 entries)</span></h3>
  <div style="overflow-x:auto"><table><thead><tr><th>Date</th><th>Type</th><th>Amount</th><th>Source / Purpose</th><th>Note</th><th>Entered by</th></tr></thead>
  <tbody>''' + body + '''</tbody></table></div>
</div>''')


@app.route('/fund/add', methods=['POST'])
def fund_add():
    if not session.get('logged_in') or not perm('fund', 'add'):
        return _deny()
    kind = 'out' if request.form.get('kind') == 'out' else 'in'
    amount = to_int(request.form.get('amount'), 0)
    source = (request.form.get('source') or '').strip()[:120]
    note = (request.form.get('note') or '').strip()[:250]
    entry_date = safe_date(request.form.get('entry_date')) or bd_now().strftime('%Y-%m-%d')
    if amount <= 0 or amount > 1000000000:
        return redirect(url_for('dashboard', tab='settings', section='fund', success_msg='Error: Please enter a valid amount greater than 0.'))
    if not source:
        source = 'Fund received' if kind == 'in' else 'Expense'
    conn = sqlite3.connect(DB_NAME)
    fund_record(conn, kind, amount, source, note, entry_date)
    log_act(conn, "Fund %s: ৳%d (%s)" % ('received' if kind == 'in' else 'spent', amount, source))
    balance = fund_balance(conn)
    conn.commit()
    conn.close()
    verb = 'received' if kind == 'in' else 'spent'
    return redirect(url_for('dashboard', tab='settings', section='fund',
                            success_msg='Fund updated: ৳%d %s. Current fund balance is ৳%d.' % (amount, verb, balance)))


_LETTERHEAD_BYTES = base64.b64decode(LETTERHEAD_B64)


@app.route('/letterhead.jpg')
def letterhead_img():
    """OpsNexus print pad (header / footer artwork used behind every printed report)."""
    return Response(_LETTERHEAD_BYTES, mimetype='image/jpeg', headers={'Cache-Control': 'public, max-age=86400'})


@app.route('/save_theme', methods=['POST'])
def save_theme():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    key = (request.form.get('theme') or '').strip()
    if key not in THEMES:
        return redirect(url_for('dashboard', tab='theme', success_msg='Invalid theme selected.'))
    set_user_theme(session.get('user') or session.get('user_id'), key)
    if request.headers.get('X-Requested-With') == 'fetch':
        return jsonify(ok=True, name=THEMES[key]['name'])
    return redirect(url_for('dashboard', tab='theme', success_msg='Theme changed to ' + THEMES[key]['name'] + '.'))

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

if __name__ == '__main__':
    # debug=True with host 0.0.0.0 exposes the Werkzeug debugger to the network.
    # Development-e chalate: set FLASK_DEBUG=1
    app.run(host='0.0.0.0', port=5000, debug=os.environ.get('FLASK_DEBUG') == '1')