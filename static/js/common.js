// Shared by every page (FE1-1). Replaces the copies of these functions that
// each page used to carry. The nav itself is drawn by the server
// (templates/base.html), so there is no checkAuthentication any more.

function redirectTo(url) {
    window.location.href = url;
}

function toggleMenu() {
    const menu = document.getElementById('menuItems');
    if (!menu) return;
    const open = menu.classList.toggle('hidden') === false;
    document.getElementById('hamburgerButton')?.setAttribute('aria-expanded', String(open));
}

async function logout() {
    try {
        await api.post('/auth/logout');
    } finally {
        window.location.href = '/';
    }
}

// Modals: an element with class "modal" and an id; "hidden" hides it.
function openModal(id) {
    document.getElementById(id)?.classList.remove('hidden');
}

function closeModal(id) {
    document.getElementById(id)?.classList.add('hidden');
}

function openTermsConditions() { openModal('termsConditionsModal'); }
function closeTermsConditions() { closeModal('termsConditionsModal'); }

// Text for an element, never HTML: use this for anything a user typed.
function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text ?? '';
}

// A copy of <template id="..."> from the page, filled with text by name:
// each [data-field="x"] inside gets fields.x as text, never as HTML. The markup
// stays in the template (where Jinja and the Tailwind build see it); scripts
// only put text and links into it, so a teacher's name can't become HTML.
function fromTemplate(id, fields = {}) {
    const node = document.getElementById(id).content.firstElementChild.cloneNode(true);
    for (const el of node.querySelectorAll('[data-field]')) {
        el.textContent = fields[el.dataset.field] ?? '';
    }
    return node;
}

// One table row holding a single message across `columns` cells ("Loading...", "Nothing yet.").
function messageRow(columns, text, className = 'py-4 text-center text-gray-500') {
    const td = document.createElement('td');
    td.colSpan = columns;
    td.className = className;
    td.textContent = text;
    const tr = document.createElement('tr');
    tr.appendChild(td);
    return tr;
}

// Text made safe to put inside innerHTML, quoted attributes included. Only the
// SGO pages under pages/ still build HTML strings; new code uses fromTemplate()
// or textContent instead, and this goes when those pages are templated.
function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, (c) => (
        { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}

// The create and edit pages: the wishlist how-to modal and the
// "characters remaining" line under the About Me box.
function openWishlistSetup() { openModal('wishlistModal'); }
function closeWishlistSetup() { closeModal('wishlistModal'); }

// "N characters remaining" under a textarea with a maxlength (#charCount).
function updateCharacterCount(fieldId = 'aboutMe') {
    const box = document.getElementById(fieldId);
    if (box) setText('charCount', `${box.maxLength - box.value.length} characters remaining`);
}

// The SGO pages' "i" buttons: one modal (#infoModal) showing a title and text.
function openInfoModal(title, text) {
    setText('modalTitle', title);
    setText('modalBody', text);
    openModal('infoModal');
}
function closeInfoModal() { closeModal('infoModal'); }
function closeInfoModalOnBackdrop() {
    const modal = document.getElementById('infoModal');
    if (modal) modal.addEventListener('click', (event) => { if (event.target === modal) closeInfoModal(); });
}

// Dates in the forum: "Dec 11, 2026, 01:30 AM" in the visitor's locale.
function formatDate(dateString) {
    return new Date(dateString).toLocaleDateString(undefined,
        { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
}

// Dates the server drew (<time data-local datetime="...">), shown in the visitor's own format.
document.querySelectorAll('time[data-local]').forEach((t) => { t.textContent = formatDate(t.dateTime); });

// Counts up the numbers in .metrics-count once .metrics-card scrolls into view (homepage, SGO home).
function animateCount(el, target, duration, isDecimal) {
    let start = null;
    const step = (ts) => {
        if (!start) start = ts;
        const progress = Math.min((ts - start) / duration, 1);
        const ease = 1 - Math.pow(1 - progress, 3);
        const val = ease * target;
        el.textContent = isDecimal ? val.toFixed(1) : Math.round(val).toLocaleString();
        if (progress < 1) requestAnimationFrame(step);
        else el.textContent = isDecimal ? target.toFixed(1) : target.toLocaleString();
    };
    requestAnimationFrame(step);
}

function initMetrics() {
    const observer = new IntersectionObserver((entries) => {
        entries.forEach(entry => {
            if (entry.isIntersecting) {
                document.querySelectorAll('.metrics-count').forEach(el => {
                    animateCount(el, parseFloat(el.dataset.target), 1800, el.dataset.decimal === 'true');
                });
                observer.disconnect();
            }
        });
    }, { threshold: 0.2 });
    const metricsSection = document.querySelector('.metrics-card');
    if (metricsSection) observer.observe(metricsSection);
}
