// SGO admin: state bucket balances, the application queue, approve or reject,
// and recording a shipment (which pays for it from the state's bucket).
// The server checks the admin role on every call; this page is only shown to admins.

const money = (n) => '$' + Number(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });

async function loadStateBuckets() {
    const grid = document.getElementById('stateBucketsGrid');
    const filter = document.getElementById('filterState');
    const current = filter.value;
    let buckets;
    try {
        buckets = await api.get('/admin/sgo/buckets');
    } catch (error) {
        grid.innerHTML = `<p class="text-sm text-red-400">${escapeHtml(error.message)}</p>`;
        return;
    }
    filter.length = 1;  // keep "All Approved States"
    grid.innerHTML = buckets.map((b) => {
        filter.add(new Option(`${b.state_name} (${money(b.available_balance)} avail)`, b.state_code));
        const badge = b.is_active
            ? '<span class="bg-teal-900 text-teal-300 text-xs px-2 py-0.5 rounded-full">Active</span>'
            : '<span class="bg-gray-700 text-gray-400 text-xs px-2 py-0.5 rounded-full">Inactive</span>';
        return `
            <div class="bg-gray-800 p-5 rounded-lg border border-teal-700/60 shadow">
                <div class="flex justify-between items-center mb-2">
                    <span class="text-lg font-bold text-white">${escapeHtml(b.state_name)} (${escapeHtml(b.state_code)})</span>
                    ${badge}
                </div>
                <p class="text-xs text-gray-400 uppercase tracking-wider">Available Bucket Balance</p>
                <p class="text-2xl font-extrabold text-emerald-400 my-1">${money(b.available_balance)}</p>
                <div class="text-xs text-gray-400 flex justify-between pt-2 border-t border-gray-700 mt-2">
                    <span>Raised: ${money(b.total_raised)}</span>
                    <span>Spent: ${money(b.total_spent)}</span>
                </div>
            </div>`;
    }).join('') || '<p class="text-sm text-gray-400">No active state buckets.</p>';
    if ([...filter.options].some((o) => o.value === current)) filter.value = current;
}

function actionsFor(app) {
    const id = Number(app.id);
    if (app.status === 'pending') {
        return `<button data-action="approve" data-id="${id}" class="bg-blue-600 hover:bg-blue-500 text-white text-xs font-bold px-3 py-1.5 rounded">Approve</button>
                <button data-action="reject" data-id="${id}" class="bg-red-700 hover:bg-red-600 text-white text-xs font-bold px-3 py-1.5 rounded">Reject</button>`;
    }
    if (app.status === 'approved') {
        return `<button data-action="fulfill" data-id="${id}" data-state="${escapeHtml(app.state_code)}"
                    data-student="${escapeHtml(app.student_name)}" data-hardware="${escapeHtml(app.hardware_type)}"
                    class="bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold px-3 py-1.5 rounded">Drop-Ship &amp; Deduct</button>`;
    }
    if (app.status === 'fulfilled') return `<span class="text-xs text-emerald-400 font-semibold">Shipped (${money(app.hardware_cost)})</span>`;
    return '<span class="text-xs text-red-400 font-semibold">Rejected</span>';
}

async function loadApplications() {
    const tbody = document.getElementById('applicationsTableBody');
    const query = apiQuery({ state: document.getElementById('filterState').value,
                             status: document.getElementById('filterStatus').value });
    let apps;
    try {
        apps = await api.get('/admin/sgo/applications' + query);
    } catch (error) {
        tbody.innerHTML = `<tr><td colspan="7" class="py-6 text-center text-red-400">${escapeHtml(error.message)}</td></tr>`;
        return;
    }
    if (apps.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="py-6 text-center text-gray-400">No applications found for this filter.</td></tr>';
        return;
    }
    tbody.innerHTML = apps.map((app) => `
        <tr>
            <td class="py-3 px-4 font-mono text-xs">#${Number(app.id)}</td>
            <td class="py-3 px-4 font-bold text-teal-300">${escapeHtml(app.state_code)}</td>
            <td class="py-3 px-4">
                <div class="font-semibold text-white">${escapeHtml(app.student_name)} (${escapeHtml(app.student_grade)})</div>
                <div class="text-xs text-gray-400">${escapeHtml(app.school_name)}</div>
                <div class="text-xs text-gray-400">${escapeHtml(app.shipping_street)}, ${escapeHtml(app.shipping_city)} ${escapeHtml(app.shipping_zip)}</div>
            </td>
            <td class="py-3 px-4">
                <div>Size: ${Number(app.household_size)}</div>
                <div class="text-xs text-gray-400">$${Number(app.annual_income).toLocaleString()}/yr</div>
            </td>
            <td class="py-3 px-4">${escapeHtml(app.hardware_type)}</td>
            <td class="py-3 px-4">
                <a href="${escapeHtml(app.verification_doc_url)}" target="_blank" rel="noopener noreferrer" class="text-teal-400 underline text-xs">View Proof</a>
            </td>
            <td class="py-3 px-4 text-right space-x-2">${actionsFor(app)}</td>
        </tr>`).join('');
}

async function decide(id, verb, question) {
    if (!confirm(question)) return;
    try {
        await api.post(`/admin/sgo/applications/${id}/${verb}`);
    } catch (error) {
        alert(error.message);
    }
    loadApplications();
}

function openFulfillModal({ id, state, student, hardware }) {
    document.getElementById('fulfillForm').reset();
    document.getElementById('fulfill_app_id').value = id;
    document.getElementById('fulfill_state_code').value = state;
    setText('modalStudentSummary', `Student: ${student} | State Bucket: ${state} | Requested: ${hardware}`);
    openModal('fulfillModal');
}

function closeFulfillModal() { closeModal('fulfillModal'); }

async function submitFulfillment(event) {
    event.preventDefault();
    const id = document.getElementById('fulfill_app_id').value;
    const value = (field) => document.getElementById(field).value;
    try {
        await api.post(`/admin/sgo/applications/${id}/fulfillment`, {
            state_code: value('fulfill_state_code'),
            vendor_name: value('vendor_name'),
            vendor_order_number: value('vendor_order_number'),
            tracking_number: value('tracking_number'),
            hardware_cost: parseFloat(value('hardware_cost')),
        });
    } catch (error) {
        alert(error.message);
        return;
    }
    closeFulfillModal();
    await Promise.all([loadStateBuckets(), loadApplications()]);
    alert('Fulfillment recorded and cost deducted from the state bucket.');
}

document.getElementById('applicationsTableBody').addEventListener('click', (event) => {
    const button = event.target.closest('button[data-action]');
    if (!button) return;
    const { action, id } = button.dataset;
    if (action === 'approve') decide(id, 'approve', 'Verify income eligibility and approve this student application?');
    else if (action === 'reject') decide(id, 'reject', 'Reject this student application?');
    else openFulfillModal(button.dataset);
});

Promise.all([loadStateBuckets(), loadApplications()]);
