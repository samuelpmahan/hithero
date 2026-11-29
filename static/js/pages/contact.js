// Contact form: reCAPTCHA, then POST /api/v1/contact.

const contactForm = document.getElementById('contact-form');
const submitButton = document.getElementById('submitButton');
const contactMessage = document.getElementById('contact-message');

function updateCharacterCount() {
    const message = document.getElementById('message');
    setText('charCount', (250 - message.value.length) + ' characters remaining');
}

function showStatus(text, color) {
    contactMessage.textContent = text;
    contactMessage.style.color = color;
}

document.getElementById('message').addEventListener('input', updateCharacterCount);
updateCharacterCount();

contactForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const recaptcha = typeof grecaptcha !== 'undefined' ? grecaptcha.getResponse() : '';
    if (!recaptcha) {
        showStatus('Please complete the reCAPTCHA to send your message.', 'orange');
        return;
    }
    showStatus('Sending your message...', '#10B981');
    submitButton.disabled = true;
    const form = new FormData(contactForm);
    try {
        const result = await api.post('/contact', {
            name: form.get('name'), email: form.get('email'), subject: form.get('subject'),
            message: form.get('message'), recaptcha_response: recaptcha,
        });
        showStatus(result.message || 'Message sent successfully!', '#10B981');
        contactForm.reset();
        updateCharacterCount();
    } catch (error) {
        showStatus(error.message || 'Message submission failed. Please try again.', 'red');
    } finally {
        grecaptcha.reset();
        submitButton.disabled = false;
    }
});
