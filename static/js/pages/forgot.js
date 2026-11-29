// Forgot-password page: asks for a reset email.

document.getElementById('forgot-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const email = new FormData(event.target).get('email');
    try {
        const result = await api.post('/auth/password-reset', { email });
        alert(result.message);
        location.href = '/login';
    } catch (error) {
        alert(error.message || 'An error occurred during password reset.');
    }
});

document.getElementById('loginButton').addEventListener('click', () => redirectTo('/login'));
