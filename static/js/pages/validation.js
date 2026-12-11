// Validation page: teachers see the sign-ups in their district and can
// validate or report them; admins see everyone and can mark as emailed or
// delete. The server decides who sees what (/api/v1/pending-teachers).

const isAdmin = window.currentUser && window.currentUser.role === 'admin';
let pending = [];

const BUTTON = 'text-white font-bold py-1.5 px-3 rounded text-xs transition duration-300 ease-in-out';

async function loadList() {
    try {
        pending = await api.get('/pending-teachers');
    } catch (error) {
        setText('validationTableBody', 'Unable to load the validation list.');
        return;
    }
    const stateFilter = document.getElementById('stateFilter');
    const chosen = stateFilter.value;
    stateFilter.replaceChildren(new Option('All States', 'ALL'));
    for (const st of new Set(pending.map((u) => u.state).filter(Boolean))) stateFilter.add(new Option(st, st));
    if ([...stateFilter.options].some((o) => o.value === chosen)) stateFilter.value = chosen;
    filterValidationList();
}

function filterValidationList() {
    const query = document.getElementById('searchInput').value.toLowerCase();
    const state = document.getElementById('stateFilter').value;
    const status = document.getElementById('statusFilter').value;
    const shown = pending.filter((u) => {
        const text = [u.name, u.email, u.school, u.district].filter(Boolean).join(' ').toLowerCase();
        return text.includes(query)
            && (state === 'ALL' || u.state === state)
            && (status !== 'reported' || u.report === 1)
            && (status !== 'emailed' || u.emailed === 1)
            && (status !== 'none' || (u.report !== 1 && u.emailed !== 1));
    });
    renderTable(shown);
}

// Colors are spelled out in full so the Tailwind build finds them.
const COLOR = {
    green: 'bg-green-600 hover:bg-green-700',
    blue: 'bg-blue-600 hover:bg-blue-700',
    red: 'bg-red-600 hover:bg-red-700',
};

function actionButton(label, color, onClick) {
    const button = document.createElement('button');
    button.textContent = label;
    button.className = `${COLOR[color]} ${BUTTON}`;
    button.addEventListener('click', onClick);
    return button;
}

function renderTable(users) {
    const tbody = document.getElementById('validationTableBody');
    tbody.replaceChildren();
    if (!users.length) {
        tbody.replaceChildren(messageRow(5, 'No teachers found matching your filter.', 'py-6 text-center text-gray-500'));
        return;
    }
    for (const user of users) {
        const buttons = document.createElement('div');
        buttons.className = 'flex flex-wrap justify-end gap-2';
        buttons.appendChild(actionButton('Validate', 'green', () => act(user, 'approve', 'Validation')));
        if (isAdmin) {
            if (user.emailed !== 1) buttons.appendChild(actionButton('Emailed User', 'blue', () => act(user, 'mark-emailed', 'Email status update')));
            buttons.appendChild(actionButton('Delete', 'red', () => removeUser(user)));
        } else {
            buttons.appendChild(actionButton('Report', 'red', () => {
                if (confirm(`Are you sure you want to report user: ${user.email}?`)) act(user, 'report', 'Report');
            }));
        }
        const tr = fromTemplate('validation-row', {
            name: user.name || 'Unknown', email: user.email, school: user.school || 'N/A',
            place: `${user.district || 'N/A'}, ${user.state || 'N/A'}`, phone: user.phone_number || 'N/A',
        });
        tr.querySelector('.flag-reported').hidden = user.report !== 1;
        tr.querySelector('.flag-emailed').hidden = user.emailed !== 1;
        tr.querySelector('.flag-none').hidden = user.report === 1 || user.emailed === 1;
        tr.querySelector('.actions').appendChild(buttons);
        tbody.appendChild(tr);
    }
}

// One action at a time: a double click must not send the same request twice.
let actionInFlight = false;

async function runAction(fn) {
    if (actionInFlight) return;
    actionInFlight = true;
    try {
        await fn();
    } finally {
        actionInFlight = false;
    }
}

function act(user, action, label) {
    return runAction(() => sendAction(user, action, label));
}

async function sendAction(user, action, label) {
    try {
        await api.post(`/pending-teachers/${user.id}/${action}`);
        alert(`${label} successful for user: ${user.email}`);
    } catch (error) {
        alert(`${label} failed for user: ${user.email}. ${error.message}`);
    }
    loadList();
}

function removeUser(user) {
    return runAction(() => deleteUser(user));
}

async function deleteUser(user) {
    if (!confirm(`Are you sure you want to delete user: ${user.email}? This action cannot be undone.`)) return;
    try {
        await api.delete(`/pending-teachers/${user.id}`);
        alert(`Delete successful for user: ${user.email}`);
    } catch (error) {
        alert(`Delete failed for user: ${user.email}. ${error.message}`);
    }
    loadList();
}

loadList();
