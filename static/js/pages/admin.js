// Admin page: teacher-list PDF, delete a user, create an admin, validation log, add a school.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' });

document.getElementById('teacher-contact-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
        const pdf = await api.post('/admin/reports/teacher-list', {
            state: form.get('state'), county: form.get('county') || null,
            district: form.get('district') || null, school: form.get('school') || null,
        });
        const url = URL.createObjectURL(pdf);
        const link = document.createElement('a');
        link.href = url;
        link.download = 'teacher_report.pdf';
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
    } catch (error) {
        alert(error.message || 'Failed to generate teacher report. Please try again.');
    }
});

document.getElementById('delete-user-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    const email = form.get('target_email');
    try {
        const result = await api.delete(`/admin/users/${encodeURIComponent(email)}`,
                                        { 'X-Admin-Secret': form.get('admin_secret_input') });
        alert(result ? result.message : `Deleted ${email}.`);
        event.target.reset();
    } catch (error) {
        alert(error.message || 'Failed to delete user');
    }
});

document.getElementById('create-admin-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    if (form.get('password') !== form.get('confirm_password')) {
        alert('Passwords do not match.');
        return;
    }
    try {
        const result = await api.post('/admin/admins', {
            email: form.get('email'), password: form.get('password'),
            confirm_password: form.get('confirm_password'), admin_secret: form.get('admin_secret_input'),
        });
        alert(result.message);
        event.target.reset();
    } catch (error) {
        alert(error.message || 'Failed to create admin account. Please try again.');
    }
});

// Validation log: newest first, optionally only what teachers did.
const ACTION_LABEL = { approve: 'Approved', report: 'Reported', 'mark-emailed': 'Marked emailed', delete: 'Deleted' };

async function loadAuditLog() {
    const body = document.getElementById('auditTableBody');
    const teachersOnly = document.getElementById('auditTeachersOnly').checked;
    try {
        const rows = await api.get(`/admin/validation-log${apiQuery({ teachers_only: teachersOnly ? 'true' : undefined })}`);
        body.replaceChildren(...rows.map((r) => fromTemplate('audit-row', {
            when: new Date(`${r.created_at}Z`).toLocaleString(), action: ACTION_LABEL[r.action] || r.action,
            actor: r.actor_email, role: `(${r.actor_role})`, subject: r.subject_name || '', subject_email: r.subject_email,
            school: r.school || '', place: [r.district, r.state].filter(Boolean).join(', '),
        })));
        if (!rows.length) body.replaceChildren(messageRow(5, 'Nothing yet.'));
    } catch (error) {
        body.replaceChildren(messageRow(5, error.message, 'py-4 text-center text-red-600'));
    }
}

document.getElementById('auditTeachersOnly').addEventListener('change', loadAuditLog);
loadAuditLog();

// Add a school. State, county and district are each "pick one that exists,
// or choose + Enter custom name... and type a new one". Picking a level
// refills the level below it; a custom level leaves the levels below custom.
const CUSTOM = '__custom__';
const ADD_LEVELS = ['state', 'county', 'district'];
const addSelect = (level) => document.getElementById(`add-${level}-select`);
const addCustom = (level) => document.getElementById(`add-${level}-custom`);

function addValue(level) {
    const select = addSelect(level);
    return select.value === CUSTOM ? addCustom(level).value.trim() : select.value;
}

async function fillAddLevel(level) {
    const index = ADD_LEVELS.indexOf(level);
    const above = ADD_LEVELS.slice(0, index);
    const select = addSelect(level);
    select.replaceChildren();
    const placeholder = new Option(`Choose existing ${level}`, '');
    placeholder.disabled = true;
    placeholder.selected = true;
    select.appendChild(placeholder);
    // Below a new (custom) level nothing exists yet, so only custom makes sense.
    const aboveIsNew = above.some((l) => addSelect(l).value === CUSTOM);
    if (!aboveIsNew && above.every((l) => addValue(l))) {
        const params = Object.fromEntries(above.map((l) => [l, addValue(l)]));
        const plural = { state: 'states', county: 'counties', district: 'districts' }[level];
        for (const name of await api.get(`/locations/${plural}${apiQuery(params)}`)) {
            select.appendChild(new Option(name, name));
        }
    }
    select.appendChild(new Option('+ Enter custom name...', CUSTOM));
    if (aboveIsNew) select.value = CUSTOM;
    showAddCustom(level);
}

function showAddCustom(level) {
    const custom = addCustom(level);
    const on = addSelect(level).value === CUSTOM;
    custom.classList.toggle('hidden', !on);
    custom.required = on;
    if (!on) custom.value = '';
}

ADD_LEVELS.forEach((level, index) => {
    addSelect(level).addEventListener('change', async () => {
        showAddCustom(level);
        for (const below of ADD_LEVELS.slice(index + 1)) await fillAddLevel(below);
    });
});

document.getElementById('add-school-entry-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const body = Object.fromEntries(ADD_LEVELS.map((l) => [l, addValue(l)]));
    body.school_name = document.getElementById('add-school-name').value.trim();
    if (!Object.values(body).every(Boolean)) {
        alert('State, county, district, and school name are all required.');
        return;
    }
    const button = document.getElementById('addSchoolEntryBtn');
    button.disabled = true;
    try {
        const result = await api.post('/admin/schools', body);
        alert(result.message);
        document.getElementById('add-school-name').value = '';
    } catch (error) {
        alert(error.message || 'Failed to add school.');
    } finally {
        button.disabled = false;
    }
});

ADD_LEVELS.reduce((ready, level) => ready.then(() => fillAddLevel(level)), Promise.resolve());
