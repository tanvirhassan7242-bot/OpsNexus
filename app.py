from flask import Flask, render_template, render_template_string, request, redirect, url_for, session, jsonify, g, has_request_context, Response
import base64
import binascii
import sqlite3
try:
    import importlib
    LETTERHEAD_B64 = getattr(importlib.import_module("letterhead_data"), "LETTERHEAD_B64", "")
except ImportError:
    LETTERHEAD_B64 = ""
from werkzeug.security import generate_password_hash, check_password_hash
import random
import secrets
import os
from dotenv import load_dotenv
load_dotenv()
import shutil
import tempfile
import re
import json
import html
from datetime import datetime as _DT, timedelta as _TD, timezone as _TZ
import io
import csv
import hashlib
import hmac
import time
import smtplib
import ssl
from email.message import EmailMessage
import requests
from concurrent.futures import ThreadPoolExecutor
from itsdangerous import URLSafeTimedSerializer
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn, nsdecls
from pptx.util import Inches as In, Pt
from flask import send_file

app = Flask(__name__)
# NOTE: Production-e environment variable diye set korben (SECRET_KEY, ADMIN_IDENTIFIER, ADMIN_PASSWORD)
app.secret_key = os.environ.get('SECRET_KEY', 'opsnexus_secret_key')
# Stateless OTP serializer - works on Vercel read-only filesystem
# Uses app.secret_key + 5-minute expiry for OTP signing
otp_serializer = URLSafeTimedSerializer(app.secret_key)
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


def recycle_delete_items(conn, item_ids):
    source_tables = {'User': 'app_users', 'Member': 'employees', 'Requisition': 'requisitions'}
    items = []
    for item_id in item_ids:
        item = conn.execute(
            "SELECT id,item_type,item_ref,item_title FROM recycle_bin WHERE id=?", (item_id,)
        ).fetchone()
        if not item:
            return None
        items.append(item)

    deleted_ids = []
    for item in items:
        source_table = source_tables.get(item['item_type'])
        if source_table and item['item_ref'] is not None:
            conn.execute(
                "DELETE FROM %s WHERE id=?" % source_table, (item['item_ref'],)
            )
        conn.execute("DELETE FROM recycle_bin WHERE id=?", (item['id'],))
        log_act(
            conn,
            f"{session.get('role') or 'HR'} permanently deleted {item['item_type']} "
            f"recycle-bin item #{item['id']}: {item['item_title'] or ''}"
        )
        deleted_ids.append(item['id'])
    return deleted_ids


@app.post('/recycle-bin/permanent-delete/<int:item_id>')
def recycle_permanent_delete(item_id):
    if not session.get('logged_in') or (session.get('role') != 'HR' and not is_owner()):
        return jsonify(error='Only HR or Super Admin can permanently delete recycle-bin items.'), 403
    expected_token = session.get('_recycle_delete_csrf')
    supplied_token = request.headers.get('X-CSRF-Token', '')
    if not expected_token or not secrets.compare_digest(supplied_token, expected_token):
        return jsonify(error='Security token expired. Refresh the Recycle Bin and try again.'), 403

    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        deleted_ids = recycle_delete_items(conn, [item_id])
        if deleted_ids is None:
            return jsonify(error='Recycle Bin item was not found.'), 404
        remaining = conn.execute("SELECT COUNT(*) FROM recycle_bin").fetchone()[0]
        conn.commit()
        response = jsonify(success=True, item_id=item_id, deleted_ids=deleted_ids, count=remaining)
        response.headers['Cache-Control'] = 'no-store'
        return response
    except sqlite3.Error:
        conn.rollback()
        app.logger.exception("Could not permanently delete recycle-bin item %s", item_id)
        return jsonify(error='Could not permanently delete this item. Please try again.'), 500
    finally:
        conn.close()


@app.post('/recycle-bin/bulk-delete')
def recycle_bulk_permanent_delete():
    if not session.get('logged_in') or (session.get('role') != 'HR' and not is_owner()):
        return jsonify(error='Only HR or Super Admin can permanently delete recycle-bin items.'), 403
    expected_token = session.get('_recycle_delete_csrf')
    supplied_token = request.headers.get('X-CSRF-Token', '')
    if not expected_token or not secrets.compare_digest(supplied_token, expected_token):
        return jsonify(error='Security token expired. Refresh the Recycle Bin and try again.'), 403

    payload = request.get_json(silent=True)
    requested_items = payload.get('items') if isinstance(payload, dict) else None
    if not isinstance(requested_items, list) or not requested_items or len(requested_items) > 500:
        return jsonify(error='Select between 1 and 500 Recycle Bin items to delete.'), 400
    item_ids = []
    seen_ids = set()
    for item in requested_items:
        item_id = item.get('id') if isinstance(item, dict) else None
        if isinstance(item_id, bool) or not isinstance(item_id, int) or item_id < 1:
            return jsonify(error='Each selected item must include a valid Recycle Bin ID.'), 400
        if item_id not in seen_ids:
            item_ids.append(item_id)
            seen_ids.add(item_id)

    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    try:
        deleted_ids = recycle_delete_items(conn, item_ids)
        if deleted_ids is None:
            conn.rollback()
            return jsonify(error='One or more selected Recycle Bin items were not found. Refresh and try again.'), 404
        remaining = conn.execute("SELECT COUNT(*) FROM recycle_bin").fetchone()[0]
        conn.commit()
        response = jsonify(
            success=True, deleted_ids=deleted_ids, deleted_count=len(deleted_ids), count=remaining
        )
        response.headers['Cache-Control'] = 'no-store'
        return response
    except sqlite3.Error:
        conn.rollback()
        app.logger.exception("Could not permanently delete selected Recycle Bin items")
        return jsonify(error='Could not permanently delete the selected items. Please try again.'), 500
    finally:
        conn.close()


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
    if not column_exists(cursor, 'employees', 'status'):
        cursor.execute("ALTER TABLE employees ADD COLUMN status TEXT NOT NULL DEFAULT 'Active'")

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
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS email_codes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL COLLATE NOCASE,
            code TEXT NOT NULL,
            purpose TEXT NOT NULL CHECK(purpose IN ('register','reset')),
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_email_codes_lookup ON email_codes(email,purpose,created_at)')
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
    conn.commit()
    conn.close()

init_db()
DEFAULT_SETTINGS={'company_name':'OpsNexus','currency_symbol':'৳','date_format':'DD-MM-YYYY','rows_per_page':'10','active_operators':['GP','Robi','Banglalink','Airtel','Teletalk'],'operator_prefixes':{'GP':'017,013','Robi':'018','Banglalink':'019,014','Airtel':'016','Teletalk':'015'},'default_balance':'0','min_balance':'0','max_balance':'100000','low_balance_limit':'100','designations':'Executive, Manager, Officer, Staff','allow_duplicate_phone':False,'default_member_status':'active','requisition_types':'Phone Bill Increase, Accessories, Others','reject_remark_required':True,'max_requisition_amount':'50000','approval_roles':['Admin','HR'],'otp_expiry':'5','session_timeout':'30','wrong_login_limit':'5','otp_login_enabled':True,'notifications_enabled':True,'requisition_notifications':True,'low_balance_notifications':True,'log_retention_days':'90','print_header':'Official Company Report','print_footer':'System Generated Report','show_prepared_by':True,'show_approved_by':True,'theme_mode':'light','admin_password':'','invoice_title':'','invoice_logo_text':'','invoice_header_text':'','invoice_address':'','invoice_phone':'','invoice_email':'','invoice_footer_note':'','invoice_page_size':'A4','invoice_orientation':'portrait','invoice_margin_top':'0','invoice_margin_right':'0','invoice_margin_bottom':'0','invoice_margin_left':'0'}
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


def _invoice_print_config(settings=None):
    settings = settings if isinstance(settings, dict) else load_settings()

    def text(key, fallback='', limit=500):
        value = settings.get(key, fallback)
        return (value if isinstance(value, str) else str(value or '')).strip()[:limit]

    def margin(key):
        raw = settings.get(key, DEFAULT_SETTINGS[key])
        try:
            value = float(raw)
        except (TypeError, ValueError):
            return DEFAULT_SETTINGS[key]
        if not 0 <= value <= 50:
            return DEFAULT_SETTINGS[key]
        return format(value, 'g')

    page_size = text('invoice_page_size', 'A4', 10)
    if page_size not in ('A4', 'Letter'):
        page_size = 'A4'
    orientation = text('invoice_orientation', 'portrait', 10)
    if orientation not in ('portrait', 'landscape'):
        orientation = 'portrait'
    title = text('invoice_title', '', 120) or text('company_name', 'OpsNexus', 120) or 'OpsNexus'
    logo_text = text('invoice_logo_text', '', 160)
    header_text = text('invoice_header_text', '', 200)
    address = text('invoice_address', '', 300)
    phone = text('invoice_phone', '', 50)
    email = text('invoice_email', '', 120)
    footer_note = text('invoice_footer_note', '', 500)
    return {
        'title': title,
        'logo_text': logo_text,
        'header_text': header_text,
        'address': address,
        'phone': phone,
        'email': email,
        'footer_note': footer_note,
        'page_size': page_size,
        'orientation': orientation,
        'margin_top': margin('invoice_margin_top'),
        'margin_right': margin('invoice_margin_right'),
        'margin_bottom': margin('invoice_margin_bottom'),
        'margin_left': margin('invoice_margin_left'),
        'margins': '%smm %smm %smm %smm' % (
            margin('invoice_margin_top'), margin('invoice_margin_right'),
            margin('invoice_margin_bottom'), margin('invoice_margin_left')),
        'custom_branding': bool(
            text('invoice_title') or logo_text or header_text or address or phone or email or footer_note),
    }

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
    'obsidian': _t('Obsidian',       'Dark obsidian + champagne gold', True,  '#0f172a', '#1e293b', '#1e293b', '#8B753A', '#8B753A', '#F8FAFC', '#E5C158', '#94a3b8', '#E5C158', '#D4A93E', '#2A2415', '#0b1220', onaccent='#1a1206'),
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

THEME_MOTIONS = {
    'default': 'themeShimmer', 'ocean': 'themeGridPulse', 'emerald': 'themeEmeraldWave',
    'violet': 'themeNebula', 'sunset': 'themeShimmer', 'rose': 'themeAuroraDrift',
    'midnight': 'themeGridPulse', 'charcoal': 'themeShimmer', 'forest': 'themeEmeraldWave',
    'aurora': 'themeAuroraDrift', 'indigo': 'themeGridPulse', 'teal': 'themeEmeraldWave',
    'sand': 'themeShimmer', 'slate': 'themeGridPulse', 'orchid': 'themeNebula',
    'obsidian': 'themeShimmer', 'deepsea': 'themeGridPulse', 'crimson': 'themeNebula',
    'espresso': 'themeShimmer', 'nord': 'themeGridPulse', 'opsnexus': 'themeEmeraldWave',
    'opsdark': 'themeEmeraldWave', 'sky': 'themeAuroraDrift', 'lime': 'themeEmeraldWave',
    'mint': 'themeEmeraldWave', 'lavender': 'themeAuroraDrift', 'peach': 'themeShimmer',
    'gold': 'themeShimmer', 'steel': 'themeGridPulse', 'coral': 'themeAuroraDrift',
    'graphite': 'themeGridPulse', 'plum': 'themeNebula', 'ink': 'themeGridPulse',
    'ember': 'themeShimmer', 'moss': 'themeEmeraldWave',
}

THEME_BACKGROUND_MOTIONS = {
    'default': 'champagne', 'ocean': 'cyber', 'emerald': 'emerald', 'violet': 'amethyst',
    'sunset': 'sunset', 'rose': 'sunset', 'midnight': 'cyber', 'charcoal': 'champagne',
    'forest': 'emerald', 'aurora': 'amethyst', 'indigo': 'cyber', 'teal': 'emerald',
    'sand': 'champagne', 'slate': 'cyber', 'orchid': 'amethyst', 'obsidian': 'champagne',
    'deepsea': 'cyber', 'crimson': 'sunset', 'espresso': 'champagne', 'nord': 'cyber',
    'opsnexus': 'cyber', 'opsdark': 'emerald', 'sky': 'cyber', 'lime': 'emerald',
    'mint': 'emerald', 'lavender': 'amethyst', 'peach': 'sunset', 'gold': 'champagne',
    'steel': 'cyber', 'coral': 'sunset', 'graphite': 'cyber', 'plum': 'amethyst',
    'ink': 'cyber', 'ember': 'sunset', 'moss': 'emerald',
}
THEME_BACKGROUND_PALETTES = {
    'champagne': ['#E5C158', '#F3D98B'],
    'emerald': ['#10B981', '#34D399'],
    'cyber': ['#38BDF8', '#0284C7'],
    'amethyst': ['#A855F7', '#C084FC'],
    'sunset': ['#F97316', '#EF4444'],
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

def _chart_palette(k, t):
    """Derive 5 chart colours from the active theme tokens so charts re-theme instantly."""
    bg = t.get('bg', '#ffffff')
    # lighten/darken helpers are not available here; pick safe contrasts from existing tokens
    acc = t.get('accent', '#2563eb')
    hov = t.get('hover', '#1d4ed8')
    txt = t.get('text', '#1e293b')
    muted = t.get('muted', '#64748b')
    soft = t.get('soft', '#eff6ff')
    hd = t.get('head', '#1e293b')
    surf = t.get('surface', '#ffffff')
    # If the theme is dark, prefer brighter chart colours on dark backgrounds
    if t.get('dark'):
        return [acc, '#4ade80', '#fbbf24', '#f472b6', '#22d3ee']
    # Light themes: use accent + derived hues that stay readable on light surfaces
    return [acc, '#059669', '#ca8a04', '#be123c', '#0891b2']

def _build_theme_css():
    P = ':where(html[data-theme]) '
    out = []
    # 1) variables for every theme
    for k, t in THEMES.items():
        chart = _chart_palette(k, t)
        accent = '#E5C158' if k == 'obsidian' else t['accent']
        secondary = '#F3D98B' if k == 'obsidian' else 'color-mix(in srgb,%s 65%%,white)' % accent
        glow = 'color-mix(in srgb,%s 45%%,transparent)' % accent
        banner = 'linear-gradient(135deg,color-mix(in srgb,%s 88%%,transparent),color-mix(in srgb,%s 76%%,transparent) 62%%,color-mix(in srgb,%s 82%%,transparent))' % (
            t['head'], accent, accent)
        out.append(
            'html[data-theme="%s"]{' % k +
            '--t-bg:%s;--t-surface:%s;--t-surface2:%s;--t-border:%s;--t-inborder:%s;' % (
                t['bg'], t['surface'], t['surface2'], t['border'], t['inborder']) +
            '--t-text:%s;--t-text2:%s;--t-muted:%s;--t-accent:%s;--t-hover:%s;--t-soft:%s;' % (
                t['text'], t['text2'], t['muted'], accent, t['hover'], t['soft']) +
            '--t-head:%s;--t-onaccent:%s;--t-input:%s;color-scheme:%s;' % (
                t['head'], t['onaccent'], t['inp'], 'dark' if t['dark'] else 'light') +
            '--accent-primary:%s;--accent-secondary:%s;--accent-border:color-mix(in srgb,%s 20%%,transparent);--banner-bg:%s;--banner-border:%s;' % (
                accent, secondary, accent, banner, accent) +
            '--kpi-primary:%s;--kpi-approved:#34d399;--kpi-pending:#fbbf24;--kpi-rejected:#fb7185;' % accent +
            '--glow-color:%s;--card-surface:linear-gradient(165deg,%s,%s);--theme-motion:%s;' % (
                glow, t['surface'], t['surface2'], THEME_MOTIONS.get(k, 'themeShimmer')) +
            '--bg:%s;--bg-surface:%s;--bg-surface2:%s;--border:%s;--border-in:%s;' % (
                t['bg'], t['surface'], t['surface2'], t['border'], t['inborder']) +
            '--text:%s;--text2:%s;--text-muted:%s;--accent:%s;--accent-hover:%s;--accent-soft:%s;' % (
                t['text'], t['text2'], t['muted'], accent, t['hover'], t['soft']) +
            '--primary:%s;--warning:%s;--pink:%s;--cyan:%s;--green:%s;--amber:%s;--purple:%s;' % (
                t.get('primary', t['hover']), t.get('warning', accent), t.get('pink', '#ec4899'),
                t.get('cyan', '#06b6d4'), t.get('green', '#10b981'), t.get('amber', '#f59e0b'),
                t.get('purple', '#8b5cf6')) +
            '--heading:%s;--onaccent:%s;--input:%s;--chart-1:%s;--chart-2:%s;--chart-3:%s;--chart-4:%s;--chart-5:%s}' % (
                t['head'], t['onaccent'], t['inp'], chart[0], chart[1], chart[2], chart[3], chart[4])
        )
    def rule(sels, body):
        out.append(P + ':is(' + sels + '){' + body + '}')
    # 2) page structure
    out.append(P + 'body{background:var(--t-bg)!important;color:var(--t-text)}')
    rule('.main-content', 'background:transparent!important')
    rule('.d3-hero,.banner,.page-banner', 'backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)')
    rule('.top-header,.panel,.metric-card,.users-card,.user-modal,.settings-form,.report-folder',
         'background:color-mix(in srgb,var(--t-surface) 10%,transparent)!important;border-color:var(--t-border)!important;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)')
    rule('.sidebar,.profile-dropdown',
         'background:color-mix(in srgb,var(--t-surface) 84%,transparent)!important;border-color:var(--t-border)!important;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px)')
    rule('.user-menu,.filter-dropdown-box,.dropdown-content',
         'background:var(--t-surface)!important;color:var(--t-text)!important;border-color:var(--t-border)!important;backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px)')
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
    rule('th,.users-table th', 'background:color-mix(in srgb,var(--t-surface2) 10%,transparent)!important;color:var(--t-text2)!important')
    rule('thead tr', 'background:color-mix(in srgb,var(--t-surface2) 10%,transparent)!important')
    rule('thead th,.users-table th', 'background:transparent!important;color:var(--t-text)!important;border-color:var(--accent-border)!important;box-shadow:none!important')
    rule('tbody tr', 'background:color-mix(in srgb,var(--t-surface) 10%,transparent)!important')
    rule('tbody td', 'background:transparent!important')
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
    out.append('''
html[data-theme] .section-header-bar{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:82px;margin:0 0 14px;padding:14px 18px;border:1px solid var(--t-border);border-radius:14px;background:color-mix(in srgb,var(--t-head) 10%,transparent);color:var(--t-text);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:none}
html[data-theme] .section-header-main{display:flex;align-items:center;gap:13px;min-width:0}
html[data-theme] .section-header-icon{display:grid;place-items:center;flex:0 0 42px;width:42px;height:42px;border:1px solid color-mix(in srgb,var(--t-accent) 28%,var(--t-border));border-radius:12px;background:color-mix(in srgb,var(--t-accent) 13%,var(--t-surface));color:var(--t-accent);font-size:20px}
html[data-theme] .section-header-title{margin:0;color:var(--t-text);font-size:20px;font-weight:700;line-height:1.2}
html[data-theme] .section-header-breadcrumb{display:flex;align-items:center;gap:7px;margin-top:5px;color:var(--t-muted);font-size:11px}
html[data-theme] .section-header-breadcrumb a{color:var(--t-muted);text-decoration:none}
html[data-theme] .section-header-breadcrumb a:hover{color:var(--t-accent)}
html[data-theme] .section-header-actions{display:flex;align-items:center;justify-content:flex-end;gap:10px;flex-wrap:wrap}
html[data-theme] .section-header-action{display:inline-flex;align-items:center;justify-content:center;gap:7px;min-height:36px;padding:8px 13px;border:1px solid var(--t-border)!important;border-radius:9px;background:var(--t-surface2)!important;color:var(--t-text)!important;box-shadow:none!important;font:inherit;font-size:13px;font-weight:650;text-decoration:none;white-space:nowrap;cursor:pointer}
html[data-theme] .section-header-action:hover{border-color:var(--t-accent)!important;color:var(--t-accent)!important;background:var(--t-surface)!important}
html[data-theme] .section-header-action.is-primary{border-color:var(--t-accent)!important;background:var(--t-accent)!important;color:var(--t-onaccent)!important}
html[data-theme] .section-header-action.is-primary:hover{background:var(--t-hover)!important;color:var(--t-onaccent)!important}
html[data-theme] .section-header-bar .live-indicator{display:inline-flex;align-items:center;gap:7px;color:var(--t-text2);font-size:12px;white-space:nowrap}
html[data-theme] .section-header-bar .live-indicator:before{content:"";width:8px;height:8px;border-radius:50%;background:#22c55e;box-shadow:0 0 0 3px color-mix(in srgb,#22c55e 16%,transparent);animation:dashboard-live-pulse 1.7s ease-in-out infinite}
html[data-theme] .section-header-bar .live-indicator.is-error:before{background:#ef4444;box-shadow:none;animation:none}
html[data-theme] .section-kpi-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px;margin:0 0 16px}
html[data-theme] .section-kpi-card{--kpi-tone:var(--kpi-primary);display:flex;align-items:center;gap:12px;min-width:0;min-height:88px;padding:13px 15px;border:1px solid color-mix(in srgb,var(--kpi-tone) 28%,var(--t-border));border-radius:12px;background:color-mix(in srgb,var(--t-surface) 10%,transparent);color:var(--t-text);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:none;transition:transform .18s ease,border-color .18s ease;animation:section-kpi-enter .42s both;animation-delay:calc(var(--kpi-index,0)*65ms)}
html[data-theme] .section-kpi-card[data-tone="approved"]{--kpi-tone:var(--kpi-approved)}
html[data-theme] .section-kpi-card[data-tone="pending"]{--kpi-tone:var(--kpi-pending)}
html[data-theme] .section-kpi-card[data-tone="rejected"]{--kpi-tone:var(--kpi-rejected)}
html[data-theme] .section-kpi-card:hover{transform:translateY(-1px);border-color:color-mix(in srgb,var(--kpi-tone) 55%,var(--t-border))}
html[data-theme] .section-kpi-icon{display:grid;place-items:center;flex:0 0 38px;width:38px;height:38px;border:1px solid color-mix(in srgb,var(--kpi-tone) 22%,transparent);border-radius:10px;background:color-mix(in srgb,var(--kpi-tone) 13%,transparent);color:var(--kpi-tone);font-size:17px}
html[data-theme] .section-kpi-copy{display:grid;gap:3px;min-width:0}
html[data-theme] .section-kpi-label{overflow:hidden;color:var(--t-muted);font-size:11px;font-weight:650;letter-spacing:.04em;text-overflow:ellipsis;text-transform:uppercase;white-space:nowrap}
html[data-theme] .section-kpi-value{color:var(--t-text);font-size:23px;font-weight:750;line-height:1.15;font-variant-numeric:tabular-nums}
@keyframes section-kpi-enter{from{opacity:0;transform:translateY(7px)}to{opacity:1;transform:translateY(0)}}
html[data-theme] .section-kpi-grid+.section-kpi-grid{margin-top:0}
html[data-theme] .d3-page table thead tr{background:color-mix(in srgb,var(--t-surface2) 10%,transparent)!important;box-shadow:none!important}
html[data-theme] .d3-page table thead th{background:transparent!important;color:var(--t-text)!important;border-color:var(--accent-border)!important;box-shadow:none!important}
html[data-theme] .d3-page table tbody tr{background:color-mix(in srgb,var(--t-surface) 10%,transparent)!important;box-shadow:none!important}
html[data-theme] .d3-page table tbody td{background:transparent!important;color:var(--t-text)!important;box-shadow:none!important}
html[data-theme] .d3-page .report-table tbody tr:nth-child(even){background:transparent!important}
html[data-theme] .d3-page :is(.member-action-trigger,.user-dots,.dropbtn){box-shadow:none!important;filter:none!important}
@media(max-width:900px){html[data-theme] .section-kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:600px){html[data-theme] .section-header-bar{align-items:flex-start;flex-wrap:wrap;padding:13px}.section-header-actions{width:100%;justify-content:flex-start!important}html[data-theme] .section-kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}html[data-theme] .section-kpi-card{min-height:78px;padding:10px}.section-kpi-icon{flex-basis:32px!important;width:32px!important;height:32px!important}.section-kpi-value{font-size:20px!important}}
@media(prefers-reduced-motion:reduce){html[data-theme] .section-kpi-card{animation:none!important;transition:none!important}}
''')
    return '<style id="themeCss">' + '\n'.join(out) + '</style>'

THEME_CSS = _build_theme_css()
_D3_DARK = ','.join('[data-theme="%s"]' % k for k, t in THEMES.items() if t['dark'])
D3_CSS = '<style id="d3Css">\n.d3-page{--d-acc:var(--t-accent,#2563eb);--d-hov:var(--t-hover,#1d4ed8);--d-surf:var(--t-surface,#fff);--d-surf2:var(--t-surface2,#f8fafc);--d-bord:var(--t-border,#e2e8f0);--d-text:var(--t-text,#1e293b);--d-text2:var(--t-text2,#475569);--d-muted:var(--t-muted,#64748b);--d-soft:var(--t-soft,#eff6ff);--d-head:var(--t-head,#1e293b);--d-on:var(--t-onaccent,#fff);\n--d-edge:color-mix(in srgb,var(--d-bord) 70%,#000);--d-glow:color-mix(in srgb,var(--d-acc) 50%,transparent);--d-hi:rgba(255,255,255,.9);--d-sh:rgba(15,23,42,.24);color:var(--d-text)}\nhtml:is(__DARK__) .d3-page{--d-hi:rgba(255,255,255,.09);--d-sh:rgba(0,0,0,.65);--d-edge:color-mix(in srgb,var(--d-bord) 50%,#000)}\n\n/* ---------- hero banner ---------- */\n.d3-hero{position:relative;overflow:hidden;border-radius:18px;padding:24px 28px;margin-bottom:24px;color:#fff;\nbackground:linear-gradient(135deg,var(--d-head),color-mix(in srgb,var(--d-acc) 40%,var(--d-head)) 62%,color-mix(in srgb,var(--d-acc) 68%,var(--d-head)));\nborder:1px solid color-mix(in srgb,var(--d-acc) 45%,transparent);\nbox-shadow:inset 0 1px 0 rgba(255,255,255,.2),0 7px 0 -1px color-mix(in srgb,var(--d-head) 65%,#000),0 28px 40px -22px var(--d-sh)}\n.d3-hero::before{content:"";position:absolute;inset:0;background-image:linear-gradient(rgba(255,255,255,.08) 1px,transparent 1px),linear-gradient(90deg,rgba(255,255,255,.08) 1px,transparent 1px);background-size:34px 34px;-webkit-mask-image:linear-gradient(90deg,transparent,#000 78%);mask-image:linear-gradient(90deg,transparent,#000 78%);animation:d3Grid 22s linear infinite}\n.d3-hero::after{content:"";position:absolute;right:-70px;top:-90px;width:270px;height:270px;border-radius:50%;background:radial-gradient(circle,color-mix(in srgb,var(--d-acc) 70%,#fff) 0,transparent 68%);opacity:.5;animation:d3Pulse 5s ease-in-out infinite}\n.d3-hero-in{position:relative;z-index:1;display:flex;align-items:center;gap:18px;flex-wrap:wrap;perspective:600px}\n.d3-ico{width:58px;height:58px;border-radius:17px;display:flex;align-items:center;justify-content:center;font-size:29px;flex:none;\nbackground:linear-gradient(145deg,rgba(255,255,255,.28),rgba(255,255,255,.06));border:1px solid rgba(255,255,255,.4);\nbox-shadow:0 6px 0 rgba(0,0,0,.35),0 0 26px var(--d-glow),inset 0 1px 0 rgba(255,255,255,.45);transform:rotateX(12deg) rotateY(-14deg);animation:d3Float 4s ease-in-out infinite}\nhtml .d3-hero h2{margin:0;font-size:23px;color:#fff!important;letter-spacing:.3px;text-shadow:0 2px 0 rgba(0,0,0,.25)}\nhtml .d3-hero p{margin:5px 0 0;font-size:13px;color:rgba(255,255,255,.78)!important;max-width:640px;line-height:1.5}\nhtml .d3-hero p b{color:#fff}\n.d3-badge{margin-left:auto;display:flex;align-items:center;gap:8px;font-size:11.5px;font-weight:800;letter-spacing:1px;text-transform:uppercase;color:#fff;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.38);padding:7px 14px;border-radius:20px;box-shadow:0 3px 0 rgba(0,0,0,.28),inset 0 1px 0 rgba(255,255,255,.3)}\n.d3-badge i{width:8px;height:8px;border-radius:50%;background:#4ade80;box-shadow:0 0 10px #4ade80;animation:d3Blink 1.4s infinite}\n\n/* ---------- 3D slabs (cards / panels) ---------- */\nhtml .d3-page :is(.d3-card,.panel,.users-card,.settings-form,.metric-card,.report-folder){\nbackground:linear-gradient(165deg,var(--d-surf),var(--d-surf2))!important;border:1px solid var(--d-bord)!important;border-radius:16px!important;color:var(--d-text);\nbox-shadow:inset 0 1px 0 var(--d-hi),0 5px 0 var(--d-edge),0 26px 34px -20px var(--d-sh)!important}\nhtml .d3-page :is(.metric-card,.report-folder){transition:transform .2s ease,box-shadow .25s ease}\nhtml .d3-page .metric-card:hover{transform:translateY(-3px)}\n.d3-tilt{animation-fill-mode:backwards!important;transform-style:preserve-3d;transition:transform .16s ease-out,box-shadow .25s ease;will-change:transform}\n.d3-tilt .rf-icon,.d3-tilt .ac-mico,.d3-tilt .ac-ring{transform:translateZ(26px)}\nhtml .d3-page .report-folder:hover{box-shadow:inset 0 1px 0 var(--d-hi),0 8px 0 var(--d-edge),0 34px 40px -20px var(--d-sh),0 0 0 2px var(--d-glow)!important}\nhtml .d3-page .rf-icon{filter:drop-shadow(0 8px 6px var(--d-sh))}\nhtml .d3-page .rf-num{box-shadow:0 3px 0 rgba(0,0,0,.28)}\nhtml .d3-page :is(.metric-icon){box-shadow:0 4px 0 rgba(0,0,0,.18),inset 0 1px 0 rgba(255,255,255,.5)}\n\n/* ---------- toolbars ---------- */\nhtml .d3-page :is(.d3-toolbar,.users-toolbar){display:flex;justify-content:flex-end;align-items:center;gap:10px;padding:12px 18px!important;margin-bottom:24px!important;border-radius:16px!important;\nbackground:var(--d-surf)!important;border:1px solid var(--accent-border);box-shadow:none}\n.d3-toolbar>div{display:flex;gap:10px;align-items:center;flex-wrap:wrap}\n\n/* ---------- 3D buttons ---------- */\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn){\nbackground:linear-gradient(180deg,color-mix(in srgb,var(--d-acc) 82%,#fff),var(--d-acc))!important;color:var(--d-on)!important;border:0;border-radius:10px;\nbox-shadow:0 4px 0 var(--d-hov),0 12px 18px -8px var(--d-glow);transition:transform .12s ease,box-shadow .12s ease,filter .15s}\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn):hover{filter:brightness(1.07);transform:translateY(-1px)}\nhtml .d3-page :is(button:not([style*="background"]),.d3-toolbar a,.d3-toolbar button):not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn):active{transform:translateY(3px);box-shadow:0 1px 0 var(--d-hov)}\nhtml .d3-page .btn-danger{background:linear-gradient(180deg,#f87171,#dc2626)!important;color:#fff!important;box-shadow:0 4px 0 #991b1b,0 12px 18px -8px rgba(220,38,38,.5)}\nhtml .d3-page :is(.user-cancel-btn){background:linear-gradient(180deg,var(--d-surf),var(--d-surf2))!important;color:var(--d-text2)!important;box-shadow:0 4px 0 var(--d-edge);border:1px solid var(--d-bord)!important;border-radius:10px}\nhtml .d3-page :is(.dropbtn,.user-dots){border-radius:9px;box-shadow:0 3px 0 var(--d-edge)}\nhtml .d3-page :is(.dropbtn,.user-dots):active{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge)}\n\n/* ---------- 3D table rows ---------- */\nhtml .d3-page table{border-collapse:separate!important;border-spacing:0 10px!important}\nhtml .d3-page thead th{background:linear-gradient(180deg,var(--d-surf),var(--d-surf2))!important;color:var(--d-text2)!important;border:1px solid var(--d-bord)!important;border-left:0!important;border-right:0!important;box-shadow:0 3px 0 var(--d-edge);text-transform:uppercase;font-size:11.5px;letter-spacing:.6px}\nhtml .d3-page thead th:first-child{border-left:1px solid var(--d-bord)!important;border-radius:12px 0 0 12px}\nhtml .d3-page thead th:last-child{border-right:1px solid var(--d-bord)!important;border-radius:0 12px 12px 0}\nhtml .d3-page tbody td{background:var(--d-surf)!important;border:0!important;border-top:1px solid var(--d-bord)!important;border-bottom:1px solid var(--d-bord)!important;box-shadow:0 4px 0 var(--d-edge);transition:background .15s}\nhtml .d3-page tbody td:first-child{border-left:1px solid var(--d-bord)!important;border-radius:12px 0 0 12px}\nhtml .d3-page tbody td:last-child{border-right:1px solid var(--d-bord)!important;border-radius:0 12px 12px 0}\nhtml .d3-page tbody tr{transition:transform .15s ease}\nhtml .d3-page tbody tr:hover{transform:translateY(-2px)}\nhtml .d3-page tbody tr:hover td{background:var(--d-soft)!important}\n\n/* ---------- inputs / settings ---------- */\nhtml .d3-page :is(input:not([type=checkbox]):not([type=radio]),select,textarea){border-radius:10px;box-shadow:inset 0 2px 4px rgba(0,0,0,.12),0 1px 0 var(--d-hi)}\nhtml .d3-page .settings-form h3{padding-bottom:12px;border-bottom:2px solid var(--d-bord)}\nhtml .d3-page .settings-extra a{display:inline-block;padding:8px 14px;border-radius:10px;font-weight:700;text-decoration:none;color:var(--d-acc);background:linear-gradient(180deg,var(--d-surf),var(--d-surf2));border:1px solid var(--d-bord);box-shadow:0 3px 0 var(--d-edge);margin:0 6px 6px 0}\nhtml .d3-page .settings-extra a:active{transform:translateY(2px);box-shadow:0 1px 0 var(--d-edge)}\n\n\n/* ---------- modals / popups / forms : 3D layers ---------- */\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div,html .d3-page .user-modal,html .d3-page #addMemberModal,html .d3-page .filter-dropdown-box{\nbackground:linear-gradient(165deg,var(--d-surf),var(--d-surf2))!important;border:1px solid var(--d-bord)!important;border-radius:20px!important;\nbox-shadow:inset 0 1px 0 var(--d-hi),0 8px 0 var(--d-edge),0 44px 60px -22px rgba(0,0,0,.6)!important}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div,html .d3-page .user-modal{animation:d3ModalIn .38s cubic-bezier(.2,.9,.3,1.15) backwards;transform-origin:50% 100%}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal,.user-modal-backdrop){backdrop-filter:blur(5px);-webkit-backdrop-filter:blur(5px)}\nhtml .d3-page #addMemberModal{border-radius:16px!important;box-shadow:inset 0 1px 0 var(--d-hi),0 5px 0 var(--d-edge),0 26px 34px -20px var(--d-sh)!important}\nhtml .d3-page .user-modal-head{background:linear-gradient(180deg,var(--d-surf2),transparent);border-bottom:2px solid var(--d-bord)!important}\nhtml .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div h3{padding-bottom:10px;border-bottom:2px solid var(--d-bord)}\nhtml .d3-page :is(.dropdown-content,.user-menu){border-radius:12px!important;box-shadow:0 4px 0 var(--d-edge),0 22px 30px -10px var(--d-sh)!important}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close){border-radius:10px;box-shadow:0 4px 0 rgba(0,0,0,.3),0 12px 16px -8px rgba(0,0,0,.35);transition:transform .12s,box-shadow .12s,filter .15s}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close):hover{filter:brightness(1.08);transform:translateY(-1px)}\nhtml .d3-page :is(button,a)[style*="background"]:not(.user-dots):not(.dropbtn):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.d3-toolbar *):not(.user-modal-close):active{transform:translateY(3px);box-shadow:0 1px 0 rgba(0,0,0,.3)}\nhtml .d3-page .badge{box-shadow:0 2px 0 rgba(0,0,0,.18);border-radius:20px}\n/* SweetAlert popups (they live outside the page, so they read the theme variables directly) */\nhtml .swal2-popup{background:linear-gradient(165deg,var(--t-surface,#fff),var(--t-surface2,#f8fafc))!important;border:1px solid var(--t-border,#e2e8f0)!important;border-radius:22px!important;\nbox-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 8px 0 color-mix(in srgb,var(--t-border,#cbd5e1) 65%,#000),0 44px 60px -22px rgba(0,0,0,.6)!important;animation:d3ModalIn .38s cubic-bezier(.2,.9,.3,1.15) backwards}\nhtml .swal2-styled{border-radius:10px!important;box-shadow:0 4px 0 rgba(0,0,0,.3)!important;transition:transform .12s,box-shadow .12s!important}\nhtml .swal2-styled:active{transform:translateY(3px)!important;box-shadow:0 1px 0 rgba(0,0,0,.3)!important}\n@keyframes d3ModalIn{from{opacity:0;transform:perspective(900px) rotateX(16deg) translateY(34px) scale(.93)}to{opacity:1;transform:none}}\n\n@keyframes d3Grid{to{background-position:34px 34px,34px 34px}}\n@keyframes d3Pulse{50%{transform:scale(1.16);opacity:.32}}\n@keyframes d3Float{50%{transform:rotateX(12deg) rotateY(-14deg) translateY(-5px)}}\n@keyframes d3Blink{50%{opacity:.25}}\n@media (prefers-reduced-motion:reduce){.d3-page *,.d3-page *::before,.d3-page *::after{animation:none!important;transition:none!important}}\n@media(max-width:600px){.d3-hero{padding:18px}.d3-badge{margin-left:0}}\n</style>'.replace('__DARK__', _D3_DARK)
D3_JS = "<script>(function(){\nif(window.__d3tilt)return;window.__d3tilt=1;\nvar mq=function(q){return window.matchMedia&&window.matchMedia(q).matches};\nif(mq('(prefers-reduced-motion:reduce)')||mq('(hover:none)'))return;\ndocument.addEventListener('mousemove',function(e){\n  var el=e.target.closest?e.target.closest('.d3-tilt'):null; if(!el)return;\n  var r=el.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;\n  el.style.transform='perspective(900px) rotateX('+(-y*6).toFixed(2)+'deg) rotateY('+(x*8).toFixed(2)+'deg) translateY(-4px)';\n},{passive:true});\ndocument.addEventListener('mouseout',function(e){\n  var el=e.target.closest?e.target.closest('.d3-tilt'):null;\n  if(el&&!el.contains(e.relatedTarget))el.style.transform='';\n});\n})();</script>"


D3_BRAND_HERO_CSS = '''<style id="d3BrandHeroCss">
html .d3-page .d3-hero{
  color:var(--accent-secondary)!important;
  background:var(--banner-bg)!important;
  border:1px solid var(--banner-border)!important;
  box-shadow:inset 0 1px 0 color-mix(in srgb,var(--accent-secondary) 24%,transparent),0 7px 0 -1px var(--t-head),0 28px 40px -22px var(--d-sh)!important;
}
html .d3-page .d3-hero::before{
  background-image:linear-gradient(color-mix(in srgb,var(--accent-secondary) 12%,transparent) 1px,transparent 1px),linear-gradient(90deg,color-mix(in srgb,var(--accent-secondary) 12%,transparent) 1px,transparent 1px);
}
html .d3-page .d3-hero::after{background:radial-gradient(circle,var(--glow-color) 0%,transparent 68%)}
html .d3-page .d3-hero h2{color:var(--accent-secondary)!important}
html .d3-page .d3-hero p{color:color-mix(in srgb,var(--accent-secondary) 82%,transparent)!important}
html .d3-page .d3-hero p b{color:var(--t-text)!important}
html .d3-page .d3-hero .d3-ico{
  color:var(--accent-secondary);
  background:linear-gradient(145deg,color-mix(in srgb,var(--accent-secondary) 26%,transparent),color-mix(in srgb,var(--accent-primary) 6%,transparent));
  border:1px solid color-mix(in srgb,var(--accent-secondary) 65%,transparent);
  box-shadow:0 6px 0 rgba(0,0,0,.35),0 0 26px var(--glow-color),inset 0 1px 0 color-mix(in srgb,var(--accent-secondary) 40%,transparent);
}
html .d3-page .d3-hero .d3-badge{color:var(--accent-secondary);background:color-mix(in srgb,var(--accent-primary) 12%,transparent);border-color:color-mix(in srgb,var(--accent-secondary) 50%,transparent)}
html .d3-page .d3-hero .d3-badge i{background:var(--accent-primary);box-shadow:0 0 10px var(--glow-color)}
html .d3-page .d3-hero .d3-toolbar{
  margin-left:auto;
  margin-bottom:0!important;
  padding:0!important;
  border:0!important;
  background:transparent!important;
  box-shadow:none!important;
}
html .d3-page .d3-hero .d3-toolbar a,
html .d3-page .d3-hero .d3-toolbar button{
  padding:10px 16px;
  border:1px solid var(--accent-border)!important;
  border-radius:9px;
  background:var(--t-surface2)!important;
  color:var(--accent-secondary)!important;
  font-weight:700;
  text-decoration:none;
  box-shadow:none!important;
}
html #addMemberBannerButton{
  background:var(--t-surface2)!important;
  color:var(--accent-secondary)!important;
  border:1px solid var(--accent-border)!important;
  box-shadow:none!important;
}
</style>'''

D3_THEME_MOTION_CSS = '''<style id="d3ThemeMotionCss">
html .d3-page{--d-acc:var(--accent-primary,var(--t-accent));--d-glow:var(--glow-color);--d-surf:var(--t-surface)}
html .d3-page .d3-hero{background:var(--banner-bg)!important;border-color:var(--banner-border)!important}
html .d3-page .d3-hero::before{animation:var(--theme-motion,themeShimmer) 14s ease-in-out infinite;will-change:transform,opacity}
html .d3-page .d3-hero::after{background:radial-gradient(circle,var(--glow-color) 0%,transparent 68%)!important;will-change:transform,opacity}
html .d3-page :is(.d3-card,.panel,.users-card,.settings-form,.metric-card,.report-folder){background:color-mix(in srgb,var(--d-surf) 10%,transparent)!important;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
html .d3-page thead tr{background:color-mix(in srgb,var(--d-surf2) 10%,transparent)!important}
html .d3-page thead th{background:transparent!important;color:var(--d-text)!important;border-color:var(--accent-border)!important;box-shadow:none!important}
html .d3-page tbody tr{background:color-mix(in srgb,var(--d-surf) 10%,transparent)!important;transition:background .15s ease}
html .d3-page tbody td{background:transparent!important;color:var(--d-text)!important;border-top:1px solid var(--accent-border)!important;border-bottom:1px solid var(--accent-border)!important;box-shadow:none!important;backdrop-filter:none;-webkit-backdrop-filter:none}
html .d3-page tbody td:first-child{border-left:1px solid var(--accent-border)!important}
html .d3-page tbody td:last-child{border-right:1px solid var(--accent-border)!important}
html .d3-page tbody tr:hover{background:var(--d-surf2)!important;transform:none!important}
html .d3-page tbody tr:hover td{background:transparent!important}
html[data-theme] .d3-page :is(.d3-toolbar a,#addMemberBannerButton){background:var(--d-surf2)!important;color:var(--accent-secondary)!important;border:1px solid var(--accent-border)!important;box-shadow:none!important}
html[data-theme] .d3-page button{box-shadow:none!important}
html[data-theme] .d3-page button:not(.btn-danger):not(.user-modal-close):not(.member-action-trigger):not(.member-action-portal button):not(.user-menu button){background:var(--d-acc)!important}
html[data-theme] .d3-page.d3-p-employees .members-table .member-action-trigger:not(.user-dots):not(.dropbtn):not(.user-modal-close):not(.ac-all):not(.ac-reset):not(.user-menu button):not(.user-cancel-btn){background:var(--d-surf2)!important;color:var(--accent-secondary)!important;border:1px solid var(--accent-border)!important}
html[data-theme] .d3-page :is(.btn-danger){box-shadow:none!important}
html[data-theme] .d3-page :is(button,a)[style*="background"]{box-shadow:none!important}
html .d3-page .d3-hero{backdrop-filter:blur(14px);-webkit-backdrop-filter:blur(14px)}
html[data-theme] .d3-page.d3-p-employees .d3-hero{background:color-mix(in srgb,var(--d-surf) 84%,transparent)!important;border:1px solid var(--accent-border)!important;box-shadow:none!important}
html[data-theme] .d3-page.d3-p-employees .d3-hero::before,html[data-theme] .d3-page.d3-p-employees .d3-hero::after{content:none!important;display:none!important;animation:none!important;background:none!important;box-shadow:none!important}
@keyframes themeShimmer{0%,100%{transform:translate3d(-4%,0,0) skewX(-5deg);opacity:.2}50%{transform:translate3d(4%,0,0) skewX(5deg);opacity:.56}}
@keyframes themeGridPulse{0%,100%{transform:scale(1);opacity:.18}50%{transform:scale(1.035);opacity:.46}}
@keyframes themeAuroraDrift{0%,100%{transform:translate3d(-1.5%,1%,0) rotate(-.6deg);opacity:.2}50%{transform:translate3d(1.5%,-1%,0) rotate(.6deg);opacity:.52}}
@keyframes themeEmeraldWave{0%,100%{transform:translate3d(0,1.2%,0) skewY(-.5deg);opacity:.18}50%{transform:translate3d(0,-1.2%,0) skewY(.5deg);opacity:.5}}
@keyframes themeNebula{0%,100%{transform:scale(.99) rotate(-.8deg);opacity:.22}50%{transform:scale(1.04) rotate(.8deg);opacity:.56}}
@media(prefers-reduced-motion:reduce){html .d3-page .d3-hero::before,html .d3-page .d3-hero::after{animation:none!important;will-change:auto}}
html[data-theme] .d3-page :is(#editBalanceModal,#addReqModal,#editReqModal)>div,
html[data-theme] .d3-page .user-modal,html[data-theme] .d3-page #addMemberModal,
html[data-theme] .d3-page .filter-dropdown-box{background:color-mix(in srgb,var(--t-surface) 10%,transparent)!important;backdrop-filter:blur(8px)!important;-webkit-backdrop-filter:blur(8px)!important;box-shadow:none!important}
html[data-theme] .d3-page :is(.d3-toolbar,.users-toolbar){background:color-mix(in srgb,var(--t-surface) 10%,transparent)!important;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
</style>'''

THEME_LIVE_BG_JS = r'''<script>
(function(){
  var config = __LIVE_CONFIG__;
  function init(){
    if(document.querySelector('.login-body'))return;
    var canvas=document.getElementById('theme-live-bg');
    if(!canvas)return;
    var ctx=canvas.getContext('2d',{alpha:true});
    if(!ctx)return;
    var width=0,height=0,dpr=1,motion='',accent='#E5C158',secondary='#F3D98B';
    var particles=[],frame=0,last=0,reduced=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    function rgba(hex,alpha){
      var value=parseInt(hex.slice(1),16);
      return 'rgba('+((value>>16)&255)+','+((value>>8)&255)+','+(value&255)+','+alpha+')';
    }
    function resize(){
      dpr=Math.min(window.devicePixelRatio||1,1.5);
      width=window.innerWidth;height=window.innerHeight;
      canvas.width=Math.round(width*dpr);canvas.height=Math.round(height*dpr);
      ctx.setTransform(dpr,0,0,dpr,0,0);
    }
    function resetParticles(){
      var count=motion==='amethyst'?88:motion==='emerald'?34:motion==='sunset'?62:68;
      particles=[];
      for(var i=0;i<count;i++)particles.push({
        x:Math.random()*width,y:Math.random()*height,r:.7+Math.random()*1.8,
        speed:.12+Math.random()*.42,phase:Math.random()*Math.PI*2,
        drift:(Math.random()-.5)*.24,life:Math.random()
      });
    }
    function applyTheme(){
      var key=document.documentElement.getAttribute('data-theme')||'default';
      var next=config.motions[key]||'champagne',colors=config.palettes[next]||config.palettes.champagne;
      accent=colors[0];secondary=colors[1];
      if(next!==motion){motion=next;resetParticles();}
      if(reduced)draw(performance.now());
    }
    function draw(timestamp){
      if(!width||!height)return;
      var t=timestamp*.001,dt=last?Math.min((timestamp-last)*.06,2):1;
      last=timestamp;ctx.clearRect(0,0,width,height);
      if(motion==='champagne'){
        var sweep=((t*.045)%1.5)-.25;
        ctx.save();ctx.translate(width*sweep,height*.42);ctx.rotate(-.27);
        var ribbon=ctx.createLinearGradient(-width*.18,0,width*.18,0);
        ribbon.addColorStop(0,rgba(accent,0));
        ribbon.addColorStop(.5,rgba(secondary,.12));
        ribbon.addColorStop(1,rgba(accent,0));
        ctx.fillStyle=ribbon;ctx.fillRect(-width*.18,-height,width*.36,height*2);ctx.restore();
      }else if(motion==='emerald'){
        for(var w=0;w<4;w++){
          ctx.beginPath();
          for(var x=0;x<=width;x+=Math.max(14,width/70)){
            var y=height*(.35+w*.14)+Math.sin(x*.006+t*.7+w)*22+Math.sin(x*.002-t*.38+w)*20;
            if(x===0)ctx.moveTo(x,y);else ctx.lineTo(x,y);
          }
          ctx.strokeStyle=rgba(accent,.06+w*.018);ctx.lineWidth=1.5;ctx.stroke();
          for(var node=0;node<3;node++){
            var nx=((node/3+t*.035+w*.17)%1)*width;
            var ny=height*(.35+w*.14)+Math.sin(nx*.006+t*.7+w)*22+Math.sin(nx*.002-t*.38+w)*20;
            ctx.beginPath();ctx.arc(nx,ny,2,0,Math.PI*2);ctx.fillStyle=rgba(secondary,.62);ctx.fill();
          }
        }
      }else if(motion==='cyber'){
        var horizon=height*.38;
        ctx.strokeStyle=rgba(accent,.13);ctx.lineWidth=1;
        for(var v=-9;v<=9;v++){
          ctx.beginPath();ctx.moveTo(width*.5+v*3,horizon);ctx.lineTo(width*.5+v*width*.09,height*1.08);ctx.stroke();
        }
        for(var h=0;h<12;h++){
          var progress=((h/12+(t*.055)%1)%1),y=horizon+(height-horizon)*progress*progress;
          ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(width,y);ctx.stroke();
        }
      }else if(motion==='amethyst'){
        var orbs=[[.22,.28,.19,.34],[.76,.36,.15,.27],[.53,.82,.22,.28],[.9,.78,.13,.2]];
        for(var o=0;o<orbs.length;o++){
          var orb=orbs[o],ox=width*(orb[0]+Math.sin(t*.16+o)*.035),oy=height*(orb[1]+Math.cos(t*.19+o)*.04);
          var radius=Math.min(width,height)*orb[2],og=ctx.createRadialGradient(ox,oy,0,ox,oy,radius);
          og.addColorStop(0,rgba(accent,.13));og.addColorStop(.52,rgba(secondary,.055));og.addColorStop(1,rgba(accent,0));
          ctx.fillStyle=og;ctx.fillRect(ox-radius,oy-radius,radius*2,radius*2);
        }
      }else if(motion==='sunset'){
        for(var sw=0;sw<4;sw++){
          ctx.beginPath();
          for(var sx=0;sx<=width;sx+=Math.max(14,width/70)){
            var sy=height*(.62+sw*.09)+Math.sin(sx*.004-t*.42+sw)*24+Math.sin(sx*.009+t*.2+sw)*9;
            if(sx===0)ctx.moveTo(sx,sy);else ctx.lineTo(sx,sy);
          }
          ctx.strokeStyle=rgba(sw%2?secondary:accent,.07+sw*.014);ctx.lineWidth=1.4;ctx.stroke();
        }
      }
      for(var p=0;p<particles.length;p++){
        var q=particles[p];q.phase+=.018*dt;
        if(motion==='emerald'){
          q.y-=q.speed*1.2*dt;if(q.y<0)q.y=height;
          q.x+=q.drift*dt;
          ctx.fillStyle=rgba(secondary,.12+.16*(.5+.5*Math.sin(q.phase)));
          ctx.fillRect(q.x,q.y,1,7+q.r*5);
        }else if(motion==='sunset'){
          q.y-=q.speed*1.5*dt;q.x+=Math.sin(q.phase)*.45*dt;
          if(q.y<0){q.y=height+Math.random()*24;q.x=Math.random()*width;}
          ctx.beginPath();ctx.arc(q.x,q.y,q.r*(.65+.35*Math.sin(q.phase)),0,Math.PI*2);
          ctx.fillStyle=rgba(accent,.18+.28*(.5+.5*Math.sin(q.phase)));ctx.fill();
        }else{
          q.x+=q.drift*dt;q.y+=Math.sin(q.phase)*.12*dt;
          if(q.x<0)q.x=width;if(q.x>width)q.x=0;
          ctx.beginPath();ctx.arc(q.x,q.y,q.r*(.55+.45*Math.sin(q.phase)),0,Math.PI*2);
          ctx.fillStyle=rgba(motion==='amethyst'?secondary:accent,.18+.42*(.5+.5*Math.sin(q.phase)));ctx.fill();
        }
      }
      if(motion==='cyber'){
        for(var pulse=0;pulse<7;pulse++){
          var pos=((t*.16+pulse/7)%1),px=width*(.12+(pulse*.127)% .76),py=height*.38+(height*.62)*pos*pos;
          ctx.beginPath();ctx.arc(px,py,1.4+Math.sin(t*3+pulse)*.6,0,Math.PI*2);
          ctx.fillStyle=rgba(pulse%2?accent:secondary,.78);ctx.fill();
        }
      }
      if(!reduced&&document.visibilityState==='visible')frame=window.requestAnimationFrame(draw);
    }
    function resume(){if(!reduced&&document.visibilityState==='visible'&&!frame)frame=window.requestAnimationFrame(draw);}
    function pause(){if(frame){window.cancelAnimationFrame(frame);frame=0;}}
    resize();applyTheme();resume();
    window.addEventListener('resize',function(){resize();resetParticles();if(reduced)draw(performance.now());},{passive:true});
    document.addEventListener('visibilitychange',function(){if(document.visibilityState==='hidden')pause();else resume();});
    new MutationObserver(applyTheme).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init,{once:true});else init();
})();
</script>'''

def d3_hero(icon, title, desc, badge='', dot=False, toolbar=None):
    """3D hero banner used on top of Members / User Profile / Settings / Reports / Access Control."""
    # Only show icon box if icon is non-empty
    icon_html = ('<div class="d3-ico">' + icon + '</div>') if icon else ''
    # Only show title if title is non-empty
    title_html = '<div><h2>' + esc(title) + '</h2><p>' + desc + '</p></div>' if title else ''
    b = ('<div class="d3-badge">' + ('<i></i>' if dot else '') + esc(badge) + '</div>') if badge else ''
    toolbar_html = ''
    if toolbar:
        toolbar_html = '<div class="d3-toolbar">' + toolbar + '</div>'
    return ('<div class="d3-hero"><div class="d3-hero-in">' + icon_html + title_html + toolbar_html + b + '</div></div>')


def _section_header_html(icon, title, action_html=''):
    return (
        '<header class="section-header-bar">'
        '<div class="section-header-main">'
        '<span class="section-header-icon" aria-hidden="true">' + esc(icon) + '</span>'
        '<div><h1 class="section-header-title">' + esc(title) + '</h1>'
        '<nav class="section-header-breadcrumb" aria-label="Breadcrumb">'
        '<a href="/dashboard?tab=overview">Home</a><span aria-hidden="true">›</span>'
        '<span aria-current="page">' + esc(title) + '</span></nav></div></div>'
        + ('<div class="section-header-actions">' + action_html + '</div>' if action_html else '')
        + '</header>'
    )


def _section_kpis_html(cards):
    cards_html = []
    for index, (label, value, icon, tone, element_id) in enumerate(cards):
        value_id = ' id="' + esc(element_id) + '"' if element_id else ''
        cards_html.append(
            '<article class="section-kpi-card" data-tone="' + esc(tone) + '" style="--kpi-index:' + str(index) + '">'
            '<span class="section-kpi-icon" aria-hidden="true">' + esc(icon) + '</span>'
            '<span class="section-kpi-copy"><span class="section-kpi-label">' + esc(label) + '</span>'
            '<strong class="section-kpi-value"' + value_id + '>' + esc(str(value)) + '</strong></span>'
            '</article>'
        )
    return '<section class="section-kpi-grid" aria-label="Section summary">' + ''.join(cards_html) + '</section>'


def build_theme_head(key):
    t = THEMES.get(key, THEMES['default'])
    js = '<script>if(window.Chart){Chart.defaults.color="%s";Chart.defaults.borderColor="%s";}</script>' % (
        t['text2'] if key != 'default' else '#666666', t['border'] if key != 'default' else 'rgba(0,0,0,0.1)')
    live_config = json.dumps({
        'motions': THEME_BACKGROUND_MOTIONS,
        'palettes': THEME_BACKGROUND_PALETTES,
    }, separators=(',', ':'))
    return THEME_CSS + D3_CSS + D3_BRAND_HERO_CSS + D3_THEME_MOTION_CSS + js + D3_JS + THEME_LIVE_BG_JS.replace('__LIVE_CONFIG__', live_config)

def get_user_theme(user_key):
    if not user_key:
        return 'obsidian'
    try:
        c = sqlite3.connect(DB_NAME)
        c.execute('CREATE TABLE IF NOT EXISTS user_themes(user_key TEXT PRIMARY KEY, theme TEXT NOT NULL)')
        row = c.execute('SELECT theme FROM user_themes WHERE user_key=?', (str(user_key).strip().lower(),)).fetchone()
        c.close()
    except sqlite3.Error:
        return 'obsidian'
    return row[0] if row and row[0] in THEMES else 'obsidian'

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
  var saved = document.documentElement.getAttribute('data-theme') || 'obsidian';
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
<html lang="en" data-theme="{{ theme_key|default('obsidian') }}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
    <meta name="theme-color" content="#0b1210">
    <meta name="mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <meta name="apple-mobile-web-app-title" content="OpsNexus">
    <link rel="manifest" href="/manifest.json">
    <link rel="apple-touch-icon" href="/static/icons/icon-192.png">
    <title>{{ title }}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <script src="https://cdn.jsdelivr.net/npm/sweetalert2@11"></script>
    <style>
        * { box-sizing: border-box; }
        #theme-live-bg { position: fixed; inset: 0; width: 100%; height: 100%; pointer-events: none; z-index: 0; }
        body.login-body #theme-live-bg { display: none; }
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f6f9; margin: 0; padding: 0; color: #333; }
        
        /* Top Header */
        .top-header { background: #ffffff; height: 65px; border-bottom: 1px solid #e2e8f0; display: flex; justify-content: space-between; align-items: center; padding: 0 20px; position: fixed; top: 0; left: 0; right: 0; z-index: 1000; }
        .top-header .right-actions { display: flex; align-items: center; margin-left: auto; gap: 12px; }
        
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

        .user-profile-area { position: relative; display: flex; align-items: center; gap: 14px; cursor: pointer; user-select: none; }
        .user-profile-area .profile-pill { position: relative; display: inline-flex; align-items: center; gap: 8px; background: linear-gradient(145deg, rgba(255,255,255,0.08), rgba(0,0,0,0.28)); border: 1px solid rgba(255,255,255,0.14); border-radius: 999px; padding: 6px 8px 6px 14px; backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); transition: all 0.22s ease; box-shadow: 0 8px 20px rgba(0,0,0,0.45), inset 0 1px 1px rgba(255,255,255,0.18), inset 0 -2px 4px rgba(0,0,0,0.35); min-width: 0; }
        .user-profile-area .profile-pill:hover { transform: translateY(-2px); box-shadow: 0 12px 28px rgba(0,0,0,0.5), inset 0 1px 1px rgba(255,255,255,0.2), inset 0 -2px 4px rgba(0,0,0,0.4), 0 0 0 1px rgba(37, 199, 84, 0.3); }
        .user-profile-area .profile-pill:active { transform: translateY(0px) scale(0.99); box-shadow: 0 4px 10px rgba(0,0,0,0.45), inset 0 1px 1px rgba(255,255,255,0.18), inset 0 -2px 4px rgba(0,0,0,0.35); }
        .user-profile-area .profile-pill .badge-super-admin { background: linear-gradient(135deg, #1f3b2c, #0d2520); color: #d4edda; padding: 3px 8px; border-radius: 20px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; box-shadow: inset 0 1px 0 rgba(255,255,255,0.25), 0 1px 2px rgba(0,0,0,0.3); border: 1px solid rgba(255,255,255,0.15); min-width: 0; }
        .user-profile-area .profile-pill .badge { background: none; color: inherit; padding: 0; font-size: inherit; font-weight: inherit; text-transform: none; min-width: 0; }
        .user-profile-area .profile-pill .user-name-and-id { display: flex; flex-direction: column; align-items: flex-end; gap: 1px; }
        .user-profile-area .profile-pill .user-name-display { font-size: 13px; font-weight: 600; letter-spacing: 0.2px; color: #e8f4fd; white-space: nowrap; }
        .user-profile-area .profile-pill .user-id-display { font-size: 10px; color: #66b2ff; font-family: ui-monospace, SF Mono, monospace; }
        .user-profile-area .profile-pill .user-avatar { width: 34px; height: 34px; flex-shrink: 0; }
        .user-profile-area .profile-pill .user-avatar .avatar-inner { position: relative; width: 100%; height: 100%; border-radius: 50%; background: linear-gradient(135deg, #1f3b2c, #0b1410); display: flex; justify-content: center; align-items: center; font-weight: bold; font-size: 14px; color: #d4edda; box-shadow: 0 2px 6px rgba(0,0,0,0.5), inset 0 1px 0 rgba(255,255,255,0.1), inset 0 -1px 2px rgba(0,0,0,0.3); }
        .user-profile-area .profile-pill .user-avatar .avatar-inner::after { content: ''; position: absolute; inset: 4px; border-radius: 50%; border: 1.5px solid rgba(229, 193, 88, 0.55); }
        .user-profile-area .profile-pill .user-avatar .avatar-inner .online-dot { position: absolute; bottom: 2px; right: 2px; width: 8px; height: 8px; border-radius: 50%; background: #22c55e; border: 1.5px solid #1e293b; box-shadow: 0 1px 2px rgba(0,0,0,0.5); }
        .user-profile-area .profile-pill .user-avatar .avatar-inner .m-icon { font-size: 14px; }

        .user-profile-area .right-actions { display: flex; align-items: center; margin-left: auto; gap: 12px; }
        .user-profile-area .recycle-bin-icon { font-size: 18px; color: #f87171; }
        .user-profile-area .notification-bell { font-size: 18px; color: #fda4a4; }

        /* Layout & Sidebar */
        .app-layout { display: flex; margin-top: 65px; min-height: calc(100vh - 65px); position: relative; z-index: 1; }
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
        .dropdown-content { display: none; position: fixed; left: 0; right: auto; top: 0; background-color: #ffffff; min-width: 145px; box-shadow: 0 10px 25px -5px rgba(0, 0, 0, 0.1), 0 8px 10px -6px rgba(0, 0, 0, 0.1); z-index: 9999; border-radius: 8px; border: 1px solid #e2e8f0; max-height: min(400px, calc(100vh - 16px)); overflow-y: auto; padding: 6px; }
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

        .filter-dropdown-box { display: none; position: fixed; left: 8px; right: auto; top: 8px; box-sizing: border-box; width: 300px; max-width: calc(100vw - 16px); background: var(--t-surface); color: var(--t-text); border: 1px solid var(--t-border); border-radius: 8px; padding: 15px; box-shadow: 0 10px 25px rgba(0,0,0,0.45); backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); z-index: 9999; }
        .filter-dropdown-box.show { display: block; }

        /* Centered popup styling (SweetAlert2) */
        .swal2-popup { border-radius: 16px !important; padding: 1.8em 1.5em !important; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif !important; box-shadow: 0 20px 45px rgba(15, 23, 42, 0.25) !important; }
        .swal2-title { color: #1e293b !important; font-size: 22px !important; font-weight: 700 !important; }
        .swal2-html-container { color: #475569 !important; font-size: 15px !important; }
        .swal2-confirm, .swal2-cancel { border-radius: 8px !important; padding: 10px 26px !important; font-weight: 600 !important; }
        .swal2-container.swal2-backdrop-show { background: rgba(15, 23, 42, 0.55) !important; backdrop-filter: blur(2px); }
        .mobile-nav-toggle { display: none; }
        .mobile-nav-backdrop { display: none; }
        .mobile-version { display: none; }
        @media (max-width: 768px) {
            html, body { width: 100%; min-width: 0; overflow-x: hidden; }
            body { -webkit-text-size-adjust: 100%; }
            .top-header {
                top: 0;
                height: calc(60px + env(safe-area-inset-top));
                padding: env(safe-area-inset-top) 10px 0;
                gap: 8px;
                max-width: 100vw;
            }
            .mobile-nav-toggle {
                display: inline-flex;
                flex: 0 0 44px;
                width: 44px;
                height: 44px;
                min-height: 44px;
                align-items: center;
                justify-content: center;
                padding: 0;
                border: 1px solid var(--t-border);
                border-radius: 10px;
                background: var(--t-surface2);
                color: var(--t-text);
                font-size: 22px;
                line-height: 1;
            }
            .brand-logo-container { min-width: 0; gap: 7px; }
            .brand-text { overflow: hidden; font-size: 17px; text-overflow: ellipsis; white-space: nowrap; }
            .top-header > div:last-child { min-width: 0; gap: 7px !important; }
            .top-header .user-meta { display: none; }
            .top-header .user-avatar { width: 40px; height: 40px; flex: 0 0 40px; }
            .notif-bell { width: 42px; height: 42px; min-width: 42px; min-height: 42px; }
            .notif-badge { min-width: 18px; min-height: 18px; font-size: 10px; }
            .app-layout {
                display: block;
                width: 100%;
                min-height: calc(100vh - 60px - env(safe-area-inset-top));
                margin-top: calc(60px + env(safe-area-inset-top));
            }
            .sidebar {
                z-index: 3;
                display: flex;
                flex-direction: column;
                top: calc(60px + env(safe-area-inset-top));
                left: 0;
                width: min(84vw, 320px);
                height: calc(100vh - 60px - env(safe-area-inset-top));
                height: calc(100dvh - 60px - env(safe-area-inset-top));
                padding: 8px 0 env(safe-area-inset-bottom);
                overflow-x: hidden;
                transform: translateX(-105%);
                transition: transform .22s ease;
                box-shadow: 14px 0 36px rgba(0,0,0,.32);
            }
            .sidebar.mobile-open { transform: translateX(0); }
            body.mobile-nav-open { overflow: hidden; }
            .sidebar a { min-height: 48px; }
            .settings-drawer-item { min-height: 44px; }
            .mobile-nav-backdrop {
                display: block;
                position: fixed;
                inset: calc(60px + env(safe-area-inset-top)) 0 0;
                z-index: 2;
                background: rgba(0,0,0,.48);
                opacity: 0;
                visibility: hidden;
                transition: opacity .2s ease, visibility .2s ease;
            }
            .mobile-nav-backdrop.show { opacity: 1; visibility: visible; }
            .main-content {
                width: 100%;
                min-width: 0;
                margin-left: 0;
                padding: 14px 12px calc(72px + env(safe-area-inset-bottom));
                overflow-x: clip;
            }
            .panel, .users-card, .settings-form, .report-folder { max-width: 100%; min-width: 0; padding: 14px; }
            .section-header-bar { align-items: flex-start; flex-wrap: wrap; gap: 10px; min-height: 0; padding: 12px; }
            .section-header-main { flex: 1 1 100%; }
            .section-header-actions { width: 100%; justify-content: flex-start; }
            .section-header-action { min-height: 44px; }
            .section-header-title { font-size: 18px; }
            .section-kpi-grid, .metrics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 9px; }
            .section-kpi-card { min-height: 78px; padding: 10px; gap: 8px; }
            .section-kpi-icon { flex-basis: 32px; width: 32px; height: 32px; }
            .section-kpi-value, .metric-info .val { font-size: 19px; }
            .d3-hero { flex-wrap: wrap; gap: 12px; padding: 14px; }
            .d3-hero .d3-toolbar { width: 100%; margin: 0 !important; }
            .d3-toolbar a, .d3-toolbar button { min-height: 44px; }
            .members-table-wrap, .requisition-table-wrap, .rb-table-wrap, .report-table-wrap {
                width: 100%;
                max-width: 100%;
                min-width: 0;
                overflow-x: auto;
                overscroll-behavior-x: contain;
                -webkit-overflow-scrolling: touch;
                touch-action: pan-x pan-y;
            }
            .members-table { min-width: 820px; }
            .requisition-table-wrap { border-radius: 10px; }
            .requisition-table { min-width: 800px; }
            .rb-table { min-width: 820px; }
            .report-table { min-width: 560px; }
            .filter-dropdown-box {
                width: min(360px, calc(100vw - 16px));
                max-width: calc(100vw - 16px);
                max-height: calc(100dvh - 16px - env(safe-area-inset-top) - env(safe-area-inset-bottom));
                overflow-y: auto;
                padding: 12px;
            }
            .filter-dropdown-box input, .filter-dropdown-box select { min-height: 44px; font-size: 16px !important; }
            .dropdown-content { min-width: 180px; max-width: calc(100vw - 16px); }
            .dropdown-content a, .member-action-portal button { min-height: 44px; }
            .member-action-trigger { min-width: 44px; min-height: 44px; }
            .profile-dropdown { position: fixed; top: calc(60px + env(safe-area-inset-top)); right: 8px; left: auto; width: min(300px, calc(100vw - 16px)); max-height: calc(100dvh - 76px); }
            .rb-back, .member-edit-overlay, #addReqModal, #editReqModal { padding: 12px; }
            .rb-modal, .member-edit-dialog { width: 100%; max-width: 100%; max-height: calc(100dvh - 24px - env(safe-area-inset-top) - env(safe-area-inset-bottom)); overflow-y: auto; }
            .swal2-popup { width: calc(100vw - 24px) !important; max-width: 480px !important; padding: 1.2em 1em !important; }
            button, .btn, .section-header-action, .rb-view, .rb-delete { min-height: 44px; }
            input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]):not([type="file"]),
            select, textarea { min-height: 44px; font-size: 16px !important; }
            .mobile-version {
                display: block;
                padding: 10px 12px;
                border-top: 1px solid var(--t-border);
                color: var(--t-muted);
                font-size: 11px;
                letter-spacing: .03em;
                text-align: center;
            }
            .sidebar .mobile-version {
                position: sticky;
                bottom: 0;
                margin-top: auto;
                background: color-mix(in srgb,var(--t-surface) 94%,transparent);
            }
            .mobile-version.is-floating {
                position: fixed;
                right: 12px;
                bottom: calc(8px + env(safe-area-inset-bottom));
                z-index: 900;
                border: 1px solid var(--t-border);
                border-radius: 999px;
                background: color-mix(in srgb,var(--t-surface) 88%,transparent);
                backdrop-filter: blur(8px);
                -webkit-backdrop-filter: blur(8px);
            }
            .login-body { min-height: 100vh; min-height: 100dvh; height: auto; padding: calc(16px + env(safe-area-inset-top)) 0 calc(16px + env(safe-area-inset-bottom)); overflow-y: auto; }
            .login-card { width: min(100% - 24px, 400px); margin: auto; }
        }
        @media (display-mode: standalone) {
            .mobile-version { display: block; }
            body { padding-top: env(safe-area-inset-top); padding-bottom: env(safe-area-inset-bottom); }
        }
        @media (prefers-reduced-motion: reduce) {
            .sidebar, .mobile-nav-backdrop { transition: none !important; }
        }
    </style>
    {{ theme_head|default('')|safe }}
    <!-- In-App Update System -->
    <script src="/static/app_update.js"></script>
</head>
<body>
    <canvas id="theme-live-bg" aria-hidden="true"></canvas>
    {{ content | safe }}
    <div class="mobile-version" aria-label="App version">Version 1.0.01</div>
    <script>
        (function() {
            const layout = document.querySelector('.app-layout');
            const sidebar = document.querySelector('.sidebar');
            const version = document.querySelector('.mobile-version');
            const header = document.querySelector('.top-header');
            const loginCard = document.querySelector('.login-card');
            if (sidebar && layout && header) {
                const toggle = document.createElement('button');
                toggle.type = 'button';
                toggle.className = 'mobile-nav-toggle';
                toggle.id = 'mobileNavToggle';
                toggle.setAttribute('aria-label', 'Open navigation menu');
                toggle.setAttribute('aria-expanded', 'false');
                toggle.textContent = '☰';
                header.insertBefore(toggle, header.firstChild);

                const backdrop = document.createElement('div');
                backdrop.className = 'mobile-nav-backdrop';
                backdrop.setAttribute('aria-hidden', 'true');
                layout.insertBefore(backdrop, sidebar.nextSibling);

                function closeMobileNav() {
                    sidebar.classList.remove('mobile-open');
                    backdrop.classList.remove('show');
                    toggle.setAttribute('aria-expanded', 'false');
                    toggle.setAttribute('aria-label', 'Open navigation menu');
                    document.body.classList.remove('mobile-nav-open');
                }
                toggle.addEventListener('click', function() {
                    const open = sidebar.classList.toggle('mobile-open');
                    backdrop.classList.toggle('show', open);
                    toggle.setAttribute('aria-expanded', String(open));
                    toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
                    document.body.classList.toggle('mobile-nav-open', open);
                });
                backdrop.addEventListener('click', closeMobileNav);
                sidebar.querySelectorAll('a').forEach(function(link) {
                    link.addEventListener('click', closeMobileNav);
                });
                document.addEventListener('keydown', function(event) {
                    if (event.key === 'Escape') closeMobileNav();
                });
                window.addEventListener('resize', function() {
                    if (window.innerWidth > 768) closeMobileNav();
                });
                if (version) sidebar.appendChild(version);
            } else if (version && loginCard) {
                loginCard.appendChild(version);
            } else if (version) {
                version.classList.add('is-floating');
            }
        })();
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

            const dropdownContainer = document.getElementById('dropdown-' + id);
            const dropdownMenu = document.getElementById('dropdown-content-' + id);
            if (!dropdownContainer || !dropdownMenu) return;
            const wasOpen = dropdownMenu.style.display === 'block';
            closeRowDropdowns();
            if (wasOpen) return;

            document.body.appendChild(dropdownMenu);
            dropdownMenu.style.display = 'block';
            dropdownContainer.classList.add('show');
            const rect = event.currentTarget.getBoundingClientRect();
            const menuRect = dropdownMenu.getBoundingClientRect();
            const left = Math.max(8, Math.min(rect.right - menuRect.width, window.innerWidth - menuRect.width - 8));
            const top = window.innerHeight - rect.bottom < menuRect.height + 8
                ? Math.max(8, rect.top - menuRect.height - 6)
                : rect.bottom + 6;
            dropdownMenu.style.left = left + 'px';
            dropdownMenu.style.top = top + 'px';
        }

        function closeRowDropdowns(event) {
            if (event && event.target.closest && event.target.closest('.dropdown-content')) return;
            document.querySelectorAll('.dropdown-content').forEach(menu => {
                menu.style.display = 'none';
                const owner = document.getElementById(menu.dataset.dropdownOwner);
                if (owner) owner.classList.remove('show');
            });
        }
        window.addEventListener('scroll', closeRowDropdowns, true);
        window.addEventListener('resize', closeRowDropdowns);

        let activeFilterTrigger = null;

        function closeFilterCalendar() {
            const box = document.getElementById('filterCalendarBox');
            if (box) box.classList.remove('show');
            if (activeFilterTrigger) activeFilterTrigger.setAttribute('aria-expanded', 'false');
            activeFilterTrigger = null;
        }

        function positionFilterCalendar() {
            const box = document.getElementById('filterCalendarBox');
            if (!box || !box.classList.contains('show') || !activeFilterTrigger) return;
            const rect = activeFilterTrigger.getBoundingClientRect();
            if (rect.bottom < 0 || rect.top > window.innerHeight) {
                closeFilterCalendar();
                return;
            }
            const menuRect = box.getBoundingClientRect();
            const left = Math.max(8, Math.min(rect.left, window.innerWidth - menuRect.width - 8));
            const top = window.innerHeight - rect.bottom < menuRect.height + 8
                ? Math.max(8, rect.top - menuRect.height - 6)
                : rect.bottom + 6;
            box.style.left = left + 'px';
            box.style.top = top + 'px';
        }

        function toggleFilterCalendar(event) {
            event.stopPropagation();
            const box = document.getElementById('filterCalendarBox');
            if (!box) return;
            if (box.classList.contains('show')) {
                closeFilterCalendar();
                return;
            }
            document.body.appendChild(box);
            activeFilterTrigger = event.currentTarget;
            activeFilterTrigger.setAttribute('aria-expanded', 'true');
            box.classList.add('show');
            positionFilterCalendar();
        }
        window.addEventListener('scroll', positionFilterCalendar, true);
        window.addEventListener('resize', positionFilterCalendar);

        function confirmDelete(id, name) {
            Swal.fire({
                title: 'Delete this member?',
                text: "This member will be moved to the recycle bin.",
                icon: 'warning',
                iconColor: '#f97316',
                showCancelButton: true,
                confirmButtonColor: '#dc2626',
                cancelButtonColor: '#64748b',
                confirmButtonText: 'Move to recycle bin',
                cancelButtonText: 'Cancel'
            }).then((result) => {
                if (result.isConfirmed) {
                    const form = document.createElement('form');
                    form.method = 'POST';
                    form.action = '/delete_member/' + encodeURIComponent(id);
                    document.body.appendChild(form);
                    form.submit();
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
            if (!event.target.closest('.user-profile-area') && !event.target.closest('.dropdown') && !event.target.closest('.dropdown-content') && !event.target.closest('.filter-dropdown-box') && !event.target.closest('#filterBtn')) {
                const dropdowns = document.getElementsByClassName('profile-dropdown');
                for (let i = 0; i < dropdowns.length; i++) {
                    dropdowns[i].classList.remove('show');
                }
                closeRowDropdowns();
                const filterBox = document.getElementById('filterCalendarBox');
                if(filterBox) closeFilterCalendar();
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
    <script>
        if ('serviceWorker' in navigator) {
            window.addEventListener('load', function() {
                navigator.serviceWorker.register('/sw.js').catch(function(error) {
                    console.error('OpsNexus service worker registration failed:', error);
                });
            });
        }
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


@app.get('/manifest.json')
def pwa_manifest():
    return send_file(
        os.path.join(APP_DIR, 'manifest.json'),
        mimetype='application/manifest+json',
        max_age=300,
    )


@app.get('/sw.js')
def pwa_service_worker():
    response = send_file(
        os.path.join(APP_DIR, 'sw.js'),
        mimetype='application/javascript',
        max_age=0,
    )
    response.headers['Service-Worker-Allowed'] = '/'
    return response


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
            ''' + ('<div class="auth-note" style="margin:0 0 14px;border:1px solid rgba(16,185,129,.28);color:#34d399;background:rgba(16,185,129,.1)">Password updated successfully. You can now sign in.</div>' if request.args.get('recovery') == 'success' else '') + '''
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


def send_verification_email(email, code, purpose):
    """Deliver a short-lived sign-up or password-reset code through configured email providers."""
    action = 'verify your OpsNexus account' if purpose == 'register' else 'reset your OpsNexus password'
    subject = 'Your OpsNexus verification code'
    text = (
        'Use this code to %s:\n\n%s\n\n'
        'This code expires in 5 minutes. If you did not request it, you can ignore this message.'
    ) % (action, code)
    message = EmailMessage()
    message['Subject'] = subject
    message['To'] = email
    message.set_content(text)
    message.add_alternative(
        '<p>Use this code to %s:</p><p style="font-size:28px;font-weight:700;letter-spacing:6px">%s</p>'
        '<p>This code expires in 5 minutes. If you did not request it, you can ignore this message.</p>'
        % (esc(action), code),
        subtype='html')

    # Safely read SMTP config from env vars with fallbacks and strip whitespace/newlines
    smtp_email = (os.getenv('SMTP_EMAIL') or os.getenv('MAIL_USERNAME') or os.getenv('EMAIL_FROM') or os.getenv('SENDER_EMAIL') or '').strip().replace(" ", "")
    smtp_password = (os.getenv('SMTP_APP_PASSWORD') or os.getenv('MAIL_PASSWORD') or '').strip().replace(" ", "")

    # Default SMTP host/port for Gmail
    smtp_host = os.getenv('SMTP_HOST') or 'smtp.gmail.com'
    smtp_port = int(os.getenv('SMTP_PORT') or 587)

    sender = smtp_email

    if sender and smtp_password:
        message['From'] = sender
        try:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as smtp:
                smtp.ehlo()
                smtp.starttls()
                smtp.ehlo()
                smtp.login(sender, smtp_password)
                smtp.send_message(message)
            return
        except Exception as e:
            # Log the exact underlying Python exception for diagnostics
            error_detail = f"{type(e).__name__}: {str(e)}"
            app.logger.exception(f'Gmail SMTP delivery failed for verification email: {error_detail}')
            # Also print to console for immediate feedback
            print(f'❌ send_verification_email FAILED: {error_detail}')
            if "AuthenticationError" in type(e).__name__.lower() or "authentication" in str(e).lower():
                print("💡 Gmail App Password required: Generate at https://myaccount.google.com/apppasswords")
                print("💡 Use 16-character app password, NOT your regular Gmail password")
    else:
        print(f'⚠️ send_verification_email skipped: sender="{sender}", password_len={len(smtp_password) if smtp_password else 0}')

    # Fallback to Resend API key if configured
    resend_key = os.getenv('RESEND_API_KEY', '').strip().replace(" ", "")
    brevo_key = os.getenv('BREVO_API_KEY', '').strip().replace(" ", "")

    if resend_key:
        try:
            import requests
            response = requests.post(
                'https://api.resend.com/emails',
                headers={'Authorization': 'Bearer ' + resend_key, 'Content-Type': 'application/json'},
                json={'from': sender, 'to': [email], 'subject': subject,
                      'text': text, 'html': message.get_body(preferencelist=('html',)).get_content()},
                timeout=12)
            response.raise_for_status()
            return
        except Exception as e:
            app.logger.exception(f'Resend delivery failed for verification email: {str(e)}')
            print(f'❌ Resend delivery failed: {str(e)}')

    if brevo_key:
        try:
            response = requests.post(
                'https://api.brevo.com/v3/smtp/email',
                headers={'api-key': brevo_key, 'Content-Type': 'application/json'},
                json={'sender': {'email': sender}, 'to': [{'email': email}],
                      'subject': subject, 'textContent': text,
                      'htmlContent': message.get_body(preferencelist=('html',)).get_content()},
                timeout=12)
            response.raise_for_status()
            return
        except Exception as e:
            app.logger.exception(f'Brevo delivery failed for verification email: {str(e)}')
            print(f'❌ Brevo delivery failed: {str(e)}')

    raise RuntimeError('Email delivery failed for all configured providers. Check SMTP credentials or API keys.')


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
.email-code-row { display: flex; align-items: stretch; gap: 8px; }
.email-code-row input { min-width: 0; flex: 1 1 auto; }
.email-code-button { flex: 0 0 auto; min-height: 44px; margin: 0; padding: 8px 12px; white-space: nowrap; border: 1px solid #cbd5e1; border-radius: 8px; background: #0f172a; color: #f3d98b; font-size: 13px; font-weight: 700; cursor: pointer; }
.email-code-button:disabled { opacity: .65; cursor: wait; }
.email-code-feedback { min-height: 17px; margin-top: 5px; font-size: 12px; color: #64748b; }
.email-code-feedback.success { color: #16a34a; }
.email-code-feedback.error { color: #dc2626; }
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

EMAIL_CODE_JS = '''<script>
(function(){
  function bind(buttonId,emailId,purpose,feedbackId){
    var button=document.getElementById(buttonId),email=document.getElementById(emailId),feedback=document.getElementById(feedbackId);
    if(!button||!email||!feedback)return;
    var timer=null;
    function cooldown(seconds){
      var left=seconds;
      button.disabled=true;
      function tick(){
        feedback.textContent='You can request another code in '+left+'s.';
        if(left<=0){clearInterval(timer);timer=null;button.disabled=false;button.textContent='Resend Code';feedback.textContent='';return;}
        left--;
      }
      tick();
      timer=setInterval(tick,1000);
    }
    button.addEventListener('click',function(){
      feedback.className='email-code-feedback';
      feedback.textContent='Sending verification code...';
      button.disabled=true;
      fetch('/auth/email-code',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({email:email.value.trim(),purpose:purpose})})
      .then(function(response){return response.json().catch(function(){return {};}).then(function(data){return {ok:response.ok,status:response.status,data:data};});})
      .then(function(result){
        if(!result.ok){
          feedback.className='email-code-feedback error';
          feedback.textContent=result.data.error||'Could not send a code. Please try again.';
          button.disabled=false;
          if(result.status===429&&result.data.retry_after)cooldown(result.data.retry_after);
          return;
        }
        feedback.className='email-code-feedback success';
        feedback.textContent=result.data.message||'Check your inbox for the 6-digit code.';
        button.textContent='Resend Code';
        cooldown(60);
      })
      .catch(function(error){
        console.error('Email verification request failed:',error);
        feedback.className='email-code-feedback error';
        feedback.textContent='Could not contact the email service. Please try again.';
        button.disabled=false;
      });
    });
  }
  bind('sendRegisterCode','registerEmail','register','registerCodeFeedback');
  bind('sendResetCode','resetEmail','reset','resetCodeFeedback');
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


@app.post('/auth/email-code')
def send_auth_email_code():
    data = request.get_json(silent=True) or request.form
    purpose = (data.get('purpose') or '').strip().lower()
    email = (data.get('email') or '').strip().lower()
    if purpose not in ('register', 'reset'):
        return jsonify(error='Invalid verification purpose.'), 400
    if not EMAIL_RE.fullmatch(email) or len(email) > 120:
        return jsonify(error='Enter a valid email address.'), 400
    if purpose == 'register' and not email_provider_ok(email):
        return jsonify(error='Use an email address from a supported provider.'), 400

    # Generate 6-digit OTP
    code = '%06d' % secrets.randbelow(1000000)
    now = _utc_now()
    expires_at = (now + _TD(minutes=5)).strftime(TS_FMT)

    # STATISTO: Sign the OTP into Flask session (works on Vercel read-only filesystem)
    # The signed value contains: code, email, purpose, expiry timestamp
    otp_data = {
        'code': code,
        'email': email,
        'purpose': purpose,
        'expires_at': expires_at
    }
    signed_otp = otp_serializer.dumps(otp_data)

    # Store only the signed token in session (no SQLite write needed)
    session['otp_token'] = signed_otp

    # Send email via SMTP
    try:
        send_verification_email(email, code, purpose)
    except RuntimeError as exc:
        # Clean up signed token on email failure
        session.pop('otp_token', None)
        app.logger.error("Verification email could not be delivered: %s", exc)
        return jsonify(error=f'Could not send a code: {str(exc)}'), 503

    return jsonify(success=True, message='A 6-digit code was sent to your email.', expires_in=300, otp_token=signed_otp)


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
        entered_code = re.sub(r'\D', '', request.form.get('verification_code', ''))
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
        elif not re.fullmatch(r'\d{6}', entered_code):
            error = 'Enter the 6-digit code sent to your email.'
        else:
            # Verify the signed OTP from session (stateless, works on Vercel read-only filesystem)
            signed_otp = session.get('otp_token')
            if not signed_otp:
                session.pop('otp_token', None)
                return jsonify(error='No OTP session found. Request a new code.'), 400
            try:
                from itsdangerous import BadSignature, SignatureExpired
                data = otp_serializer.loads(signed_otp, max_age=300)
                if data['email'] != email or data['purpose'] != 'register':
                    session.pop('otp_token', None)
                    return jsonify(error='OTP mismatch. Request a new code.'), 400
                if _is_expired(data['expires_at']):
                    session.pop('otp_token', None)
                    return jsonify(error='The verification code has expired. Request a new code.'), 400
            except BadSignature:
                session.pop('otp_token', None)
                return jsonify(error='Invalid OTP signature. Request a new code.'), 400
            except SignatureExpired:
                session.pop('otp_token', None)
                return jsonify(error='The verification code has expired. Request a new code.'), 400
            except Exception as e:
                session.pop('otp_token', None)
                return jsonify(error=f'OTP verification failed: {str(e)}'), 400

            conn = _db()
            try:
                conn.execute('BEGIN IMMEDIATE')
                dup = conn.execute("SELECT 1 FROM app_users WHERE email=? COLLATE NOCASE OR phone=?",
                                   (email, phone)).fetchone()
                if dup or email == ADMIN_IDENTIFIER.lower():
                    error = 'An account with this email or phone number already exists.'
                else:
                    # OTP verification passed via signed session - proceed with account creation
                    new_id = None
                    for _ in range(40):
                        candidate = 'USR-%d' % (1000 + secrets.randbelow(9000))
                        if not conn.execute(
                                "SELECT 1 FROM app_users WHERE user_id=? COLLATE NOCASE",
                                (candidate,)).fetchone():
                            new_id = candidate
                            break
                    if not new_id:
                        error = 'Could not allocate a user ID. Please try again.'
                    else:
                        conn.execute(
                            "INSERT INTO app_users (full_name,user_id,email,password_hash,role,status,phone,approved_by) "
                            "VALUES (?,?,?,?,'Member','Pending',?,?)",
                            (full_name, new_id, email, generate_password_hash(password),
                             phone, 'Email verification'))
                        # Clean up the signed OTP from session
                        session.pop('otp_token', None)
                        log_act(conn, f"New Member account {new_id} registered with verified email and is pending HR approval")
                        conn.commit()
                        inner = ('<div class="auth-ok-icon">&#10003;</div>'
                                 '<div class="auth-id-box">Your User ID<b>' + esc(new_id) + '</b></div>'
                                 '<div class="auth-note">Your email is verified. HR must approve your account before you can log in.</div>'
                                 '<a class="auth-submit" href="/">Go to login</a>')
                        return _auth_page('Account Created', 'Email verified!', 'Your account request was submitted.', inner)
                if conn.in_transaction:
                    conn.commit()
            finally:
                conn.close()

    inner = ('<form method="POST" id="authForm" autocomplete="on">'
             '<div class="auth-field"><label for="registerName">Full name</label><input id="registerName" type="text" name="full_name" value="' + esc(vals['full_name']) + '" required maxlength="100" autocomplete="name"></div>'
             '<div class="auth-field"><label for="registerEmail">Email</label><div class="email-code-row"><input id="registerEmail" type="email" name="email" value="' + esc(vals['email']) + '" required maxlength="120" autocomplete="email" placeholder="name@gmail.com"><button type="button" class="email-code-button" id="sendRegisterCode">Send Code</button></div><div class="email-code-feedback" id="registerCodeFeedback" aria-live="polite"></div></div>'
             '<div class="auth-field"><label for="registerVerificationCode">Email verification code</label><input id="registerVerificationCode" type="text" name="verification_code" class="otp-input" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required placeholder="6-digit code" autocomplete="one-time-code"></div>'
             '<div class="auth-field"><label>Mobile number</label><input type="tel" name="phone" value="' + esc(vals['phone']) + '" required placeholder="01XXXXXXXXX" maxlength="16" autocomplete="tel"></div>'
             + _pw_field('Password', 'pw', 'password') + PW_RULES_HTML
             + _pw_field('Confirm password', 'pw2', 'confirm_password') + '<div id="pwMatch" class="pw-match"></div>'
             '<button type="submit" class="auth-submit">Verify email &amp; create account</button></form>'
             '<div class="auth-note">Your email code expires in 5 minutes. New accounts remain pending until HR approval.</div>'
             '<div class="auth-links">Already have an account? <a href="/">Login</a></div>' + PW_JS + EMAIL_CODE_JS)
    return _auth_page('Create Account', 'Create account', 'Fill in your details to get started.', inner, error, wide=True)


@app.route('/forgot-hr-otp-legacy', methods=['GET', 'POST'])
def forgot_password_legacy():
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


@app.route('/forgot', methods=['GET', 'POST'])
def forgot_password():
    if session.get('logged_in'):
        return redirect(url_for('dashboard'))
    error = ''
    email = ''
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()[:120]
        entered_code = re.sub(r'\D', '', request.form.get('verification_code', ''))
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        if not EMAIL_RE.fullmatch(email):
            error = 'Enter a valid registered email address.'
        elif not re.fullmatch(r'\d{6}', entered_code):
            error = 'Enter the 6-digit reset code sent to your email.'
        elif not password_ok(password):
            error = PW_RULE_TEXT
        elif password != confirm:
            error = 'Passwords do not match.'
        else:
            # Verify the signed OTP from session (stateless, works on Vercel read-only filesystem)
            signed_otp = session.get('otp_token')
            if not signed_otp:
                session.pop('otp_token', None)
                return jsonify(error='No OTP session found. Request a new code.'), 400
            try:
                from itsdangerous import BadSignature, SignatureExpired
                data = otp_serializer.loads(signed_otp, max_age=300)
                if data['email'] != email or data['purpose'] != 'reset':
                    session.pop('otp_token', None)
                    return jsonify(error='OTP mismatch. Request a new code.'), 400
                if _is_expired(data['expires_at']):
                    session.pop('otp_token', None)
                    return jsonify(error='The reset code has expired. Request a new code.'), 400
            except BadSignature:
                session.pop('otp_token', None)
                return jsonify(error='Invalid OTP signature. Request a new code.'), 400
            except SignatureExpired:
                session.pop('otp_token', None)
                return jsonify(error='The reset code has expired. Request a new code.'), 400
            except Exception as e:
                session.pop('otp_token', None)
                return jsonify(error=f'OTP verification failed: {str(e)}'), 400

            # Check that the email has an active account
            conn = _db()
            try:
                conn.execute('BEGIN IMMEDIATE')
                acc = conn.execute(
                    "SELECT id,user_id FROM app_users WHERE email=? COLLATE NOCASE AND status='Active'",
                    (email,)).fetchone()
                if not acc or email == ADMIN_IDENTIFIER.lower():
                    error = 'No active account found with that email.'
                else:
                    # OTP verification passed - reset the password
                    new_password = generate_password_hash(password)
                    conn.execute("UPDATE app_users SET password_hash=? WHERE id=?",
                                 (new_password, acc['id']))
                    # Clean up the signed OTP from session
                    session.pop('otp_token', None)
                    log_act(conn, f"Password reset for {acc['user_id']} after email-code verification")
                    conn.commit()
                    return redirect(url_for('login', recovery='success'))
            finally:
                conn.close()

    inner = ('<form method="POST" id="authForm" autocomplete="on">'
             '<div class="auth-field"><label for="resetEmail">Registered email</label>'
             '<div class="email-code-row"><input id="resetEmail" type="email" name="email" value="' + esc(email)
             + '" required maxlength="120" autocomplete="email">'
             '<button type="button" class="email-code-button" id="sendResetCode">Send Reset Code</button></div>'
             '<div class="email-code-feedback" id="resetCodeFeedback" aria-live="polite"></div></div>'
             '<div class="auth-field"><label for="resetVerificationCode">Reset code</label>'
             '<input id="resetVerificationCode" type="text" name="verification_code" class="otp-input" '
             'inputmode="numeric" pattern="[0-9]{6}" maxlength="6" required placeholder="6-digit code" '
             'autocomplete="one-time-code"></div>'
             + _pw_field('New password', 'pw', 'password') + PW_RULES_HTML
             + _pw_field('Confirm new password', 'pw2', 'confirm_password')
             + '<div id="pwMatch" class="pw-match"></div>'
             + '<button type="submit" class="auth-submit">Verify code &amp; reset password</button></form>'
             + '<div class="auth-note">If the email belongs to an active account, a 6-digit code will be sent. '
             'It expires in 5 minutes.</div>' + EMAIL_CODE_JS + PW_JS
             + '<div class="auth-links"><a href="/">&larr; Back to login</a></div>')
    return _auth_page('Forgot Password', 'Forgot password?',
                      'Verify your registered email and choose a new password.', inner, error)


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
    tab = 'reports' if request.path == '/report' else request.args.get('tab', 'overview')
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
    
    if tab == 'employees':
        if from_date and to_date:
            employees = conn.execute("SELECT * FROM employees WHERE created_date BETWEEN ? AND ? ORDER BY id DESC", (from_date, to_date)).fetchall()
        else:
            employees = conn.execute("SELECT * FROM employees ORDER BY id DESC").fetchall()
    else:
        employees = conn.execute("SELECT * FROM employees").fetchall()

    if tab == 'requisitions':
        if from_date and to_date:
            requisitions = conn.execute("SELECT * FROM requisitions WHERE created_date BETWEEN ? AND ?", (from_date, to_date)).fetchall()
        else:
            requisitions = conn.execute("SELECT * FROM requisitions").fetchall()
    else:
        requisitions = conn.execute("SELECT * FROM requisitions").fetchall()
        
    # Activity log: HR (and the owner) see everybody's; every other user sees ONLY his own activities.
    try:
        if is_hr():
            logs = conn.execute("SELECT * FROM activity_logs ORDER BY id DESC LIMIT 15").fetchall()
        else:
            logs = conn.execute("SELECT * FROM activity_logs WHERE actor_key=? ORDER BY id DESC LIMIT 15",
                                (session.get('actor_key') or '-',)).fetchall()
    except sqlite3.Error:
        if tab != 'reports':
            conn.close()
            raise
        app.logger.exception('Could not load optional activity log data for Report page')
        logs = []
    
    total_balance = sum(int(emp['balance'] or 0) for emp in employees)
    total_used = sum(int(emp['used'] or 0) for emp in employees)
    total_employees = len(employees)
    total_requisitions = len(requisitions)
    approved_requisitions = len([r for r in requisitions if r['status'] == 'Approved'])

    # Member activity KPIs use saved status; the new-member count remains balance-based.
    active_users = len([emp for emp in employees if emp['status'] == 'Active'])
    new_users = len([emp for emp in employees if int(emp['balance'] or 0) > 0])
    deactive_users = len([emp for emp in employees if emp['status'] == 'Deactive'])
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
    
    # Role-to-badge mapping: display label + CSS class for color-coded badge
    if is_owner():
        badge_class = 'Super Admin'
        badge_css = 'badge-admin'  # super admin gets admin-colored badge
    elif role == 'Admin':
        badge_class = 'Admin'
        badge_css = 'badge-admin'
    elif role == 'HR':
        badge_class = 'HR'
        badge_css = 'badge-hr'
    else:
        badge_class = 'Member'
        badge_css = 'badge-member'

    popup_action_js = ""
    if delete_msg or success_msg or request.args.get('denied'):
        _d_msg = js_str(fmt_msg(delete_msg)) if delete_msg else 'null'
        _s_icon, _s_title, _s_text = popup_info(success_msg) if success_msg else ('info', '', '')
        _p_icon = js_str(_s_icon) if success_msg else js_str('info')
        _p_title = js_str(_s_title) if success_msg else js_str('Access denied')
        _p_text = js_str(_s_text) if success_msg else js_str('You do not have permission to do that. Please ask the owner for access.')
        _p_color = ('#dc2626' if _s_icon == 'error' else '#2563EB') if success_msg else '#dc2626'
        _has_timer = bool(success_msg)
        popup_action_js = """
        <script>
        (function(){
            // Strip the flash trigger immediately so a reload never re-opens the modal.
            (function stripTrigger(){
                var u = new URL(window.location);
                var changed = false;
                if (u.searchParams.has('delete_msg')) { u.searchParams.delete('delete_msg'); changed = true; }
                if (u.searchParams.has('success_msg')) { u.searchParams.delete('success_msg'); changed = true; }
                if (u.searchParams.has('denied')) { u.searchParams.delete('denied'); changed = true; }
                if (changed) { window.history.replaceState({}, '', u); }
            })();
            document.addEventListener('DOMContentLoaded', function(){
                var cfg = "" + (_has_timer ? (
                    {icon: """ + _p_icon + """, title: """ + _p_title + """, text: """ + _p_text + """,
                     confirmButtonText: 'OK', confirmButtonColor: '""" + _p_color + """',
                     timer: 4000, timerProgressBar: true, allowEscapeKey: true, allowOutsideClick: true}
                ) : delete_msg ? (
                    {title: 'Moved to Recycle Bin!',
                     html: '<div style=\"font-size: 36px; margin: 12px 0; position: relative; height: 50px;\"><span class=\"falling-paper\" style=\"position: absolute; left: calc(50% - 22px);\">📄</span><span style=\"position: absolute; left: calc(50% - 15px); top: 15px;\">🗑️</span></div>' + """ + _d_msg + """,
                     icon: 'success', confirmButtonText: 'OK', confirmButtonColor: '#2563EB', allowEscapeKey: true, allowOutsideClick: true}
                ) : (
                    {icon: 'error', title: 'Access denied', text: 'You do not have permission to do that. Please ask the owner for access.', confirmButtonText: 'OK', confirmButtonColor: '#dc2626', allowEscapeKey: true, allowOutsideClick: true}
                ));
                Swal.fire(cfg).then(function(){
                    // Any dismissal (OK / Escape / backdrop / timer) refreshes the table + counts.
                    window.location.reload();
                });
            });
        })();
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
        content_area = '''
        <style>
          .dashboard-live-page { --dash-accent: var(--accent-primary, var(--t-accent, #10b981)); --dash-border: var(--accent-border, color-mix(in srgb, var(--dash-accent) 20%, transparent)); }
          .dashboard-live-page .dashboard-charts { display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;margin-bottom:14px; }
          .dashboard-live-page .dashboard-chart-card { position:relative;height:300px;display:flex;flex-direction:column;min-width:0;margin-bottom:0;border:1px solid var(--dash-border);border-radius:12px;background:color-mix(in srgb,var(--t-surface) 88%,transparent);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px);box-shadow:none; }
          .dashboard-live-page .dashboard-chart-title { flex:0 0 auto;padding:13px 16px 10px;border-bottom:1px solid var(--dash-border);color:var(--t-text2);font-size:13px;font-weight:650; }
          .dashboard-live-page .dashboard-chart-body { position:relative;flex:1;min-height:0;padding:12px 16px 16px; }
          .dashboard-live-page .dashboard-svg-chart { width:100%;height:100%;min-height:0; }
          .dashboard-live-page .dashboard-svg-chart svg { display:block;width:100%;height:100%;overflow:visible; }
          .dashboard-live-page .dashboard-chart-area { opacity:1;animation:dashboard-area-reveal 700ms ease 100ms; }
          .dashboard-live-page .dashboard-chart-line { filter:drop-shadow(0 1px 3px color-mix(in srgb,var(--dash-accent) 35%,transparent)); }
          .dashboard-live-page .dashboard-chart-point { transition:r 160ms ease; }
          .dashboard-live-page .dashboard-chart-point:hover { r:6; }
          .dashboard-live-page .dashboard-category-slice { transition:opacity 180ms ease,stroke-width 180ms ease;cursor:pointer; }
          .dashboard-live-page .dashboard-category-slice:hover { stroke-width:28; }
          .dashboard-live-page .dashboard-chart-bar { transform-box:fill-box;transform-origin:center bottom;animation:dashboard-bar-rise 550ms cubic-bezier(.2,.7,.25,1) both; }
          .dashboard-live-page .dashboard-chart-target { animation:dashboard-target-dash 5s linear infinite; }
          .dashboard-budget-tooltip { position:fixed;z-index:9999;pointer-events:none;min-width:min(190px,calc(100vw - 16px));max-width:min(280px,calc(100vw - 16px));max-height:calc(100vh - 16px);overflow:auto;padding:10px 12px;border:1px solid color-mix(in srgb,#10b981 38%,#f59e0b 24%,transparent);border-radius:9px;background:rgba(13,21,18,.96);color:#e8f1ec;box-shadow:0 8px 24px rgba(0,0,0,.32);font-size:12px;line-height:1.45; }
          .dashboard-budget-tooltip[hidden] { display:none; }
          .dashboard-budget-tooltip-name { margin-bottom:6px;color:#f4f7f5;font-weight:700;overflow-wrap:anywhere; }
          .dashboard-budget-tooltip-row { display:flex;justify-content:space-between;gap:14px;color:#b8c8bf; }
          .dashboard-budget-tooltip-row strong { color:#e8f1ec;font-variant-numeric:tabular-nums;white-space:nowrap; }
          .dashboard-live-page .dashboard-category-body { display:flex;align-items:center;gap:12px; }
          .dashboard-live-page #chart-category { flex:1 1 60%;min-width:0; }
          .dashboard-live-page .dashboard-category-legend { flex:1 1 40%;display:flex;flex-direction:column;gap:5px;max-height:100%;overflow:auto; }
          .dashboard-live-page .dashboard-category-legend button { display:flex;align-items:center;gap:7px;width:100%;padding:4px 2px;border:0!important;background:transparent!important;color:var(--t-text2)!important;box-shadow:none!important;text-align:left;font-size:11px;cursor:pointer; }
          .dashboard-live-page .dashboard-category-legend button:hover { color:var(--t-text)!important;transform:translateX(2px); }
          .dashboard-live-page .dashboard-category-swatch { flex:0 0 9px;width:9px;height:9px;border-radius:50%; }
          .dashboard-live-page .dashboard-category-label { flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap; }
          .dashboard-live-page .dashboard-category-percent { color:var(--t-muted);font-variant-numeric:tabular-nums; }
          .dashboard-live-page .dashboard-chart-empty { position:absolute;inset:12px 16px 16px;display:grid;place-items:center;color:var(--t-muted);font-size:13px;text-align:center; }
          .dashboard-live-page .dashboard-chart-empty[hidden] { display:none; }
          .dashboard-live-page .dashboard-chart-card-wide { grid-column:1/-1;height:270px; }
          @keyframes dashboard-area-reveal { from { opacity:0; } to { opacity:1; } }
          @keyframes dashboard-bar-rise { from { transform:scaleY(.04);opacity:.2; } to { transform:scaleY(1);opacity:.82; } }
          @keyframes dashboard-target-dash { to { stroke-dashoffset:-44; } }
          @media(max-width:640px) { .dashboard-live-page .dashboard-charts { grid-template-columns:1fr; } .dashboard-live-page .dashboard-chart-card-wide { grid-column:auto; } }
          @media(prefers-reduced-motion:reduce) { .dashboard-live-page *, .dashboard-live-page *::before { animation:none!important;transition:none!important;filter:none!important; } }
        </style>
        <div class="dashboard-live-page">
      <div class="dashboard-charts">
        <div class="panel dashboard-chart-card">
          <div class="dashboard-chart-title">Expense Trend</div>
          <div class="dashboard-chart-body"><div class="dashboard-svg-chart" id="chart-trend" role="img" aria-label="Expense trend"></div><div class="dashboard-chart-empty" hidden></div></div>
        </div>
        <div class="panel dashboard-chart-card">
          <div class="dashboard-chart-title">All Expenses By Category</div>
          <div class="dashboard-chart-body dashboard-category-body"><div class="dashboard-svg-chart" id="chart-category" role="img" aria-label="Expenses by category"></div><div class="dashboard-chart-empty" hidden></div></div>
        </div>
      </div>
      <div class="panel dashboard-chart-card dashboard-chart-card-wide">
        <div class="dashboard-chart-title">Expenses Vs Budget</div>
        <div class="dashboard-chart-body"><div class="dashboard-svg-chart" id="chart-budget" role="img" aria-label="Expenses compared with member balances"></div><div class="dashboard-chart-empty" hidden></div></div>
      </div>
</div>

      <script>
        (function(){
          'use strict';
          var root = document.documentElement;
          var currentData = null;
          var requestPending = false;
          var reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
          var numberFormat = new Intl.NumberFormat();
          var budgetTooltipPinned = false;
          var budgetTooltip = document.createElement('div');
          budgetTooltip.className = 'dashboard-budget-tooltip';
          budgetTooltip.setAttribute('role', 'tooltip');
          budgetTooltip.setAttribute('aria-hidden', 'true');
          budgetTooltip.hidden = true;
          document.body.appendChild(budgetTooltip);

          function themeColor(name, fallback) {
            return getComputedStyle(root).getPropertyValue(name).trim() || fallback;
          }
          function palette() {
            return {
              accent: themeColor('--accent-primary', '#10b981'),
              secondary: themeColor('--chart-2', '#34d399'),
              warning: themeColor('--chart-3', '#f59e0b'),
              danger: themeColor('--chart-4', '#ef4444'),
              cyan: themeColor('--chart-5', '#38bdf8'),
              text: themeColor('--t-text', '#e2e8f0'),
              muted: themeColor('--t-muted', '#94a3b8'),
              border: themeColor('--t-border', '#334155'),
              surface: themeColor('--t-surface', '#0f172a')
            };
          }
          function rgba(hex, alpha) {
            var match = String(hex).trim().match(/^#([0-9a-f]{6})$/i);
            if (!match) return hex;
            var raw = match[1];
            return 'rgba(' + parseInt(raw.slice(0, 2), 16) + ',' +
              parseInt(raw.slice(2, 4), 16) + ',' +
              parseInt(raw.slice(4, 6), 16) + ',' + alpha + ')';
          }
          function animateValue(id, rawValue) {
            var element = document.getElementById(id);
            if (!element) return;
            if (rawValue === null || rawValue === undefined || !Number.isFinite(Number(rawValue))) {
              element.textContent = '—';
              return;
            }
            var end = Number(rawValue);
            var start = Number(element.dataset.value || 0);
            element.dataset.value = String(end);
            if (reducedMotion || start === end) {
              element.textContent = numberFormat.format(end);
              return;
            }
            var startedAt = null;
            function step(now) {
              if (startedAt === null) startedAt = now;
              var progress = Math.min(1, (now - startedAt) / 650);
              var eased = 1 - Math.pow(1 - progress, 3);
              element.textContent = numberFormat.format(Math.round(start + (end - start) * eased));
              if (progress < 1) window.requestAnimationFrame(step);
            }
            window.requestAnimationFrame(step);
          }
          var svgNamespace = 'http://www.w3.org/2000/svg';
          function svgNode(name, attributes, text) {
            var node = document.createElementNS(svgNamespace, name);
            Object.keys(attributes || {}).forEach(function(key) { node.setAttribute(key, attributes[key]); });
            if (text !== undefined) node.textContent = text;
            return node;
          }
          function chartContainer(id, message, hasData) {
            var container = document.getElementById(id);
            if (!container) return null;
            var empty = container.parentElement.querySelector('.dashboard-chart-empty');
            empty.textContent = message;
            empty.hidden = hasData;
            container.hidden = !hasData;
            container.replaceChildren();
            return hasData ? container : null;
          }
          function addSvgTitle(node, text) {
            node.appendChild(svgNode('title', {}, text));
            return node;
          }
          function chartSvg(viewBox, label) {
            return svgNode('svg', { viewBox: viewBox, preserveAspectRatio: 'none', role: 'img', 'aria-label': label });
          }
          function addGrid(svg, width, left, right, top, bottom, maxValue, p) {
            var plotHeight = bottom - top;
            for (var i = 0; i <= 4; i++) {
              var y = top + plotHeight * i / 4;
              var value = maxValue * (4 - i) / 4;
              svg.appendChild(svgNode('line', { x1: left, y1: y, x2: width - right, y2: y, stroke: p.border, 'stroke-width': 1, opacity: 0.75 }));
              svg.appendChild(svgNode('text', { x: left - 8, y: y + 4, fill: p.muted, 'font-size': 10, 'text-anchor': 'end' }, numberFormat.format(Math.round(value))));
            }
          }
          function chartMaximum(values) {
            return values.reduce(function(maximum, value) {
              return Math.max(maximum, Number(value) || 0);
            }, 1);
          }
          function hideBudgetTooltip() {
            budgetTooltip.hidden = true;
            budgetTooltip.setAttribute('aria-hidden', 'true');
          }
          function showBudgetTooltip(event, details) {
            var touch = event.changedTouches && event.changedTouches[0] ||
              event.touches && event.touches[0];
            var clientX = touch ? touch.clientX : event.clientX;
            var clientY = touch ? touch.clientY : event.clientY;
            var heading = document.createElement('div');
            heading.className = 'dashboard-budget-tooltip-name';
            heading.textContent = details.name;
            var values = [
              ['Allocated balance', details.budget],
              ['Amount used', details.expense],
              ['Average target', details.target]
            ];
            budgetTooltip.replaceChildren(heading);
            values.forEach(function(item) {
              var row = document.createElement('div');
              row.className = 'dashboard-budget-tooltip-row';
              var label = document.createElement('span');
              label.textContent = item[0];
              var value = document.createElement('strong');
              value.textContent = numberFormat.format(item[1]);
              row.append(label, value);
              budgetTooltip.appendChild(row);
            });
            budgetTooltip.hidden = false;
            budgetTooltip.setAttribute('aria-hidden', 'false');
            var bounds = budgetTooltip.getBoundingClientRect();
            budgetTooltip.style.left = Math.max(8, Math.min(clientX + 14, window.innerWidth - bounds.width - 8)) + 'px';
            budgetTooltip.style.top = Math.max(8, Math.min(clientY + 14, window.innerHeight - bounds.height - 8)) + 'px';
          }
          function bindBudgetTooltip(node, details) {
            node.addEventListener('mouseenter', function(event) { showBudgetTooltip(event, details); });
            node.addEventListener('mousemove', function(event) {
              budgetTooltipPinned = false;
              showBudgetTooltip(event, details);
            });
            node.addEventListener('mouseleave', function() {
              if (!budgetTooltipPinned) hideBudgetTooltip();
            });
            node.addEventListener('touchstart', function(event) {
              budgetTooltipPinned = true;
              showBudgetTooltip(event, details);
            }, { passive: true });
            node.addEventListener('focus', function() {
              var bounds = node.getBoundingClientRect();
              showBudgetTooltip({ clientX: bounds.left + bounds.width / 2, clientY: bounds.top + bounds.height / 2 }, details);
            });
            node.addEventListener('blur', function() {
              if (!budgetTooltipPinned) hideBudgetTooltip();
            });
          }
          function smoothPath(points) {
            if (!points.length) return '';
            var path = 'M ' + points[0].x + ' ' + points[0].y;
            for (var i = 0; i < points.length - 1; i++) {
              var previous = points[Math.max(0, i - 1)];
              var current = points[i];
              var next = points[i + 1];
              var after = points[Math.min(points.length - 1, i + 2)];
              var c1x = current.x + (next.x - previous.x) / 6;
              var c1y = current.y + (next.y - previous.y) / 6;
              var c2x = next.x - (after.x - current.x) / 6;
              var c2y = next.y - (after.y - current.y) / 6;
              path += ' C ' + c1x + ' ' + c1y + ' ' + c2x + ' ' + c2y + ' ' + next.x + ' ' + next.y;
            }
            return path;
          }
          function renderTrend(trend, p) {
            var values = trend.data || [];
            var labels = trend.labels || [];
            var container = chartContainer('chart-trend', trend.empty_message || 'No expense data recorded for this period.', !!trend.has_data);
            if (!container) return;
            var width = 800, height = 220, left = 54, right = 18, top = 14, bottom = 184;
            var maxValue = chartMaximum(values) * 1.12;
            var svg = chartSvg('0 0 ' + width + ' ' + height, 'Expense trend chart');
            addGrid(svg, width, left, right, top, bottom, maxValue, p);
            var points = values.map(function(value, index) {
              var x = values.length < 2 ? (left + width - right) / 2 : left + index * (width - left - right) / (values.length - 1);
              var y = bottom - Number(value || 0) / maxValue * (bottom - top);
              return { x: x, y: y, value: Number(value || 0), label: labels[index] || '' };
            });
            [0, Math.floor((labels.length - 1) / 2), labels.length - 1].forEach(function(index, position, list) {
              if (index < 0 || (position && index === list[position - 1])) return;
              var point = points[index];
              if (point) svg.appendChild(svgNode('text', { x: point.x, y: 207, fill: p.muted, 'font-size': 10, 'text-anchor': position === 0 ? 'start' : position === list.length - 1 ? 'end' : 'middle' }, point.label));
            });
            if (points.length) {
              var line = smoothPath(points);
              var area = line + ' L ' + points[points.length - 1].x + ' ' + bottom + ' L ' + points[0].x + ' ' + bottom + ' Z';
              svg.appendChild(svgNode('path', { d: area, fill: rgba(p.accent, 0.14), class: 'dashboard-chart-area' }));
              var path = svgNode('path', { d: line, fill: 'none', stroke: p.accent, 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', class: 'dashboard-chart-line' });
              svg.appendChild(path);
              points.forEach(function(point) {
                var marker = svgNode('circle', { cx: point.x, cy: point.y, r: 4, fill: p.surface, stroke: p.accent, 'stroke-width': 2, class: 'dashboard-chart-point', tabindex: 0 });
                addSvgTitle(marker, point.label + ': ' + numberFormat.format(point.value));
                svg.appendChild(marker);
              });
              container.appendChild(svg);
              if (!reducedMotion) {
                var length = path.getTotalLength();
                path.style.strokeDasharray = length;
                path.style.strokeDashoffset = length;
                window.requestAnimationFrame(function() {
                  path.style.transition = 'stroke-dashoffset 900ms ease';
                  path.style.strokeDashoffset = 0;
                });
              }
            } else {
              container.appendChild(svg);
            }
          }
          function highlightCategory(svg, index) {
            svg.querySelectorAll('.dashboard-category-slice').forEach(function(slice, sliceIndex) {
              slice.setAttribute('opacity', index === null || sliceIndex === index ? '1' : '0.28');
            });
          }
          function renderCategory(category, p) {
            var values = category.data || [];
            var labels = category.labels || [];
            var container = chartContainer('chart-category', category.empty_message || 'No expense categories recorded yet.', !!category.has_data);
            if (!container) return;
            container.style.display = 'flex';
            container.style.alignItems = 'center';
            container.style.gap = '12px';
            var total = values.reduce(function(sum, value) { return sum + Number(value || 0); }, 0);
            var colors = [p.accent, p.secondary, p.warning, p.cyan, p.danger, '#a78bfa', '#f472b6', '#84cc16'];
            var svg = chartSvg('0 0 220 220', 'Expense amounts by category');
            svg.style.flex = '1 1 58%';
            svg.style.minWidth = '0';
            svg.setAttribute('preserveAspectRatio', 'xMidYMid meet');
            var centerX = 110, centerY = 110, radius = 70;
            var circumference = 2 * Math.PI * radius;
            svg.appendChild(svgNode('circle', { cx: centerX, cy: centerY, r: radius, fill: 'none', stroke: p.border, 'stroke-width': 24 }));
            var offset = 0;
            values.forEach(function(rawValue, index) {
              var value = Number(rawValue || 0);
              var length = total ? circumference * value / total : 0;
              var segmentLength = Math.max(0, length - 2);
              var slice = svgNode('circle', {
                cx: centerX, cy: centerY, r: radius, fill: 'none', stroke: colors[index % colors.length],
                'stroke-width': 24, 'stroke-dasharray': (reducedMotion ? segmentLength : 0) + ' ' + circumference,
                'stroke-dashoffset': -offset, transform: 'rotate(-90 ' + centerX + ' ' + centerY + ')',
                class: 'dashboard-category-slice', tabindex: 0
              });
              slice.dataset.dashArray = segmentLength + ' ' + circumference;
              addSvgTitle(slice, labels[index] + ': ' + numberFormat.format(value) + ' (' + (total ? Math.round(value / total * 100) : 0) + '%)');
              slice.addEventListener('mouseenter', function() { highlightCategory(svg, index); });
              slice.addEventListener('mouseleave', function() { highlightCategory(svg, null); });
              svg.appendChild(slice);
              if (!reducedMotion && segmentLength) {
                window.requestAnimationFrame(function() {
                  slice.style.transition = 'stroke-dasharray 700ms cubic-bezier(.2,.7,.25,1), opacity 180ms ease';
                  slice.style.strokeDasharray = slice.dataset.dashArray;
                });
              }
              offset += length;
            });
            svg.appendChild(svgNode('text', { x: centerX, y: centerY - 2, fill: p.text, 'font-size': 16, 'font-weight': 700, 'text-anchor': 'middle' }, numberFormat.format(total)));
            svg.appendChild(svgNode('text', { x: centerX, y: centerY + 18, fill: p.muted, 'font-size': 10, 'text-anchor': 'middle' }, 'total outflow'));
            var legend = document.createElement('div');
            legend.className = 'dashboard-category-legend';
            labels.forEach(function(label, index) {
              var value = Number(values[index] || 0);
              var button = document.createElement('button');
              button.type = 'button';
              button.setAttribute('aria-label', label + ': ' + numberFormat.format(value));
              var swatch = document.createElement('span');
              swatch.className = 'dashboard-category-swatch';
              swatch.style.backgroundColor = colors[index % colors.length];
              var name = document.createElement('span');
              name.className = 'dashboard-category-label';
              name.textContent = label;
              var percent = document.createElement('span');
              percent.className = 'dashboard-category-percent';
              percent.textContent = (total ? Math.round(value / total * 100) : 0) + '%';
              button.append(swatch, name, percent);
              button.addEventListener('mouseenter', function() { highlightCategory(svg, index); });
              button.addEventListener('mouseleave', function() { highlightCategory(svg, null); });
              legend.appendChild(button);
            });
            container.append(svg, legend);
          }
          function renderBudget(comparison, p) {
            budgetTooltipPinned = false;
            hideBudgetTooltip();
            var labels = comparison.labels || [];
            var budgets = comparison.budget || [];
            var expenses = comparison.expense || [];
            var targets = comparison.target || [];
            var container = chartContainer('chart-budget', 'No member balance data available yet.', !!comparison.has_data);
            if (!container) return;
            var width = 900, height = 220, left = 58, right = 18, top = 28, bottom = 174;
            var maxValue = chartMaximum(budgets.concat(expenses, targets)) * 1.16;
            var svg = chartSvg('0 0 ' + width + ' ' + height, 'Allocated member balances and amounts used');
            addGrid(svg, width, left, right, top, bottom, maxValue, p);
            var groupWidth = (width - left - right) / labels.length;
            var barWidth = Math.min(24, groupWidth * 0.28);
            var targetPoints = [];
            labels.forEach(function(label, index) {
              var center = left + groupWidth * (index + 0.5);
              var budget = Number(budgets[index] || 0);
              var expense = Number(expenses[index] || 0);
              var baseY = bottom;
              var budgetY = bottom - budget / maxValue * (bottom - top);
              var expenseY = bottom - expense / maxValue * (bottom - top);
              var budgetBar = svgNode('rect', { x: center - barWidth - 2, y: budgetY, width: barWidth, height: Math.max(0, baseY - budgetY), rx: 4, fill: p.accent, opacity: 0.82, tabindex: 0, class: 'dashboard-chart-bar' });
              budgetBar.style.animationDelay = (index * 45) + 'ms';
              var tooltipDetails = { name: label, budget: budget, expense: expense, target: Number(targets[index] || 0) };
              budgetBar.setAttribute('aria-label', label + ' — allocated balance: ' + numberFormat.format(budget));
              addSvgTitle(budgetBar, label + ' — allocated balance: ' + numberFormat.format(budget));
              bindBudgetTooltip(budgetBar, tooltipDetails);
              var expenseBar = svgNode('rect', { x: center + 2, y: expenseY, width: barWidth, height: Math.max(0, baseY - expenseY), rx: 4, fill: p.secondary, opacity: 0.82, tabindex: 0, class: 'dashboard-chart-bar' });
              expenseBar.style.animationDelay = (index * 45 + 40) + 'ms';
              expenseBar.setAttribute('aria-label', label + ' — amount used: ' + numberFormat.format(expense));
              addSvgTitle(expenseBar, label + ' — amount used: ' + numberFormat.format(expense));
              bindBudgetTooltip(expenseBar, tooltipDetails);
              svg.append(budgetBar, expenseBar);
              var targetY = bottom - Number(targets[index] || 0) / maxValue * (bottom - top);
              targetPoints.push({ x: center, y: targetY, details: tooltipDetails });
            });
            if (targetPoints.length) {
              var targetPath = targetPoints.map(function(point, index) { return (index ? 'L ' : 'M ') + point.x + ' ' + point.y; }).join(' ');
              var targetLine = svgNode('path', { d: targetPath, fill: 'none', stroke: p.warning, 'stroke-width': 2, 'stroke-dasharray': '6 5', class: 'dashboard-chart-target' });
              addSvgTitle(targetLine, 'Average allocation target: ' + numberFormat.format(targets[0] || 0));
              svg.appendChild(targetLine);
              targetPoints.forEach(function(point) {
                var targetHit = svgNode('circle', {
                  cx: point.x, cy: point.y, r: 10, fill: 'transparent', 'pointer-events': 'all',
                  tabindex: 0, class: 'dashboard-budget-hit',
                  'aria-label': point.details.name + ' — average target: ' + numberFormat.format(point.details.target)
                });
                addSvgTitle(targetHit, point.details.name + ' — average target: ' + numberFormat.format(point.details.target));
                bindBudgetTooltip(targetHit, point.details);
                svg.appendChild(targetHit);
              });
            }
            var keyY = 14;
            [[p.accent, 'Allocated balance'], [p.secondary, 'Amount used'], [p.warning, 'Average target']].forEach(function(item, index) {
              var x = left + index * 190;
              svg.appendChild(svgNode('rect', { x: x, y: keyY - 7, width: 10, height: 10, rx: 2, fill: item[0] }));
              svg.appendChild(svgNode('text', { x: x + 15, y: keyY + 2, fill: p.muted, 'font-size': 10 }, item[1]));
            });
            container.appendChild(svg);
          }
          function renderCharts(data) {
            var p = palette();
            renderTrend(data.trend || { labels: [], data: [] }, p);
            renderCategory(data.category || { labels: [], data: [] }, p);
            renderBudget(data.budget_vs_expense || { labels: [], budget: [], expense: [], target: [] }, p);
          }
          function renderDashboard(data) {
            animateValue('kpi-active', data.active_users);
            animateValue('kpi-new', data.new_users);
            animateValue('kpi-deactive', data.deactive_users);
            animateValue('kpi-total', data.total_employees);
            renderCharts(data);
          }
          function setLiveState(label, isError) {
            var indicator = document.querySelector('.live-indicator');
            if (!indicator) return;
            indicator.textContent = label;
            indicator.classList.toggle('is-error', !!isError);
          }
          function fetchStats() {
            if (requestPending || document.hidden) return;
            requestPending = true;
            var button = document.querySelector('.btn-refresh');
            if (button) button.disabled = true;
            setLiveState('Refreshing…', false);
            fetch('/api/dashboard-live', { credentials: 'same-origin', cache: 'no-store', headers: { 'X-Requested-With': 'XMLHttpRequest' } })
              .then(function(response) {
                if (!response.ok) throw new Error('Dashboard data request failed: HTTP ' + response.status);
                var contentType = response.headers.get('content-type') || '';
                if (contentType.indexOf('application/json') === -1) throw new Error('Dashboard data response was not JSON.');
                return response.json();
              })
              .then(function(data) {
                currentData = data;
                renderDashboard(data);
                var time = data.updated_at ? new Date(data.updated_at) : new Date();
                setLiveState('Live · ' + time.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' }), false);
              })
              .catch(function(error) {
                console.error('Could not refresh dashboard data.', error);
                setLiveState('Offline · retrying', true);
              })
              .finally(function() {
                requestPending = false;
                if (button) button.disabled = false;
              });
          }
          var refreshButton = document.querySelector('.btn-refresh');
          if (refreshButton) refreshButton.addEventListener('click', fetchStats);
          document.addEventListener('visibilitychange', function() { if (!document.hidden) fetchStats(); });
          document.addEventListener('touchstart', function(event) {
            if (!event.target.closest || !event.target.closest('.dashboard-budget-hit, .dashboard-chart-bar')) {
              budgetTooltipPinned = false;
              hideBudgetTooltip();
            }
          }, { passive: true });
          window.setInterval(fetchStats, 12000);
          new MutationObserver(function() { if (currentData) renderCharts(currentData); })
            .observe(root, { attributes: true, attributeFilter: ['data-theme'] });
          fetchStats();
        })();
      </script>
        '''
    elif tab == 'employees':
        add_member_modal_html = ''
        member_settings = load_settings()
        active_operators = member_settings.get('active_operators', DEFAULT_SETTINGS['active_operators'])
        if isinstance(active_operators, str):
            active_operators = [x.strip() for x in active_operators.split(',') if x.strip()]
        operator_options = ''.join(
            f'<option value="{esc(operator)}">{esc(operator)}</option>'
            for operator in active_operators
        )
        edit_operator_values = list(active_operators)
        for employee in employees:
            existing_operator = employee['operator']
            if existing_operator and existing_operator not in edit_operator_values:
                edit_operator_values.append(existing_operator)
        edit_operator_options = ''.join(
            f'<option value="{esc(operator)}">{esc(operator)}</option>'
            for operator in edit_operator_values
        )
        can_edit_member = perm('members', 'edit')
        can_delete_member = perm('members', 'delete')
        can_print_member = perm('members', 'view')
        member_rows = []
        for serial, employee in enumerate(employees, 1):
            balance = int(employee['balance'] or 0)
            member_status = 'Active' if str(employee['status'] or '').casefold() == 'active' else 'Deactive'
            if member_status == 'Active':
                status, status_class = 'Active', 'member-status-active'
            else:
                status, status_class = 'Deactive', 'member-status-deactive'
            member_rows.append(
                f'''<tr>
                  <td>#{serial}</td>
                  <td>{esc(employee['name'])}</td>
                  <td>{esc(employee['designation'])}</td>
                  <td>{esc(employee['phone'])}</td>
                  <td>{esc(employee['operator'])}</td>
                  <td><span class="member-status {status_class}">{status}</span></td>
                  <td class="member-actions-cell">
                    <button class="member-action-trigger" type="button" aria-label="Actions for {esc(employee['name'])}" aria-haspopup="menu" aria-expanded="false"
                      data-member-id="{employee['id']}" data-member-name="{esc(employee['name'])}" data-member-phone="{esc(employee['phone'])}"
                      data-member-designation="{esc(employee['designation'])}" data-member-operator="{esc(employee['operator'])}"
                      data-member-balance="{balance}" data-member-status="{status}">⋮</button>
                  </td>
                </tr>'''
            )
        member_table_body = ''.join(member_rows) or '<tr class="member-empty-row"><td colspan="7"><div class="full-width-empty-state">No employees found.</div></td></tr>'
        if perm('members', 'add'):
            show_add_member = request.args.get('show_add_member') == '1'
            add_member_modal_html = f'''
                <div id="addMemberModal" style="display: {'flex' if show_add_member else 'none'}; position: fixed; inset: 0; z-index: 2000; justify-content: center; align-items: center;">
                  <div class="add-member-dialog" role="dialog" aria-modal="true" aria-labelledby="addMemberTitle">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 18px;">
                      <h3 id="addMemberTitle" style="margin: 0;">Add Member</h3>
                      <a href="/dashboard?tab=employees" aria-label="Close Add Member form" style="font-size: 24px; color: var(--text-muted); text-decoration: none;">&times;</a>
                    </div>
                    <form class="add-member-form" action="/add_employee" method="POST">
                      <label class="add-member-form-full">Name<input name="name" type="text" required></label>
                      <label>Phone<input name="phone" type="tel" inputmode="numeric" pattern="01[0-9]{{9}}" maxlength="11" required></label>
                      <label>Designation<input name="designation" type="text" required></label>
                      <label>Operator<select name="operator" required>{operator_options}</select></label>
                      <label>Starting Balance<input name="starting_balance" type="number" min="0" max="{esc(member_settings.get('max_balance', 100000))}" placeholder="0"></label>
                      <div class="add-member-form-actions">
                        <a href="/dashboard?tab=employees">Cancel</a>
                        <button type="submit">Add Member</button>
                      </div>
                    </form>
                  </div>
                </div>
            '''
        content_area = '''
                <style>
                  html .d3-page.d3-p-employees #addMemberModal {
                    box-sizing: border-box;
                    padding: 12px;
                    overflow: auto;
                    overscroll-behavior: contain;
                    background: rgba(15, 23, 42, .72) !important;
                    border: 0 !important;
                    border-radius: 0 !important;
                    box-shadow: none !important;
                  }
                  .add-member-dialog {
                    box-sizing: border-box;
                    width: min(100%, 560px);
                    min-width: 0;
                    margin: auto;
                    max-height: 90vh;
                    overflow-x: hidden;
                    overflow-y: auto;
                    padding: 24px;
                    border: 1px solid var(--banner-border);
                    border-radius: 16px;
                    background: var(--card-surface);
                    color: var(--t-text);
                    box-shadow: inset 0 1px 0 color-mix(in srgb,var(--accent-secondary) 20%,transparent), 0 6px 0 var(--t-head), 0 24px 48px rgba(0, 0, 0, .55);
                  }
                  .add-member-dialog h3 {
                    color: var(--accent-secondary) !important;
                  }
                  .add-member-form {
                    display: grid;
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                    gap: 14px;
                  }
                  html .d3-page.d3-p-employees .add-member-form label {
                    display: grid;
                    min-width: 0;
                    gap: 6px;
                    color: var(--accent-secondary) !important;
                    font-size: 13px;
                    font-weight: 600;
                  }
                  html .d3-page.d3-p-employees .add-member-form input,
                  html .d3-page.d3-p-employees .add-member-form select {
                    display: block;
                    box-sizing: border-box;
                    width: 100%;
                    height: 42px;
                    padding: 0 12px;
                    border: 1px solid var(--banner-border) !important;
                    border-radius: 8px;
                    background: var(--t-input) !important;
                    color: var(--t-text) !important;
                    font: inherit;
                  }
                  .add-member-form input:focus-visible,
                  .add-member-form select:focus-visible {
                    outline: 2px solid var(--accent-primary);
                    outline-offset: 1px;
                  }
                  .add-member-form-full,
                  .add-member-form-actions {
                    grid-column: 1 / -1;
                  }
                  .add-member-form-actions {
                    display: flex;
                    justify-content: flex-end;
                    gap: 10px;
                    margin-top: 4px;
                  }
                  .add-member-form-actions a,
                  .d3-page.d3-p-employees .add-member-form-actions button {
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    min-height: 42px;
                    box-sizing: border-box;
                    padding: 0 16px;
                    border: 1px solid var(--banner-border);
                    border-radius: 8px;
                    text-decoration: none;
                    font-weight: 700;
                  }
                  html .d3-page.d3-p-employees .add-member-form-actions a {
                    background: var(--t-surface2) !important;
                    color: var(--accent-secondary) !important;
                    border-color: var(--banner-border) !important;
                  }
                  .d3-page.d3-p-employees .add-member-form-actions button {
                    background: linear-gradient(180deg,var(--accent-secondary),var(--accent-primary)) !important;
                    color: var(--t-onaccent) !important;
                    cursor: pointer;
                    box-shadow: 0 4px 0 var(--d-hov), 0 10px 20px var(--glow-color);
                  }
                  @media (max-width: 560px) {
                    .add-member-dialog {
                      padding: 18px;
                    }
                    .add-member-form {
                      grid-template-columns: minmax(0, 1fr);
                    }
                    .add-member-form-full,
                    .add-member-form-actions {
                      grid-column: 1;
                    }
                  }
                  .d3-page.d3-p-employees .d3-hero .d3-toolbar {
                    margin: 0 0 0 auto !important;
                    padding: 0 !important;
                    background: transparent !important;
                    border: 0 !important;
                    box-shadow: none !important;
                  }
                  .d3-page.d3-p-employees .d3-hero .d3-toolbar a {
                    display: inline-flex;
                    align-items: center;
                    gap: 8px;
                    padding: 10px 16px;
                    border: 1px solid var(--accent-border) !important;
                    border-radius: 9px;
                    background: var(--t-surface2) !important;
                    color: var(--accent-secondary) !important;
                    font-weight: 700;
                    text-decoration: none;
                    box-shadow: none !important;
                  }
                  .member-actions-cell { text-align: center; }
                  html .d3-page.d3-p-employees .member-action-trigger {
                    display: inline-flex;
                    align-items: center;
                    justify-content: center;
                    width: 36px;
                    height: 36px;
                    visibility: visible;
                    opacity: 1;
                    border: 1px solid var(--accent-border) !important;
                    border-radius: 9px;
                    background: var(--t-surface2) !important;
                    color: var(--accent-secondary) !important;
                    font-size: 22px;
                    line-height: 1;
                    cursor: pointer;
                    box-shadow: none !important;
                  }
                  html .d3-page.d3-p-employees .member-action-trigger:hover,
                  html .d3-page.d3-p-employees .member-action-trigger:focus-visible {
                    outline: 2px solid var(--accent-primary);
                    outline-offset: 2px;
                  }
                  html .d3-page.d3-p-employees .member-action-trigger:hover { transform: translateY(-1px); }
                  html .d3-page.d3-p-employees .member-action-trigger:active { transform: translateY(1px); box-shadow: none !important; }
                  .member-action-portal {
                    position: fixed;
                    z-index: 9999;
                    min-width: 168px;
                    padding: 6px;
                    border: 1px solid var(--banner-border);
                    border-radius: 10px;
                    background: var(--card-surface);
                    box-shadow: 0 16px 38px rgba(0, 0, 0, .45);
                  }
                  .member-action-portal[hidden] { display: none !important; }
                  .member-action-portal button {
                    display: block;
                    width: 100%;
                    padding: 9px 11px;
                    border: 0;
                    border-radius: 6px;
                    background: transparent;
                    color: var(--accent-secondary);
                    font: inherit;
                    text-align: left;
                    cursor: pointer;
                  }
                  .member-action-portal button:hover:not(:disabled) { background: color-mix(in srgb,var(--accent-primary) 16%,transparent); }
                  .member-action-portal button[data-member-action="delete"] { color: #FCA5A5; }
                  .member-action-portal button:disabled { opacity: .48; cursor: not-allowed; }
                  .member-edit-overlay {
                    position: fixed;
                    inset: 0;
                    z-index: 5000;
                    display: none;
                    align-items: center;
                    justify-content: center;
                    box-sizing: border-box;
                    padding: 16px;
                    overflow: auto;
                    overscroll-behavior: contain;
                    background: rgba(5, 10, 20, .76);
                  }
                  .member-edit-overlay.open { display: flex; }
                  .member-edit-dialog {
                    box-sizing: border-box;
                    width: min(100%, 560px);
                    min-width: 0;
                    margin: auto;
                    max-height: 90vh;
                    overflow-y: auto;
                    padding: 24px;
                    border: 1px solid var(--banner-border);
                    border-radius: 16px;
                    background: var(--card-surface);
                    color: var(--t-text);
                    box-shadow: inset 0 1px 0 color-mix(in srgb,var(--accent-secondary) 18%,transparent), 0 6px 0 var(--t-head), 0 22px 60px rgba(0, 0, 0, .55);
                  }
                  .member-edit-dialog .user-modal-close {
                    border: 0;
                    background: transparent;
                    color: var(--accent-secondary);
                    font-size: 26px;
                    cursor: pointer;
                  }
                  .member-edit-form {
                    display: grid;
                    grid-template-columns: repeat(2, minmax(0, 1fr));
                    gap: 14px;
                  }
                  .member-edit-form label {
                    display: grid;
                    min-width: 0;
                    gap: 6px;
                    color: var(--accent-primary);
                    font-size: 13px;
                    font-weight: 600;
                  }
                  .member-edit-form input,
                  .member-edit-form select {
                    box-sizing: border-box;
                    width: 100%;
                    height: 42px;
                    padding: 0 12px;
                    border: 1px solid var(--banner-border);
                    border-radius: 8px;
                    background: var(--t-input);
                    color: var(--t-text);
                    font: inherit;
                  }
                  .member-edit-form .member-edit-full,
                  .member-edit-form .member-edit-actions { grid-column: 1 / -1; }
                  .member-edit-actions {
                    display: flex;
                    justify-content: flex-end;
                    gap: 10px;
                    margin-top: 4px;
                  }
                  .member-edit-actions button {
                    min-height: 40px;
                    padding: 0 14px;
                    border: 1px solid var(--banner-border);
                    border-radius: 8px;
                    background: linear-gradient(180deg,var(--accent-secondary),var(--accent-primary));
                    color: var(--t-onaccent);
                    font-weight: 700;
                    cursor: pointer;
                  }
                  .member-edit-actions button[type="button"] {
                    background: transparent;
                    color: var(--accent-secondary);
                  }
                  @media (max-width: 560px) {
                    .member-edit-dialog { padding: 18px; }
                    .member-edit-form { grid-template-columns: minmax(0, 1fr); }
                    .member-edit-form .member-edit-full,
                    .member-edit-form .member-edit-actions { grid-column: 1; }
                  }
                  .members-table-wrap {
                    overflow-x: auto;
                    border: 1px solid var(--accent-border);
                    border-radius: 10px;
                    padding: 16px;
                    background: var(--t-surface);
                    box-shadow: none;
                  }
                  .full-width-empty-state {
                    box-sizing: border-box;
                    width: 100%;
                    border: 1px solid rgba(34, 197, 94, 0.25);
                    border-radius: 10px;
                    padding: 18px 20px;
                    text-align: center;
                    color: #e5e7eb;
                    margin-top: 10px;
                  }
                  html .d3-page.d3-p-employees .members-table tbody tr.member-empty-row td {
                    padding: 0 !important;
                    border: 0 !important;
                    background: transparent !important;
                    box-shadow: none !important;
                  }
                  html .d3-page.d3-p-employees .members-table thead tr {
                    background: var(--t-surface2) !important;
                  }
                  html .d3-page.d3-p-employees .members-table thead th {
                    background: transparent !important;
                    color: var(--t-text) !important;
                    border-color: var(--accent-border) !important;
                    box-shadow: none !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody tr {
                    background: var(--t-surface) !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody td {
                    background: transparent !important;
                    color: var(--t-text) !important;
                    border-top: 1px solid var(--accent-border) !important;
                    border-bottom: 1px solid var(--accent-border) !important;
                    box-shadow: none !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody td:first-child {
                    border-left: 1px solid var(--accent-border) !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody td:last-child {
                    border-right: 1px solid var(--accent-border) !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody tr:hover {
                    background: var(--t-surface2) !important;
                  }
                  html .d3-page.d3-p-employees .members-table tbody tr:hover td {
                    background: transparent !important;
                    color: var(--t-text) !important;
                  }
                  html .d3-page.d3-p-employees .members-table .member-status {
                    display: inline-flex;
                    padding: 4px 10px;
                    border: 1px solid;
                    border-radius: 999px;
                    font-size: 12px;
                    font-weight: 700;
                    white-space: nowrap;
                  }
                  html .d3-page.d3-p-employees .members-table .member-status-active {
                    color: #BBF7D0 !important;
                    background: rgba(34, 197, 94, .13) !important;
                    border-color: rgba(74, 222, 128, .65) !important;
                  }
                  html .d3-page.d3-p-employees .members-table .member-status-deactive {
                    color: var(--accent-secondary) !important;
                    background: color-mix(in srgb,var(--accent-primary) 13%,transparent) !important;
                    border-color: var(--accent-primary) !important;
                  }
                  html .d3-page.d3-p-employees .members-table .member-status-inactive {
                    color: #E2E8F0 !important;
                    background: rgba(148, 163, 184, .14) !important;
                    border-color: #94A3B8 !important;
                  }
                </style>
                <div class="members-table-wrap">
                  <table class="members-table" style="width: 100%; border-collapse: collapse; font-size: 13px;">
                    <thead>
                      <tr style="border-bottom: 2px solid var(--border); padding-bottom: 8px;">
                        <th style="width: 6%;">#</th>
                        <th style="width: 23%;">NAME</th>
                        <th style="width: 20%;">DESIGNATION</th>
                        <th style="width: 17%;">PHONE</th>
                        <th style="width: 14%;">OPERATOR</th>
                        <th style="width: 10%;">STATUS</th>
                        <th style="width: 10%;">ACTIONS</th>
                      </tr>
                    </thead>
                    <tbody>__MEMBER_TABLE_BODY__</tbody>
                  </table>
                </div>
                '''.replace('__MEMBER_TABLE_BODY__', member_table_body)
        member_edit_modal_html = ''
        if can_edit_member:
            member_edit_modal_html = f'''
                <div id="editMemberModal" class="member-edit-overlay" role="dialog" aria-modal="true" aria-hidden="true" aria-labelledby="editMemberTitle">
                  <div class="member-edit-dialog">
                    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:18px;">
                      <h3 id="editMemberTitle" style="margin:0;color:var(--accent-secondary);">Edit Member</h3>
                      <button type="button" class="user-modal-close" aria-label="Close Edit Member form" onclick="closeMemberEditor()">×</button>
                    </div>
                    <form class="member-edit-form" method="POST" action="/edit_member">
                      <input type="hidden" name="emp_id" id="editMemberId">
                      <label class="member-edit-full">Name<input id="editMemberName" name="name" type="text" required></label>
                      <label>Phone<input id="editMemberPhone" name="phone" type="tel" inputmode="numeric" pattern="01[0-9]{{9}}" maxlength="11" required></label>
                      <label>Designation<input id="editMemberDesignation" name="designation" type="text" required></label>
                      <label>Operator<select id="editMemberOperator" name="operator" required>{edit_operator_options}</select></label>
                      <label>Starting Balance<input id="editMemberBalance" name="balance" type="number" min="0" placeholder="0"></label>
                      <label>Status<select id="editMemberStatus" name="status" required><option value="Active">Active</option><option value="Deactive">Deactive</option></select></label>
                      <div class="member-edit-actions">
                        <button type="button" onclick="closeMemberEditor()">Cancel</button>
                        <button type="submit">Save Changes</button>
                      </div>
                    </form>
                  </div>
                </div>
            '''
        member_action_menu_html = f'''
                <div id="memberActionMenu" class="member-action-portal" role="menu" aria-label="Member actions" hidden>
                  <button type="button" role="menuitem" data-member-action="edit"{'' if can_edit_member else ' disabled'}>Edit</button>
                  <button type="button" role="menuitem" data-member-action="print"{'' if can_print_member else ' disabled'}>Print</button>
                  <button type="button" role="menuitem" data-member-action="delete"{'' if can_delete_member else ' disabled'}>Delete</button>
                </div>
        '''
        member_action_script = '''
                <script>
                (function() {
                  var menu = document.getElementById('memberActionMenu');
                  if (!menu) return;
                  var editor = document.getElementById('editMemberModal');
                  var activeTrigger = null;
                  document.body.appendChild(menu);
                  if (editor) document.body.appendChild(editor);

                  function closeMenu() {
                    menu.hidden = true;
                    if (activeTrigger) activeTrigger.setAttribute('aria-expanded', 'false');
                    activeTrigger = null;
                  }

                  function openMenu(trigger) {
                    if (activeTrigger === trigger) {
                      closeMenu();
                      return;
                    }
                    closeMenu();
                    activeTrigger = trigger;
                    trigger.setAttribute('aria-expanded', 'true');
                    menu.hidden = false;
                    var rect = trigger.getBoundingClientRect();
                    var menuRect = menu.getBoundingClientRect();
                    var left = Math.max(8, Math.min(rect.right - menuRect.width, window.innerWidth - menuRect.width - 8));
                    var top = rect.bottom + 6;
                    if (top + menuRect.height > window.innerHeight - 8) {
                      top = Math.max(8, rect.top - menuRect.height - 6);
                    }
                    menu.style.left = left + 'px';
                    menu.style.top = top + 'px';
                  }

                  function closeMemberEditor() {
                    if (!editor) return;
                    editor.classList.remove('open');
                    editor.setAttribute('aria-hidden', 'true');
                    document.body.style.overflow = '';
                  }
                  window.closeMemberEditor = closeMemberEditor;

                  function openMemberEditor(member) {
                    if (!editor) return;
                    document.getElementById('editMemberId').value = member.id;
                    document.getElementById('editMemberName').value = member.name;
                    document.getElementById('editMemberPhone').value = member.phone;
                    document.getElementById('editMemberDesignation').value = member.designation;
                    document.getElementById('editMemberOperator').value = member.operator;
                    document.getElementById('editMemberBalance').value = member.balance;
                    document.getElementById('editMemberStatus').value = member.status;
                    editor.classList.add('open');
                    editor.setAttribute('aria-hidden', 'false');
                    document.body.style.overflow = 'hidden';
                    document.getElementById('editMemberName').focus();
                  }

                  document.addEventListener('click', function(event) {
                    var trigger = event.target.closest('.member-action-trigger');
                    if (trigger) {
                      event.preventDefault();
                      openMenu(trigger);
                      return;
                    }
                    var action = event.target.closest('[data-member-action]');
                    if (action && menu.contains(action)) {
                      if (action.disabled || !activeTrigger) return;
                      var member = {
                        id: activeTrigger.dataset.memberId,
                        name: activeTrigger.dataset.memberName,
                        phone: activeTrigger.dataset.memberPhone,
                        designation: activeTrigger.dataset.memberDesignation,
                        operator: activeTrigger.dataset.memberOperator,
                        balance: activeTrigger.dataset.memberBalance,
                        status: activeTrigger.dataset.memberStatus
                      };
                      closeMenu();
                      if (action.dataset.memberAction === 'edit') openMemberEditor(member);
                      if (action.dataset.memberAction === 'print') window.open('/print_member/' + encodeURIComponent(member.id), '_blank', 'noopener');
                      if (action.dataset.memberAction === 'delete') confirmDelete(member.id, member.name);
                      return;
                    }
                    if (editor && event.target === editor) closeMemberEditor();
                    if (!menu.contains(event.target)) closeMenu();
                  });

                  window.addEventListener('scroll', closeMenu, true);
                  window.addEventListener('resize', closeMenu);
                  document.addEventListener('keydown', function(event) {
                    if (event.key === 'Escape') {
                      closeMenu();
                      closeMemberEditor();
                    }
                  });
                })();
                </script>
        '''
        content_area += member_edit_modal_html + member_action_menu_html + member_action_script
        content_area += add_member_modal_html
        if request.args.get('show_add_member') == '1' and perm('members', 'add'):
            content_area += '<script>document.body.style.overflow = "hidden";</script>'
    elif tab == 'ai_slide':
        content_area = render_template(
            'ai_slide.html',
            slide_types=SLIDE_TYPES,
            slide_themes=SLIDE_THEMES,
            slide_user=session.get('name') or session.get('user') or 'User',
            slide_user_url='/dashboard?tab=users' if perm('users', 'view') else '/dashboard?tab=overview',
        )
    elif tab == 'requisitions':
        req_rows = ""
        if requisitions:
            # Auto-serial display IDs: #1, #2, ...
            serial = 1
            for req in requisitions:
                if req['status'] == "Pending":
                    status_badge = '<span class="badge badge-pending">Pending</span>'
                elif req['status'] == "Approved":
                    status_badge = '<span class="badge badge-approved">Approved</span>'
                else:
                    status_badge = '<span class="badge badge-rejected">Rejected</span>'
                
                req_note = str(req['remark'] or '').strip() if 'remark' in req.keys() else ''
                req_status = str(req['status'] or '').strip().casefold()
                note_cell = (
                    '<span class="requisition-note" title="' + esc(req_note) + '">' + esc(req_note) + '</span>'
                    if req_note and req_status in ('rejected', 'pending') else '-'
                )

                approve_links = ""
                if perm('requisitions', 'approve') and req['status'] == "Pending":
                    approve_links = f'''
                        <a href="/update_requisition/{req['id']}/Approved" style="color: #10b981; font-weight: bold; text-decoration: none;">Approve</a>
                        <a href="#" onclick="rejectRequisition({req['id']}); return false;" style="color: #dc2626; font-weight: bold; text-decoration: none;">Reject</a>
                    '''

                r_type_js = js_attr(req['type'])
                r_details_js = js_attr(req['details'])
                _r_edit = ('<a href="#" onclick="openEditReqModal(' + str(req['id']) + ', ' + r_type_js + ', ' + r_details_js + '); return false;">✏️ Edit</a>') if perm('requisitions', 'edit') else ''
                _r_del = ('<a href="#" onclick="confirmDeleteReq(' + str(req['id']) + '); return false;" class="delete-item">🗑️ Delete</a>') if perm('requisitions', 'delete') else ''

                action_dropdown = f'''
                    <div class="dropdown" id="dropdown-{req['id']}">
                        <button type="button" onclick="toggleRowDropdown({req['id']}, event)" class="dropbtn">⋮</button>
                        <div class="dropdown-content" id="dropdown-content-{req['id']}" data-dropdown-owner="dropdown-{req['id']}">
                            {_r_edit}
                            <a href="/print_requisition/{req['id']}" target="_blank">🖨️ Print</a>
                            {_r_del}
                        </div>
                    </div>
                '''
                
                req_checkbox = f'<input type="checkbox" name="req_ids" value="{req["id"]}" class="req-checkbox" onchange="checkSelectedCount(\'req-checkbox\', \'bulkDeleteReqBtn\')">' if perm('requisitions', 'delete') else ''
                req_id_cell = f'<td class="req-id-cell">{req_checkbox}<span>#{serial}</span></td>'

                req_rows += f'''
                    <tr>
                        {req_id_cell}
                        <td><b>{esc(req['emp_name'])}</b></td>
                        <td>{esc(req['type'])}</td>
                        <td>{esc(req['details'])}</td>
                        <td>{status_badge}</td>
                        <td>{note_cell}</td>
                        <td>
                            <div style="display: flex; align-items: center; justify-content: flex-end; gap: 10px;">
                                {approve_links}
                                {action_dropdown}
                            </div>
                        </td>
                    </tr>
                '''
                serial += 1

        if not req_rows:
            req_rows = '<tr class="req-empty-row"><td colspan="7"><div class="full-width-empty-state">No requisitions found.</div></td></tr>'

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

        req_bulk_btn = ''
        req_id_header = '<th class="req-id-cell">ID</th>'
        if perm('requisitions', 'delete'):
            req_bulk_btn = '<button type="button" id="bulkDeleteReqBtn" onclick="submitBulkDelete(\'bulkDeleteReqForm\', \'requisition\', \'req-checkbox\')" style="display: none; background: #dc2626; color: white; padding: 8px 16px; border: none; border-radius: 6px; font-weight: bold; cursor: pointer;">Delete Selected</button>'
            req_id_header = '<th class="req-id-cell"><input type="checkbox" id="selectAllReq" onclick="toggleSelectAll(this, \'req-checkbox\', \'bulkDeleteReqBtn\')"><span>ID</span></th>'

        content_area = '''
        <style>
            .requisition-table-wrap { overflow-x: auto; }
            .requisition-table { display: block; width: 100%; }
            .requisition-table thead, .requisition-table tbody { display: block; width: 100%; }
            .requisition-table thead tr, .requisition-table tbody tr {
                display: grid;
                grid-template-columns: 80px 1.1fr 1.1fr 1.3fr 130px 1.8fr 180px;
                width: 100%;
                align-items: center;
                box-sizing: border-box;
            }
            .requisition-table th, .requisition-table td { box-sizing: border-box; min-width: 0; padding: 12px 10px; }
            .requisition-table thead tr { margin-bottom: 8px; }
            .requisition-table tbody tr + tr { margin-top: 8px; }
            .requisition-table tbody tr.req-empty-row td { grid-column: 1 / -1; display: block; width: 100%; padding: 0; }
            html[data-theme] .d3-page .requisition-table tbody tr.req-empty-row { border: 0 !important; border-radius: 0 !important; background: transparent !important; }
            html[data-theme] .d3-page .requisition-table tbody tr.req-empty-row td { padding: 0 !important; border: 0 !important; background: transparent !important; box-shadow: none !important; }
            .full-width-empty-state {
                box-sizing: border-box;
                width: 100%;
                border: 1px solid rgba(34, 197, 94, 0.25);
                border-radius: 10px;
                padding: 18px 20px;
                text-align: center;
                color: #e5e7eb;
                margin-top: 10px;
            }
            html[data-theme] .d3-page .requisition-table thead tr,
            html[data-theme] .d3-page .requisition-table tbody tr {
                width: 100%;
                border: 1px solid color-mix(in srgb,var(--accent-primary) 25%,transparent) !important;
                border-radius: 10px !important;
                box-sizing: border-box !important;
            }
            html[data-theme] .d3-page .requisition-table thead th,
            html[data-theme] .d3-page .requisition-table tbody td { border: 0 !important; }
            .requisition-table .req-id-cell { display: flex; align-items: center; gap: 8px; white-space: nowrap; }
            .requisition-table .req-id-cell input { flex: 0 0 auto; margin: 0; }
            .requisition-table th:nth-child(5), .requisition-table td:nth-child(5) { text-align: center; }
            .requisition-table th:last-child, .requisition-table td:last-child { text-align: right; }
            .requisition-table td:nth-child(2), .requisition-table td:nth-child(3), .requisition-table td:nth-child(4) { overflow-wrap: anywhere; }
            .requisition-table td:last-child { white-space: nowrap; }
            .requisition-note { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
            @media (max-width: 900px) { .requisition-table, .requisition-table thead, .requisition-table tbody { min-width: 800px; } }
        </style>
        <div class="panel">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h3 style="margin: 0;">📋 Office Requisition List (''' + str(len(requisitions)) + ''')</h3>
                <div>''' + req_bulk_btn + '''</div>
            </div>
            <form id="bulkDeleteReqForm" action="/bulk_delete_requisitions" method="POST">
                <input type="hidden" name="tab" value="requisitions">
                <div class="requisition-table-wrap">
                <table class="requisition-table">
                    <thead>
                        <tr>
                            ''' + req_id_header + '''
                            <th>Employee</th>
                            <th>Request Type</th>
                            <th>Details</th>
                            <th>Status</th>
                            <th>Note</th>
                            <th style="text-align: right;">Action</th>
                        </tr>
                    </thead>
                    <tbody>
                        ''' + req_rows + '''
                    </tbody>
                </table>
                </div>
            </form>
        </div>
        ''' + add_req_modal_html + edit_req_modal_html
        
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
                    <button type="button" class="user-dots" onclick="toggleUserMenu({u['id']}, this)" aria-label="User options">⋮</button>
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
            .user-menu{{display:none;position:fixed;left:0;right:auto;top:0;min-width:155px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;box-shadow:0 8px 24px #0f172a22;z-index:9999;padding:5px;max-height:min(400px,calc(100vh - 16px));overflow-y:auto}}
            .user-menu.show{{display:block}}
            .user-menu button{{width:100%;text-align:left;padding:9px 10px;border:0;background:#fff;border-radius:5px;cursor:pointer;color:#334155;font-size:13px}}
            .user-menu button:hover{{background:#f1f5f9}}
            .user-menu .reject-user-action{{color:#b91c1c}}
            @media(max-width:700px){{.users-grid{{grid-template-columns:1fr}}.users-card{{padding:12px}}}}
            </style>
            <div class="users-card">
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
            document.querySelectorAll('.user-menu').forEach(menu=>document.body.appendChild(menu));
            function closeUserMenus(){{
              document.querySelectorAll('.user-menu').forEach(menu=>menu.classList.remove('show'));
            }}
            function toggleUserMenu(id,trigger){{
              const target=document.getElementById('userMenu'+id);
              const wasOpen=target.classList.contains('show');
              closeUserMenus();
              if(wasOpen)return;
              target.classList.add('show');
              const rect=trigger.getBoundingClientRect();
              const menuRect=target.getBoundingClientRect();
              const left=Math.max(8,Math.min(rect.right-menuRect.width,window.innerWidth-menuRect.width-8));
              const top=window.innerHeight-rect.bottom<menuRect.height+8
                ?Math.max(8,rect.top-menuRect.height-6)
                :rect.bottom+6;
              target.style.left=left+'px';
              target.style.top=top+'px';
            }}
            document.addEventListener('click',function(e){{
              if(!e.target.closest('.user-row-menu')&&!e.target.closest('.user-menu'))closeUserMenus();
              if(e.target.classList.contains('user-modal-backdrop')){{e.target.classList.remove('show');document.body.style.overflow='';}}
            }});
            window.addEventListener('scroll',function(e){{if(!e.target.closest||!e.target.closest('.user-menu'))closeUserMenus();}},true);
            window.addEventListener('resize',closeUserMenus);
            document.addEventListener('keydown',function(e){{if(e.key==='Escape'){{closeUserModal();closeEditUser();}}}});
            </script>'''
    elif tab == 'recycle':
        if role != 'HR' and not is_owner():
            content_area = '<div class="panel"><h3>Access denied</h3><p>Only HR or Super Admin can open the Recycle Bin.</p></div>'
        else:
            rb_csrf_token = session.get('_recycle_delete_csrf')
            if not rb_csrf_token:
                rb_csrf_token = secrets.token_urlsafe(32)
                session['_recycle_delete_csrf'] = rb_csrf_token
            rb_conn = sqlite3.connect(DB_NAME)
            rb_conn.row_factory = sqlite3.Row
            recycle_ensure(rb_conn)
            rb_rows = rb_conn.execute("SELECT * FROM recycle_bin ORDER BY id DESC").fetchall()
            rb_conn.close()
            type_icon = {'User': '👤', 'Member': '👥', 'Requisition': '📋'}
            rb_html = ''
            rb_details = []
            for r_ in rb_rows:
                try:
                    payload = json.loads(r_['item_data'] or '{}')
                except ValueError:
                    payload = {}
                detail = {
                    'bin_id': r_['id'],
                    'type': r_['item_type'], 'title': r_['item_title'], 'ref': r_['item_ref'],
                    'by_name': r_['deleted_by_name'], 'by_role': r_['deleted_by_role'],
                    'by_uid': r_['deleted_by_uid'], 'by_email': r_['deleted_by_email'],
                    'at': r_['deleted_at'], 'data': payload}
                rb_details.append(detail)
                detail_index = len(rb_details) - 1
                rb_html += (
                    '<tr data-type="' + esc(r_['item_type']) + '" data-item-id="' + str(r_['id']) + '" data-original-id="' + (str(r_['item_ref']) if r_['item_ref'] is not None else '') + '">'
                    '<td><input type="checkbox" class="rb-row-select" value="' + str(r_['id']) + '" aria-label="Select ' + esc(r_['item_title']) + '"> #' + str(r_['id']) + '</td>'
                    '<td><span class="rb-type rb-' + esc(r_['item_type']) + '">' + type_icon.get(r_['item_type'], '🗂️') + ' ' + esc(r_['item_type']) + '</span></td>'
                    '<td><b>' + esc(r_['item_title']) + '</b></td>'
                    '<td>#' + esc(r_['item_ref']) + '</td>'
                    '<td>' + esc(r_['deleted_by_name'] or '-') + '<div class="rb-sub">' + esc(r_['deleted_by_role'] or '') + ' &middot; ID: ' + esc(r_['deleted_by_uid'] or '-') + '</div></td>'
                    '<td>' + esc(r_['deleted_at']) + '</td>'
                    '<td><div class="rb-actions">'
                    '<button type="button" class="rb-view" data-rb-action="view" data-index="' + str(detail_index) + '">View details</button>'
                    '<button type="button" class="rb-delete" data-rb-action="delete" data-item-id="' + str(r_['id']) + '" data-item-title="' + esc(r_['item_title']) + '">Delete</button>'
                    '</div></td>'
                    '</tr>')
            if not rb_html:
                rb_html = '<tr class="rb-empty"><td colspan="7">Recycle Bin is empty. Deleted users, members and requisitions will appear here.</td></tr>'
            content_area = """<style>
            html[data-theme] .rb-page{color:var(--t-text)}
            html[data-theme] .rb-page .rb-heading h2{color:var(--t-text)!important}
            html[data-theme] .rb-page .rb-heading p{color:var(--t-muted)!important}
            html[data-theme] .rb-page .rb-card{background:color-mix(in srgb,var(--t-surface) 78%,transparent)!important;border:1px solid var(--t-border)!important;border-radius:12px;padding:22px;backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);color:var(--t-text)}
            html[data-theme] .rb-page .rb-table{width:100%;border-collapse:collapse;font-size:13px;color:var(--t-text)}
            html[data-theme] .rb-page .rb-table th,html[data-theme] .rb-page .rb-table td{padding:11px 10px;border-bottom:1px solid var(--t-border)!important;text-align:left;vertical-align:top}
            html[data-theme] .rb-page .rb-table thead th{background:color-mix(in srgb,var(--t-surface2) 28%,transparent)!important;color:var(--t-text)!important;font-weight:700}
            html[data-theme] .rb-page .rb-table tbody tr{background:color-mix(in srgb,var(--t-surface) 14%,transparent)!important}
            html[data-theme] .rb-page .rb-table tbody td{background:transparent!important;color:var(--t-text)!important}
            html[data-theme] .rb-page .rb-sub{font-size:11px;color:var(--t-muted)!important;margin-top:2px}
            html[data-theme] .rb-page .rb-count{margin-left:auto;align-self:center;font-size:12px;color:var(--t-text2)}
            html[data-theme] .rb-page .rb-bulk-actions{display:flex;align-items:center;gap:8px}
            html[data-theme] .rb-page .rb-bulk-actions[hidden]{display:none}
            html[data-theme] .rb-page .rb-bulk-delete,html[data-theme] .rb-page .rb-clear-selection{display:inline-flex;align-items:center;justify-content:center;padding:7px 11px;border-radius:7px;font-size:12px;font-weight:650;cursor:pointer}
            html[data-theme] .rb-page .rb-bulk-delete{background:rgba(239,68,68,.15)!important;border:1px solid rgba(239,68,68,.45)!important;color:#f87171!important}
            html[data-theme] .rb-page .rb-bulk-delete:hover:not(:disabled){background:rgba(239,68,68,.28)!important;border-color:rgba(239,68,68,.7)!important}
            html[data-theme] .rb-page .rb-bulk-delete:disabled{opacity:.55;cursor:not-allowed}
            html[data-theme] .rb-page .rb-clear-selection{background:transparent!important;border:1px solid var(--t-border)!important;color:var(--t-text2)!important}
            html[data-theme] .rb-page .rb-clear-selection:hover{border-color:var(--t-accent)!important;color:var(--t-text)!important}
            html[data-theme] .rb-page .rb-type{display:inline-block;padding:3px 9px;border-radius:20px;font-size:11px;font-weight:700;background:color-mix(in srgb,var(--t-accent) 15%,transparent);color:var(--t-accent);border:1px solid color-mix(in srgb,var(--t-accent) 26%,transparent)}
            html[data-theme] .rb-page .rb-Member{background:rgba(16,185,129,.15);color:#6ee7b7;border-color:rgba(16,185,129,.3)}
            html[data-theme] .rb-page .rb-Requisition{background:rgba(245,158,11,.15);color:#fcd34d;border-color:rgba(245,158,11,.3)}
            html[data-theme] .rb-page .rb-actions{display:flex;align-items:center;gap:8px;justify-content:flex-end;white-space:nowrap}
            html[data-theme] .rb-page .rb-view,html[data-theme] .rb-page .rb-delete{display:inline-flex;align-items:center;justify-content:center;padding:6px 12px;border-radius:7px;font-size:12px;font-weight:650;cursor:pointer;box-shadow:none!important}
            html[data-theme] .rb-page .rb-actions button,html[data-theme] .rb-page .rb-modal button{position:relative;z-index:2;pointer-events:auto;touch-action:manipulation}
            html[data-theme] .rb-page .rb-view{background:var(--t-accent)!important;border:1px solid var(--t-accent)!important;color:var(--t-onaccent)!important}
            html[data-theme] .rb-page .rb-view:hover{background:var(--t-hover)!important}
            html[data-theme] .rb-page .rb-delete{background:rgba(239,68,68,.15)!important;border:1px solid rgba(239,68,68,.45)!important;color:#f87171!important}
            html[data-theme] .rb-page .rb-delete:hover{background:rgba(239,68,68,.28)!important;border-color:rgba(239,68,68,.7)!important}
            html[data-theme] .rb-page .rb-tools{display:flex;gap:10px;flex-wrap:wrap;margin:14px 0}
            html[data-theme] .rb-page .rb-tools input,html[data-theme] .rb-page .rb-tools select{padding:8px 10px;border:1px solid var(--t-inborder)!important;border-radius:7px;font-size:13px;background:var(--t-input)!important;color:var(--t-text)!important}
            html[data-theme] .rb-page .rb-empty td{text-align:center;padding:30px;color:var(--t-muted)!important}
            html[data-theme] .rb-page .rb-back{position:fixed;inset:0;background:rgba(2,8,7,.76);display:flex;align-items:center;justify-content:center;z-index:5000;padding:16px;backdrop-filter:blur(5px);opacity:0;visibility:hidden;pointer-events:none;transition:opacity .16s ease,visibility .16s ease}
            html[data-theme] .rb-page .rb-back.show{opacity:1;visibility:visible;pointer-events:auto}
            html[data-theme] .rb-page .rb-modal{background:var(--t-surface)!important;color:var(--t-text)!important;border:1px solid var(--t-border);border-radius:12px;width:100%;max-width:640px;max-height:88vh;overflow:auto;box-shadow:0 20px 50px rgba(0,0,0,.45)}
            html[data-theme] .rb-page .rb-mh{display:flex;justify-content:space-between;align-items:center;padding:16px 20px;border-bottom:1px solid var(--t-border)}
            html[data-theme] .rb-page .rb-mh h3{margin:0;font-size:17px;color:var(--t-text)}
            html[data-theme] .rb-page .rb-x{background:transparent!important;color:var(--t-muted)!important;font-size:22px;padding:0 6px;box-shadow:none}
            html[data-theme] .rb-page .rb-mb{padding:18px 20px}
            html[data-theme] .rb-page .rb-sec{font-size:12px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:var(--t-muted);margin:16px 0 8px}
            html[data-theme] .rb-page .rb-kv{width:100%;border-collapse:collapse;font-size:13px;color:var(--t-text)}
            html[data-theme] .rb-page .rb-kv td{padding:8px 6px;border-bottom:1px solid var(--t-border)!important;vertical-align:top;color:var(--t-text2)!important;background:transparent!important}
            html[data-theme] .rb-page .rb-kv td:first-child{width:38%;color:var(--t-muted)!important;font-weight:600}
            html[data-theme] .rb-page .rb-footer{display:flex;justify-content:flex-end;gap:8px;padding:0 20px 18px}
            html[data-theme] .rb-page .rb-delete-error{padding:0 20px 12px;color:#fca5a5;font-size:13px}
            html[data-theme] .rb-page #rbDeleteBack{z-index:5010}
            @media(max-width:700px){html[data-theme] .rb-page .rb-card{padding:14px}html[data-theme] .rb-page .rb-actions{justify-content:flex-start;flex-wrap:wrap}}
            </style>
            <div class="rb-page" data-csrf="__RB_CSRF__">
            <div class="rb-heading" style="display:flex;align-items:center;gap:10px;margin-bottom:18px">
              <span style="font-size:26px">🗑️</span>
              <div><h2 style="margin:0">Recycle Bin</h2>
              <p style="margin:3px 0 0;font-size:13px">Everything deleted from the system, with who deleted it. Visible to HR and Super Admin only.</p></div>
            </div>
            <div class="rb-card">
              <div class="rb-tools">
                <input type="search" id="rbSearch" placeholder="Search name, ID, deleted by..." style="min-width:240px">
                <select id="rbType"><option value="">All types</option><option>User</option><option>Member</option><option>Requisition</option></select>
                <div class="rb-bulk-actions" id="rbBulkActions" hidden>
                  <button type="button" class="rb-bulk-delete" id="rbBulkDelete" disabled>Delete Selected (<span id="rbSelectedCount">0</span>)</button>
                  <button type="button" class="rb-clear-selection" id="rbClearSelection">Clear Selection</button>
                </div>
                <b class="rb-count" id="rbCount">__RB_COUNT__ item(s)</b>
              </div>
              <div class="rb-table-wrap" style="overflow-x:auto"><table class="rb-table">
                <thead><tr><th><label><input type="checkbox" id="rbSelectAll" aria-label="Select all Recycle Bin items"> #</label></th><th>Type</th><th>Deleted item</th><th>Original ID</th><th>Deleted by</th><th>Deleted at</th><th></th></tr></thead>
                <tbody id="rbBody">__RB_ROWS__</tbody>
              </table></div>
            </div>
            <div class="rb-back" id="rbBack"><div class="rb-modal">
              <div class="rb-mh"><h3 id="rbTitle">Details</h3><button type="button" class="rb-x" data-rb-action="close-details" aria-label="Close details">&times;</button></div>
              <div class="rb-mb" id="rbBodyM"></div>
              <div class="rb-footer"><button type="button" class="rb-delete" id="rbModalDelete" data-rb-action="delete" disabled>Permanent Delete</button></div>
            </div></div>
            <div class="rb-back" id="rbDeleteBack"><div class="rb-modal" style="max-width:460px">
              <div class="rb-mh"><h3>Permanent deletion</h3><button type="button" class="rb-x" data-rb-action="close-delete" aria-label="Close confirmation">&times;</button></div>
              <div class="rb-mb"><p id="rbDeletePrompt" style="margin:0;line-height:1.55"></p></div>
              <div class="rb-delete-error" id="rbDeleteError" role="alert"></div>
              <div class="rb-footer"><button type="button" class="rb-view" data-rb-action="close-delete">Cancel</button><button type="button" class="rb-delete" id="rbDeleteConfirm" data-rb-action="confirm-delete">Permanently Delete</button></div>
            </div></div>
            <script type="application/json" id="rbDetailsData">__RB_DETAILS__</script>
            </div>
            <script>
            function rbEsc(v){var d=document.createElement('div');d.textContent=(v===null||v===undefined||v==='')?'-':String(v);return d.innerHTML;}
            function rbLabel(k){return k.replace(/_/g,' ').replace(/\\b\\w/g,function(c){return c.toUpperCase();});}
            function rbValue(value){
              if(value===null||value===undefined||value==='')return '-';
              if(typeof value==='object'){try{return JSON.stringify(value,null,2);}catch(error){console.error('Could not format Recycle Bin value:',error);}}
              return String(value);
            }
            var rbPage=document.querySelector('.rb-page');
            var rbDetails=[];
            try{
              var rbDataNode=document.getElementById('rbDetailsData');
              rbDetails=JSON.parse(rbDataNode?rbDataNode.textContent:'[]');
              if(!Array.isArray(rbDetails))throw new Error('Recycle Bin detail payload is not a list.');
            }catch(error){console.error('Could not load Recycle Bin details:',error);}
            function rbOpen(index){
              var d=rbDetails[index];
              if(!d){console.error('Recycle Bin detail index is unavailable:',index);return;}
              var modalDelete=document.getElementById('rbModalDelete');
              modalDelete.setAttribute('data-item-id',d.bin_id);
              modalDelete.setAttribute('data-item-title',d.title||'Recycle Bin item');
              modalDelete.disabled=false;
              document.getElementById('rbTitle').textContent=d.type+' deleted: '+d.title;
              var h='<div class="rb-sec">Deleted by</div><table class="rb-kv">'
                +'<tr><td>Name</td><td>'+rbEsc(d.by_name)+'</td></tr>'
                +'<tr><td>Role</td><td>'+rbEsc(d.by_role)+'</td></tr>'
                +'<tr><td>Login ID used</td><td>'+rbEsc(d.by_uid)+'</td></tr>'
                +'<tr><td>Email</td><td>'+rbEsc(d.by_email)+'</td></tr>'
                +'<tr><td>Deleted at</td><td>'+rbEsc(d.at)+'</td></tr></table>';
              h+='<div class="rb-sec">Deleted '+rbEsc(d.type)+' (original ID #'+rbEsc(d.ref)+')</div><table class="rb-kv">';
              Object.keys(d.data||{}).forEach(function(k){h+='<tr><td>'+rbEsc(rbLabel(k))+'</td><td><pre>'+rbEsc(rbValue(d.data[k]))+'</pre></td></tr>';});
              h+='</table>';
              document.getElementById('rbBodyM').innerHTML=h;
              document.getElementById('rbBack').classList.add('show');
            }
            function rbClose(){document.getElementById('rbBack').classList.remove('show');}
            function rbSelectedItems(){
              return Array.prototype.map.call(document.querySelectorAll('#rbBody .rb-row-select:checked'),function(input){
                var row=input.closest('tr'),originalId=row.getAttribute('data-original-id');
                return {id:Number(input.value),type:row.getAttribute('data-type'),original_id:originalId?Number(originalId):null};
              });
            }
            function rbPromptDelete(button){
              var id=button.getAttribute('data-item-id'),title=button.getAttribute('data-item-title')||'Recycle Bin item';
              if(!id)return;
              var row=document.querySelector('#rbBody tr[data-item-id="'+id+'"]');
              var originalId=row&&row.getAttribute('data-original-id');
              window.rbPendingDeleteItems=[{
                id:Number(id),type:row&&row.getAttribute('data-type'),
                original_id:originalId?Number(originalId):null
              }];
              document.getElementById('rbDeletePrompt').textContent='Permanently delete "'+title+'" (Recycle Bin entry #'+id+')? This action cannot be undone.';
              document.getElementById('rbDeleteError').textContent='';
              document.getElementById('rbDeleteBack').classList.add('show');
              document.getElementById('rbDeleteConfirm').disabled=false;
            }
            function rbPromptBulkDelete(){
              var items=rbSelectedItems();
              if(!items.length)return;
              window.rbPendingDeleteItems=items;
              document.getElementById('rbDeletePrompt').textContent='Permanently delete '+items.length+' selected item(s)? This action cannot be undone.';
              document.getElementById('rbDeleteError').textContent='';
              document.getElementById('rbDeleteBack').classList.add('show');
              document.getElementById('rbDeleteConfirm').disabled=false;
            }
            function rbCloseDelete(){document.getElementById('rbDeleteBack').classList.remove('show');window.rbPendingDeleteItems=[];}
            document.addEventListener('keydown',function(e){if(e.key==='Escape'){rbClose();rbCloseDelete();}});
            rbPage.addEventListener('click',function(e){
              if(e.target.closest('#rbBulkDelete')){rbPromptBulkDelete();return;}
              if(e.target.closest('#rbClearSelection')){rbClearSelection();return;}
              var action=e.target.closest('[data-rb-action]');
              if(action&&rbPage.contains(action)){
                var name=action.getAttribute('data-rb-action');
                if(name==='view'){rbOpen(Number(action.getAttribute('data-index')));}
                else if(name==='delete'){rbPromptDelete(action);}
                else if(name==='confirm-delete'){rbDeleteNow();}
                else if(name==='close-details'){rbClose();}
                else if(name==='close-delete'){rbCloseDelete();}
                return;
              }
              if(e.target.id==='rbBack')rbClose();
              if(e.target.id==='rbDeleteBack')rbCloseDelete();
            });
            rbPage.addEventListener('input',function(e){if(e.target.id==='rbSearch')rbFilter();});
            rbPage.addEventListener('change',function(e){
              if(e.target.id==='rbType')rbFilter();
              else if(e.target.id==='rbSelectAll'){
                document.querySelectorAll('#rbBody tr[data-item-id]').forEach(function(row){
                  if(row.style.display!=='none')row.querySelector('.rb-row-select').checked=e.target.checked;
                });
                rbSyncSelection();
              }else if(e.target.classList.contains('rb-row-select'))rbSyncSelection();
            });
            function rbSyncSelection(){
              var boxes=document.querySelectorAll('#rbBody .rb-row-select');
              var visible=Array.prototype.filter.call(boxes,function(box){return box.closest('tr').style.display!=='none';});
              var selected=Array.prototype.filter.call(boxes,function(box){return box.checked;}).length;
              var selectAll=document.getElementById('rbSelectAll');
              var actions=document.getElementById('rbBulkActions');
              var bulkButton=document.getElementById('rbBulkDelete');
              selectAll.disabled=!visible.length;
              selectAll.checked=visible.length>0&&visible.every(function(box){return box.checked;});
              selectAll.indeterminate=visible.some(function(box){return box.checked;})&&!selectAll.checked;
              actions.hidden=selected===0;
              bulkButton.disabled=selected===0;
              document.getElementById('rbSelectedCount').textContent=String(selected);
            }
            function rbClearSelection(){
              document.querySelectorAll('#rbBody .rb-row-select').forEach(function(box){box.checked=false;});
              rbSyncSelection();
            }
            rbSyncSelection();
            function rbSyncCount(count){
              document.getElementById('rbCount').textContent=count+' item(s)';
              var link=document.getElementById('recycleBtn');
              if(!link)return;
              link.title='Recycle Bin ('+count+')';link.setAttribute('aria-label','Recycle Bin ('+count+')');
              var badge=link.querySelector('.notif-badge');
              if(count>0){
                if(!badge){badge=document.createElement('span');badge.className='notif-badge show';badge.style.background='#64748b';link.appendChild(badge);}
                badge.textContent=count<100?String(count):'99+';badge.classList.add('show');
              }else if(badge){badge.remove();}
            }
            function rbSetEmptyState(){
              var body=document.getElementById('rbBody');
              if(!body.querySelector('tr[data-item-id]')){
                if(!body.querySelector('.rb-empty')){
                  var row=document.createElement('tr');row.className='rb-empty';
                  row.innerHTML='<td colspan="7">Recycle Bin is empty. Deleted users, members and requisitions will appear here.</td>';
                  body.appendChild(row);
                }
              }else{
                var empty=body.querySelector('.rb-empty');if(empty)empty.remove();
              }
            }
            function rbDeleteNow(){
              var items=window.rbPendingDeleteItems||[],confirmBtn=document.getElementById('rbDeleteConfirm'),error=document.getElementById('rbDeleteError');
              if(!items.length)return;
              confirmBtn.disabled=true;error.textContent='';
              fetch('/recycle-bin/bulk-delete',{
                method:'POST',cache:'no-store',credentials:'same-origin',
                headers:{'Content-Type':'application/json','X-CSRF-Token':document.querySelector('.rb-page').getAttribute('data-csrf')},
                body:JSON.stringify({items:items})
              }).then(function(response){
                return response.json().catch(function(){return {};}).then(function(data){return {ok:response.ok,data:data};});
              }).then(function(result){
                if(!result.ok||!result.data.success)throw new Error(result.data.error||'The item could not be deleted.');
                (result.data.deleted_ids||items.map(function(item){return item.id;})).forEach(function(id){
                  var row=document.querySelector('#rbBody tr[data-item-id="'+id+'"]');if(row)row.remove();
                });
                rbSyncCount(result.data.count);rbClearSelection();rbSetEmptyState();rbCloseDelete();rbClose();
              }).catch(function(err){
                error.textContent=err.message||'Delete failed. Please try again.';
                confirmBtn.disabled=false;
              });
            }
            function rbFilter(){
              var q=document.getElementById('rbSearch').value.toLowerCase(),t=document.getElementById('rbType').value;
              document.querySelectorAll('#rbBody tr[data-item-id]').forEach(function(tr){
                var okT=!t||tr.getAttribute('data-type')===t, okQ=!q||tr.textContent.toLowerCase().indexOf(q)>-1;
                tr.style.display=(okT&&okQ)?'':'none';
              });
              rbSyncSelection();
            }
            </script>"""
            content_area = (content_area
                .replace('__RB_CSRF__', esc(rb_csrf_token), 1)
                .replace('__RB_COUNT__', str(len(rb_rows)), 1)
                .replace('__RB_ROWS__', rb_html, 1)
                .replace('__RB_DETAILS__', json.dumps(rb_details, ensure_ascii=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026'), 1))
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

    elif tab == 'reports':
        if not perm('reports', 'view'):
            content_area = '<div class="panel"><h3>Access denied</h3></div>'
        else:
            month = (request.args.get('month') or '').strip()
            import datetime
            if not month:
                month = datetime.date.today().strftime('%Y-%m')
            try:
                month_label = datetime.datetime.strptime(month, '%Y-%m').strftime('%B %Y')
            except ValueError:
                month = datetime.date.today().strftime('%Y-%m')
                month_label = datetime.date.today().strftime('%B %Y')
            from urllib.parse import quote
            meta_list = [m for m in REPORT_META if m[0] != 'fund_report' or perm('fund', 'view')]
            cards = ''.join(
                f'''<a class="report-folder d3-tilt" href="/report/{k}?month={quote(month)}" style="animation-delay:{i*0.08}s">
                    <div class="rf-icon">📁</div>
                    <div class="rf-num">{i}</div>
                    <div class="rf-emoji">{ic}</div>
                    <div class="rf-title">{esc(title)}</div>
                    <div class="rf-desc">{esc(desc)}</div>
                </a>''' for i, (k, ic, title, desc) in enumerate(meta_list, 1))
            report_data = _report_build_data(request.args)
            if request.path == '/report' and request.args.get('format') == 'json':
                return jsonify(report_data)
            if request.path == '/report' and request.args.get('export') in ('csv', 'xlsx'):
                return _report_export(report_data, request.args.get('export'))
            content_area = render_template_string(
                REPORT_DASHBOARD_TEMPLATE, **report_data, existing_cards=cards,
                invoice=_invoice_print_config())

    elif tab == 'settings' and not (perm('settings', 'view') or perm('fund', 'view')):
        content_area = '<div class="panel"><h3>Access denied</h3><p>You do not have permission to open Settings.</p></div>'
    elif tab == 'settings' and (request.args.get('section') == 'fund' or not perm('settings', 'view')):
        content_area = build_fund_page()
    elif tab == 'settings' and request.args.get('section') in ('theme', 'activity'):
        _legacy_settings_tab = 'theme' if request.args.get('section') == 'theme' else 'activity_log'
        return redirect(url_for('dashboard', tab=_legacy_settings_tab))
    elif tab == 'settings':
        settings=load_settings()
        sections=[
            ('general','1. General / Company',[('company_name','Company name','text'),('currency_symbol','Currency symbol','text'),('date_format','Date format','text'),('rows_per_page','Default rows per page','number')]),
            ('operator','2. Operator & Recharge',[('active_operators','Active operators','json'),('default_balance','Default balance','number'),('min_balance','Minimum balance','number'),('max_balance','Maximum balance','number'),('low_balance_limit','Low balance alert','number')]),
            ('security','3. Security & Access',[('reject_remark_required','Require remark on rejection','bool'),('admin_can_add','Admin can add members','bool'),('admin_can_delete','Admin can delete members','bool'),('admin_can_approve','Admin can approve users','bool'),('hr_can_add','HR can add members','bool'),('hr_can_delete','HR can delete members','bool'),('hr_can_approve','HR can approve users','bool')]),
            ('invoice','4. Invoice Setup',[
                ('invoice_title','Company / Invoice Title','text'),
                ('invoice_logo_text','Logo Text','text'),
                ('invoice_header_text','Header Text / Subtitle','text'),
                ('invoice_address','Address','textarea'),
                ('invoice_phone','Phone','tel'),
                ('invoice_email','Email','email'),
                ('invoice_footer_note','Footer Note','textarea'),
                ('invoice_page_size','Paper Size','invoice_page_size'),
                ('invoice_orientation','Orientation','invoice_orientation'),
                ('invoice_margin_top','Top Margin (mm)','margin'),
                ('invoice_margin_right','Right Margin (mm)','margin'),
                ('invoice_margin_bottom','Bottom Margin (mm)','margin'),
                ('invoice_margin_left','Left Margin (mm)','margin'),
            ]),
            ('theme','4. Page & Theme Setup',[('theme','Apply theme','select','default','obsidian','ocean','emerald','violet','sunset','rose','midnight','charcoal','forest','aurora','indigo','teal','sand','slate','opsnexus','opsdark','sky')]),
            ('activity','5. Activity Logs',[('clear-logs','Clear activity logs','post')]),
            ('app_version','6. App Version & Updates',[
                ('app_version','Current Version','text'),
                ('min_supported_version','Min Supported Version','text'),
                ('force_update','Force Update','bool'),
                ('release_notes','Release Notes','textarea'),
                ('apk_filename','APK Filename','text'),
                ('check-update','Check for Update Now','post')
            ])
        ]
        key=request.args.get('section','general'); section=next((x for x in sections if x[0]==key),sections[0])
        fields=''
        for k,label,kind in section[2]:
            v=settings.get(k,DEFAULT_SETTINGS.get(k,''))
            if k == 'invoice_title' and not v:
                v = settings.get('company_name', 'OpsNexus')
            if kind=='bool': ctrl=f'<label><input type="checkbox" name="{k}" value="true" {"checked" if v else ""}> Enabled</label>'
            elif kind=='json': ctrl=f'<textarea name="{k}" rows="5">{esc(json.dumps(v,ensure_ascii=False,indent=2))}</textarea>'
            elif kind=='textarea': ctrl=f'<textarea name="{k}" rows="3" maxlength="500">{esc(v)}</textarea>'
            elif kind=='invoice_page_size':
                ctrl = '<select name="%s">%s</select>' % (k, ''.join(
                    '<option value="%s"%s>%s</option>' % (item, ' selected' if v == item else '', item)
                    for item in ('A4', 'Letter')))
            elif kind=='invoice_orientation':
                ctrl = '<select name="%s">%s</select>' % (k, ''.join(
                    '<option value="%s"%s>%s</option>' % (item, ' selected' if v == item else '', item.title())
                    for item in ('portrait', 'landscape')))
            elif kind=='margin':
                ctrl=f'<input type="number" name="{k}" min="0" max="50" step="0.5" value="{esc(v)}">'
            else: ctrl=f'<input type="{kind}" name="{k}" value="{esc("" if kind=="password" else (", ".join(v) if isinstance(v,list) else v))}">'
            fields+=f'<div class="setting-field"><label>{esc(label)}</label>{ctrl}</div>'
        extra=''
        if key=='backup': extra='<a href="/settings/backup">Download database backup</a> | <a href="/settings/export">Export settings JSON</a>'
        if key=='activity': extra='<a href="/settings/export-logs">Export activity logs</a>' + (' | <a href="/settings/clear-logs" onclick="return confirm(\'Clear logs?\')">Clear activity logs</a>' if is_hr() else '')
        content_area='<style>.settings-form{background:var(--t-surface);border:1px solid var(--t-border);border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.2);color:var(--t-text)}.settings-form h3{margin:0 0 22px;color:var(--t-accent);font-size:20px}.setting-field{margin-bottom:18px}.setting-field>label{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:var(--t-text2)}.setting-field input:not([type=checkbox]),.setting-field textarea{width:100%%;padding:11px 12px;border:1px solid var(--t-inborder);border-radius:7px;background:var(--t-surface2);color:var(--t-text)}.setting-field input[type=checkbox]{accent-color:var(--t-accent)}@media(max-width:800px){.settings-form{padding:18px}}</style><div class="settings-form"><h3>%s</h3><form method="POST" action="/save_settings?section=%s">%s<button type="submit">Save Changes</button></form></div>' % (esc(section[1]), section[0], fields)

    # Shared header and status strip for the primary navigation sections.
    section_meta = {
        'overview': ('📊', 'Dashboard'),
        'employees': ('👥', 'All Members List'),
        'requisitions': ('📋', 'Office Requisition'),
        'users': ('👤', 'Users'),
        'ai_slide': ('🤖', 'AI Slide'),
        'settings': ('⚙️', 'Settings'),
        'reports': ('📑', 'Report'),
    }
    if tab in section_meta:
        _blocked = 'Access denied' in content_area[:400]
        _fund_view = tab == 'settings' and (
            request.args.get('section') == 'fund' or not perm('settings', 'view'))
        if not _blocked:
            _section_icon, _section_title = section_meta[tab]
            _section_action = ''
            if tab == 'overview':
                _section_action = (
                    '<button type="button" class="section-header-action is-primary btn-refresh" '
                    'title="Refresh dashboard data">↻ Refresh</button>'
                    '<span class="live-indicator" role="status" aria-live="polite">Live · waiting for update</span>'
                )
                _section_kpis = [
                    ('Active users', active_users, '●', 'approved', 'kpi-active'),
                    ('New users', new_users, '✦', 'primary', 'kpi-new'),
                    ('Deactive users', deactive_users, '○', 'rejected', 'kpi-deactive'),
                    ('Total users', total_employees, '◎', 'pending', 'kpi-total'),
                ]
            elif tab == 'employees':
                _section_action = (
                    '<a id="addMemberBannerButton" class="section-header-action is-primary" '
                    'href="/dashboard?tab=employees&show_add_member=1">＋ Add Member</a>'
                    if perm('members', 'add') else ''
                )
                _member_active_count = sum(
                    1 for employee in employees
                    if str(employee['status'] or '').strip().casefold() == 'active')
                _member_new_count = sum(
                    1 for employee in employees if int(employee['balance'] or 0) > 0)
                _section_kpis = [
                    ('Members', len(employees), '👥', 'primary', ''),
                    ('Active', _member_active_count, '●', 'approved', ''),
                    ('Deactive', len(employees) - _member_active_count, '○', 'rejected', ''),
                    ('New / positive balance', _member_new_count, '✦', 'pending', ''),
                ]
            elif tab == 'requisitions':
                _req_status_counts = {
                    str(req['status'] or '').strip().casefold(): 0 for req in requisitions}
                for req in requisitions:
                    _status_key = str(req['status'] or '').strip().casefold()
                    _req_status_counts[_status_key] = _req_status_counts.get(_status_key, 0) + 1
                _filter_action = (
                    '<button type="button" id="filterBtn" class="section-header-action" '
                    'aria-controls="filterCalendarBox" aria-expanded="false" '
                    'onclick="toggleFilterCalendar(event)">🔍 Filter</button>'
                    '<div id="filterCalendarBox" class="filter-dropdown-box">'
                    '<h4 style="margin-top:0;font-size:14px;color:#1e293b;border-bottom:1px solid #e2e8f0;padding-bottom:6px">Filter by Date Range</h4>'
                    '<form method="GET" action="/dashboard" style="display:flex;flex-direction:column;gap:10px">'
                    '<input type="hidden" name="tab" value="requisitions">'
                    '<div><label style="font-size:11px;color:#64748b;display:block">From Date</label>'
                    '<input type="date" name="from_date" value="' + esc(from_date) + '" style="margin-top:0;padding:6px"></div>'
                    '<div><label style="font-size:11px;color:#64748b;display:block">To Date</label>'
                    '<input type="date" name="to_date" value="' + esc(to_date) + '" style="margin-top:0;padding:6px"></div>'
                    '<div style="display:flex;justify-content:space-between;margin-top:5px">'
                    '<button type="submit" style="padding:6px 12px;font-size:13px">Apply Filter</button>'
                    '<a href="/dashboard?tab=requisitions" style="font-size:13px;color:#64748b;text-decoration:none;align-self:center">Reset</a>'
                    '</div></form></div>'
                )
                _section_action = _filter_action + (
                    '<a class="section-header-action is-primary" '
                    'href="/dashboard?tab=requisitions&show_add_req=1">＋ New Requisition</a>'
                    if perm('requisitions', 'add') else ''
                )
                _section_kpis = [
                    ('Requisitions', len(requisitions), '📋', 'primary', ''),
                    ('Approved', _req_status_counts.get('approved', 0), '✓', 'approved', ''),
                    ('Pending', _req_status_counts.get('pending', 0), '◷', 'pending', ''),
                    ('Rejected', _req_status_counts.get('rejected', 0), '×', 'rejected', ''),
                ]
            elif tab == 'users':
                _user_status_counts = {}
                for user_row in user_rows:
                    _user_status = str(user_row['status'] or '').strip().casefold()
                    _user_status_counts[_user_status] = _user_status_counts.get(_user_status, 0) + 1
                _section_action = (
                    '<button type="button" class="section-header-action is-primary" '
                    'onclick="openUserModal()">＋ Add New User</button>'
                    if perm('users', 'add') else ''
                )
                _active_user_count = _user_status_counts.get('active', 0)
                _pending_user_count = _user_status_counts.get('pending', 0)
                _section_kpis = [
                    ('User accounts', len(user_rows), '👤', 'primary', ''),
                    ('Active', _active_user_count, '●', 'approved', ''),
                    ('Pending', _pending_user_count, '◷', 'pending', ''),
                    ('Inactive / other', len(user_rows) - _active_user_count - _pending_user_count, '○', 'rejected', ''),
                ]
            elif tab == 'ai_slide':
                _slide_store = slide_load()
                _slide_store = _slide_store if isinstance(_slide_store, dict) else {}
                _slide_counters = _slide_store.get('c', {})
                _visible_owners = None if is_hr() or is_owner() else {
                    str(session.get('user_id') or session.get('username') or session.get('user') or '')}
                _today = bd_now().date()
                _history_conn = slide_history_connection()
                try:
                    _recent_start = int((_DT.now(_TZ.utc) - _TD(days=6)).timestamp())
                    if _visible_owners is None:
                        _history_metrics = _history_conn.execute(
                            """SELECT COUNT(*), COUNT(DISTINCT user_id),
                                      SUM(CASE WHEN created >= ? THEN 1 ELSE 0 END)
                               FROM ai_slide_history""",
                            (_recent_start,),
                        ).fetchone()
                    else:
                        _history_metrics = _history_conn.execute(
                            """SELECT COUNT(*), COUNT(DISTINCT user_id),
                                      SUM(CASE WHEN created >= ? THEN 1 ELSE 0 END)
                               FROM ai_slide_history WHERE user_id = ?""",
                            (_recent_start, next(iter(_visible_owners))),
                        ).fetchone()
                finally:
                    _history_conn.close()
                _saved_decks = int((_history_metrics or (0, 0, 0))[0] or 0)
                _recent_decks = int((_history_metrics or (0, 0, 0))[2] or 0)
                _slide_owner_count = int((_history_metrics or (0, 0, 0))[1] or 0)
                _generated_today = 0
                if isinstance(_slide_counters, dict):
                    for _counter_key, _count in _slide_counters.items():
                        _parts = str(_counter_key).split(':')
                        if len(_parts) != 5 or _parts[:3] != ['slide', 'use', 'deck']:
                            continue
                        if _visible_owners is not None and _parts[3] not in _visible_owners:
                            continue
                        if _parts[4] == _today.isoformat() and str(_count or '0').isdigit():
                            _generated_today += int(_count or 0)
                _section_kpis = [
                    ('Saved decks', _saved_decks, '▣', 'primary', ''),
                    ('Generated today', _generated_today, '✦', 'approved', ''),
                    ('Recent 7 days', _recent_decks, '◷', 'pending', ''),
                    ('Deck owners', _slide_owner_count, '👤', 'rejected', ''),
                ]
            elif tab == 'settings' and _fund_view:
                _fund_summary = (0, 0, 0, 0)
                _fund_conn = None
                try:
                    _fund_conn = sqlite3.connect(DB_NAME, timeout=3)
                    _fund_conn.execute('PRAGMA query_only=ON')
                    _fund_summary = _fund_conn.execute(
                        "SELECT COUNT(*), "
                        "COALESCE(SUM(CASE WHEN kind='in' THEN 1 ELSE 0 END),0), "
                        "COALESCE(SUM(CASE WHEN kind='out' THEN 1 ELSE 0 END),0), "
                        "COALESCE(SUM(CASE WHEN kind='in' THEN amount ELSE -amount END),0) "
                        "FROM fund_ledger"
                    ).fetchone()
                except sqlite3.Error:
                    app.logger.exception('Could not compute Fund Management page KPIs')
                finally:
                    if _fund_conn is not None:
                        _fund_conn.close()
                _section_kpis = [
                    ('Fund entries', _fund_summary[0], '▤', 'primary', ''),
                    ('Incoming', _fund_summary[1], '↓', 'approved', ''),
                    ('Outgoing', _fund_summary[2], '↑', 'pending', ''),
                    ('Available balance', _fund_summary[3], '৳', 'rejected', ''),
                ]
            elif tab == 'settings':
                _settings_values = load_settings()
                _operators = _settings_values.get('active_operators', [])
                if isinstance(_operators, str):
                    _operators = [item.strip() for item in _operators.split(',') if item.strip()]
                if not isinstance(_operators, (list, tuple, set)):
                    _operators = []
                _section_kpis = [
                    ('Configuration items', len(_settings_values), '⚙️', 'primary', ''),
                    ('Active operators', len(_operators), '◉', 'approved', ''),
                    ('Recent activity', len(logs), '◷', 'pending', ''),
                    ('Available themes', len(THEMES), '◈', 'rejected', ''),
                ]
            else:
                _report_sections = report_data.get('sections', []) if isinstance(report_data, dict) else []
                _shown_report_sections = [
                    section for section in _report_sections
                    if report_data.get('report_type') == 'all' or section.get('key') == report_data.get('report_type')
                ]
                if report_data.get('report_type') == 'all':
                    _report_counts = {}
                    for _report_section in _shown_report_sections:
                        _section_key = _report_section.get('key')
                        _section_rows = sum(
                            len(table.get('rows', [])) for table in _report_section.get('tables', []))
                        if _section_key in ('members', 'requisitions', 'users'):
                            _report_counts[_section_key] = _section_rows
                    _section_kpis = [
                        ('Members in period', _report_counts.get('members', 0), '👥', 'primary', ''),
                        ('Requisitions in period', _report_counts.get('requisitions', 0), '📋', 'approved', ''),
                        ('Users in period', _report_counts.get('users', 0), '👤', 'pending', ''),
                        ('Report sections', len(_shown_report_sections), '▤', 'rejected', ''),
                    ]
                else:
                    _selected_section = _shown_report_sections[0] if _shown_report_sections else {}
                    _tone_icons = [('primary', '▤'), ('approved', '✓'), ('pending', '◷'), ('rejected', '○')]
                    _section_kpis = [
                        (str(kpi[0]), kpi[1], _tone_icons[index % len(_tone_icons)][1],
                         _tone_icons[index % len(_tone_icons)][0], '')
                        for index, kpi in enumerate(_selected_section.get('kpis', [])[:4])
                    ]
                    _table_rows = sum(
                        len(table.get('rows', [])) for table in _selected_section.get('tables', []))
                    if len(_section_kpis) < 4:
                        _section_kpis.append(('Rows listed', _table_rows, '▤', 'primary', ''))
                    if len(_section_kpis) < 4:
                        _range_start = _DT.strptime(report_data['start_date'], '%Y-%m-%d').date()
                        _range_end = _DT.strptime(report_data['end_date'], '%Y-%m-%d').date()
                        _section_kpis.append(('Period days', max(0, (_range_end - _range_start).days + 1), '◷', 'pending', ''))
                    if len(_section_kpis) < 4:
                        _section_kpis.append(('Tables', len(_selected_section.get('tables', [])), '▤', 'rejected', ''))
                    if len(_section_kpis) < 4:
                        _section_kpis.append((
                            'Columns', sum(len(table.get('headers', []))
                                           for table in _selected_section.get('tables', [])),
                            '▦', 'primary', ''))
            _page_header = _section_header_html(_section_icon, _section_title, _section_action)
            _page_kpis = _section_kpis_html(_section_kpis)
            content_area = _page_header + _page_kpis + content_area

    if tab in ('employees', 'requisitions', 'users', 'reports', 'settings', 'access'):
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
                _sitems += [('general', 'General / Company'), ('operator', 'Operator & Recharge'), ('security', 'Security & Access'), ('invoice', 'Invoice Setup')]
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
                <div class="profile-pill">
                    <span class="badge {badge_css}">{badge_class}</span>
                    <div class="user-name-and-id">
                        <div class="user-name-display">{name_e}</div>
                        <div class="user-id-display">ID: {user_id_e}</div>
                    </div>
                    <div class="user-avatar">
                        <div class="avatar-inner">
                            <span class="m-icon">M</span>
                            <span class="online-dot"></span>
                        </div>
                    </div>
                </div>
                <div class="profile-dropdown" id="profileDropdown">
                    <div class="dropdown-header">
                        <div class="d-name">{name_e}</div>
                        <div class="d-email">{user_email_e}</div>
                    </div>
                    <div class="dropdown-divider"></div>
                    <a href="/dashboard?tab=profile" class="dropdown-item">My Profile / Profile Settings</a>
                    <a href="/dashboard?tab=activity_log" class="dropdown-item">Activity Log</a>
                    <a href="/dashboard?tab=theme" class="dropdown-item">Theme</a>
                    <a href="/logout" class="dropdown-item logout-btn">Logout</a>
                </div>
                <div class="right-actions">
                    <div class="recycle-bin-icon">🗑️</div>
                    <div class="notification-bell">🔔</div>
                </div>
            </div>
        </div>
    </div>
    <div class="app-layout">
        <div class="sidebar" style="display:flex;flex-direction:column;height:100vh; justify-content: space-between; overflow: hidden;;">
            <nav style="overflow-y: auto; flex: 1; padding-bottom: 4px;">
                <a href="/dashboard?tab=overview" class="{'active' if tab == 'overview' else ''}">📊 Dashboard <span>›</span></a>
                {('<a href="/dashboard?tab=employees" class="' + ('active' if tab == 'employees' else '') + '">👥 All Members List <span>›</span></a>') if _can_mem else ''}
                {('<a href="/dashboard?tab=requisitions" class="' + ('active' if tab == 'requisitions' else '') + '">📋 Office Requisition <span>›</span></a>') if _can_req else ''}
                {users_nav_html}
                {settings_nav_html}
                {'<a href="/dashboard?tab=ai_slide" class="' + ('active' if tab == 'ai_slide' else '') + '">🤖 AI Slide <span>›</span></a>'}
                {('<a href="/dashboard?tab=reports" class="' + ('active' if tab == 'reports' else '') + '">📑 Report <span>›</span></a>') if perm('reports', 'view') else ''}
            </nav>
            <div style="width: 100%;">
                <div class="sidebar-version" style="padding: 8px 12px; margin: 4px; text-align: center; background: rgba(11, 18, 16, 0.8); backdrop-filter: blur(10px); border-radius: 8px; border: 1px solid var(--t-muted); font-size: 11px; color: var(--t-muted); min-width: 80px;">
                    <span class="app-version-badge" data-app-version>v1.0.01</span>
                </div>
            </div>
        </div>
        <div class="main-content">
            {content_area}
        </div>
    </div>
    ''' + popup_action_js
    response = app.make_response(render_template_string(
        BASE_TEMPLATE, title="Dashboard - OpsNexus", content=body_content,
        theme_key=theme_key, theme_head=build_theme_head(theme_key)
    ))
    if tab == 'recycle':
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    return response

@app.route('/report')
def report_home():
    return dashboard()


@app.get('/settings')
def settings_home():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    section = request.args.get('section')
    params = {'tab': 'settings'}
    if section:
        params['section'] = section
    return redirect(url_for('dashboard', **params))


@app.get('/fund-management')
def fund_management_home():
    if not session.get('logged_in'):
        return redirect(url_for('login'))
    if not perm('fund', 'view'):
        return _deny()
    return redirect(url_for('dashboard', tab='settings', section='fund'))


@app.route('/api/dashboard_stats')
@app.route('/api/dashboard-live')
def api_dashboard_stats():
    """Return permission-checked dashboard metrics and chart series."""
    if not session.get('logged_in'):
        return jsonify(error='not logged in'), 401
    if not perm('members', 'view'):
        return jsonify(error='members.view permission required'), 403

    can_view_fund = perm('fund', 'view')
    can_view_requisitions = perm('requisitions', 'view')
    today = _DT.now(_TZ(_TD(hours=6))).date()
    trend_days = [today - _TD(days=offset) for offset in range(13, -1, -1)]
    trend_values = {day.isoformat(): 0 for day in trend_days}
    expense_categories = []
    expense_total = 0
    expense_basis = 'none'
    expense_count = 0
    conn = sqlite3.connect(DB_NAME, timeout=5)
    conn.row_factory = sqlite3.Row
    try:
        tables = {row['name'] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}

        def table_columns(table):
            if table not in ('employees', 'fund_ledger', 'requisitions') or table not in tables:
                return set()
            return {row['name'] for row in conn.execute('PRAGMA table_info("%s")' % table)}

        employee_columns = table_columns('employees')
        employees = []
        if 'employees' in tables:
            fields = ('name', 'balance', 'used', 'status')
            projection = ', '.join(
                '"%s"' % field if field in employee_columns else 'NULL AS "%s"' % field
                for field in fields
            )
            employees = conn.execute('SELECT %s FROM employees' % projection).fetchall()

        member_rows = []
        active_users = new_users = deactive_users = total_balance = total_used = 0
        for index, employee in enumerate(employees, 1):
            name = str(employee['name'] or 'Member %d' % index)
            balance = to_int(employee['balance'])
            used = to_int(employee['used'])
            status = str(employee['status'] or '').strip().lower()
            active_users += status == 'active'
            deactive_users += status in ('deactive', 'inactive')
            new_users += balance > 0
            total_balance += balance
            total_used += used
            member_rows.append({'name': name, 'balance': balance, 'used': used})

        requisitions_count = 0
        if can_view_requisitions and 'requisitions' in tables:
            requisitions_count = conn.execute('SELECT COUNT(*) FROM requisitions').fetchone()[0]

        def load_expenses(table, columns, date_field, category_field, where_sql, params):
            if not {'amount'}.issubset(columns):
                return 0, 0, {}, []
            amount_sql = 'CAST(COALESCE(amount, 0) AS REAL)'
            filtered = where_sql + ' AND ' + amount_sql + ' > 0'
            total_row = conn.execute(
                'SELECT COUNT(*), COALESCE(SUM(%s), 0) FROM %s WHERE %s' %
                (amount_sql, table, filtered), params).fetchone()
            count = int(total_row[0] or 0)
            total = int(total_row[1] or 0)
            daily = {}
            categories = []
            if date_field in columns:
                start_date = trend_days[0].isoformat()
                end_date = (today + _TD(days=1)).isoformat()
                for row in conn.execute(
                    'SELECT substr(%s,1,10) AS period, SUM(%s) AS amount FROM %s '
                    'WHERE %s AND substr(%s,1,10) >= ? AND substr(%s,1,10) < ? '
                    'GROUP BY substr(%s,1,10)' %
                    (date_field, amount_sql, table, filtered, date_field, date_field, date_field),
                    tuple(params) + (start_date, end_date)
                ):
                    daily[row['period']] = int(row['amount'] or 0)
            if category_field in columns:
                for row in conn.execute(
                    'SELECT COALESCE(NULLIF(TRIM(%s), \'\'), \'Other\') AS label, '
                    'SUM(%s) AS amount FROM %s WHERE %s GROUP BY label '
                    'ORDER BY amount DESC LIMIT 8' %
                    (category_field, amount_sql, table, filtered), params
                ):
                    categories.append({'label': str(row['label']), 'amount': int(row['amount'] or 0)})
            return count, total, daily, categories

        ledger_columns = table_columns('fund_ledger')
        if can_view_fund and {'kind', 'amount'}.issubset(ledger_columns):
            expense_count, expense_total, trend_values, expense_categories = load_expenses(
                'fund_ledger', ledger_columns, 'entry_date', 'source',
                "lower(trim(COALESCE(kind, ''))) = ?", ('out',)
            )
            if expense_count:
                expense_basis = 'fund_ledger'

        if not expense_count and can_view_requisitions:
            requisition_columns = table_columns('requisitions')
            if {'status', 'amount'}.issubset(requisition_columns):
                expense_count, expense_total, trend_values, expense_categories = load_expenses(
                    'requisitions', requisition_columns, 'created_date', 'type',
                    "lower(trim(COALESCE(status, ''))) = ?", ('approved',)
                )
                if expense_count:
                    expense_basis = 'approved_requisitions'

        member_rows.sort(key=lambda member: (member['balance'] + member['used']), reverse=True)
        chart_members = member_rows[:8]
        if len(member_rows) > 8:
            chart_members.append({
                'name': 'Other members',
                'balance': sum(member['balance'] for member in member_rows[8:]),
                'used': sum(member['used'] for member in member_rows[8:])
            })
        average_balance = round(total_balance / len(member_rows)) if member_rows else 0
        comparison_labels = [member['name'] for member in chart_members]
        comparison_budget = [member['balance'] for member in chart_members]
        comparison_expense = [member['used'] for member in chart_members]
        comparison_target = [average_balance for _ in chart_members]

        trend_labels = [day.strftime('%b %d') for day in trend_days]
        trend_data = [trend_values.get(day.isoformat(), 0) for day in trend_days]
        category_labels = [item['label'] for item in expense_categories]
        category_data = [item['amount'] for item in expense_categories]
        updated_at = _DT.now(_TZ(_TD(hours=6))).isoformat(timespec='seconds')
    except sqlite3.Error:
        app.logger.exception('Failed to load live dashboard data')
        return jsonify(error='Dashboard data is temporarily unavailable'), 503
    finally:
        conn.close()

    trend_has_data = any(trend_data)
    return jsonify({
        'active_users': active_users,
        'new_users': new_users,
        'deactive_users': deactive_users,
        'total_employees': len(employees),
        'employees_count': len(employees),
        'total_budget': total_balance,
        'total_expense': total_used,
        'tracked_expense_total': expense_total,
        'requisitions_count': requisitions_count,
        'expense_basis': expense_basis,
        'updated_at': updated_at,
        'trend': {
            'labels': trend_labels,
            'data': trend_data,
            'has_data': trend_has_data,
            'empty_message': 'No expenses recorded in the last 14 days.'
        },
        'category': {
            'labels': category_labels,
            'data': category_data,
            'has_data': bool(category_data),
            'empty_message': 'No expense categories recorded yet.'
        },
        'budget_vs_expense': {
            'labels': comparison_labels,
            'budget': comparison_budget,
            'expense': comparison_expense,
            'target': comparison_target,
            'has_data': bool(comparison_labels)
        }
    })

# =====================================================================
# AI Slide port (adapted into OpsNexus; lives under /dashboard?tab=ai_slide)
# =====================================================================
SLIDE_DB = os.path.join(tempfile.gettempdir(), "opsnexus_slide_db.json")
SLIDE_DAILY = int(os.environ.get("DAILY_LIMIT", "5"))
SLIDE_REGEN = int(os.environ.get("DAILY_REGEN", "40"))
SLIDE_PERSISTENT = bool(os.environ.get("UPSTASH_REDIS_REST_URL") and os.environ.get("UPSTASH_REDIS_REST_TOKEN"))

SLIDE_TYPES = (
    "Education", "Business Pitch", "Project Report", "Marketing Plan",
    "Research", "Product Launch", "Portfolio",
)

SLIDE_THEMES = {
    "Midnight": ("0B1026", "1E2A5A", "1B2450", "5EEAD4", "F4F7FF"),
    "Ivory": ("FBF8F1", "EDE6D6", "FFFFFF", "C2410C", "26221C"),
    "Emerald": ("052E2B", "0F5C4F", "0E4A41", "FBBF24", "F0FDF9"),
    "Royal": ("1E0B36", "4C1D95", "351663", "F0ABFC", "FAF5FF"),
    "Sky": ("EFF6FF", "CFE2FF", "FFFFFF", "1D4ED8", "12213D"),
}

def slide_redis(*cmd):
    if not SLIDE_PERSISTENT:
        return None
    try:
        r = requests.post(os.environ["UPSTASH_REDIS_REST_URL"],
                          headers={"Authorization": f"Bearer {os.environ['UPSTASH_REDIS_REST_TOKEN']}"},
                          json=list(cmd), timeout=8)
        r.raise_for_status()
        return r.json().get("result")
    except Exception:
        return None

def slide_load():
    try:
        with open(SLIDE_DB, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"h": {}, "c": {}}

def slide_save(db):
    with open(SLIDE_DB, "w", encoding="utf-8") as f:
        json.dump(db, f)

def slide_kv_hgetall(key):
    flat = slide_redis("HGETALL", key)
    if flat is not None:
        return {flat[i]: flat[i + 1] for i in range(0, len(flat), 2)}
    return dict(slide_load()["h"].get(key, {}))

def slide_kv_hget(key, field):
    v = slide_redis("HGET", key, field)
    if v is not None:
        return v
    return slide_load()["h"].get(key, {}).get(field)

def slide_kv_hset(key, field, value):
    if slide_redis("HSET", key, field, value) is not None:
        return
    db = slide_load()
    db["h"].setdefault(key, {})[field] = value
    slide_save(db)

def slide_kv_hdel(key, field):
    if slide_redis("HDEL", key, field) is not None:
        return
    db = slide_load()
    db["h"].get(key, {}).pop(field, None)
    slide_save(db)

def slide_kv_del(key):
    if slide_redis("DEL", key) is not None:
        return
    db = slide_load()
    db["h"].pop(key, None)
    slide_save(db)

def slide_kv_get(key):
    v = slide_redis("GET", key)
    if v is not None:
        return v
    return slide_load()["c"].get(key)

def slide_kv_set(key, value):
    if slide_redis("SET", key, value) is not None:
        return
    db = slide_load()
    db["c"][key] = value
    slide_save(db)

def slide_kv_incr(key):
    if slide_redis("INCR", key) is not None:
        return
    db = slide_load()
    db["c"][key] = int(db["c"].get(key, 0)) + 1
    slide_save(db)

def slide_allowed():
    return session.get("logged_in") is True

def slide_user_get(name):
    raw = slide_kv_hget("slide:users", name) if name else None
    return json.loads(raw) if raw else None

def slide_user_put(name, rec):
    slide_kv_hset("slide:users", name, json.dumps(rec))

def slide_user_del(name):
    slide_kv_hdel("slide:users", name)
    slide_kv_del(f"slide:hist:{name}")

def slide_day():
    return _DT.now(_TZ.utc).strftime("%Y-%m-%d")

def slide_used_today(kind, name):
    return int(slide_kv_get(f"slide:use:{kind}:{name}:{slide_day()}") or 0)

def slide_next_utc_midnight():
    return (_DT.now(_TZ.utc) + _TD(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

def slide_quota_left(kind):
    if session.get("role") == "Admin" or is_owner():
        return True, 0, None
    try:
        name = session.get("user_id", "") or session.get("username", "")
        rec = slide_user_get(name) or {}
        limit = int(rec.get("limit", SLIDE_DAILY)) if kind == "deck" else SLIDE_REGEN
        used = slide_used_today(kind, name)
        return used < limit, used, limit
    except Exception:
        return True, 0, None

def slide_bump(kind):
    try:
        slide_kv_incr(f"slide:use:{kind}:{session.get('user_id', '') or session.get('username','')}:{slide_day()}")
    except Exception:
        pass

def slide_clip(v, n):
    return str(v if v is not None else "")[:n]

def slide_clean_slide(sl):
    sl = sl if isinstance(sl, dict) else {}
    bl = sl.get("bullets") if isinstance(sl.get("bullets"), list) else []
    return {"title": slide_clip(sl.get("title"), 150), "subtitle": slide_clip(sl.get("subtitle"), 250),
            "emoji": slide_clip(sl.get("emoji"), 8) or "\u2728",
            "image": slide_clip(sl.get("image", sl.get("image_query")), 120),
            "notes": slide_clip(sl.get("notes", sl.get("speaker_notes")), 800),
            "bullets": [slide_clip(b, 200) for b in bl[:7]]}

def slide_clean_deck(d):
    d = d if isinstance(d, dict) else {}
    sl = d.get("slides") if isinstance(d.get("slides"), list) else []
    return {"title": slide_clip(d.get("title"), 150), "subtitle": slide_clip(d.get("subtitle"), 250),
            "emoji": slide_clip(d.get("emoji"), 8) or "\u2728",
            "image": slide_clip(d.get("image", d.get("image_query")), 120),
            "notes": slide_clip(d.get("notes"), 800), "lang": slide_clip(d.get("lang"), 10),
            "pics": d.get("pics") is not False,
            "presentation_type": slide_clip(d.get("presentation_type"), 40),
            "slides": [slide_clean_slide(x) for x in sl[:14]]}

def slide_hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 200_000).hex()

def slide_check_pw(pw, rec):
    return hmac.compare_digest(slide_hash_pw(pw, rec["salt"]), rec["hash"])

def slide_generated_art(query, theme):
    colors = SLIDE_THEMES.get(theme, SLIDE_THEMES["Midnight"])
    bg1 = tuple(int(colors[0][i:i + 2], 16) for i in (0, 2, 4))
    bg2 = tuple(int(colors[1][i:i + 2], 16) for i in (0, 2, 4))
    accent = tuple(int(colors[3][i:i + 2], 16) for i in (0, 2, 4))
    image = Image.new("RGB", (1200, 675))
    draw = ImageDraw.Draw(image)
    for y in range(image.height):
        ratio = y / max(1, image.height - 1)
        color = tuple(int(bg1[i] * (1 - ratio) + bg2[i] * ratio) for i in range(3))
        draw.line((0, y, image.width, y), fill=color)
    draw = ImageDraw.Draw(image, "RGBA")
    draw.ellipse((680, -180, 1300, 440), fill=(*accent, 55))
    draw.ellipse((760, 260, 1210, 710), fill=(*accent, 32))
    draw.rounded_rectangle((95, 88, 1105, 587), radius=42, outline=(*accent, 100), width=3)
    for i, width in enumerate((430, 330, 250)):
        y = 410 + i * 31
        draw.rounded_rectangle((145, y, 145 + width, y + 11), radius=6, fill=(*accent, 190 - i * 35))
    query_lower = str(query or "").lower()
    if any(word in query_lower for word in ("climate", "environment", "energy", "planet")):
        draw.ellipse((775, 155, 1035, 415), outline=(*accent, 220), width=11)
        draw.arc((820, 155, 990, 415), 70, 290, fill=(255, 255, 255, 190), width=7)
        draw.arc((775, 230, 1035, 340), 0, 180, fill=(255, 255, 255, 190), width=7)
        draw.polygon(((890, 295), (955, 230), (965, 310), (900, 350)), fill=(*accent, 195))
        draw.line((890, 345, 968, 255), fill=(255, 255, 255, 210), width=6)
    elif any(word in query_lower for word in ("delivery", "food", "app", "launch")):
        draw.rounded_rectangle((830, 145, 1000, 440), radius=30, outline=(*accent, 220), width=12)
        draw.rounded_rectangle((855, 185, 975, 365), radius=15, fill=(*accent, 75))
        draw.ellipse((895, 390, 935, 430), fill=(255, 255, 255, 220))
        draw.line((880, 230, 950, 230), fill=(255, 255, 255, 220), width=9)
        draw.line((880, 265, 935, 265), fill=(*accent, 230), width=9)
        draw.ellipse((905, 285, 950, 330), outline=(255, 255, 255, 210), width=6)
    elif any(word in query_lower for word in ("video", "portfolio", "creative", "editing")):
        draw.rounded_rectangle((790, 185, 1035, 365), radius=25, outline=(*accent, 220), width=11)
        draw.polygon(((885, 225), (885, 325), (965, 275)), fill=(255, 255, 255, 220))
        draw.line((820, 400, 1005, 400), fill=(*accent, 220), width=10)
        draw.line((850, 430, 975, 430), fill=(255, 255, 255, 190), width=8)
    elif any(word in query_lower for word in ("research", "science", "study")):
        draw.ellipse((795, 170, 995, 370), outline=(*accent, 220), width=14)
        draw.line((955, 340, 1040, 430), fill=(255, 255, 255, 220), width=18)
        draw.arc((835, 210, 955, 330), 195, 335, fill=(255, 255, 255, 190), width=8)
    elif any(word in query_lower for word in ("education", "class", "learning", "school")):
        draw.polygon(((790, 205), (910, 230), (910, 410), (790, 380)), outline=(*accent, 220), fill=(*accent, 65))
        draw.polygon(((910, 230), (1030, 205), (1030, 380), (910, 410)), outline=(255, 255, 255, 210), fill=(255, 255, 255, 35))
        draw.line((910, 230, 910, 410), fill=(255, 255, 255, 220), width=7)
        for y in (270, 310, 350):
            draw.line((815, y, 880, y + 12), fill=(255, 255, 255, 190), width=6)
            draw.line((940, y + 12, 1005, y), fill=(*accent, 225), width=6)
    else:
        draw.ellipse((790, 180, 1000, 390), outline=(*accent, 210), width=10)
        draw.arc((835, 225, 1055, 445), 210, 45, fill=(255, 255, 255, 185), width=8)
    try:
        font_paths = (
            "C:\\Windows\\Fonts\\segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        )
        font = next(ImageFont.truetype(path, 28) for path in font_paths if os.path.isfile(path))
    except (OSError, StopIteration):
        font = ImageFont.load_default()
    label = re.sub(r"[^\x20-\x7E]", "", str(query or "Presentation")).strip()[:46] or "Presentation"
    draw.text((145, 145), label, font=font, fill=(245, 250, 247, 235))
    output = io.BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()

@lru_cache(maxsize=128)
def slide_photo(query, topic="", theme="Midnight"):
    return slide_generated_art(query or topic, theme)

def slide_rgb(h):
    return RGBColor.from_string(h)

def slide_effect_3d(shape):
    sp = shape._element.spPr
    for x in (
        f'<a:effectLst {nsdecls("a")}><a:outerShdw blurRad="330000" dist="140000" dir="5400000" algn="ctr" rotWithShape="0"><a:srgbClr val="000000"><a:alpha val="38000"/></a:srgbClr></a:outerShdw></a:effectLst>',
        f'<a:scene3d {nsdecls("a")}><a:camera prst="orthographicFront"/><a:lightRig rig="threePt" dir="t"/></a:scene3d>',
        f'<a:sp3d {nsdecls("a")}><a:bevelT w="88900" h="50800"/></a:sp3d>',
    ):
        sp.append(parse_xml(x))

def slide_box(slide, x, y, w, h, color, kind=MSO_SHAPE.ROUNDED_RECTANGLE):
    s = slide.shapes.add_shape(kind, In(x), In(y), In(w), In(h))
    s.fill.solid()
    s.fill.fore_color.rgb = slide_rgb(color)
    s.line.fill.background()
    if kind == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = 0.08
    slide_effect_3d(s)
    return s

def slide_style(paragraph, text, size, color, bold, heading, face=None):
    run = paragraph.add_run()
    run.text = text
    bangla = bool(re.search("[\u0980-\u09ff]", text))
    face = face or ("Kalpurush" if bangla else ("Georgia" if heading else "Segoe UI"))
    f = run.font
    f.size, f.bold, f.name = Pt(size), bold, face
    f.color.rgb = slide_rgb(color)
    rpr = run._r.get_or_add_rPr()
    rpr.set("lang", "bn-BD" if bangla else "en-US")
    at = list(rpr).index(rpr.find(qn("a:latin"))) + 1
    for i, tag in enumerate(("ea", "cs")):
        rpr.insert(at + i, parse_xml(f'<a:{tag} {nsdecls("a")} typeface="{face}"/>'))

def slide_write(shape, lines, size, color, bold=False, heading=False, face=None, align=PP_ALIGN.LEFT, gap=0, anchor=None):
    tf = shape.text_frame
    tf.word_wrap = True
    if anchor is not None:
        tf.vertical_anchor = anchor
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap)
        slide_style(p, line, size, color, bold, heading, face)

def slide_text(slide, x, y, w, h, lines, size, color, **kw):
    slide_write(slide.shapes.add_textbox(In(x), In(y), In(w), In(h)), lines, size, color, **kw)

def slide_picture(slide, data, x, y, w, h):
    pic = slide.shapes.add_picture(io.BytesIO(data), In(x), In(y))
    have, want = pic.width / pic.height, w / h
    if have > want:
        pic.crop_left = pic.crop_right = (1 - want / have) / 2
    else:
        pic.crop_top = pic.crop_bottom = (1 - have / want) / 2
    pic.width, pic.height = In(w), In(h)
    slide_effect_3d(pic)

def slide_build(deck, theme, noimg=False):
    bg1, bg2, card, accent, ink = SLIDE_THEMES.get(theme, SLIDE_THEMES["Midnight"])
    slides = deck["slides"][:14]
    topic = str(deck.get("image", ""))
    jobs = [(topic, "", theme)] + [(str(s.get("image", "")), topic, theme) for s in slides]
    with ThreadPoolExecutor(6) as pool:
        photos = [None] * len(jobs) if noimg else list(pool.map(lambda args: slide_photo(*args), jobs))
    prs = Presentation()
    prs.slide_width, prs.slide_height = In(13.333), In(7.5)

    def new(title, x, y, w, h, size):
        s = prs.slides.add_slide(prs.slide_layouts[5])
        fill = s.background.fill
        fill.gradient()
        fill.gradient_angle = 315
        fill.gradient_stops[0].color.rgb = slide_rgb(bg1)
        fill.gradient_stops[1].color.rgb = slide_rgb(bg2)
        t = s.shapes.title
        t.left, t.top, t.width, t.height = In(x), In(y), In(w), In(h)
        slide_write(t, [title], size, ink, bold=True, heading=True, anchor=MSO_ANCHOR.MIDDLE)
        return s

    def badge(s, emoji, x, y, d, size):
        c = slide_box(s, x, y, d, d, accent, MSO_SHAPE.OVAL)
        slide_write(c, [emoji or "\u2728"], size, bg1, face="Segoe UI Emoji", align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    def visual(s, data, emoji, x, y, w, h):
        if data:
            slide_picture(s, data, x, y, w, h)
        else:
            c = slide_box(s, x, y, w, h, card)
            slide_write(c, [emoji or "\u2728"], 96, ink, face="Segoe UI Emoji", align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)

    s = new(str(deck.get("title", "")), 0.8, 1.9, 6.4, 2.4, 40)
    badge(s, deck.get("emoji"), 0.8, 0.8, 1.0, 40)
    slide_box(s, 0.9, 4.45, 2.2, 0.12, accent)
    slide_text(s, 0.8, 4.8, 6.4, 1.5, [str(deck.get("subtitle", ""))], 20, ink)
    visual(s, photos[0], deck.get("emoji"), 7.5, 0.9, 5.0, 5.7)
    if deck.get("notes"):
        s.notes_slide.notes_text_frame.text = deck["notes"]

    for item, data in zip(slides, photos[1:]):
        bullets = [str(b) for b in item.get("bullets", [])[:7]]
        s = new(str(item.get("title", "")), 1.8, 0.45, 6.0, 1.1, 30)
        badge(s, item.get("emoji"), 0.7, 0.55, 0.9, 28)
        slide_box(s, 0.7, 1.9, 7.0, 5.0, card)
        if item.get("subtitle"):
            slide_text(s, 1.0, 2.08, 6.4, 0.55, [item["subtitle"]], 12, accent)
        slide_text(s, 1.0, 2.65 if item.get("subtitle") else 2.2, 6.4,
                   3.9 if item.get("subtitle") else 4.4,
                   ["\u2022 " + b for b in bullets], 16 if len(bullets) >= 6 else (17 if len(bullets) >= 5 else 20), ink, gap=8)
        visual(s, data, item.get("emoji"), 8.1, 1.9, 4.5, 5.0)
        if item.get("notes"):
            s.notes_slide.notes_text_frame.text = item["notes"]
    out = io.BytesIO()
    prs.save(out)
    out.seek(0)
    return out

def slide_current_user():
    return str(session.get("user_id") or session.get("username") or session.get("user") or "")

def slide_history_connection():
    conn = sqlite3.connect(DB_NAME, timeout=10)
    try:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS ai_slide_history (
                user_id TEXT NOT NULL,
                id TEXT NOT NULL,
                title TEXT NOT NULL,
                created INTEGER NOT NULL,
                updated INTEGER NOT NULL,
                theme TEXT NOT NULL,
                deck_json TEXT NOT NULL,
                PRIMARY KEY (user_id, id)
            )"""
        )
        conn.commit()
        return conn
    except sqlite3.Error:
        conn.close()
        raise

def slide_fallback_deck(topic, presentation_type, language, tone, audience, detail, include_pictures, count):
    bangla = language == "Bangla"
    title = slide_clip(topic.strip(), 130)
    type_icons = {
        "Education": "📚", "Business Pitch": "💼", "Project Report": "📋",
        "Marketing Plan": "📣", "Research": "🔬", "Product Launch": "🚀", "Portfolio": "🎨",
    }
    outlines_en = {
        "Education": ["Start with the concept", "Connect it to context", "Explore a clear example", "Build understanding", "Check the evidence", "Apply the learning", "Review key takeaways", "Address common questions", "Practice the skill", "Compare perspectives", "Plan a learning activity", "Reflect on progress", "Connect to next steps", "Summarize the lesson"],
        "Business Pitch": ["The opportunity", "Who needs this", "The proposed solution", "How it creates value", "A practical business model", "Go-to-market approach", "Execution priorities", "Risks and assumptions", "How success is measured", "The team and capabilities", "Resource priorities", "Growth opportunities", "Decision requested", "Closing case"],
        "Project Report": ["Purpose and scope", "What was delivered", "Approach and milestones", "Current progress", "Key findings", "Outcomes and value", "Challenges and responses", "Risks to monitor", "Stakeholder impact", "Lessons learned", "Next actions", "Owners and timing", "Success measures", "Closing summary"],
        "Marketing Plan": ["The audience and need", "Positioning and promise", "Core message", "Channel strategy", "Content approach", "Customer journey", "Campaign execution", "Budget assumptions", "Measurement framework", "Test and learn", "Retention opportunities", "Risks and mitigations", "Next campaign actions", "Plan summary"],
        "Research": ["Research question", "Why the question matters", "Background and context", "Method and scope", "Evidence to examine", "Patterns and interpretation", "Limits and uncertainties", "Alternative explanations", "Implications", "Ethical considerations", "Further questions", "Recommended next study", "Practical relevance", "Conclusions"],
        "Product Launch": ["The customer problem", "Product promise", "Who it serves", "Key product benefits", "Positioning and message", "Launch channels", "Release experience", "Support readiness", "Launch timeline", "Measures of success", "Risks and responses", "Feedback loop", "Growth opportunities", "Launch recap"],
        "Portfolio": ["Your creative direction", "Selected work", "The brief and challenge", "Your process", "Key design decisions", "Tools and craft", "Impact and learning", "Range of capabilities", "Collaboration style", "What makes the work distinct", "Future direction", "Contact and next step", "Additional strengths", "Portfolio summary"],
    }
    outlines_bn = {
        "Education": ["মূল ধারণাটি জানুন", "প্রেক্ষাপটের সঙ্গে যুক্ত করুন", "সহজ উদাহরণ দেখুন", "বোঝাপড়া গড়ে তুলুন", "প্রমাণ যাচাই করুন", "শেখা বিষয়টি প্রয়োগ করুন", "মূল শিক্ষা মনে রাখুন", "সাধারণ প্রশ্নের উত্তর দিন", "দক্ষতাটি অনুশীলন করুন", "ভিন্ন দৃষ্টিভঙ্গি তুলনা করুন", "শেখার কার্যক্রম পরিকল্পনা করুন", "অগ্রগতি পর্যালোচনা করুন", "পরবর্তী ধাপ নির্ধারণ করুন", "পাঠের সারাংশ"],
        "Business Pitch": ["সুযোগটি চিহ্নিত করুন", "কারা উপকৃত হবেন", "প্রস্তাবিত সমাধান", "মূল্য তৈরির উপায়", "বাস্তবসম্মত ব্যবসায়িক মডেল", "বাজারে পৌঁছানোর পরিকল্পনা", "বাস্তবায়নের অগ্রাধিকার", "ঝুঁকি ও অনুমান", "সাফল্য পরিমাপের পদ্ধতি", "দল ও সক্ষমতা", "সম্পদের অগ্রাধিকার", "বৃদ্ধির সম্ভাবনা", "প্রয়োজনীয় সিদ্ধান্ত", "সমাপনী প্রস্তাব"],
        "Project Report": ["উদ্দেশ্য ও পরিধি", "সম্পন্ন কাজ", "পদ্ধতি ও মাইলফলক", "বর্তমান অগ্রগতি", "মূল পর্যবেক্ষণ", "ফলাফল ও উপকারিতা", "চ্যালেঞ্জ ও প্রতিকার", "পর্যবেক্ষণযোগ্য ঝুঁকি", "অংশীজনের ওপর প্রভাব", "শেখা বিষয়", "পরবর্তী কাজ", "দায়িত্ব ও সময়সীমা", "সাফল্যের সূচক", "সমাপনী সারাংশ"],
        "Marketing Plan": ["লক্ষ্যগোষ্ঠী ও প্রয়োজন", "ব্র্যান্ডের অবস্থান", "মূল বার্তা", "চ্যানেল পরিকল্পনা", "কনটেন্টের ধরন", "গ্রাহকের অভিজ্ঞতার ধাপ", "প্রচারণা বাস্তবায়ন", "বাজেটের অনুমান", "পরিমাপের কাঠামো", "পরীক্ষা ও শেখা", "গ্রাহক ধরে রাখার সুযোগ", "ঝুঁকি ও প্রতিকার", "পরবর্তী প্রচারণার কাজ", "পরিকল্পনার সারাংশ"],
        "Research": ["গবেষণার প্রশ্ন", "প্রশ্নটির গুরুত্ব", "পটভূমি ও প্রেক্ষাপট", "পদ্ধতি ও পরিধি", "পর্যালোচনার প্রমাণ", "ধরণ ও ব্যাখ্যা", "সীমাবদ্ধতা ও অনিশ্চয়তা", "বিকল্প ব্যাখ্যা", "গবেষণার তাৎপর্য", "নৈতিক বিবেচনা", "পরবর্তী প্রশ্ন", "পরবর্তী গবেষণার প্রস্তাব", "বাস্তব প্রাসঙ্গিকতা", "উপসংহার"],
        "Product Launch": ["গ্রাহকের সমস্যা", "পণ্যের প্রতিশ্রুতি", "কার জন্য তৈরি", "মূল সুবিধাগুলো", "অবস্থান ও বার্তা", "প্রচারের চ্যানেল", "পণ্য ব্যবহারের অভিজ্ঞতা", "সহায়তার প্রস্তুতি", "উন্মোচনের সময়রেখা", "সাফল্যের পরিমাপ", "ঝুঁকি ও প্রতিক্রিয়া", "মতামত সংগ্রহ", "বৃদ্ধির সুযোগ", "উন্মোচনের সারাংশ"],
        "Portfolio": ["আপনার সৃজনশীল দৃষ্টিভঙ্গি", "নির্বাচিত কাজ", "সমস্যা ও চ্যালেঞ্জ", "আপনার কাজের প্রক্রিয়া", "গুরুত্বপূর্ণ সিদ্ধান্ত", "দক্ষতা ও সরঞ্জাম", "প্রভাব ও শেখা", "বিভিন্ন সক্ষমতা", "সহযোগিতার ধরন", "কাজের স্বাতন্ত্র্য", "ভবিষ্যৎ পরিকল্পনা", "যোগাযোগ ও পরবর্তী ধাপ", "অতিরিক্ত দক্ষতা", "পোর্টফোলিওর সারাংশ"],
    }
    outline = (outlines_bn if bangla else outlines_en).get(presentation_type, (outlines_bn if bangla else outlines_en)["Education"])
    if "Concise" in detail:
        bullet_count = 3
    elif "Detailed" in detail:
        bullet_count = 7
    else:
        bullet_count = 5
    audience_text = audience
    if bangla:
        subtitle = f"{presentation_type} উপস্থাপনা · {audience_text}"
        subtitles = [
            "বিষয়টির প্রেক্ষাপট ও গুরুত্ব বুঝুন",
            "কারা জড়িত এবং কী প্রয়োজন তা দেখুন",
            "তথ্য, উদাহরণ ও অনুমান আলাদা করুন",
            "সমাধান ও বিকল্পগুলো বিবেচনা করুন",
            "বাস্তবসম্মত করণীয় নির্ধারণ করুন",
            "অগ্রগতি যাচাই করার উপায় ঠিক করুন",
        ]
        bullet_sets = [
            [f"“{topic}” বিষয়টির মূল ধারণা স্পষ্ট করুন", f"{audience_text}-এর জন্য এর গুরুত্ব ব্যাখ্যা করুন", "সংশ্লিষ্ট মানুষ ও প্রেক্ষাপট চিহ্নিত করুন", "উপস্থাপনার মূল প্রশ্নটি নির্ধারণ করুন", "তথ্য ও অনুমান আলাদা রাখুন", "লক্ষ্যটি সংক্ষেপে তুলে ধরুন", "বিষয়টি সহজ ও নির্দিষ্ট রাখুন"],
            [f"“{topic}” থেকে কারা উপকৃত হন তা বলুন", "তাদের চাহিদা ও বাধা বুঝুন", "বর্তমান অভিজ্ঞতার উদাহরণ দিন", "ভিন্ন প্রয়োজনগুলো তুলনা করুন", "অন্তর্ভুক্তিমূলক দৃষ্টিভঙ্গি রাখুন", "প্রাসঙ্গিক অংশীজনের মতামত নিন", "প্রয়োজনকে অগ্রাধিকারে সাজান"],
            ["যাচাইযোগ্য তথ্য ও সূত্র সংগ্রহ করুন", "উদাহরণ দিয়ে ধারণাটি বোঝান", "বিশ্বাসযোগ্য উৎস ব্যবহার করুন", "সীমাবদ্ধতা ও অনিশ্চয়তা উল্লেখ করুন", "ভিন্ন ব্যাখ্যা বিবেচনা করুন", "প্রমাণের সঙ্গে সিদ্ধান্ত মিলিয়ে নিন", "কোনো সংখ্যা অনুমান করে যোগ করবেন না"],
            ["সম্ভাব্য বিকল্পগুলো তালিকাভুক্ত করুন", "প্রতিটি বিকল্পের সুবিধা দেখুন", "খরচ ও সীমাবদ্ধতা বিবেচনা করুন", "বাস্তব উদাহরণ দিয়ে যাচাই করুন", "ঝুঁকি কমানোর উপায় ভাবুন", "অংশীজনের মতামত তুলনা করুন", "সিদ্ধান্তের মানদণ্ড পরিষ্কার করুন"],
            ["একটি বাস্তবসম্মত পরবর্তী কাজ বেছে নিন", "দায়িত্ব ও সময়সীমা নির্ধারণ করুন", "অগ্রগতি মাপার সূচক ঠিক করুন", "প্রয়োজনীয় সহায়তা চিহ্নিত করুন", "ফলাফল পর্যালোচনার সময় ঠিক করুন", "শেখা অনুযায়ী পরিকল্পনা হালনাগাদ করুন", "মূল বার্তাটি মনে রাখুন"],
        ]
        notes = f"এই স্লাইডে “{topic}” বিষয়ের {presentation_type.lower()} দৃষ্টিভঙ্গি তুলে ধরা হয়েছে। শ্রোতাদের প্রেক্ষাপট অনুযায়ী উদাহরণ ব্যাখ্যা করুন এবং অযাচাইকৃত তথ্যকে নিশ্চিত সত্য হিসেবে উপস্থাপন করবেন না।"
    else:
        subtitle = f"{tone} {presentation_type.lower()} for {audience_text}"
        subtitles = [
            "Set the context and clarify why this topic matters.",
            "Identify the people involved and the needs to address.",
            "Separate evidence, examples, and assumptions.",
            "Compare practical options and trade-offs.",
            "Turn the strongest insight into clear next steps.",
            "Decide how progress and outcomes will be reviewed.",
        ]
        bullet_sets = [
            [f"Define {topic} in one clear statement.", f"Explain why it matters to {audience_text.lower()}.", "Name the people and context involved.", "State the key question this deck answers.", "Separate known facts from assumptions.", "Preview the path from insight to action.", "Keep the scope focused and understandable."],
            [f"Identify who is affected by {topic}.", "Describe the audience's needs and constraints.", "Use a familiar example to explain the context.", "Compare different stakeholder perspectives.", "Include relevant voices in the discussion.", "Prioritize needs before proposing action.", "Avoid assuming every audience has the same experience."],
            ["Use verifiable information and credible sources.", "Explain the idea through a concrete example.", "Distinguish observations from interpretation.", "State limitations and open questions.", "Consider a reasonable alternative explanation.", "Connect conclusions directly to available evidence.", "Do not add unsupported statistics."],
            ["List realistic options before choosing one.", "Compare benefits, costs, and constraints.", "Use an example to test each option.", "Identify risks and ways to reduce them.", "Consider how the choice affects stakeholders.", "Set clear criteria for a decision.", "Explain the trade-offs in plain language."],
            ["Choose one practical next action.", "Assign an owner and a realistic timeline.", "Define a measure of progress.", "Identify support or resources required.", "Set a time to review the outcome.", "Update the plan when new evidence appears.", "Close with the main message."],
        ]
        notes = f"Use this presentation to explain {topic} through a {presentation_type.lower()} lens. Adapt examples to the audience, distinguish evidence from assumptions, and avoid presenting unverified figures as fact."
    image_topic = re.sub(r"[^\x20-\x7E]", " ", topic).strip()
    if not image_topic:
        image_topic = f"{presentation_type} concept"
    image_topic = slide_clip(re.sub(r"\s+", " ", image_topic), 60)
    slides = []
    for index in range(count - 1):
        stage = index % len(bullet_sets)
        slide_title = outline[index % len(outline)]
        image_query = f"{image_topic} {presentation_type.lower()} concept {index + 1}".strip()
        slides.append({
            "title": slide_title,
            "subtitle": subtitles[stage],
            "emoji": type_icons.get(presentation_type, "✨"),
            "bullets": bullet_sets[stage][:bullet_count],
            "speaker_notes": notes,
            "image_query": image_query[:120],
        })
    return {
        "title": title,
        "subtitle": subtitle,
        "emoji": type_icons.get(presentation_type, "✨"),
        "image_query": f"{image_topic} {presentation_type.lower()} visual"[:120],
        "speaker_notes": notes,
        "slides": slides,
        "language": language,
        "include_pictures": include_pictures,
        "source": "built-in",
    }

def slide_ai_provider(system, prompt):
    providers = []
    if os.environ.get("GEMINI_API_KEY"):
        providers.append(("Gemini", "gemini", os.environ["GEMINI_API_KEY"]))
    if os.environ.get("GROQ_API_KEY"):
        providers.append(("Groq", "https://api.groq.com/openai/v1/chat/completions", os.environ["GROQ_API_KEY"]))
    if os.environ.get("OPENROUTER_API_KEY"):
        providers.append(("OpenRouter", "https://openrouter.ai/api/v1/chat/completions", os.environ["OPENROUTER_API_KEY"]))
    if os.environ.get("OPENAI_API_KEY"):
        providers.append(("OpenAI", "https://api.openai.com/v1/chat/completions", os.environ["OPENAI_API_KEY"]))
    deadline = time.monotonic() + 8
    for name, endpoint, key in providers:
        remaining = deadline - time.monotonic()
        if remaining <= 0.5:
            break
        phase_timeout = min(3, remaining / 2)
        timeout = (phase_timeout, phase_timeout)
        try:
            if endpoint == "gemini":
                response = requests.post(
                    "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                    headers={"x-goog-api-key": key},
                    json={
                        "systemInstruction": {"parts": [{"text": system}]},
                        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                        "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 8000},
                    },
                    timeout=timeout,
                )
                response.raise_for_status()
                content = "".join(
                    part.get("text", "")
                    for part in response.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    if not part.get("thought")
                )
            else:
                body = {
                    "model": "llama-3.3-70b-versatile" if name == "Groq" else ("openai/gpt-4o-mini" if name == "OpenRouter" else "gpt-4o-mini"),
                    "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"},
                    "temperature": 0.65,
                }
                headers = {"Authorization": f"Bearer {key}"}
                if name == "OpenRouter":
                    headers["HTTP-Referer"] = "https://opsnexus.app"
                    headers["X-Title"] = "OpsNexus AI Slide Maker"
                response = requests.post(endpoint, headers=headers, json=body, timeout=timeout)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content[content.find("{"):content.rfind("}") + 1])
            if isinstance(parsed, dict) and isinstance(parsed.get("slides"), list):
                parsed["source"] = name
                return parsed
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, AttributeError):
            continue
    return None

def slide_generated_deck(raw, fallback, count, language, include_pictures):
    if not isinstance(raw, dict) or not isinstance(raw.get("slides"), list) or not raw["slides"]:
        return fallback
    clean_slides = []
    fallback_slides = fallback["slides"]
    for index in range(count - 1):
        candidate = raw["slides"][index] if index < len(raw["slides"]) else {}
        if not isinstance(candidate, dict):
            candidate = {}
        slide = slide_clean_slide(candidate)
        slide["image"] = slide_clip(candidate.get("image_query", candidate.get("image")), 120)
        if len(slide["bullets"]) < 3 or not slide["title"]:
            slide = slide_clean_slide(fallback_slides[index])
            slide["image"] = fallback_slides[index]["image_query"]
        slide["subtitle"] = slide_clip(candidate.get("subtitle"), 250) or fallback_slides[index]["subtitle"]
        slide["notes"] = slide_clip(candidate.get("speaker_notes", candidate.get("notes")), 800) or fallback_slides[index]["speaker_notes"]
        slide["bullets"] = slide["bullets"][:7]
        clean_slides.append(slide)
    title = slide_clip(raw.get("title"), 130) or fallback["title"]
    subtitle = slide_clip(raw.get("subtitle"), 250) or fallback["subtitle"]
    image_query = slide_clip(raw.get("image_query", raw.get("image")), 120) or fallback["image_query"]
    return {
        "title": title,
        "subtitle": subtitle,
        "emoji": slide_clip(raw.get("emoji"), 8) or fallback["emoji"],
        "image_query": image_query,
        "speaker_notes": slide_clip(raw.get("speaker_notes", raw.get("notes")), 800) or fallback["speaker_notes"],
        "slides": [
            {
                "title": item["title"], "subtitle": item["subtitle"], "emoji": item["emoji"],
                "bullets": item["bullets"], "speaker_notes": item["notes"],
                "image_query": item["image"],
            }
            for item in clean_slides
        ],
        "language": language,
        "include_pictures": include_pictures,
        "source": raw.get("source", "AI"),
    }

@app.after_request
def slide_api_no_store(response):
    if request.path.startswith("/api/ai-slide/"):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

@app.post("/api/ai-slide/generate")
def api_ai_slide_generate():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    allowed, used, limit = slide_quota_left("deck")
    if not allowed:
        return jsonify(
            code="quota", error=f"You have used all {limit} presentations for today.",
            limit=limit, what="presentations",
            reset_at=slide_next_utc_midnight().isoformat(),
        ), 429
    data = request.get_json(silent=True) or {}
    topic_value = data.get("topic")
    if not isinstance(topic_value, str):
        return jsonify(error="Enter a presentation topic."), 400
    topic = topic_value.strip()
    if not topic:
        return jsonify(error="Enter a presentation topic."), 400
    if len(topic) > 2000:
        return jsonify(error="The topic must be 2,000 characters or fewer."), 400
    try:
        count = int(data.get("num_slides", 7))
    except (TypeError, ValueError):
        return jsonify(error="Number of slides must be between 3 and 15."), 400
    count = max(3, min(15, count))
    presentation_type = str(data.get("presentation_type") or "Education")
    if presentation_type not in SLIDE_TYPES:
        presentation_type = "Education"
    theme = str(data.get("theme") or "Midnight")
    if theme not in SLIDE_THEMES:
        theme = "Midnight"
    selected_language = str(data.get("language") or "Auto")
    bangla_topic = bool(re.search("[\u0980-\u09ff]", topic))
    language = "Bangla" if selected_language in ("Bangla", "বাংলা") or (selected_language == "Auto" and bangla_topic) else "English"
    tone = slide_clip(data.get("tone") or "Professional", 40)
    audience = slide_clip(data.get("audience") or "General audience", 80)
    detail = slide_clip(data.get("detail") or "Balanced (4-5 points)", 40)
    include_pictures = data.get("include_pictures") is not False
    fallback = slide_fallback_deck(
        topic, presentation_type, language, tone, audience, detail, include_pictures, count,
    )
    system = (
        "Create a useful, specific presentation outline as JSON only. Do not invent statistics or citations. "
        "Return keys title, subtitle, emoji, image_query, speaker_notes, slides. Each slide has title, subtitle, "
        "bullets, speaker_notes, image_query. Keep image_query in English, 2-6 words. Keep speaker notes in the "
        "requested language. Include the exact number of content slides requested and 3-7 concise bullets per slide."
    )
    prompt = (
        f"Presentation type: {presentation_type}\nTheme: {theme}\nLanguage: {language}\nTone: {tone}\n"
        f"Audience: {audience}\nDetail: {detail}\nTotal slides including title slide: {count}\n"
        f"Return exactly {count - 1} content slides; a separate title slide will be added.\nTopic: {topic}"
    )
    generated = slide_ai_provider(system, prompt)
    if not generated:
        result = slide_generated_deck(fallback, fallback, count, language, include_pictures)
    else:
        result = slide_generated_deck(generated, fallback, count, language, include_pictures)
    result["theme"] = theme
    slide_bump("deck")
    return jsonify(result)

@app.get("/api/ai-slide/history")
def api_ai_slide_history_list():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    conn = None
    try:
        conn = slide_history_connection()
        rows = conn.execute(
            "SELECT id, title, updated, deck_json FROM ai_slide_history WHERE user_id = ? ORDER BY updated DESC",
            (slide_current_user(),),
        ).fetchall()
        items = []
        for hid, title, updated, deck_json in rows:
            try:
                saved_deck = json.loads(deck_json) if deck_json else {}
                items.append({"id": hid, "title": title, "updated": updated, "slides": len(saved_deck.get("slides", [])) + 1})
            except (ValueError, TypeError):
                items.append({"id": hid, "title": title or "Untitled", "updated": updated, "slides": 1})
        return jsonify(items=items)
    except sqlite3.Error:
        return jsonify(error="Could not load presentation history."), 500
    finally:
        if conn:
            conn.close()

@app.get("/api/ai-slide/history/<history_id>")
def api_ai_slide_history_get(history_id):
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    if not re.fullmatch(r"[a-f0-9]{16}", history_id):
        return jsonify(error="That presentation was not found."), 404
    conn = None
    try:
        conn = slide_history_connection()
        row = conn.execute(
            "SELECT deck_json, theme FROM ai_slide_history WHERE user_id = ? AND id = ?",
            (slide_current_user(), history_id),
        ).fetchone()
        if not row:
            return jsonify(error="That presentation was not found."), 404
        deck = {}
        try:
            deck = json.loads(row[0])
        except (ValueError, TypeError):
            pass
        return jsonify(id=history_id, deck=deck, theme=row[1])
    except (sqlite3.Error, ValueError, TypeError):
        return jsonify(error="Could not open that presentation."), 500
    finally:
        if conn:
            conn.close()

@app.post("/api/ai-slide/history")
def api_ai_slide_history_save():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    data = request.get_json(silent=True) or {}
    deck = slide_clean_deck(data.get("deck"))
    if not deck["slides"]:
        return jsonify(error="Nothing to save."), 400
    theme = data.get("theme")
    if not isinstance(theme, str) or theme not in SLIDE_THEMES:
        theme = "Midnight"
    conn = None
    try:
        conn = slide_history_connection()
        now = int(time.time())
        user_id = slide_current_user()
        history_id = str(data.get("id") or "")
        if not re.fullmatch(r"[a-f0-9]{16}", history_id):
            history_id = secrets.token_hex(8)
        existing = conn.execute(
            "SELECT created FROM ai_slide_history WHERE user_id = ? AND id = ?",
            (user_id, history_id),
        ).fetchone()
        created = existing[0] if existing else now
        conn.execute(
            """INSERT INTO ai_slide_history(user_id,id,title,created,updated,theme,deck_json)
               VALUES(?,?,?,?,?,?,?)
               ON CONFLICT(user_id,id) DO UPDATE SET
               title=excluded.title, updated=excluded.updated, theme=excluded.theme, deck_json=excluded.deck_json""",
            (user_id, history_id, deck["title"] or "Untitled presentation", created, now, theme, json.dumps(deck, ensure_ascii=False)),
        )
        stale = conn.execute(
            "SELECT id FROM ai_slide_history WHERE user_id = ? ORDER BY updated DESC LIMIT -1 OFFSET 30",
            (user_id,),
        ).fetchall()
        if stale:
            conn.executemany(
                "DELETE FROM ai_slide_history WHERE user_id = ? AND id = ?",
                [(user_id, row[0]) for row in stale],
            )
        conn.commit()
        return jsonify(id=history_id)
    except sqlite3.Error:
        if conn:
            conn.rollback()
        return jsonify(error="Could not save this presentation to history."), 500
    finally:
        if conn:
            conn.close()

@app.post("/api/ai-slide/history/delete")
def api_ai_slide_history_delete():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    history_id = str((request.get_json(silent=True) or {}).get("id") or "")
    if not re.fullmatch(r"[a-f0-9]{16}", history_id):
        return jsonify(error="That presentation was not found."), 404
    conn = None
    try:
        conn = slide_history_connection()
        cursor = conn.execute(
            "DELETE FROM ai_slide_history WHERE user_id = ? AND id = ?",
            (slide_current_user(), history_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            return jsonify(error="That presentation was not found."), 404
        return jsonify(ok=True)
    except sqlite3.Error:
        if conn:
            conn.rollback()
        return jsonify(error="Could not delete that presentation."), 500
    finally:
        if conn:
            conn.close()

@app.get("/api/ai-slide/photo")
def api_ai_slide_photo():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    query = request.args.get("q", "")[:120]
    topic = request.args.get("t", "")[:120]
    theme = request.args.get("theme", "Midnight")
    if theme not in SLIDE_THEMES:
        theme = "Midnight"
    data = slide_photo(query, topic, theme)
    try:
        with Image.open(io.BytesIO(data)) as image:
            mimetype = "image/png" if image.format == "PNG" else "image/jpeg"
    except (OSError, ValueError):
        return jsonify(error="Could not create the slide image."), 500
    return Response(data, mimetype=mimetype, headers={"Cache-Control": "private, max-age=3600"})

@app.post("/api/ai-slide/export/pptx")
def api_ai_slide_export_pptx():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    data = request.get_json(silent=True) or {}
    deck = slide_clean_deck(data.get("deck"))
    theme = data.get("theme")
    if not isinstance(theme, str) or theme not in SLIDE_THEMES:
        theme = "Midnight"
    if not deck["slides"]:
        return jsonify(error="Create a presentation before exporting."), 400
    output = slide_build(deck, theme, noimg=not deck["pics"])
    return send_file(
        output, as_attachment=True, download_name="presentation.pptx",
        mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation",
    )

@app.post("/api/ai-slide/export/xlsx")
def api_ai_slide_export_xlsx():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    data = request.get_json(silent=True) or {}
    deck = slide_clean_deck(data.get("deck"))
    theme = data.get("theme")
    if not isinstance(theme, str) or theme not in SLIDE_THEMES:
        theme = "Midnight"
    if not deck["slides"]:
        return jsonify(error="Create a presentation before exporting."), 400
    colors = SLIDE_THEMES[theme]
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Presentation"
    sheet.append(["Slide #", "Title", "Key Points", "Image Query", "Speaker Notes"])
    sheet.append([1, deck["title"], deck["subtitle"], deck["image"], deck["notes"]])
    for number, item in enumerate(deck["slides"], start=2):
        sheet.append([
            number, item["title"], "\n".join(f"• {bullet}" for bullet in item["bullets"]),
            item["image"], item["notes"],
        ])
    for row in sheet.iter_rows():
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = "s"
            cell.font = Font(name="Calibri", bold=cell.row == 1, color=colors[4])
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor=colors[3])
        cell.font = Font(name="Calibri", bold=True, color=colors[0] if theme not in ("Ivory", "Sky") else colors[4])
    for column, width in zip("ABCDE", (9, 36, 68, 34, 58)):
        sheet.column_dimensions[column].width = width
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return send_file(
        output, as_attachment=True, download_name="presentation.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

@app.post("/api/ai-slide/export/pdf")
def api_ai_slide_export_pdf():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    images = (request.get_json(silent=True) or {}).get("images")
    if not isinstance(images, list) or not 3 <= len(images) <= 15:
        return jsonify(error="PDF export requires between 3 and 15 rendered slides."), 400
    page_images = []
    total_bytes = 0
    for value in images:
        if not isinstance(value, str) or len(value) > 4_000_000:
            return jsonify(error="A rendered slide image is invalid or too large."), 400
        match = re.fullmatch(r"data:image/(?:jpeg|png);base64,([A-Za-z0-9+/=]+)", value)
        if not match:
            return jsonify(error="A rendered slide image has an unsupported format."), 400
        try:
            image_data = base64.b64decode(match.group(1), validate=True)
        except (ValueError, binascii.Error):
            return jsonify(error="A rendered slide image could not be decoded."), 400
        total_bytes += len(image_data)
        if total_bytes > 24_000_000:
            return jsonify(error="The rendered presentation is too large to export."), 413
        try:
            with Image.open(io.BytesIO(image_data)) as image:
                if image.format not in ("JPEG", "PNG"):
                    return jsonify(error="A rendered slide image has an unsupported format."), 400
                if image.width > 5000 or image.height > 5000:
                    return jsonify(error="A rendered slide image exceeds the supported dimensions."), 413
                image.verify()
        except (OSError, ValueError):
            return jsonify(error="A rendered slide image is not valid."), 400
        page_images.append(image_data)
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=(960, 540), pageCompression=1)
    for image_data in page_images:
        pdf.drawImage(ImageReader(io.BytesIO(image_data)), 0, 0, width=960, height=540, preserveAspectRatio=False)
        pdf.showPage()
    pdf.save()
    output.seek(0)
    return send_file(output, as_attachment=True, download_name="presentation.pdf", mimetype="application/pdf")

@app.route('/api/generate', methods=['POST'])
def api_generate():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    ok, used, limit = slide_quota_left("deck")
    if not ok:
        return jsonify(code="quota", error=f"You have used all {limit} presentations for today.", limit=limit, what="presentations",
                       reset_at=slide_next_utc_midnight().isoformat()), 429
    d = request.get_json(silent=True) or {}
    try:
        n = min(12, max(3, int(d.get("count") or 6)))
    except (TypeError, ValueError):
        n = 6
    system = ('Write a natural, specific presentation, like an experienced human teacher or consultant. '
              'Vary slide titles; avoid cliches. Do not invent statistics. Reply with JSON only: '
              '{"title":str,"subtitle":str,"emoji":str,"image":str,"notes":str,"slides":[{"title":str,"emoji":str,"bullets":[str],"image":str,"notes":str}]}. '
              'Use the number of bullets per slide that the Detail option asks for (3-6), each under 10 words, and match the requested tone and audience. "emoji" is ONE emoji that fits the topic. '
              '"image" is a 2-4 word ENGLISH photo search query that visually matches that slide. '
              '"notes" is a 2-3 sentence speaker script for that slide, in the presentation language.')
    ask = (f"Type: {d.get('type')}\nSuggested flow: {d.get('type')}\nLanguage: English (write title, subtitle, bullets and notes only in this language)\n"
           f"Content slides: {n}\nTone: {str(d.get('tone') or 'Professional')[:40]}\nAudience: {str(d.get('aud') or 'General audience')[:40]}\n"
           f"Detail: {str(d.get('detail') or 'Balanced (4-5 points)')[:40]}\nRequest: {str(d.get('prompt'))[:2000]}")
    key = os.environ.get("GEMINI_API_KEY")
    text, err = None, ({"code": "config", "error": "The AI service is not configured. Please contact the admin."}, 500)
    if key:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
                              timeout=45, headers={"x-goog-api-key": key},
                              json={"systemInstruction": {"parts": [{"text": system}]},
                                    "contents": [{"role": "user", "parts": [{"text": ask}]}],
                                    "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 8000}})
            if r.ok:
                body = r.json()
                text = "".join(p.get("text", "") for p in body.get("candidates", [{}])[0].get("content", {}).get("parts", []) if not p.get("thought"))
        except Exception:
            text = None
    if text is None:
        return jsonify({"code": "error", "error": "The AI service is not available right now. Please try again later."}), 502
    try:
        data = json.loads(text[text.find("{"):text.rfind("}") + 1])
    except Exception:
        return jsonify({"code": "error", "error": "The AI reply could not be understood. Please try again."}), 502
    slide_bump("deck")
    return jsonify(data)

@app.route('/api/regen', methods=['POST'])
def api_regen():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    ok, used, limit = slide_quota_left("regen")
    if not ok:
        return jsonify(code="quota", error=f"You have used all {limit} slide rewrites for today.", limit=limit, what="slide rewrites",
                       reset_at=slide_next_utc_midnight().isoformat()), 429
    d = request.get_json(silent=True) or {}
    sl = slide_clean_slide(d.get("slide"))
    topic = slide_clip(d.get("topic"), 200)
    instr = slide_clip(d.get("instruction"), 300)
    system = ('You rewrite ONE slide of a presentation. Reply with JSON only: '
              '{"title":str,"emoji":str,"bullets":[str],"image":str,"notes":str}. 3-6 bullets, each under 10 words. '
              '"image" is a 2-4 word ENGLISH photo search query. "notes" is a 2-3 sentence speaker script. Do not invent statistics.')
    ask = (f"Presentation topic: {topic}\nLanguage: English\nCurrent slide title: {sl['title']}\nCurrent bullets: {' | '.join(sl['bullets'])}\n"
           f"Change request: {instr or 'Rewrite this slide with fresh, clearer wording.'}")
    key = os.environ.get("GEMINI_API_KEY")
    text, err = None, ({"code": "config", "error": "The AI service is not configured. Please contact the admin."}, 500)
    if key:
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent",
                              timeout=45, headers={"x-goog-api-key": key},
                              json={"systemInstruction": {"parts": [{"text": system}]},
                                    "contents": [{"role": "user", "parts": [{"text": ask}]}],
                                    "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 8000}})
            if r.ok:
                body = r.json()
                text = "".join(p.get("text", "") for p in body.get("candidates", [{}])[0].get("content", {}).get("parts", []) if not p.get("thought"))
        except Exception:
            text = None
    if text is None:
        return jsonify({"code": "error", "error": "The AI service is not available right now. Please try again later."}), 502
    try:
        new = slide_clean_slide(json.loads(text[text.find("{"):text.rfind("}") + 1]))
    except Exception:
        return jsonify({"code": "error", "error": "The AI reply could not be understood. Please try again."}), 502
    if not new["bullets"]:
        return jsonify({"code": "error", "error": "The AI reply could not be understood. Please try again."}), 502
    slide_bump("regen")
    return jsonify(new)

@app.route('/api/me')
def api_me():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    ok, used, limit = slide_quota_left("deck")
    return jsonify(user=session.get("user_id") or session.get("username"), admin=(session.get("role") == "Admin"), used=used, limit=limit)

@app.get('/api/history')
def api_hist_list():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    try:
        items = []
        for raw in slide_kv_hgetall(f"slide:hist:{session.get('user_id', '') or session.get('username','')}").values():
            r = json.loads(raw)
            items.append({"id": r["id"], "title": r.get("title", ""), "updated": r.get("updated", 0), "slides": len(r["deck"]["slides"])})
        items.sort(key=lambda x: -x["updated"])
        return jsonify(items=items)
    except Exception:
        return jsonify(error="Could not load your presentations. Please try again."), 502

@app.get('/api/history/<hid>')
def api_hist_get(hid):
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    try:
        uid = session.get('user_id', '') or session.get('username', '')
        raw = slide_kv_hget(f"slide:hist:{uid}", hid) if re.fullmatch(r"[a-f0-9]{12}", hid) else None
        if not raw:
            return jsonify(error="That presentation was not found."), 404
        r = json.loads(raw)
        return jsonify(id=r["id"], deck=r["deck"], theme=r.get("theme", "Midnight"))
    except Exception:
        return jsonify(error="Could not open the presentation. Please try again."), 502

@app.post('/api/history')
def api_hist_save():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    d = request.get_json(silent=True) or {}
    deck = slide_clean_deck(d.get("deck"))
    if not deck["slides"]:
        return jsonify(error="Nothing to save."), 400
    theme = d.get("theme") if d.get("theme") in SLIDE_THEMES else "Midnight"
    try:
        uid = session.get('user_id', '') or session.get('username', '')
        hid, created = str(d.get("id") or ""), int(time.time())
        old = slide_kv_hget(f"slide:hist:{uid}", hid) if re.fullmatch(r"[a-f0-9]{12}", hid) else None
        if old:
            created = json.loads(old).get("created", created)
        else:
            hid = secrets.token_hex(6)
        slide_kv_hset(f"slide:hist:{uid}", hid, json.dumps({"id": hid, "title": deck["title"], "created": created, "updated": int(time.time()), "theme": theme, "deck": deck}))
        rows = sorted((json.loads(v) for v in slide_kv_hgetall(f"slide:hist:{uid}").values()), key=lambda r: r.get("updated", 0))
        for r in rows[:-30]:
            slide_kv_hdel(f"slide:hist:{uid}", r["id"])
        return jsonify(id=hid)
    except Exception:
        return jsonify(error="Could not save. Please try again."), 502

@app.post('/api/history/delete')
def api_hist_delete():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    hid = str((request.get_json(silent=True) or {}).get("id", ""))
    try:
        uid = session.get('user_id', '') or session.get('username', '')
        if re.fullmatch(r"[a-f0-9]{12}", hid):
            slide_kv_hdel(f"slide:hist:{uid}", hid)
        return api_hist_list()
    except Exception:
        return jsonify(error="Could not delete. Please try again."), 502

@app.get('/api/photo')
def api_photo():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    theme = request.args.get("theme", "Midnight")
    if theme not in SLIDE_THEMES:
        theme = "Midnight"
    data = slide_photo(request.args.get("q", "")[:80], request.args.get("t", "")[:80], theme)
    with Image.open(io.BytesIO(data)) as image:
        mimetype = "image/png" if image.format == "PNG" else "image/jpeg"
    return Response(data, mimetype=mimetype, headers={"Cache-Control": "private, max-age=3600"})

@app.post('/api/excel')
def api_excel():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    deck = slide_clean_deck((request.get_json(silent=True) or {}).get("deck"))
    wb = Workbook()
    ws = wb.active
    ws.title = "Slides"
    ws.append(["Slide", "Title", "Points", "Speaker notes"])
    ws.append([1, deck["title"], deck["subtitle"], deck["notes"]])
    for n, item in enumerate(deck["slides"], 2):
        ws.append([n, str(item.get("title", "")), "\n".join("• " + b for b in item["bullets"]), item["notes"]])
    for row in ws.iter_rows():
        for cell in row:
            if isinstance(cell.value, str):
                cell.data_type = "s"
            face = "Kalpurush" if re.search("[\u0980-\u09ff]", str(cell.value)) else "Calibri"
            cell.font = Font(name=face, bold=cell.row == 1, color="FFFFFF" if cell.row == 1 else "000000")
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    for cell in ws[1]:
        cell.fill = PatternFill("solid", fgColor="3B2A8C")
    for col, width in zip("ABCD", (8, 38, 70, 60)):
        ws.column_dimensions[col].width = width
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return send_file(out, as_attachment=True, download_name="presentation.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

@app.post('/api/download')
def api_download():
    if not slide_allowed():
        return jsonify(error="Please log in again."), 401
    d = request.get_json(silent=True) or {}
    return send_file(slide_build(slide_clean_deck(d.get("deck")), d.get("theme"), bool(d.get("noimg"))),
        as_attachment=True, download_name="presentation.pptx",
        mimetype="application/vnd.openxmlformats-officedocument.presentationml.presentation")

@app.route('/api/accounts', methods=['GET', 'POST'])
def api_accounts():
    if session.get("role") != "Admin":
        return jsonify(error="Not allowed."), 403
    if request.method == 'POST':
        d = request.get_json(silent=True) or {}
        name, pw = str(d.get("username", "")).strip().lower(), str(d.get("password", ""))
        try:
            if not re.fullmatch(r"[a-z0-9_.-]{3,30}", name):
                return jsonify(error="Username: 3-30 letters, numbers, dot, dash or underscore.", users=[]), 400
            if len(pw) < 6:
                return jsonify(error="Password must be at least 6 characters.", users=[]), 400
            if name == (os.environ.get("MASTER_USER", "slide2026")).lower() or slide_user_get(name):
                return jsonify(error="That username already exists.", users=[]), 400
            salt = secrets.token_hex(16)
            slide_user_put(name, {"salt": salt, "hash": slide_hash_pw(pw, salt), "created": int(time.time())})
            return jsonify(message=f"Account '{name}' created.", users=[])
        except Exception:
            return jsonify(error="Could not save the account. Please try again.", users=[]), 502
    try:
        rows = []
        for name, rec in sorted(slide_kv_hgetall("slide:users").items()):
            rec = json.loads(rec) if isinstance(rec, str) else rec
            rows.append({"name": name, "used": slide_used_today("deck", name), "limit": rec.get("limit", SLIDE_DAILY), "disabled": bool(rec.get("disabled"))})
        return jsonify(users=rows, persistent=SLIDE_PERSISTENT, default_limit=SLIDE_DAILY)
    except Exception:
        return jsonify(error="Could not read accounts.", users=[], persistent=SLIDE_PERSISTENT), 502

@app.post('/api/accounts/update')
def api_accounts_update():
    if session.get("role") != "Admin":
        return jsonify(error="Not allowed."), 403
    d = request.get_json(silent=True) or {}
    name = str(d.get("username", "")).strip().lower()
    try:
        rec = slide_user_get(name)
        if not rec:
            return jsonify(error="Account not found."), 404
        if d.get("password"):
            pw = str(d["password"])
            if len(pw) < 6:
                return jsonify(error="Password must be at least 6 characters."), 400
            rec["salt"] = secrets.token_hex(16)
            rec["hash"] = slide_hash_pw(pw, rec["salt"])
        if d.get("limit") not in (None, ""):
            try:
                rec["limit"] = max(0, min(200, int(d["limit"])))
            except ValueError:
                return jsonify(error="Limit must be a number."), 400
        if "disabled" in d:
            rec["disabled"] = bool(d["disabled"])
        slide_user_put(name, rec)
        return jsonify(message=f"Account '{name}' updated.")
    except Exception:
        return jsonify(error="Could not update the account. Please try again."), 502

@app.post('/api/accounts/delete')
def api_accounts_delete():
    if session.get("role") != "Admin":
        return jsonify(error="Not allowed."), 403
    name = str((request.get_json(silent=True) or {}).get("username", "")).strip().lower()
    try:
        slide_user_del(name)
        return jsonify(message=f"Account '{name}' removed.")
    except Exception:
        return jsonify(error="Could not remove the account. Please try again."), 502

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
 groups={'general':['company_name','currency_symbol','date_format','rows_per_page'],'operator':['active_operators','default_balance','min_balance','max_balance','low_balance_limit'],'security':['reject_remark_required','admin_can_add','admin_can_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_approve'],'invoice':['invoice_title','invoice_logo_text','invoice_header_text','invoice_address','invoice_phone','invoice_email','invoice_footer_note','invoice_page_size','invoice_orientation','invoice_margin_top','invoice_margin_right','invoice_margin_bottom','invoice_margin_left'],'theme':['theme'],'app_version':['app_version','min_supported_version','force_update','release_notes','apk_filename']}
 bools={'allow_duplicate_phone','reject_remark_required','admin_can_add','admin_can_delete','admin_can_bulk_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_bulk_delete','hr_can_approve','member_can_view_balance','member_can_view_logs','otp_login_enabled','notifications_enabled','requisition_notifications','low_balance_notifications','show_prepared_by','show_approved_by'}
 for k in groups.get(sec,[]):
  if k in bools:d[k]=request.form.get(k)=='true'
  elif k=='operator_prefixes':
   try:d[k]=json.loads(request.form.get(k,'{}'))
   except ValueError:return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Invalid JSON'))
  elif k=='admin_password':
   if request.form.get(k,'').strip():d[k]=request.form[k].strip()
  elif sec=='invoice':
   value=request.form.get(k,d.get(k,'')).strip()
   if k=='invoice_page_size':
    if value not in ('A4','Letter'): return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Choose a valid invoice paper size.'))
   elif k=='invoice_orientation':
    if value not in ('portrait','landscape'): return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Choose a valid invoice orientation.'))
   elif k.startswith('invoice_margin_'):
    if not re.fullmatch(r'\d{1,2}(?:\.\d{1,2})?',value) or float(value)>50:
     return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Margins must be between 0 and 50 mm.'))
    value=format(float(value),'g')
   else:
    limits={'invoice_title':120,'invoice_logo_text':160,'invoice_header_text':200,'invoice_address':300,'invoice_phone':50,'invoice_email':120,'invoice_footer_note':500}
    value=value[:limits[k]]
    if k=='invoice_email' and value and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',value):
     return redirect(url_for('dashboard',tab='settings',section=sec,success_msg='Error: Enter a valid invoice email address.'))
   d[k]=value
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
    name = request.form.get('name', '').strip()
    phone = request.form.get('phone', '').strip()
    designation = request.form.get('designation', '').strip()
    operator = request.form.get('operator')
    app_settings = load_settings()
    balance_raw = (request.form.get('starting_balance') or request.form.get('balance') or '').strip()
    try:
        balance = int(balance_raw or 0)
    except ValueError:
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Balance must be a whole number!'))
    if balance < 0 or balance > to_int(app_settings.get('max_balance', 100000)):
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Balance is outside the configured limits!'))
    active_ops = app_settings.get('active_operators', DEFAULT_SETTINGS['active_operators'])
    if isinstance(active_ops, str):
        active_ops = [x.strip() for x in active_ops.split(',') if x.strip()]
    if operator not in active_ops:
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: This operator is disabled in Settings!'))
    
    if not name or not phone or not designation:
        return redirect(url_for('dashboard', tab='employees', success_msg="Error: All fields are required!"))

    if not phone.isdigit() or len(phone) != 11 or not phone.startswith('01'):
        return redirect(url_for('dashboard', tab='employees', success_msg="Error: Invalid phone number format!"))
    
    prefix = phone[:3]
    prefix_rules = app_settings.get('operator_prefixes', DEFAULT_SETTINGS['operator_prefixes'])
    allowed_prefixes = [x.strip() for x in str(prefix_rules.get(operator, '')).split(',') if x.strip()]
    valid = prefix in allowed_prefixes

    if not valid:
        return redirect(url_for('dashboard', tab='employees', success_msg=f"Error: Phone prefix {prefix} does not match selected operator {operator}!"))
    
    conn = sqlite3.connect(DB_NAME)
    conn.execute("INSERT INTO employees (name, phone, designation, operator, balance, used, status, created_date) VALUES (?, ?, ?, ?, ?, 0, 'Active', CURRENT_DATE)",
                 (name, phone, designation, operator, balance))
    log_act(conn, f"New member added: {name} ({phone})")
    if balance > 0:
        fund_record(conn, 'out', balance, 'New member balance', f"Opening balance for {name}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='employees', success_msg=f"New member '{name}' added successfully!"))

@app.route('/edit_member', methods=['POST'])
def edit_member():
    if not session.get('logged_in') or not perm('members', 'edit'):
        return _deny()

    emp_id = to_int(request.form.get('emp_id'), -1)
    name = request.form.get('name', '').strip()
    phone = request.form.get('phone', '').strip()
    designation = request.form.get('designation', '').strip()
    operator = request.form.get('operator', '').strip()
    status = request.form.get('status', '').strip()
    balance_raw = (request.form.get('balance') or '').strip()
    if emp_id < 1 or not name or not phone or not designation or not operator or status not in ('Active', 'Deactive'):
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: All member fields are required!'))
    try:
        balance = int(balance_raw or 0)
    except ValueError:
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Balance must be a whole number!'))

    app_settings = load_settings()
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    emp = conn.execute("SELECT * FROM employees WHERE id = ?", (emp_id,)).fetchone()
    if not emp:
        conn.close()
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Member not found!'))

    old_balance = to_int(emp['balance'])
    balance_out_of_range = (
        balance < 0
        or balance > to_int(app_settings.get('max_balance', 10000000))
    )
    if balance != old_balance and balance_out_of_range:
        conn.close()
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Balance is outside the configured limits!'))

    phone_changed = phone != emp['phone']
    operator_changed = operator != emp['operator']
    if phone_changed or operator_changed:
        if not phone.isdigit() or len(phone) != 11 or not phone.startswith('01'):
            conn.close()
            return redirect(url_for('dashboard', tab='employees', success_msg='Error: Invalid phone number format!'))

        active_ops = app_settings.get('active_operators', DEFAULT_SETTINGS['active_operators'])
        if isinstance(active_ops, str):
            active_ops = [x.strip() for x in active_ops.split(',') if x.strip()]
        if operator not in active_ops:
            conn.close()
            return redirect(url_for('dashboard', tab='employees', success_msg='Error: This operator is disabled in Settings!'))

        prefix_rules = app_settings.get('operator_prefixes', DEFAULT_SETTINGS['operator_prefixes'])
        allowed_prefixes = [x.strip() for x in str(prefix_rules.get(operator, '')).split(',') if x.strip()]
        if phone[:3] not in allowed_prefixes:
            conn.close()
            return redirect(url_for('dashboard', tab='employees', success_msg=f'Error: Phone prefix {phone[:3]} does not match selected operator {operator}!'))

    try:
        updated = conn.execute(
            "UPDATE employees SET name = ?, phone = ?, designation = ?, operator = ?, balance = ?, status = ? WHERE id = ?",
            (name, phone, designation, operator, balance, status, emp_id)
        )
    except sqlite3.IntegrityError:
        conn.close()
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: This member conflicts with an existing employee record!'))
    if updated.rowcount != 1:
        conn.close()
        return redirect(url_for('dashboard', tab='employees', success_msg='Error: Member not found!'))

    log_act(conn, f"Updated member: {emp['name']} ({phone})")
    if balance > old_balance:
        fund_record(conn, 'out', balance - old_balance, 'Member balance adjustment', f"{name}: ৳{old_balance} to ৳{balance}")
    conn.commit()
    conn.close()
    return redirect(url_for('dashboard', tab='employees', success_msg=f"Member '{name}' updated successfully!"))


@app.route('/delete_member/<int:emp_id>', methods=['POST'])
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
        return redirect(url_for('dashboard', tab='employees', delete_msg=f"Successfully moved {len(emp_ids)} selected member(s) to the recycle bin!"))
        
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
    return redirect(url_for('dashboard', tab='requisitions', delete_msg=f"Requisition #{req_id} has been moved to the recycle bin."))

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
        return redirect(url_for('dashboard', tab='requisitions', delete_msg=f"Successfully moved {len(req_ids)} selected requisition(s) to the recycle bin!"))
        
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
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
        <meta name="theme-color" content="#0b1210">
        <meta name="mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
        <meta name="apple-mobile-web-app-title" content="OpsNexus">
        <link rel="manifest" href="/manifest.json">
        <link rel="apple-touch-icon" href="/static/icons/icon-192.png">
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
            @media screen and (max-width: 768px) {
                body { margin: 0; padding: 12px; }
                .print-container { width: 100%; max-width: 100%; padding: 18px 14px; }
                .header, .footer { flex-wrap: wrap; gap: 12px; }
                .header > div, .footer > div { min-width: 0; max-width: 100%; overflow-wrap: anywhere; }
                .company-title { font-size: 19px; }
                .report-title { font-size: 16px; }
                .info-table { table-layout: fixed; }
                .info-table th, .info-table td { padding: 8px; font-size: 14px; overflow-wrap: anywhere; }
                .signature-line { max-width: 100%; }
            }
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
                    <td style="color: #10b981; font-weight: bold; font-size: 16px;">৳{{ emp['balance'] }}</td>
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
    invoice = _invoice_print_config()

    print_template = '''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
        <meta name="theme-color" content="#0b1210">
        <meta name="mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-capable" content="yes">
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
        <meta name="apple-mobile-web-app-title" content="OpsNexus">
        <link rel="manifest" href="/manifest.json">
        <link rel="apple-touch-icon" href="/static/icons/icon-192.png">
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

            @page { size: {{ invoice.page_size }} {{ invoice.orientation }}; margin: {{ invoice.margins }}; }
            .pad-bg { display: none; }
            .pad-top, .pad-bot { height: 0; }
            table.pad-wrap { width: 100%; border-collapse: collapse; }
            table.pad-wrap > thead, table.pad-wrap > tfoot { display: table-header-group; }
            table.pad-wrap > tfoot { display: table-footer-group; }
            table.pad-wrap > tbody > tr > td, table.pad-wrap > thead > tr > td, table.pad-wrap > tfoot > tr > td { border: none; padding: 0; background: transparent; }
            @media screen and (max-width: 768px) {
                body { margin: 0; padding: 12px; }
                .print-container { width: 100%; max-width: 100%; padding: 18px 14px; }
                .header, .footer { flex-wrap: wrap; gap: 12px; }
                .header > div, .footer > div { min-width: 0; max-width: 100%; overflow-wrap: anywhere; }
                .company-title { font-size: 19px; }
                .report-title { font-size: 16px; }
                .info-table { table-layout: fixed; }
                .info-table th, .info-table td { padding: 8px; font-size: 14px; overflow-wrap: anywhere; }
                .signature-line { max-width: 100%; }
            }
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
                body[data-custom-branding="false"] .print-container .header .company-title,
                body[data-custom-branding="false"] .sheet .head .company { display: none; }
                body:not([data-page-layout="A4-portrait"]) .pad-bg { display: none !important; }
            }
        </style>
    </head>
    <body data-page-layout="{{ invoice.page_size }}-{{ invoice.orientation }}" data-custom-branding="{{ 'true' if invoice.custom_branding else 'false' }}" onload="window.print()">
<div class="pad-bg"><img src="/letterhead.jpg" alt=""></div>
<table class="pad-wrap"><thead><tr><td><div class="pad-top"></div></td></tr></thead><tfoot><tr><td><div class="pad-bot"></div></td></tr></tfoot><tbody><tr><td>
        <div class="print-container">
            <div class="header">
                <div>
                    {% if invoice.logo_text %}<div class="logo-text">{{ invoice.logo_text }}</div>{% endif %}
                    <div class="company-title">{{ invoice.title }}</div>
                    <div class="invoice-contact">{% if invoice.address %}{{ invoice.address }}{% endif %}{% if invoice.phone %}<br>{{ invoice.phone }}{% endif %}{% if invoice.email %}<br>{{ invoice.email }}{% endif %}</div>
                </div>
                <div style="text-align: right; font-size: 13px; color: #64748b;">
                    <div>{{ invoice.header_text or 'Official Requisition Pad' }}</div>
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
                <div>{{ invoice.title }}</div>
                <div>{{ invoice.footer_note or 'System Generated Slip' }}</div>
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
    return render_template_string(print_template, req=req, created=created, status_color=status_color, remark=remark, invoice=invoice)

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
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
<meta name="theme-color" content="#0b1210">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="OpsNexus">
<link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/static/icons/icon-192.png">
<title>{{ title }} - {{ month_label }}</title>
<style>
  @page { size: {{ invoice.page_size }} {{ invoice.orientation }}; margin: {{ invoice.margins }}; }
  * { box-sizing: border-box; }
  body { font-family: 'Segoe UI', Tahoma, Arial, sans-serif; background:var(--t-bg); margin:0; padding:20px; color:var(--t-text); }
  .toolbar { max-width:900px; margin:0 auto 14px; display:flex; flex-wrap:wrap; gap:10px; align-items:center; }
  .toolbar form { display:flex; gap:8px; align-items:center; margin:0; }
  .toolbar input[type=month]{ padding:8px 10px; border:1px solid var(--t-inborder); border-radius:6px; background:var(--t-surface2); color:var(--t-text); }
  .btn { background:var(--t-accent); color:var(--t-onaccent); border:none; padding:9px 18px; border-radius:6px; font-size:14px; cursor:pointer; text-decoration:none; display:inline-block; }
  .btn.gray { background:var(--t-border); color:var(--t-text); }
  .btn.green { background:#059669; color:#fff; }
  .sheet { max-width:900px; margin:auto; background:var(--t-surface); padding:32px 36px; border:1px solid var(--t-border); border-radius:6px; box-shadow:0 1px 3px rgba(0,0,0,.2); }
  .head { display:flex; justify-content:space-between; align-items:flex-start; border-bottom:3px solid var(--t-accent); padding-bottom:14px; margin-bottom:16px; }
  .company { font-size:26px; font-weight:800; letter-spacing:1px; color:var(--t-accent); }
  .logo-text { font-size:12px; font-weight:700; color:var(--t-text2); margin-bottom:3px; }
  .brand-meta { font-size:11px; color:var(--t-text2); margin-top:3px; white-space:pre-line; }
  .sub { font-size:12px; color:var(--t-text2); text-align:right; line-height:1.6; }
  .rtitle { text-align:center; font-size:18px; font-weight:700; text-transform:uppercase; letter-spacing:1px; margin:6px 0 4px; color:var(--t-text); }
  .rmonth { text-align:center; color:var(--t-text2); font-size:14px; margin-bottom:18px; }
  .cards { display:flex; flex-wrap:wrap; gap:10px; margin-bottom:18px; }
  .card { flex:1 1 140px; border:1px solid var(--t-border); border-left:4px solid var(--t-accent); border-radius:6px; padding:10px 12px; background:var(--t-surface2); }
  .card .v { font-size:20px; font-weight:800; color:var(--t-accent); }
  .card .l { font-size:11px; color:var(--t-text2); text-transform:uppercase; letter-spacing:.5px; }
  h3 { font-size:14px; margin:20px 0 8px; padding-bottom:4px; border-bottom:1px solid var(--t-border); color:var(--t-accent); }
  table { width:100%; border-collapse:collapse; font-size:12.5px; margin-bottom:6px; }
  th, td { border:1px solid var(--t-border); padding:6px 8px; text-align:left; vertical-align:top; color:var(--t-text); }
  th { background:var(--t-surface2); color:var(--t-text2); }
  tr { page-break-inside:avoid; }
  thead { display:table-header-group; }
  .empty { color:var(--t-text2); font-style:italic; padding:8px 0; }
  .note { font-size:11.5px; color:var(--t-text2); margin:6px 0; }
  .sign { display:flex; justify-content:space-between; margin-top:70px; }
  .sign div { text-align:center; width:200px; border-top:1px solid #333; padding-top:5px; font-size:13px; font-weight:600; color:var(--t-text); }
  .foot { display:flex; justify-content:space-between; margin-top:28px; padding-top:10px; border-top:1px solid var(--t-border); font-size:11.5px; color:var(--t-text2); }

  @page { size: {{ invoice.page_size }} {{ invoice.orientation }}; margin: {{ invoice.margins }}; }
  .pad-bg { display: none; }
  .pad-top, .pad-bot { height: 0; }
  table.pad-wrap { width: 100%; border-collapse: collapse; }
  table.pad-wrap > thead, table.pad-wrap > tfoot { display: table-header-group; }
  table.pad-wrap > tfoot { display: table-footer-group; }
  table.pad-wrap > tbody > tr > td, table.pad-wrap > thead > tr > td, table.pad-wrap > tfoot > tr > td { border: none; padding: 0; background: transparent; }
  @media print {
    body { background:#fff; padding:0; }
    .toolbar { display:none; }
    .sheet { border:none; padding:0; max-width:none; border-radius:0; box-shadow:none; }

    * { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    html { margin: 0 !important; padding: 0 !important; background: #fff !important; } body { margin: 0 !important; padding: 0 !important; background: transparent !important; } .sheet, .print-container { background: transparent !important; }
    .pad-bg { display: block; position: fixed; left: 0; top: 0; width: 210mm; height: 297mm; z-index: -1; }
    .pad-bg img { width: 100%; height: 100%; display: block; }
    body:not([data-page-layout="A4-portrait"]) .pad-bg { display: none !important; }
    body:not([data-page-layout="A4-portrait"]) .pad-top,
    body:not([data-page-layout="A4-portrait"]) .pad-bot { height: 0 !important; }
    body:not([data-page-layout="A4-portrait"]) table.pad-wrap { width: 100%; }
    body:not([data-page-layout="A4-portrait"]) table.pad-wrap > tbody > tr > td { padding: 0 !important; }
    .pad-top { height: 58mm; }
    .pad-bot { height: 32mm; }
    table.pad-wrap { width: 210mm; }
    table.pad-wrap > tbody > tr > td { padding: 0 15mm !important; }
    body[data-custom-branding="false"] .sheet .head .company { display: none; }
  }
</style></head>
<body data-page-layout="{{ invoice.page_size }}-{{ invoice.orientation }}" data-custom-branding="{{ 'true' if invoice.custom_branding else 'false' }}">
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
    <div class="brand">
      {% if invoice.logo_text %}<div class="logo-text">{{ invoice.logo_text }}</div>{% endif %}
      <div class="company">{{ invoice.title }}</div>
      {% if invoice.address %}<div class="brand-meta">{{ invoice.address }}</div>{% endif %}
      {% if invoice.phone or invoice.email %}<div class="brand-meta">{{ invoice.phone }}{% if invoice.phone and invoice.email %} · {% endif %}{{ invoice.email }}</div>{% endif %}
    </div>
    <div class="sub"><div>{{ invoice.header_text or print_header }}</div><div>Generated: {{ generated }}</div><div>By: {{ prepared_by }}</div></div>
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
  <div class="foot"><div>{{ invoice.title }}</div><div>{{ invoice.footer_note or print_footer }}</div></div>
</div>
</td></tr></tbody></table>
</body></html>
"""

REPORT_TYPES = {
    'all': 'All Reports',
    'dashboard_summary': 'Dashboard Summary Report',
    'members': 'All Members List Report',
    'requisitions': 'Office Requisition Report',
    'users': 'Users Report',
    'ai_slides': 'AI Slide Report',
    'settings_audit': 'Settings & Audit Summary',
}
REPORT_SCHEMA_TABLES = (
    'employees', 'requisitions', 'app_users', 'activity_logs', 'app_settings',
    'settings', 'role_permissions', 'access_control',
)


def _report_schema(conn):
    tables = {row[0] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    schema = {}
    for table in REPORT_SCHEMA_TABLES:
        if table in tables:
            quoted = '"' + table.replace('"', '""') + '"'
            schema[table] = {row[1] for row in conn.execute(
                'PRAGMA table_info(%s)' % quoted)}
    return schema


def _report_rows(conn, schema, table, columns, required=(), date_col=None,
                 start=None, end=None, filters=None, search='', search_fields=()):
    available = schema.get(table)
    if available is None:
        return [], '%s table is not available.' % table
    missing = [column for column in required if column not in available]
    if missing:
        return [], '%s table is missing required columns: %s.' % (
            table, ', '.join(missing))

    selected = [column for column in columns if column in available]
    if not selected:
        return [], '%s table has no reportable columns.' % table
    quote = lambda name: '"' + name.replace('"', '""') + '"'
    clauses, params, notes = [], [], []
    if date_col and start and end:
        if date_col in available:
            clauses.append('substr(CAST(%s AS TEXT),1,10) BETWEEN ? AND ?' % quote(date_col))
            params.extend((start, end))
        else:
            notes.append('Date filtering is unavailable because %s.%s is absent.' % (table, date_col))
    for key, column in (filters or {}).items():
        value = str(column[1] if isinstance(column, tuple) else '')
        column_name = column[0] if isinstance(column, tuple) else key
        if not value:
            continue
        if column_name in available:
            clauses.append('%s = ?' % quote(column_name))
            params.append(value)
        else:
            notes.append('The %s filter is unavailable in this schema.' % key)
    if search:
        searchable = [column for column in search_fields if column in available]
        if searchable:
            clauses.append('(' + ' OR '.join(
                'CAST(%s AS TEXT) LIKE ?' % quote(column) for column in searchable) + ')')
            params.extend(['%' + search + '%'] * len(searchable))

    order_column = 'id' if 'id' in available else (date_col if date_col in available else selected[0])
    sql = 'SELECT %s FROM %s' % (
        ','.join(quote(column) for column in selected), quote(table))
    if clauses:
        sql += ' WHERE ' + ' AND '.join(clauses)
    sql += ' ORDER BY %s ASC' % quote(order_column)
    try:
        rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
    except sqlite3.Error:
        app.logger.exception('Report query failed for table %s', table)
        return [], 'Data is temporarily unavailable because this report query failed.'
    return rows, ' '.join(notes)


def _report_table(title, headers, rows, printable=False):
    return {
        'title': title,
        'headers': headers,
        'rows': [
            {
                'cells': list(row) + ([print_url] if printable else []),
                'print_url': print_url,
            }
            for row, print_url in (
                (item if printable else (item, '')) for item in rows
            )
        ],
        'printable': printable,
    }


def _report_number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0


def _report_build_data(args):
    today = bd_now().date()
    month_start = today.replace(day=1)

    def parse_date(value):
        if not value:
            return None
        try:
            return _DT.strptime(value, '%Y-%m-%d').date()
        except (TypeError, ValueError):
            return None

    start_raw, end_raw = str(args.get('start_date', '') or ''), str(args.get('end_date', '') or '')
    start_date, end_date = parse_date(start_raw), parse_date(end_raw)
    errors = []
    if start_raw and start_date is None:
        errors.append('Start date is invalid.')
    if end_raw and end_date is None:
        errors.append('End date is invalid.')
    start_date = start_date or month_start
    end_date = end_date or today
    if start_date > end_date:
        errors.append('Start date must be on or before end date.')
    valid_range = not errors

    report_type = str(args.get('report_type', 'all') or 'all')
    if report_type not in REPORT_TYPES:
        report_type = 'all'
        errors.append('Unknown report type; showing all reports.')
    status = str(args.get('status', '') or '')[:40]
    search = str(args.get('search', '') or '').strip()[:120]
    role_filter = str(args.get('role', '') or '')[:40]
    department_filter = str(args.get('department', '') or '')[:80]
    requester_filter = str(args.get('requester', '') or '').strip()[:100]
    period_days = max(1, (end_date - start_date).days + 1)
    previous_end = start_date - _TD(days=1)
    previous_start = previous_end - _TD(days=period_days - 1)
    start, end = start_date.isoformat(), end_date.isoformat()
    previous_start_s, previous_end_s = previous_start.isoformat(), previous_end.isoformat()
    status_filter = status if status.lower() not in ('all', 'any') else ''

    schema, db_note = {}, ''
    conn = None
    try:
        conn = sqlite3.connect(DB_NAME)
        conn.row_factory = sqlite3.Row
        schema = _report_schema(conn)
    except sqlite3.Error:
        app.logger.exception('Could not inspect report database schema')
        db_note = 'Report data is unavailable because the database could not be read.'

    def read(table, columns, required=(), date_col=None, from_date=None,
             to_date=None, filters=None, search_fields=()):
        if not valid_range and (from_date or to_date):
            return [], 'No rows were queried because the date range is invalid.'
        if conn is None:
            return [], db_note or 'The database is unavailable.'
        return _report_rows(
            conn, schema, table, columns, required=required, date_col=date_col,
            start=from_date, end=to_date, filters=filters, search=search,
            search_fields=search_fields)

    def filters_for(status_value=status_filter, role_value=role_filter,
                    department_value=department_filter, requester_value=requester_filter):
        return {
            'status': ('status', status_value),
            'role': ('role', role_value),
            'department': ('department', department_value),
            'requester': ('emp_name', requester_value),
        }

    members, member_note = [], ''
    members_previous, members_previous_note = [], ''
    all_members, all_members_note = [], ''
    requisitions, requisitions_note = [], ''
    requisitions_previous, requisitions_previous_note = [], ''
    users, users_note = [], ''
    users_previous, users_previous_note = [], ''
    if perm('members', 'view'):
        members, member_note = read(
            'employees', ['id', 'name', 'role', 'department', 'designation', 'phone', 'status', 'created_date'],
            required=('name',), date_col='created_date', from_date=start, to_date=end,
            filters=filters_for(), search_fields=('name', 'phone', 'designation', 'role', 'department'))
        members_previous, members_previous_note = read(
            'employees', ['id', 'name', 'balance', 'status', 'created_date'],
            required=('name',), date_col='created_date', from_date=previous_start_s,
            to_date=previous_end_s, filters={'status': ('status', status_filter)},
            search_fields=('name',))
        all_members, all_members_note = read(
            'employees', ['name', 'balance'], required=('name',), search_fields=('name',))
    if perm('requisitions', 'view'):
        req_columns = ['id', 'emp_name', 'type', 'details', 'status', 'created_date',
                       'amount', 'remark', 'reject_reason']
        requisitions, requisitions_note = read(
            'requisitions', req_columns, required=('emp_name',), date_col='created_date',
            from_date=start, to_date=end, filters=filters_for(),
            search_fields=('emp_name', 'type', 'details', 'status'))
        requisitions_previous, requisitions_previous_note = read(
            'requisitions', req_columns, required=('emp_name',), date_col='created_date',
            from_date=previous_start_s, to_date=previous_end_s,
            filters={'status': ('status', status_filter), 'requester': ('emp_name', requester_filter)},
            search_fields=('emp_name', 'type', 'details'))
    if perm('users', 'view'):
        users, users_note = read(
            'app_users', ['id', 'full_name', 'user_id', 'email', 'role', 'status', 'created_at'],
            required=('id',), date_col='created_at', from_date=start, to_date=end,
            filters={'status': ('status', status_filter), 'role': ('role', role_filter)},
            search_fields=('full_name', 'user_id', 'email', 'role'))
        users_previous, users_previous_note = read(
            'app_users', ['id', 'full_name', 'role', 'status', 'created_at'],
            required=('id',), date_col='created_at', from_date=previous_start_s,
            to_date=previous_end_s, filters={'status': ('status', status_filter), 'role': ('role', role_filter)},
            search_fields=('full_name', 'user_id', 'role'))

    balance_by_name = {}
    for member in all_members:
        name = str(member.get('name') or '')
        balance_by_name[name] = balance_by_name.get(name, 0) + _report_number(member.get('balance'))
    current_amount = sum(_report_number(row.get('amount')) for row in requisitions)
    previous_amount = sum(_report_number(row.get('amount')) for row in requisitions_previous)
    amount_available = bool(schema.get('requisitions') and 'amount' in schema['requisitions'])

    def percent_change(current, previous):
        if not previous:
            return '—' if not current else 'New'
        return '%+.1f%%' % ((current - previous) * 100.0 / abs(previous))

    status_counts = []
    for label, rows in (('Members', members), ('Requisitions', requisitions), ('Users', users)):
        grouped = {}
        for row in rows:
            key = str(row.get('status') or 'Unknown')
            grouped[key] = grouped.get(key, 0) + 1
        status_counts.extend([[label, key, count] for key, count in sorted(grouped.items())])

    daily = {}
    for row in members:
        day = str(row.get('created_date') or '')[:10]
        if day:
            item = daily.setdefault(day, [0, 0, 0])
            item[0] += 1
    for row in requisitions:
        day = str(row.get('created_date') or '')[:10]
        if day:
            item = daily.setdefault(day, [0, 0, 0])
            item[1] += 1
            item[2] += _report_number(row.get('amount'))

    sections = []
    current_summary = [
        ['Members added', len(members), len(members_previous), percent_change(len(members), len(members_previous))],
        ['Requisitions', len(requisitions), len(requisitions_previous), percent_change(len(requisitions), len(requisitions_previous))],
        ['Requisition amount', current_amount if amount_available else 'Unavailable',
         previous_amount if amount_available else 'Unavailable',
         percent_change(current_amount, previous_amount) if amount_available else 'Unavailable'],
        ['User accounts created', len(users), len(users_previous), percent_change(len(users), len(users_previous))],
    ]
    summary_notes = [note for note in (
        member_note, members_previous_note, requisitions_note,
        requisitions_previous_note, users_note, users_previous_note) if note]
    sections.append({
        'key': 'dashboard_summary', 'title': REPORT_TYPES['dashboard_summary'],
        'kpis': [
            ['Members in period', len(members) if perm('members', 'view') else 'Restricted'],
            ['Requisitions in period', len(requisitions) if perm('requisitions', 'view') else 'Restricted'],
            ['Requisition amount', current_amount if amount_available and perm('requisitions', 'view') else 'Unavailable'],
        ],
        'tables': [
            _report_table('Period-over-period comparison',
                          ['Measure', 'Current period', 'Previous period', 'Change'], current_summary),
            _report_table('Status breakdown', ['Record type', 'Status', 'Count'], status_counts),
            _report_table('Daily trend', ['Date', 'Members added', 'Requisitions', 'Requisition amount'],
                          [[day, *values] for day, values in sorted(daily.items())]),
        ],
        'notes': 'Current: %s to %s. Previous: %s to %s. %s' % (
            start, end, previous_start_s, previous_end_s, ' '.join(summary_notes)),
    })

    member_schema = schema.get('employees', set())
    member_rows = []
    for index, row in enumerate(members, 1):
        member_rows.append([
            index, row.get('name') or '', row.get('role') or '—',
            row.get('department') or '—', row.get('designation') or '—',
            row.get('phone') or '—', row.get('status') or '—',
        ])
    member_notes = [note for note in (member_note, all_members_note) if note]
    if 'role' not in member_schema:
        member_notes.append('Member role data is not present in the employees table.')
    if 'department' not in member_schema:
        member_notes.append('Department data is not present in the employees table.')
    sections.append({
        'key': 'members', 'title': REPORT_TYPES['members'], 'kpis': [],
        'tables': [_report_table('Members', ['#', 'Name', 'Role', 'Department', 'Designation', 'Phone', 'Status'], member_rows)],
        'notes': ' '.join(member_notes),
    })

    requisition_rows = []
    for index, row in enumerate(requisitions, 1):
        requisition_rows.append(([
            index, row.get('emp_name') or '', row.get('type') or '',
            row.get('details') or '', row.get('status') or '',
            row.get('created_date') or '',
            row.get('amount') if amount_available else 'Unavailable',
            balance_by_name.get(str(row.get('emp_name') or ''), 'Unavailable'),
        ], '/print_requisition/%s' % row['id'] if row.get('id') is not None else ''))
    req_notes = [note for note in (requisitions_note, all_members_note) if note]
    if not amount_available:
        req_notes.append('Amount totals are unavailable because the requisitions amount column is absent.')
    sections.append({
        'key': 'requisitions', 'title': REPORT_TYPES['requisitions'],
        'kpis': [['Requisition count', len(requisitions)],
                 ['Amount total', current_amount if amount_available else 'Unavailable']],
        'tables': [_report_table('Requisitions', [
            '#', 'Requester', 'Type', 'Details', 'Status', 'Date', 'Amount', 'Member balance', 'Print'
        ], requisition_rows, printable=True)],
        'notes': ' '.join(req_notes),
    })

    user_rows = [[index, row.get('full_name') or '', row.get('user_id') or '',
                  row.get('email') or '', row.get('role') or '',
                  row.get('status') or '', row.get('created_at') or '']
                 for index, row in enumerate(users, 1)]
    user_statuses = {}
    for row in users:
        state = str(row.get('status') or 'Unknown')
        user_statuses[state] = user_statuses.get(state, 0) + 1
    sections.append({
        'key': 'users', 'title': REPORT_TYPES['users'],
        'kpis': [['Accounts in period', len(users)],
                 ['Active', user_statuses.get('Active', 0)],
                 ['Inactive / other', len(users) - user_statuses.get('Active', 0)]],
        'tables': [_report_table('User accounts', [
            '#', 'Name', 'User ID', 'Email', 'Role', 'Status', 'Created'
        ], user_rows)],
        'notes': users_note,
    })

    slide_rows, generated_count, slide_notes = [], 0, []
    slide_store = slide_load()
    if not isinstance(slide_store, dict):
        slide_store = {}
    app_user_names = {str(row.get('user_id') or ''): str(row.get('full_name') or row.get('user_id') or '')
                      for row in users}
    visible_slide_owners = None
    if not (is_hr() or is_owner()):
        visible_slide_owners = {str(session.get('user_id') or session.get('username') or session.get('user') or '')}
    slide_history_conn = None
    try:
        slide_history_conn = slide_history_connection()
        if visible_slide_owners is None:
            history_rows = slide_history_conn.execute(
                "SELECT user_id, title, created, updated FROM ai_slide_history ORDER BY updated DESC"
            ).fetchall()
        else:
            history_rows = slide_history_conn.execute(
                "SELECT user_id, title, created, updated FROM ai_slide_history WHERE user_id = ? ORDER BY updated DESC",
                (next(iter(visible_slide_owners)),),
            ).fetchall()
        for owner, saved_title, created_ts, updated_ts in history_rows:
            created_day = _DT.fromtimestamp(int(created_ts)).strftime('%Y-%m-%d') if created_ts else ''
            updated_day = _DT.fromtimestamp(int(updated_ts)).strftime('%Y-%m-%d') if updated_ts else ''
            if created_day and not start <= created_day <= end:
                continue
            title = str(saved_title or 'Untitled')[:150]
            if search and search.lower() not in (title + ' ' + owner).lower():
                continue
            slide_rows.append([title, app_user_names.get(owner, owner or 'Unknown'),
                               created_day or 'Unknown', updated_day or 'Unknown', 'Saved'])
    except sqlite3.Error:
        slide_notes.append('Saved slide history could not be read from SQLite.')
    finally:
        if slide_history_conn:
            slide_history_conn.close()
    slide_counters = slide_store.get('c', {})
    if isinstance(slide_counters, dict):
        for counter_key, count in slide_counters.items():
            parts = str(counter_key).split(':')
            if len(parts) != 5 or parts[:3] != ['slide', 'use', 'deck']:
                continue
            owner, generated_day = parts[3], parts[4]
            if visible_slide_owners is not None and owner not in visible_slide_owners:
                continue
            if start <= generated_day <= end:
                generated_count += int(count or 0) if str(count or '0').isdigit() else 0
    if not slide_rows and not slide_notes:
        slide_notes.append('No saved slide history is available in SQLite.')
    sections.append({
        'key': 'ai_slides', 'title': REPORT_TYPES['ai_slides'],
        'kpis': [['Generated in period', generated_count], ['Saved decks listed', len(slide_rows)]],
        'tables': [_report_table('Saved decks', ['Deck', 'Owner', 'Created', 'Updated', 'Status'], slide_rows)],
        'notes': ' '.join(slide_notes),
    })

    settings_audit_rows = []
    settings_notes = []
    if perm('settings', 'view'):
        settings_table = 'app_settings' if 'app_settings' in schema else 'settings'
        settings_rows, settings_note = read(
            settings_table, ['key', 'value'], required=('key', 'value'),
            search_fields=('key', 'value'))
        if settings_note:
            settings_notes.append(settings_note)
        values = dict(DEFAULT_SETTINGS)
        for row in settings_rows:
            key = str(row.get('key') or '')
            raw_value = row.get('value')
            try:
                values[key] = json.loads(raw_value) if isinstance(raw_value, str) else raw_value
            except (ValueError, TypeError):
                values[key] = raw_value
        secret_pattern = re.compile(r'(password|secret|token|otp|credential|api[_-]?key)', re.I)
        for key in sorted(values):
            value = '[REDACTED]' if secret_pattern.search(key) else str(values[key])[:500]
            settings_audit_rows.append(['Configuration', key, value, '', ''])

        access_table = 'role_permissions' if 'role_permissions' in schema else 'access_control'
        access_rows, access_note = read(
            access_table, ['role', 'module', 'action', 'allowed'],
            required=('role', 'module', 'allowed'), search_fields=('role', 'module'))
        if access_note:
            settings_notes.append(access_note)
        access_groups = {}
        for row in access_rows:
            key = (str(row.get('role') or ''), str(row.get('module') or ''))
            totals = access_groups.setdefault(key, [0, 0])
            totals[0] += 1
            totals[1] += int(bool(row.get('allowed')))
        for (role_name, module), (total, allowed) in sorted(access_groups.items()):
            settings_audit_rows.append(['Access', '%s / %s' % (role_name, module),
                                        '%s of %s actions allowed' % (allowed, total), '', ''])

        log_columns = ['id', 'action', 'timestamp', 'actor_name', 'actor_role']
        log_rows, log_note = read(
            'activity_logs', log_columns, required=('action',), date_col='timestamp',
            from_date=start, to_date=end, search_fields=('action', 'actor_name', 'actor_role'))
        if log_note:
            settings_notes.append(log_note)
        for row in log_rows:
            action = str(row.get('action') or '')
            if not re.search(r'(config|setting|role|permission|theme|password|user|security|access)', action, re.I):
                continue
            action = re.sub(
                r'(?i)\b(password|secret|token|otp|api[_ -]?key)\b\s*[:=]\s*\S+',
                r'\1=[REDACTED]', action)[:240]
            settings_audit_rows.append([
                'Audit', action, '', str(row.get('timestamp') or ''),
                str(row.get('actor_name') or row.get('actor_role') or '—'),
            ])
    else:
        settings_notes.append('Settings and audit details require Settings view permission.')
    sections.append({
        'key': 'settings_audit', 'title': REPORT_TYPES['settings_audit'],
        'kpis': [['Configuration items', sum(row[0] == 'Configuration' for row in settings_audit_rows)],
                 ['Access rules', sum(row[0] == 'Access' for row in settings_audit_rows)],
                 ['Recent key changes', sum(row[0] == 'Audit' for row in settings_audit_rows)]],
        'tables': [_report_table('Configuration, access and audit', [
            'Category', 'Item', 'Value / summary', 'Date', 'Actor'
        ], settings_audit_rows)],
        'notes': ' '.join(settings_notes),
    })

    status_options = sorted({
        str(row.get('status')) for rows in (members, requisitions, users)
        for row in rows if row.get('status')
    })
    role_options = sorted({
        str(row.get('role')) for rows in (users, members)
        for row in rows if row.get('role')
    })
    department_options = sorted({
        str(row.get('department')) for row in members if row.get('department')
    })
    if conn is not None:
        conn.close()
    return {
        'report_type': report_type, 'report_types': REPORT_TYPES,
        'start_date': start, 'end_date': end, 'status': status,
        'search': search, 'role': role_filter, 'department': department_filter,
        'requester': requester_filter, 'status_options': status_options,
        'role_options': role_options, 'department_options': department_options,
        'department_available': 'department' in schema.get('employees', set()),
        'errors': errors, 'sections': sections,
    }


def _report_export(data, export_type):
    sections = [section for section in data['sections']
                if data['report_type'] == 'all' or section['key'] == data['report_type']]
    filename = 'OpsNexus-Report-%s' % data['report_type']
    if export_type == 'csv':
        output = io.StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow(['OpsNexus Report', data['report_type']])
        writer.writerow(['Period', data['start_date'], data['end_date']])
        for section in sections:
            for table in section['tables']:
                writer.writerow([])
                writer.writerow([section['title'], table['title']])
                writer.writerow(table['headers'])
                for row in table['rows']:
                    writer.writerow(row['cells'])
        return Response(
            '\ufeff' + output.getvalue(), mimetype='text/csv; charset=utf-8',
            headers={'Content-Disposition': 'attachment; filename="%s.csv"' % filename})

    try:
        from openpyxl import Workbook
    except ImportError:
        return Response('Excel export dependency is unavailable.', status=503, mimetype='text/plain')
    workbook = Workbook()
    workbook.remove(workbook.active)
    for section in sections:
        for table in section['tables']:
            sheet_name = (section['key'] + '-' + table['title'])[:31]
            sheet = workbook.create_sheet(title=sheet_name)
            sheet.append([section['title'] + ' — ' + table['title']])
            sheet.append(table['headers'])
            for row in table['rows']:
                sheet.append(row['cells'])
    if not workbook.sheetnames:
        workbook.create_sheet(title='Report')
    output = io.BytesIO()
    workbook.save(output)
    return Response(
        output.getvalue(),
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename="%s.xlsx"' % filename})


REPORT_DASHBOARD_TEMPLATE = r'''<style>
@page{size:{{ invoice.page_size }} {{ invoice.orientation }};margin:{{ invoice.margins }}}
.report-page{color:var(--t-text)}
.report-filters,.report-card,.report-legacy{background:color-mix(in srgb,var(--t-surface) 10%,transparent);border:1px solid var(--t-border);border-radius:16px;backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);box-shadow:none}
.report-print-header,.report-print-footer{display:none}
.report-filters{padding:16px;margin:0 0 20px}
.report-filter-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;align-items:end}
.report-filter-grid label{display:block;color:var(--t-text2);font-size:12px;font-weight:700;margin-bottom:5px}
.report-filter-grid input,.report-filter-grid select{width:100%;padding:9px 10px;border:1px solid var(--t-inborder);border-radius:8px;background:var(--t-input);color:var(--t-text)}
.report-actions{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:12px}
.report-actions button,.report-actions a{border:0;border-radius:8px;padding:9px 14px;background:var(--t-accent);color:var(--t-onaccent);font-weight:700;text-decoration:none;cursor:pointer}
.report-actions .report-secondary{background:var(--t-surface2);color:var(--t-text);border:1px solid var(--t-border)}
.report-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));gap:18px}
.report-card{padding:18px;min-width:0}
.report-card h3{margin:0 0 12px;color:var(--t-accent);font-size:17px}
.report-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px;margin-bottom:14px}
.report-kpi{padding:11px;border:1px solid var(--t-border);border-radius:10px;background:color-mix(in srgb,var(--t-surface2) 10%,transparent);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
.report-kpi strong{display:block;color:var(--t-accent);font-size:19px}
.report-kpi span{color:var(--t-muted);font-size:11px}
.report-table-wrap{overflow:auto}
.report-table{border-collapse:collapse;width:100%;min-width:560px;margin:0}
.report-table thead tr{background:color-mix(in srgb,var(--t-surface2) 10%,transparent)}
.report-table th,.report-table td{padding:9px 10px;border-bottom:1px solid var(--t-border);color:var(--t-text);text-align:left;font-size:12.5px}
.report-table th{color:#fff;background:transparent;font-size:11px;text-transform:uppercase;letter-spacing:.04em}
.report-table tbody tr{background:color-mix(in srgb,var(--t-surface) 10%,transparent)}
.report-table tbody td{background:transparent}
.report-table tbody tr:nth-child(even){background:color-mix(in srgb,var(--t-surface) 10%,transparent)}
.report-table .report-print-link{color:var(--t-accent);font-weight:700}
.report-note,.report-empty{margin:10px 0 0;color:var(--t-muted);font-size:12px}
.report-alert{padding:10px 12px;margin-bottom:10px;border-radius:8px;background:var(--t-soft);color:var(--t-text2)}
.report-legacy{margin-top:20px;padding:14px}
.report-legacy summary{cursor:pointer;color:var(--t-accent);font-weight:700}
.report-legacy .report-grid{margin-top:14px}
@media print{
  .report-print-header{display:flex;justify-content:space-between;gap:16px;margin-bottom:12mm;padding-bottom:5mm;border-bottom:1px solid #888;color:#111}
  .report-print-header strong{display:block;font-size:18px}
  .report-print-header small{display:block;margin-top:3px}
  .report-print-footer{display:block;margin-top:8mm;padding-top:3mm;border-top:1px solid #888;color:#333;font-size:10pt}
  .top-header,.sidebar,.d3-hero,.section-header-bar,.section-kpi-grid,.report-filters,.report-legacy{display:none!important}
  .app-layout{display:block!important;margin:0!important;min-height:0!important}
  .main-content{margin:0!important;padding:0!important;width:100%!important}
  .report-grid{display:block}
  .report-card{break-inside:avoid;margin:0 0 12mm;box-shadow:none;background:#fff;border:1px solid #bbb}
  .report-table{min-width:0}
}
@media(max-width:600px){.report-card{padding:13px}.report-filter-grid{grid-template-columns:1fr 1fr}}
@media(max-width:768px){
  .report-page{min-width:0;max-width:100%;overflow-x:clip}
  .report-filter-grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
  .report-actions{display:flex;flex-wrap:wrap;gap:8px}
  .report-actions button{min-height:44px}
  .report-table-wrap{max-width:100%;overflow-x:auto;overscroll-behavior-x:contain;-webkit-overflow-scrolling:touch}
  .report-table{min-width:560px}
  .report-card{min-width:0}
  .sheet{padding:18px 14px}
  .head{flex-wrap:wrap;gap:12px}
  .sub{text-align:left}
  .sign{gap:16px}
  .sign div{width:45%;overflow-wrap:anywhere}
}
</style>
<div class="report-page">
  <div class="report-print-header">
    <div>{% if invoice.logo_text %}<small>{{ invoice.logo_text }}</small>{% endif %}<strong>{{ invoice.title }}</strong>
      {% if invoice.address %}<small>{{ invoice.address }}</small>{% endif %}
      {% if invoice.phone or invoice.email %}<small>{{ invoice.phone }}{% if invoice.phone and invoice.email %} · {% endif %}{{ invoice.email }}</small>{% endif %}
    </div>
    <div>{{ invoice.header_text }}</div>
  </div>
  <form class="report-filters" method="get" action="/report">
    <div class="report-filter-grid">
      <div><label for="report-type">Report type</label><select id="report-type" name="report_type">
        {% for key, label in report_types.items() %}<option value="{{ key }}" {% if report_type == key %}selected{% endif %}>{{ label }}</option>{% endfor %}
      </select></div>
      <div><label for="report-start">Start date</label><input id="report-start" type="date" name="start_date" value="{{ start_date }}"></div>
      <div><label for="report-end">End date</label><input id="report-end" type="date" name="end_date" value="{{ end_date }}"></div>
      <div><label for="report-status">Status</label><select id="report-status" name="status"><option value="">All statuses</option>
        {% for value in status_options %}<option value="{{ value }}" {% if status == value %}selected{% endif %}>{{ value }}</option>{% endfor %}
      </select></div>
      <div><label for="report-search">Search</label><input id="report-search" type="search" name="search" value="{{ search }}" maxlength="120" placeholder="Name, type, details..."></div>
      <div><label for="report-role">Role</label><select id="report-role" name="role"><option value="">All roles</option>
        {% for value in role_options %}<option value="{{ value }}" {% if role == value %}selected{% endif %}>{{ value }}</option>{% endfor %}
      </select></div>
      <div><label for="report-department">Department</label><select id="report-department" name="department" {% if not department_available %}disabled{% endif %}>
        <option value="">{% if department_available %}All departments{% else %}Not in current schema{% endif %}</option>
        {% for value in department_options %}<option value="{{ value }}" {% if department == value %}selected{% endif %}>{{ value }}</option>{% endfor %}
      </select></div>
      <div><label for="report-requester">Requester</label><input id="report-requester" type="search" name="requester" value="{{ requester }}" maxlength="100" placeholder="Requester name"></div>
    </div>
    <div class="report-actions">
      <button type="submit">Apply</button>
      <button type="button" class="report-secondary" onclick="window.print()">Print</button>
      <button type="submit" class="report-secondary" name="export" value="csv">Export CSV</button>
      <button type="submit" class="report-secondary" name="export" value="xlsx">Export Excel</button>
    </div>
  </form>
  {% for error in errors %}<div class="report-alert">{{ error }}</div>{% endfor %}
  <div class="report-grid">
    {% for section in sections %}
    {% if report_type == 'all' or report_type == section.key %}
    <section class="report-card" data-report-section="{{ section.key }}">
      <h3>{{ section.title }}</h3>
      {% if section.kpis %}<div class="report-kpis">{% for kpi in section.kpis %}
        <div class="report-kpi"><strong>{{ kpi[1] }}</strong><span>{{ kpi[0] }}</span></div>
      {% endfor %}</div>{% endif %}
      {% for table in section.tables %}
        <h4>{{ table.title }}</h4>
        {% if table.rows %}<div class="report-table-wrap"><table class="report-table">
          <thead><tr>{% for header in table.headers %}<th>{{ header }}</th>{% endfor %}</tr></thead>
          <tbody>{% for row in table.rows %}<tr>
            {% for cell in row.cells %}<td>{% if table.printable and loop.last and cell %}<a class="report-print-link" href="{{ cell }}" target="_blank" rel="noopener">Print</a>{% else %}{{ cell }}{% endif %}</td>{% endfor %}
          </tr>{% endfor %}</tbody>
        </table></div>{% else %}<div class="report-empty">No data is available for this period.</div>{% endif %}
      {% endfor %}
      {% if section.notes %}<p class="report-note">{{ section.notes }}</p>{% endif %}
    </section>
    {% endif %}
    {% endfor %}
  </div>
  <details class="report-legacy"><summary>Existing monthly printable reports</summary>
    <div class="report-grid">{{ existing_cards|safe }}</div>
  </details>
  <div class="report-print-footer">{{ invoice.footer_note }}</div>
</div>'''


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
    invoice = _invoice_print_config(st)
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
        invoice=invoice,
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

    return (FM_CSS + form_html + '''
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

# --- App Version & Update API Endpoints ---
@app.route("/api/app-version")
def api_app_version():
    """Return current app version and update information."""
    app_version = "1.0.02"
    min_supported_version = "1.0.01"
    force_update = "0"
    release_notes = "UI refinements, AI Slide fixes, and stability improvements."
    apk_filename = "OpsNexus-v1.0.02.apk"
    download_url = "/download/app/" + apk_filename
    return jsonify(
        version=app_version,
        force_update=(force_update == "1"),
        release_notes=release_notes,
        download_url=download_url,
    )


@app.route("/download/app/<filename>")
def api_download_app(filename):
    """Serve APK files for in-app update downloads from static/releases/."""
    import os
    from flask import send_file, abort

    # Ensure the file is an .apk (security)
    if not filename.endswith(".apk"):
        abort(404)

    # Use APP_DIR defined at module level (line 57)
    releases_dir = os.path.join(APP_DIR, "static", "releases")
    # Auto-create the directory if missing
    if not os.path.exists(releases_dir):
        os.makedirs(releases_dir, exist_ok=True)

    # Check if file exists
    file_path = os.path.join(releases_dir, filename)
    if not os.path.isfile(file_path):
        abort(404)

    return send_file(
        file_path,
        mimetype="application/vnd.android.package-archive",
        as_attachment=True,
        download_name=filename,
    )


# --- App Version & Update Control Section inside Settings ---
# (The UI references these settings keys; no new route needed if already handled)

if __name__ == '__main__':
    # debug=True with host 0.0.0.0 exposes the Werkzeug debugger to the network.
    # Development-e chalate: set FLASK_DEBUG=1
    app.run(host='0.0.0.0', port=5000, debug=os.environ.get('FLASK_DEBUG') == '1')