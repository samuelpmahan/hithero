// Login page. After logging in, go back to ?next= when it is a page on this
// site, else to the new-page form (a teacher with no page yet) or home.

function safeNext() {
    const next = new URLSearchParams(location.search).get('next');
    // Browsers read "/\\evil.example" like "//evil.example" (another site), so backslashes are refused too.
    return next && next.startsWith('/') && !next.startsWith('//') && !next.includes('\\') ? next : null;
}

document.getElementById('login-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    try {
        const result = await api.post('/auth/login', { email: form.get('email'), password: form.get('password') });
        if (result.createCount === 0 && result.role === 'teacher') {
            location.href = '/account/new-page';
        } else {
            location.href = safeNext() || '/';
        }
    } catch (error) {
        alert(error.message || 'Login failed. Please check your credentials and try again.');
    }
});

document.getElementById('forgotPasswordButton').addEventListener('click', () => redirectTo('/forgot-password'));
document.getElementById('registerButton').addEventListener('click', () => redirectTo('/register'));
