import re

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py') as f:
    content = f.read()

# Replace the employees add_form_section block
old_block = """
        add_form_section = \"\"\"
        if perm('members', 'add'):
            show_add = request.args.get('show_add') == '1'
            display_value = 'block' if show_add else 'none'
            add_form_section = \"\"\"
            <div id=\"addMemberModal\" style=\"display: \"\"\" + display_value + \"\"\"; background: #ffffff;
                <h4 style=\"margin-top: 0; color: #1e293b;\">+ Add New Member</h4>
                <form id=\"addMemberForm\" action=\"/add_employee\" method=\"POST\" onsubmit=\"return valid\"
                    <div>
                        <label style=\"font-size: 12px; color: #64748b;\">Name</label>
                        <input type=\"text\" name=\"name\" id=\"nameInput\" placeholder=\"Full Name\">
                    </div>

                    <div>
                        <label style=\"font-size: 12px; color: #64748b;\">Phone</label>
                        <input type=\"text\" name=\"phone\" id=\"phoneInput\" placeholder=\"017xxxxxxxx\" ma
                    </div>

                    <div>
                        <label style=\"font-size: 12px; color: #64748b;\">Designation</label>
                        <input type=\"text\" name=\"designation\" id=\"desigInput\" placeholder=\"Designati\"
                    </div>

                    <div>
                        <label style=\"font-size: 12px; color: #64748b;\">Operator</label>
                        <select name=\"operator\" id=\"operatorSelect\">
                            <option value=\"GP\">GP</option>
                            <option value=\"Robi\">Robi</option>
                            <option value=\"Banglalink\">Banglalink</option>
                            <option value=\"Airtel\">Airtel</option>
                            <option value=\"Teletalk\">Teletalk</option>
                        </select>
                    </div>

                    <div>
                        <label style=\"font-size: 12px; color: #64748b;\">Balance (৳)</label>
                        <input type=\"number\" name=\"balance\" id=\"balanceInput\" placeholder=\"0\" value=\"0\">
                    </div>
                    <div>
                        <button type=\"submit\">Save Member</button>
                    </div>
                </form>
            </div>
            
            <script>
                function validateForm() {
                    const fields = ['nameInput', 'phoneInput', 'desigInput', 'balanceInput'];
                    let hasEmpty = false;
                    
                    fields.forEach(id => {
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
                        });
                        return false;
                    }

                    return true;
                }
            </script>
            """

new_block = """
        add_form_section = ''
        bulk_delete_btn = \"\"
        add_button_html = \"\"
        filter_button_html = \"\"
        popup_js = \"\"\"

content = content.replace(old_block, new_block)

with open(r'E:\My Data Base My Work\OPS Nexus-project\OpsNexus\app.py', 'w') as f:
    f.write(content)
print('Done replacing employees add_form_section')