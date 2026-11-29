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
    stateFilter.innerHTML = '<option value="ALL">All States</option>';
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
            && (status !== 'emailed' || u.emailed === 1);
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
    tbody.innerHTML = '';
    if (!users.length) {
        tbody.innerHTML = '<tr><td colspan="5" class="py-6 text-center text-gray-500">No teachers found matching your filter.</td></tr>';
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
        let flags = '';
        if (user.report === 1) flags += '<span class="bg-red-100 text-red-800 text-xs font-bold px-2 py-0.5 rounded mr-1"> REPORTED </span>';
        if (user.emailed === 1) flags += '<span class="bg-blue-100 text-blue-800 text-xs font-bold px-2 py-0.5 rounded">EMAILED</span>';
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-gray-50 text-gray-800';
        tr.innerHTML = `
            <td class="py-3 px-4">
                <div class="font-bold text-gray-900">${escapeHtml(user.name || 'Unknown')}</div>
                <div class="text-xs text-gray-500">${escapeHtml(user.email)}</div>
            </td>
            <td class="py-3 px-4">
                <div class="font-medium">${escapeHtml(user.school || 'N/A')}</div>
                <div class="text-xs text-gray-500">${escapeHtml(user.district || 'N/A')}, ${escapeHtml(user.state || 'N/A')}</div>
            </td>
            <td class="py-3 px-4 text-xs font-mono">${escapeHtml(user.phone_number || 'N/A')}</td>
            <td class="py-3 px-4 text-center">${flags || '<span class="text-xs text-gray-400">None</span>'}</td>`;
        const actions = document.createElement('td');
        actions.className = 'py-3 px-4 text-right';
        actions.appendChild(buttons);
        tr.appendChild(actions);
        tbody.appendChild(tr);
    }
}

async function act(user, action, label) {
    try {
        await api.post(`/pending-teachers/${user.id}/${action}`);
        alert(`${label} successful for user: ${user.email}`);
    } catch (error) {
        alert(`${label} failed for user: ${user.email}. ${error.message}`);
    }
    loadList();
}

async function removeUser(user) {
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
