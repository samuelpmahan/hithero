// Edit-page form. Each section saves only its own fields (PATCH sends just
// what changed) and then goes back to the teacher page.

let shareUrl = null;

async function load() {
    const page = await api.get('/me/teacher-profile');
    document.getElementById('teacherName').value = page.name || '';
    document.getElementById('aboutMe').value = page.about_me || '';
    document.getElementById('url_id').value = page.url_id || '';
    shareUrl = page.share_url;
    updateCharacterCount();
    initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' },
                       { selected: { state: page.state, county: page.county, district: page.district, school: page.school } });
}

async function save(changes, failure) {
    try {
        const page = await api.patch('/me/teacher-profile', changes);
        location.href = `/teacher/${encodeURIComponent(page.url_id)}`;
    } catch (error) {
        alert(error.message || failure);
    }
}

function onSave(buttonId, formId, read, failure) {
    const form = document.getElementById(formId);
    const go = (event) => {
        event.preventDefault();
        if (form.reportValidity()) save(read(new FormData(form)), failure);
    };
    document.getElementById(buttonId).addEventListener('click', go);
    form.addEventListener('submit', go);
}

onSave('submitNameButton', 'update-name-form', (f) => ({ name: f.get('teacher') }),
       'Failed to update name. Please try again.');
onSave('submitSchoolButton', 'update-school-form',
       (f) => ({ state: f.get('state'), county: f.get('county'), district: f.get('district'), school: f.get('school') }),
       'Failed to update school information. Please try again.');
onSave('submitInfoButton', 'update-info-form', (f) => ({ about_me: f.get('aboutMe') }),
       'Failed to update info. Please try again.');
onSave('submitWishlistButton', 'update-wishlist-form', (f) => ({ wishlist: f.get('wishlist') }),
       'Failed to update wishlist. Please try again.');
onSave('submitUrlIdButton', 'update-urlid-form', (f) => ({ url_id: f.get('url_id') }),
       'Failed to update URL ID. Please try again.');

document.getElementById('shareButton').addEventListener('click', async () => {
    if (!shareUrl) return;
    try {
        await navigator.clipboard.writeText(shareUrl);
        alert('Teacher URL has been copied to clipboard!');
    } catch (error) {
        prompt('Copy this link to share the page:', shareUrl);
    }
});

load().catch((error) => {
    if (error.status === 404) location.href = '/account/new-page';
    else throw error;
});
