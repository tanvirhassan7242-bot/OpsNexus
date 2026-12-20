import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'r', encoding='utf-8') as f:
    data = f.read()

# Replace the entire settings block
old_block = '''    elif tab == 'settings':
        settings=load_settings()
        sections=[('general','1. General / Company',[('company_name','Company name','text'),('currency_symbol','Currency symbol','text'),('date_format','Date format','text'),('rows_per_page','Default rows per page','number')]),('operator','2. Operator widgets',[('active_operators','Active operators (comma separated)','text'),('operator_prefixes','Operator phone prefixes JSON','json'),('default_balance','New member default balance','number'),('min_balance','Minimum balance','number'),('max_balance','Maximum balance','number'),('low_balance_limit','Low balance alert limit','number')]),('member','3. Member Settings',[('designations','Designation list','text'),('allow_duplicate_phone','Allow duplicate phone number','bool'),('default_member_status','Default member status','text')]),('requisition','4. Requisition Settings',[('requisition_types','Requisition types','text'),('reject_remark_required','Reject remark compulsory','bool'),('max_requisition_amount','Maximum amount limit','number'),('approval_roles','Approval roles (comma separated)','text')]),('roles','5. Role & Permission',[(x,x.replace('_',' ').title(),'bool') for x in ['admin_can_add','admin_can_delete','admin_can_bulk_delete','admin_can_approve','hr_can_add','hr_can_delete','hr_can_bulk_delete','hr_can_approve','member_can_view_balance','member_can_view_logs']]),('security','6. Security',[('admin_password','New admin password (blank = unchanged)','password'),('otp_expiry','OTP expiry minutes','number'),('session_timeout','Session timeout minutes','number'),('wrong_login_limit','Wrong login attempt limit','number'),('otp_login_enabled','OTP login on/off','bool')]),('notifications','7. Notifications',[('notifications_enabled','All notifications','bool'),('requisition_notifications','Requisition alerts','bool'),('low_balance_notifications','Low balance alerts','bool')]),('activity','8. Activity Log',[('log_retention_days','Log retention days','number')]),('backup','9. Data & Backup',[('backup_note','Backup note','text')]),('print','10. Print Settings',[('print_header','Print header text','text'),('print_footer','Print footer text','text'),('show_prepared_by','Prepared by signature','bool'),('show_approved_by','Approved by signature','bool')]),('theme','11. Theme / Display',[('theme_mode','Light / Dark / System','text')])]
        key=request.args.get('section','general'); section=next((x for x in sections if x[0]==key),sections[0])
        fields=''
        for k,label,kind in section[2]:
            v=settings.get(k,DEFAULT_SETTINGS.get(k,''))
            if kind=='bool': ctrl=f'<label><input type="checkbox" name="{k}" value="true" {"checked" if v else ""}> Enabled</label>'
            elif kind=='json': ctrl=f'<textarea name="{k}" rows="5">{esc(json.dumps(v,ensure_ascii=False,indent=2))}</textarea>'
            else: ctrl=f'<input type="{kind}" name="{k}" value="{esc(\"\" if kind=="password" else (", ".join(v) if isinstance(v,list) else v))}">'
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
        @media(max-width:800px){{.settings-form{{padding:18px}}}}
        </style>
        <div class="settings-form">
            <h3>{esc(section[1])}</h3>
            <form method="POST" action="/save_settings?section={section[0]}">{fields}<button type="submit">Save Changes</button></form>
        </div>'''

new_block = '''    elif tab == 'settings':
        settings=load_settings()
        sections=[
            ('general','1. General / Company',[('company_name','Company name','text'),('currency_symbol','Currency symbol','text'),('date_format','Date format','text'),('rows_per_page','Default rows per page','number')]),
            ('operator','2. Operator & Recharge',[('active_operators','Active operators','json'),('default_balance','Default balance','number'),('min_balance','Minimum balance','number'),('max_balance','Maximum balance','number'),('low_balance_limit','Low balance alert','number')]),
            ('security','3. Security & Access',[('reject_remark_required','Require remark on rejection','bool'),('admin_can_add','Admin can add members','bool'),('admin_can_delete','Admin can delete members','bool'),('admin_can_approve','Admin can approve users','bool'),('hr_can_add','HR can add members','bool'),('hr_can_delete','HR can delete members','bool'),('hr_can_approve','HR can approve users','bool')]),
            ('theme','4. Page & Theme Setup',[('theme','Apply theme','select','default','obsidian','ocean','emerald','violet','sunset','rose','midnight','charcoal','forest','aurora','indigo','teal','sand','slate','opsnexus','opsdark','sky')]),
            ('activity','5. Activity Logs',[('clear-logs','Clear activity logs','post')])
        ]
        key=request.args.get('section','general'); section=next((x for x in sections if x[0]==key),sections[0])
        fields=''
        for k,label,kind in section[2]:
            v=settings.get(k,DEFAULT_SETTINGS.get(k,''))
            if kind=='bool': ctrl='<label><input type="checkbox" name="%s" value="true" %s> Enabled</label>' % (k, 'checked' if v else '')
            elif kind=='json': ctrl='<textarea name="%s" rows="5">%s</textarea>' % (k, json.dumps(v,ensure_ascii=False,indent=2))
            else: ctrl='<input type="%s" name="%s" value="%s">' % (k, k, v if not isinstance(v,list) else ', '.join(v) if v else '')
            fields+='<div class="setting-field"><label>%s</label>%s</div>' % (esc(label), ctrl)
        extra=''
        if key=='backup': extra='<a href="/settings/backup">Download database backup</a> | <a href="/settings/export">Export settings JSON</a>'
        if key=='activity': extra='<a href="/settings/export-logs">Export activity logs</a>' + (' | <a href="/settings/clear-logs" onclick="return confirm(\'Clear logs?\')">Clear activity logs</a>' if is_hr() else '')
        content_area='<style>.settings-form{background:#0f172a;border:1px solid #334463;border-radius:10px;padding:26px;max-width:900px;box-shadow:0 1px 3px rgba(0,0,0,.5);color:#E5C158}.settings-form h3{margin:0 0 22px;color:#E5C158;font-size:20px}.setting-field{margin-bottom:18px}.setting-field>label{display:block;font-size:13px;font-weight:600;margin-bottom:7px;color:#94a3b8}.setting-field input:not([type=checkbox]),.setting-field textarea{width:100%;padding:11px 12px;border:1px solid #334463;border-radius:7px;background:#1e293b;color:#E5C158}.setting-field input[type=checkbox]{accent-color: #F59E0B}@media(max-width:800px){.settings-form{padding:18px}}</style><div class="settings-form"><h3>%s</h3><form method="POST" action="/save_settings?section=%s">%s<button type="submit">Save Changes</button></form></div>' % (esc(section[1]), section[0], fields))'''

if old_block in data:
    data = data.replace(old_block, new_block)
    with open(r'E:\My Data Base My Work\OPS Nexus-project\app.py', 'w', encoding='utf-8') as f:
        f.write(data)
    print('SUCCESS: Redesigned Settings page with organized sections and obsidian/gold styling')
else:
    print('old_block not found')
    # Let's find the actual content and print the first 200 chars of each relevant line
    idx = data.find("elif tab == 'settings':")
    if idx >= 0:
        print('Found at index', idx)
        print(repr(data[idx:idx+500:10]))