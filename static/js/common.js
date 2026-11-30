// Shared by every page (FE1-1). Replaces the copies of these functions that
// each page used to carry. The nav itself is drawn by the server
// (templates/base.html), so there is no checkAuthentication any more.

function redirectTo(url) {
    window.location.href = url;
}

function toggleMenu() {
    document.getElementById('menuItems')?.classList.toggle('hidden');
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

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text ?? '';
    return div.innerHTML;
}

// The create and edit pages: the wishlist how-to modal and the
// "characters remaining" line under the About Me box.
function openWishlistSetup() { openModal('wishlistModal'); }
function closeWishlistSetup() { closeModal('wishlistModal'); }

function updateCharacterCount() {
    const box = document.getElementById('aboutMe');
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
