// New-page form: a teacher (or admin) creates their teacher page.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' });
updateCharacterCount();

document.getElementById('create-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
        const page = await api.post('/me/teacher-profile', {
            name: form.get('name'), state: form.get('state'), county: form.get('county'),
            district: form.get('district'), school: form.get('school'),
            about_me: form.get('aboutMe'), wishlist: form.get('wishlist'),
        });
        // ?welcome=1 opens the page with the share kit's welcome note: the moment to share it.
        location.href = `/teacher/${encodeURIComponent(page.url_id)}?welcome=1`;
    } catch (error) {
        alert(error.message || 'Profile creation failed. Please try again.');
    }
});
