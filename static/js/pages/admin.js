// Admin page: teacher-list PDF, delete a user, create an admin.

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
