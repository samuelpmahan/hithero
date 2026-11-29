// Reset-password page, reached from the link in the reset email (?token=).

const token = new URLSearchParams(location.search).get('token');

if (!token) {
    document.getElementById('invalid-token-section').classList.remove('hidden');
} else {
    document.getElementById('token').value = token;
    document.getElementById('reset-form-section').classList.remove('hidden');
    document.getElementById('reset-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const errorEl = document.getElementById('error-message');
        const showError = (text) => { errorEl.textContent = text; errorEl.classList.remove('hidden'); };
        errorEl.classList.add('hidden');
        const newPassword = document.getElementById('new_password').value;
        const confirmPassword = document.getElementById('confirm_password').value;
        if (newPassword !== confirmPassword) {
            showError('Passwords do not match.');
            return;
        }
        try {
            await api.post('/auth/password-reset/confirm',
                           { token, new_password: newPassword, confirm_password: confirmPassword });
            document.getElementById('reset-form-section').classList.add('hidden');
            document.getElementById('success-section').classList.remove('hidden');
        } catch (error) {
            showError(error.message || 'Something went wrong. Please try again.');
        }
    });
}
