// Change-password page (logged in).

document.getElementById('update-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
        await api.put('/me/password', {
            old_password: form.get('old_password'),
            new_password: form.get('new_password'),
            new_password_confirmed: form.get('new_password_confirmed'),
        });
        alert('Password updated successfully!');
        location.href = '/account/my-page';
    } catch (error) {
        alert(`Failed to update password: ${error.message}. Please try again.`);
    }
});
