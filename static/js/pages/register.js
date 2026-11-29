// Registration page.

initLocationPicker({ state: '#state', county: '#county', district: '#district', school: '#school' });

document.getElementById('registration-form').addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    if (form.get('password') !== form.get('confirm_password')) {
        alert('Passwords do not match! Please ensure both password fields are identical.');
        return;
    }
    if (!document.getElementById('termsCheckbox').checked) {
        alert('You must agree to the Terms and Conditions to register.');
        return;
    }
    const recaptchaResponse = grecaptcha.getResponse();
    if (!recaptchaResponse) {
        alert('Please complete the reCAPTCHA verification.');
        return;
    }
    const fields = ['name', 'email', 'phone_number', 'password', 'confirm_password', 'state', 'county', 'district', 'school'];
    const body = Object.fromEntries(fields.map((f) => [f, form.get(f)]));
    body.recaptcha_response = recaptchaResponse;
    try {
        const result = await api.post('/auth/register', body);
        alert(result.message || 'Registration successful! Check your email.');
        location.href = '/';
    } catch (error) {
        alert(error.message || 'Registration failed. Please try again.');
        grecaptcha.reset();
    }
});
